"""Asyncpg connection pool management."""

import json
import asyncpg

_pool: asyncpg.Pool | None = None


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


def get_pool() -> asyncpg.Pool:
    """Return the active pool or raise if not initialized."""
    if _pool is None:
        raise RuntimeError("Database pool not initialized. Call init_pool first.")
    return _pool
