#!/usr/bin/env python3
"""
08_ner_uap.py — Named Entity Recognition over UAP document chunks.

Strategy:
  1. Load spaCy en_core_web_sm + inject a custom EntityRuler for UAP-specific terms
  2. Fetch unprocessed chunks from the chunk table (skip already-seen chunk_ids)
  3. Run NER pipeline in batches
  4. Upsert entities into the entity table (deduplicated by canonical_name + entity_type)
  5. Insert entity_mention rows for every span found

Requires: pip install spacy psycopg2-binary && python -m spacy download en_core_web_sm
"""

import argparse
import os
import sys
import uuid
from datetime import datetime, date

import psycopg2
import psycopg2.extras
import spacy
from spacy.language import Language
from spacy.pipeline import EntityRuler

DB_DSN = os.environ.get(
    "DATABASE_URL",
    "host=localhost dbname=uap_archive user=postgres",
)

# Batch sizes
FETCH_BATCH = 500      # rows fetched from DB at a time
NLP_BATCH = 50         # docs fed to nlp.pipe() at a time
INSERT_BATCH = 200     # rows per executemany call
PROGRESS_EVERY = 100   # log line every N chunks

# spaCy label → entity_type value (must match entity_entity_type_check constraint)
SPACY_LABEL_MAP = {
    "PERSON":   "person",
    "ORG":      "organization",
    "GPE":      "location",
    "LOC":      "location",
    "FAC":      "location",
    "EVENT":    "event",
    # Custom ruler labels
    "UAP_PROGRAM":   "program",
    "UAP_PHENOMENON": "phenomenon",
    "UAP_PERSON":    "person",
    "UAP_PLACE":     "location",
}

# Custom EntityRuler patterns
UAP_PATTERNS = [
    # Programs
    {"label": "UAP_PROGRAM", "pattern": "Project Sign"},
    {"label": "UAP_PROGRAM", "pattern": "Project Grudge"},
    {"label": "UAP_PROGRAM", "pattern": "Project Blue Book"},
    {"label": "UAP_PROGRAM", "pattern": "AAWSAP"},
    {"label": "UAP_PROGRAM", "pattern": "AATIP"},
    {"label": "UAP_PROGRAM", "pattern": "UAPTF"},
    {"label": "UAP_PROGRAM", "pattern": "AOIMSG"},
    {"label": "UAP_PROGRAM", "pattern": "AARO"},
    # Phenomena
    {"label": "UAP_PHENOMENON", "pattern": "UAP"},
    {"label": "UAP_PHENOMENON", "pattern": "UFO"},
    {"label": "UAP_PHENOMENON", "pattern": "USO"},
    {"label": "UAP_PHENOMENON", "pattern": "orb"},
    {"label": "UAP_PHENOMENON", "pattern": "tic-tac"},
    {"label": "UAP_PHENOMENON", "pattern": "tic tac"},
    {"label": "UAP_PHENOMENON", "pattern": "gimbal"},
    {"label": "UAP_PHENOMENON", "pattern": "go-fast"},
    {"label": "UAP_PHENOMENON", "pattern": "go fast"},
    {"label": "UAP_PHENOMENON", "pattern": "transmedium"},
    # Key people
    {"label": "UAP_PERSON", "pattern": "Luis Elizondo"},
    {"label": "UAP_PERSON", "pattern": "David Grusch"},
    {"label": "UAP_PERSON", "pattern": "Sean Kirkpatrick"},
    {"label": "UAP_PERSON", "pattern": "J. Allen Hynek"},
    {"label": "UAP_PERSON", "pattern": "J Allen Hynek"},
    {"label": "UAP_PERSON", "pattern": "Edward Ruppelt"},
    {"label": "UAP_PERSON", "pattern": "Harry Reid"},
    # Key places
    {"label": "UAP_PLACE", "pattern": "Skinwalker Ranch"},
    {"label": "UAP_PLACE", "pattern": "Area 51"},
    {"label": "UAP_PLACE", "pattern": "Wright-Patterson"},
    {"label": "UAP_PLACE", "pattern": "Wright Patterson"},
    {"label": "UAP_PLACE", "pattern": "Nimitz"},
    {"label": "UAP_PLACE", "pattern": "Roosevelt"},
]


def log(msg: str) -> None:
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def build_nlp() -> Language:
    """Load spaCy model and inject UAP EntityRuler before the standard NER."""
    nlp = spacy.load("en_core_web_sm", disable=["textcat"])
    # Insert ruler BEFORE ner so custom patterns take priority
    ruler = nlp.add_pipe("entity_ruler", before="ner", config={"overwrite_ents": True})
    ruler.add_patterns(UAP_PATTERNS)
    log(f"spaCy pipeline: {nlp.pipe_names}")
    return nlp


def fetch_already_processed(conn) -> set:
    """Return set of chunk_ids that already have entity_mention rows."""
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT chunk_id FROM entity_mention WHERE chunk_id IS NOT NULL")
    ids = {row[0] for row in cur.fetchall()}
    cur.close()
    return ids


def fetch_chunks(conn, already_done: set, limit: int) -> list[dict]:
    """Fetch all chunks not yet processed, up to limit."""
    cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    q = """
        SELECT id, asset_id, chunk_index, text, page_number, token_count
        FROM chunk
        ORDER BY asset_id, chunk_index
    """
    if limit:
        q += f" LIMIT {limit}"
    cur.execute(q)
    rows = []
    for row in cur.fetchall():
        if row["id"] not in already_done:
            rows.append(dict(row))
    cur.close()
    log(f"Fetched {len(rows)} unprocessed chunks from DB")
    return rows


def normalize(text: str) -> str:
    return text.lower().strip()


def upsert_entity(conn, name: str, entity_type: str, entity_cache: dict) -> uuid.UUID:
    """Insert or return cached entity UUID. Deduplicates on (canonical_name, entity_type)."""
    key = (normalize(name), entity_type)
    if key in entity_cache:
        return entity_cache[key]

    cur = conn.cursor()
    # Try insert, ignore conflict on unique index (canonical_name, entity_type)
    cur.execute(
        """
        INSERT INTO entity (name, canonical_name, entity_type)
        VALUES (%s, %s, %s)
        ON CONFLICT (canonical_name, entity_type) DO NOTHING
        RETURNING id
        """,
        (name, normalize(name), entity_type),
    )
    row = cur.fetchone()
    if row:
        eid = row[0]
    else:
        # Already existed — fetch it
        cur.execute(
            "SELECT id FROM entity WHERE canonical_name = %s AND entity_type = %s",
            (normalize(name), entity_type),
        )
        eid = cur.fetchone()[0]
    cur.close()
    entity_cache[key] = eid
    return eid


def process_chunks(conn, nlp: Language, chunks: list[dict], entity_cache: dict) -> tuple[int, int]:
    """
    Run NER on chunks, upsert entities, batch-insert mentions.
    Returns (mention_count, chunks_processed).
    """
    total_mentions = 0
    processed = 0

    # Work in NLP_BATCH-sized windows
    for batch_start in range(0, len(chunks), NLP_BATCH):
        batch = chunks[batch_start : batch_start + NLP_BATCH]
        texts = [ch["text"] for ch in batch]

        docs = list(nlp.pipe(texts, batch_size=NLP_BATCH))

        mention_rows = []

        for chunk_meta, doc in zip(batch, docs):
            chunk_id = chunk_meta["id"]
            asset_id = chunk_meta["asset_id"]
            page_number = chunk_meta["page_number"]

            for ent in doc.ents:
                raw_label = ent.label_
                entity_type = SPACY_LABEL_MAP.get(raw_label)
                if entity_type is None:
                    # Skip labels we don't map (DATE, CARDINAL, MONEY, etc.)
                    continue

                eid = upsert_entity(conn, ent.text, entity_type, entity_cache)

                mention_rows.append((
                    eid,             # entity_id
                    asset_id,        # asset_id
                    chunk_id,        # chunk_id
                    page_number,     # page_number
                    ent.start_char,  # char_start
                    ent.end_char,    # char_end
                    1.0,             # confidence
                ))

        if mention_rows:
            cur = conn.cursor()
            psycopg2.extras.execute_values(
                cur,
                """
                INSERT INTO entity_mention
                    (entity_id, asset_id, chunk_id, page_number, char_start, char_end, confidence)
                VALUES %s
                """,
                mention_rows,
                page_size=INSERT_BATCH,
            )
            cur.close()
            total_mentions += len(mention_rows)

        conn.commit()
        processed += len(batch)

        if processed % PROGRESS_EVERY == 0 or processed == len(chunks):
            log(
                f"  Progress: {processed}/{len(chunks)} chunks | "
                f"mentions={total_mentions} | entities_cached={len(entity_cache)}"
            )

    return total_mentions, processed


def main() -> None:
    ap = argparse.ArgumentParser(description="Run NER over UAP document chunks")
    ap.add_argument("--limit", type=int, default=0, help="Max chunks to process (0=all)")
    args = ap.parse_args()

    log("ANALYZING... Connecting to database")
    try:
        conn = psycopg2.connect(DB_DSN)
    except Exception as exc:
        log(f"CORRUPTION DETECTED: DB connection failed — {exc}")
        sys.exit(1)

    log("ABSORBING... Loading spaCy model")
    try:
        nlp = build_nlp()
    except OSError:
        log("CORRUPTION DETECTED: spaCy model 'en_core_web_sm' not found")
        log("Run: python -m spacy download en_core_web_sm")
        conn.close()
        sys.exit(1)

    log("ANALYZING... Checking already-processed chunks")
    already_done = fetch_already_processed(conn)
    log(f"  Skipping {len(already_done)} chunks already in entity_mention")

    chunks = fetch_chunks(conn, already_done, args.limit)
    if not chunks:
        log("Nothing to process — END OF LINE.")
        conn.close()
        return

    # Pre-warm entity cache from existing entities
    log("ABSORBING... Pre-warming entity cache")
    entity_cache: dict = {}
    cur = conn.cursor()
    cur.execute("SELECT id, canonical_name, entity_type FROM entity")
    for row in cur.fetchall():
        entity_cache[(row[1], row[2])] = row[0]
    cur.close()
    log(f"  {len(entity_cache)} existing entities loaded into cache")

    log(f"OPTIMIZING... Running NER on {len(chunks)} chunks")
    mention_count, processed = process_chunks(conn, nlp, chunks, entity_cache)

    log(
        f"PROTOCOL COMPLETE — chunks={processed} | "
        f"mentions={mention_count} | "
        f"unique_entities={len(entity_cache)}"
    )
    log("END OF LINE.")
    conn.close()


if __name__ == "__main__":
    main()
