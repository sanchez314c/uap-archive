#!/usr/bin/env python3
"""
05_video_transcribe.py — Transcribe video audio via OpenAI Whisper.

For each video in the asset table:
  1. Extract audio to WAV (mono 16kHz) via ffmpeg
  2. Run Whisper large-v3 transcription
  3. Parse segments (start, end, text) into video_transcript table
  4. Save VTT subtitle file alongside the video

TODO: pip install openai-whisper
      Requires CUDA GPU for reasonable speed on large-v3.
      CPU fallback works but will be very slow.

Requires: ffmpeg, pip install openai-whisper torch psycopg2-binary
"""

import argparse
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import psycopg2

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)
WHISPER_MODEL = "large-v3"


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def extract_audio(video_path, audio_path):
    """Extract mono 16kHz WAV from video."""
    cmd = [
        "ffmpeg",
        "-i",
        str(video_path),
        "-ac",
        "1",
        "-ar",
        "16000",
        "-y",
        str(audio_path),
    ]
    try:
        subprocess.run(cmd, capture_output=True, check=True, timeout=300)
        return True
    except Exception as e:
        log(f"  audio extraction failed: {e}")
        return False


def transcribe_audio(model, audio_path):
    """Run Whisper transcription. Returns segments list."""
    result = model.transcribe(
        str(audio_path),
        language=None,  # auto-detect
        verbose=False,
    )
    return result.get("segments", []), result.get("language", "unknown")


def segments_to_vtt(segments):
    """Convert Whisper segments to WebVTT format."""
    lines = ["WEBVTT", ""]
    for i, seg in enumerate(segments, 1):
        start = format_vtt_time(seg["start"])
        end = format_vtt_time(seg["end"])
        text = seg["text"].strip()
        lines.append(str(i))
        lines.append(f"{start} --> {end}")
        lines.append(text)
        lines.append("")
    return "\n".join(lines)


def format_vtt_time(seconds):
    """Format seconds as HH:MM:SS.mmm."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def save_transcripts(conn, asset_id, segments):
    """Insert transcript segments into video_transcript table."""
    cur = conn.cursor()
    for seg in segments:
        start_ms = int(seg["start"] * 1000)
        end_ms = int(seg["end"] * 1000)
        text = seg["text"].strip()
        confidence = seg.get("avg_logprob")  # Whisper's confidence proxy

        cur.execute(
            """
            INSERT INTO video_transcript (asset_id, start_ms, end_ms, text, confidence)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (asset_id, start_ms, end_ms, text, confidence),
        )
    conn.commit()
    cur.close()


def main():
    ap = argparse.ArgumentParser(description="Transcribe video assets via Whisper")
    ap.add_argument("--model", default=WHISPER_MODEL, help="Whisper model size")
    ap.add_argument(
        "--limit", type=int, default=0, help="Max videos to process (0=all)"
    )
    ap.add_argument(
        "--force", action="store_true", help="Re-transcribe even if segments exist"
    )
    args = ap.parse_args()

    # Check whisper availability
    try:
        import whisper
    except ImportError:
        log("ERROR: openai-whisper not installed. Run: pip install openai-whisper")
        sys.exit(1)

    log(f"Loading Whisper model '{args.model}'...")
    model = whisper.load_model(args.model)
    log("Model loaded")

    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    # Find videos, optionally skip those already transcribed
    if args.force:
        query = """
            SELECT id, original_path, filename, duration_seconds
            FROM asset WHERE asset_type = 'video'
            ORDER BY duration_seconds ASC NULLS LAST
        """
    else:
        query = """
            SELECT a.id, a.original_path, a.filename, a.duration_seconds
            FROM asset a
            WHERE a.asset_type = 'video'
              AND NOT EXISTS (SELECT 1 FROM video_transcript vt WHERE vt.asset_id = a.id)
            ORDER BY a.duration_seconds ASC NULLS LAST
        """
    if args.limit:
        query += f" LIMIT {args.limit}"

    cur.execute(query)
    rows = cur.fetchall()
    cur.close()

    log(f"Found {len(rows)} videos to transcribe")
    if not rows:
        log("Nothing to transcribe")
        conn.close()
        return

    total_duration = 0
    total_words = 0
    ok = fail = 0

    for i, (asset_id, video_path, filename, duration_s) in enumerate(rows, 1):
        if not os.path.exists(video_path):
            log(f"  [{i}/{len(rows)}] MISSING: {filename}")
            fail += 1
            continue

        log(f"  [{i}/{len(rows)}] Transcribing: {filename} ({duration_s or '?'}s)")

        # Extract audio to temp WAV
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            audio_path = tmp.name

        try:
            t0 = time.time()
            if not extract_audio(video_path, audio_path):
                fail += 1
                continue

            # Transcribe
            segments, lang = transcribe_audio(model, audio_path)
            elapsed = time.time() - t0

            if not segments:
                log(f"    No speech detected (lang={lang})")
                ok += 1
                continue

            # Save to database
            if args.force:
                # Clear existing transcripts
                dcur = conn.cursor()
                dcur.execute(
                    "DELETE FROM video_transcript WHERE asset_id = %s", (asset_id,)
                )
                conn.commit()
                dcur.close()

            save_transcripts(conn, asset_id, segments)

            # Save VTT file
            vtt_path = Path(video_path).with_suffix(".vtt")
            vtt_content = segments_to_vtt(segments)
            vtt_path.write_text(vtt_content, encoding="utf-8")

            word_count = sum(len(s["text"].split()) for s in segments)
            total_words += word_count
            total_duration += duration_s or 0
            ok += 1

            log(
                f"    {len(segments)} segments, {word_count} words, lang={lang}, {elapsed:.1f}s"
            )

        finally:
            if os.path.exists(audio_path):
                os.unlink(audio_path)

    hours = total_duration // 3600
    mins = (total_duration % 3600) // 60
    log(f"DONE transcribed={ok} failed={fail}")
    log(f"  Total video duration: {hours}h {mins}m")
    log(f"  Total words transcribed: {total_words}")
    conn.close()


if __name__ == "__main__":
    main()
