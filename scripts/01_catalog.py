#!/usr/bin/env python3
"""
UAP Archive Catalog Script
Walks the entire UAP document collection, hashes files, extracts metadata,
and inserts into the PostgreSQL asset table.

Usage: python3 01_catalog.py
"""

import hashlib
import json
import os
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values

# ============================================================
# CONFIG
# ============================================================
COLLECTION_ROOT = "/home/user/RAID/Personal-Files/UAP-Files/"
DB_DSN = os.environ.get("DATABASE_URL", "host=localhost dbname=uap_archive user=postgres")
LARGE_ZIP_THRESHOLD = 1 * 1024 * 1024 * 1024  # 1GB - use partial hash above this

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "env"}

# ============================================================
# EXTENSION -> ASSET TYPE MAPPING
# ============================================================
EXT_MAP = {
    # PDF
    ".pdf": "pdf",
    # Video
    ".mp4": "video",
    ".webm": "video",
    ".mkv": "video",
    ".avi": "video",
    ".mov": "video",
    ".wmv": "video",
    ".flv": "video",
    # Image
    ".jpg": "image",
    ".jpeg": "image",
    ".png": "image",
    ".tiff": "image",
    ".tif": "image",
    ".gif": "image",
    ".bmp": "image",
    ".svg": "image",
    ".webp": "image",
    # Data
    ".csv": "data",
    ".json": "data",
    ".jsonl": "data",
    ".geojson": "data",
    ".xlsx": "data",
    ".xls": "data",
    ".tsv": "data",
    ".xml": "data",
    # HTML
    ".html": "html",
    ".htm": "html",
    ".aspx": "html",
    # Zip/Archive
    ".zip": "zip",
    ".tar": "zip",
    ".gz": "zip",
    ".7z": "zip",
    ".rar": "zip",
    # Markdown (converted docs)
    ".md": "markdown",
    # Text
    ".txt": "text",
    ".log": "text",
}

# ============================================================
# SOURCE SLUG MAPPING FROM DIRECTORY PATHS
# ============================================================
# Maps relative path segments under government-sources/ to source slugs
SOURCE_MAP = {
    "AARO-Wayback": "AARO",
    "AARO-Cases": "AARO",
    "CIA-BlackVault": "CIA",
    "CIA-Reading-Room": "CIA",
    "Congressional": "CONGRESS",
    "Deep-Discovery/gov-dorking": "MIXED",
    "Deep-Discovery/edu-papers": "ARXIV",
    "Deep-Discovery/think-tanks": "MIXED",
    "Deep-Discovery/metadata-mining": "MIXED",
    "Deep-Discovery/wayback-sweep": "MIXED",
    "Deep-Discovery/archive-state": "MIXED",
    "DIA": "DIA",
    "DoD": "DOD",
    "DoD-IG": "DOD-IG",
    "DOE": "DOE",
    "DTIC": "DTIC",
    "DVIDS": "DVIDS",
    "FAA": "FAA",
    "FBI-Vault": "FBI",
    "Federal-Register": "FEDERAL-REGISTER",
    "FOIA-gov": "MIXED",
    "International/Australia": "AU-NAA",
    "International/Canada": "CANADA",
    "International/France-GEIPAN": "GEIPAN",
    "International/NewZealand": "NZ-DEFENCE",
    "International/UK-MoD": "UK-MOD",
    "NASA": "NASA",
    "NARA": "NARA",
    "NARA-Guidance": "NARA",
    "Navy-FOIA": "NAVY",
    "NOAA": "NOAA",
    "NRC": "NRC",
    "NSA": "NSA",
    "Archive-Org": "ARCHIVE-ORG",
    "DNI": "DNI",
    "Other": "MIXED",
    "PURSUE": "PURSUE",
    "Zenodo": "MIXED",
    "Wayback": "MIXED",
}


def resolve_source_slug(filepath: str) -> str:
    """Determine source slug from file path."""
    rel = os.path.relpath(filepath, COLLECTION_ROOT)
    parts = rel.split(os.sep)

    # pursue-ufo-files/ special handling
    if parts[0] == "pursue-ufo-files":
        if len(parts) > 1:
            if parts[1] == "pdfs":
                return "PURSUE"
            elif parts[1] == "videos":
                return "DVIDS"
            elif parts[1] == "media":
                return "PURSUE"
        return "PURSUE"

    # UFO-USA/ -> MIXED
    if parts[0] == "UFO-USA":
        return "MIXED"

    # uap-release-01/ -> PURSUE
    if parts[0] == "uap-release-01":
        return "PURSUE"

    # government-sources/<subdir>/...
    if parts[0] == "government-sources" and len(parts) > 1:
        # Try two-level match first (e.g., "Deep-Discovery/gov-dorking")
        if len(parts) > 2:
            two_level = f"{parts[1]}/{parts[2]}"
            if two_level in SOURCE_MAP:
                return SOURCE_MAP[two_level]

        # Single-level match
        if parts[1] in SOURCE_MAP:
            return SOURCE_MAP[parts[1]]

        # Deep-Discovery top-level fallback
        if parts[1] == "Deep-Discovery":
            return "MIXED"

        # International top-level fallback
        if parts[1] == "International":
            return "MIXED"

    return "MIXED"


def sha256_file(filepath: str, file_size: int) -> tuple[str, bool]:
    """
    Compute SHA256 hash.
    For NARA ZIPs over 1GB, use partial hash (first 1MB + size) to avoid
    reading 80GB files. Returns (hash_hex, is_partial).
    """
    is_nara_large_zip = (
        "/NARA/" in filepath
        and filepath.endswith(".zip")
        and file_size > LARGE_ZIP_THRESHOLD
    )

    if is_nara_large_zip:
        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            chunk = f.read(1024 * 1024)  # first 1MB
            h.update(chunk)
        h.update(str(file_size).encode())
        return f"partial:{h.hexdigest()}", True

    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while True:
            chunk = f.read(8192)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest(), False


def get_pdf_page_count(filepath: str) -> int | None:
    """Get page count from PDF via pdfinfo."""
    try:
        result = subprocess.run(
            ["pdfinfo", filepath],
            capture_output=True,
            text=True,
            timeout=30,
        )
        for line in result.stdout.splitlines():
            if line.startswith("Pages:"):
                return int(line.split(":", 1)[1].strip())
    except (subprocess.TimeoutExpired, subprocess.SubprocessError, ValueError):
        pass
    return None


def get_video_duration(filepath: str) -> int | None:
    """Get video duration in seconds via ffprobe."""
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                filepath,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        data = json.loads(result.stdout)
        duration = float(data.get("format", {}).get("duration", 0))
        return int(duration) if duration > 0 else None
    except (subprocess.TimeoutExpired, subprocess.SubprocessError, json.JSONDecodeError, ValueError):
        pass
    return None


def get_asset_type(filepath: str) -> str:
    """Determine asset type from file extension."""
    ext = Path(filepath).suffix.lower()
    if ext in EXT_MAP:
        return EXT_MAP[ext]

    # Files with no extension or weird extensions (wayback captures, etc.)
    basename = os.path.basename(filepath)
    if basename in ("LICENSE", "README", "CHANGELOG", "Makefile"):
        return "text"

    # Check if filename itself hints at type
    lower = basename.lower()
    if any(lower.endswith(x) for x in (".gitignore", ".gitattributes", ".env")):
        return "other"

    # Scripts
    if ext in (".py", ".js", ".sh", ".ts"):
        return "other"

    return "other"


def should_skip(dirpath: str, dirnames: list[str]) -> list[str]:
    """Filter out directories we should skip. Modifies dirnames in-place for os.walk."""
    return [d for d in dirnames if d not in SKIP_DIRS]


def catalog():
    """Main catalog function."""
    print("=" * 70)
    print("UAP ARCHIVE CATALOG")
    print(f"Collection: {COLLECTION_ROOT}")
    print("=" * 70)

    conn = psycopg2.connect(DB_DSN)
    conn.autocommit = False
    cur = conn.cursor()

    # Load source ID map
    cur.execute("SELECT slug, id FROM source")
    source_ids = dict(cur.fetchall())

    # Track stats
    stats = {
        "total_files": 0,
        "inserted": 0,
        "skipped_existing": 0,
        "skipped_error": 0,
        "by_type": defaultdict(int),
        "by_source": defaultdict(int),
        "duplicates": [],  # (sha256, [paths])
        "stubs": [],       # paths under 1KB
        "partial_hashes": 0,
        "total_bytes": 0,
    }

    # Collect all file paths first
    print("\nScanning filesystem...")
    all_files = []
    for dirpath, dirnames, filenames in os.walk(COLLECTION_ROOT):
        dirnames[:] = should_skip(dirpath, dirnames)
        for fname in filenames:
            fpath = os.path.join(dirpath, fname)
            all_files.append(fpath)

    print(f"Found {len(all_files)} files")
    print("\nProcessing files...\n")

    # Track hashes to detect duplicates
    hash_to_paths = defaultdict(list)

    # Process in batches for efficiency
    batch = []
    batch_size = 100
    start_time = time.time()

    for i, fpath in enumerate(all_files):
        stats["total_files"] += 1

        # Progress
        if (i + 1) % 200 == 0 or i == len(all_files) - 1:
            elapsed = time.time() - start_time
            rate = (i + 1) / elapsed if elapsed > 0 else 0
            remaining = (len(all_files) - i - 1) / rate if rate > 0 else 0
            print(
                f"  [{i+1}/{len(all_files)}] "
                f"{rate:.1f} files/sec, "
                f"~{remaining:.0f}s remaining, "
                f"{stats['inserted']} inserted, "
                f"{stats['skipped_existing']} existing"
            )

        try:
            file_size = os.path.getsize(fpath)
            stats["total_bytes"] += file_size
        except OSError as e:
            print(f"  ERROR reading {fpath}: {e}")
            stats["skipped_error"] += 1
            continue

        # Stub detection
        if file_size < 1024:
            stats["stubs"].append(fpath)

        # Determine type and source
        asset_type = get_asset_type(fpath)
        source_slug = resolve_source_slug(fpath)
        stats["by_type"][asset_type] += 1
        stats["by_source"][source_slug] += 1

        # Hash
        try:
            file_hash, is_partial = sha256_file(fpath, file_size)
            if is_partial:
                stats["partial_hashes"] += 1
        except OSError as e:
            print(f"  ERROR hashing {fpath}: {e}")
            stats["skipped_error"] += 1
            continue

        # Track for duplicate detection
        hash_to_paths[file_hash].append(fpath)

        # Extract type-specific metadata
        page_count = None
        duration_seconds = None
        metadata = {}

        if asset_type == "pdf":
            page_count = get_pdf_page_count(fpath)

        if asset_type == "video":
            duration_seconds = get_video_duration(fpath)

        if is_partial:
            metadata["hash_method"] = "partial_1mb"
            metadata["note"] = "Large NARA ZIP, partial hash (first 1MB + file size)"

        # Set processing status
        processing_status = "cataloged"
        ocr_status = "pending"
        if asset_type in ("video", "zip", "data", "other", "markdown", "text"):
            ocr_status = "not_applicable"
        if asset_type == "image":
            ocr_status = "not_applicable"

        source_id = source_ids.get(source_slug)

        batch.append((
            fpath,                          # original_path
            os.path.basename(fpath),        # filename
            file_hash,                      # file_sha256
            source_id,                      # source_id
            source_slug,                    # source_slug
            asset_type,                     # asset_type
            file_size,                      # file_size_bytes
            page_count,                     # page_count
            duration_seconds,               # duration_seconds
            ocr_status,                     # ocr_status
            processing_status,              # processing_status
            json.dumps(metadata) if metadata else "{}",  # metadata
        ))

        # Flush batch
        if len(batch) >= batch_size:
            inserted = flush_batch(cur, conn, batch, stats)
            batch = []

    # Final flush
    if batch:
        flush_batch(cur, conn, batch, stats)

    # Update source document counts
    print("\nUpdating source document counts...")
    cur.execute("""
        UPDATE source s SET document_count = sub.cnt
        FROM (
            SELECT source_slug, COUNT(*) as cnt
            FROM asset
            GROUP BY source_slug
        ) sub
        WHERE s.slug = sub.source_slug
    """)
    conn.commit()

    # Find duplicates (same hash, multiple paths)
    for h, paths in hash_to_paths.items():
        if len(paths) > 1 and not h.startswith("partial:"):
            stats["duplicates"].append((h, paths))

    elapsed = time.time() - start_time

    # ============================================================
    # REPORT
    # ============================================================
    print("\n" + "=" * 70)
    print("CATALOG COMPLETE")
    print("=" * 70)

    print(f"\nTotal files scanned:     {stats['total_files']}")
    print(f"Inserted:                {stats['inserted']}")
    print(f"Skipped (existing):      {stats['skipped_existing']}")
    print(f"Skipped (error):         {stats['skipped_error']}")
    print(f"Partial hashes (NARA):   {stats['partial_hashes']}")
    print(f"Total size:              {stats['total_bytes'] / (1024**3):.2f} GB")
    print(f"Time:                    {elapsed:.1f}s")

    print(f"\n--- BY TYPE ---")
    for t, c in sorted(stats["by_type"].items(), key=lambda x: -x[1]):
        print(f"  {t:12s}  {c}")

    print(f"\n--- BY SOURCE ---")
    for s, c in sorted(stats["by_source"].items(), key=lambda x: -x[1]):
        print(f"  {s:18s}  {c}")

    print(f"\n--- DUPLICATES ({len(stats['duplicates'])} sets) ---")
    for h, paths in stats["duplicates"][:20]:
        print(f"  SHA256: {h[:16]}...")
        for p in paths:
            print(f"    {p}")
    if len(stats["duplicates"]) > 20:
        print(f"  ... and {len(stats['duplicates']) - 20} more duplicate sets")

    print(f"\n--- STUBS (<1KB): {len(stats['stubs'])} files ---")
    for p in stats["stubs"][:20]:
        size = os.path.getsize(p) if os.path.exists(p) else 0
        print(f"  [{size}B] {p}")
    if len(stats["stubs"]) > 20:
        print(f"  ... and {len(stats['stubs']) - 20} more stubs")

    conn.close()
    print(f"\nEND OF LINE.")


def flush_batch(cur, conn, batch: list, stats: dict) -> int:
    """Insert a batch of assets via upsert. Returns count inserted."""
    inserted = 0
    for row in batch:
        try:
            cur.execute("""
                INSERT INTO asset (
                    original_path, filename, file_sha256,
                    source_id, source_slug, asset_type,
                    file_size_bytes, page_count, duration_seconds,
                    ocr_status, processing_status, metadata
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (file_sha256) DO NOTHING
            """, row)
            if cur.rowcount > 0:
                inserted += 1
                stats["inserted"] += 1
            else:
                stats["skipped_existing"] += 1
        except psycopg2.Error as e:
            print(f"  DB ERROR on {row[0]}: {e}")
            conn.rollback()
            stats["skipped_error"] += 1
            continue
    conn.commit()
    return inserted


if __name__ == "__main__":
    catalog()
