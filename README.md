> **IN PROGRESS. USE AT YOUR OWN RISK.**
> This project is unfinished and changes without notice.

# The UAP Archive

Public-interest research portal for declassified UAP/UFO documents, sightings, and government programs. 150K+ sighting records, 1,000+ PDFs, 65 videos, and 975GB of NARA Blue Book archives, all searchable.

**Live**: [uap.jasonpaulmichaels.co](https://uap.jasonpaulmichaels.co)

## What's In Here

- Full-text and semantic search across all documents
- AI-powered "Ask the Archivist" Q&A with source citations
- Interactive sighting heatmap (150K+ datapoints)
- Chronological timeline from 1947 to present
- PDF viewer with OCR'd text, entity extraction, and metadata
- Video player with synced transcripts (Whisper)
- NARA Blue Book archive browser (975GB, served from ZIP)
- Program directory (Blue Book through AARO)
- Desktop security monitor (Electron)

## Quick Start

### Prerequisites

- Node.js 22+
- Python 3.11+
- PostgreSQL 16
- Qdrant (Docker)
- ffmpeg (video processing)

### Setup

```bash
# Clone
git clone https://github.com/jasonpaulmichaels/uap-archive.git
cd uap-archive

# Backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt

# Frontend
cd web && npm install && cd ..

# Environment
cp .env.example .env
# Edit .env with your paths and ports

# Database
createdb uap_archive
python3 -m backend.migrations.run

# Start
make backend   # uvicorn on :47143
make frontend  # next dev on :3777
```

### Run Processing Pipeline

```bash
make catalog        # Hash and register all assets
make index-nara     # Index NARA ZIP contents
make ocr            # OCR all PDFs
make chunk          # Split text into search chunks
make video-process  # Standardize video files
make transcribe     # Whisper transcription
make embed          # Generate vector embeddings
make sightings      # Ingest NUFORC/GEIPAN data
make all            # Run everything in sequence
```

## Architecture

```
Browser/Client
    |
    v
Cloudflare Tunnel
    |
    +---> Next.js :3777 (SSR + static pages)
    |
    +---> FastAPI :47143 (REST API)
              |
              +---> PostgreSQL :5432 (metadata, FTS, sightings)
              |
              +---> Qdrant :41146 (vector embeddings)
              |
              +---> RAID storage (1.1TB source files)
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for full details.

## Stack

| Layer | Tech |
|-------|------|
| Frontend | Next.js 16.2, React 19.2.6, Tailwind CSS 4, Zustand |
| Backend | FastAPI, asyncpg, Qdrant client |
| Database | PostgreSQL 16 (FTS + relational) |
| Vector DB | Qdrant (all-mpnet-base-v2 embeddings) |
| Desktop | Electron 42 (security monitor) |
| Deployment | Cloudflare Tunnel, systemd |

## Pages

| Route | Description |
|-------|-------------|
| `/` | Landing with live stats and featured docs |
| `/browse` | Filterable document grid |
| `/search` | Unified search: streaming AI answer + hybrid doc results |
| `/doc/[id]` | PDF viewer with metadata |
| `/video/[id]` | Video player with transcript |
| `/videos` | Video library |
| `/images` | Photo/diagram gallery |
| `/timeline` | 1947-present event timeline |
| `/map` | Sighting heatmap (Leaflet) |
| `/sources` | Source agency directory |
| `/programs` | UAP program directory |
| `/insights` | Computed analytics (top entities, sighting trends) |
| `/about` | Methodology and legal |

## API

15 endpoint groups. Full reference at [API.md](API.md).

Key endpoints:
- `GET /api/search?q=...&mode=hybrid` - Full-text + semantic search
- `POST /api/ask` - AI archivist (SSE streaming)
- `GET /api/browse` - Paginated document browser
- `GET /api/sightings/heatmap` - Map cluster data
- `GET /api/stats` - Dashboard numbers

## License

MIT. See [LICENSE](LICENSE).
