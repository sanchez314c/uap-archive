"""Shared rate limiter so routers can opt routes out of the global limit."""

from __future__ import annotations

from fastapi import Request
from slowapi import Limiter


def _get_real_ip(request: Request) -> str:
    """Extract real client IP. CF-Connecting-IP is authoritative behind Cloudflare Tunnel.
    X-Forwarded-For fallback uses LAST entry (the one CF appends), not first (client-spoofable).
    """
    cf_ip = request.headers.get("CF-Connecting-IP")
    if cf_ip:
        return cf_ip
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[-1].strip()
    return request.client.host if request.client else "0.0.0.0"


limiter = Limiter(key_func=_get_real_ip, default_limits=["60/minute"])
