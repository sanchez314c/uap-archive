#!/usr/bin/env python3
"""Generate summaries for non-PDF assets using filename, path, and content analysis."""

import os
import re

import psycopg2

DB_DSN = "host=localhost dbname=uap_archive user=postgres password=1234"

# Source context for better summaries
SOURCE_CONTEXT = {
    "AARO": "All-domain Anomaly Resolution Office",
    "CIA": "Central Intelligence Agency",
    "DIA": "Defense Intelligence Agency",
    "DOD-IG": "Department of Defense Inspector General",
    "DOE": "Department of Energy",
    "DTIC": "Defense Technical Information Center",
    "DVIDS": "Defense Visual Information Distribution Service",
    "FAA": "Federal Aviation Administration",
    "FBI": "Federal Bureau of Investigation",
    "GEIPAN": "French government UAP research group (CNES/GEIPAN)",
    "NARA": "National Archives and Records Administration",
    "NAVY": "U.S. Navy",
    "NRC": "Nuclear Regulatory Commission",
    "NSA": "National Security Agency",
    "UK-MOD": "United Kingdom Ministry of Defence",
    "AU-NAA": "Australian National Archives",
    "CONGRESS": "U.S. Congressional records",
    "PURSUE": "Pentagon UAP Task Force (PURSUE)",
    "ARXIV": "arXiv academic preprint",
    "ARCHIVE-ORG": "Internet Archive collection",
    "CANADA": "Canadian government records",
    "NZ-DEFENCE": "New Zealand Defence Force",
    "NOAA": "National Oceanic and Atmospheric Administration",
    "FEDERAL-REGISTER": "U.S. Federal Register",
}


def clean_slug(filename):
    """Convert filename slug to readable text."""
    name = os.path.splitext(filename)[0]
    # Remove common prefixes/suffixes
    name = re.sub(r"_\d+pct$", "", name)  # _90pct, _50pct
    name = re.sub(r"^page-\d+$", "", name)
    # Convert separators to spaces
    name = name.replace("-", " ").replace("_", " ")
    # Collapse multiple spaces
    name = re.sub(r"\s+", " ", name).strip()
    return name


def extract_parent_title(original_path):
    """Extract document title from parent directory name."""
    parts = original_path.split("/")
    # Look for descriptive parent directories
    for part in reversed(parts[:-1]):
        if len(part) > 10 and not part.startswith("."):
            # Clean the directory name
            cleaned = part.replace("_", " ").replace("-", " ")
            cleaned = re.sub(r"^\d{3}\s*", "", cleaned)  # Remove leading numbers
            cleaned = re.sub(r"\s+", " ", cleaned).strip()
            if len(cleaned) > 10:
                return cleaned
    return None


def generate_markdown_summary(asset_id, filename, original_path, source_slug):
    """Generate summary for markdown pages from frontmatter or path."""
    # Try to read YAML frontmatter source_title
    if os.path.exists(original_path):
        try:
            with open(original_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read(1000)
            # Extract source_title from YAML
            m = re.search(r'source_title:\s*"([^"]+)"', content)
            if m:
                title = m.group(1)
                # Extract page number
                page_m = re.search(r"page-(\d+)", filename)
                page = int(page_m.group(1)) if page_m else None
                source_name = SOURCE_CONTEXT.get(source_slug, source_slug or "Unknown")
                if page:
                    return f"Page {page} of {title}. Source: {source_name}."
                return f"{title}. Source: {source_name}."
        except Exception:
            pass

    # Fallback: use parent directory
    parent_title = extract_parent_title(original_path)
    if parent_title:
        source_name = SOURCE_CONTEXT.get(source_slug, source_slug or "Unknown")
        page_m = re.search(r"page-(\d+)", filename)
        page = int(page_m.group(1)) if page_m else None
        if page:
            return f"Page {page} of document: {parent_title}. Source: {source_name}."
        return f"Document: {parent_title}. Source: {source_name}."

    return None


def generate_video_summary(conn, asset_id, filename, source_slug):
    """Generate summary for videos from transcript or filename."""
    cur = conn.cursor()
    # Get first 500 chars of transcript
    cur.execute(
        "SELECT string_agg(text, ' ' ORDER BY start_ms) FROM video_transcript WHERE asset_id = %s",
        (asset_id,),
    )
    row = cur.fetchone()
    cur.close()

    transcript_text = (row[0] or "")[:500].strip() if row else ""

    source_name = SOURCE_CONTEXT.get(source_slug, source_slug or "Unknown")
    clean_name = clean_slug(filename)

    if transcript_text and len(transcript_text) > 50:
        # Use first 150 chars of transcript as summary basis
        excerpt = transcript_text[:150].rsplit(" ", 1)[0]
        return f'Video: {clean_name}. Transcript excerpt: "{excerpt}..." Source: {source_name}.'
    elif clean_name:
        return f"Declassified UAP video: {clean_name}. Source: {source_name}."
    return None


def generate_image_summary(filename, original_path, source_slug):
    """Generate summary for images from filename and context."""
    source_name = SOURCE_CONTEXT.get(source_slug, source_slug or "Unknown")
    clean_name = clean_slug(filename)

    # Detect thumbnail variants
    if re.search(r"_\d+pct", filename):
        base_name = re.sub(r"_\d+pct", "", clean_slug(filename))
        return f"Thumbnail variant of UAP imagery: {base_name}. Source: {source_name}."

    if clean_name:
        # Check if path gives context
        parent = extract_parent_title(original_path)
        if parent and parent != clean_name:
            return f"Image: {clean_name}. From collection: {parent}. Source: {source_name}."
        return f"UAP-related image: {clean_name}. Source: {source_name}."
    return None


def generate_generic_summary(filename, original_path, source_slug, asset_type):
    """Generate summary for data/zip/other/text/html assets."""
    source_name = SOURCE_CONTEXT.get(source_slug, source_slug or "Unknown")
    clean_name = clean_slug(filename)

    type_labels = {
        "data": "data file",
        "zip": "compressed archive",
        "text": "text document",
        "html": "web document",
        "other": "document",
    }
    type_label = type_labels.get(asset_type, "file")

    parent = extract_parent_title(original_path)
    if parent and clean_name:
        return f"UAP-related {type_label}: {clean_name}. Collection: {parent}. Source: {source_name}."
    elif clean_name:
        return f"UAP-related {type_label}: {clean_name}. Source: {source_name}."
    return None


def main():
    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    # Get all non-PDF assets without summaries
    cur.execute("""
        SELECT id, filename, original_path, source_slug, asset_type
        FROM asset
        WHERE (summary IS NULL OR summary = '')
          AND asset_type != 'pdf'
        ORDER BY asset_type, filename
    """)
    rows = cur.fetchall()
    print(f"Processing {len(rows)} non-PDF assets without summaries...")

    updated = 0
    batch = []

    for asset_id, filename, original_path, source_slug, asset_type in rows:
        summary = None

        if asset_type == "markdown":
            summary = generate_markdown_summary(
                asset_id, filename, original_path, source_slug
            )
        elif asset_type == "video":
            summary = generate_video_summary(conn, asset_id, filename, source_slug)
        elif asset_type == "image":
            summary = generate_image_summary(filename, original_path, source_slug)
        else:
            summary = generate_generic_summary(
                filename, original_path, source_slug, asset_type
            )

        if summary:
            batch.append((summary, asset_id))
            updated += 1

        if len(batch) >= 500:
            cur.executemany("UPDATE asset SET summary = %s WHERE id = %s", batch)
            conn.commit()
            print(f"  batch commit: {updated} updated so far...")
            batch = []

    if batch:
        cur.executemany("UPDATE asset SET summary = %s WHERE id = %s", batch)
        conn.commit()

    cur.close()
    conn.close()
    print(f"Updated {updated}/{len(rows)} assets with summaries")


if __name__ == "__main__":
    main()
