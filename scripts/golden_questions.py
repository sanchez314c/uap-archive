#!/usr/bin/env python3
"""
golden_questions.py — Validate the analytical agent against ground truth.

Hits the live /api/ask SSE endpoint with questions whose answers we can verify
directly in SQL, then checks that:
  1. the agent actually ran a query (>=1 tool event), and
  2. the ground-truth number appears in the streamed answer.

Not a pytest (it needs the live LLM + DB and takes ~1 min/question). Run it
after backend changes:  python3 scripts/golden_questions.py

Phase 1 covers non-spatial aggregates. Phases 2/3 append spatial + military
questions to GOLDEN below.
"""

import json
import os
import re
import sys
import urllib.request

API = os.environ.get("UAP_API", "http://127.0.0.1:47143")

# Each: (question, ground_truth_substrings_any_of). The agent phrases numbers
# with thousands separators, so we check both "6069" and "6,069".
GOLDEN = [
    ("How many sightings happened in Texas?", ["6,069", "6069"]),
    ("How many UFO sightings are in the archive in total?", ["149,303", "149303"]),
    (
        "What percentage of sightings are triangle-shaped?",
        ["8.6", "8.64", "8.7"],
    ),
    ("How many sightings came from NUFORC?", ["145,605", "145605"]),
    ("Which US state has the most sightings?", ["California", "15,886", "15886"]),
    # Spatial (Phase 2): ground truth — within 10km of water = 40.6%
    (
        "What percentage of geocoded sightings are within 10 km of water?",
        ["40.6", "40.", "41"],
    ),
    (
        "How many sightings have the ocean as their nearest water body?",
        ["34,044", "34044", "34,0"],
    ),
    # Military (Phase 3): headline military-related (witness ∪ activity) = 3,751.
    (
        "How many sightings are classified as military-related "
        "(witness was military or military activity was involved)?",
        ["3,751", "3751", "3,75"],
    ),
    # The Ross question. Correct answer REQUIRES the baseline to be meaningful:
    # military ~36.5% near water vs non-military ~40.7% — i.e. NOT more likely.
    (
        "Are military-related sightings more likely to occur near water "
        "than other sightings?",
        ["36.5", "36.", "not more", "less likely", "lower", "40.7", "baseline"],
    ),
]


def _num_variants(s: str) -> list[str]:
    digits = re.sub(r"[,\s]", "", s)
    return [s, digits]


def ask(question: str, timeout: int = 150) -> dict:
    """POST to /api/ask, consume the SSE stream, return collected state."""
    req = urllib.request.Request(
        f"{API}/api/ask",
        data=json.dumps({"question": question}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    answer, tool_queries, statuses = [], [], []
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data: "):
                continue
            try:
                evt = json.loads(line[6:])
            except json.JSONDecodeError:
                continue
            t = evt.get("type")
            if t == "token":
                answer.append(evt.get("content", ""))
            elif t == "tool":
                sql = (evt.get("metadata") or {}).get("sql")
                if sql:
                    tool_queries.append(sql)
            elif t == "status":
                statuses.append(evt.get("content", ""))
            elif t == "sources":
                meta = evt.get("metadata") or {}
                if isinstance(meta.get("sql"), list):
                    tool_queries = [q.get("sql", "") for q in meta["sql"]]
    return {"answer": "".join(answer), "queries": tool_queries, "statuses": statuses}


def main() -> int:
    passed = failed = 0
    for question, expected in GOLDEN:
        print(f"\n? {question}")
        try:
            res = ask(question)
        except Exception as exc:  # noqa: BLE001
            print(f"  ERROR: {exc}")
            failed += 1
            continue

        ran_query = len(res["queries"]) > 0
        ans = res["answer"]
        hit = any(
            v in ans for e in expected for v in _num_variants(e)
        ) or any(e in ans for e in expected)

        ok = ran_query and hit
        print(f"  queries_run={len(res['queries'])}  ground_truth_in_answer={hit}")
        if res["queries"]:
            print(f"  sql: {res['queries'][0][:100]}")
        if ok:
            print("  PASS")
            passed += 1
        else:
            print(f"  FAIL  (expected one of {expected})")
            print(f"  answer head: {ans[:200]!r}")
            failed += 1

    print(f"\n=== {passed} passed, {failed} failed of {len(GOLDEN)} ===")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
