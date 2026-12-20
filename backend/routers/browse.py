"""Filterable, paginated document browsing."""

from __future__ import annotations

import math
from typing import Optional

from fastapi import APIRouter, Query

from backend.db import get_pool
from backend.models import AssetBrief, AssetListResponse
from backend.services.text_quality import clean_summary

router = APIRouter(tags=["browse"])

_SORT_MAP = {
    "date": "date_estimated",
    "title": "title",
    "source": "source_slug",
    "size": "file_size_bytes",
    "created": "created_at",
}


@router.get(
    "/api/browse",
    response_model=AssetListResponse,
    summary="Browse documents with filters",
)
async def browse_assets(
    source: Optional[str] = Query(
        None, max_length=100, description="Filter by source slug"
    ),
    asset_type: Optional[str] = Query(
        None, max_length=50, description="Filter by asset type"
    ),
    doc_type: Optional[str] = Query(
        None, max_length=50, description="Filter by document type"
    ),
    date_from: Optional[str] = Query(
        None,
        max_length=10,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
        description="Start date YYYY-MM-DD",
    ),
    date_to: Optional[str] = Query(
        None,
        max_length=10,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
        description="End date YYYY-MM-DD",
    ),
    classification: Optional[str] = Query(
        None, max_length=50, description="Filter by classification"
    ),
    q: Optional[str] = Query(
        None, max_length=500, description="Full-text search query"
    ),
    sort: str = Query(
        "size",
        pattern="^(date|title|source|size|created)$",
        description="Sort field: date, title, source, size, created",
    ),
    order: str = Query(
        "desc", pattern="^(asc|desc)$", description="Sort order: asc or desc"
    ),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
) -> AssetListResponse:
    pool = get_pool()

    conditions: list[str] = []
    params: list = []
    idx = 1

    if source:
        conditions.append(f"source_slug = ${idx}")
        params.append(source)
        idx += 1

    if asset_type:
        # Support comma-separated multi-select from frontend filters
        types = [t.strip() for t in asset_type.split(",") if t.strip()]
        if len(types) == 1:
            conditions.append(f"asset_type = ${idx}")
            params.append(types[0])
            idx += 1
        elif types:
            conditions.append(f"asset_type = ANY(${idx}::text[])")
            params.append(types)
            idx += 1

    if doc_type:
        conditions.append(f"doc_type = ${idx}")
        params.append(doc_type)
        idx += 1

    if date_from:
        conditions.append(f"date_estimated >= ${idx}::date")
        params.append(date_from)
        idx += 1

    if date_to:
        conditions.append(f"date_estimated <= ${idx}::date")
        params.append(date_to)
        idx += 1

    if classification:
        # Support comma-separated multi-select from frontend filters
        cls_list = [c.strip() for c in classification.split(",") if c.strip()]
        if len(cls_list) == 1:
            conditions.append(f"classification = ${idx}")
            params.append(cls_list[0])
            idx += 1
        elif cls_list:
            conditions.append(f"classification = ANY(${idx}::text[])")
            params.append(cls_list)
            idx += 1

    if q:
        conditions.append(f"tsv @@ plainto_tsquery('english', ${idx})")
        params.append(q)
        idx += 1

    if not asset_type and not q:
        conditions.append("asset_type IN ('pdf', 'video', 'image')")

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    sort_col = _SORT_MAP.get(sort, "date_estimated")
    sort_dir = "ASC" if order.lower() == "asc" else "DESC"
    # NULLS LAST so documents without dates don't dominate
    order_clause = f"ORDER BY {sort_col} {sort_dir} NULLS LAST"

    offset = (page - 1) * per_page

    async with pool.acquire() as conn:
        total = await conn.fetchval(f"SELECT count(*) FROM asset {where}", *params)

        rows = await conn.fetch(
            f"""
            SELECT id, filename, title, asset_type, doc_type, source_slug,
                   date_estimated, date_precision, file_size_bytes, page_count,
                   duration_seconds, classification, processing_status, summary, created_at
            FROM asset {where}
            {order_clause}
            LIMIT ${idx} OFFSET ${idx + 1}
            """,
            *params,
            per_page,
            offset,
        )

    items = []
    for r in rows:
        d = dict(r)
        d["summary"] = clean_summary(d.get("summary"))
        items.append(AssetBrief(**d))
    pages = math.ceil(total / per_page) if total else 0

    return AssetListResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )
