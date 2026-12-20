#!/usr/bin/env python3
"""
01b_index_nara.py — NARA ZIP Central Directory Indexer

Reads the central directory of every .zip under the NARA collection tree.
Inserts entries into nara_zip_entry (upsert on zip_path+entry_path).
Does NOT decompress anything — fast metadata-only scan.
"""

import os
import time
import zipfile
from collections import defaultdict
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values

# ── Config ──────────────────────────────────────────────────────────────
NARA_ROOT = Path(
    "/home/user/RAID/Personal-Files/UAP-Files/government-sources/NARA"
)
DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)
BATCH_SIZE = 2000

# ── DB Setup ────────────────────────────────────────────────────────────
# Table already exists with created_at (not indexed_at). Match the existing schema.
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS nara_zip_entry (
    id              UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    zip_path        TEXT NOT NULL,
    entry_path      TEXT NOT NULL,
    compressed_size BIGINT,
    uncompressed_size BIGINT,
    file_type       TEXT,
    nara_series     TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(zip_path, entry_path)
);

CREATE INDEX IF NOT EXISTS idx_nara_zip_entry_series ON nara_zip_entry(nara_series);
CREATE INDEX IF NOT EXISTS idx_nara_zip_entry_file_type ON nara_zip_entry(file_type);
CREATE INDEX IF NOT EXISTS idx_nara_zip_entry_zip_path ON nara_zip_entry(zip_path);
"""

UPSERT_SQL = """
INSERT INTO nara_zip_entry (zip_path, entry_path, compressed_size, uncompressed_size, file_type, nara_series)
VALUES %s
ON CONFLICT (zip_path, entry_path) DO UPDATE SET
    compressed_size = EXCLUDED.compressed_size,
    uncompressed_size = EXCLUDED.uncompressed_size,
    file_type = EXCLUDED.file_type,
    nara_series = EXCLUDED.nara_series
"""


def get_file_type(filename: str) -> str:
    """Extract file type from extension, lowercased."""
    ext = Path(filename).suffix.lower()
    if ext:
        return ext.lstrip(".")
    return "unknown"


def extract_nara_series(zip_path: str) -> str | None:
    """Extract NARA series ID from the ZIP filename.

    ZIPs are named like 597821.zip, 542184.zip, etc.
    Split ZIPs: 597821-images-1.zip, 597821-pdfs-2.zip -> series 597821
    Top-level ZIPs: NARA-DoD-UAP-Records-493468580.zip -> series 493468580
    """
    basename = Path(zip_path).stem

    # Pure numeric filename = series ID directly
    if basename.isdigit():
        return basename

    # Split archives: 597821-images-1, 597821-pdfs-2 -> leading numeric portion
    import re

    split_match = re.match(r"^(\d{5,})-", basename)
    if split_match:
        return split_match.group(1)

    # Descriptive names: NARA-DoD-UAP-Records-493468580 -> trailing numeric
    parts = basename.split("-")
    for part in reversed(parts):
        if part.isdigit() and len(part) >= 5:
            return part

    return None


def find_all_zips(root: Path) -> list[Path]:
    """Recursively find all .zip files under root."""
    zips = []
    for dirpath, _, filenames in os.walk(root):
        for fn in filenames:
            if fn.lower().endswith(".zip"):
                zips.append(Path(dirpath) / fn)
    return sorted(zips)


def index_zip(zip_path: Path, conn) -> tuple[int, dict[str, int], int]:
    """Index a single ZIP file. Returns (entry_count, type_counts, total_uncompressed)."""
    entries = []
    seen_paths = set()  # Dedupe within a single ZIP (some have duplicate entry names)
    type_counts: dict[str, int] = defaultdict(int)
    total_uncompressed = 0
    zip_str = str(zip_path)
    series = extract_nara_series(zip_str)

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for info in zf.infolist():
                # Skip directories
                if info.is_dir():
                    continue

                # Dedupe: some ZIPs have duplicate entry names
                if info.filename in seen_paths:
                    continue
                seen_paths.add(info.filename)

                ftype = get_file_type(info.filename)
                type_counts[ftype] += 1
                total_uncompressed += info.file_size

                entries.append(
                    (
                        zip_str,
                        info.filename,
                        info.compress_size,
                        info.file_size,
                        ftype,
                        series,
                    )
                )

                # Batch insert
                if len(entries) >= BATCH_SIZE:
                    with conn.cursor() as cur:
                        execute_values(cur, UPSERT_SQL, entries)
                    conn.commit()
                    entries.clear()

        # Flush remaining
        if entries:
            with conn.cursor() as cur:
                execute_values(cur, UPSERT_SQL, entries)
            conn.commit()

    except zipfile.BadZipFile:
        print(f"  CORRUPTION DETECTED: {zip_path} — BadZipFile, skipping")
        conn.rollback()
    except Exception as e:
        print(f"  CORRUPTION DETECTED: {zip_path} — {type(e).__name__}: {e}")
        conn.rollback()

    return (
        len(type_counts) and sum(type_counts.values()) or 0,
        type_counts,
        total_uncompressed,
    )


def format_size(size_bytes) -> str:
    """Human-readable size."""
    size_bytes = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(size_bytes) < 1024.0:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} PB"


def main():
    print("=" * 70)
    print("NARA ZIP CENTRAL DIRECTORY INDEXER")
    print("=" * 70)
    print(f"Root: {NARA_ROOT}")
    print()

    # Connect
    print("ANALYZING... Connecting to database")
    conn = psycopg2.connect(DB_DSN)

    # Create table if needed
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
    conn.commit()
    print("  Table nara_zip_entry ready")

    # Find ZIPs
    print(f"\nANALYZING... Scanning for ZIP files under {NARA_ROOT}")
    zips = find_all_zips(NARA_ROOT)
    print(f"  Found {len(zips)} ZIP files")
    print()

    # Process
    total_entries = 0
    total_uncompressed = 0
    global_type_counts: dict[str, int] = defaultdict(int)
    corrupted = []
    start_time = time.time()

    for i, zip_path in enumerate(zips, 1):
        rel = zip_path.relative_to(NARA_ROOT)
        size = zip_path.stat().st_size
        print(f"ABSORBING... [{i}/{len(zips)}] {rel} ({format_size(size)})")

        count, type_counts, uncompressed = index_zip(zip_path, conn)

        if count == 0 and not type_counts:
            corrupted.append(str(zip_path))
        else:
            total_entries += count
            total_uncompressed += uncompressed
            for ftype, cnt in type_counts.items():
                global_type_counts[ftype] += cnt

    elapsed = time.time() - start_time

    # Summary
    print()
    print("=" * 70)
    print("INDEXING COMPLETE")
    print("=" * 70)
    print(f"  ZIPs processed:      {len(zips)}")
    print(f"  ZIPs corrupted:      {len(corrupted)}")
    print(f"  Total entries:       {total_entries:,}")
    print(f"  Total uncompressed:  {format_size(total_uncompressed)}")
    print(f"  Elapsed:             {elapsed:.1f}s")
    print()

    # Type breakdown
    print("FILE TYPE BREAKDOWN:")
    for ftype, cnt in sorted(global_type_counts.items(), key=lambda x: -x[1]):
        print(f"  .{ftype:12s}  {cnt:>10,}")
    print()

    # Series breakdown
    print("SERIES BREAKDOWN:")
    with conn.cursor() as cur:
        cur.execute("""
            SELECT nara_series, COUNT(*), SUM(uncompressed_size)
            FROM nara_zip_entry
            WHERE nara_series IS NOT NULL
            GROUP BY nara_series
            ORDER BY COUNT(*) DESC
        """)
        for series, cnt, size in cur.fetchall():
            print(
                f"  Series {series:15s}  {cnt:>10,} entries  ({format_size(size or 0)})"
            )
    print()

    if corrupted:
        print("CORRUPTED ZIPs (skipped):")
        for z in corrupted:
            print(f"  {z}")
        print()

    # DB row count verify
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM nara_zip_entry")
        db_count = cur.fetchone()[0]
    print(f"DB VERIFICATION: {db_count:,} rows in nara_zip_entry")

    conn.close()
    print()
    print("PROTOCOL COMPLETE")
    print("END OF LINE.")


if __name__ == "__main__":
    main()
