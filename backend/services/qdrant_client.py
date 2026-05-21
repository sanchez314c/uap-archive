"""Qdrant vector DB client wrapper.

Thin layer for health checks and search. Connection initialized at app startup.
"""

from __future__ import annotations

from backend.config import settings

_client = None
_available = False


def init_client() -> None:
    """Initialize Qdrant client. Non-fatal if Qdrant is unreachable."""
    global _client, _available
    try:
        from qdrant_client import QdrantClient
        _client = QdrantClient(
            host=settings.qdrant_host,
            port=settings.qdrant_port,
            timeout=5,
        )
        # Quick connectivity check
        _client.get_collections()
        _available = True
    except Exception:
        _client = None
        _available = False


def is_available() -> bool:
    return _available


def get_client():
    return _client


async def search_vectors(collection: str, vector: list[float], limit: int = 50) -> list[dict]:
    """Search a Qdrant collection. Returns empty list if unavailable."""
    if not _available or not _client:
        return []
    try:
        results = _client.search(
            collection_name=collection,
            query_vector=vector,
            limit=limit,
        )
        return [
            {
                "id": r.id,
                "score": r.score,
                **r.payload,
            }
            for r in results
        ]
    except Exception:
        return []
