# Security Policy

## Reporting Vulnerabilities

If you find a security issue, do NOT open a public GitHub issue.

Email: jason@jasonpaulmichaels.co

Include:
- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if you have one)

I'll acknowledge within 48 hours and provide a timeline for a fix.

## Supported Versions

Only the latest version on the `main` branch receives security updates.

## Security Measures

### Network
- No open ports. All public access via Cloudflare Tunnel.
- Backend bound to `127.0.0.1` (not LAN-accessible).
- CORS restricted to production domain + localhost development.

### Rate Limiting
- Global: 60 requests/min per IP
- AI endpoint (`/api/ask`): 5 requests/min per IP
- Per-IP connection cap: 50 concurrent

### Headers
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY` (non-PDF responses)
- `Content-Security-Policy: frame-ancestors 'self' http://localhost:* https://*.jasonpaulmichaels.co` (PDF responses, allows iframe embedding for the viewer)
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy` (restrictive)
- `X-XSS-Protection: 1; mode=block`

### Input Validation
- Path traversal protection: all file paths resolved via `realpath` + checked against allowlisted directories
- Query parameters validated with Pydantic models (type, range, length)
- AI question input capped at 1000 characters

### Known CVE Mitigations
- CVE-2025-29927: `x-middleware-subrequest` header blocked at the application layer

### Monitoring and Active Defense
- All requests logged with IP, path, user-agent, response code
- Batched async DB writer (50-entry buffer / 2s flush) to PostgreSQL `monitor_request` table + JSONL file
- Pattern detection for: SQL injection, path traversal, scanner fingerprints, suspicious user agents
- Private monitoring dashboard (key-protected) with per-IP detail modal
- IP Intelligence OSINT enrichment (665-line service): reverse DNS, ip-api.com geolocation, WHOIS, AbuseIPDB, GreyNoise, Shodan, behavioral analysis from request history. Cached 24h in `monitor_ip_intel` table.
- Per-IP blocklist: DB-backed (`monitor_blocked_ips`), in-memory set with async refresh. Block/unblock via monitor API.
- Sentinel auto-defense: monitors flagged request rate, kills Cloudflare tunnel if threshold exceeded (default: 50 threats in 300s window). Manual restart required after review.

### What's NOT in Scope
- The source documents themselves are public records (FOIA, declassified, NARA). Accessing them is the point.
- Rate limits may be adjusted. Don't confuse "slow" with "broken."

## Dependency Policy

- Python dependencies pinned in requirements.txt
- Node dependencies locked via package-lock.json
- Qdrant runs in Docker with version-pinned images
