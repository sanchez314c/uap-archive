# API Reference

Base URL: `https://uap-api.jasonpaulmichaels.co` (production) or `http://localhost:47143` (dev)

All endpoints return JSON. Pagination follows `page` + `per_page` pattern.

---

## Health

### `GET /api/health`
System health check. Returns DB and Qdrant status.

Response:
```json
{
  "status": "ok|degraded",
  "db": "ok|error",
  "qdrant": "ok|unavailable"
}
```

---

## Stats

### `GET /api/stats`
Dashboard numbers: total assets, sightings, entities, programs, storage used.

Response includes `total_assets`, `total_pdfs`, `total_videos`, `total_images`, `total_sightings`, `total_sources`, `total_chunks`, `total_entities`, `total_programs`, `date_range_start`, `date_range_end`, `storage_bytes`, `asset_types`.

---

## Search

### `GET /api/search`
Hybrid search across documents and chunks.

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `q` | string | required | Search query |
| `mode` | string | `hybrid` | `literal`, `semantic`, or `hybrid` |
| `limit` | int | 50 | Max results (1-200) |

Response: `{ results: [...], total, mode, query }`

Each result: `chunk_id`, `asset_id`, `asset_title`, `asset_type`, `source_slug`, `page_number`, `text`, `rank`, `score`

---

## Browse

### `GET /api/browse`
Paginated document listing with facet filters.

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `source` | string | null | Filter by source slug |
| `asset_type` | string | null | pdf, video, image |
| `doc_type` | string | null | Document subtype |
| `date_from` | string | null | YYYY-MM-DD |
| `date_to` | string | null | YYYY-MM-DD |
| `classification` | string | null | Classification level |
| `q` | string | null | Full-text filter |
| `sort` | string | `size` | date, title, source, size, created |
| `order` | string | `desc` | asc or desc |
| `page` | int | 1 | Page number |
| `per_page` | int | 50 | Items per page (1-200) |

---

## Documents

### `GET /api/docs/{doc_id}`
Full document metadata with chunks and linked entities.

### `GET /api/docs/{doc_id}/pdf`
Serve PDF with HTTP range request support.

### `GET /api/docs/{doc_id}/thumbnail`
Document thumbnail (generated from first page or image asset itself).

---

## Videos

### `GET /api/videos`
Paginated video list.

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `source` | string | null | Filter by source |
| `q` | string | null | Full-text search |
| `sort` | string | `date` | date or title |
| `order` | string | `desc` | asc or desc |
| `page` | int | 1 | Page number |
| `per_page` | int | 50 | Items per page |

### `GET /api/videos/{video_id}`
Video detail with full transcript segments.

### `GET /api/videos/{video_id}/thumbnail`
Video thumbnail (ffmpeg-extracted frame).

### `GET /api/videos/{video_id}/stream`
Stream video with range request support.

### `GET /api/videos/{video_id}/transcript`
Full transcript as concatenated text.

---

## Sightings

### `GET /api/sightings`
Paginated sighting records.

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `source` | string | null | NUFORC, GEIPAN, MILITARY, OTHER |
| `shape` | string | null | Reported shape |
| `country` | string | null | Country code |
| `state` | string | null | State/province |
| `date_from` | string | null | YYYY-MM-DD |
| `date_to` | string | null | YYYY-MM-DD |
| `page` | int | 1 | Page number |
| `per_page` | int | 50 | Items per page |

### `GET /api/sightings/heatmap`
Grid-based spatial aggregation for map rendering.

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `resolution` | float | 1.0 | Grid cell size in degrees (0.1-10) |
| `date_from` | string | null | YYYY-MM-DD |
| `date_to` | string | null | YYYY-MM-DD |

Response: `{ points: [{lat, lng, count}], total_sightings }`

### `GET /api/sightings/shapes`
Distinct reported shapes with counts.

---

## Sources

### `GET /api/sources`
All source agencies with document counts.

### `GET /api/sources/{slug}`
Source detail with paginated document list.

---

## Programs

### `GET /api/programs`
All UAP programs (Blue Book, AATIP, UAPTF, AARO, etc).

### `GET /api/programs/{slug}`
Program detail with linked documents (matched by source slug + FTS on program name).

---

## Entities

### `GET /api/entities`
Paginated entity list (people, organizations, locations, phenomena).

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `entity_type` | string | null | person, organization, location, etc. |
| `q` | string | null | Name search |
| `page` | int | 1 | Page number |
| `per_page` | int | 50 | Items per page |

### `GET /api/entities/{entity_id}`
Entity detail with document mentions and related entities.

---

## Timeline

### `GET /api/timeline`
Chronological events from documents and programs.

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `source` | string | null | Filter by source slug |
| `entity` | string | null | Filter by entity name |
| `date_from` | string | null | YYYY-MM-DD |
| `date_to` | string | null | YYYY-MM-DD |
| `page` | int | 1 | Page number |
| `per_page` | int | 50 | Items per page |

---

## NARA Blue Book

### `GET /api/nara/series`
List NARA series with entry counts.

### `GET /api/nara/series/{series_id}`
Entries for a specific NARA series (paginated).

### `GET /api/nara/images`
Browse all image entries in NARA ZIPs (paginated). Optional `series` filter.

### `GET /api/nara/extract/{entry_id}`
Extract and serve a single file from a NARA ZIP archive. Caches extracted files with TTL-based cleanup.

---

## Insights

### `GET /api/insights/computed`
Live computed analytics from the archive corpus.

Response includes: `top_entities`, `top_people`, `top_organizations`, `top_locations`, `sighting_by_year`, `sighting_shapes`, `top_states`, `source_distribution`.

---

## Ask (AI Archivist)

### `POST /api/ask`
SSE streaming response from the RAG archivist. Rate limited to 5/min per IP.

Body:
```json
{ "question": "What did Blue Book conclude about the Foo Fighters?" }
```

Returns: `text/event-stream` with document-grounded answer.

### `GET /api/ask?q=...`
Same as POST but returns JSON (non-streaming). Includes citations with asset IDs and page numbers.

---

## Monitor (Private)

All monitor endpoints require `?key=<MONITOR_KEY>` query parameter.

### `GET /api/monitor/live?key=...`
Real-time request feed (last N requests).

### `GET /api/monitor/suspicious?key=...`
Flagged suspicious requests (scanner paths, injection attempts).

### `GET /api/monitor/connections?key=...`
Active connection stats per IP.

### `GET /api/monitor/ip/{ip}?key=...`
Full IP intelligence dossier. Returns multi-layer OSINT enrichment: reverse DNS, geolocation, WHOIS, AbuseIPDB score, GreyNoise/Shodan data, and behavioral analysis from request history. Results cached 24h in `monitor_ip_intel` table.

### `POST /api/monitor/block?key=...`
Block an IP address.

Body:
```json
{ "ip": "1.2.3.4", "reason": "scanner" }
```

### `POST /api/monitor/unblock?key=...`
Unblock an IP address.

Body:
```json
{ "ip": "1.2.3.4" }
```

### `GET /api/monitor/blocked?key=...`
List all blocked IPs with timestamps and reasons.

### `POST /api/monitor/killswitch?key=...`
Emergency: stop Cloudflare tunnel to take the public site offline. Manual restart required.
