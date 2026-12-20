"""UAP Archivist AI agent with RAG over the full document corpus."""

from __future__ import annotations

import json
import logging
import time
from typing import AsyncIterator

from backend.config import settings
from backend.db import get_pool, get_ro_pool
from backend.services.qdrant_client import is_available as qdrant_available
from backend.services.qdrant_client import search_text
from backend.services.sql_guard import run_query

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

FETCH_K = 60
RETURN_K = 8
MIN_SCORE = 0.35

# ── Analytical agent (tool-calling) ───────────────────────────────────────────
MAX_TOOL_ROUNDS = 4
MAX_QUERIES = 6
AGENT_TIME_BUDGET_S = 90

# Schema doc handed to the model. Describes ONLY the curated read-only views
# (agent.v_sightings, agent.v_documents). Extended as later phases add columns.
ANALYTICAL_SCHEMA = """You can run read-only SQL via the query_database tool against these PostgreSQL views:

agent.v_sightings — 149,303 civilian UFO sighting reports (NUFORC + GEIPAN):
  id uuid, source text ('NUFORC'|'GEIPAN'), date date, year int,
  city text, state text, country_norm text ('US','FR',...),
  latitude double precision, longitude double precision, shape text,
  duration_seconds int, has_coords bool, has_text bool,
  distance_to_water_km double precision, water_kind text ('ocean'|'lake'|'river'),
  distance_to_military_km double precision, nearest_base_name text
  Notes: 132,963 of 149,303 have coordinates (filter has_coords). Coordinates are
  CITY-CENTROID geocoded (±5-15 km), not exact. Shapes are free-text categories
  (light, triangle, circle, disk, sphere, oval, fireball, ...).
  Spatial: distance_to_water_km is the distance to the NEAREST ocean shoreline,
  major lake, or major river (water_kind says which). distance_to_military_km is
  distance to the nearest US military installation boundary; it is NULL for
  non-US (GEIPAN) rows, so exclude NULLs when computing military-proximity rates.
  "Near water" has no fixed cutoff — report the rate at 5 km, 10 km, and 25 km
  so the reader sees how sensitive it is (city-centroid error dominates at 10 km).
  military_relation classifies each report's military connection:
    'witness_military'  — the witness is/was military personnel
    'military_activity' — military assets/activity central to the sighting (jets,
                          radar tracking, exercises)
    'mentions_military' — military mentioned only incidentally
    'near_installation' — within 10 km of a base but NO military mention in text
                          (largely a population-density proxy, NOT involvement)
    'none'              — no military connection
  HEADLINE "military-related" = military_relation IN ('witness_military',
  'military_activity'). Report near_installation SEPARATELY and never fold it
  into the headline (it conflates "seen by a sailor" with "lives near a base").
  military_confidence (0-1) is the classifier's confidence. The convenience view
  agent.v_military_sightings is v_sightings pre-filtered to the headline two.

agent.v_documents — 870 declassified PDF documents:
  id uuid, title text, source_slug text, asset_type text, doc_type text,
  date date, year int, page_count int, classification text"""

ANALYTICAL_RULES = """Rules for analytical answers:
- ALWAYS report the count (N), the denominator, and exclusions. If you filter
  has_coords or has_text, say how many rows that drops.
- For any "what percentage" / "are X more likely" question, ALSO compute the
  BASELINE — the same rate for the complementary group — so the figure is
  interpretable on its own.
- These are civilian self-reports geocoded to city centroids (±5-15 km). State
  that caveat whenever location precision affects the answer.
- Write standard PostgreSQL. Query ONLY the two views above. One statement per
  call, SELECT/WITH only. Use the tool to get real numbers — never guess them.
- Once you have the numbers you need, stop calling tools and write the answer."""

ANALYTICAL_SYSTEM_PROMPT = f"""{SYSTEM_PROMPT}

You can compute real statistics over the archive, not just retrieve documents.

{ANALYTICAL_SCHEMA}

You also have semantic_search to find relevant document passages by meaning.

{ANALYTICAL_RULES}"""

_QUERY_DB_TOOL = {
    "type": "function",
    "function": {
        "name": "query_database",
        "description": (
            "Run a read-only SQL SELECT against the analytical views to count, "
            "aggregate, or compute statistics. Use for any 'how many', 'what "
            "percentage', 'most common', trend, or comparison question."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": (
                        "A single read-only PostgreSQL SELECT or WITH...SELECT "
                        "over agent.v_sightings and/or agent.v_documents."
                    ),
                }
            },
            "required": ["sql"],
        },
    },
}

_SEMANTIC_TOOL = {
    "type": "function",
    "function": {
        "name": "semantic_search",
        "description": (
            "Find relevant document passages by meaning. Use for qualitative "
            "questions about what documents say, not for counting."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Natural-language search query.",
                }
            },
            "required": ["query"],
        },
    },
}

_AGENT_TOOLS = [_QUERY_DB_TOOL, _SEMANTIC_TOOL]


def _is_garbled(text: str) -> bool:
    """Detect garbled OCR / raw PDF binary data that shouldn't be in results."""
    if not text or len(text.strip()) < 20:
        return True
    if any(
        m in text
        for m in ["endstream", "endobj", "/Type/", "/Subtype/", "/Filter/", "/XObject"]
    ):
        return True
    words = [
        w for w in text.split() if len(w) >= 3 and sum(1 for c in w if c.isalpha()) >= 2
    ]
    if len(words) < 5:
        return True
    alpha = sum(1 for c in text if c.isalpha())
    if alpha / max(len(text), 1) < 0.35:
        return True
    return False


def _is_table_chunk(text: str) -> bool:
    """Detect statistical/regression table chunks that score high on keyword
    overlap but contain no useful narrative content."""
    if not text:
        return False
    import re

    upper = text.upper()
    has_table_header = bool(re.search(r"TABLE\s+[A-Z]?\d", upper))
    decimal_count = len(re.findall(r"\d+\.\d+", text))
    if has_table_header and decimal_count >= 2:
        return True
    cleaned = text.replace(" ", "").replace("\n", "")
    if not cleaned:
        return False
    table_chars = sum(1 for c in cleaned if c in "0123456789.*()+-|")
    return table_chars / len(cleaned) > 0.40


def _text_hash(text: str) -> str:
    """Short content hash for dedup across sources."""
    snippet = (text or "")[:200].strip().lower()
    return snippet


async def get_context_chunks(question: str) -> list[dict]:
    """Retrieve relevant document chunks via semantic search."""
    if not qdrant_available():
        return []

    results = await search_text("uap_chunks", question, limit=FETCH_K)
    filtered = [r for r in results if r.get("score", 0) >= MIN_SCORE]

    if not filtered:
        return []

    # --- Dedup by text content (catches same doc from DTIC + MIXED) ---
    seen_text: dict[str, dict] = {}
    for r in filtered:
        key = _text_hash(r.get("text_snippet", ""))
        existing = seen_text.get(key)
        if existing is None or r.get("score", 0) > existing.get("score", 0):
            seen_text[key] = r
    filtered = sorted(seen_text.values(), key=lambda r: r.get("score", 0), reverse=True)

    # --- Filter garbled OCR + statistical table chunks ---
    filtered = [r for r in filtered if not _is_garbled(r.get("text_snippet", ""))]
    filtered = [r for r in filtered if not _is_table_chunk(r.get("text_snippet", ""))]

    # --- Diversity cap: max 2 chunks sharing same text prefix (same doc) ---
    prefix_count: dict[str, int] = {}
    diverse: list[dict] = []
    for r in filtered:
        prefix = (r.get("text_snippet", "") or "")[:80].strip().lower()
        count = prefix_count.get(prefix, 0)
        if count >= 2:
            continue
        prefix_count[prefix] = count + 1
        diverse.append(r)
    filtered = diverse[:RETURN_K]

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
        enriched.append(
            {
                "asset_id": r.get("asset_id"),
                "title": meta.get("asset_title") or r.get("source_slug", "Unknown"),
                "source": r.get("source_slug", "Unknown"),
                "page": r.get("page_number"),
                "score": r.get("score", 0),
                "text": meta.get("text") or r.get("text_snippet", ""),
            }
        )

    return enriched


def build_rag_answer(question: str, chunks: list[dict]) -> str:
    """Build a formatted answer from retrieved chunks without an LLM."""
    if not chunks:
        return (
            "No matching documents found in the archive. "
            "Try different keywords. The archive contains declassified government "
            "reports, congressional testimony, military documents, and sighting databases."
        )

    unique_docs = {}
    for chunk in chunks:
        title = chunk["title"]
        if title not in unique_docs:
            unique_docs[title] = {
                "source": chunk["source"],
                "best_score": chunk["score"],
                "excerpts": [],
            }
        if len(unique_docs[title]["excerpts"]) < 2:
            text = chunk["text"]
            if len(text) > 500:
                text = text[:500].rsplit(" ", 1)[0] + "..."
            page_ref = f" (p.{chunk['page']})" if chunk["page"] else ""
            unique_docs[title]["excerpts"].append(f"{text}{page_ref}")

    parts = [
        f"Found **{len(chunks)} relevant sections** across "
        f"**{len(unique_docs)} documents** in the archive:\n\n"
    ]

    for i, (title, info) in enumerate(unique_docs.items(), 1):
        parts.append(
            f"### [{i}] {title}\n"
            f"**Source**: {info['source']} | **Relevance**: {info['best_score']:.0%}\n\n"
        )
        for excerpt in info["excerpts"]:
            parts.append(f"> {excerpt}\n\n")

    parts.append(
        "---\n*These are the most relevant excerpts from the archive. "
        "For analytical questions (proportions, trends, comparisons), "
        "AI-powered analysis is available when the language model is active.*"
    )

    return "".join(parts)


async def stream_answer(question: str) -> AsyncIterator[str]:
    """Entry point. Routes to the analytical tool-using agent when both an LLM
    key and the read-only pool are configured; otherwise plain RAG.

    The agentic path can count, aggregate, and compute statistics; the RAG path
    retrieves and narrates passages. On any agentic failure we fall back to RAG
    so a question is never left unanswered.
    """
    if settings.ai_api_key and get_ro_pool() is not None:
        try:
            async for event in _stream_agentic_answer(question):
                yield event
            return
        except Exception as exc:  # noqa: BLE001 — last-resort safety net
            log.warning("Agentic path failed, falling back to RAG: %s", exc)
            yield _sse_event("status", "Retrieving documents...")

    async for event in _stream_rag_answer(question):
        yield event


async def _stream_rag_answer(question: str) -> AsyncIterator[str]:
    """Stream SSE events for a plain RAG answer (no tools)."""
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

    yield _sse_event(
        "sources",
        "",
        metadata={
            "count": len(chunks),
            "sources": [
                {
                    "title": c["title"],
                    "source": c["source"],
                    "score": c["score"],
                    "asset_id": c.get("asset_id") or "",
                    "page": c.get("page"),
                }
                for c in chunks
            ],
        },
    )
    yield _sse_event("done", "")


def _compact_result(result: dict) -> dict:
    """Trim a run_query result to what the model needs to reason."""
    if result.get("error"):
        return {"error": result["error"]}
    return {
        "columns": result.get("columns", []),
        "rows": result.get("rows", []),
        "row_count": result.get("row_count", 0),
        "truncated": result.get("truncated", False),
    }


async def _run_tool(
    name: str, args: dict, question: str, state: dict
) -> tuple[list[str], str]:
    """Execute one tool call. Returns (SSE events to emit, content for model)."""
    events: list[str] = []
    if name == "query_database":
        state["queries"] += 1
        sql = (args.get("sql") or "").strip()
        events.append(_sse_event("status", f"Running query {state['queries']}..."))
        events.append(_sse_event("tool", "query_database", metadata={"sql": sql}))
        result = await run_query(sql)
        state["executed"].append(
            {
                "sql": result.get("sql", sql),
                "row_count": result.get("row_count"),
                "error": result.get("error"),
            }
        )
        return events, json.dumps(_compact_result(result))[:4000]

    if name == "semantic_search":
        q = args.get("query") or question
        events.append(_sse_event("status", "Searching documents..."))
        chunks = await get_context_chunks(q)
        for c in chunks:
            state["doc_sources"].append(
                {
                    "title": c["title"],
                    "source": c["source"],
                    "score": c["score"],
                    "asset_id": c.get("asset_id") or "",
                    "page": c.get("page"),
                }
            )
        payload = [
            {
                "title": c["title"],
                "source": c["source"],
                "page": c.get("page"),
                "text": (c.get("text") or "")[:500],
            }
            for c in chunks
        ]
        return events, json.dumps(payload)[:4000]

    return [], json.dumps({"error": f"Unknown tool '{name}'"})


async def _chat_once(messages: list[dict], use_tools: bool) -> dict:
    """One non-streaming chat turn. Returns the assistant message dict.

    Tool-decision turns run non-streamed so tool_calls arrive as one clean JSON
    body (no streamed-delta reassembly).
    """
    import httpx

    body: dict = {
        "model": settings.ai_model,
        "max_tokens": 2048,
        "stream": False,
        "messages": messages,
        "temperature": 0.1,
    }
    if use_tools:
        body["tools"] = _AGENT_TOOLS

    base_url = settings.ai_base_url.rstrip("/")
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.ai_api_key}",
                "Content-Type": "application/json",
            },
            json=body,
        )
        resp.raise_for_status()
        data = resp.json()
    return data["choices"][0]["message"]


async def _stream_agentic_answer(question: str) -> AsyncIterator[str]:
    """Tool-using agent: lets the model write SQL against the read-only views,
    runs it, then streams a grounded answer. Falls through to RAG (via the
    caller) on hard failure."""
    start = time.monotonic()
    yield _sse_event("status", "Analyzing question...")

    messages: list[dict] = [
        {"role": "system", "content": ANALYTICAL_SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    state = {"queries": 0, "executed": [], "doc_sources": []}
    malformed = 0

    for _round in range(MAX_TOOL_ROUNDS):
        if time.monotonic() - start > AGENT_TIME_BUDGET_S:
            break

        msg = await _chat_once(messages, use_tools=True)
        tool_calls = msg.get("tool_calls") or []

        if not tool_calls:
            break  # model is ready to answer; stream it below

        messages.append(
            {
                "role": "assistant",
                "content": msg.get("content") or "",
                "tool_calls": tool_calls,
            }
        )

        for tc in tool_calls:
            fn = tc.get("function", {})
            name = fn.get("name", "")
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                malformed += 1
                args = {}
            tool_id = tc.get("id") or f"call_{len(messages)}"

            events, content = await _run_tool(name, args, question, state)
            for ev in events:
                yield ev
            messages.append(
                {"role": "tool", "tool_call_id": tool_id, "content": content}
            )

        if state["queries"] >= MAX_QUERIES or malformed >= 2:
            break

    yield _sse_event("status", "Composing answer...")
    async for event in _stream_final_answer(messages):
        yield event

    yield _sse_event(
        "sources",
        "",
        metadata={
            "count": len(state["doc_sources"]),
            "sources": state["doc_sources"],
            "sql": state["executed"],
        },
    )
    yield _sse_event("done", "")


async def _stream_final_answer(messages: list[dict]) -> AsyncIterator[str]:
    """Stream the final answer turn (tools disabled so the model commits to
    prose). Reuses the reasoning_content/content SSE handling."""
    import httpx

    base_url = settings.ai_base_url.rstrip("/")
    # Nudge finality without re-sending the whole system prompt.
    convo = messages + [
        {
            "role": "user",
            "content": (
                "Write the final answer now using the query results above. "
                "Report N, the denominator, exclusions, and the baseline where "
                "relevant. Do not call any more tools."
            ),
        }
    ]
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.ai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.ai_model,
                    "max_tokens": 4096,
                    "stream": True,
                    "messages": convo,
                    "temperature": 0.3,
                },
            )
            in_reasoning = False
            async for line in response.aiter_lines():
                line = line.strip()
                if not line.startswith("data: "):
                    continue
                payload = line[6:]
                if payload == "[DONE]":
                    break
                try:
                    data = json.loads(payload)
                    delta = data.get("choices", [{}])[0].get("delta", {})
                    if delta.get("reasoning_content") and not in_reasoning:
                        in_reasoning = True
                        yield _sse_event("status", "Reasoning...")
                    content = delta.get("content", "")
                    if content:
                        in_reasoning = False
                        yield _sse_event("token", content)
                except (json.JSONDecodeError, IndexError, KeyError):
                    continue
    except Exception as exc:
        log.warning("Final-answer streaming failed: %s", exc)
        yield _sse_event(
            "token",
            "I gathered the data but couldn't compose the narrative answer. "
            "The query results are shown in the methodology panel.",
        )


async def _stream_llm_answer(question: str, chunks: list[dict]) -> AsyncIterator[str]:
    """Stream answer via GLM (OpenAI-compatible) with retrieved context."""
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
        {
            "role": "user",
            "content": (
                f"Question: {question}\n\n"
                f"Relevant document excerpts from the archive:\n\n{context}\n\n"
                f"Answer the question using these sources. Cite document titles and agencies. "
                f"If the sources don't directly answer the question, analyze what IS available "
                f"and explain what the archive does and doesn't contain on this topic."
            ),
        },
    ]

    base_url = settings.ai_base_url.rstrip("/")

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.ai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.ai_model,
                    "max_tokens": 4096,
                    "stream": True,
                    "messages": messages,
                    "temperature": 0.3,
                },
            )

            in_reasoning = False
            async for line in response.aiter_lines():
                line = line.strip()
                if not line.startswith("data: "):
                    continue
                payload = line[6:]
                if payload == "[DONE]":
                    break
                try:
                    data = json.loads(payload)
                    delta = data.get("choices", [{}])[0].get("delta", {})
                    reasoning = delta.get("reasoning_content", "")
                    content = delta.get("content", "")
                    if reasoning:
                        if not in_reasoning:
                            in_reasoning = True
                            yield _sse_event("status", "Analyzing sources...")
                    if content:
                        if in_reasoning:
                            in_reasoning = False
                        yield _sse_event("token", content)
                except (json.JSONDecodeError, IndexError, KeyError):
                    continue
    except Exception as exc:
        log.warning("LLM streaming failed, falling back to RAG: %s", exc)
        yield _sse_event("token", build_rag_answer(question, chunks))


def _sse_event(event_type: str, content: str, metadata: dict | None = None) -> str:
    payload = {"type": event_type, "content": content}
    if metadata:
        payload["metadata"] = metadata
    return f"data: {json.dumps(payload)}\n\n"
