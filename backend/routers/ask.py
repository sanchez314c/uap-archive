"""AI agent SSE endpoint: streaming answers to user questions."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.models import AskRequest
from backend.services.archivist import stream_answer

router = APIRouter(tags=["ask"])

_limiter = Limiter(key_func=get_remote_address)


@router.post("/api/ask", summary="Ask the UAP Archivist (SSE streaming)")
@_limiter.limit("20/minute")
async def ask_archivist(request: Request, body: AskRequest):
    """Stream AI-generated answer as Server-Sent Events."""
    return StreamingResponse(
        stream_answer(body.question),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
