"""Timeline endpoint: chronological events from assets and programs."""

from __future__ import annotations

import math
from typing import Optional

from fastapi import APIRouter, Query

from backend.db import get_pool
from backend.models import TimelineEvent, TimelineResponse

router = APIRouter(tags=["timeline"])


@router.get(
    "/api/timeline",
    response_model=TimelineResponse,
    summary="Chronological event timeline",
)
async def get_timeline(
    source: Optional[str] = Query(
        None, max_length=100, description="Filter by source slug"
    ),
    entity: Optional[str] = Query(
        None, max_length=200, description="Filter by entity name"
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
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
) -> TimelineResponse:
    pool = get_pool()
    events: list[TimelineEvent] = []

    async with pool.acquire() as conn:
        # Asset events (documents with dates)
        asset_conditions = ["date_estimated IS NOT NULL"]
        asset_params: list = []
        idx = 1

        if source:
            asset_conditions.append(f"source_slug = ${idx}")
            asset_params.append(source)
            idx += 1

        if date_from:
            asset_conditions.append(f"date_estimated >= ${idx}::date")
            asset_params.append(date_from)
            idx += 1

        if date_to:
            asset_conditions.append(f"date_estimated <= ${idx}::date")
            asset_params.append(date_to)
            idx += 1

        where = "WHERE " + " AND ".join(asset_conditions)
        asset_rows = await conn.fetch(
            f"""
            SELECT id, date_estimated, asset_type, title, summary, source_slug
            FROM asset {where}
            ORDER BY date_estimated ASC
            LIMIT 5000
            """,
            *asset_params,
        )

        for r in asset_rows:
            events.append(
                TimelineEvent(
                    id=r["id"],
                    event_date=r["date_estimated"],
                    event_type=f"asset:{r['asset_type']}",
                    title=r["title"] or r["id"],
                    description=r["summary"],
                    source_slug=r["source_slug"],
                    linked_asset_id=r["id"],
                )
            )

        # Program events (start and end dates)
        prog_rows = await conn.fetch(
            "SELECT id, slug, name, start_date, end_date, status FROM program ORDER BY start_date"
        )
        for r in prog_rows:
            if r["start_date"]:
                # Apply date filters to programs too
                if date_from and str(r["start_date"]) < date_from:
                    continue
                if date_to and str(r["start_date"]) > date_to:
                    continue
                events.append(
                    TimelineEvent(
                        id=r["id"],
                        event_date=r["start_date"],
                        event_type="program_start",
                        title=f"{r['name']} established",
                        description=f"Status: {r['status']}",
                        linked_program_slug=r["slug"],
                    )
                )
            if r["end_date"]:
                if date_from and str(r["end_date"]) < date_from:
                    continue
                if date_to and str(r["end_date"]) > date_to:
                    continue
                events.append(
                    TimelineEvent(
                        id=r["id"],
                        event_date=r["end_date"],
                        event_type="program_end",
                        title=f"{r['name']} {r['status'] or 'ended'}",
                        linked_program_slug=r["slug"],
                    )
                )

    # Sort all events chronologically
    events.sort(key=lambda e: e.event_date)
    total = len(events)

    # Paginate
    offset = (page - 1) * per_page
    page_events = events[offset : offset + per_page]
    pages = math.ceil(total / per_page) if total else 0

    return TimelineResponse(
        events=page_events,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )
