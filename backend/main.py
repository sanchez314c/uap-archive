"""FastAPI application entrypoint for The UAP Archive backend."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from backend.config import settings
from backend.db import close_pool, init_pool
from backend.services.qdrant_client import init_client as init_qdrant
from backend.routers import (
    ask,
    browse,
    docs,
    entities,
    health,
    insights,
    nara,
    programs,
    search,
    sightings,
    sources,
    stats,
    timeline,
    videos,
)

limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage asyncpg pool + Qdrant client lifecycle."""
    await init_pool(settings.database_url)
    init_qdrant()
    yield
    await close_pool()


app = FastAPI(
    title="The UAP Archive API",
    description="Public-interest research portal for declassified UAP/UFO documents, sightings, and programs.",
    version="0.1.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=settings.backend_port,
        reload=True,
    )
