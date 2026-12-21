#!/usr/bin/env python3
"""
14_classify_military.py — classify each sighting's relationship to the military.

Tiers:
  0  source='MILITARY'                         -> witness_military (mechanical)
  1  lexicon hit on metadata.full_text         -> sent to the LLM (tier 3)
  2  within 10 km of a US base, NO text hit     -> near_installation (mechanical)
  3  LLM adjudication (glm-4.7, thinking off)   -> witness_military | military_activity
                                                  | mentions_military | none
  -  everything else                           -> none (mechanical)

The decomposed label keeps the headline "military-related" stat
(witness_military ∪ military_activity) separate from near_installation, which is
largely a population-density proxy.

Resumable + idempotent: only rows with military_classified_at IS NULL are
processed, so a 429 storm or an overnight pause never loses work. Concurrency
and pacing come from a measured qa-results/glm_limits.json (run --calibrate
first), not a hardcoded guess.

Usage:
  python3 scripts/14_classify_military.py --calibrate   # measure rate limits
  python3 scripts/14_classify_military.py               # run the batch
  python3 scripts/14_classify_military.py --crosscheck 500
"""

import argparse
import asyncio
import json
import os
import re
import sys
import time

import httpx
import psycopg2
import psycopg2.extras

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMITS_FILE = os.path.join(PROJECT_ROOT, "qa-results", "glm_limits.json")
CLASSIFIER_VERSION = "v1-glm4.7"

# ── Lexicon ───────────────────────────────────────────────────────────────────
# Strong: branch acronyms, NORAD, scramble verbs, suffix-anchored base patterns.
# Bare base NAMES are excluded (collide with city names); only anchored forms.
STRONG = re.compile(
    r"\b(USAF|USN|USMC|NORAD|squadron|scrambled|air force base|naval air station"
    r"|\w+ AFB|Fort \w+|Camp \w+)\b",
    re.IGNORECASE,
)
# Weak: need the LLM to adjudicate (navy/army/marine/military have many FPs:
# "navy blue", "salvation army", "marine layer").
WEAK = re.compile(
    r"\b(navy|army|marine|military|fighter jet|f-16|f-18|radar)\b",
    re.IGNORECASE,
)
CANDIDATE = re.compile(STRONG.pattern + "|" + WEAK.pattern, re.IGNORECASE)

# Postgres POSIX regex uses \y for word boundaries, not Python's \b (which is a
# backspace char in Postgres and matches nothing). Used in the SQL candidate
# filter — must stay in sync with CANDIDATE.
CANDIDATE_SQL = (STRONG.pattern + "|" + WEAK.pattern).replace(r"\b", r"\y")

SYSTEM_PROMPT = (
    "You classify how a UFO/UAP sighting report relates to the military, based "
    "ONLY on the report text. Categories:\n"
    "- witness_military: the witness is/was military, or reporting from military "
    "duty ('I was a Navy pilot', 'stationed at', 'my unit').\n"
    "- military_activity: the sighting itself involves military assets/activity "
    "(jets scrambled, radar tracking, military aircraft observed, exercises), "
    "witness civilian.\n"
    "- mentions_military: military mentioned only incidentally ('near the old "
    "army base', 'looked like a military jet but wasn't').\n"
    "- none: NO genuine military connection. Critical: 'navy blue' (a color), "
    "'salvation army', 'marine layer'/'marine biology', generic 'military-style' "
    "with no actual military involvement => none.\n"
    'Output JSON only: {"relation": <category>, "confidence": <0-1>, '
    '"evidence": <short quote or "none">}.'
)


def resolve_dsn() -> str:
    dsn = os.environ.get("DATABASE_URL")
    if dsn:
        return dsn
    try:
        with open(os.path.join(PROJECT_ROOT, ".env")) as f:
            m = re.search(r"^DATABASE_URL=(.+)$", f.read(), re.M)
            if m:
                return m.group(1).strip()
    except OSError:
        pass
    return "postgresql://postgres:1234@localhost:5432/uap_archive"


def load_ai_config() -> tuple[str, str, str]:
    key = base = ""
    try:
        with open(os.path.join(PROJECT_ROOT, ".env")) as f:
            env = f.read()
        key = (re.search(r"^AI_API_KEY=(.+)$", env, re.M) or [None, ""])[1].strip()
        base = (re.search(r"^AI_BASE_URL=(.+)$", env, re.M) or [None, ""])[1].strip()
    except OSError:
        pass
    return key, base or "https://api.z.ai/api/coding/paas/v4", "glm-4.7"


# ── LLM call ──────────────────────────────────────────────────────────────────
async def classify_text(
    client: httpx.AsyncClient, key: str, base: str, model: str, text: str
) -> dict:
    """One classification call. Returns parsed dict or {error}. Honors 429
    backoff with Retry-After up to 4 attempts."""
    body = {
        "model": model,
        "temperature": 0,
        "max_tokens": 220,
        "thinking": {"type": "disabled"},
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Report:\n{text[:1500]}"},
        ],
    }
    url = f"{base.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    for attempt in range(4):
        try:
            r = await client.post(url, headers=headers, json=body, timeout=60)
            if r.status_code == 429:
                wait = float(r.headers.get("Retry-After", 2 ** attempt))
                await asyncio.sleep(min(wait, 30))
                continue
            r.raise_for_status()
            content = r.json()["choices"][0]["message"].get("content") or "{}"
            data = json.loads(content)
            rel = data.get("relation", "none")
            if rel not in {
                "witness_military",
                "military_activity",
                "mentions_military",
                "none",
            }:
                rel = "none"
            return {
                "relation": rel,
                "confidence": float(data.get("confidence", 0.5)),
                "evidence": str(data.get("evidence", ""))[:200],
            }
        except (json.JSONDecodeError, KeyError, ValueError):
            return {"relation": "none", "confidence": 0.0, "evidence": "parse_error"}
        except httpx.HTTPError:
            await asyncio.sleep(2 ** attempt)
    return {"error": "exhausted retries"}


# ── Calibration ───────────────────────────────────────────────────────────────
async def calibrate(key: str, base: str, model: str) -> None:
    """Ramp concurrency, measure latency + 429s, write the safe setting."""
    sample = (
        "I was stationed at Camp Pendleton when my Marine unit saw three glowing "
        "objects hovering over the base perimeter."
    )
    best_conc, best_delay = 1, 0.0
    async with httpx.AsyncClient() as client:
        for conc in (1, 2, 4, 6, 8, 12):
            start = time.time()
            tasks = [
                classify_text(client, key, base, model, sample) for _ in range(conc * 2)
            ]
            results = await asyncio.gather(*tasks)
            elapsed = time.time() - start
            errs = sum(1 for r in results if r.get("error"))
            rate = len(results) / elapsed
            print(
                f"  conc={conc:>2}: {len(results)} calls in {elapsed:.1f}s "
                f"({rate:.1f}/s), errors={errs}"
            )
            if errs == 0:
                best_conc = conc
            else:
                break  # hit a ceiling; stop ramping
    # Safety margin: back off one notch from the last clean level.
    safe = max(1, best_conc - 1) if best_conc >= 4 else best_conc
    os.makedirs(os.path.dirname(LIMITS_FILE), exist_ok=True)
    with open(LIMITS_FILE, "w") as f:
        json.dump({"concurrency": safe, "delay_s": best_delay}, f, indent=2)
    print(f"==> measured safe concurrency={safe}; wrote {LIMITS_FILE}")


def read_limits() -> dict:
    try:
        with open(LIMITS_FILE) as f:
            return json.load(f)
    except OSError:
        print("  (no glm_limits.json — run --calibrate first; using conservative 4)")
        return {"concurrency": 4, "delay_s": 0.0}


# ── Batch classification ──────────────────────────────────────────────────────
async def run_batch(conn, key: str, base: str, model: str, limits: dict) -> None:
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    conc = int(limits.get("concurrency", 4))
    sem = asyncio.Semaphore(conc)
    total_done = 0
    start = time.time()

    async with httpx.AsyncClient() as client:

        async def worker(row: dict) -> tuple:
            async with sem:
                res = await classify_text(
                    client, key, base, model, row["full_text"] or ""
                )
            return row["id"], row, res

        while True:
            cur.execute(
                """
                SELECT id, metadata->>'full_text' AS full_text,
                       nearest_base_name, distance_to_military_km
                FROM sighting
                WHERE military_classified_at IS NULL
                  AND metadata->>'full_text' ~* %s
                LIMIT 200
                """,
                (CANDIDATE_SQL,),
            )
            rows = cur.fetchall()
            if not rows:
                break

            results = await asyncio.gather(*(worker(r) for r in rows))
            for sid, row, res in results:
                if res.get("error"):
                    continue  # leave NULL -> retried on next run
                evidence = {
                    "llm": res,
                    "nearest_base": row.get("nearest_base_name"),
                    "base_km": (
                        round(row["distance_to_military_km"], 1)
                        if row.get("distance_to_military_km") is not None
                        else None
                    ),
                }
                cur.execute(
                    """
                    UPDATE sighting
                    SET military_relation = %s,
                        military_confidence = %s,
                        military_evidence = %s,
                        military_classifier_version = %s,
                        military_classified_at = now()
                    WHERE id = %s
                    """,
                    (
                        res["relation"],
                        res["confidence"],
                        json.dumps(evidence),
                        CLASSIFIER_VERSION,
                        sid,
                    ),
                )
            conn.commit()
            total_done += len(rows)
            rate = total_done / max(time.time() - start, 0.001)
            print(f"  classified {total_done:,} (conc={conc}, {rate:.1f}/s)")

    print(f"  LLM tier complete: {total_done:,} rows")


def apply_mechanical_tiers(conn) -> None:
    """Tier 0, tier 2 (proximity), and the 'none' backfill — all set-based."""
    cur = conn.cursor()

    # Tier 0: military source (none in current data, but future-proof).
    cur.execute(
        """
        UPDATE sighting SET military_relation='witness_military',
            military_confidence=1.0,
            military_evidence='{"tier":"source"}'::jsonb,
            military_classifier_version=%s, military_classified_at=now()
        WHERE source='MILITARY' AND military_classified_at IS NULL
        """,
        (CLASSIFIER_VERSION,),
    )
    print(f"  tier0 witness_military (source): {cur.rowcount}")

    # Tier 2: near a base but NO text signal -> mechanical near_installation.
    cur.execute(
        """
        UPDATE sighting SET military_relation='near_installation',
            military_confidence=0.5,
            military_evidence=jsonb_build_object('tier','proximity',
                'nearest_base', nearest_base_name,
                'base_km', round(distance_to_military_km::numeric,1)),
            military_classifier_version=%s, military_classified_at=now()
        WHERE distance_to_military_km <= 10
          AND military_classified_at IS NULL
        """,
        (CLASSIFIER_VERSION,),
    )
    print(f"  tier2 near_installation (proximity): {cur.rowcount}")

    # Everything else considered -> none (so percentages have a clean denominator).
    cur.execute(
        """
        UPDATE sighting SET military_relation='none',
            military_confidence=1.0,
            military_evidence='{"tier":"no_signal"}'::jsonb,
            military_classifier_version=%s, military_classified_at=now()
        WHERE military_classified_at IS NULL
        """,
        (CLASSIFIER_VERSION,),
    )
    print(f"  none (no signal): {cur.rowcount}")
    conn.commit()


async def crosscheck(conn, key: str, base: str, sample: int) -> None:
    """Re-classify a random sample with glm-5.1 and report agreement with the
    stored glm-4.7 labels — a free quality signal before the human audit."""
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute(
        """
        SELECT id, military_relation, metadata->>'full_text' AS full_text
        FROM sighting
        WHERE military_evidence->>'llm' IS NOT NULL
        ORDER BY random() LIMIT %s
        """,
        (sample,),
    )
    rows = cur.fetchall()
    if not rows:
        print("  no LLM-classified rows to cross-check yet")
        return
    agree = 0
    headline_agree = 0
    async with httpx.AsyncClient() as client:
        sem = asyncio.Semaphore(8)

        async def check(row):
            async with sem:
                return row, await classify_text(
                    client, key, base, "glm-5.1", row["full_text"] or ""
                )

        for row, res in await asyncio.gather(*(check(r) for r in rows)):
            if res.get("error"):
                continue
            a, b = row["military_relation"], res["relation"]
            if a == b:
                agree += 1
            headline = {"witness_military", "military_activity"}
            if (a in headline) == (b in headline):
                headline_agree += 1
    n = len(rows)
    print(f"\nCross-check (glm-5.1 vs stored glm-4.7), n={n}:")
    print(f"  exact-label agreement:    {100 * agree / n:.1f}%")
    print(f"  headline (mil vs not):    {100 * headline_agree / n:.1f}%")


def export_audit(conn, sample: int) -> None:
    """Write a human-audit file: stratified sample with text + label + evidence."""
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    out = os.path.join(PROJECT_ROOT, "qa-results", "military_audit.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    per = max(1, sample // 4)
    lines = ["# Military classification — manual audit sample\n"]
    for rel in ("witness_military", "military_activity", "mentions_military", "none"):
        cur.execute(
            """
            SELECT city, state, military_confidence,
                   military_evidence->'llm'->>'evidence' AS evidence,
                   left(metadata->>'full_text', 400) AS text
            FROM sighting
            WHERE military_relation = %s AND military_evidence->>'llm' IS NOT NULL
            ORDER BY random() LIMIT %s
            """,
            (rel, per),
        )
        rows = cur.fetchall()
        lines.append(f"\n## {rel}  ({len(rows)} sampled)\n")
        for r in rows:
            loc = f"{r['city'] or '?'}, {r['state'] or '?'}"
            lines.append(
                f"- **{loc}** (conf {r['military_confidence']:.2f}) — "
                f"evidence: _{r['evidence']}_\n  > {(r['text'] or '').strip()}\n"
            )
    with open(out, "w") as f:
        f.write("".join(lines))
    print(f"  wrote audit sample -> {out}")


def summary(conn) -> None:
    cur = conn.cursor()
    cur.execute(
        "SELECT military_relation, count(*) FROM sighting "
        "GROUP BY military_relation ORDER BY 2 DESC"
    )
    print("\nFinal distribution:")
    for rel, n in cur.fetchall():
        print(f"  {rel or 'NULL'}: {n:,}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--mechanical-only", action="store_true",
                    help="skip the LLM tier (proximity + none backfill only)")
    ap.add_argument("--crosscheck", type=int, metavar="N",
                    help="re-classify N random rows with glm-5.1, report agreement")
    ap.add_argument("--audit", type=int, metavar="N",
                    help="export an N-row stratified audit sample, then exit")
    args = ap.parse_args()

    key, base, model = load_ai_config()
    if not key:
        print("FATAL: AI_API_KEY not found in .env")
        return 1

    if args.calibrate:
        asyncio.run(calibrate(key, base, model))
        return 0

    conn = psycopg2.connect(resolve_dsn())

    if args.crosscheck:
        asyncio.run(crosscheck(conn, key, base, args.crosscheck))
        conn.close()
        return 0
    if args.audit:
        export_audit(conn, args.audit)
        conn.close()
        return 0
    if not args.mechanical_only:
        limits = read_limits()
        print(f"Classifying LLM candidates (model={model}, conc={limits['concurrency']})...")
        asyncio.run(run_batch(conn, key, base, model, limits))

    print("Applying mechanical tiers...")
    apply_mechanical_tiers(conn)
    summary(conn)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
