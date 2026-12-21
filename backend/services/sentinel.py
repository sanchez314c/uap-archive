"""Auto-defense sentinel: kills public tunnel if sustained attack detected.

Monitors flagged request rate. If threshold exceeded, stops cloudflared
and logs the event. Manual restart required after review.
"""

from __future__ import annotations

import asyncio
import logging
import os
import subprocess
import time
from collections import deque

log = logging.getLogger(__name__)

THRESHOLD = int(os.environ.get("UAP_SENTINEL_THRESHOLD", "50"))
WINDOW_SECS = int(os.environ.get("UAP_SENTINEL_WINDOW", "300"))
CHECK_INTERVAL = 30

_threat_times: deque[float] = deque()
_task: asyncio.Task | None = None
_running = False
_triggered = False

LOCAL_IPS = frozenset({"127.0.0.1", "::1", "localhost"})


def record_threat(ip: str) -> None:
    """Called from access_log when a request is flagged. O(1)."""
    if ip in LOCAL_IPS:
        return
    _threat_times.append(time.time())


def is_triggered() -> bool:
    return _triggered


async def start_sentinel() -> None:
    global _task, _running
    _running = True
    _task = asyncio.create_task(_watch_loop())
    log.info(
        "Sentinel active: auto-kill at %d threats in %ds window, checking every %ds",
        THRESHOLD,
        WINDOW_SECS,
        CHECK_INTERVAL,
    )


async def stop_sentinel() -> None:
    global _running, _task
    _running = False
    if _task:
        _task.cancel()
        try:
            await _task
        except asyncio.CancelledError:
            pass


async def _watch_loop() -> None:
    while _running:
        await asyncio.sleep(CHECK_INTERVAL)
        if _triggered:
            continue

        now = time.time()
        cutoff = now - WINDOW_SECS

        while _threat_times and _threat_times[0] < cutoff:
            _threat_times.popleft()

        count = len(_threat_times)
        if count >= THRESHOLD:
            await _auto_kill(count)


async def _auto_kill(count: int) -> None:
    global _triggered
    _triggered = True
    log.critical(
        "SENTINEL TRIGGERED: %d threats in %ds window (threshold: %d). Killing tunnel.",
        count,
        WINDOW_SECS,
        THRESHOLD,
    )

    try:
        proc = await asyncio.create_subprocess_exec(
            "sudo",
            "systemctl",
            "stop",
            "cloudflared.service",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode == 0:
            log.critical(
                "SENTINEL: cloudflared.service stopped. Manual restart required."
            )
        else:
            log.error(
                "SENTINEL: failed to stop cloudflared: %s", stderr.decode().strip()
            )
    except Exception as e:
        log.error("SENTINEL: exception stopping cloudflared: %s", e)
