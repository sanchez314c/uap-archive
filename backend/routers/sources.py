"""Source/agency endpoints."""

from __future__ import annotations

import math

from fastapi import APIRouter, HTTPException, Path, Query

from backend.db import get_pool
from backend.models import (
    AssetBrief,
    AssetListResponse,
    SourceBrief,
    SourceDetail,
    SourceListResponse,
)

router = APIRouter(prefix="/api/sources", tags=["sources"])


@router.get(
    "", response_model=SourceListResponse, summary="List all sources with doc counts"
)
async def list_sources() -> SourceListResponse:
    pool = get_pool()
    rows = await pool.fetch("""
        SELECT s.id, s.slug, s.name, s.country, s.url, s.description,
               COALESCE(a.cnt, 0)::int AS document_count
        FROM source s
        LEFT JOIN (
            SELECT source_slug, count(*) AS cnt FROM asset GROUP BY source_slug
        ) a ON a.source_slug = s.slug
        ORDER BY document_count DESC, s.name
    """)
    sources = [SourceBrief(**dict(r)) for r in rows]
    return SourceListResponse(sources=sources, total=len(sources))


@router.get(
    "/{slug}", response_model=SourceDetail, summary="Source detail with paginated docs"
)
async def get_source(
    slug: str = Path(..., max_length=100),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
) -> SourceDetail:
    pool = get_pool()
    async with pool.acquire() as conn:
        src = await conn.fetchrow("SELECT * FROM source WHERE slug = $1", slug)
        if not src:
            raise HTTPException(status_code=404, detail="Source not found")

        total = await conn.fetchval(
            "SELECT count(*) FROM asset WHERE source_slug = $1",
            slug,
        )
        offset = (page - 1) * per_page
        asset_rows = await conn.fetch(
            """
            SELECT id, filename, title, asset_type, doc_type, source_slug,
                   date_estimated, date_precision, file_size_bytes, page_count,
                   duration_seconds, classification, processing_status, summary, created_at
            FROM asset WHERE source_slug = $1
            ORDER BY date_estimated DESC NULLS LAST
            LIMIT $2 OFFSET $3
            """,
            slug,
            per_page,
            offset,
        )

    items = [AssetBrief(**dict(r)) for r in asset_rows]
    pages = math.ceil(total / per_page) if total else 0

    source_data = dict(src)
    # Use live count instead of stale document_count column
    source_data["document_count"] = total
    source_data["assets"] = AssetListResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )

    return SourceDetail(**source_data)
