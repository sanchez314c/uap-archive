#!/usr/bin/env python3
"""Second-pass date extraction: YAML frontmatter, parent dirs, content patterns."""

import os
import re
from datetime import date

import psycopg2

DB_DSN = "host=localhost dbname=uap_archive user=postgres password=1234"

MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

# Pattern: Month_Year or Month-Year in path (e.g., September_2020, November_2023)
MONTH_YEAR_RE = re.compile(
    r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"[_\- ]?(19[4-9]\d|20[0-2]\d)",
    re.IGNORECASE,
)

# Pattern: Year alone in path segments
YEAR_RE = re.compile(r"(?<!\d)(19[4-9]\d|20[0-2]\d)(?!\d)")

# YAML frontmatter date patterns
YAML_DATE_RE = re.compile(r"generated_at:\s*\"(\d{4})-(\d{2})-(\d{2})")
YAML_TITLE_DATE_RE = re.compile(
    r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(19[4-9]\d|20[0-2]\d)",
    re.IGNORECASE,
)


def extract_date_from_path(original_path):
    """Extract date from directory path segments."""
    # Try Month_Year pattern in full path
    m = MONTH_YEAR_RE.search(original_path)
    if m:
        month_name = m.group(1).lower()
        year = int(m.group(2))
        month = MONTHS.get(month_name)
        if month and 1947 <= year <= 2026:
            return date(year, month, 1), "year"

    # Try year in path segments (prefer later segments = more specific)
    parts = original_path.split("/")
    for part in reversed(parts):
        m = YEAR_RE.search(part)
        if m:
            year = int(m.group(1))
            if 1947 <= year <= 2026:
                # Skip if it's just a catalog number or generic path
                if not re.match(r"^\d+$", part) and len(part) > 4:
                    return date(year, 1, 1), "year"

    return None, None


def extract_date_from_frontmatter(original_path):
    """Try reading YAML frontmatter for date info."""
    if not os.path.exists(original_path):
        return None, None
    try:
        with open(original_path, "r", encoding="utf-8", errors="replace") as f:
            head = f.read(800)

        # Check for generated_at timestamp
        m = YAML_DATE_RE.search(head)
        if m:
            # This is the processing date, not the document date
            # But check source_title for document date
            pass

        # Check source_title for date
        m = YAML_TITLE_DATE_RE.search(head)
        if m:
            month_name = m.group(1).lower()
            year = int(m.group(2))
            month = MONTHS.get(month_name)
            if month and 1947 <= year <= 2026:
                return date(year, month, 1), "year"

        # Check for year in source_title
        title_m = re.search(r'source_title:\s*"([^"]+)"', head)
        if title_m:
            title = title_m.group(1)
            year_m = YEAR_RE.search(title)
            if year_m:
                year = int(year_m.group(1))
                if 1947 <= year <= 2026:
                    return date(year, 1, 1), "year"

    except Exception:
        pass
    return None, None


def main():
    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    cur.execute(
        "SELECT id, filename, original_path, asset_type FROM asset WHERE date_estimated IS NULL"
    )
    rows = cur.fetchall()
    print(f"Processing {len(rows)} assets still without dates...")

    updated = 0
    batch = []

    for asset_id, filename, original_path, asset_type in rows:
        d, precision = None, None

        # For markdown files, try frontmatter first
        if asset_type == "markdown" and original_path:
            d, precision = extract_date_from_frontmatter(original_path)

        # If no date yet, try path-based extraction
        if not d and original_path:
            d, precision = extract_date_from_path(original_path)

        if d:
            batch.append((d, precision, asset_id))
            updated += 1

        if len(batch) >= 500:
            cur.executemany(
                "UPDATE asset SET date_estimated = %s, date_precision = %s WHERE id = %s",
                batch,
            )
            conn.commit()
            batch = []

    if batch:
        cur.executemany(
            "UPDATE asset SET date_estimated = %s, date_precision = %s WHERE id = %s",
            batch,
        )
        conn.commit()

    cur.close()
    conn.close()
    print(f"Updated {updated}/{len(rows)} assets with dates (deep extraction)")


if __name__ == "__main__":
    main()
