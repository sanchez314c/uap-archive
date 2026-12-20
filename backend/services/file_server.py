"""Utility for serving files with HTTP Range request support.

Handles partial content responses for video streaming and large PDF downloads.
"""

from __future__ import annotations

import mimetypes
import os
import re
import stat

from fastapi import HTTPException, Request
from fastapi.responses import Response, StreamingResponse

_RANGE_RE = re.compile(r"bytes=(\d+)-(\d*)")

# Map extensions to MIME types for common UAP archive files
_MIME_OVERRIDES = {
    ".pdf": "application/pdf",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".mov": "video/quicktime",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}


def _guess_mime(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext in _MIME_OVERRIDES:
        return _MIME_OVERRIDES[ext]
    mime, _ = mimetypes.guess_type(path)
    return mime or "application/octet-stream"


def _sanitize_filename(name: str) -> str:
    """Strip characters that could break Content-Disposition headers."""
    return re.sub(r"[^\w\s\-.]", "_", name).strip()[:200]


_ALLOWED_ROOTS = (
    "/home/user/RAID/Personal-Files/UAP-Files",
    "/home/user/RAID/Development/Projects/portfolio/00-ACTIVE/uap-archive/data",
    "/tmp/uap-nara-cache",
)


async def serve_file_with_range(
    request: Request,
    file_path: str,
    media_type: str | None = None,
    filename: str | None = None,
    inline: bool = True,
) -> Response:
    """Serve a file supporting HTTP Range requests for streaming.

    Args:
        request: The incoming FastAPI request (for Range header).
        file_path: Absolute path to the file on disk.
        media_type: Override MIME type. Autodetected if None.
        filename: Override filename for Content-Disposition.
        inline: True for inline display, False for attachment/download.
    """
    resolved = os.path.realpath(file_path)
    if not any(resolved.startswith(root) for root in _ALLOWED_ROOTS):
        raise HTTPException(status_code=403, detail="Access denied")
    if not os.path.isfile(resolved):
        raise HTTPException(status_code=404, detail="File not found on disk")

    file_stat = os.stat(resolved)
    file_size = file_stat[stat.ST_SIZE]
    content_type = media_type or _guess_mime(file_path)
    display_name = _sanitize_filename(filename or os.path.basename(file_path))
    disposition = "inline" if inline else "attachment"

    range_header = request.headers.get("range")

    if not range_header:
        # Full file response
        def iter_full():
            with open(resolved, "rb") as f:
                while chunk := f.read(65536):
                    yield chunk

        return StreamingResponse(
            iter_full(),
            status_code=200,
            media_type=content_type,
            headers={
                "Content-Length": str(file_size),
                "Content-Disposition": f'{disposition}; filename="{display_name}"',
                "Accept-Ranges": "bytes",
            },
        )

    # Parse Range header
    match = _RANGE_RE.match(range_header)
    if not match:
        raise HTTPException(status_code=416, detail="Invalid range header")

    start = int(match.group(1))
    end_str = match.group(2)
    end = int(end_str) if end_str else file_size - 1

    if start >= file_size or end >= file_size or start > end:
        raise HTTPException(
            status_code=416,
            detail="Range not satisfiable",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    content_length = end - start + 1

    def iter_range():
        with open(resolved, "rb") as f:
            f.seek(start)
            remaining = content_length
            while remaining > 0:
                chunk_size = min(65536, remaining)
                data = f.read(chunk_size)
                if not data:
                    break
                remaining -= len(data)
                yield data

    return StreamingResponse(
        iter_range(),
        status_code=206,
        media_type=content_type,
        headers={
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Content-Length": str(content_length),
            "Content-Disposition": f'{disposition}; filename="{display_name}"',
            "Accept-Ranges": "bytes",
        },
    )
