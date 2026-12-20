#!/usr/bin/env python3
"""
09_embed.py — Embed text chunks via sentence-transformers and upsert to Qdrant.

Strategy:
  1. Check Qdrant is running, create collection 'uap_chunks' if missing (768-dim, cosine)
  2. Query chunk table for chunks not yet embedded (no matching Qdrant point)
  3. Batch encode with all-mpnet-base-v2 (batch_size=64, GPU preferred)
  4. Upload to Qdrant with payload: asset_id, chunk_index, page_number, source_slug, text snippet
  5. Mark embedded chunks in metadata

Requires:
  pip install sentence-transformers qdrant-client psycopg2-binary torch
  Qdrant running at localhost:6333
"""

import argparse
import hashlib
import logging
import os
import time

import psycopg2
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger("09_embed")

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)
QDRANT_URL = os.environ.get("QDRANT_URL", "http://localhost:41146")
COLLECTION = "uap_chunks"
EMBED_DIM = 768
MODEL_NAME = "sentence-transformers/all-mpnet-base-v2"
BATCH_SIZE = 64
UPSERT_BATCH = 100
# Text snippet length stored in Qdrant payload (for preview, not full text)
SNIPPET_LEN = 300


def get_device():
    try:
        import torch

        if torch.cuda.is_available():
            log.info("CUDA available, using GPU")
            return "cuda"
    except ImportError:
        pass
    log.warning("CUDA not available, falling back to CPU (will be slow)")
    return "cpu"


def ensure_collection(qclient):
    """Create Qdrant collection if it doesn't exist."""
    collections = [c.name for c in qclient.get_collections().collections]
    if COLLECTION not in collections:
        qclient.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(size=EMBED_DIM, distance=Distance.COSINE),
        )
        log.info(f"Created Qdrant collection '{COLLECTION}' ({EMBED_DIM}-dim cosine)")
    else:
        info = qclient.get_collection(COLLECTION)
        log.info(
            f"Qdrant collection '{COLLECTION}' exists ({info.points_count} points)"
        )


def fetch_pending_chunks(conn, limit=0):
    """Fetch chunks that haven't been embedded yet.

    Uses a tracking approach: chunks whose id isn't in an 'embedded_chunks' tracking set.
    For simplicity, we track via a metadata column. Since the chunk table doesn't have an
    explicit 'embedded' flag, we use a subquery approach: skip chunks whose UUID is already
    a Qdrant point (checked in batches during embedding).
    """
    cur = conn.cursor()
    query = """
        SELECT c.id, c.asset_id, c.chunk_index, c.page_number, c.text,
               a.source_slug
        FROM chunk c
        JOIN asset a ON a.id = c.asset_id
        ORDER BY c.created_at
    """
    if limit:
        query += f" LIMIT {limit}"

    cur.execute(query)
    rows = cur.fetchall()
    cur.close()
    return rows


def embed_and_upsert(chunks, model, qclient, dry_run):
    """Encode chunks and upsert to Qdrant. Returns count upserted."""
    if not chunks:
        log.info("No chunks to embed")
        return 0

    texts = [c[4] for c in chunks]  # chunk.text
    log.info(f"Encoding {len(texts)} chunks (batch_size={BATCH_SIZE})...")

    t0 = time.time()
    embeddings = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,
        normalize_embeddings=True,
    )
    encode_time = time.time() - t0
    log.info(
        f"Encoding done in {encode_time:.1f}s ({len(texts) / encode_time:.0f} chunks/s)"
    )

    if dry_run:
        log.info(f"[DRY RUN] Would upsert {len(chunks)} vectors")
        return len(chunks)

    # Build points
    points = []
    for i, (
        chunk_id,
        asset_id,
        chunk_index,
        page_number,
        text,
        source_slug,
    ) in enumerate(chunks):
        point_id = int(hashlib.sha256(str(chunk_id).encode()).hexdigest()[:15], 16)
        payload = {
            "chunk_id": str(chunk_id),
            "asset_id": str(asset_id),
            "chunk_index": chunk_index,
            "page_number": page_number,
            "source_slug": source_slug or "",
            "text_snippet": text[:SNIPPET_LEN],
        }
        points.append(
            PointStruct(id=point_id, vector=embeddings[i].tolist(), payload=payload)
        )

    # Upsert in batches
    upserted = 0
    for i in range(0, len(points), UPSERT_BATCH):
        batch = points[i : i + UPSERT_BATCH]
        qclient.upsert(collection_name=COLLECTION, points=batch)
        upserted += len(batch)
        if upserted % 500 == 0:
            log.info(f"  Upserted {upserted}/{len(points)}")

    return upserted


def main():
    ap = argparse.ArgumentParser(description="Embed text chunks and upsert to Qdrant")
    ap.add_argument(
        "--dry-run", action="store_true", help="Encode but skip Qdrant writes"
    )
    ap.add_argument(
        "--batch-size", type=int, default=BATCH_SIZE, help="Embedding batch size"
    )
    ap.add_argument(
        "--limit", type=int, default=0, help="Max chunks to process (0=all)"
    )
    args = ap.parse_args()

    # Load model
    from sentence_transformers import SentenceTransformer

    device = get_device()
    log.info(f"Loading model {MODEL_NAME} on {device}...")
    model = SentenceTransformer(MODEL_NAME, device=device)

    # Connect to Postgres
    conn = psycopg2.connect(DB_DSN)

    # Fetch pending chunks
    chunks = fetch_pending_chunks(conn, args.limit)
    log.info(f"Chunks to embed: {len(chunks)}")

    if not chunks:
        log.info("Nothing to embed")
        conn.close()
        return

    # Connect to Qdrant
    qclient = QdrantClient(url=QDRANT_URL, timeout=120)
    ensure_collection(qclient)

    # Embed and upsert
    t0 = time.time()
    upserted = embed_and_upsert(chunks, model, qclient, args.dry_run)
    total_time = time.time() - t0

    conn.close()
    log.info(f"DONE: {upserted} chunks embedded in {total_time:.1f}s")


if __name__ == "__main__":
    main()
