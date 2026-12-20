#!/usr/bin/env python3
"""
queue_manager.py — Content queue for UAP Archive social posting pipeline.

SQLite-based queue with status tracking, scheduling, and platform targeting.
Reads from social_formatter output, manages posting state.

Usage:
  python queue_manager.py load         — Load formatted posts into queue
  python queue_manager.py list         — Show pending queue
  python queue_manager.py next [N]     — Get next N posts ready to publish
  python queue_manager.py done <id>    — Mark post as published
  python queue_manager.py stats        — Queue statistics
"""

import json
import os
import sqlite3
import sys
from datetime import datetime

QUEUE_DB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "content_output",
    "content_queue.db",
)
SOCIAL_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "content_output",
    "social",
)
THUMB_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "content_output",
    "thumbnails",
)


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def init_db(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS content_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT NOT NULL,
            post_type TEXT NOT NULL,
            source_type TEXT,
            content TEXT NOT NULL,
            thread_json TEXT,
            thumbnail_path TEXT,
            clip_path TEXT,
            source_agency TEXT,
            score REAL,
            status TEXT NOT NULL DEFAULT 'pending',
            scheduled_at TEXT,
            published_at TEXT,
            publish_url TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            metadata TEXT
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_queue_status ON content_queue(status)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_queue_platform ON content_queue(platform, status)
    """)
    conn.commit()


def cmd_load(conn):
    """Load formatted social posts into the queue."""
    posts_path = os.path.join(SOCIAL_DIR, "x_posts.json")
    if not os.path.exists(posts_path):
        log(f"No posts file at {posts_path}, run social_formatter.py first")
        return

    with open(posts_path) as f:
        posts = json.load(f)

    existing = conn.execute("SELECT count(*) FROM content_queue").fetchone()[0]
    if existing > 0:
        log(f"Queue has {existing} existing items. Adding new posts only...")

    loaded = 0
    for post in posts:
        content = post.get("text", "")
        if not content and post.get("type") == "x_thread":
            content = post.get("posts", [""])[0]

        dupe = conn.execute(
            "SELECT id FROM content_queue WHERE content = ? AND platform = ?",
            (content, "x"),
        ).fetchone()
        if dupe:
            continue

        thumb = post.get("thumbnail")
        thumb_path = None
        if thumb:
            candidate = os.path.join(THUMB_DIR, thumb)
            if os.path.exists(candidate):
                thumb_path = candidate

        thread_json = None
        if post.get("type") == "x_thread":
            thread_json = json.dumps(post.get("posts", []))

        conn.execute(
            """
            INSERT INTO content_queue (platform, post_type, source_type, content,
                thread_json, thumbnail_path, source_agency, score, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                "x",
                post.get("type", "x_post"),
                post.get("source_type"),
                content,
                thread_json,
                thumb_path,
                post.get("source"),
                post.get("score"),
                json.dumps(
                    {
                        k: v
                        for k, v in post.items()
                        if k not in ("text", "posts", "thumbnail")
                    }
                ),
            ),
        )
        loaded += 1

    conn.commit()

    yt_path = os.path.join(SOCIAL_DIR, "youtube_meta.json")
    yt_loaded = 0
    if os.path.exists(yt_path):
        with open(yt_path) as f:
            yt_items = json.load(f)
        for item in yt_items:
            content = item.get("title", "")
            dupe = conn.execute(
                "SELECT id FROM content_queue WHERE content = ? AND platform = ?",
                (content, "youtube"),
            ).fetchone()
            if dupe:
                continue

            conn.execute(
                """
                INSERT INTO content_queue (platform, post_type, source_type, content,
                    source_agency, score, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    "youtube",
                    "video",
                    "video_clip",
                    content,
                    item.get("source"),
                    item.get("score"),
                    json.dumps(item),
                ),
            )
            yt_loaded += 1
        conn.commit()

    log(f"Loaded {loaded} X posts + {yt_loaded} YouTube items into queue")


def cmd_list(conn):
    """Show pending items."""
    rows = conn.execute("""
        SELECT id, platform, post_type, source_agency, score,
               substr(content, 1, 60) as preview, status, created_at
        FROM content_queue
        WHERE status = 'pending'
        ORDER BY score DESC
        LIMIT 20
    """).fetchall()

    if not rows:
        log("Queue empty")
        return

    log(f"Pending items ({len(rows)} shown):")
    for r in rows:
        log(f"  #{r[0]} [{r[1]}] {r[2]} | {r[3]} | score={r[4]} | {r[5]}...")


def cmd_next(conn, n=1):
    """Get next N posts ready to publish."""
    rows = conn.execute(
        """
        SELECT id, platform, post_type, content, thread_json,
               thumbnail_path, clip_path
        FROM content_queue
        WHERE status = 'pending'
        ORDER BY score DESC
        LIMIT ?
    """,
        (n,),
    ).fetchall()

    if not rows:
        log("Nothing in queue")
        return []

    result = []
    for r in rows:
        item = {
            "id": r[0],
            "platform": r[1],
            "post_type": r[2],
            "content": r[3],
            "thread": json.loads(r[4]) if r[4] else None,
            "thumbnail": r[5],
            "clip": r[6],
        }
        result.append(item)
        conn.execute(
            "UPDATE content_queue SET status = 'ready' WHERE id = ?",
            (r[0],),
        )

    conn.commit()

    for item in result:
        log(f"  #{item['id']} [{item['platform']}] {item['content'][:80]}...")

    return result


def cmd_done(conn, item_id, url=None):
    """Mark item as published."""
    conn.execute(
        """
        UPDATE content_queue
        SET status = 'published', published_at = datetime('now'), publish_url = ?
        WHERE id = ?
    """,
        (url, item_id),
    )
    conn.commit()
    log(f"Marked #{item_id} as published")


def cmd_stats(conn):
    """Show queue statistics."""
    rows = conn.execute("""
        SELECT platform, status, count(*) as cnt
        FROM content_queue
        GROUP BY platform, status
        ORDER BY platform, status
    """).fetchall()

    if not rows:
        log("Queue empty")
        return

    log("Queue statistics:")
    for platform, status, count in rows:
        log(f"  {platform:10s} {status:12s} {count:5d}")

    total = conn.execute("SELECT count(*) FROM content_queue").fetchone()[0]
    log(f"  Total: {total}")


def main():
    os.makedirs(os.path.dirname(QUEUE_DB), exist_ok=True)
    conn = sqlite3.connect(QUEUE_DB)
    init_db(conn)

    if len(sys.argv) < 2:
        print(__doc__)
        return

    cmd = sys.argv[1]

    if cmd == "load":
        cmd_load(conn)
    elif cmd == "list":
        cmd_list(conn)
    elif cmd == "next":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 1
        cmd_next(conn, n)
    elif cmd == "done":
        if len(sys.argv) < 3:
            log("Usage: queue_manager.py done <id> [url]")
            return
        url = sys.argv[3] if len(sys.argv) > 3 else None
        cmd_done(conn, int(sys.argv[2]), url)
    elif cmd == "stats":
        cmd_stats(conn)
    else:
        print(f"Unknown command: {cmd}")
        print(__doc__)

    conn.close()


if __name__ == "__main__":
    main()
