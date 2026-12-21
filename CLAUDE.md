# The UAP Archive (TUA)

Public-interest UAP/UFO research portal. Full-stack: Next.js 16 + FastAPI + PostgreSQL + Qdrant + Electron.

## Quick Reference

- **Backend**: `make backend` (uvicorn on 127.0.0.1:47143)
- **Frontend**: `make frontend` (next dev on :3777)
- **Database**: PostgreSQL 16, database `uap_archive`
- **Vector DB**: Qdrant on :41146
- **Monitor**: Electron app in `./monitor/`
- **Public**: uap.jasonpaulmichaels.co (frontend), uap-api.jasonpaulmichaels.co (API)

## Project Structure

```
backend/
  main.py          - FastAPI app entry
  routers/         - 15 API routers (one file per domain)
  services/        - Business logic (archivist, qdrant, file server, access log, ip_intel, sentinel, blocklist)
  models.py        - All Pydantic models
  config.py        - Settings from .env
  db.py            - asyncpg pool
  migrations/      - SQL migrations

web/
  src/app/         - Next.js App Router (13 pages)
  public/          - Static assets

monitor/           - Electron security dashboard

scripts/           - Processing pipeline (01-10, sequential)
scripts/content/   - Social content generation pipeline

data/              - Runtime data (logs, video thumbs, NARA cache)
```

## Conventions

### Python (backend)
- Async everywhere. asyncpg for DB, no ORM.
- One router file per domain in `backend/routers/`.
- Pydantic models for all request/response types.
- Type hints on all functions.
- Backend binds 127.0.0.1 only (Cloudflare Tunnel handles public access).

### TypeScript (web)
- Next.js App Router. Server components by default.
- React 19. Tailwind CSS 4.
- Zustand for client state.
- No CSS modules, no styled-components.

### Design
- Neo-Noir Glass Monitor design system
- Background: #0a0b0e, accent: #14b8a6 (teal), secondary: #8b5cf6
- Glass cards: rgba(255,255,255,0.03) + 0.05 border
- Font: Inter

## Key Files

- `.env` - Environment config (ports, DB URL, asset paths)
- `Makefile` - All common commands
- `backend/main.py` - App creation, middleware, router registration
- `backend/services/archivist.py` - RAG AI agent logic
- `backend/services/qdrant_client.py` - Vector search client
- `web/src/app/page.tsx` - Homepage

## Database Tables

`asset`, `chunk`, `sighting`, `entity`, `entity_mention`, `program`, `source`, `video_transcript`, `nara_zip_entry`, `monitor_request`, `monitor_ip_intel`, `monitor_blocked_ips`

## API Patterns

- Pagination: `page` + `per_page` params, response includes `total` and `pages`
- Filters: query params per router
- File serving: range request support for PDFs and videos
- Search: literal (FTS), semantic (Qdrant), hybrid (merged + deduped)
- Rate limits: 60/min global, 5/min on /api/ask

## Processing Pipeline Order

catalog -> index-nara -> ocr -> chunk -> video-process -> transcribe -> embed -> sightings

Each script is idempotent. Run `make all` for full pipeline, or individual targets.

## Don't

- Don't expose the backend on 0.0.0.0 in production
- Don't commit the .env file
- Don't skip Pydantic models for new endpoints
- Don't use synchronous DB calls
- Don't put processing logic in routers (use services/)
