"""Qdrant vector DB client wrapper with lazy-loaded sentence-transformer encoder."""

from __future__ import annotations

import logging

from backend.config import settings

log = logging.getLogger(__name__)

_client = None
_available = False
_encoder = None

EMBED_MODEL = "sentence-transformers/all-mpnet-base-v2"


def init_client() -> None:
    global _client, _available
    try:
        from qdrant_client import QdrantClient
        _client = QdrantClient(
            host=settings.qdrant_host,
            port=settings.qdrant_port,
            timeout=5,
            check_compatibility=False,
        )
        _client.get_collections()
        _available = True
        log.info("Qdrant connected at %s:%s", settings.qdrant_host, settings.qdrant_port)
    except Exception:
        _client = None
        _available = False


def _get_encoder():
    global _encoder
    if _encoder is None:
        from sentence_transformers import SentenceTransformer
        _encoder = SentenceTransformer(EMBED_MODEL)
        log.info("Loaded embedding model %s", EMBED_MODEL)
    return _encoder


def is_available() -> bool:
    return _available


def get_client():
    return _client


def encode_query(text: str) -> list[float]:
    encoder = _get_encoder()
    vec = encoder.encode(text, normalize_embeddings=True)
    return vec.tolist()


async def search_vectors(collection: str, vector: list[float], limit: int = 50) -> list[dict]:
    if not _available or not _client or not vector:
        return []
    try:
        response = _client.query_points(
            collection_name=collection,
            query=vector,
            limit=limit,
        )
        return [
            {
                "id": r.id,
                "score": r.score,
                **r.payload,
            }
            for r in response.points
        ]
    except Exception as exc:
        log.warning("Qdrant search failed: %s", exc)
        return []


async def search_text(collection: str, query: str, limit: int = 50) -> list[dict]:
    """Encode query text and search Qdrant. Returns empty list if unavailable."""
    if not _available or not _client:
        return []
    try:
        vector = encode_query(query)
        return await search_vectors(collection, vector, limit)
    except Exception as exc:
        log.warning("Semantic search failed: %s", exc)
        return []
