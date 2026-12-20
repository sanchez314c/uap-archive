"""NARA Blue Book on-demand access: series listing, ZIP entry browsing, file extraction."""

from __future__ import annotations

import math
import os
import time
import uuid
import zipfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi import Path as FastPath

from backend.config import settings
from backend.db import get_pool
from backend.models import (
    NaraEntryListResponse,
    NaraSeriesBrief,
    NaraSeriesListResponse,
    NaraZipEntry,
)
from backend.services.file_server import serve_file_with_range

router = APIRouter(prefix="/api/nara", tags=["nara"])

# Cache directory for extracted files
_CACHE_DIR = Path(settings.nara_cache_dir)


def _ensure_cache_dir() -> None:
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _cache_path(entry_id: str, filename: str) -> Path:
    """Generate a cache path for an extracted NARA file."""
    safe_name = filename.replace("/", "_").replace("\\", "_")
    return _CACHE_DIR / f"{entry_id}_{safe_name}"


def _cleanup_stale_cache() -> None:
    """Remove cache files older than TTL."""
    if not _CACHE_DIR.exists():
        return
    ttl_seconds = settings.nara_cache_ttl_hours * 3600
    now = time.time()
    for f in _CACHE_DIR.iterdir():
        if f.is_file() and (now - f.stat().st_mtime) > ttl_seconds:
            f.unlink(missing_ok=True)


@router.get(
    "/images", response_model=NaraEntryListResponse, summary="Browse all NARA images"
)
async def list_nara_images(
    page: int = Query(1, ge=1),
    per_page: int = Query(60, ge=1, le=200),
    series: Optional[str] = Query(
        None, max_length=200, description="Filter by NARA series"
    ),
) -> NaraEntryListResponse:
    """Paginated browse of all image entries in NARA ZIP archives."""
    pool = get_pool()
    offset = (page - 1) * per_page

    image_filter = "(entry_path ILIKE '%.jpg' OR entry_path ILIKE '%.jpeg' OR entry_path ILIKE '%.png' OR entry_path ILIKE '%.tif' OR entry_path ILIKE '%.tiff' OR entry_path ILIKE '%.gif')"

    if series:
        where = f"WHERE {image_filter} AND nara_series = $1"
        params_count = [series, per_page, offset]
        params_total = [series]
        total_q = f"SELECT count(*) FROM nara_zip_entry WHERE {image_filter} AND nara_series = $1"
        items_q = f"""
            SELECT id, zip_path, entry_path, compressed_size, uncompressed_size,
                   file_type, nara_series
            FROM nara_zip_entry
            {where}
            ORDER BY entry_path
            LIMIT $2 OFFSET $3
        """
    else:
        where = f"WHERE {image_filter}"
        params_count = [per_page, offset]
        params_total = []
        total_q = f"SELECT count(*) FROM nara_zip_entry {where}"
        items_q = f"""
            SELECT id, zip_path, entry_path, compressed_size, uncompressed_size,
                   file_type, nara_series
            FROM nara_zip_entry
            {where}
            ORDER BY entry_path
            LIMIT $1 OFFSET $2
        """

    async with pool.acquire() as conn:
        total = await conn.fetchval(total_q, *params_total)
        rows = await conn.fetch(items_q, *params_count)

    items = [NaraZipEntry(**dict(r)) for r in rows]
    pages = math.ceil(total / per_page) if total else 0

    return NaraEntryListResponse(
        items=items, total=total, page=page, per_page=per_page, pages=pages
    )


@router.get(
    "/series", response_model=NaraSeriesListResponse, summary="List NARA series"
)
async def list_nara_series() -> NaraSeriesListResponse:
    pool = get_pool()
    rows = await pool.fetch("""
        SELECT nara_series, count(*)::int AS entry_count
        FROM nara_zip_entry
        WHERE nara_series IS NOT NULL
        GROUP BY nara_series
        ORDER BY entry_count DESC
    """)
    series = [NaraSeriesBrief(**dict(r)) for r in rows]
    return NaraSeriesListResponse(series=series, total=len(series))


@router.get(
    "/series/{series_id}",
    response_model=NaraEntryListResponse,
    summary="Entries for a NARA series",
)
async def get_nara_series(
    series_id: str = FastPath(..., max_length=200),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
) -> NaraEntryListResponse:
    pool = get_pool()
    offset = (page - 1) * per_page

    async with pool.acquire() as conn:
        total = await conn.fetchval(
            "SELECT count(*) FROM nara_zip_entry WHERE nara_series = $1",
            series_id,
        )
        rows = await conn.fetch(
            """
            SELECT id, zip_path, entry_path, compressed_size, uncompressed_size,
                   file_type, nara_series
            FROM nara_zip_entry
            WHERE nara_series = $1
            ORDER BY entry_path
            LIMIT $2 OFFSET $3
            """,
            series_id,
            per_page,
            offset,
        )

    items = [NaraZipEntry(**dict(r)) for r in rows]
    pages = math.ceil(total / per_page) if total else 0

    return NaraEntryListResponse(
        items=items, total=total, page=page, per_page=per_page, pages=pages
    )


@router.get(
    "/extract/{entry_id}", summary="Extract and serve a single file from a NARA ZIP"
)
async def extract_nara_entry(entry_id: uuid.UUID, request: Request):
    """Extract a file from a NARA ZIP archive on-demand, caching for subsequent requests."""
    pool = get_pool()
    row = await pool.fetchrow(
        "SELECT zip_path, entry_path, file_type FROM nara_zip_entry WHERE id = $1",
        entry_id,
    )
    if not row:
        raise HTTPException(status_code=404, detail="NARA entry not found")

    zip_path = row["zip_path"]
    entry_path = row["entry_path"]

    _ensure_cache_dir()

    # Check cache first
    cached = _cache_path(str(entry_id), os.path.basename(entry_path))
    if cached.exists():
        return await serve_file_with_range(
            request,
            str(cached),
            filename=os.path.basename(entry_path),
            inline=True,
        )

    # Extract from ZIP
    if not os.path.isfile(zip_path):
        raise HTTPException(status_code=404, detail="ZIP archive not found on disk")

    # Max extractable file size: 200MB (prevents zip bomb attacks)
    _MAX_EXTRACT_SIZE = 200 * 1024 * 1024

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            if entry_path not in zf.namelist():
                raise HTTPException(
                    status_code=404, detail="Entry not found in ZIP archive"
                )
            info = zf.getinfo(entry_path)
            if info.file_size > _MAX_EXTRACT_SIZE:
                raise HTTPException(status_code=413, detail="File too large to extract")
            data = zf.read(entry_path)
    except zipfile.BadZipFile:
        raise HTTPException(status_code=500, detail="Corrupted ZIP archive")

    # Write to cache
    cached.write_bytes(data)

    # Background cleanup of stale cache (non-blocking, best effort)
    _cleanup_stale_cache()

    return await serve_file_with_range(
        request,
        str(cached),
        filename=os.path.basename(entry_path),
        inline=True,
    )
