#!/usr/bin/env python3
"""
07_companion_gen.py — Generate document metadata (title, summary, entities) via LLM.

For each OCR'd PDF asset:
  1. Extract first 2000 chars of text
  2. Send to LLM (OpenAI-compatible API) for structured extraction
  3. Parse: title, summary, entities, topics, dates, locations
  4. Update asset table: title, summary, metadata JSONB
  5. Save companion JSON sidecar file alongside each PDF

Requires: pip install openai psycopg2-binary fitz (pymupdf)
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import fitz  # PyMuPDF
import psycopg2

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)

# Default to Z.AI endpoint; override via env
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_API_KEY = os.environ.get("LLM_API_KEY", os.environ.get("OPENAI_API_KEY", ""))
LLM_MODEL = os.environ.get("LLM_MODEL", "gpt-4o-mini")

EXTRACTION_PROMPT = """You are analyzing a government document related to UAP/UFO research.
Given the following text excerpt from the document, extract structured metadata.

Return ONLY valid JSON with these fields:
{
  "title": "Document title (infer from content if not stated)",
  "summary": "2-3 sentence summary of the document's content and significance",
  "entities": {
    "people": ["List of named people"],
    "organizations": ["List of organizations, agencies, programs"],
    "programs": ["Specific program names like AATIP, AAWSAP, Blue Book, etc."]
  },
  "topics": ["3-5 topic tags"],
  "dates_mentioned": ["YYYY-MM-DD or YYYY format dates found in text"],
  "locations_mentioned": ["Geographic locations mentioned"]
}

Document text:
---
{text}
---"""


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def extract_text_head(pdf_path, max_chars=2000):
    """Extract first N chars from PDF via PyMuPDF."""
    try:
        doc = fitz.open(pdf_path)
        text = ""
        for page in doc:
            text += page.get_text()
            if len(text) >= max_chars:
                break
        doc.close()
        return text[:max_chars].strip()
    except Exception as e:
        log(f"  text extraction failed: {e}")
        return None


def call_llm(text, retries=3):
    """Send text to LLM and parse structured JSON response with retry."""
    try:
        from openai import OpenAI
    except ImportError:
        log("ERROR: openai package not installed. Run: pip install openai")
        sys.exit(1)

    client = OpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY)

    prompt = EXTRACTION_PROMPT.replace("{text}", text)

    for attempt in range(retries):
        try:
            response = client.chat.completions.create(
                model=LLM_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=1000,
            )
            raw = response.choices[0].message.content
            content = (raw or "").strip()

            # Strip markdown code fences if present
            if content.startswith("```"):
                lines = content.split("\n")
                lines = [line for line in lines if not line.startswith("```")]
                content = "\n".join(lines)

            return json.loads(content)
        except json.JSONDecodeError as e:
            log(f"  LLM response not valid JSON: {e}")
            return None
        except Exception as e:
            if "429" in str(e) or "rate" in str(e).lower():
                wait = (attempt + 1) * 5
                log(f"  Rate limited, waiting {wait}s...")
                time.sleep(wait)
                continue
            log(f"  LLM call failed: {e}")
            return None
    return None


def update_asset(conn, asset_id, extracted):
    """Update asset table with extracted metadata, including date if found."""
    title = extracted.get("title")
    summary = extracted.get("summary")

    # Try to extract a date from dates_mentioned
    date_est = None
    date_prec = None
    dates_mentioned = extracted.get("dates_mentioned", [])
    if dates_mentioned:
        for d in dates_mentioned:
            if isinstance(d, str):
                # Try YYYY-MM-DD
                m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", d)
                if m:
                    try:
                        from datetime import date as dt_date

                        date_est = dt_date(
                            int(m.group(1)), int(m.group(2)), int(m.group(3))
                        )
                        date_prec = "exact"
                        break
                    except ValueError:
                        pass
                # Try YYYY
                m = re.match(r"^(\d{4})$", d)
                if m:
                    year = int(m.group(1))
                    if 1940 <= year <= 2026:
                        from datetime import date as dt_date

                        date_est = dt_date(year, 1, 1)
                        date_prec = "year"

    # Merge into metadata JSONB
    companion_data = {
        "entities": extracted.get("entities", {}),
        "topics": extracted.get("topics", []),
        "dates_mentioned": dates_mentioned,
        "locations_mentioned": extracted.get("locations_mentioned", []),
        "companion_generated_at": datetime.now().isoformat(),
    }

    cur = conn.cursor()
    if date_est:
        cur.execute(
            """
            UPDATE asset
            SET title = COALESCE(%s, title),
                summary = COALESCE(%s, summary),
                date_estimated = COALESCE(date_estimated, %s),
                date_precision = COALESCE(NULLIF(date_precision, 'unknown'), %s),
                metadata = metadata || %s::jsonb,
                updated_at = NOW()
            WHERE id = %s
            """,
            (title, summary, date_est, date_prec, json.dumps(companion_data), asset_id),
        )
    else:
        cur.execute(
            """
            UPDATE asset
            SET title = COALESCE(%s, title),
                summary = COALESCE(%s, summary),
                metadata = metadata || %s::jsonb,
                updated_at = NOW()
            WHERE id = %s
            """,
            (title, summary, json.dumps(companion_data), asset_id),
        )
    conn.commit()
    cur.close()


def save_companion_json(pdf_path, extracted):
    """Save JSON sidecar file alongside the PDF."""
    companion_path = Path(pdf_path).with_suffix(".companion.json")
    companion_path.write_text(
        json.dumps(extracted, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return str(companion_path)


def main():
    ap = argparse.ArgumentParser(
        description="Generate document companion metadata via LLM"
    )
    ap.add_argument(
        "--limit", type=int, default=0, help="Max documents to process (0=all)"
    )
    ap.add_argument(
        "--dry-run", action="store_true", help="Extract text only, don't call LLM"
    )
    ap.add_argument(
        "--delay",
        type=float,
        default=0.5,
        help="Seconds between LLM calls (rate limit)",
    )
    args = ap.parse_args()

    if not LLM_API_KEY and not args.dry_run:
        log("ERROR: Set LLM_API_KEY or OPENAI_API_KEY environment variable")
        sys.exit(1)

    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    # Find PDFs with OCR done but no companion metadata yet
    query = """
        SELECT a.id, a.original_path, a.filename
        FROM asset a
        WHERE a.asset_type = 'pdf'
          AND a.ocr_status = 'done'
          AND (a.metadata->>'companion_generated_at') IS NULL
        ORDER BY a.file_size_bytes ASC
    """
    if args.limit:
        query += f" LIMIT {args.limit}"

    cur.execute(query)
    rows = cur.fetchall()
    cur.close()

    log(f"Found {len(rows)} PDFs ready for companion generation")
    if not rows:
        log("Nothing to process")
        conn.close()
        return

    ok = fail = 0

    for i, (asset_id, pdf_path, filename) in enumerate(rows, 1):
        if not os.path.exists(pdf_path):
            log(f"  [{i}/{len(rows)}] MISSING: {filename}")
            fail += 1
            continue

        text = extract_text_head(pdf_path)
        if not text or len(text) < 50:
            log(f"  [{i}/{len(rows)}] SKIP (insufficient text): {filename}")
            fail += 1
            continue

        if args.dry_run:
            log(f"  [{i}/{len(rows)}] DRY RUN: {filename} ({len(text)} chars)")
            continue

        extracted = call_llm(text)
        if not extracted:
            fail += 1
            continue

        update_asset(conn, asset_id, extracted)
        save_companion_json(pdf_path, extracted)
        ok += 1

        title = extracted.get("title", "?")[:60]
        log(f'  [{i}/{len(rows)}] {filename} -> "{title}"')

        if args.delay > 0:
            time.sleep(args.delay)

    log(f"DONE processed={ok} failed={fail}")
    conn.close()


if __name__ == "__main__":
    main()
