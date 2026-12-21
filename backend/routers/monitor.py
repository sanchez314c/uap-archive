"""Private monitoring endpoint. Requires secret key in query param.

Access via: /api/monitor?key=<MONITOR_KEY>
"""

from __future__ import annotations

import asyncio
import hmac
import ipaddress
import os
import subprocess

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.services.access_log import (
    get_connection_stats,
    get_recent_requests,
    get_recent_requests_db,
    get_suspicious_requests,
)
from backend.services.blocklist import block_ip, get_blocked_ips, unblock_ip
from backend.services.ip_intel import get_ip_requests, get_or_enrich_ip
from backend.services.sentinel import is_triggered as sentinel_triggered

router = APIRouter(prefix="/api/monitor", tags=["monitor"])

_DEFAULT_KEY = "tua-monitor-2026"
MONITOR_KEY = os.environ.get("UAP_MONITOR_KEY", _DEFAULT_KEY)

if MONITOR_KEY == _DEFAULT_KEY:
    import logging as _log
    _log.getLogger(__name__).warning(
        "UAP_MONITOR_KEY not set -- using default key. "
        "Set UAP_MONITOR_KEY env var to a cryptographic random value for production."
    )


def _verify_key(key: str) -> None:
    """Constant-time comparison to prevent timing attacks on the monitor key."""
    if not hmac.compare_digest(key.encode(), MONITOR_KEY.encode()):
        raise HTTPException(status_code=404, detail="Not found")


@router.get("/live", summary="Real-time request feed")
async def live_feed(key: str = Query(...), limit: int = Query(100, ge=1, le=500)):
    _verify_key(key)
    results = get_recent_requests(limit)
    if not results:
        results = await get_recent_requests_db(limit)
    return {"requests": results}


@router.get("/suspicious", summary="Flagged suspicious requests")
async def suspicious_feed(key: str = Query(...), limit: int = Query(50, ge=1, le=200)):
    _verify_key(key)
    return {"suspicious": get_suspicious_requests(limit)}


@router.get("/connections", summary="Active connection stats per IP")
async def connection_stats(key: str = Query(...)):
    _verify_key(key)
    stats = get_connection_stats()
    stats["sentinel_triggered"] = sentinel_triggered()
    return stats


@router.get("/ip/{ip}", summary="Full IP intelligence dossier")
async def ip_detail(ip: str, key: str = Query(...)):
    _verify_key(key)
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid IP address")
    intel = await get_or_enrich_ip(ip)
    recent = await get_ip_requests(ip, limit=500)
    return {"intel": intel, "recent_requests": recent}


class BlockRequest(BaseModel):
    ip: str
    reason: str = ""


@router.post("/block", summary="Block an IP address")
async def block_ip_endpoint(body: BlockRequest, key: str = Query(...)):
    _verify_key(key)
    try:
        ipaddress.ip_address(body.ip)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid IP address")
    await block_ip(body.ip, body.reason)
    return {"blocked": body.ip}


@router.post("/unblock", summary="Unblock an IP address")
async def unblock_ip_endpoint(body: BlockRequest, key: str = Query(...)):
    _verify_key(key)
    try:
        ipaddress.ip_address(body.ip)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid IP address")
    await unblock_ip(body.ip)
    return {"unblocked": body.ip}


@router.get("/blocked", summary="List all blocked IPs")
async def blocked_list(key: str = Query(...)):
    _verify_key(key)
    return {"blocked": await get_blocked_ips()}


@router.post(
    "/killswitch", summary="Take public site offline by stopping Cloudflare tunnel"
)
async def kill_switch(key: str = Query(...)):
    _verify_key(key)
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
        return {"status": "killed", "detail": "cloudflared.service stopped"}
    raise HTTPException(status_code=500, detail=f"Failed: {stderr.decode().strip()}")
