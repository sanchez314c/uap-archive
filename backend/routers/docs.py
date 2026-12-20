"""Document endpoints: metadata, PDF serving, thumbnails."""

from __future__ import annotations

import asyncio
import os
import uuid

from fastapi import APIRouter, HTTPException, Request

from backend.db import get_pool
from backend.models import AssetDetail, ChunkBrief, EntityBrief
from backend.ratelimit import limiter
from backend.services.file_server import serve_file_with_range

# Thumbnails are immutable once generated; let browsers cache hard.
_THUMB_CACHE = "public, max-age=86400, immutable"

_thumb_semaphore = asyncio.Semaphore(2)

router = APIRouter(prefix="/api/docs", tags=["documents"])


@router.get("/{doc_id}", response_model=AssetDetail, summary="Full document metadata")
async def get_document(doc_id: uuid.UUID) -> AssetDetail:
    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM asset WHERE id = $1", doc_id)
        if not row:
            raise HTTPException(status_code=404, detail="Document not found")

        chunk_rows = await conn.fetch(
            "SELECT id, asset_id, chunk_index, text, page_number, token_count "
            "FROM chunk WHERE asset_id = $1 ORDER BY chunk_index",
            doc_id,
        )
        chunks = [ChunkBrief(**dict(r)) for r in chunk_rows]

        entity_rows = await conn.fetch(
            """
            SELECT DISTINCT e.id, e.name, e.canonical_name, e.entity_type, e.description
            FROM entity e
            JOIN entity_mention em ON em.entity_id = e.id
            WHERE em.asset_id = $1
            """,
            doc_id,
        )
        entities = [EntityBrief(**dict(r)) for r in entity_rows]

    data = dict(row)
    data["chunks"] = chunks
    data["entities"] = entities
    return AssetDetail(**data)


@router.get("/{doc_id}/pdf", summary="Serve PDF with range request support")
async def serve_pdf(doc_id: uuid.UUID, request: Request):
    pool = get_pool()
    row = await pool.fetchrow(
        "SELECT original_path, canonical_path, title FROM asset WHERE id = $1 AND asset_type = 'pdf'",
        doc_id,
    )
    if not row:
        raise HTTPException(status_code=404, detail="PDF document not found")

    file_path = row["canonical_path"] or row["original_path"]
    if not file_path or not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="PDF file not found on disk")

    filename = (row["title"] or str(doc_id)) + ".pdf"
    return await serve_file_with_range(
        request,
        file_path,
        media_type="application/pdf",
        filename=filename,
        inline=True,
    )


@router.get("/{doc_id}/thumbnail", summary="Document thumbnail")
@limiter.exempt
async def get_thumbnail(doc_id: uuid.UUID, request: Request):
    """Serve a pre-generated thumbnail or return 404 if none exists.

    Generation is batch (scripts/11_pdf_thumbnails.py). Exempt from the
    global rate limit: a browse grid loads 20 thumbs per page view, which
    would burn the 60/min budget in three page flips.
    """
    pool = get_pool()
    row = await pool.fetchrow(
        "SELECT original_path, canonical_path, metadata FROM asset WHERE id = $1",
        doc_id,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")

    # Check metadata for thumbnail path
    meta = row["metadata"] or {}
    thumb_path = meta.get("thumbnail_path")

    if thumb_path and os.path.isfile(thumb_path):
        resp = await serve_file_with_range(
            request,
            thumb_path,
            media_type="image/png",
            inline=True,
        )
        resp.headers["Cache-Control"] = _THUMB_CACHE
        return resp

    # Fallback: check for thumbnail alongside the file
    file_path = row["canonical_path"] or row["original_path"]
    if file_path:
        thumb_candidate = os.path.splitext(file_path)[0] + ".thumb.png"
        if os.path.isfile(thumb_candidate):
            resp = await serve_file_with_range(
                request,
                thumb_candidate,
                media_type="image/png",
                inline=True,
            )
            resp.headers["Cache-Control"] = _THUMB_CACHE
            return resp

        # If the asset IS an image, serve it directly as its own thumbnail
        ext = os.path.splitext(file_path)[1].lower()
        image_types = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".webp": "image/webp",
            ".tif": "image/tiff",
            ".tiff": "image/tiff",
        }
        if ext in image_types and os.path.isfile(file_path):
            return await serve_file_with_range(
                request,
                file_path,
                media_type=image_types[ext],
                inline=True,
            )

        if ext == ".pdf" and os.path.isfile(file_path):
            thumb_out = os.path.splitext(file_path)[0] + ".thumb.png"
            if _thumb_semaphore.locked():
                raise HTTPException(status_code=503, detail="Thumbnail generation busy")
            async with _thumb_semaphore:
                try:
                    from pdf2image import convert_from_path

                    images = convert_from_path(
                        file_path, first_page=1, last_page=1, size=(400, None)
                    )
                    if images:
                        images[0].save(thumb_out, "PNG")
                        return await serve_file_with_range(
                            request,
                            thumb_out,
                            media_type="image/png",
                            inline=True,
                        )
                except Exception:
                    pass

    raise HTTPException(status_code=404, detail="Thumbnail not available")
