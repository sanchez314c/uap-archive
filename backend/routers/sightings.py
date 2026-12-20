"""Sighting endpoints: list, heatmap, shape stats."""

from __future__ import annotations

import math
from typing import Optional

from fastapi import APIRouter, Query

from backend.db import get_pool
from backend.models import (
    HeatmapPoint,
    HeatmapResponse,
    ShapeCount,
    ShapeListResponse,
    SightingBrief,
    SightingListResponse,
)

router = APIRouter(prefix="/api/sightings", tags=["sightings"])


@router.get("", response_model=SightingListResponse, summary="Paginated sighting list")
async def list_sightings(
    source: Optional[str] = Query(
        None, max_length=50, description="NUFORC, GEIPAN, MILITARY, OTHER"
    ),
    shape: Optional[str] = Query(None, max_length=50),
    country: Optional[str] = Query(None, max_length=100),
    state: Optional[str] = Query(None, max_length=100),
    date_from: Optional[str] = Query(
        None, max_length=10, pattern=r"^\d{4}-\d{2}-\d{2}$"
    ),
    date_to: Optional[str] = Query(None, max_length=10, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
) -> SightingListResponse:
    pool = get_pool()
    conditions: list[str] = []
    params: list = []
    idx = 1

    if source:
        conditions.append(f"source = ${idx}")
        params.append(source)
        idx += 1

    if shape:
        conditions.append(f"shape = ${idx}")
        params.append(shape)
        idx += 1

    if country:
        conditions.append(f"country = ${idx}")
        params.append(country)
        idx += 1

    if state:
        conditions.append(f"state = ${idx}")
        params.append(state)
        idx += 1

    if date_from:
        conditions.append(f"date_occurred >= ${idx}::date")
        params.append(date_from)
        idx += 1

    if date_to:
        conditions.append(f"date_occurred <= ${idx}::date")
        params.append(date_to)
        idx += 1

    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    offset = (page - 1) * per_page

    async with pool.acquire() as conn:
        total = await conn.fetchval(f"SELECT count(*) FROM sighting {where}", *params)
        rows = await conn.fetch(
            f"""
            SELECT id, source, date_occurred, city, state, country,
                   latitude, longitude, shape, duration_text, summary, classification
            FROM sighting {where}
            ORDER BY date_occurred DESC NULLS LAST
            LIMIT ${idx} OFFSET ${idx + 1}
            """,
            *params,
            per_page,
            offset,
        )

    items = [SightingBrief(**dict(r)) for r in rows]
    pages = math.ceil(total / per_page) if total else 0

    return SightingListResponse(
        items=items, total=total, page=page, per_page=per_page, pages=pages
    )


@router.get(
    "/heatmap", response_model=HeatmapResponse, summary="Aggregated heatmap clusters"
)
async def sighting_heatmap(
    resolution: float = Query(
        1.0, ge=0.1, le=10.0, description="Grid cell size in degrees (0.1-10)"
    ),
    date_from: Optional[str] = Query(
        None, max_length=10, pattern=r"^\d{4}-\d{2}-\d{2}$"
    ),
    date_to: Optional[str] = Query(None, max_length=10, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    shape: Optional[str] = Query(None, max_length=50),
    source: Optional[str] = Query(
        None, max_length=50, description="NUFORC, GEIPAN, MILITARY, OTHER"
    ),
) -> HeatmapResponse:
    """Grid-based spatial aggregation for rendering 1.5M+ sightings as a heatmap."""
    pool = get_pool()
    conditions = ["latitude IS NOT NULL", "longitude IS NOT NULL"]
    params: list = [resolution]
    idx = 2

    if date_from:
        conditions.append(f"date_occurred >= ${idx}::date")
        params.append(date_from)
        idx += 1

    if date_to:
        conditions.append(f"date_occurred <= ${idx}::date")
        params.append(date_to)
        idx += 1

    if shape:
        conditions.append(f"LOWER(shape) = LOWER(${idx})")
        params.append(shape)
        idx += 1

    if source:
        conditions.append(f"source = ${idx}")
        params.append(source)
        idx += 1

    where = "WHERE " + " AND ".join(conditions)

    rows = await pool.fetch(
        f"""
        SELECT
            round((latitude / $1)::numeric) * $1 AS lat,
            round((longitude / $1)::numeric) * $1 AS lng,
            count(*)::int AS count
        FROM sighting
        {where}
        GROUP BY lat, lng
        ORDER BY count DESC
        LIMIT 10000
        """,
        *params,
    )

    points = [
        HeatmapPoint(lat=float(r["lat"]), lng=float(r["lng"]), count=r["count"])
        for r in rows
    ]
    total = sum(p.count for p in points)

    return HeatmapResponse(points=points, total_sightings=total)


@router.get(
    "/shapes",
    response_model=ShapeListResponse,
    summary="Distinct sighting shapes with counts",
)
async def sighting_shapes() -> ShapeListResponse:
    pool = get_pool()
    rows = await pool.fetch("""
        SELECT COALESCE(shape, 'unknown') AS shape, count(*)::int AS count
        FROM sighting
        GROUP BY shape
        ORDER BY count DESC
    """)
    shapes = [ShapeCount(**dict(r)) for r in rows]
    return ShapeListResponse(shapes=shapes, total=len(shapes))
