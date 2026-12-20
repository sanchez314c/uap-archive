"""Entity endpoints: people, programs, locations, phenomena."""

from __future__ import annotations

import math
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from backend.db import get_pool
from backend.models import EntityBrief, EntityDetail, EntityListResponse, EntityMention

router = APIRouter(prefix="/api/entities", tags=["entities"])


@router.get("", response_model=EntityListResponse, summary="Paginated entity list")
async def list_entities(
    entity_type: Optional[str] = Query(
        None, max_length=50, description="person, organization, location, etc."
    ),
    q: Optional[str] = Query(None, max_length=200, description="Search by name"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
) -> EntityListResponse:
    pool = get_pool()
    conditions: list[str] = []
    params: list = []
    idx = 1

    if entity_type:
        conditions.append(f"entity_type = ${idx}")
        params.append(entity_type)
        idx += 1

    if q:
        conditions.append(f"(name ILIKE ${idx} OR canonical_name ILIKE ${idx})")
        params.append(f"%{q}%")
        idx += 1

    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    offset = (page - 1) * per_page

    async with pool.acquire() as conn:
        total = await conn.fetchval(f"SELECT count(*) FROM entity {where}", *params)
        rows = await conn.fetch(
            f"""
            SELECT id, name, canonical_name, entity_type, description
            FROM entity {where}
            ORDER BY name ASC
            LIMIT ${idx} OFFSET ${idx + 1}
            """,
            *params,
            per_page,
            offset,
        )

    items = [EntityBrief(**dict(r)) for r in rows]
    pages = math.ceil(total / per_page) if total else 0

    return EntityListResponse(
        items=items, total=total, page=page, per_page=per_page, pages=pages
    )


@router.get(
    "/{entity_id}", response_model=EntityDetail, summary="Entity detail with mentions"
)
async def get_entity(entity_id: uuid.UUID) -> EntityDetail:
    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM entity WHERE id = $1", entity_id)
        if not row:
            raise HTTPException(status_code=404, detail="Entity not found")

        # Get mentions with asset titles
        mention_rows = await conn.fetch(
            """
            SELECT em.id, em.asset_id, a.title AS asset_title,
                   em.page_number, em.confidence
            FROM entity_mention em
            JOIN asset a ON a.id = em.asset_id
            WHERE em.entity_id = $1
            ORDER BY em.created_at DESC
            LIMIT 100
            """,
            entity_id,
        )
        mentions = [EntityMention(**dict(r)) for r in mention_rows]

        # Get related entities (share document mentions)
        related_rows = await conn.fetch(
            """
            SELECT DISTINCT e.id, e.name, e.canonical_name, e.entity_type, e.description
            FROM entity e
            JOIN entity_mention em2 ON em2.entity_id = e.id
            WHERE em2.asset_id IN (
                SELECT asset_id FROM entity_mention WHERE entity_id = $1
            )
            AND e.id != $1
            LIMIT 20
            """,
            entity_id,
        )
        related = [EntityBrief(**dict(r)) for r in related_rows]

    data = dict(row)
    data["aliases"] = data.get("aliases") or []
    data["mentions"] = mentions
    data["related_entities"] = related
    return EntityDetail(**data)
