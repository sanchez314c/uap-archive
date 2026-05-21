"""UAP Archivist AI agent with RAG over the full document corpus."""

from __future__ import annotations

import json
import logging
from typing import AsyncIterator

from backend.config import settings
from backend.db import get_pool
from backend.services.qdrant_client import is_available as qdrant_available, search_text

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the UAP Archivist, an AI research assistant for The UAP Archive.
You have access to a comprehensive database of declassified government documents,
congressional testimony, military reports, sighting databases, and video evidence
related to Unidentified Anomalous Phenomena (UAP/UFO).

When answering questions:
- Cite specific documents by title and source agency when possible
- Distinguish between verified government releases and civilian reports
- Note classification levels and redaction status of source materials
- Flag when information comes from contested or unverified sources
- Provide document references so users can read primary sources themselves"""

TOP_K = 8
MIN_SCORE = 0.35


async def get_context_chunks(question: str) -> list[dict]:
    """Retrieve relevant document chunks via semantic search."""
    if not qdrant_available():
        return []

    results = await search_text("uap_chunks", question, limit=TOP_K)
    filtered = [r for r in results if r.get("score", 0) >= MIN_SCORE]

    if not filtered:
        return []

    chunk_ids = [r["chunk_id"] for r in filtered if r.get("chunk_id")]
    chunk_meta = {}
    if chunk_ids:
        try:
            pool = get_pool()
            import uuid as _uuid
            rows = await pool.fetch(
                """
                SELECT c.id::text AS chunk_id, a.title AS asset_title,
                       a.asset_type, a.source_slug, c.text, c.page_number
                FROM chunk c JOIN asset a ON a.id = c.asset_id
                WHERE c.id = ANY($1::uuid[])
                """,
                [_uuid.UUID(cid) for cid in chunk_ids],
            )
            chunk_meta = {r["chunk_id"]: dict(r) for r in rows}
        except Exception as exc:
            log.warning("Archivist context enrichment failed: %s", exc)

    enriched = []
    for r in filtered:
        cid = r.get("chunk_id")
        meta = chunk_meta.get(cid, {})
        enriched.append({
            "asset_id": r.get("asset_id"),
            "title": meta.get("asset_title") or r.get("source_slug", "Unknown"),
            "source": r.get("source_slug", "Unknown"),
            "page": r.get("page_number"),
            "score": r.get("score", 0),
            "text": meta.get("text") or r.get("text_snippet", ""),
        })

    return enriched


def build_rag_answer(question: str, chunks: list[dict]) -> str:
    """Build a formatted answer from retrieved chunks without an LLM."""
    if not chunks:
        return (
            "I couldn't find relevant documents matching your question. "
            "Try rephrasing or using more specific terms related to UAP programs, "
            "incidents, or government agencies."
        )

    sources_seen = set()
    answer_parts = [
        f"Based on {len(chunks)} relevant document sections from the archive:\n\n"
    ]

    for i, chunk in enumerate(chunks, 1):
        source = chunk["source"]
        title = chunk["title"]
        page = chunk["page"]
        score = chunk["score"]
        text = chunk["text"]

        if len(text) > 600:
            text = text[:600].rsplit(" ", 1)[0] + "..."

        page_ref = f", p.{page}" if page else ""
        answer_parts.append(
            f"**[{i}] {title}** ({source}{page_ref}, relevance: {score:.0%})\n"
            f"> {text}\n\n"
        )
        sources_seen.add(f"{source}: {title}")

    answer_parts.append(
        f"---\n*{len(sources_seen)} source documents referenced. "
        f"Use the Search page for deeper exploration.*"
    )

    return "".join(answer_parts)


async def stream_answer(question: str) -> AsyncIterator[str]:
    """Stream SSE events for a RAG answer."""
    yield _sse_event("status", "Searching archive...")

    chunks = await get_context_chunks(question)

    yield _sse_event("status", f"Found {len(chunks)} relevant sections")

    if settings.ai_api_key:
        async for event in _stream_llm_answer(question, chunks):
            yield event
    else:
        answer = build_rag_answer(question, chunks)
        for paragraph in answer.split("\n\n"):
            yield _sse_event("token", paragraph + "\n\n")

    yield _sse_event("sources", "", metadata={
        "count": len(chunks),
        "sources": [
            {"title": c["title"], "source": c["source"], "score": c["score"]}
            for c in chunks
        ],
    })
    yield _sse_event("done", "")


async def _stream_llm_answer(question: str, chunks: list[dict]) -> AsyncIterator[str]:
    """Stream answer via external LLM API with retrieved context."""
    try:
        import httpx
    except ImportError:
        yield _sse_event("token", build_rag_answer(question, chunks))
        return

    context = "\n\n---\n\n".join(
        f"[{c['source']}] {c['title']} (p.{c['page'] or '?'}):\n{c['text'][:800]}"
        for c in chunks
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": (
            f"Question: {question}\n\n"
            f"Relevant document excerpts from the archive:\n\n{context}\n\n"
            f"Answer the question using these sources. Cite document titles and agencies."
        )},
    ]

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": settings.ai_api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": settings.ai_model,
                    "max_tokens": 1024,
                    "stream": True,
                    "messages": messages,
                },
            )

            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data = json.loads(line[6:])
                    if data.get("type") == "content_block_delta":
                        text = data.get("delta", {}).get("text", "")
                        if text:
                            yield _sse_event("token", text)
    except Exception as exc:
        log.warning("LLM streaming failed, falling back to RAG: %s", exc)
        yield _sse_event("token", build_rag_answer(question, chunks))


def _sse_event(event_type: str, content: str, metadata: dict | None = None) -> str:
    payload = {"type": event_type, "content": content}
    if metadata:
        payload["metadata"] = metadata
    return f"data: {json.dumps(payload)}\n\n"
