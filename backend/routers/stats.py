"""Dashboard stats: aggregated counts across all tables."""

from __future__ import annotations

from fastapi import APIRouter

from backend.db import get_pool
from backend.models import StatsResponse

router = APIRouter(tags=["stats"])


@router.get("/api/stats", response_model=StatsResponse, summary="Dashboard statistics")
async def get_stats() -> StatsResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        # Run all counts in a single query for efficiency
        row = await conn.fetchrow("""
            SELECT
                (SELECT count(*) FROM asset) + (SELECT count(*) FROM nara_zip_entry) AS total_assets,
                (SELECT count(*) FROM asset WHERE asset_type = 'pdf') + (SELECT count(*) FROM nara_zip_entry WHERE entry_path ILIKE '%.pdf') AS total_pdfs,
                (SELECT count(*) FROM asset WHERE asset_type = 'video') AS total_videos,
                (SELECT count(*) FROM asset WHERE asset_type = 'image') + (SELECT count(*) FROM nara_zip_entry WHERE entry_path ILIKE '%.jpg' OR entry_path ILIKE '%.png' OR entry_path ILIKE '%.tif%' OR entry_path ILIKE '%.gif') AS total_images,
                (SELECT count(*) FROM sighting) AS total_sightings,
                (SELECT count(*) FROM source) AS total_sources,
                (SELECT count(*) FROM chunk) AS total_chunks,
                (SELECT count(*) FROM entity) AS total_entities,
                (SELECT count(*) FROM program) AS total_programs,
                (SELECT min(date_estimated) FROM asset WHERE date_estimated IS NOT NULL) AS date_range_start,
                (SELECT max(date_estimated) FROM asset WHERE date_estimated IS NOT NULL) AS date_range_end,
                (SELECT COALESCE(sum(file_size_bytes), 0) FROM asset) AS storage_bytes
        """)

        type_rows = await conn.fetch(
            "SELECT asset_type, count(*)::int AS cnt FROM asset GROUP BY asset_type ORDER BY cnt DESC"
        )
        asset_types = {r["asset_type"]: r["cnt"] for r in type_rows}

    return StatsResponse(
        total_assets=row["total_assets"],
        total_pdfs=row["total_pdfs"],
        total_videos=row["total_videos"],
        total_images=row["total_images"],
        total_sightings=row["total_sightings"],
        total_sources=row["total_sources"],
        total_chunks=row["total_chunks"],
        total_entities=row["total_entities"],
        total_programs=row["total_programs"],
        date_range_start=row["date_range_start"],
        date_range_end=row["date_range_end"],
        storage_bytes=row["storage_bytes"],
        asset_types=asset_types,
    )
