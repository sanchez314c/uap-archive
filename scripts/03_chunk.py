#!/usr/bin/env python3
"""
03_chunk.py — Chunk OCR'd PDFs into citation-preserving text chunks for search.

Strategy:
  1. Query asset table for PDFs where ocr_status='done' and no chunks exist yet
  2. Extract text per page via PyMuPDF (fitz)
  3. Split into ~500-token chunks with 50-token overlap
  4. Preserve page_number, char_start, char_end
  5. Insert into chunk table
  6. tsv column auto-populated by trigger (trg_chunk_tsv)

Requires: pip install pymupdf psycopg2-binary
"""

import argparse
import os
import re
from datetime import datetime

import fitz  # PyMuPDF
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
    """Rough token estimate: ~4 chars per token for English prose."""
    return max(1, len(text) // 4)


def split_into_sentences(text):
    """Split text into sentences with offset tracking."""
    sents = []
    last = 0
    for m in SENTENCE_SPLIT.finditer(text):
        end = m.end()
        sents.append((last, end, text[last:end]))
        last = end
    if last < len(text):
        sents.append((last, len(text), text[last:]))
    return sents


def chunk_page_text(page_text, page_num):
    """Split page text into token-bounded chunks preserving char offsets."""
    sents = split_into_sentences(page_text)
    chunks = []
    current = []
    current_tokens = 0
    current_start_char = None

    for s_start, s_end, s_text in sents:
        s_tokens = count_tokens_rough(s_text)
        if current_start_char is None:
            current_start_char = s_start

        if current_tokens + s_tokens > TOKENS_PER_CHUNK and current:
            _last_start, last_end, _ = current[-1]
            chunks.append(
                {
                    "page": page_num,
                    "char_start": current_start_char,
                    "char_end": last_end,
                    "text": " ".join(c[2] for c in current).strip(),
                }
            )
            # Overlap: keep last N tokens worth of sentences
            ov = []
            ov_tokens = 0
            for c in reversed(current):
                ov.insert(0, c)
                ov_tokens += count_tokens_rough(c[2])
                if ov_tokens >= OVERLAP_TOKENS:
                    break
            current = ov
            current_tokens = ov_tokens
            current_start_char = current[0][0] if current else s_start

        current.append((s_start, s_end, s_text))
        current_tokens += s_tokens

    if current:
        _last_start, last_end, _ = current[-1]
        chunks.append(
            {
                "page": page_num,
                "char_start": current_start_char,
                "char_end": last_end,
                "text": " ".join(c[2] for c in current).strip(),
            }
        )

    return chunks


def process_pdf(conn, asset_id, pdf_path):
    """Extract, chunk, and insert chunks for one PDF. Returns chunk count."""
    try:
        doc = fitz.open(pdf_path)
    except Exception as e:
        log(f"  FAIL open {pdf_path}: {e}")
        return -1

    all_chunks = []
    for page_idx in range(len(doc)):
        page = doc[page_idx]
        page_text = page.get_text()
        if not page_text.strip():
            continue
        page_chunks = chunk_page_text(page_text, page_idx + 1)
        all_chunks.extend(page_chunks)
    doc.close()

    if not all_chunks:
        return 0

    cur = conn.cursor()
    for i, ch in enumerate(all_chunks):
        clean_text = ch["text"].replace("\x00", "")
        if not clean_text.strip():
            continue
        token_count = count_tokens_rough(clean_text)
        cur.execute(
            """
            INSERT INTO chunk (asset_id, chunk_index, text, page_number, char_start, char_end, token_count)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                asset_id,
                i,
                clean_text,
                ch["page"],
                ch["char_start"],
                ch["char_end"],
                token_count,
            ),
        )
    conn.commit()
    cur.close()
    return len(all_chunks)


def main():
    ap = argparse.ArgumentParser(
        description="Chunk OCR'd PDFs into searchable text chunks"
    )
    ap.add_argument("--limit", type=int, default=0, help="Max PDFs to process (0=all)")
    args = ap.parse_args()

    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    # Find PDFs with OCR done but no chunks yet
    query = """
        SELECT a.id, a.original_path, a.filename
        FROM asset a
        WHERE a.asset_type = 'pdf'
          AND a.ocr_status = 'done'
          AND NOT EXISTS (SELECT 1 FROM chunk c WHERE c.asset_id = a.id)
        ORDER BY a.file_size_bytes ASC
    """
    if args.limit:
        query += f" LIMIT {args.limit}"

    cur.execute(query)
    rows = cur.fetchall()
    cur.close()

    log(f"Found {len(rows)} PDFs ready for chunking (OCR done, no chunks)")
    if not rows:
        log("Nothing to chunk")
        conn.close()
        return

    total_chunks = 0
    ok = fail = empty = 0

    for i, (asset_id, pdf_path, filename) in enumerate(rows, 1):
        count = process_pdf(conn, asset_id, pdf_path)
        if count < 0:
            fail += 1
        elif count == 0:
            empty += 1
        else:
            ok += 1
            total_chunks += count

        if i % 50 == 0:
            log(
                f"  [{i}/{len(rows)}] ok={ok} empty={empty} fail={fail} chunks={total_chunks}"
            )

    log(
        f"DONE docs={len(rows)} chunked={ok} empty={empty} failed={fail} total_chunks={total_chunks}"
    )
    conn.close()


if __name__ == "__main__":
    main()
