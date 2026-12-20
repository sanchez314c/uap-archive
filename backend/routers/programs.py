"""UAP program directory endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Path

from backend.db import get_pool
from backend.models import AssetBrief, ProgramBrief, ProgramDetail, ProgramListResponse

router = APIRouter(prefix="/api/programs", tags=["programs"])


@router.get("", response_model=ProgramListResponse, summary="All UAP programs")
async def list_programs() -> ProgramListResponse:
    pool = get_pool()
    rows = await pool.fetch("""
        SELECT id, slug, name, full_name, agency, start_date, end_date, status
        FROM program
        ORDER BY start_date ASC NULLS LAST
    """)
    programs = [ProgramBrief(**dict(r)) for r in rows]
    return ProgramListResponse(programs=programs, total=len(programs))


@router.get(
    "/{slug}", response_model=ProgramDetail, summary="Program detail with linked docs"
)
async def get_program(slug: str = Path(..., max_length=100)) -> ProgramDetail:
    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM program WHERE slug = $1", slug)
        if not row:
            raise HTTPException(status_code=404, detail="Program not found")

        # Find linked assets: assets whose source_slug or metadata references this program
        # Also match by program name in title/summary via FTS
        linked_rows = await conn.fetch(
            """
            SELECT id, filename, title, asset_type, doc_type, source_slug,
                   date_estimated, date_precision, file_size_bytes, page_count,
                   duration_seconds, classification, processing_status, summary, created_at
            FROM asset
            WHERE source_slug = $1
               OR (tsv IS NOT NULL AND tsv @@ plainto_tsquery('english', $2))
            ORDER BY date_estimated ASC NULLS LAST
            LIMIT 100
            """,
            slug,
            row["name"],
        )
        linked_assets = [AssetBrief(**dict(r)) for r in linked_rows]

    data = dict(row)
    data["key_personnel"] = data.get("key_personnel") or []
    data["linked_assets"] = linked_assets
    return ProgramDetail(**data)
