"""Asyncpg connection pool management."""

import json

import asyncpg

_pool: asyncpg.Pool | None = None
_ro_pool: asyncpg.Pool | None = None


async def init_pool(dsn: str) -> asyncpg.Pool:
    """Create and store the global connection pool."""
    global _pool
    _pool = await asyncpg.create_pool(
        dsn,
        min_size=2,
        max_size=20,
        init=_set_json_codec,
    )
    return _pool


async def init_ro_pool(dsn: str) -> asyncpg.Pool | None:
    """Create the least-privilege read-only pool for the LLM SQL tool.

    Small by design (the archivist_ro role has CONNECTION LIMIT 4). Returns
    None when no DSN is configured so the agent degrades to RAG, not a crash.
    """
    global _ro_pool
    if not dsn:
        return None
    _ro_pool = await asyncpg.create_pool(
        dsn,
        min_size=1,
        max_size=4,
        init=_set_json_codec,
    )
    return _ro_pool


async def _set_json_codec(conn: asyncpg.Connection) -> None:
    """Configure JSONB codec so asyncpg returns dicts/lists, not strings."""
    await conn.set_type_codec(
        "jsonb",
        encoder=json.dumps,
        decoder=json.loads,
        schema="pg_catalog",
    )
    await conn.set_type_codec(
        "json",
        encoder=json.dumps,
        decoder=json.loads,
        schema="pg_catalog",
    )


async def close_pool() -> None:
    """Close the global connection pool."""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


async def close_ro_pool() -> None:
    """Close the read-only pool."""
    global _ro_pool
    if _ro_pool:
        await _ro_pool.close()
        _ro_pool = None


def get_pool() -> asyncpg.Pool:
    """Return the active pool or raise if not initialized."""
    if _pool is None:
        raise RuntimeError("Database pool not initialized. Call init_pool first.")
    return _pool


def get_ro_pool() -> asyncpg.Pool | None:
    """Return the read-only pool, or None if not configured/initialized."""
    return _ro_pool
