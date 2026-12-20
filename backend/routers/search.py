"""Hybrid search: literal (Postgres FTS), semantic (Qdrant), or both merged."""

from __future__ import annotations

import logging
import uuid as _uuid

from fastapi import APIRouter, Query

from backend.db import get_pool
from backend.models import SearchChunkResult, SearchResponse
from backend.services.qdrant_client import search_text

log = logging.getLogger(__name__)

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
        query,
        limit,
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
        query,
        limit,
    )
    return [dict(r) for r in rows]


@router.get(
    "/api/search", response_model=SearchResponse, summary="Search documents and chunks"
)
async def search(
    q: str = Query(..., min_length=1, max_length=500, description="Search query"),
    mode: str = Query(
        "hybrid",
        pattern="^(literal|semantic|hybrid)$",
        description="literal, semantic, or hybrid",
    ),
    limit: int = Query(50, ge=1, le=200),
) -> SearchResponse:
    results: list[SearchChunkResult] = []

    if mode in ("literal", "hybrid"):
        raw = await _fts_search(q, limit=limit)
        # If no chunks populated yet, fall back to asset-level search
        if not raw:
            raw = await _asset_fts_fallback(q, limit=limit)
        for r in raw:
            results.append(
                SearchChunkResult(
                    chunk_id=r.get("chunk_id"),
                    asset_id=r.get("asset_id"),
                    asset_title=r.get("asset_title"),
                    asset_type=r.get("asset_type"),
                    source_slug=r.get("source_slug"),
                    page_number=r.get("page_number"),
                    text=r["text"],
                    rank=float(r.get("rank", 0)),
                )
            )

    if mode in ("semantic", "hybrid"):
        vector_results = await search_text("uap_chunks", q, limit=max(limit * 3, 100))
        existing_ids = {r.chunk_id for r in results if r.chunk_id}
        chunk_ids = [
            vr["chunk_id"]
            for vr in vector_results
            if vr.get("chunk_id") and vr["chunk_id"] not in existing_ids
        ]

        chunk_meta = {}
        if chunk_ids:
            try:
                pool = get_pool()
                rows = await pool.fetch(
                    """
                    SELECT c.id::text AS chunk_id, a.title AS asset_title,
                           a.asset_type, c.text
                    FROM chunk c JOIN asset a ON a.id = c.asset_id
                    WHERE c.id = ANY($1::uuid[])
                    """,
                    [_uuid.UUID(cid) for cid in chunk_ids],
                )
                chunk_meta = {r["chunk_id"]: dict(r) for r in rows}
                log.info(
                    "Enriched %d/%d semantic chunks from DB",
                    len(chunk_meta),
                    len(chunk_ids),
                )
            except Exception as exc:
                log.error("Semantic enrichment failed: %s", exc)

        # --- Dedup semantic results by text content (catches cross-source dupes) ---
        seen_text: dict[str, dict] = {}
        for vr in vector_results:
            cid = vr.get("chunk_id")
            if cid and cid in existing_ids:
                continue
            snippet = (vr.get("text_snippet", "") or "")[:200].strip().lower()
            existing_vr = seen_text.get(snippet)
            if existing_vr is None or vr.get("score", 0) > existing_vr.get("score", 0):
                seen_text[snippet] = vr
        deduped_semantic = sorted(
            seen_text.values(), key=lambda v: v.get("score", 0), reverse=True
        )

        # --- Filter garbled OCR + statistical tables ---
        import re

        def _is_garbage(t: str) -> bool:
            if not t or len(t.strip()) < 20:
                return True
            if any(
                m in t
                for m in [
                    "endstream",
                    "endobj",
                    "/Type/",
                    "/Subtype/",
                    "/Filter/",
                    "/XObject",
                ]
            ):
                return True
            words = [
                w
                for w in t.split()
                if len(w) >= 3 and sum(1 for c in w if c.isalpha()) >= 2
            ]
            if len(words) < 5:
                return True
            alpha = sum(1 for c in t if c.isalpha())
            if alpha / max(len(t), 1) < 0.35:
                return True
            upper = t.upper()
            if (
                bool(re.search(r"TABLE\s+[A-Z]?\d", upper))
                and len(re.findall(r"\d+\.\d+", t)) >= 2
            ):
                return True
            return False

        deduped_semantic = [
            v for v in deduped_semantic if not _is_garbage(v.get("text_snippet", ""))
        ]

        # --- Diversity cap: max 3 chunks per text prefix (same document) ---
        prefix_count: dict[str, int] = {}
        for vr in deduped_semantic:
            prefix = (vr.get("text_snippet", "") or "")[:80].strip().lower()
            count = prefix_count.get(prefix, 0)
            if count >= 3:
                continue
            prefix_count[prefix] = count + 1

            cid = vr.get("chunk_id")
            meta = chunk_meta.get(cid, {})
            results.append(
                SearchChunkResult(
                    chunk_id=cid,
                    asset_id=vr.get("asset_id"),
                    asset_title=meta.get("asset_title"),
                    asset_type=meta.get("asset_type"),
                    source_slug=vr.get("source_slug"),
                    page_number=vr.get("page_number"),
                    text=meta.get("text") or vr.get("text_snippet", ""),
                    score=float(vr.get("score", 0)),
                )
            )

    # Deduplicate by chunk_id (hash collisions in Qdrant can cause dupes)
    seen_ids = set()
    deduped = []
    for r in results:
        key = str(r.chunk_id) if r.chunk_id else id(r)
        if key not in seen_ids:
            seen_ids.add(key)
            deduped.append(r)
    results = deduped

    results.sort(key=lambda r: (r.rank, r.score), reverse=True)

    return SearchResponse(
        results=results[:limit],
        total=len(results),
        mode=mode,
        query=q,
    )
