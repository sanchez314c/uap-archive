#!/usr/bin/env python3
"""Extract dates from asset filenames/paths using regex patterns."""

import re
from datetime import date

import psycopg2

DB_DSN = "host=localhost dbname=uap_archive user=postgres password=1234"

# Patterns ordered by specificity (most specific first)
PATTERNS = [
    # YYYYMMDD timestamps (e.g., 20151020120825_FOIA)
    (re.compile(r"(?<!\d)(20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{6}"), "exact"),
    # YYYY-MM-DD (e.g., 1994-06-01358)
    (re.compile(r"(?<!\d)(19\d{2}|20[0-2]\d)-(0[1-9]|1[0-2])"), "year"),
    # Month-Day-Year like Apr24-2014, Apr23-2014
    (
        re.compile(
            r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)(\d{1,2})-?(19\d{2}|20[0-2]\d)",
            re.IGNORECASE,
        ),
        "exact",
    ),
    # Month-Year like DEC_2023, Oct-2023, May-2020
    (
        re.compile(
            r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[_-]?(19\d{2}|20[0-2]\d)",
            re.IGNORECASE,
        ),
        "year",
    ),
    # Year at end of filename slug: something-2024, something_2020
    (re.compile(r"[-_](19[4-9]\d|20[0-2]\d)(?:[-_\.]|$)"), "year"),
    # Year in middle: DOW-UAP-PR26_UAE-Oct-2023.mp4
    (re.compile(r"[-_](19[4-9]\d|20[0-2]\d)[-_]"), "year"),
    # Standalone 4-digit year in filename (less reliable, year precision only)
    (re.compile(r"(?<!\d)(19[4-9]\d|20[0-2]\d)(?!\d)"), "year"),
]

MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

# Filenames that look like years but aren't (UK MOD DEFE reference numbers, etc.)
DEFE_PATTERN = re.compile(r"defe-\d+-(\d+)")
ARCHIVE_REF_PATTERN = re.compile(r"A\d+_\d+-\d+-\d+_(\d+)")


def extract_date(filename, original_path):
    """Try to extract a date from filename. Returns (date, precision) or (None, None)."""
    # Skip DEFE reference numbers that look like years
    if DEFE_PATTERN.search(filename):
        # DEFE files: try to find year in original_path directory structure instead
        path_match = re.search(
            r"(19[4-9]\d|20[0-2]\d)",
            original_path.split("/")[-2] if "/" in original_path else "",
        )
        if path_match:
            year = int(path_match.group(1))
            if 1940 <= year <= 2026:
                return date(year, 1, 1), "year"
        return None, None

    # Australian archives A703_580-1-1_Part - these are catalog numbers not dates
    if re.match(r"A\d+_", filename):
        # Check if path has a year
        path_match = re.search(r"(19[4-9]\d|20[0-2]\d)", original_path)
        if path_match:
            year = int(path_match.group(1))
            if 1940 <= year <= 2026:
                return date(year, 1, 1), "year"
        return None, None

    # Pattern 1: YYYYMMDDHHMMSS timestamps
    m = PATTERNS[0][0].search(filename)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3))), "exact"
        except ValueError:
            pass

    # Pattern 2: YYYY-MM prefix (GEIPAN style: 1994-06-01358)
    m = PATTERNS[1][0].search(filename)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), 1), "year"
        except ValueError:
            pass

    # Pattern 3: MonDD-YYYY (Hazard-Report-VFA11-Apr24-2014)
    m = PATTERNS[2][0].search(filename)
    if m:
        month_str = m.group(1).lower()[:3]
        day = int(m.group(2))
        year = int(m.group(3))
        month = MONTHS.get(month_str)
        if month and 1 <= day <= 31:
            try:
                return date(year, month, day), "exact"
            except ValueError:
                return date(year, month, 1), "year"

    # Pattern 4: Mon-YYYY or Mon_YYYY (DEC_2023, Oct-2023)
    m = PATTERNS[3][0].search(filename)
    if m:
        month_str = m.group(1).lower()[:3]
        year = int(m.group(2))
        month = MONTHS.get(month_str)
        if month:
            return date(year, month, 1), "year"

    # Pattern 5: trailing year (-2024, _2020)
    m = PATTERNS[4][0].search(filename)
    if m:
        year = int(m.group(1))
        if 1940 <= year <= 2026:
            return date(year, 1, 1), "year"

    # Pattern 6: year in middle
    m = PATTERNS[5][0].search(filename)
    if m:
        year = int(m.group(1))
        if 1940 <= year <= 2026:
            return date(year, 1, 1), "year"

    # Pattern 7: standalone year (least specific, most false positives)
    # Only use if no other pattern matched and it's clearly a year context
    m = PATTERNS[6][0].search(filename)
    if m:
        year = int(m.group(1))
        # Skip if it's part of a larger number or reference
        # Only accept if year is plausible UAP range (1947-2026)
        if 1947 <= year <= 2026:
            # Avoid catalog numbers: 059uap00011, 24-F-0250
            if not re.match(r"\d{3,}", filename) and not re.match(
                r"\d{2}-[A-Z]-\d+", filename
            ):
                return date(year, 1, 1), "year"

    # Try path-based extraction as last resort
    path_parts = original_path.split("/")
    for part in reversed(path_parts[:-1]):  # Skip filename itself
        m = re.search(r"(19[4-9]\d|20[0-2]\d)", part)
        if m:
            year = int(m.group(1))
            if 1947 <= year <= 2026:
                return date(year, 1, 1), "year"

    return None, None


def main():
    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    cur.execute(
        "SELECT id, filename, original_path FROM asset WHERE date_estimated IS NULL"
    )
    rows = cur.fetchall()
    print(f"Processing {len(rows)} assets with null dates...")

    updated = 0
    batch = []

    for asset_id, filename, original_path in rows:
        d, precision = extract_date(filename, original_path or "")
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
    print(f"Updated {updated}/{len(rows)} assets with extracted dates")


if __name__ == "__main__":
    main()
