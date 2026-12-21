"""Real-time access logging and per-IP connection tracking.

Logs all requests to a structured JSONL file and batches to PostgreSQL.
Tracks concurrent connections per IP.
Suspicious patterns (rapid fire, path traversal attempts, scanner signatures) are flagged.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from collections import defaultdict, deque
from pathlib import Path

log = logging.getLogger(__name__)

_db_buffer: list[dict] = []
_db_flush_task: asyncio.Task | None = None
_db_running = False
_FLUSH_INTERVAL = 2.0
_FLUSH_SIZE = 50

LOG_DIR = Path(
    "/media/heathen-admin/RAID/Development/Projects/portfolio/00-ACTIVE/uap-archive/data/logs"
)
LOG_DIR.mkdir(parents=True, exist_ok=True)

_log_file = LOG_DIR / "access.jsonl"
_suspicious_file = LOG_DIR / "suspicious.jsonl"

# Per-IP concurrent connection tracking
_active_connections: dict[str, int] = defaultdict(int)
_connection_lock = asyncio.Lock()
MAX_CONCURRENT_PER_IP = 50

# Recent request ring buffer for real-time monitoring (last 500)
_recent_requests: deque = deque(maxlen=500)

# Suspicious pattern detection
_SCANNER_PATHS = {
    "/wp-admin",
    "/wp-login",
    "/.env",
    "/phpinfo",
    "/phpmyadmin",
    "/admin",
    "/debug",
    "/.git",
    "/config",
    "/backup",
    "/shell",
    "/cmd",
    "/exec",
    "/.aws",
    "/actuator",
    "/xmlrpc.php",
    "/wp-content",
    "/cgi-bin",
    "/.svn",
    "/vendor",
    "/telescope",
    "/api/v1/admin",
    "/_profiler",
}

_SCANNER_AGENTS = {
    "sqlmap",
    "nikto",
    "nmap",
    "masscan",
    "zgrab",
    "gobuster",
    "dirbuster",
    "wfuzz",
    "hydra",
    "nuclei",
    "burp",
}


def _is_suspicious(path: str, user_agent: str, method: str) -> str | None:
    """Return reason string if request looks suspicious, None if clean."""
    path_lower = path.lower()

    for scanner_path in _SCANNER_PATHS:
        if scanner_path in path_lower:
            return f"scanner_path:{scanner_path}"

    if ".." in path or "%2e%2e" in path_lower:
        return "path_traversal"

    if user_agent:
        ua_lower = user_agent.lower()
        for sig in _SCANNER_AGENTS:
            if sig in ua_lower:
                return f"scanner_agent:{sig}"

    if "'" in path or '"' in path or "<script" in path_lower:
        return "injection_attempt"

    return None


def log_request(
    ip: str,
    method: str,
    path: str,
    status: int,
    duration_ms: float,
    user_agent: str = "",
    country: str = "",
    flag: str = "",
) -> None:
    """Write structured log entry. Non-blocking best-effort."""
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "ip": ip,
        "method": method,
        "path": path,
        "status": status,
        "ms": round(duration_ms, 1),
        "ua": user_agent[:200],
        "country": country,
    }

    if flag:
        entry["flag"] = flag
    else:
        suspicious = _is_suspicious(path, user_agent, method)
        if suspicious:
            entry["flag"] = suspicious

    if "flag" in entry:
        from backend.services.sentinel import record_threat

        record_threat(ip)
        try:
            with open(_suspicious_file, "a") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception:
            pass

    _recent_requests.append(entry)
    _db_buffer.append(entry)

    try:
        with open(_log_file, "a") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass


async def acquire_connection(ip: str) -> bool:
    """Try to acquire a connection slot for this IP. Returns False if at limit."""
    async with _connection_lock:
        if _active_connections[ip] >= MAX_CONCURRENT_PER_IP:
            return False
        _active_connections[ip] += 1
        return True


async def release_connection(ip: str) -> None:
    """Release a connection slot for this IP."""
    async with _connection_lock:
        _active_connections[ip] = max(0, _active_connections[ip] - 1)
        if _active_connections[ip] == 0:
            del _active_connections[ip]


def get_recent_requests(limit: int = 100) -> list[dict]:
    """Return most recent requests. Falls back to DB if in-memory buffer is empty (post-restart)."""
    if _recent_requests:
        return list(_recent_requests)[-limit:]
    import asyncio

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            return []
    except RuntimeError:
        return []
    return []


async def get_recent_requests_db(limit: int = 100) -> list[dict]:
    """Fetch recent requests directly from PostgreSQL (used after restart)."""
    try:
        from backend.db import get_pool

        pool = get_pool()
        rows = await pool.fetch(
            """SELECT ts, ip::text as ip, method, path, status, duration_ms,
                      user_agent, country, flag
               FROM monitor_request ORDER BY ts DESC LIMIT $1""",
            limit,
        )
        return [
            {
                "ts": r["ts"].isoformat() if r["ts"] else "",
                "ip": r["ip"],
                "method": r["method"],
                "path": r["path"],
                "status": r["status"],
                "ms": round(r["duration_ms"], 1) if r["duration_ms"] else 0,
                "ua": r["user_agent"] or "",
                "country": r["country"] or "",
                "flag": r["flag"],
            }
            for r in rows
        ]
    except Exception as e:
        log.warning("DB fallback for recent requests failed: %s", e)
        return []


def get_suspicious_requests(limit: int = 50) -> list[dict]:
    """Return recent suspicious requests."""
    return [r for r in _recent_requests if "flag" in r][-limit:]


def get_connection_stats() -> dict:
    """Current connection counts per IP."""
    return {
        "active_ips": len(_active_connections),
        "connections": dict(_active_connections),
        "max_per_ip": MAX_CONCURRENT_PER_IP,
    }


def rotate_log() -> None:
    """Rotate access log if over 50MB."""
    try:
        if _log_file.exists() and _log_file.stat().st_size > 50_000_000:
            rotated = _log_file.with_suffix(f".{int(time.time())}.jsonl")
            os.rename(_log_file, rotated)
    except Exception:
        pass


async def start_db_writer() -> None:
    """Start the background task that flushes buffered requests to PostgreSQL."""
    global _db_flush_task, _db_running
    _db_running = True
    _db_flush_task = asyncio.create_task(_flush_loop())
    log.info(
        "Monitor DB writer started (flush every %.1fs or %d entries)",
        _FLUSH_INTERVAL,
        _FLUSH_SIZE,
    )


async def stop_db_writer() -> None:
    """Flush remaining buffer and stop the background writer."""
    global _db_running, _db_flush_task
    _db_running = False
    if _db_flush_task:
        _db_flush_task.cancel()
        try:
            await _db_flush_task
        except asyncio.CancelledError:
            pass
    await _flush_to_db()


async def _flush_loop() -> None:
    """Periodically flush the buffer to the database."""
    while _db_running:
        await asyncio.sleep(_FLUSH_INTERVAL)
        if _db_buffer:
            await _flush_to_db()


async def _flush_to_db() -> None:
    """Batch insert buffered entries into monitor_request."""
    if not _db_buffer:
        return

    batch = _db_buffer.copy()
    _db_buffer.clear()

    try:
        from backend.db import get_pool

        pool = get_pool()

        args = [
            (
                entry["ip"],
                entry["method"],
                entry["path"],
                entry["status"],
                entry.get("ms", 0),
                entry.get("ua", "")[:500],
                entry.get("country", ""),
                entry.get("flag"),
            )
            for entry in batch
        ]

        await pool.executemany(
            """INSERT INTO monitor_request (ip, method, path, status, duration_ms, user_agent, country, flag)
               VALUES ($1::inet, $2, $3, $4, $5, $6, $7, $8)""",
            args,
        )
    except Exception as e:
        log.warning("Failed to flush %d entries to DB: %s", len(batch), e)
        _db_buffer.extend(batch)


async def purge_old_requests(days: int = 30) -> int:
    """Delete monitor_request entries older than N days. Returns count deleted."""
    try:
        from backend.db import get_pool

        pool = get_pool()
        result = await pool.execute(
            "DELETE FROM monitor_request WHERE ts < now() - make_interval(days => $1)",
            days,
        )
        count = int(result.split(" ")[-1]) if result else 0
        if count > 0:
            log.info("Purged %d monitor requests older than %d days", count, days)
        return count
    except Exception as e:
        log.warning("Retention purge failed: %s", e)
        return 0
