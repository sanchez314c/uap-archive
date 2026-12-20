"""FastAPI application entrypoint for The UAP Archive backend."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.middleware.base import BaseHTTPMiddleware

from backend.config import settings
from backend.db import close_pool, close_ro_pool, init_pool, init_ro_pool
from backend.ratelimit import _get_real_ip, limiter  # noqa: E402
from backend.routers import (
    ask,
    browse,
    docs,
    entities,
    health,
    insights,
    monitor,
    nara,
    programs,
    search,
    sightings,
    sources,
    stats,
    timeline,
    videos,
)
from backend.services.access_log import (
    acquire_connection,
    log_request,
    purge_old_requests,
    release_connection,
    rotate_log,
    start_db_writer,
    stop_db_writer,
)
from backend.services.blocklist import is_blocked, load_blocklist, stop_blocklist
from backend.services.qdrant_client import init_client as init_qdrant
from backend.services.sentinel import start_sentinel, stop_sentinel


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage asyncpg pool + Qdrant client lifecycle."""
    rotate_log()
    await init_pool(settings.database_url)
    await init_ro_pool(settings.database_ro_url)
    init_qdrant()
    await start_db_writer()
    await load_blocklist()
    await start_sentinel()
    await purge_old_requests(days=30)
    yield
    await stop_sentinel()
    await stop_blocklist()
    await stop_db_writer()
    await close_ro_pool()
    await close_pool()


app = FastAPI(
    title="The UAP Archive API",
    description="Public-interest research portal for declassified UAP/UFO documents, sightings, and programs.",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://uap.jasonpaulmichaels.co",
        "http://localhost:3777",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    _FRAMEABLE_PREFIXES = ("/api/docs/", "/api/videos/")

    async def dispatch(self, request: Request, call_next):
        if "x-middleware-subrequest" in request.headers:
            return Response(status_code=403, content="Forbidden")
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        response.headers["X-XSS-Protection"] = "1; mode=block"
        path = request.url.path
        is_media = any(path.startswith(p) for p in self._FRAMEABLE_PREFIXES) and (
            path.endswith("/pdf")
            or path.endswith("/stream")
            or path.endswith("/thumbnail")
        )
        if is_media:
            response.headers["Content-Security-Policy"] = (
                "default-src 'none'; frame-ancestors 'self' http://localhost:* https://*.jasonpaulmichaels.co"
            )
        else:
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Content-Security-Policy"] = (
                "default-src 'none'; frame-ancestors 'none'"
            )
        return response


class AccessLogMiddleware(BaseHTTPMiddleware):
    """Log all requests + enforce per-IP connection limits."""

    async def dispatch(self, request: Request, call_next):
        import time as _time

        ip = _get_real_ip(request)
        path = request.url.path

        # Skip health checks from monitoring noise
        if path == "/api/health":
            return await call_next(request)

        # Blocklist enforcement (still log the attempt)
        if is_blocked(ip) and not path.startswith("/api/monitor"):
            log_request(
                ip=ip,
                method=request.method,
                path=path,
                status=403,
                duration_ms=0,
                user_agent=request.headers.get("user-agent", ""),
                country=request.headers.get("CF-IPCountry", ""),
                flag="BLOCKED",
            )
            return Response(
                content='{"detail":"Forbidden"}',
                status_code=403,
                media_type="application/json",
            )

        # Per-IP connection limiting
        if not await acquire_connection(ip):
            return Response(
                content='{"detail":"Too many connections from your IP. Try again shortly."}',
                status_code=429,
                media_type="application/json",
            )

        start = _time.time()
        try:
            response = await call_next(request)
            duration_ms = (_time.time() - start) * 1000
            log_request(
                ip=ip,
                method=request.method,
                path=path,
                status=response.status_code,
                duration_ms=duration_ms,
                user_agent=request.headers.get("user-agent", ""),
                country=request.headers.get("CF-IPCountry", ""),
            )
            return response
        finally:
            await release_connection(ip)


app.add_middleware(AccessLogMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

# Mount all routers
app.include_router(health.router)
app.include_router(stats.router)
app.include_router(browse.router)
app.include_router(search.router)
app.include_router(docs.router)
app.include_router(videos.router)
app.include_router(sources.router)
app.include_router(timeline.router)
app.include_router(sightings.router)
app.include_router(programs.router)
app.include_router(entities.router)
app.include_router(nara.router)
app.include_router(insights.router)
app.include_router(ask.router)
app.include_router(monitor.router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host="127.0.0.1",
        port=settings.backend_port,
        reload=True,
    )
