#!/usr/bin/env python3
"""
11_pdf_thumbnails.py — Render page 1 of every PDF asset to a PNG thumbnail.

Strategy:
  1. Query asset table for asset_type='pdf'
  2. Skip assets whose metadata.thumbnail_path already points at a real file
     (idempotent; --force regenerates)
  3. Render page 1 via poppler: pdftoppm -png -f 1 -l 1 -scale-to N -singlefile
  4. Write to data/doc_thumbs/{asset_id}.png
  5. Update asset.metadata.thumbnail_path

Served by GET /api/docs/{id}/thumbnail (backend/routers/docs.py), which
reads metadata.thumbnail_path. data/ is in file_server._ALLOWED_ROOTS.

Requires: poppler-utils (pdftoppm), psycopg2-binary.

Usage:
  python3 scripts/11_pdf_thumbnails.py            # generate missing
  python3 scripts/11_pdf_thumbnails.py --force    # regenerate all
  python3 scripts/11_pdf_thumbnails.py --limit 10 # first 10 only
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import psycopg2

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THUMB_DIR = os.path.join(PROJECT_ROOT, "data", "doc_thumbs")
RENDER_TIMEOUT_S = 60


def resolve_dsn() -> str:
    """DATABASE_URL from env, then project .env, then local default."""
    dsn = os.environ.get("DATABASE_URL")
    if dsn:
        return dsn
    try:
        with open(os.path.join(PROJECT_ROOT, ".env")) as f:
            match = re.search(r"^DATABASE_URL=(.+)$", f.read(), re.M)
            if match:
                return match.group(1).strip()
    except OSError:
        pass
    return "postgresql://postgres@localhost:5432/uap_archive"


def needs_thumbnail(metadata: dict | None, force: bool, isfile=os.path.isfile) -> bool:
    """True when an asset still needs a thumbnail rendered."""
    if force:
        return True
    thumb = (metadata or {}).get("thumbnail_path")
    return not (thumb and isfile(thumb))


def build_cmd(src_pdf: str, out_prefix: str, scale: int) -> list[str]:
    """pdftoppm invocation: page 1 only, -singlefile drops the page suffix."""
    return [
        "pdftoppm", "-png", "-f", "1", "-l", "1",
        "-scale-to", str(scale), "-singlefile",
        src_pdf, out_prefix,
    ]


def render_one(job: tuple[str, str, int]) -> tuple[str, str, str]:
    """Worker: render page 1. Returns (asset_id, thumb_path_or_empty, error)."""
    asset_id, src_pdf, scale = job
    out_prefix = os.path.join(THUMB_DIR, asset_id)
    out_path = out_prefix + ".png"
    try:
        result = subprocess.run(
            build_cmd(src_pdf, out_prefix, scale),
            capture_output=True,
            timeout=RENDER_TIMEOUT_S,
        )
        if result.returncode != 0:
            return asset_id, "", (result.stderr or b"").decode()[:200]
        if not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
            return asset_id, "", "pdftoppm produced no output"
        return asset_id, out_path, ""
    except subprocess.TimeoutExpired:
        return asset_id, "", f"timeout after {RENDER_TIMEOUT_S}s"
    except Exception as exc:  # corrupt PDFs throw all kinds of things
        return asset_id, "", str(exc)[:200]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="regenerate existing")
    parser.add_argument("--limit", type=int, default=0, help="max PDFs to process")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--scale", type=int, default=640, help="long-edge pixels")
    args = parser.parse_args()

    os.makedirs(THUMB_DIR, exist_ok=True)

    conn = psycopg2.connect(resolve_dsn())
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(
        "SELECT id::text, canonical_path, original_path, metadata "
        "FROM asset WHERE asset_type='pdf' ORDER BY created_at"
    )
    rows = cur.fetchall()

    jobs = []
    skipped = missing = 0
    for asset_id, canonical, original, metadata in rows:
        if isinstance(metadata, str):
            metadata = json.loads(metadata)
        if not needs_thumbnail(metadata, args.force):
            skipped += 1
            continue
        src = canonical or original
        if not src or not os.path.isfile(src):
            missing += 1
            continue
        jobs.append((asset_id, src, args.scale))
        if args.limit and len(jobs) >= args.limit:
            break

    print(f"{len(rows)} PDFs total | {skipped} already done | "
          f"{missing} missing source | {len(jobs)} to render")
    if not jobs:
        return 0

    start = time.time()
    done = failed = 0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(render_one, j): j[0] for j in jobs}
        for fut in as_completed(futures):
            asset_id, thumb_path, err = fut.result()
            if thumb_path:
                cur.execute(
                    "UPDATE asset SET metadata = COALESCE(metadata, '{}'::jsonb) "
                    "|| jsonb_build_object('thumbnail_path', %s::text), "
                    "updated_at = now() WHERE id = %s::uuid",
                    (thumb_path, asset_id),
                )
                done += 1
            else:
                failed += 1
                print(f"  FAIL {asset_id}: {err}", file=sys.stderr)
            if (done + failed) % 50 == 0:
                print(f"  {done + failed}/{len(jobs)} ({time.time() - start:.0f}s)")

    print(f"Rendered {done} | failed {failed} | {time.time() - start:.0f}s")
    conn.close()
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
