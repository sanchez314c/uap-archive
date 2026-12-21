# Deployment

Self-hosted on bare metal. Public access via Cloudflare Tunnel.

## Architecture

```
Internet -> Cloudflare Edge -> Tunnel -> localhost services
```

No open ports on the host. All traffic routes through Cloudflare.

## Public URLs

| URL | Routes To |
|-----|-----------|
| `uap.jasonpaulmichaels.co` | Next.js on `localhost:3777` |
| `uap-api.jasonpaulmichaels.co` | FastAPI on `127.0.0.1:47143` |

## Services

### Backend (FastAPI)

systemd unit: `uap-archive-backend.service`

```ini
[Unit]
Description=UAP Archive Backend
After=postgresql.service

[Service]
Type=simple
WorkingDirectory=/media/heathen-admin/RAID/Development/Projects/portfolio/00-ACTIVE/uap-archive
ExecStart=/usr/bin/python3 -m uvicorn backend.main:app --host 127.0.0.1 --port 47143
Restart=always
RestartSec=5
Environment=BACKEND_PORT=47143

[Install]
WantedBy=multi-user.target
```

### Frontend (Next.js)

For production, build and serve:

```bash
cd web
npm run build
npm run start  # starts on port 3777
```

Or use a systemd unit similar to the backend.

### Qdrant

Runs in Docker:

```bash
docker run -d --name qdrant \
  -p 41146:6333 \
  -v /path/to/qdrant-storage:/qdrant/storage \
  qdrant/qdrant
```

### PostgreSQL

Standard system PostgreSQL 16. Database: `uap_archive`.

## Cloudflare Tunnel Config

Add ingress rules to `/etc/cloudflared/config.yml`:

```yaml
ingress:
  - hostname: uap.jasonpaulmichaels.co
    service: http://localhost:3777
  - hostname: uap-api.jasonpaulmichaels.co
    service: http://127.0.0.1:47143
```

Then:

```bash
sudo systemctl restart cloudflared
cloudflared tunnel route dns <tunnel-id> uap.jasonpaulmichaels.co
cloudflared tunnel route dns <tunnel-id> uap-api.jasonpaulmichaels.co
```

## Environment Variables

See `.env.example` for all required variables:

| Variable | Description | Example |
|----------|-------------|---------|
| `BACKEND_PORT` | FastAPI port | `47143` |
| `DATABASE_URL` | Postgres connection string | `postgresql://postgres:pw@localhost:5432/uap_archive` |
| `QDRANT_HOST` | Qdrant hostname | `localhost` |
| `QDRANT_PORT` | Qdrant port | `41146` |
| `ASSET_ROOT` | Path to source files on disk | `/path/to/uap-files` |

## Asset Storage

Source files live on a ZFS RAID. The `ASSET_ROOT` env var tells the backend where to find PDFs, videos, and images. The backend serves files directly from this path with range request support.

NARA Blue Book ZIPs are also on the RAID. The backend indexes ZIP contents into the database and extracts files on-demand with a cache layer.

## Ports Summary

| Service | Port | Binding | Notes |
|---------|------|---------|-------|
| Next.js | 3777 | localhost | Frontend SSR |
| FastAPI | 47143 | 127.0.0.1 | Backend API |
| PostgreSQL | 5432 | localhost | Database |
| Qdrant | 41146 | Docker | Vector search |

## Health Check

```bash
curl http://localhost:47143/api/health
# {"status":"ok","db":"ok","qdrant":"ok"}
```

## Logs

- Backend: `journalctl -u uap-archive-backend -f`
- Cloudflare: `journalctl -u cloudflared -f`
- Application logs: `logs/` directory (request logging, threat detection)

## Updating

```bash
cd /media/heathen-admin/RAID/Development/Projects/portfolio/00-ACTIVE/uap-archive
git pull

# Backend: restart service
sudo systemctl restart uap-archive-backend

# Frontend: rebuild
cd web && npm run build
# restart frontend service or process
```
