"""AI agent endpoints: SSE streaming and simple JSON."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.models import AskRequest
from backend.services.archivist import stream_answer, get_context_chunks, build_rag_answer

router = APIRouter(tags=["ask"])

_limiter = Limiter(key_func=get_remote_address)


@router.post("/api/ask", summary="Ask the UAP Archivist (SSE streaming)")
@_limiter.limit("20/minute")
async def ask_archivist(request: Request, body: AskRequest):
    return StreamingResponse(
        stream_answer(body.question),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/api/ask", summary="Ask the UAP Archivist (JSON response)")
@_limiter.limit("20/minute")
async def ask_archivist_get(request: Request, q: str = Query(..., min_length=1)):
    chunks = await get_context_chunks(q)
    answer = build_rag_answer(q, chunks)
    return {
        "answer": answer,
        "model": "rag-retrieval",
        "citations": [
            {
                "asset_id": c.get("asset_id") or "",
                "title": c["title"],
                "page": c["page"],
                "quote": c["text"][:200] if c.get("text") else "",
            }
            for c in chunks
        ],
    }
