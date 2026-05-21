"""Hybrid search: literal (Postgres FTS), semantic (Qdrant), or both merged."""

from __future__ import annotations

from fastapi import APIRouter, Query

from backend.db import get_pool
from backend.models import SearchChunkResult, SearchResponse
from backend.services.qdrant_client import search_vectors

router = APIRouter(tags=["search"])


async def _fts_search(query: str, limit: int = 50) -> list[dict]:
    """Full-text search over chunks joined with asset metadata."""
    pool = get_pool()
    rows = await pool.fetch(
        """
        SELECT c.id AS chunk_id, c.asset_id, a.title AS asset_title,
               a.asset_type, a.source_slug, c.page_number, c.text,
               ts_rank(c.tsv, plainto_tsquery('english', $1)) AS rank
        FROM chunk c
        JOIN asset a ON a.id = c.asset_id
        WHERE c.tsv @@ plainto_tsquery('english', $1)
        ORDER BY rank DESC
        LIMIT $2
        """,
        query, limit,
    )
    return [dict(r) for r in rows]


async def _asset_fts_fallback(query: str, limit: int = 50) -> list[dict]:
    """Fallback: search asset-level FTS when no chunks exist yet."""
    pool = get_pool()
    rows = await pool.fetch(
        """
        SELECT NULL::uuid AS chunk_id, id AS asset_id, title AS asset_title,
               asset_type, source_slug, NULL::int AS page_number,
               COALESCE(summary, title, filename) AS text,
               ts_rank(tsv, plainto_tsquery('english', $1)) AS rank
        FROM asset
        WHERE tsv @@ plainto_tsquery('english', $1)
        ORDER BY rank DESC
        LIMIT $2
        """,
        query, limit,
    )
    return [dict(r) for r in rows]


@router.get("/api/search", response_model=SearchResponse, summary="Search documents and chunks")
async def search(
    q: str = Query(..., min_length=1, description="Search query"),
    mode: str = Query("hybrid", description="literal, semantic, or hybrid"),
    limit: int = Query(50, ge=1, le=200),
) -> SearchResponse:
    results: list[SearchChunkResult] = []

    if mode in ("literal", "hybrid"):
        raw = await _fts_search(q, limit=limit)
        # If no chunks populated yet, fall back to asset-level search
        if not raw:
            raw = await _asset_fts_fallback(q, limit=limit)
        for r in raw:
            results.append(SearchChunkResult(
                chunk_id=r.get("chunk_id"),
                asset_id=r.get("asset_id"),
                asset_title=r.get("asset_title"),
                asset_type=r.get("asset_type"),
                source_slug=r.get("source_slug"),
                page_number=r.get("page_number"),
                text=r["text"],
                rank=float(r.get("rank", 0)),
            ))

    if mode in ("semantic", "hybrid"):
        # Qdrant semantic search (returns empty if Qdrant unavailable or no embeddings)
        vector_results = await search_vectors("uap_chunks", [], limit=limit)
        for vr in vector_results:
            # Dedupe against literal results by chunk_id
            existing_ids = {r.chunk_id for r in results if r.chunk_id}
            cid = vr.get("chunk_id")
            if cid and cid in existing_ids:
                continue
            results.append(SearchChunkResult(
                chunk_id=vr.get("chunk_id"),
                asset_id=vr.get("asset_id"),
                asset_title=vr.get("asset_title"),
                asset_type=vr.get("asset_type"),
                source_slug=vr.get("source_slug"),
                page_number=vr.get("page_number"),
                text=vr.get("text", ""),
                score=float(vr.get("score", 0)),
            ))

    # Sort by rank descending (literal), then score (semantic)
    results.sort(key=lambda r: (r.rank, r.score), reverse=True)

    return SearchResponse(
        results=results[:limit],
        total=len(results),
        mode=mode,
        query=q,
    )
