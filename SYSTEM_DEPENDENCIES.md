# System Dependencies

These must be installed on the host before running The UAP Archive.

| Dependency | Purpose | Install |
|-----------|---------|---------|
| Python 3.11+ | Backend API, processing scripts | `apt install python3 python3-venv` |
| Node.js 24+ | Next.js frontend | `nvm install --lts` |
| PostgreSQL 16 | Primary database | `apt install postgresql-16` |
| Docker | Qdrant vector DB container | `apt install docker.io` |
| ffmpeg | Video processing, thumbnail extraction | `apt install ffmpeg` |
| tesseract-ocr | OCR engine (used via ocrmypdf) | `apt install tesseract-ocr` |
| ghostscript | PDF manipulation (used via ocrmypdf) | `apt install ghostscript` |
| unpaper | PDF cleaning (used via ocrmypdf) | `apt install unpaper` |
| poppler-utils | PDF rendering (pdftotext, pdfinfo) | `apt install poppler-utils` |

## Optional

| Dependency | Purpose | Install |
|-----------|---------|---------|
| Qdrant | Semantic search (runs in Docker) | `docker pull qdrant/qdrant` |
| CUDA drivers | GPU-accelerated Whisper transcription | NVIDIA installer |
| ComfyUI | Thumbnail generation via AI | See ComfyUI docs |

## Quick Install (Ubuntu/Debian)

```bash
sudo apt install python3 python3-venv nodejs npm postgresql-16 \
    docker.io ffmpeg tesseract-ocr ghostscript unpaper poppler-utils
```
