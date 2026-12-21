#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() { echo -e "${GREEN}[TUA]${NC} $1"; }
warn() { echo -e "${YELLOW}[TUA]${NC} $1"; }
err() { echo -e "${RED}[TUA]${NC} $1" >&2; }

cleanup() {
    log "Shutting down..."
    [ -n "${BACKEND_PID:-}" ] && kill "$BACKEND_PID" 2>/dev/null
    [ -n "${FRONTEND_PID:-}" ] && kill "$FRONTEND_PID" 2>/dev/null
    wait 2>/dev/null
    log "Done."
}
trap cleanup EXIT INT TERM

# Check system dependencies
for cmd in python3 node npm pg_isready; do
    if ! command -v "$cmd" &>/dev/null; then
        err "Missing required command: $cmd"
        exit 1
    fi
done

# Check PostgreSQL
if ! pg_isready -h localhost -p 5432 -q 2>/dev/null; then
    err "PostgreSQL not running on localhost:5432"
    exit 1
fi
log "PostgreSQL: OK"

# Check Qdrant
QDRANT_PORT="${QDRANT_PORT:-41146}"
if ! curl -sf "http://localhost:${QDRANT_PORT}/healthz" &>/dev/null; then
    warn "Qdrant not running on :${QDRANT_PORT} (semantic search will be unavailable)"
fi

# Python venv
if [ ! -d ".venv" ]; then
    log "Creating Python virtual environment..."
    python3 -m venv .venv
fi
source .venv/bin/activate

# Install Python deps
if [ -f "requirements.txt" ]; then
    log "Installing Python dependencies..."
    pip install -q -r requirements.txt
fi

# Node deps (frontend)
if [ ! -d "web/node_modules" ]; then
    log "Installing frontend dependencies..."
    (cd web && npm ci)
fi

# Load env
if [ -f ".env" ]; then
    set -a
    source .env
    set +a
fi

# Start backend
log "Starting FastAPI backend on :${BACKEND_PORT:-47143}..."
python3 -m uvicorn backend.main:app \
    --host 127.0.0.1 \
    --port "${BACKEND_PORT:-47143}" \
    --workers 2 &
BACKEND_PID=$!

sleep 2
if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    err "Backend failed to start"
    exit 1
fi
log "Backend PID: $BACKEND_PID"

# Start frontend
FRONTEND_PORT="${FRONTEND_PORT:-3777}"
log "Starting Next.js frontend on :${FRONTEND_PORT}..."
(cd web && npm run dev -- -p "$FRONTEND_PORT") &
FRONTEND_PID=$!

sleep 3
log "Frontend PID: $FRONTEND_PID"

log "========================================="
log "The UAP Archive is running:"
log "  Frontend: http://localhost:${FRONTEND_PORT}"
log "  Backend:  http://localhost:${BACKEND_PORT:-47143}"
log "  API docs: disabled (production mode)"
log "========================================="
log "Press Ctrl+C to stop all services."

wait
