"""AI-generated insights endpoint."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query

from backend.db import get_pool
from backend.models import InsightBrief, InsightDetail, InsightListResponse

router = APIRouter(prefix="/api/insights", tags=["insights"])


@router.get("", response_model=InsightListResponse, summary="List AI-generated insights")
async def list_insights(
    insight_type: Optional[str] = Query(None, description="pattern, contradiction, gap, cluster, etc."),
    limit: int = Query(50, ge=1, le=200),
) -> InsightListResponse:
    pool = get_pool()
    conditions: list[str] = []
    params: list = []
    idx = 1

    if insight_type:
        conditions.append(f"insight_type = ${idx}")
        params.append(insight_type)
        idx += 1

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    rows = await pool.fetch(
        f"""
        SELECT id, insight_type, title, confidence, created_at
        FROM insight {where}
        ORDER BY created_at DESC NULLS LAST
        LIMIT ${idx}
        """,
        *params, limit,
    )

    insights = [InsightBrief(**dict(r)) for r in rows]
    return InsightListResponse(insights=insights, total=len(insights))


@router.get("/{insight_id}", response_model=InsightDetail, summary="Insight detail")
async def get_insight(insight_id: str) -> InsightDetail:
    pool = get_pool()
    import uuid
    row = await pool.fetchrow("SELECT * FROM insight WHERE id = $1", uuid.UUID(insight_id))
    if not row:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Insight not found")

    data = dict(row)
    data["related_asset_ids"] = data.get("related_asset_ids") or []
    data["related_entity_ids"] = data.get("related_entity_ids") or []
    return InsightDetail(**data)
