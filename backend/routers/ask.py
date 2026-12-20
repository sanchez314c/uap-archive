"""AI agent endpoints: SSE streaming and simple JSON."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter

from backend.models import AskRequest
from backend.services.archivist import (
    build_rag_answer,
    get_context_chunks,
    stream_answer,
)


def _get_real_ip(request: Request) -> str:
    cf_ip = request.headers.get("CF-Connecting-IP")
    if cf_ip:
        return cf_ip
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[-1].strip()
    return request.client.host if request.client else "0.0.0.0"


router = APIRouter(tags=["ask"])

_limiter = Limiter(key_func=_get_real_ip)


@router.post("/api/ask", summary="Ask the UAP Archivist (SSE streaming)")
@_limiter.limit("5/minute")
async def ask_archivist(request: Request, body: AskRequest):
    if len(body.question) > 1000:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=400, detail="Question too long (max 1000 chars)"
        )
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
@_limiter.limit("5/minute")
async def ask_archivist_get(
    request: Request, q: str = Query(..., min_length=1, max_length=1000)
):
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
