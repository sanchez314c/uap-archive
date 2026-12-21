# Security Audit Report - The UAP Archive

**Date**: 2026-06-08 (Re-audit)
**Previous Audit**: 2026-05-25
**Auditor**: Master Control (automated forensic audit)
**Scope**: Full backend (FastAPI), frontend (Next.js), monitor (Electron), scripts
**Deployment**: uap.jasonpaulmichaels.co via Cloudflare Tunnel

---

## Summary

**Re-audit of full codebase. 14 prior findings verified. 5 new findings identified and fixed.**

| Severity | Prior (2026-05-25) | New (2026-06-08) | Status |
|----------|-------------------|-------------------|--------|
| Critical | 1 | 0 | All Fixed |
| High | 4 | 1 | All Fixed |
| Medium | 6 | 2 | All Fixed |
| Low | 3 | 1 | All Fixed |
| Info | 0 | 1 | Documented |

---

## Prior Findings - Verification Status

All 14 findings from the 2026-05-25 audit remain fixed:

1. [CRITICAL] Electron webSecurity -- VERIFIED: `webSecurity: true`, `sandbox: true`, `contextIsolation: true` in `monitor/main.js`
2. [HIGH] Timing-safe key comparison -- VERIFIED: `hmac.compare_digest()` in `monitor.py:42`
3. [HIGH] Path fields in API responses -- VERIFIED: No `original_path`, `canonical_path`, `zip_path` in `models.py`. `ConfigDict(extra="ignore")` base class present.
4. [HIGH] Zip bomb protection -- VERIFIED: 200MB max in `nara.py:197`
5. [HIGH] Heatmap LIMIT -- VERIFIED: `LIMIT 10000` in `sightings.py:139`
6. [MEDIUM] Input validation `max_length` -- VERIFIED on all string params across all routers
7. [MEDIUM] Sort/order/mode enum validation -- VERIFIED: regex `pattern` on sort, order, mode params
8. [MEDIUM] Date format validation -- VERIFIED: `pattern=r"^\d{4}-\d{2}-\d{2}$"` on all date params
9. [MEDIUM] Timeline LIMIT 5000 -- VERIFIED in `timeline.py:74`
10. [MEDIUM] XSS escaping in Electron -- VERIFIED: `esc()` function applied to all user values
11. [MEDIUM] Path param length bounds -- VERIFIED on `programs.py`, `sources.py`, `nara.py`
12. [LOW] AskRequest field validation -- VERIFIED: `Field(..., min_length=1, max_length=1000)` in `models.py`
13. [LOW] Electron navigation blocking -- VERIFIED: `will-navigate` handler, `setWindowOpenHandler` present
14. [LOW] Electron permission handler -- VERIFIED: `setPermissionRequestHandler` denies all

---

## New Findings (2026-06-08)

### 15. [HIGH] Monitor key using hardcoded default in production
**File**: `backend/routers/monitor.py:29`, `.env`
**Issue**: `UAP_MONITOR_KEY` env var was not set in `.env`, causing fallback to hardcoded default `tua-monitor-2026`. This default is guessable and present in source code. The monitor key grants access to: real-time request logs, IP intelligence, IP blocking/unblocking, and the kill switch (stops Cloudflare tunnel).
**Fix**: 
- Generated cryptographic random key (`secrets.token_urlsafe(32)`) and added to `.env`
- Added startup warning log when default key is detected

### 16. [MEDIUM] XSS via single-quote injection in Electron monitor onclick handlers
**File**: `monitor/index.html:739`
**Issue**: The `esc()` HTML escaping function used `textContent`/`innerHTML` which escapes `<`, `>`, `&`, `"` but NOT single quotes (`'`). IP addresses and other values are interpolated into `onclick="openIpModal('${esc(r.ip)}')"` attributes. An attacker-controlled `X-Forwarded-For` header value containing `');alert(1);//` could break out of the single-quoted JavaScript string and execute arbitrary code in the Electron renderer.
**Fix**: Added `.replace(/'/g, '&#39;')` to the `esc()` function to also escape single quotes.

### 17. [MEDIUM] Expensive insights endpoint without dedicated rate limit
**File**: `backend/routers/insights.py`
**Issue**: The `/api/insights/computed` endpoint runs 8 aggregate queries (joins, GROUP BY, ORDER BY) across multiple large tables. While covered by the global 60/min rate limit, an attacker sending 60 requests/minute to this endpoint specifically could cause sustained high DB load.
**Fix**: Added dedicated `@_limiter.limit("10/minute")` rate limit to the computed insights endpoint.

### 18. [LOW] Missing HSTS header
**File**: `backend/main.py`
**Issue**: SecurityHeadersMiddleware did not include `Strict-Transport-Security`. While Cloudflare terminates TLS and the site is HTTPS-only, the HSTS header provides defense-in-depth by instructing browsers to always use HTTPS, even for the first request.
**Fix**: Added `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload` to the SecurityHeadersMiddleware.

### 19. [LOW] Electron monitor HTML missing Content-Security-Policy meta tag
**File**: `monitor/index.html`
**Issue**: The Electron monitor HTML had no CSP meta tag. While Electron's `sandbox: true` and `contextIsolation: true` provide strong isolation, a CSP adds defense-in-depth by restricting what scripts and connections the renderer can make.
**Fix**: Added `<meta http-equiv="Content-Security-Policy">` restricting `default-src`, `script-src`, `connect-src`, and `img-src` to appropriate origins.

---

## Full Audit Checklist - Verification Results

### 1. SQL Injection
**Status**: PASS
All 15 router files and 7 service files audited. Every database query uses asyncpg parameterized queries (`$1`, `$2`, `$3`...). Dynamic WHERE clauses build condition lists and parameter arrays separately. Sort columns use fixed maps (`_SORT_MAP` in browse.py, conditional assignment in videos.py). Sort direction is binary conditional (`"ASC" if order == "asc" else "DESC"`). No string interpolation of user input into SQL anywhere.

### 2. Path Traversal
**Status**: PASS
`file_server.py:72-73` applies `os.path.realpath()` to resolve symlinks and `..` components, then verifies the resolved path starts with an entry in `_ALLOWED_ROOTS`. All file-serving endpoints (`docs.py`, `videos.py`, `nara.py`) route through `serve_file_with_range()`. NARA cache paths use UUID-based filenames with `/` and `\` replacement. Video thumbnails use UUID-derived paths under `data/video-thumbs/`.

### 3. Command Injection
**Status**: PASS
Backend uses `asyncio.create_subprocess_exec()` (not `shell=True`) for systemctl calls in `monitor.py` and `sentinel.py`. Arguments are hardcoded strings (`"sudo"`, `"systemctl"`, `"stop"`, `"cloudflared.service"`). No user input reaches subprocess calls. Scripts directory uses `subprocess.run()` with list arguments (no shell=True). No `os.system()` or `os.popen()` calls found.

### 4. XSS
**Status**: PASS (after fix #16)
- **Frontend (Next.js)**: React's JSX auto-escaping handles all dynamic content. Single `dangerouslySetInnerHTML` usage is for static JSON-LD structured data (no user input).
- **Electron Monitor**: `esc()` function now escapes `<`, `>`, `&`, `"`, and `'`. All user-controllable values in innerHTML templates use `esc()`. CSP meta tag added.

### 5. SSRF
**Status**: PASS
- IP intelligence (`ip_intel.py`) fetches from `ip-api.com`, AbuseIPDB, GreyNoise, Shodan -- all hardcoded URLs. The IP address passed to these APIs comes from request headers (not user POST body). The `ipaddress.ip_address()` validation in `monitor.py:65,83,94` ensures only valid IPs are passed.
- AI archivist (`archivist.py`) calls a hardcoded LLM endpoint URL from config. User input is passed as message content only, not as a URL.

### 6. Auth/AuthZ
**Status**: PASS (after fix #15)
- Monitor endpoints require `key` query param verified via `hmac.compare_digest()` (constant-time).
- All monitor actions (block, unblock, killswitch) require key verification.
- Public endpoints (browse, search, docs, videos, etc.) are intentionally unauthenticated (public-interest research archive).
- Monitor key is now a cryptographic random value.

### 7. Rate Limiting
**Status**: PASS (after fix #17)
- Global: 60/min per IP via slowapi
- `/api/ask`: 5/min per IP (dedicated limiter)
- `/api/insights/computed`: 10/min per IP (new dedicated limiter)
- Rate limiting keys on real client IP via `CF-Connecting-IP` header (Cloudflare) with `X-Forwarded-For` last-entry fallback
- Per-IP connection limit: 50 concurrent via `access_log.py`

### 8. Input Validation
**Status**: PASS
All query parameters have `max_length`, `ge`, `le`, or `pattern` constraints. Pagination is bounded (`per_page` max 200). UUID path params use `uuid.UUID` type validation. The `AskRequest` model enforces `min_length=1, max_length=1000`.

### 9. CSP/Security Headers
**Status**: PASS (after fixes #18, #19)
- `X-Content-Type-Options: nosniff`
- `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload` (NEW)
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy: camera=(), microphone=(), geolocation=()`
- `X-XSS-Protection: 1; mode=block`
- `X-Frame-Options: DENY` (non-media paths)
- `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` (non-media paths)
- `Content-Security-Policy` with `frame-ancestors 'self' ...` for media paths (PDF, video stream, thumbnail)
- CVE-2025-29927 mitigation: `x-middleware-subrequest` header blocking
- Electron CSP meta tag (NEW)

### 10. Electron Security
**Status**: PASS
- `nodeIntegration: false`
- `contextIsolation: true`
- `webSecurity: true`
- `sandbox: true`
- `allowRunningInsecureContent: false`
- `will-navigate` blocks non-`file://` navigation
- `setWindowOpenHandler` denies all popups
- `setPermissionRequestHandler` denies all permissions
- `preload.js` exposes minimal API via `contextBridge`
- `open-external` IPC only allows `https://` URLs
- CSP meta tag restricts script/connect sources

### 11. Denial of Service
**Status**: PASS
- Pagination bounded: `per_page` max 200 across all endpoints
- Heatmap: `LIMIT 10000` on grid aggregation
- Timeline: `LIMIT 5000` on asset query
- Entity mentions: `LIMIT 100` on mention queries
- Related entities: `LIMIT 20` on related entity queries
- NARA extraction: 200MB max file size
- PDF thumbnails: semaphore limits concurrent generation to 2
- Per-IP connection limit: 50 concurrent
- SSE streaming: 120s timeout on LLM call
- Access log ring buffer: maxlen=500, DB buffer size-bounded
- Log rotation at 50MB
- Request data retention purge (30 days)

### 12. Information Disclosure
**Status**: PASS
- No filesystem paths in API responses (internal paths excluded from models via `extra="ignore"`)
- OpenAPI/Swagger disabled: `docs_url=None`, `redoc_url=None`, `openapi_url=None`
- FastAPI 422 validation errors are safe (field names only, no stack traces)
- Exception handlers return generic messages
- Backend binds to `127.0.0.1` only

### 13. Dependency Vulnerabilities
**Status**: PASS
- `npm audit` (web): 0 vulnerabilities
- `npm audit` (monitor): 0 vulnerabilities
- Python dependencies: all pinned to minimum versions with latest patches available

---

## Informational Notes

- **AI Prompt Injection**: The RAG archivist passes user questions directly to the LLM with retrieved context. The LLM has no tool use, no function calling, and read-only access to public archive data. Risk is limited to misleading answers about UAP content. Standard RAG system behavior.
- **Database Password**: `.env` uses password `1234` for local PostgreSQL. Acceptable for local development; PostgreSQL only listens on localhost.
- **Duplicated `_get_real_ip()`**: Function appears in `main.py`, `ask.py`, and now `insights.py`. Should be consolidated to a shared utility. Not a security issue but a maintenance concern.
- **ARCHIVIST AI_BASE_URL**: Previous audit noted "hardcoded https://api.anthropic.com/v1/messages" -- this has been corrected to use `settings.ai_base_url` (Z.AI endpoint). Verified in current code.

---

## Deployment Hardening (Pre-existing)

- Backend binds to `127.0.0.1` only (not `0.0.0.0`)
- Cloudflare Tunnel provides TLS termination and DDoS protection
- Per-IP connection limit (50 concurrent) prevents connection exhaustion
- Access logging with threat detection for monitoring
- Log rotation prevents disk exhaustion
- Sentinel auto-defense kills tunnel on sustained attack
- CORS restricted to production domain + localhost dev
