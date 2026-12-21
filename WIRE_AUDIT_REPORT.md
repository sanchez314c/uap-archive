# Wire Audit Report - The UAP Archive

**Date**: 2026-06-08
**Auditor**: Master Control (Wire Audit Step 8)

## Summary

- **Total wires traced**: 42 (13 pages + api.ts + SearchBar + Sidebar + monitor)
- **Issues found**: 12
- **Issues fixed**: 5
- **Noted (no-fix, design-level)**: 7

## FIXED Issues

### F1. `doc/[id]/page.tsx` -- Ghost `source` field (type mismatch)

**File**: `web/src/app/doc/[id]/page.tsx` lines 34, 55, 87, 525, 576
**Problem**: `RawDocResponse` declared `source: string` and `DocDisplay` used `doc.source` in two MetadataRow renders. The backend `AssetDetail` model (inheriting `AssetBrief`) only returns `source_slug`, never `source`. The DB `asset` table has no `source` column. The field was always undefined at runtime.
**Fix**: Removed `source` from both interfaces, replaced `doc.source` with `doc.source_slug` in the metadata sidebar.

### F2. Browse filters -- multi-select produces unmatchable comma string

**File**: `web/src/app/browse/page.tsx:76-78`, `backend/routers/browse.py:79-101`
**Problem**: Frontend FilterPanel allows multi-select for `asset_type` and `classification`. When multiple are selected, browse page joins them with commas (`pdf,video`) and sends as a single query param. Backend did `asset_type = $1` (exact match), so `asset_type = 'pdf,video'` matched nothing.
**Fix**: Backend `browse.py` now splits comma-separated values and uses `= ANY($N::text[])` for multi-value params. Single values still use `=` for efficiency.

### F3. FilterPanel source slugs -- wrong casing

**File**: `web/src/components/FilterPanel.tsx:5-17`
**Problem**: FilterPanel hardcoded lowercase slugs (`fbi`, `cia`, `nsa`), but the DB stores uppercase slugs (`FBI`, `CIA`, `NSA`). When a user selected "FBI" from the dropdown, it sent `source=fbi` to the backend, which did a case-sensitive `source_slug = 'fbi'` match against `'FBI'`, returning zero results.
**Fix**: Changed all hardcoded slugs to uppercase to match DB values.

### F4. Browse date range filters -- dead wire

**File**: `web/src/app/browse/page.tsx:62`, `web/src/components/FilterPanel.tsx:93-117`
**Problem**: FilterPanel renders date range inputs and stores values in the Zustand store (`dateRange`). But `browse/page.tsx` never read `dateRange` from the store or included `date_from`/`date_to` in the API call. Users could set dates in the filter panel with zero effect on results.
**Fix**: Browse page now reads `dateRange` from store and passes `date_from`/`date_to` to the `getAssets()` call. Backend already supported these params.

### F5. Backend `NaraZipEntry` model missing `zip_path` field

**File**: `backend/models.py:316-322`
**Problem**: The `nara.py` router SELECTs `zip_path` from DB, but the Pydantic `NaraZipEntry` model (using `extra="ignore"`) dropped it silently. Frontend `images/page.tsx` defines `NaraEntry.zip_path: string` in its interface, receiving `undefined` at runtime.
**Fix**: Added `zip_path: str | None = None` to `NaraZipEntry` model.

### F6. `types.ts` Asset interface -- stale fields

**File**: `web/src/lib/types.ts:1-17`
**Problem**: `Asset` interface included `source: string` (backend never sends this, only `source_slug`), `sha256`, `file_url`, `thumbnail_url`, `created_at`, `updated_at` (none of these exist in the mapped browse items). The interface was misleading.
**Fix**: Trimmed `Asset` to fields actually used in the browse mapping: `id, title, source_slug, date, type, classification, page_count, duration, description`.

## NOTED Issues (Design-Level, No Code Fix)

### N1. Timeline page uses hardcoded data, ignores `/api/timeline` endpoint

**File**: `web/src/app/timeline/page.tsx`
**Backend**: `backend/routers/timeline.py` -- fully functional paginated timeline from DB
**Status**: Timeline page renders 16 hardcoded `EVENTS`. The backend `/api/timeline` endpoint returns chronological events from the asset and program tables with filtering. The frontend never calls it. This is likely intentional (curated editorial timeline vs raw DB events) but the backend endpoint has zero consumers.

### N2. Programs page uses hardcoded data, ignores `/api/programs` endpoint

**File**: `web/src/app/programs/page.tsx`
**Backend**: `backend/routers/programs.py` -- lists programs from DB with linked assets
**Status**: Programs page renders 8 hardcoded `PROGRAMS`. Backend has full CRUD. Same pattern as N1.

### N3. Map page filters are non-functional UI

**File**: `web/src/app/map/page.tsx:136-183`
**Status**: The map page renders filter controls (date range, shape, source) in an overlay panel. These inputs have no `onChange` handlers that trigger re-fetch. The heatmap loads once on mount with `resolution=1` and never updates. The UI elements are decorative.

### N4. Backend-only endpoints (no frontend consumer)

These endpoints exist in the backend but are not called by any frontend page. They are valid API surfaces for external use or future features:
- `GET /api/entities` + `GET /api/entities/{id}` (entities.py)
- `GET /api/sightings` + `GET /api/sightings/shapes` (sightings.py)
- `GET /api/sources/{slug}` (sources.py)
- `GET /api/nara/series` + `GET /api/nara/series/{id}` (nara.py)
- `GET /api/videos/{id}/transcript` (standalone JSON)
- `GET /api/ask` (GET variant; frontend uses POST only)
- `GET /api/health` (infrastructure endpoint)

### N5. Search page `asset_id` links to `/doc/` for all result types

**File**: `web/src/app/search/page.tsx:354`
**Status**: Search results link to `/doc/${r.asset_id}` regardless of `asset_type`. If a search result is a video (`asset_type = 'video'`), clicking it opens the document viewer instead of the video player at `/video/${id}`. Minor UX issue, not a wire break -- the doc page handles video-type assets.

### N6. Insights page `source_distribution` data fetched but never rendered

**File**: `web/src/app/insights/page.tsx:20`, `backend/routers/insights.py:92-99`
**Status**: The `InsightData` interface declares `source_distribution` and the backend computes it, but no UI component renders this data. The field is fetched and silently ignored.

### N7. Monitor HTML hardcodes default key

**File**: `monitor/index.html`
**Status**: The monitor dashboard sends the key as a query param. The default key is `tua-monitor-2026` and is hardcoded in both the backend and the monitor HTML config. Not a wire issue per se -- it works -- but noted for security awareness.

## Wire Map (All Pages)

| Page | API Calls | Backend Router | Status |
|------|-----------|---------------|--------|
| `/` (landing) | `GET /api/stats`, `GET /api/sources` | stats.py, sources.py | OK |
| `/browse` | `GET /api/browse?page=&per_page=&source=&asset_type=&classification=&date_from=&date_to=` | browse.py | FIXED (F2, F3, F4) |
| `/search` | `GET /api/search?q=&mode=hybrid&limit=30`, `POST /api/ask` (SSE) | search.py, ask.py | OK |
| `/doc/[id]` | `GET /api/docs/{id}` | docs.py | FIXED (F1) |
| `/video/[id]` | `GET /api/videos/{id}`, stream/thumbnail via direct URL | videos.py | OK |
| `/videos` | `GET /api/videos?page=&per_page=18` | videos.py | OK |
| `/timeline` | None (hardcoded) | timeline.py (unused) | NOTED (N1) |
| `/map` | `GET /api/sightings/heatmap?resolution=1` | sightings.py | OK (filters N3) |
| `/sources` | `GET /api/sources` | sources.py | OK |
| `/programs` | None (hardcoded) | programs.py (unused) | NOTED (N2) |
| `/images` | `GET /api/browse?asset_type=image`, `GET /api/nara/images` | browse.py, nara.py | FIXED (F5) |
| `/insights` | `GET /api/insights/computed` | insights.py | OK (N6) |
| `/about` | None (static) | N/A | OK |
| monitor | `/api/monitor/live`, `/connections`, `/suspicious`, `/ip/{ip}`, `/block`, `/unblock`, `/blocked`, `/killswitch` | monitor.py | OK |

## Sidebar Navigation

All 11 nav items in `Sidebar.tsx` point to valid routes that exist as page directories under `web/src/app/`. No broken links.

## SearchBar

Routes to `/search?q=...` on submit. The search page reads `q` from URL params. Wire is clean.

## TypeScript Verification

`npx tsc --noEmit` passes with zero errors after all fixes.
