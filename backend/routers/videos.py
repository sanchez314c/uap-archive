"""Video endpoints: listing, detail, streaming, transcripts."""

from __future__ import annotations

import math
import os
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse

from backend.db import get_pool
from backend.models import (
    TranscriptSegment,
    VideoBrief,
    VideoDetail,
    VideoListResponse,
)
from backend.ratelimit import limiter
from backend.services.file_server import serve_file_with_range

router = APIRouter(prefix="/api/videos", tags=["videos"])


@router.get("", response_model=VideoListResponse, summary="List videos")
async def list_videos(
    source: Optional[str] = Query(None, max_length=100),
    q: Optional[str] = Query(None, max_length=500),
    sort: str = Query("date", pattern="^(date|title)$", description="date or title"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
) -> VideoListResponse:
    pool = get_pool()
    conditions = ["asset_type = 'video'"]
    params: list = []
    idx = 1

    if source:
        conditions.append(f"source_slug = ${idx}")
        params.append(source)
        idx += 1

    if q:
        conditions.append(f"tsv @@ plainto_tsquery('english', ${idx})")
        params.append(q)
        idx += 1

    where = "WHERE " + " AND ".join(conditions)
    sort_col = "title" if sort == "title" else "date_estimated"
    sort_dir = "ASC" if order.lower() == "asc" else "DESC"
    offset = (page - 1) * per_page

    async with pool.acquire() as conn:
        total = await conn.fetchval(f"SELECT count(*) FROM asset {where}", *params)
        rows = await conn.fetch(
            f"""
            SELECT id, filename, title, source_slug, date_estimated,
                   duration_seconds, file_size_bytes, summary
            FROM asset {where}
            ORDER BY {sort_col} {sort_dir} NULLS LAST
            LIMIT ${idx} OFFSET ${idx + 1}
            """,
            *params,
            per_page,
            offset,
        )

    items = [VideoBrief(**dict(r)) for r in rows]
    pages = math.ceil(total / per_page) if total else 0

    return VideoListResponse(
        items=items, total=total, page=page, per_page=per_page, pages=pages
    )


@router.get(
    "/{video_id}", response_model=VideoDetail, summary="Video detail with transcript"
)
async def get_video(video_id: uuid.UUID) -> VideoDetail:
    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM asset WHERE id = $1 AND asset_type = 'video'",
            video_id,
        )
        if not row:
            raise HTTPException(status_code=404, detail="Video not found")

        transcript_rows = await conn.fetch(
            "SELECT id, start_ms, end_ms, text, confidence "
            "FROM video_transcript WHERE asset_id = $1 ORDER BY start_ms",
            video_id,
        )
        transcript = [TranscriptSegment(**dict(r)) for r in transcript_rows]

    data = dict(row)
    data["transcript"] = transcript
    return VideoDetail(**data)


THUMB_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "video-thumbs"


@router.get("/{video_id}/thumbnail", summary="Video thumbnail image")
@limiter.exempt
async def video_thumbnail(video_id: uuid.UUID, request: Request):
    thumb = THUMB_DIR / f"{video_id}.jpg"
    if not thumb.is_file():
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    return FileResponse(
        str(thumb),
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/{video_id}/stream", summary="Stream video with range request support")
async def stream_video(video_id: uuid.UUID, request: Request):
    pool = get_pool()
    row = await pool.fetchrow(
        "SELECT original_path, canonical_path, filename FROM asset WHERE id = $1 AND asset_type = 'video'",
        video_id,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Video not found")

    file_path = row["canonical_path"] or row["original_path"]
    if not file_path or not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Video file not found on disk")

    return await serve_file_with_range(
        request,
        file_path,
        filename=row["filename"],
        inline=True,
    )


@router.get("/{video_id}/transcript", summary="Full transcript text")
async def get_transcript(video_id: uuid.UUID) -> dict:
    pool = get_pool()
    row = await pool.fetchrow(
        "SELECT id FROM asset WHERE id = $1 AND asset_type = 'video'",
        video_id,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Video not found")

    segments = await pool.fetch(
        "SELECT text FROM video_transcript WHERE asset_id = $1 ORDER BY start_ms",
        video_id,
    )
    full_text = " ".join(r["text"] for r in segments)
    return {
        "video_id": str(video_id),
        "text": full_text,
        "segment_count": len(segments),
    }
