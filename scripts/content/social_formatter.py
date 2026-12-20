#!/usr/bin/env python3
"""
social_formatter.py — Format UAP Archive content for social media posting.

Takes excerpts/clips from the content pipeline and generates platform-specific posts:
  - X (Twitter): 280-char post with hashtags + URL, thread format for complex docs
  - YouTube: title, description template, tags, chapter timestamps
"""

import json
import os
import textwrap
from datetime import datetime

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "content_output",
    "social",
)

BASE_URL = "https://uap.jasonpaulmichaels.co"

HASHTAGS_BY_SOURCE = {
    "CONGRESS": "#UAP #Congress #Disclosure #Oversight",
    "DOD": "#UAP #Pentagon #DOD #Military",
    "NAVY": "#UAP #Navy #Military #USNavy",
    "DIA": "#UAP #DIA #Intelligence #Classified",
    "AARO": "#UAP #AARO #Pentagon #Investigation",
    "CIA": "#UAP #CIA #FOIA #Declassified",
    "FBI": "#UAP #FBI #Investigation",
    "NASA": "#UAP #NASA #Space #Science",
    "FAA": "#UAP #FAA #Aviation #Airspace",
    "GEIPAN": "#UAP #GEIPAN #France #International",
    "UK-MOD": "#UAP #UKMOD #Britain #International",
    "ARXIV": "#UAP #Science #Research #Physics",
}

DEFAULT_HASHTAGS = "#UAP #UFO #Disclosure #TheUAPArchive"


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def format_x_post(excerpt):
    """Format a single X post from an excerpt. Max 280 chars."""
    source = excerpt.get("source", "UNKNOWN")
    title = excerpt.get("title", "Untitled")
    text = excerpt.get("text", "")
    entities = excerpt.get("key_entities", [])

    entity_str = ""
    if entities:
        top_entities = entities[:3]
        entity_str = f"Mentions: {', '.join(top_entities)}\n"

    hashtags = HASHTAGS_BY_SOURCE.get(source, DEFAULT_HASHTAGS)
    url = f"{BASE_URL}/search?q={'+'.join(title.split()[:4])}"

    header = f"[{source}] {title}"
    if len(header) > 80:
        header = header[:77] + "..."

    body = text[:120] + "..." if len(text) > 120 else text

    post = f"{header}\n\n{body}\n\n{entity_str}{url}\n\n{hashtags}"

    if len(post) > 280:
        available = 280 - len(f"{header}\n\n\n\n{url}\n\n{hashtags}")
        if entity_str:
            available -= len(entity_str)
        body = text[: max(50, available - 3)] + "..."
        post = f"{header}\n\n{body}\n\n{entity_str}{url}\n\n{hashtags}"

    return post


def format_x_thread(excerpt):
    """Format a multi-post X thread for complex documents."""
    source = excerpt.get("source", "UNKNOWN")
    title = excerpt.get("title", "Untitled")
    text = excerpt.get("text", "")
    entities = excerpt.get("key_entities", [])
    score = excerpt.get("score", 0)

    thread = []

    thread.append(
        f"[{source}] {title}\n\n"
        f"This document scored {score} in our entity analysis. "
        f"Here's what we found. (thread)\n\n"
        f"{DEFAULT_HASHTAGS}"
    )

    chunks = textwrap.wrap(text, width=250)
    for i, chunk in enumerate(chunks[:4], 2):
        thread.append(f"{i}/ {chunk}")

    if entities:
        entity_list = ", ".join(entities[:8])
        thread.append(f"Key entities mentioned: {entity_list}")

    thread.append(
        f"Read the full document and explore related files at "
        f"{BASE_URL}\n\n"
        f"The UAP Archive: the largest open-source collection of "
        f"declassified UAP documents, sightings, and video evidence."
    )

    return thread


def format_youtube_meta(clip):
    """Generate YouTube title, description, and tags for a video clip."""
    title = clip.get("title", "Untitled")
    source = clip.get("source", "UNKNOWN")
    text = clip.get("text", "")
    duration_s = clip.get("duration_s", 0)

    yt_title = f"{title} [{source}] | The UAP Archive"
    if len(yt_title) > 100:
        yt_title = f"{title[:70]}... | The UAP Archive"

    description = (
        f"From the UAP Archive: {title}\n"
        f"Source: {source}\n"
        f"Duration: {duration_s}s\n\n"
        f"Transcript excerpt:\n{text[:500]}\n\n"
        f"Explore the full archive at {BASE_URL}\n\n"
        f"The UAP Archive is the largest open-source collection of "
        f"declassified government documents, congressional testimony, "
        f"military reports, and video evidence related to "
        f"Unidentified Anomalous Phenomena.\n\n"
        f"#UAP #UFO #Disclosure #Government #Declassified"
    )

    tags = [
        "UAP",
        "UFO",
        "disclosure",
        source,
        "declassified",
        "government",
        "military",
        "unidentified",
        "anomalous",
        "phenomena",
        "UAP Archive",
    ]

    return {
        "title": yt_title,
        "description": description,
        "tags": tags,
    }


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    excerpts_path = os.path.join(os.path.dirname(OUTPUT_DIR), "excerpts.json")
    clips_path = os.path.join(os.path.dirname(OUTPUT_DIR), "clips", "clips_meta.json")

    all_posts = []

    if os.path.exists(excerpts_path):
        log("Formatting social posts from excerpts...")
        with open(excerpts_path) as f:
            excerpts = json.load(f)

        for i, ex in enumerate(excerpts[:20], 1):
            post = format_x_post(ex)
            all_posts.append(
                {
                    "type": "x_post",
                    "source_type": "excerpt",
                    "chunk_id": ex.get("chunk_id"),
                    "source": ex.get("source"),
                    "score": ex.get("score"),
                    "text": post,
                    "thumbnail": f"excerpt-{ex.get('chunk_id', i)}-social.jpg",
                }
            )

            if ex.get("score", 0) >= 15:
                thread = format_x_thread(ex)
                all_posts.append(
                    {
                        "type": "x_thread",
                        "source_type": "excerpt",
                        "chunk_id": ex.get("chunk_id"),
                        "source": ex.get("source"),
                        "score": ex.get("score"),
                        "posts": thread,
                    }
                )

        log(
            f"  Generated {len([p for p in all_posts if p['type'] == 'x_post'])} X posts"
        )
        log(
            f"  Generated {len([p for p in all_posts if p['type'] == 'x_thread'])} X threads"
        )
    else:
        log(f"No excerpts at {excerpts_path}")

    yt_meta = []
    if os.path.exists(clips_path):
        log("Formatting YouTube metadata from clips...")
        with open(clips_path) as f:
            clips = json.load(f)

        for clip in clips[:10]:
            meta = format_youtube_meta(clip)
            meta["clip_filename"] = clip.get("clip_filename")
            meta["source"] = clip.get("source")
            meta["score"] = clip.get("score")
            yt_meta.append(meta)

            post = format_x_post(
                {
                    "source": clip.get("source"),
                    "title": clip.get("title"),
                    "text": clip.get("text", "")[:200],
                    "key_entities": [],
                }
            )
            all_posts.append(
                {
                    "type": "x_post",
                    "source_type": "video_clip",
                    "text": post,
                    "clip_filename": clip.get("clip_filename"),
                }
            )

        log(f"  Generated {len(yt_meta)} YouTube metadata entries")
    else:
        log(f"No clips at {clips_path}")

    posts_path = os.path.join(OUTPUT_DIR, "x_posts.json")
    with open(posts_path, "w") as f:
        json.dump(all_posts, f, indent=2)
    log(f"Wrote {len(all_posts)} social posts to {posts_path}")

    if yt_meta:
        yt_path = os.path.join(OUTPUT_DIR, "youtube_meta.json")
        with open(yt_path, "w") as f:
            json.dump(yt_meta, f, indent=2)
        log(f"Wrote {len(yt_meta)} YouTube entries to {yt_path}")

    log("END OF LINE.")


if __name__ == "__main__":
    main()
