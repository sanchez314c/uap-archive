#!/usr/bin/env python3
"""
thumbnail_gen.py — Generate branded thumbnails for UAP Archive content.

Strategy:
  1. For video content: extract key frame via ffmpeg, composite with branding
  2. For document excerpts: generate text-based card with dark theme
  3. Output: 1280x720 (YouTube), 1200x675 (X/social), both formats

Uses Pillow for compositing. No ComfyUI dependency (optional upgrade path).
"""

import json
import os
import textwrap
from datetime import datetime

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("pip install Pillow required")
    raise SystemExit(1)

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "content_output",
    "thumbnails",
)

BG_COLOR = (10, 11, 14)
TEAL = (20, 184, 166)
PURPLE = (139, 92, 246)
WHITE = (255, 255, 255)
DIM = (140, 140, 160)

BRAND = "THE UAP ARCHIVE"

YOUTUBE_SIZE = (1280, 720)
SOCIAL_SIZE = (1200, 675)

SOURCE_COLORS = {
    "CONGRESS": TEAL,
    "DOD": (220, 38, 38),
    "NAVY": (59, 130, 246),
    "DIA": PURPLE,
    "AARO": TEAL,
    "CIA": (220, 38, 38),
    "NASA": (59, 130, 246),
    "UK-MOD": (234, 179, 8),
}


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def get_font(size):
    for path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-Bold.ttf",
    ]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def get_font_regular(size):
    for path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-Regular.ttf",
    ]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_rounded_rect(draw, xy, radius, fill, outline=None):
    x0, y0, x1, y1 = xy
    draw.rectangle([x0 + radius, y0, x1 - radius, y1], fill=fill)
    draw.rectangle([x0, y0 + radius, x1, y1 - radius], fill=fill)
    draw.pieslice([x0, y0, x0 + 2 * radius, y0 + 2 * radius], 180, 270, fill=fill)
    draw.pieslice([x1 - 2 * radius, y0, x1, y0 + 2 * radius], 270, 360, fill=fill)
    draw.pieslice([x0, y1 - 2 * radius, x0 + 2 * radius, y1], 90, 180, fill=fill)
    draw.pieslice([x1 - 2 * radius, y1 - 2 * radius, x1, y1], 0, 90, fill=fill)
    if outline:
        draw.arc([x0, y0, x0 + 2 * radius, y0 + 2 * radius], 180, 270, fill=outline)
        draw.arc([x1 - 2 * radius, y0, x1, y0 + 2 * radius], 270, 360, fill=outline)
        draw.arc([x0, y1 - 2 * radius, x0 + 2 * radius, y1], 90, 180, fill=outline)
        draw.arc([x1 - 2 * radius, y1 - 2 * radius, x1, y1], 0, 90, fill=outline)
        draw.line([x0 + radius, y0, x1 - radius, y0], fill=outline)
        draw.line([x0 + radius, y1, x1 - radius, y1], fill=outline)
        draw.line([x0, y0 + radius, x0, y1 - radius], fill=outline)
        draw.line([x1, y0 + radius, x1, y1 - radius], fill=outline)


def generate_excerpt_thumbnail(excerpt, size, output_path):
    """Generate a dark-themed text card thumbnail for a document excerpt."""
    w, h = size
    img = Image.new("RGB", (w, h), BG_COLOR)
    draw = ImageDraw.Draw(img)

    source = excerpt.get("source", "UNKNOWN")
    source_color = SOURCE_COLORS.get(source, TEAL)

    draw.rectangle([0, 0, w, 4], fill=source_color)

    brand_font = get_font(16)
    draw.text((40, 24), BRAND, fill=DIM, font=brand_font)

    badge_font = get_font(14)
    badge_text = source
    bbox = draw.textbbox((0, 0), badge_text, font=badge_font)
    bw = bbox[2] - bbox[0] + 20
    draw_rounded_rect(draw, (w - bw - 40, 20, w - 40, 44), 4, fill=source_color)
    draw.text((w - bw - 30, 22), badge_text, fill=WHITE, font=badge_font)

    title_font = get_font(32)
    title = excerpt.get("title", "Untitled Document")
    if len(title) > 60:
        title = title[:57] + "..."
    draw.text((40, 70), title, fill=WHITE, font=title_font)

    text = excerpt.get("text", "")
    body_font = get_font_regular(20)
    wrapped = textwrap.fill(text, width=70)
    lines = wrapped.split("\n")[:8]
    y = 130
    for line in lines:
        draw.text((40, y), line, fill=(200, 200, 210), font=body_font)
        y += 28

    entities = excerpt.get("key_entities", [])
    if entities:
        tag_font = get_font(13)
        tx = 40
        ty = h - 80
        for ent in entities[:5]:
            bbox = draw.textbbox((0, 0), ent, font=tag_font)
            tw = bbox[2] - bbox[0] + 16
            if tx + tw > w - 40:
                break
            draw_rounded_rect(
                draw,
                (tx, ty, tx + tw, ty + 26),
                4,
                fill=(30, 32, 40),
                outline=(60, 62, 80),
            )
            draw.text((tx + 8, ty + 4), ent, fill=TEAL, font=tag_font)
            tx += tw + 8

    score_font = get_font(14)
    score_text = f"Score: {excerpt.get('score', 0)}"
    draw.text((40, h - 36), score_text, fill=DIM, font=score_font)

    url_font = get_font_regular(14)
    draw.text((w - 280, h - 36), "uap.jasonpaulmichaels.co", fill=DIM, font=url_font)

    img.save(output_path, quality=95)
    return True


def generate_video_thumbnail(video_path, timestamp_s, title, source, output_path, size):
    """Extract frame from video and composite with branding."""
    import subprocess
    import tempfile

    w, h = size

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                str(timestamp_s),
                "-i",
                video_path,
                "-vframes",
                "1",
                "-s",
                f"{w}x{h}",
                tmp_path,
            ],
            capture_output=True,
            timeout=30,
            check=True,
        )

        frame = Image.open(tmp_path).convert("RGB")
    except Exception:
        frame = Image.new("RGB", (w, h), BG_COLOR)
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    draw.rectangle([0, h - 120, w, h], fill=(10, 11, 14, 200))
    draw.rectangle([0, h - 120, w, h - 116], fill=(*TEAL, 255))

    brand_font = get_font(14)
    draw.text((20, h - 108), BRAND, fill=(*DIM, 255), font=brand_font)

    source_color = SOURCE_COLORS.get(source, TEAL)
    badge_font = get_font(12)
    bbox = draw.textbbox((0, 0), source, font=badge_font)
    bw = bbox[2] - bbox[0] + 16
    draw.rectangle([w - bw - 20, h - 110, w - 20, h - 90], fill=(*source_color, 255))
    draw.text(
        (w - bw - 12, h - 108), source, fill=(255, 255, 255, 255), font=badge_font
    )

    title_font = get_font(24)
    if len(title) > 50:
        title = title[:47] + "..."
    draw.text((20, h - 80), title, fill=(255, 255, 255, 255), font=title_font)

    url_font = get_font_regular(12)
    draw.text((20, h - 40), "uap.jasonpaulmichaels.co", fill=(*DIM, 255), font=url_font)

    frame = frame.convert("RGBA")
    result = Image.alpha_composite(frame, overlay)
    result.convert("RGB").save(output_path, quality=95)
    return True


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    excerpts_path = os.path.join(os.path.dirname(OUTPUT_DIR), "excerpts.json")
    clips_path = os.path.join(os.path.dirname(OUTPUT_DIR), "clips", "clips_meta.json")

    generated = 0

    if os.path.exists(excerpts_path):
        log("Generating thumbnails for document excerpts...")
        with open(excerpts_path) as f:
            excerpts = json.load(f)

        for i, ex in enumerate(excerpts[:15], 1):
            slug = f"excerpt-{ex.get('chunk_id', i)}"

            yt_path = os.path.join(OUTPUT_DIR, f"{slug}-yt.jpg")
            generate_excerpt_thumbnail(ex, YOUTUBE_SIZE, yt_path)

            social_path = os.path.join(OUTPUT_DIR, f"{slug}-social.jpg")
            generate_excerpt_thumbnail(ex, SOCIAL_SIZE, social_path)

            generated += 2
            log(f"  [{i}] {ex.get('title', 'Untitled')[:50]} -> 2 thumbnails")
    else:
        log(f"No excerpts found at {excerpts_path}, run excerpt_gen.py first")

    if os.path.exists(clips_path):
        log("Generating thumbnails for video clips...")
        with open(clips_path) as f:
            clips = json.load(f)

        for i, clip in enumerate(clips[:10], 1):
            video_path = clip.get("video_path")
            if not video_path or not os.path.exists(video_path):
                continue

            slug = clip.get("clip_filename", f"clip-{i}").rsplit(".", 1)[0]
            ts = clip.get("start_ms", 0) / 1000 + 2

            yt_path = os.path.join(OUTPUT_DIR, f"{slug}-yt.jpg")
            generate_video_thumbnail(
                video_path,
                ts,
                clip.get("title", ""),
                clip.get("source", ""),
                yt_path,
                YOUTUBE_SIZE,
            )

            social_path = os.path.join(OUTPUT_DIR, f"{slug}-social.jpg")
            generate_video_thumbnail(
                video_path,
                ts,
                clip.get("title", ""),
                clip.get("source", ""),
                social_path,
                SOCIAL_SIZE,
            )

            generated += 2
            log(f"  [{i}] {clip.get('title', 'Untitled')[:50]} -> 2 thumbnails")
    else:
        log(f"No clips metadata at {clips_path}, run video_clip_gen.py first")

    log(f"Generated {generated} thumbnails total in {OUTPUT_DIR}")
    log("END OF LINE.")


if __name__ == "__main__":
    main()
