"""UAP Archivist AI agent.

Phase 1 stub: returns a placeholder response.
Phase 2 (post-embeddings): full tool-calling loop with search tools.
"""

from __future__ import annotations

import json
from typing import AsyncIterator

SYSTEM_PROMPT = """You are the UAP Archivist, an AI research assistant for The UAP Archive.
You have access to a comprehensive database of declassified government documents,
congressional testimony, military reports, sighting databases, and video evidence
related to Unidentified Anomalous Phenomena (UAP/UFO).

When answering questions:
- Cite specific documents by title and source agency when possible
- Distinguish between verified government releases and civilian reports
- Note classification levels and redaction status of source materials
- Flag when information comes from contested or unverified sources
- Provide document IDs so users can read primary sources themselves

You have tools to search documents, retrieve full text, query the sighting database,
look up UAP programs, and access video transcripts."""


async def stream_answer(question: str) -> AsyncIterator[str]:
    """Stream SSE events for an answer to the user's question.

    Currently a stub that returns a placeholder. Will be replaced with
    a full tool-calling agent loop when Qdrant embeddings are populated.
    """
    # SSE format: each event is "data: {json}\n\n"
    yield _sse_event("token", "I'm the UAP Archivist. ")
    yield _sse_event("token", "The AI search agent is not yet active ")
    yield _sse_event("token", f'for this archive. Your question was: "{question}". ')
    yield _sse_event("token", "Once the vector embeddings are populated, ")
    yield _sse_event("token", "I'll be able to search across 5,000+ declassified documents, ")
    yield _sse_event("token", "147,000 NARA Blue Book entries, and the full sighting database ")
    yield _sse_event("token", "to answer your questions with cited sources.")
    yield _sse_event("done", "")


def _sse_event(event_type: str, content: str, metadata: dict | None = None) -> str:
    payload = {"type": event_type, "content": content}
    if metadata:
        payload["metadata"] = metadata
    return f"data: {json.dumps(payload)}\n\n"
