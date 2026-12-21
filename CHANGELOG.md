# Changelog

## 2026-06-10 — Military classification (Phase 3) — Ross capability complete

The agent can now answer the full Ross-class question — "what percentage of military-related UFO sightings occurred near water" — combining classification + spatial predicate + aggregation + baseline. Live answer: **military-related sightings are near water at 36.5% (≤10 km) vs a 40.7% non-military baseline — slightly LESS likely, not more.** The naive correlation is null, and the agent says so, with N, denominator, exclusions, water-type split, and the civilian-data caveat. Methodology panel shows all 5 SQL queries including the baseline.

### Added
- Migration `007_military.sql`: `military_relation` (witness_military | military_activity | mentions_military | near_installation | none, CHECK-constrained), `military_confidence`, `military_evidence` jsonb, `military_classifier_version`, `military_classified_at` (resumable).
- `scripts/14_classify_military.py`: tiered classifier — tier0 source, tier1 strong/weak lexicon on `metadata.full_text`, tier3 LLM adjudication, tier2 proximity mechanical. Runs on **glm-4.7 with `thinking: disabled`** (3.25s/call clean JSON vs 17s reasoning; 4.5-air emits empty, 5-turbo times out). `--calibrate` measures rate limits empirically (clean to concurrency 12 → wrote `qa-results/glm_limits.json`), `--crosscheck N` (glm-5.1 agreement), `--audit N`. Concurrency + 429 backoff + checkpoint commits + resumable.
- Migration `008_agent_military_views.sql`: `military_relation`/`military_confidence` in `agent.v_sightings` + convenience view `v_military_sightings` (headline-filtered). Agent schema prompt documents the categories and mandates keeping `near_installation` OUT of the headline (it's a population-density proxy) and computing the baseline for correlational questions.
- Tests: `test_military_lexicon.py` (11 — strong/weak matching, the `\b`→`\y` Postgres-pattern parity bug, prompt category coverage). Suite now 106. Golden harness +2 military questions (incl. the Ross baseline question), 9/9 pass.

### Classification result (149,303 sightings)
none 115,821 (77.6%) · near_installation 25,689 (17.2%) · mentions_military 4,042 (2.7%) · witness_military 2,334 (1.6%) · military_activity 1,417 (0.9%). **Headline military-related (witness ∪ activity) = 3,751 (2.5%).** glm-5.1 cross-check: 90.7% headline agreement, 74.7% exact-label (disagreement concentrated in the genuinely-fuzzy witness/activity/mentions boundary). 50-record audit at `qa-results/military_audit.md`.

### Gotchas fixed
- Candidate SQL used Python `\b` word boundary — that's a backspace in Postgres POSIX regex, matched zero rows; first run mislabeled all 13K candidates `none`. Fixed to `\y`, reset, re-ran. Now a `CANDIDATE_SQL` constant + a parity test guard it.
- One record permanently trips Z.AI's content filter (error 1301); the retry loop hung on it. Marked mechanically (`content_filtered`, weak-lexicon-only → none) so it can't stall the batch.

## 2026-06-09 — Spatial enrichment (Phase 2)

The agent can now answer geographic-predicate questions: "what percentage of sightings occurred near water", proximity to military installations, distance-to-coast/lake/river. Live-verified Ross-class query returns 27.8% / 40.6% / 63.9% / 85.8% near water at 5/10/25/50 km with full threshold sensitivity, denominator, exclusions, geocoding caveat, and a per-water-type + per-source breakdown.

### Added
- PostGIS 3.4 (`postgresql-16-postgis-3`, `gdal-bin`); `gis` schema.
- Migration `005_spatial.sql`: `sighting.geog` (geography Point, generated from lat/lon, GiST-indexed) + `distance_to_water_km`, `water_kind`, `distance_to_military_km`, `nearest_base_name` columns. 132,963 geog points generated.
- `scripts/12_import_gis_layers.sh`: downloads + loads GSHHG full-res L1 shoreline (179,837 polys) + L2 lakes, Natural Earth 10m rivers, and HIFLD/MIRTA US installation **boundary** polygons (825). Critical step: `ST_MakeValid` → `ST_Boundary`/`ST_CollectionExtract` → `ST_Subdivide(…,256)` into geography-indexed segment tables (coast 261,881 / lakes 9,888 / rivers 1,473 / military 7,052) — raw GSHHG continent polygons make GiST useless without subdivision.
- `scripts/13_enrich_distances.py`: geography KNN (`<->`) per layer, batched + resumable. Water for all 132,963 geocoded rows (~860/s), military for 129,265 US rows (~4,700/s, 28s). GEIPAN rows correctly get NULL military distance (MIRTA is US-only). `make gis` / `make distances`.
- Migration `006_agent_spatial_views.sql`: spatial columns exposed in `agent.v_sightings`. Agent schema prompt documents them and mandates reporting near-water at 5/10/25 km (city-centroid ±5–15 km error dominates at the 10 km cut).
- Tests: `test_spatial_data.py` (7 DB spot-checks — San Diego <5 km ocean, Denver >800 km ocean / <25 km river, Chicago <5 km lake, GEIPAN military NULL, water_kind constrained). Suite now 95. Golden harness +2 spatial questions, all pass.

### Verified live
Near-water rates match ground truth exactly. water_kind split: river 75,013 / ocean 34,044 / lake 23,906. Ocean-nearest sightings cluster far tighter (46.6% within 5 km vs 17–23% for lake/river) — agent flags this as a coastal-population-density confound, not a phenomenon signal.

## 2026-06-09 — Analytical query agent (Phase 1)

The Archivist can now count, aggregate, and compute statistics — not just retrieve passages. Asking "how many sightings in Texas" or "what percentage are triangle-shaped" now runs real SQL and answers with live numbers, denominators, exclusions, and a baseline. Foundation for the "% of military sightings near water"-class question (spatial + classification land in Phases 2-3).

### Added
- Migration `004_agent_views.sql`: least-privilege role `archivist_ro` (read-only txns, 5s statement_timeout, 32MB work_mem, 100MB temp_file_limit, CONNECTION LIMIT 4) + `agent` schema with curated views `v_sightings` / `v_documents`. Views expose explicit columns only (no filesystem paths, no monitor/IP tables) and normalize the corrupt GEIPAN `country` (French departments → 'FR'). Verified live: role can read the views, is denied base tables + monitor tables + writes, and is killed at 5s.
- `backend/services/sql_guard.py`: validator (SELECT/WITH only, single statement, no comments, write/admin/file-function denylist) + subquery LIMIT wrap + row/byte caps. The role is the real boundary; this is fast-fail + retryable model-facing errors. 29 tests.
- Second read-only asyncpg pool (`backend/db.py` init_ro_pool/get_ro_pool/close_ro_pool, `backend/config.py` database_ro_url, `.env`, `backend/main.py` lifespan). The app's superuser pool is untouched.
- Agent v2 in `backend/services/archivist.py`: tool-calling loop (`query_database` + `semantic_search`). Tool-decision turns run non-streamed (clean tool_calls, no delta reassembly); final answer streams. Budget 4 rounds / 6 queries / 90s. System prompt carries the view schemas and mandates reporting N, denominator, exclusions, and a baseline for correlational questions. Plain-RAG path stays as automatic fallback.
- Frontend Methodology block (`web/src/app/search/page.tsx`): new `tool` SSE event handler + `sql` in the sources event render the exact read-only SQL the agent ran, in a collapsible panel ("Numbers are live, not estimated"). The auditability the researcher review asked for.
- `scripts/golden_questions.py`: live validation harness (5 non-spatial questions vs ground truth) — all pass: agent ran real queries, correct numbers in every answer.
- Tests: 88 total (guard matrix, tool plumbing, schema/prompt assertions).

### Verified live
Texas → 6,069 (matches DB); triangle → 8.64% national with per-state baseline; total 149,303; NUFORC 145,605; top state California 15,886. Methodology panel renders the SQL on uap.jasonpaulmichaels.co/search.

## 2026-06-09 — PDF thumbnails + lightbox

### Added
- scripts/11_pdf_thumbnails.py: batch renders page 1 of every PDF via pdftoppm (-singlefile -scale-to 640) to data/doc_thumbs/{id}.png and writes metadata.thumbnail_path. 854/867 rendered in 49s (13 corrupt/encrypted PDFs degrade to icon cards). `make thumbs` target; wired into `make all`.
- DocThumbnail component: lazy-loaded thumbnail with hover zoom affordance, keyboard accessible, 404 -> fallback node. Serves docs and videos endpoints.
- PdfLightbox component: full-screen glass modal previewing the PDF in-place (iframe), Esc/backdrop close, body scroll lock, Full view + Download actions.
- Browse grid + list now show first-page thumbnails on every document card; clicking a thumbnail opens the lightbox without leaving /browse. Video cards show their video thumbnail for uniform grid heights.
- backend/ratelimit.py: limiter extracted from main.py so routers can exempt routes. /api/docs/{id}/thumbnail and /api/videos/{id}/thumbnail are @limiter.exempt (a 20-card grid would burn the 60/min budget in three page flips) and serve Cache-Control: public, max-age=86400, immutable.
- 9 new pytest cases (needs_thumbnail idempotency, pdftoppm command construction); suite now 49.

### Context
Thumbnail serving existed (docs.py) but generation never ran, the on-demand pdf2image fallback was a dead dependency (never installed), and no frontend code requested thumbnails at all.

## 2026-06-09 — Researcher-lens uplift

Driven by RESEARCHER_REVIEW.md (full product audit in persona of a working UAP researcher) plus a competitive survey of Black Vault, NUFORC, Enigma Labs, NICAP, AFU, Fold3, AARO/PURSUE, and UFOSINT.

### Added
- Search results grouped by document: one card per doc with passage count, best score, and per-page deep links (was: same doc repeated 4-5x as separate chunk cards)
- Page-anchored permalinks: /doc/{id}?page=N opens the PDF viewer at the matched page (iframe #page anchor); chunk page badges in the sidebar jump the viewer
- Cite button on document pages: copies a citation with title, source, year, page, permalink, and SHA256 prefix
- Clickable AI citations: /api/ask sources event now carries asset_id + page; the Sources list links to each document at the cited page
- Search mode toggle (Hybrid / Keyword / Semantic) exposing the API's existing modes in the UI
- Map filters wired live: shape, source, and date-range now refetch the heatmap (shape/source params added to /api/sightings/heatmap); Clear-filters affordance; filtered-view indicator
- Timeline: 7 missing canonical cases added (Tehran 1976, Rendlesham 1980, Belgian Wave 1990, Ariel School 1994, Phoenix Lights 1997, USS Nimitz 2004, USS Roosevelt 2015); every event links to a pre-built archive search
- Insights drill-through: entity, people, organization, and location bars link to archive search
- Programs: selected program links to its documents via archive search
- About: "Data Access & API" section documenting the public REST endpoints, rate limits, permalink format, and integrity hashes
- NER person filter (backend/routers/insights.py is_probable_person): blocklist + name-shape heuristics; "Most Referenced People" now surfaces Grusch, Pope, Puthoff, Graves, Greenewald, Fravor, Arnold instead of Casimir/Venus/Twitter/Facebook Messenger
- Degenerate-summary suppression (backend/services/text_quality.py): Whisper hallucination loops ("you you you...") no longer shown as document descriptions in browse
- Backend test suite: backend/tests/ with 40 pytest cases covering the person filter and text-quality guards

### Changed
- Homepage hero claim from "world's largest searchable collection" (indefensible vs Black Vault's 3.8M pages) to the defensible differentiator: documents + sightings + imagery + video unified and AI-indexed
- Homepage "Documents" stat now reports total_pdfs (14,243) instead of total_assets (152,632); search placeholder says "indexed records"
- Map status banner: removed stale "NUFORC data pending geocoding" (the data IS geocoded — the API serves dense US clusters); now states the truth: geocoded NUFORC + GEIPAN, 1-degree clustering, city-level precision
- Timeline PURSUE entry corrected: it is the May 2026 Presidential Unsealing and Reporting System for UAP Encounters document-release program, not a 2024 "sensor array" program (prior description was fabricated)

### Fixed
- Mobile navigation: hamburger existed in source (Sidebar.tsx) but the production build predated it by 7 minutes; rebuilt and deployed — sidebar is now reachable on phones
- Electron monitor key mismatch: the Jun 8 hardening put a random UAP_MONITOR_KEY in .env, but the monitor (preload.js) only read process.env with a hardcoded fallback, so any launch without the env var polled with the dead default key and got 404s once the API picked up the new value. main.js now resolves the key exactly like the backend (env var, then project .env, then default) and hands it to the sandboxed preload via sync IPC (sandbox: true blocks fs in preload). Monitor and API can no longer disagree.

## 2026-06-08

### Added
- IP Intelligence OSINT service (backend/services/ip_intel.py, 665 lines): multi-layer enrichment (reverse DNS, geolocation, WHOIS, AbuseIPDB, GreyNoise, Shodan, behavioral analysis), 24h cache in monitor_ip_intel table
- Sentinel auto-defense service (backend/services/sentinel.py): kills Cloudflare tunnel on sustained attack (50 threats in 300s window, configurable)
- Blocklist service (backend/services/blocklist.py): per-IP blocking, DB-backed with in-memory set, block/unblock/list API endpoints
- Monitor IP detail modal: click any IP in the Electron monitor for full OSINT dossier
- Monitor API endpoints: GET /api/monitor/ip/{ip}, POST /block, POST /unblock, GET /blocked, POST /killswitch
- Migration 003: monitor_request and monitor_ip_intel tables for persistent request logging and IP intel cache
- Videos listing page (/videos) and Insights page (/insights), bringing total to 13 pages

### Changed
- Search rewritten from 3-tab (Literal/Semantic/Ask AI) to unified Google-style: single search bar fires hybrid doc results (GET) + streaming AI answer via SSE (POST /api/ask) concurrently
- Access log upgraded to batched async DB writer: 50-entry buffer / 2s flush, PostgreSQL + JSONL dual-write
- Electron bumped from 35 to 42.2.0
- React bumped from 19.2.4 to 19.2.6

### Fixed
- CSP headers for PDF iframe embedding: frame-ancestors expanded to allow self + localhost + *.jasonpaulmichaels.co on PDF responses

## 2026-05-25

### Added
- Video thumbnails: ffmpeg frame extraction, backend endpoint, frontend display
- SEO: meta tags, OG image, robots.txt, sitemap.xml, JSON-LD structured data
- Phase 4 content pipeline (excerpt generation, clip extraction, social formatting)
- Sighting geocoder with Census Gazetteer data
- Full NER pipeline (spaCy entity extraction)
- AI Archivist: GET /api/ask endpoint for frontend integration
- Semantic search + RAG archivist wired to frontend
- Complete Next.js frontend (11 pages)
- NARA Blue Book archive browser (on-demand ZIP extraction)
- Initial commit: full-stack UAP archive portal

### Fixed
- Search deduplication (Qdrant hash collisions producing dupes)
- City-level geocoding (Census Gazetteer tab-delimited header whitespace)
- Homepage featured docs query
- Stale localhost:8000 reference in browse error messages

### Changed
- Metadata descriptions updated to reflect actual collection size (150K+ records)
- TUA branding applied across frontend
