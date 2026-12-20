#!/usr/bin/env python3
"""
video_clip_gen.py — Extract high-interest video clips from transcribed UAP videos.

Strategy:
  1. Query video_transcript for segments with high keyword density
  2. Merge adjacent segments into 30-60s clips
  3. Extract clips via ffmpeg with title overlays
  4. Output clip metadata JSON for content pipeline
"""

import json
import os
import re
import subprocess
from datetime import datetime

import psycopg2
import psycopg2.extras

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "content_output",
    "clips",
)

HIGH_INTEREST_KEYWORDS = [
    "unidentified",
    "anomalous",
    "unknown origin",
    "not ours",
    "transmedium",
    "hypersonic",
    "no exhaust",
    "no wings",
    "defied physics",
    "impossible",
    "anti-gravity",
    "classified",
    "top secret",
    "restricted",
    "recovered",
    "crash retrieval",
    "reverse engineer",
    "non-human",
    "biologics",
    "intelligence",
    "radar",
    "infrared",
    "FLIR",
    "gimbal",
    "threat",
    "incursion",
    "airspace violation",
    "congressional",
    "oversight",
    "whistleblower",
    "program",
    "AATIP",
    "AAWSAP",
    "AARO",
    "Blue Book",
]

KEYWORD_PATTERN = re.compile(
    "|".join(re.escape(k) for k in HIGH_INTEREST_KEYWORDS),
    re.IGNORECASE,
)

MIN_CLIP_MS = 5_000
MAX_CLIP_MS = 60_000
MERGE_GAP_MS = 8_000

VIDEO_IMPORTANCE = {
    "GIMBAL": 10,
    "GOFAST": 10,
    "go-fast": 10,
    "FLIR1": 10,
    "tic-tac": 9,
    "Nimitz": 9,
    "Puerto-Rico": 8,
    "Navy": 8,
    "AARO": 7,
    "Unresolved": 7,
    "Mt-Etna": 6,
    "Mosul": 6,
    "Middle-East": 6,
    "Gemini": 5,
    "NASA": 5,
}


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def score_segment(text, filename=""):
    keyword_matches = KEYWORD_PATTERN.findall(text)
    keyword_score = (
        len(keyword_matches) + len(set(m.lower() for m in keyword_matches)) * 2
    )

    speech_score = 0
    words = text.split()
    if len(words) >= 3:
        speech_score = min(len(words), 20)

    video_score = 0
    for key, val in VIDEO_IMPORTANCE.items():
        if key.lower() in filename.lower():
            video_score = max(video_score, val)

    return keyword_score + speech_score + video_score


def merge_segments(segments):
    """Merge adjacent high-scoring segments into clips."""
    if not segments:
        return []

    clips = []
    current = {
        "start_ms": segments[0]["start_ms"],
        "end_ms": segments[0]["end_ms"],
        "text": segments[0]["text"],
        "score": segments[0]["score"],
    }

    for seg in segments[1:]:
        gap = seg["start_ms"] - current["end_ms"]
        duration = seg["end_ms"] - current["start_ms"]

        if gap <= MERGE_GAP_MS and duration <= MAX_CLIP_MS:
            current["end_ms"] = seg["end_ms"]
            current["text"] += " " + seg["text"]
            current["score"] += seg["score"]
        else:
            if current["end_ms"] - current["start_ms"] >= MIN_CLIP_MS:
                clips.append(current)
            current = {
                "start_ms": seg["start_ms"],
                "end_ms": seg["end_ms"],
                "text": seg["text"],
                "score": seg["score"],
            }

    if current["end_ms"] - current["start_ms"] >= MIN_CLIP_MS:
        clips.append(current)

    return clips


def extract_clip(video_path, start_ms, end_ms, output_path):
    """Extract clip via ffmpeg. Returns True on success."""
    start_s = start_ms / 1000
    duration_s = (end_ms - start_ms) / 1000

    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{start_s:.3f}",
        "-i",
        video_path,
        "-t",
        f"{duration_s:.3f}",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        output_path,
    ]

    try:
        subprocess.run(cmd, capture_output=True, timeout=120, check=True)
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        log(f"  ffmpeg failed: {e}")
        return False


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    log("Finding transcribed videos with high-interest segments...")
    cur.execute("""
        SELECT
            a.id AS asset_id,
            a.filename,
            a.original_path,
            a.title,
            a.source_slug,
            vt.start_ms,
            vt.end_ms,
            vt.text,
            vt.confidence
        FROM video_transcript vt
        JOIN asset a ON a.id = vt.asset_id
        ORDER BY a.id, vt.start_ms
    """)

    rows = cur.fetchall()
    log(f"Loaded {len(rows)} transcript segments")

    by_asset = {}
    for row in rows:
        aid = str(row["asset_id"])
        if aid not in by_asset:
            by_asset[aid] = {
                "asset_id": aid,
                "filename": row["filename"],
                "path": row["original_path"],
                "title": row["title"] or row["filename"],
                "source": row["source_slug"] or "UNKNOWN",
                "segments": [],
            }

        score = score_segment(row["text"], row["filename"])
        if score > 0:
            by_asset[aid]["segments"].append(
                {
                    "start_ms": row["start_ms"],
                    "end_ms": row["end_ms"],
                    "text": row["text"],
                    "score": score,
                }
            )

    all_clips = []
    for aid, video in by_asset.items():
        if not video["segments"]:
            continue

        clips = merge_segments(video["segments"])
        for clip in clips:
            clip["asset_id"] = aid
            clip["filename"] = video["filename"]
            clip["video_path"] = video["path"]
            clip["title"] = video["title"]
            clip["source"] = video["source"]
            clip["duration_s"] = round((clip["end_ms"] - clip["start_ms"]) / 1000, 1)
            all_clips.append(clip)

    all_clips.sort(key=lambda x: x["score"], reverse=True)
    log(f"Identified {len(all_clips)} potential clips across {len(by_asset)} videos")

    extracted = []
    for i, clip in enumerate(all_clips[:20], 1):
        if not os.path.exists(clip["video_path"]):
            log(f"  [{i}] SKIP (file missing): {clip['filename']}")
            continue

        slug = re.sub(r"[^a-z0-9]+", "-", clip["filename"].lower().rsplit(".", 1)[0])
        out_name = f"{slug}_{clip['start_ms']}_{clip['end_ms']}.mp4"
        out_path = os.path.join(OUTPUT_DIR, out_name)

        log(
            f"  [{i}] Extracting {clip['duration_s']}s from {clip['filename']} (score={clip['score']})"
        )

        if extract_clip(clip["video_path"], clip["start_ms"], clip["end_ms"], out_path):
            clip["clip_path"] = out_path
            clip["clip_filename"] = out_name
            extracted.append(clip)
        else:
            log(f"  [{i}] FAILED extraction")

    meta_path = os.path.join(OUTPUT_DIR, "clips_meta.json")
    safe_clips = [{k: v for k, v in c.items() if k != "video_path"} for c in extracted]
    with open(meta_path, "w") as f:
        json.dump(safe_clips, f, indent=2, default=str)

    log(f"Extracted {len(extracted)} clips, metadata at {meta_path}")

    for i, c in enumerate(extracted[:5], 1):
        log(f"  Top [{i}] score={c['score']} | {c['source']} | {c['title']}")
        log(f"           {c['duration_s']}s | {c['text'][:100]}...")

    cur.close()
    conn.close()
    log("END OF LINE.")


if __name__ == "__main__":
    main()
