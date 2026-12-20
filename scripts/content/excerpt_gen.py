#!/usr/bin/env python3
"""
excerpt_gen.py — Find high-interest document excerpts for social content.

Strategy:
  1. Query entity_mention to find chunks with the highest entity density
  2. Rank by: number of entities * diversity of entity types * document source weight
  3. Output top excerpts as JSON for content pipeline
"""

import json
import os
from datetime import datetime

import psycopg2
import psycopg2.extras

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)

SOURCE_WEIGHTS = {
    "CONGRESS": 2.0,
    "DOD": 1.8,
    "NAVY": 1.8,
    "DIA": 1.7,
    "AARO": 1.7,
    "CIA": 1.6,
    "FBI": 1.5,
    "NASA": 1.5,
    "FAA": 1.4,
    "GEIPAN": 1.3,
    "UK-MOD": 1.3,
    "ARXIV": 1.1,
}

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "content_output"
)


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    log("Finding high-entity-density chunks...")
    cur.execute("""
        SELECT
            c.id AS chunk_id,
            c.asset_id,
            c.text,
            c.page_number,
            a.title AS asset_title,
            a.source_slug,
            a.filename,
            count(DISTINCT em.entity_id) AS entity_count,
            count(DISTINCT e.entity_type) AS type_diversity,
            array_agg(DISTINCT e.name ORDER BY e.name) FILTER (WHERE e.entity_type IN ('person', 'program', 'phenomenon')) AS key_entities
        FROM chunk c
        JOIN asset a ON a.id = c.asset_id
        JOIN entity_mention em ON em.chunk_id = c.id
        JOIN entity e ON e.id = em.entity_id
        WHERE length(c.text) > 200
            AND e.entity_type IN ('person', 'organization', 'location', 'program', 'phenomenon')
        GROUP BY c.id, c.asset_id, c.text, c.page_number, a.title, a.source_slug, a.filename
        HAVING count(DISTINCT em.entity_id) >= 3
        ORDER BY count(DISTINCT em.entity_id) * count(DISTINCT e.entity_type) DESC
        LIMIT 100
    """)

    rows = cur.fetchall()
    log(f"Found {len(rows)} high-density chunks")

    excerpts = []
    for row in rows:
        source = row["source_slug"] or "UNKNOWN"
        weight = SOURCE_WEIGHTS.get(source, 1.0)
        score = row["entity_count"] * row["type_diversity"] * weight

        text = row["text"].strip()
        if len(text) > 500:
            sentences = text.split(". ")
            best = ""
            for s in sentences:
                if len(best) + len(s) < 480:
                    best += s + ". "
                elif best:
                    break
            text = best.strip() if best.strip() else text[:480] + "..."

        excerpts.append(
            {
                "chunk_id": str(row["chunk_id"]),
                "asset_id": str(row["asset_id"]),
                "title": row["asset_title"] or row["filename"] or "Untitled",
                "source": source,
                "page": row["page_number"],
                "entity_count": row["entity_count"],
                "type_diversity": row["type_diversity"],
                "key_entities": row["key_entities"] or [],
                "score": round(score, 1),
                "text": text,
            }
        )

    excerpts.sort(key=lambda x: x["score"], reverse=True)

    output_path = os.path.join(OUTPUT_DIR, "excerpts.json")
    with open(output_path, "w") as f:
        json.dump(excerpts, f, indent=2, default=str)

    log(f"Wrote {len(excerpts)} excerpts to {output_path}")

    log("\nTop 10 excerpts:")
    for i, ex in enumerate(excerpts[:10], 1):
        entities = ", ".join(ex["key_entities"][:5]) if ex["key_entities"] else "none"
        log(f"  [{i}] Score: {ex['score']} | {ex['source']} | {ex['title'][:50]}")
        log(f"       Entities: {entities}")
        log(f"       Text: {ex['text'][:120]}...")

    cur.close()
    conn.close()
    log("END OF LINE.")


if __name__ == "__main__":
    main()
