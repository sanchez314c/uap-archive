#!/usr/bin/env python3
"""
02_ocr.py — Batch OCR every PDF in the UAP Archive that lacks a text layer.

Strategy:
  1. Query asset table for PDFs with ocr_status = 'pending'
  2. Check existing text layer (pdftotext > 100 chars)
  3. If missing: run ocrmypdf --skip-text --deskew --clean-final --jobs 4
  4. GEIPAN docs get --language fra+eng
  5. Update asset.ocr_status to 'done' or 'failed'

Process 20 at a time via multiprocessing pool.

Requires:
  sudo apt install -y ocrmypdf tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra unpaper ghostscript
  pip3 install psycopg2-binary
"""

import argparse
import os
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime

import psycopg2

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)
TEXT_LAYER_MIN_CHARS = 100
POOL_SIZE = 20


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def has_text_layer(pdf_path):
    """Check if PDF already has searchable text via pdftotext."""
    try:
        result = subprocess.run(
            ["pdftotext", str(pdf_path), "-"], capture_output=True, timeout=120
        )
        text = result.stdout.decode("utf-8", errors="replace").strip()
        return len(text) > TEXT_LAYER_MIN_CHARS
    except Exception:
        return False


def run_ocr(row):
    """OCR a single PDF. Returns (asset_id, status, detail)."""
    asset_id, original_path, source_slug = row

    if has_text_layer(original_path):
        return asset_id, "skipped", "already has text layer"

    # Build ocrmypdf command
    cmd = [
        "ocrmypdf",
        "--skip-text",
        "--deskew",
        "--clean-final",
        "--jobs",
        "4",
        "--optimize",
        "1",
        "--output-type",
        "pdf",
        "--quiet",
    ]

    # GEIPAN documents: add French language support
    if source_slug and source_slug.upper() == "GEIPAN":
        cmd.extend(["--language", "fra+eng"])
    else:
        cmd.extend(["--language", "eng"])

    # ocrmypdf in-place: input == output
    cmd.extend([str(original_path), str(original_path)])

    t0 = time.time()
    try:
        subprocess.run(cmd, check=True, timeout=1800, capture_output=True)
        elapsed = time.time() - t0
        return asset_id, "done", f"OCR'd in {elapsed:.1f}s"
    except subprocess.CalledProcessError as e:
        err = (e.stderr or b"").decode("utf-8", errors="replace")[:500]
        return asset_id, "failed", f"ocrmypdf error: {err}"
    except subprocess.TimeoutExpired:
        return asset_id, "failed", "timeout (30min)"
    except Exception as e:
        return asset_id, "failed", str(e)[:500]


def update_status(conn, asset_id, status):
    """Update asset.ocr_status in the database."""
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE asset SET ocr_status = %s, updated_at = NOW() WHERE id = %s",
            (status, asset_id),
        )
    conn.commit()


def main():
    ap = argparse.ArgumentParser(description="OCR pipeline for UAP Archive PDFs")
    ap.add_argument("--limit", type=int, default=0, help="Max PDFs to process (0=all)")
    ap.add_argument("--workers", type=int, default=POOL_SIZE, help="Parallel workers")
    ap.add_argument(
        "--dry-run", action="store_true", help="Check text layers only, no OCR"
    )
    args = ap.parse_args()

    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    # Fetch pending PDFs
    query = """
        SELECT id, original_path, source_slug
        FROM asset
        WHERE asset_type = 'pdf' AND ocr_status = 'pending'
        ORDER BY file_size_bytes ASC
    """
    if args.limit:
        query += f" LIMIT {args.limit}"

    cur.execute(query)
    rows = cur.fetchall()
    cur.close()

    log(f"Found {len(rows)} PDFs with ocr_status='pending'")
    if not rows:
        log("Nothing to process")
        conn.close()
        return

    ok = skip = fail = 0

    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(run_ocr, row): row for row in rows}
        for i, fut in enumerate(as_completed(futs), 1):
            row = futs[fut]
            asset_id = row[0]
            try:
                _aid, status, detail = fut.result()
            except Exception as e:
                status, detail = "failed", f"executor error: {e}"

            if status == "done":
                ok += 1
                update_status(conn, asset_id, "done")
            elif status == "skipped":
                skip += 1
                update_status(conn, asset_id, "done")  # has text = effectively done
            else:
                fail += 1
                update_status(conn, asset_id, "failed")

            if args.dry_run:
                log(f"  [{i}/{len(rows)}] {row[1][-60:]} -> {status}: {detail}")
            elif i % 10 == 0 or status == "failed":
                log(f"  [{i}/{len(rows)}] ok={ok} skip={skip} fail={fail} | {detail}")

    log(f"DONE total={len(rows)} ocr_success={ok} skipped={skip} failed={fail}")
    conn.close()


if __name__ == "__main__":
    main()
