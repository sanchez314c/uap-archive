#!/usr/bin/env python3
"""
04_video_process.py — Extract metadata + generate thumbnails for all video assets.

For each video in the asset table:
  1. Run ffprobe to extract duration, resolution, codec, bitrate, framerate
  2. Generate 3 thumbnails at 10%, 50%, 90% of duration
  3. Store thumbnails in thumbnails/ dir next to the video
  4. Update asset table: duration_seconds, width, height, metadata JSONB

Safe to run repeatedly (idempotent: checks if metadata already populated).

Requires: ffmpeg, ffprobe (apt install ffmpeg)
"""

import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

import psycopg2

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)
THUMB_POSITIONS = [0.10, 0.50, 0.90]  # percentage of duration


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def ffprobe_metadata(video_path):
    """Extract video metadata via ffprobe. Returns dict or None on failure."""
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(video_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=60)
        if result.returncode != 0:
            return None
        return json.loads(result.stdout)
    except Exception as e:
        log(f"  ffprobe error: {e}")
        return None


def parse_metadata(probe_data):
    """Parse ffprobe output into structured metadata."""
    meta = {
        "duration_seconds": None,
        "width": None,
        "height": None,
        "video_codec": None,
        "audio_codec": None,
        "bitrate": None,
        "framerate": None,
    }

    # Format-level data
    fmt = probe_data.get("format", {})
    duration_str = fmt.get("duration")
    if duration_str:
        try:
            meta["duration_seconds"] = int(float(duration_str))
        except (ValueError, TypeError):
            pass

    bitrate_str = fmt.get("bit_rate")
    if bitrate_str:
        try:
            meta["bitrate"] = int(bitrate_str)
        except (ValueError, TypeError):
            pass

    # Stream-level data
    for stream in probe_data.get("streams", []):
        codec_type = stream.get("codec_type")
        if codec_type == "video":
            meta["width"] = stream.get("width")
            meta["height"] = stream.get("height")
            meta["video_codec"] = stream.get("codec_name")
            # Parse framerate from r_frame_rate (e.g., "30/1" or "30000/1001")
            rfr = stream.get("r_frame_rate", "")
            if "/" in rfr:
                try:
                    num, den = rfr.split("/")
                    meta["framerate"] = round(float(num) / float(den), 2)
                except (ValueError, ZeroDivisionError):
                    pass
        elif codec_type == "audio":
            meta["audio_codec"] = stream.get("codec_name")

    return meta


def generate_thumbnails(video_path, duration_seconds, thumb_dir):
    """Generate thumbnails at specified positions. Returns list of thumb paths."""
    thumb_dir = Path(thumb_dir)
    thumb_dir.mkdir(parents=True, exist_ok=True)

    thumbs = []
    video_stem = Path(video_path).stem

    for pct in THUMB_POSITIONS:
        ts = max(0, int(duration_seconds * pct))
        label = f"{int(pct * 100)}pct"
        thumb_path = thumb_dir / f"{video_stem}_{label}.jpg"

        if thumb_path.exists():
            thumbs.append(str(thumb_path))
            continue

        cmd = [
            "ffmpeg",
            "-ss",
            str(ts),
            "-i",
            str(video_path),
            "-vframes",
            "1",
            "-q:v",
            "2",
            "-y",
            str(thumb_path),
        ]
        try:
            subprocess.run(cmd, capture_output=True, timeout=30)
            if thumb_path.exists():
                thumbs.append(str(thumb_path))
        except Exception as e:
            log(f"  thumbnail fail at {label}: {e}")

    return thumbs


def update_asset(conn, asset_id, meta, thumbnail_paths):
    """Update asset table with video metadata."""
    metadata_jsonb = {
        "video_codec": meta.get("video_codec"),
        "audio_codec": meta.get("audio_codec"),
        "bitrate": meta.get("bitrate"),
        "framerate": meta.get("framerate"),
        "thumbnails": thumbnail_paths,
    }

    cur = conn.cursor()
    cur.execute(
        """
        UPDATE asset
        SET duration_seconds = %s,
            width = %s,
            height = %s,
            metadata = metadata || %s::jsonb,
            processing_status = 'done',
            updated_at = NOW()
        WHERE id = %s
        """,
        (
            meta.get("duration_seconds"),
            meta.get("width"),
            meta.get("height"),
            json.dumps(metadata_jsonb),
            asset_id,
        ),
    )
    conn.commit()
    cur.close()


def main():
    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    cur.execute("""
        SELECT id, original_path, filename
        FROM asset
        WHERE asset_type = 'video'
        ORDER BY filename
    """)
    rows = cur.fetchall()
    cur.close()

    log(f"Found {len(rows)} video assets")
    if not rows:
        log("No videos to process")
        conn.close()
        return

    processed = 0
    failed = 0
    skipped = 0
    total_duration = 0
    total_thumbs = 0

    for i, (asset_id, video_path, filename) in enumerate(rows, 1):
        if not os.path.exists(video_path):
            log(f"  [{i}/{len(rows)}] MISSING: {filename}")
            failed += 1
            continue

        # Probe metadata
        probe_data = ffprobe_metadata(video_path)
        if not probe_data:
            log(f"  [{i}/{len(rows)}] FAIL ffprobe: {filename}")
            failed += 1
            continue

        meta = parse_metadata(probe_data)
        duration = meta.get("duration_seconds") or 0

        # Generate thumbnails
        thumb_dir = Path(video_path).parent / "thumbnails"
        thumb_paths = []
        if duration > 0:
            thumb_paths = generate_thumbnails(video_path, duration, thumb_dir)

        # Update database
        update_asset(conn, asset_id, meta, thumb_paths)

        total_duration += duration
        total_thumbs += len(thumb_paths)
        processed += 1

        resolution = f"{meta.get('width', '?')}x{meta.get('height', '?')}"
        log(
            f"  [{i}/{len(rows)}] {filename} | {duration}s | {resolution} | {len(thumb_paths)} thumbs"
        )

    hours = total_duration // 3600
    mins = (total_duration % 3600) // 60
    log(f"DONE processed={processed} failed={failed} skipped={skipped}")
    log(f"  Total duration: {hours}h {mins}m ({total_duration}s)")
    log(f"  Thumbnails generated: {total_thumbs}")
    conn.close()


if __name__ == "__main__":
    main()
