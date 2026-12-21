"""IP blocklist: in-memory set backed by PostgreSQL for persistence."""

from __future__ import annotations

import asyncio
import logging

from backend.db import get_pool

log = logging.getLogger(__name__)

_blocked: set[str] = set()
_refresh_task: asyncio.Task | None = None
_running = False


def is_blocked(ip: str) -> bool:
    return ip in _blocked


async def block_ip(ip: str, reason: str = "") -> None:
    pool = get_pool()
    await pool.execute(
        """INSERT INTO monitor_blocked_ips (ip, reason)
           VALUES ($1::inet, $2)
           ON CONFLICT (ip) DO UPDATE SET reason = $2, blocked_at = now()""",
        ip,
        reason,
    )
    _blocked.add(ip)
    log.info("Blocked IP: %s (%s)", ip, reason)


async def unblock_ip(ip: str) -> None:
    pool = get_pool()
    await pool.execute("DELETE FROM monitor_blocked_ips WHERE ip = $1::inet", ip)
    _blocked.discard(ip)
    log.info("Unblocked IP: %s", ip)


async def get_blocked_ips() -> list[dict]:
    pool = get_pool()
    rows = await pool.fetch(
        "SELECT host(ip) as ip, blocked_at, reason FROM monitor_blocked_ips ORDER BY blocked_at DESC"
    )
    return [
        {
            "ip": r["ip"],
            "blocked_at": r["blocked_at"].isoformat(),
            "reason": r["reason"] or "",
        }
        for r in rows
    ]


async def load_blocklist() -> None:
    """Load blocked IPs from DB into memory. Called on startup."""
    global _running, _refresh_task
    try:
        pool = get_pool()
        rows = await pool.fetch(
            "SELECT host(ip) as ip FROM monitor_blocked_ips WHERE expires_at IS NULL OR expires_at > now()"
        )
        _blocked.clear()
        for r in rows:
            _blocked.add(r["ip"])
        log.info("Loaded %d blocked IPs from database", len(_blocked))
    except Exception as e:
        log.warning("Failed to load blocklist: %s", e)
    _running = True
    _refresh_task = asyncio.create_task(_refresh_loop())


async def stop_blocklist() -> None:
    global _running, _refresh_task
    _running = False
    if _refresh_task:
        _refresh_task.cancel()
        try:
            await _refresh_task
        except asyncio.CancelledError:
            pass


async def _refresh_loop() -> None:
    """Refresh blocklist from DB every 30s (handles multi-worker sync)."""
    while _running:
        await asyncio.sleep(30)
        try:
            pool = get_pool()
            rows = await pool.fetch(
                "SELECT host(ip) as ip FROM monitor_blocked_ips WHERE expires_at IS NULL OR expires_at > now()"
            )
            _blocked.clear()
            for r in rows:
                _blocked.add(r["ip"])
        except Exception:
            pass
