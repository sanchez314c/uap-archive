# Architecture

## System Overview

```
+------------------+       +--------------------+
|   Browser/App    |       | Electron Monitor   |
+--------+---------+       +---------+----------+
         |                           |
         v                           v
+--------+---------+       +---------+----------+
| Cloudflare Tunnel|       | /api/monitor?key=  |
+--------+---------+       +---------+----------+
         |                           |
    +----+----+                      |
    |         |                      |
    v         v                      |
+---+---+ +---+------+              |
|Next.js| | FastAPI  |<-------------+
|:3777  | | :47143   |
+-------+ +---+------+
              |
     +--------+--------+
     |                  |
     v                  v
+----+------+    +------+-----+
|PostgreSQL |    |   Qdrant   |
|  :5432    |    |   :41146   |
+-----------+    +------------+
     |
     v
+----+------+
| RAID FS   |
| (1.1TB)   |
+-----------+
```

## Components

### Frontend (web/)

Next.js 16 with App Router. Server-side rendering for SEO, client components for interactive bits (map, search, video player). Tailwind CSS 4 for styling. Zustand for client state (search filters, UI toggles).

Pages communicate with the backend API via `fetch()` against `NEXT_PUBLIC_API_URL` (defaults to the same origin in production via Cloudflare Tunnel routing).

Key directories:
- `web/src/app/` - App Router pages
- `web/public/` - Static assets (OG images, favicons)

### Backend (backend/)

FastAPI application with 15 routers. Async throughout (asyncpg connection pool). Bound to `127.0.0.1:47143` in production (not directly accessible from LAN).

Key directories:
- `backend/routers/` - API endpoint handlers
- `backend/services/` - Business logic (archivist AI, Qdrant client, file server, access logging, IP intelligence, sentinel auto-defense, blocklist)
- `backend/migrations/` - SQL migration files
- `backend/models.py` - Pydantic request/response models
- `backend/config.py` - Settings loaded from .env
- `backend/db.py` - asyncpg pool management

### Database (PostgreSQL)

Relational store for all metadata. Tables:
- `asset` - Documents, videos, images (with FTS via `tsv` column)
- `chunk` - Text chunks for search (500 tokens, 50 overlap)
- `sighting` - NUFORC/GEIPAN records with coordinates
- `entity` - Extracted people, orgs, locations, phenomena
- `entity_mention` - Links entities to assets
- `program` - UAP program directory (Blue Book through AARO)
- `source` - Source agencies and their metadata
- `video_transcript` - Whisper segments
- `nara_zip_entry` - Index of files inside NARA ZIP archives
- `monitor_request` - Persisted request log (batched async writer)
- `monitor_ip_intel` - Cached IP intelligence/OSINT enrichment
- `monitor_blocked_ips` - Per-IP blocklist

### Vector Database (Qdrant)

Stores `all-mpnet-base-v2` embeddings for semantic search. Collection: `uap_chunks`. Each point stores the chunk_id, asset_id, source_slug, and a text snippet for fast retrieval without DB round-trip.

### Desktop Monitor (monitor/)

Electron 42 app. Connects to `/api/monitor?key=` endpoint. Shows:
- Live request feed
- Suspicious request detection
- Per-IP connection stats with click-through IP detail modal (full OSINT dossier)
- Request volume over time

Neo-Noir Glass Monitor design. Not deployed publicly, runs locally.

### Processing Pipeline (scripts/)

Sequential data processing. Each script is idempotent (safe to re-run).

```
01_catalog.py        - Hash + register all assets in DB
01b_index_nara.py    - Index ZIP contents into nara_zip_entry
02_ocr.py            - OCR PDFs (ocrmypdf + tesseract)
03_chunk.py          - Split text into 500-token chunks
04_video_process.py  - Normalize video formats (ffmpeg)
05_video_transcribe.py - Whisper transcription
06_extract_dates.py  - Date estimation from content
07_companion_gen.py  - LLM-generated document summaries
08_ner_uap.py        - spaCy NER (people, orgs, programs)
09_embed.py          - Generate + upsert Qdrant vectors
10_ingest_sightings.py - Parse NUFORC/GEIPAN CSVs
10_geocode_sightings.py - Census Gazetteer geocoding
```

### Content Pipeline (scripts/content/)

Automated social/promotional content generation:
- Excerpt extraction (high entity density)
- Video clip cutting (30-60s segments)
- Thumbnail generation (ComfyUI)
- Social post formatting

## Data Flow

### Search Request (Unified)

```
User types query -> single search bar (Google-style)
  -> GET /api/search?q=...&mode=hybrid (document results)
    -> FastAPI runs Postgres FTS + Qdrant semantic in parallel
    -> Results merged, deduped, ranked
    -> JSON response with chunk text + asset metadata
  -> POST /api/ask (AI answer, concurrent with above)
    -> SSE stream: retrieval progress, then RAG answer with citations
  -> Frontend renders: streaming AI answer card + hybrid doc results below
```

### Document View

```
User clicks document
  -> Next.js fetches GET /api/docs/{id}
    -> Returns metadata, chunks, linked entities
  -> PDF viewer loads GET /api/docs/{id}/pdf
    -> File served with range request support from RAID
```

### AI Archivist (Ask)

```
User asks a question
  -> POST /api/ask (rate limited: 5/min per IP)
    -> Retrieve top-N relevant chunks via Qdrant
    -> Build RAG prompt with document context
    -> Stream response via SSE
  -> Frontend displays streaming answer with citations
```

### NARA Archive Browse

```
User browses NARA images
  -> GET /api/nara/images (paginated)
  -> User clicks entry
    -> GET /api/nara/extract/{entry_id}
      -> Extract from ZIP on-demand
      -> Cache extracted file (TTL-based cleanup)
      -> Serve with range request support
```

## Security Layers

1. Cloudflare Tunnel (no open ports)
2. Backend bound to 127.0.0.1 only
3. Rate limiting (slowapi): 60/min global, 5/min AI
4. Per-IP connection cap: 50 concurrent
5. Security headers (nosniff, strict referrer, CSP with frame-ancestors for PDF embedding)
6. CVE-2025-29927 mitigation (x-middleware-subrequest blocking)
7. Path traversal protection (realpath + allowlist)
8. CORS restricted to production domain + localhost
9. API docs disabled in production mode
10. Batched async access logging: 50-entry buffer / 2s flush to PostgreSQL + JSONL dual-write
11. IP Intelligence OSINT enrichment (reverse DNS, geolocation, AbuseIPDB, GreyNoise, Shodan, behavioral analysis)
12. Per-IP blocklist (DB-backed, in-memory set with async refresh)
13. Sentinel auto-defense: kills Cloudflare tunnel on sustained attack (configurable threshold/window)

## Deployment

Self-hosted on bare metal via Cloudflare Tunnel. See [DEPLOYMENT.md](DEPLOYMENT.md).
