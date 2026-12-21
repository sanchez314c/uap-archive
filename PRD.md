# Product Requirements Document — The UAP Archive (TUA)

## Overview
The single largest organized, searchable, interactive public portal for declassified UAP/UFO documents, sightings, and programs. Built as a public-interest research tool and portfolio piece.

## Problem Statement
1.1TB of UAP materials across 40+ government/academic sources exists in an unstructured state. No unified search, no metadata database, no cross-referencing. Researchers must manually browse scattered directories. TUA solves this by providing a publicly-accessible, AI-powered archive with full-text search, semantic search, interactive maps, timelines, and automated content pipelines.

## Target Users
- UAP/UFO researchers and journalists
- FOIA enthusiasts and transparency advocates
- General public (casual browsers, LinkedIn traffic)
- Content creators (YouTube, X) leveraging the archive

## Architecture

### Stack
| Layer | Technology | Version |
|-------|-----------|---------|
| Frontend | Next.js (App Router) | 16.2.6 |
| UI Framework | React | 19.2.6 |
| Styling | Tailwind CSS | 4.x |
| State | Zustand | 5.x |
| Backend API | FastAPI (Python) | 0.136.x |
| Database | PostgreSQL | 16 |
| Vector DB | Qdrant | 1.18.x (Docker) |
| Desktop Monitor | Electron | 42.2.0 |
| Deployment | Cloudflare Tunnel | Self-hosted |

### System Diagram
```
Browser → CF Tunnel → Next.js :3777 (SSR/Static)
                    → FastAPI :47143 (API)
                         ↕
              PostgreSQL :5432 ←→ Qdrant :41146
                         ↕
              RAID Asset Storage (1.1TB)
```

### Ports
| Service | Port | Binding |
|---------|------|---------|
| Next.js dev | 3777 | localhost |
| FastAPI | 47143 | 127.0.0.1 |
| PostgreSQL | 5432 | localhost |
| Qdrant | 41146 | Docker |

### Public URLs
- Frontend: `https://uap.jasonpaulmichaels.co`
- API: `https://uap-api.jasonpaulmichaels.co`

## Features

### Core Pages (13)
1. **Landing** `/` — Hero stats, search bar, featured documents
2. **Browse** `/browse` — Filterable grid/list with facets (source, date, type, media)
3. **Search** `/search` — Unified Google-style: streaming AI answer (SSE) + hybrid document results (FTS + semantic), content-based dedup, garbled OCR filtering
4. **Document Viewer** `/doc/[id]` — Inline PDF iframe + metadata sidebar + entity panel + chunks panel
5. **Video Player** `/video/[id]` — HTML5 player + synced transcript
6. **Videos** `/videos` — Video gallery with inline playback (thumbnail swaps to player on click)
7. **Timeline** `/timeline` — 1947-present interactive timeline
8. **Map** `/map` — Leaflet heatmap with 150K+ sightings (NUFORC + GEIPAN)
9. **Sources** `/sources` — Agency directory with document counts
10. **Programs** `/programs` — Blue Book through AARO program directory
11. **Images** `/images` — Photo/diagram gallery with lightbox (standalone + 82K NARA tabs)
12. **Insights** `/insights` — Entity explorer / knowledge graph visualization
13. **About** `/about` — Methodology, provenance, legal

### Backend API (15 routers)
`health`, `stats`, `browse`, `search`, `docs`, `videos`, `sources`, `timeline`, `sightings`, `programs`, `entities`, `nara`, `insights`, `ask`, `monitor`

### AI Features
- **Archivist Agent** (`/api/ask`) — SSE streaming AI Q&A with document-grounded responses
- **Semantic Search** — MPNet embeddings via Qdrant for meaning-based document retrieval
- **NER** — spaCy entity extraction (people, orgs, programs, phenomena)
- **Companion Metadata** — LLM-generated summaries per document

### Security (Production-Hardened)
- Rate limiting: 60/min global, 5/min on AI endpoint
- Per-IP connection limit: 50 concurrent
- Security headers: nosniff, DENY frame, strict referrer, permissions policy, XSS protection
- CVE-2025-29927 blocking (x-middleware-subrequest)
- Path traversal protection with allowlisted roots + realpath resolution
- Backend bound to 127.0.0.1 (no direct LAN access)
- CORS locked to production domain + localhost dev
- API docs disabled in production
- Request logging + threat detection (scanner paths, injection patterns, malicious agents)

### Desktop Monitor (Electron)
Real-time security dashboard: live request feed, threat detection, per-IP connections, request volume charts. Click any IP for full OSINT dossier (reverse DNS, geolocation, WHOIS, AbuseIPDB, GreyNoise, Shodan, behavioral analysis). Neo-Noir Glass Monitor design.

### Security Services
- **Sentinel** (`sentinel.py`) — Auto-defense: kills Cloudflare tunnel on sustained attack (configurable threshold/window)
- **Blocklist** (`blocklist.py`) — Per-IP block enforcement, PostgreSQL-backed persistence
- **IP Intelligence** (`ip_intel.py`) — Multi-layer OSINT enrichment (free + keyed APIs), 24h cache, composite threat scoring
- **Access Log** (`access_log.py`) — Batched async DB writer (50-entry buffer / 2s flush), per-IP connection limiting, JSONL + PostgreSQL dual-write

### Processing Pipeline (scripts/)
1. Catalog + hash all assets
2. Index NARA ZIP contents
3. OCR (ocrmypdf + tesseract)
4. Text chunking (500-token, 50-overlap)
5. Video processing (ffmpeg standardization)
6. Video transcription (Whisper)
7. Date extraction
8. Companion metadata generation
9. NER extraction
10. Vector embedding (all-mpnet-base-v2)
11. Sighting geocoding

### Content Pipeline (scripts/content/)
- Excerpt generation (high-entity-density docs)
- Video clip extraction (30-60s interest segments)
- Thumbnail generation (ComfyUI)
- Social formatting (X, YouTube)
- Queue management (SQLite)

## Data
- **Documents**: ~1,056 PDFs across 40+ government sources
- **Videos**: 65 files with transcripts
- **Sightings**: 150K+ records (NUFORC + GEIPAN) with coordinates + city-level geocoding
- **Programs**: Blue Book through AARO (seeded)
- **NARA Blue Book**: 975GB in ZIP archives (indexed in-place)

## Design System
Neo-Noir Glass Monitor:
- Background: `#0a0b0e`
- Primary accent: `#14b8a6` (teal)
- Secondary: `#8b5cf6` (purple)
- Glass cards: `rgba(255,255,255,0.03)` bg + `0.05` border
- Hover: `translateY(-2px)` + layered shadows
- Font: Inter
- Sidebar navigation, status bar

## Non-Functional Requirements
- Page load < 3s on broadband
- Handle 50+ concurrent users without degradation
- Zero exposed secrets in git history
- Self-contained: runs from single script on fresh machine (after postgres/qdrant setup)
- Mobile-responsive (all pages)

## Success Metrics
- Public URL loads and is indexable
- All 11 pages render with live data
- Search returns results (all 3 modes)
- PDF viewer, video player, map, timeline functional
- Security audit passes clean
- Portfolio-ready (professional, no stubs/TODOs)
