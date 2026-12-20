#!/usr/bin/env python3
"""Chunk video transcripts into the chunk table for search indexing."""

import os
import re
from datetime import datetime

import psycopg2

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)
TOKENS_PER_CHUNK = 500
OVERLAP_TOKENS = 50
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def count_tokens_rough(text):
    return max(1, len(text) // 4)


def chunk_text(full_text):
    sents = []
    last = 0
    for m in SENTENCE_SPLIT.finditer(full_text):
        end = m.end()
        sents.append((last, end, full_text[last:end]))
        last = end
    if last < len(full_text):
        sents.append((last, len(full_text), full_text[last:]))

    chunks = []
    current = []
    current_tokens = 0
    current_start = None

    for s_start, s_end, s_text in sents:
        s_tokens = count_tokens_rough(s_text)
        if current_start is None:
            current_start = s_start

        if current_tokens + s_tokens > TOKENS_PER_CHUNK and current:
            _, last_end, _ = current[-1]
            chunks.append(
                {
                    "char_start": current_start,
                    "char_end": last_end,
                    "text": " ".join(c[2] for c in current).strip(),
                }
            )
            ov = []
            ov_tokens = 0
            for c in reversed(current):
                ov.insert(0, c)
                ov_tokens += count_tokens_rough(c[2])
                if ov_tokens >= OVERLAP_TOKENS:
                    break
            current = ov
            current_tokens = ov_tokens
            current_start = current[0][0] if current else s_start

        current.append((s_start, s_end, s_text))
        current_tokens += s_tokens

    if current:
        _, last_end, _ = current[-1]
        chunks.append(
            {
                "char_start": current_start,
                "char_end": last_end,
                "text": " ".join(c[2] for c in current).strip(),
            }
        )

    return chunks


def main():
    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    cur.execute("""
        SELECT DISTINCT vt.asset_id
        FROM video_transcript vt
        WHERE NOT EXISTS (SELECT 1 FROM chunk c WHERE c.asset_id = vt.asset_id)
    """)
    video_ids = [r[0] for r in cur.fetchall()]
    log(f"Found {len(video_ids)} videos with transcripts to chunk")

    total_chunks = 0
    for i, asset_id in enumerate(video_ids, 1):
        cur.execute(
            """
            SELECT text FROM video_transcript
            WHERE asset_id = %s ORDER BY start_ms
        """,
            (asset_id,),
        )
        segments = [r[0] for r in cur.fetchall() if r[0]]
        full_text = " ".join(segments).replace("\x00", "")

        if not full_text.strip():
            continue

        chunks = chunk_text(full_text)
        for ci, ch in enumerate(chunks):
            clean_text = ch["text"].replace("\x00", "")
            if not clean_text.strip():
                continue
            token_count = count_tokens_rough(clean_text)
            cur.execute(
                """INSERT INTO chunk (asset_id, chunk_index, text, char_start, char_end, token_count)
                VALUES (%s, %s, %s, %s, %s, %s)""",
                (
                    asset_id,
                    ci,
                    clean_text,
                    ch["char_start"],
                    ch["char_end"],
                    token_count,
                ),
            )
        conn.commit()
        total_chunks += len(chunks)

        if i % 10 == 0:
            log(f"  [{i}/{len(video_ids)}] chunks={total_chunks}")

    cur.close()
    conn.close()
    log(f"DONE: {len(video_ids)} videos, {total_chunks} chunks created")


if __name__ == "__main__":
    main()
