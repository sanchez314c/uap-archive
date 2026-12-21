#!/usr/bin/env python3
"""Chunk markdown/text/html assets that have no chunks yet.

Reads the file directly (no OCR needed), splits into ~500-token chunks,
inserts into chunk table, then embeds into Qdrant.
"""

import os
import re
import uuid
from datetime import datetime

import psycopg2
from psycopg2.extras import execute_values

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres password=1234"
)
QDRANT_URL = os.environ.get("QDRANT_URL", "http://localhost:41146")
TOKENS_PER_CHUNK = 500
OVERLAP_TOKENS = 50
BATCH_SIZE = 100
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def count_tokens_rough(text):
    return max(1, len(text) // 4)


def split_into_chunks(text):
    sents = []
    last = 0
    for m in SENTENCE_SPLIT.finditer(text):
        end = m.end()
        sents.append((last, end, text[last:end]))
        last = end
    if last < len(text):
        sents.append((last, len(text), text[last:]))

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
                ct = count_tokens_rough(c[2])
                if ov_tokens + ct > OVERLAP_TOKENS:
                    break
                ov.insert(0, c)
                ov_tokens += ct
            current = ov
            current_tokens = ov_tokens
            current_start = ov[0][0] if ov else s_start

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


def read_file_text(path):
    for enc in ("utf-8", "latin-1", "cp1252"):
        try:
            with open(path, "r", encoding=enc) as f:
                text = f.read()
            return text.replace("\x00", "")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
    return None


def main():
    conn = psycopg2.connect(DB_DSN)
    conn.autocommit = False
    cur = conn.cursor()

    cur.execute("""
        SELECT a.id, a.original_path, a.canonical_path, a.asset_type, a.title
        FROM asset a
        WHERE a.asset_type IN ('markdown', 'text', 'html')
          AND NOT EXISTS (SELECT 1 FROM chunk c WHERE c.asset_id = a.id)
        ORDER BY a.asset_type, a.title
    """)
    assets = cur.fetchall()
    log(f"Found {len(assets)} text assets needing chunks")

    total_chunks = 0
    processed = 0
    failed = 0

    for asset_id, orig_path, canon_path, asset_type, title in assets:
        path = canon_path or orig_path
        if not path or not os.path.isfile(path):
            failed += 1
            continue

        text = read_file_text(path)
        if not text or len(text.strip()) < 20:
            failed += 1
            continue

        chunks = split_into_chunks(text)
        if not chunks:
            failed += 1
            continue

        rows = []
        for i, chunk in enumerate(chunks):
            rows.append(
                (
                    str(uuid.uuid4()),
                    str(asset_id),
                    i,
                    chunk["text"],
                    None,
                    chunk["char_start"],
                    chunk["char_end"],
                    count_tokens_rough(chunk["text"]),
                )
            )

        execute_values(
            cur,
            """INSERT INTO chunk (id, asset_id, chunk_index, text, page_number, char_start, char_end, token_count)
               VALUES %s""",
            rows,
            template="(%s::uuid, %s::uuid, %s, %s, %s, %s, %s, %s)",
        )
        conn.commit()

        total_chunks += len(chunks)
        processed += 1
        if processed % 200 == 0:
            log(f"  {processed}/{len(assets)} assets, {total_chunks} chunks so far")

    conn.commit()
    cur.close()
    conn.close()

    log(
        f"DONE: {processed} assets chunked, {total_chunks} chunks created, {failed} skipped"
    )

    if total_chunks > 0:
        log("Starting Qdrant embedding...")
        embed_new_chunks()


def embed_new_chunks():
    """Embed chunks that exist in DB but not in Qdrant."""
    try:
        from qdrant_client import QdrantClient
        from qdrant_client.models import PointStruct
        from sentence_transformers import SentenceTransformer
    except ImportError as e:
        log(f"Cannot embed: {e}")
        return

    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    cur.execute("""
        SELECT c.id, c.asset_id, c.text, c.page_number, c.chunk_index,
               a.title, a.source_slug
        FROM chunk c
        JOIN asset a ON a.id = c.asset_id
        WHERE a.asset_type IN ('markdown', 'text', 'html')
        ORDER BY a.id, c.chunk_index
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()

    if not rows:
        log("No chunks to embed")
        return

    log(f"Embedding {len(rows)} chunks into Qdrant...")
    model = SentenceTransformer("sentence-transformers/all-mpnet-base-v2")
    client = QdrantClient(url=QDRANT_URL, timeout=30)

    batch = []
    for i, (
        chunk_id,
        asset_id,
        text,
        page_num,
        chunk_idx,
        title,
        source_slug,
    ) in enumerate(rows):
        batch.append(
            {
                "id": str(chunk_id),
                "asset_id": str(asset_id),
                "text": text[:2000],
                "page_number": page_num,
                "chunk_index": chunk_idx,
                "title": title or "",
                "source_slug": source_slug or "",
            }
        )

        if len(batch) >= BATCH_SIZE or i == len(rows) - 1:
            texts = [b["text"] for b in batch]
            vectors = model.encode(
                texts, normalize_embeddings=True, show_progress_bar=False
            )

            points = []
            for b, vec in zip(batch, vectors):
                points.append(
                    PointStruct(
                        id=b["id"],
                        vector=vec.tolist(),
                        payload={
                            "chunk_id": b["id"],
                            "asset_id": b["asset_id"],
                            "text_snippet": b["text"][:300],
                            "page_number": b["page_number"],
                            "source_slug": b["source_slug"],
                            "title": b["title"],
                        },
                    )
                )

            client.upsert(collection_name="uap_chunks", points=points)

            if (i + 1) % 1000 == 0 or i == len(rows) - 1:
                log(f"  Embedded {i + 1}/{len(rows)}")
            batch = []

    log(f"Embedding complete: {len(rows)} vectors in Qdrant")


if __name__ == "__main__":
    main()
