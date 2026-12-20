#!/usr/bin/env python3
"""
10_ingest_sightings.py — Import NUFORC + GEIPAN sighting data for the map.

Sources:
  1. NUFORC: 147,890 JSON records (Sighting, Occurred, Location, Shape, Duration, Summary, Text)
  2. GEIPAN ArcGIS: 5,356 CSV records with coordinates, classification, summaries

Inserts into the 'sighting' table with batch execute_values for speed.
Idempotent: clears existing records for each source before re-importing.
"""

import argparse
import csv
import json
import os
import re
from datetime import datetime
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)

UAP_ROOT = Path("/home/user/RAID/Personal-Files/UAP-Files")
NUFORC_JSON = (
    UAP_ROOT
    / "government-sources/Deep-Discovery/archive-state/state-level/NUFORC-sightings-database-147890.json"
)
GEIPAN_ARCGIS = (
    UAP_ROOT
    / "government-sources/International/France-GEIPAN/csv/ArcGIS_GEIPAN_full_5356.csv"
)

BATCH_SIZE = 2000


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


# ============================================================
# US STATE ABBREVIATION -> FULL NAME (for metadata)
# ============================================================
US_STATES = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
    "DC": "District of Columbia",
}


def parse_nuforc_date(date_str):
    """Parse NUFORC date string like '2014-09-21 13:00:00 Local' or '2014-09-21 11:11:17 Pacific'."""
    if not date_str:
        return None
    # Strip timezone label
    cleaned = re.sub(
        r"\s+(Local|Pacific|Eastern|Central|Mountain|UTC|GMT).*$", "", date_str.strip()
    )
    for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"]:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def parse_nuforc_location(location_str):
    """Parse location like 'Huntsville, TX, USA' into (city, state, country)."""
    if not location_str:
        return None, None, None
    parts = [p.strip() for p in location_str.split(",")]
    city = parts[0] if len(parts) >= 1 else None
    state = parts[1] if len(parts) >= 2 else None
    country = parts[2] if len(parts) >= 3 else None
    # Normalize country
    if country and country.upper() in ("USA", "US", "UNITED STATES"):
        country = "US"
    elif country and country.upper() in ("CANADA", "CA"):
        country = "CA"
    return city, state, country


def ingest_nuforc(conn):
    """Load and insert NUFORC sighting data."""
    if not NUFORC_JSON.exists():
        log(f"NUFORC data not found: {NUFORC_JSON}")
        return 0

    log(f"Loading NUFORC JSON: {NUFORC_JSON}")
    with open(NUFORC_JSON, "r", encoding="utf-8") as f:
        records = json.load(f)
    log(f"Loaded {len(records)} NUFORC records")

    # Clear existing NUFORC sightings
    cur = conn.cursor()
    cur.execute("DELETE FROM sighting WHERE source = 'NUFORC'")
    deleted = cur.rowcount
    conn.commit()
    if deleted:
        log(f"Cleared {deleted} existing NUFORC records")

    # Build insert tuples
    rows = []
    parse_errors = 0
    for rec in records:
        try:
            date_occurred = parse_nuforc_date(rec.get("Occurred"))
            date_reported = parse_nuforc_date(rec.get("Reported"))
            city, state, country = parse_nuforc_location(rec.get("Location"))
            shape = (rec.get("Shape") or "").strip() or None
            duration_text = (rec.get("Duration") or "").strip() or None
            summary = (rec.get("Summary") or "").strip() or None

            # Full text goes into metadata
            full_text = (rec.get("Text") or "").strip()
            characteristics = rec.get("Characteristics") or []
            sighting_id = rec.get("Sighting")
            observers = rec.get("No of observers")

            metadata = {}
            if full_text:
                metadata["full_text"] = full_text[:5000]  # cap for storage
            if characteristics:
                metadata["characteristics"] = characteristics
            if sighting_id:
                metadata["nuforc_sighting_id"] = sighting_id
            if observers:
                metadata["observers"] = observers

            rows.append(
                (
                    "NUFORC",  # source
                    date_occurred,  # date_occurred
                    date_reported,  # date_reported
                    city,  # city
                    state,  # state
                    country or "US",  # country (NUFORC is primarily US)
                    None,  # latitude (no coords in NUFORC data)
                    None,  # longitude
                    shape,  # shape
                    duration_text,  # duration_text
                    None,  # duration_seconds
                    summary,  # summary
                    None,  # classification
                    json.dumps(metadata),  # metadata
                )
            )
        except Exception:
            parse_errors += 1

    if parse_errors:
        log(f"Parse errors: {parse_errors}")

    # Batch insert
    log(f"Inserting {len(rows)} NUFORC sightings...")
    inserted = 0
    for i in range(0, len(rows), BATCH_SIZE):
        batch = rows[i : i + BATCH_SIZE]
        execute_values(
            cur,
            """
            INSERT INTO sighting (source, date_occurred, date_reported, city, state, country,
                                  latitude, longitude, shape, duration_text, duration_seconds,
                                  summary, classification, metadata)
            VALUES %s
            """,
            batch,
            template="(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)",
            page_size=BATCH_SIZE,
        )
        inserted += len(batch)
        if inserted % 20000 == 0:
            log(f"  Inserted {inserted}/{len(rows)}")
    conn.commit()
    cur.close()

    log(f"NUFORC: {inserted} sightings imported")
    return inserted


def parse_geipan_coords(longitude_str):
    """Parse GEIPAN longitude field which contains [lng, lat] as a JSON string."""
    if not longitude_str or not longitude_str.strip():
        return None, None
    try:
        # Field is like "[-5.804, 35.781]"
        coords = json.loads(longitude_str.strip())
        if isinstance(coords, list) and len(coords) == 2:
            lng, lat = float(coords[0]), float(coords[1])
            # Sanity check
            if -180 <= lng <= 180 and -90 <= lat <= 90:
                return lat, lng
    except (json.JSONDecodeError, ValueError, TypeError):
        pass
    return None, None


def parse_geipan_date(year_str, month_str, day_str):
    """Build date from GEIPAN year/month/day fields."""
    try:
        year = int(year_str) if year_str and year_str.strip() else None
        if not year:
            return None

        month_clean = month_str.strip() if month_str else ""
        day_clean = day_str.strip() if day_str else ""

        month = int(month_clean) if month_clean and month_clean != "--" else 1
        day = int(day_clean) if day_clean and day_clean != "--" else 1

        month = max(1, min(12, month))
        day = max(1, min(28, day))  # safe cap at 28
        return datetime(year, month, day).date()
    except (ValueError, TypeError):
        return None


def ingest_geipan(conn):
    """Load and insert GEIPAN sighting data from ArcGIS CSV."""
    if not GEIPAN_ARCGIS.exists():
        log(f"GEIPAN data not found: {GEIPAN_ARCGIS}")
        return 0

    log(f"Loading GEIPAN ArcGIS CSV: {GEIPAN_ARCGIS}")

    # Clear existing GEIPAN sightings
    cur = conn.cursor()
    cur.execute("DELETE FROM sighting WHERE source = 'GEIPAN'")
    deleted = cur.rowcount
    conn.commit()
    if deleted:
        log(f"Cleared {deleted} existing GEIPAN records")

    rows = []
    parse_errors = 0

    with open(GEIPAN_ARCGIS, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for rec in reader:
            try:
                date_occurred = parse_geipan_date(
                    rec.get("CAS_AAAA"), rec.get("CAS_MM"), rec.get("CAS_JJ")
                )

                lat, lng = parse_geipan_coords(rec.get("longitude"))

                location_name = (rec.get("NOM") or "").strip()
                zone = (rec.get("ZONE") or "").strip()
                classification = (
                    rec.get("N8_CLASSES") or rec.get("N5_CLASSES") or ""
                ).strip() or None
                summary = (
                    rec.get("RESUME_WEB") or rec.get("RESUME") or ""
                ).strip() or None
                dossier = (rec.get("NOMDOSSIER") or "").strip()
                url = (rec.get("URL") or "").strip()
                num_etude = (rec.get("NUM_ETUDE") or "").strip()

                metadata = {}
                if dossier:
                    metadata["dossier"] = dossier
                if url:
                    metadata["geipan_url"] = url
                if num_etude:
                    metadata["num_etude"] = num_etude
                witnesses = rec.get("CAS_TEMOIG", "").strip()
                if witnesses and witnesses != "0":
                    metadata["witnesses"] = witnesses

                # Country: mostly France, but some international
                geo = (rec.get("GEO") or "").strip()
                country = "FR"
                if geo and geo.lower() not in ("france", ""):
                    country = geo[:50]

                rows.append(
                    (
                        "GEIPAN",  # source
                        date_occurred,  # date_occurred
                        None,  # date_reported
                        location_name or zone,  # city
                        zone if zone != location_name else None,  # state/region
                        country,  # country
                        lat,  # latitude
                        lng,  # longitude
                        None,  # shape (not in GEIPAN data)
                        None,  # duration_text
                        None,  # duration_seconds
                        summary,  # summary
                        classification,  # classification (A/B/C/D/D1)
                        json.dumps(metadata),  # metadata
                    )
                )
            except Exception:
                parse_errors += 1

    if parse_errors:
        log(f"Parse errors: {parse_errors}")

    # Batch insert
    log(f"Inserting {len(rows)} GEIPAN sightings...")
    inserted = 0
    for i in range(0, len(rows), BATCH_SIZE):
        batch = rows[i : i + BATCH_SIZE]
        execute_values(
            cur,
            """
            INSERT INTO sighting (source, date_occurred, date_reported, city, state, country,
                                  latitude, longitude, shape, duration_text, duration_seconds,
                                  summary, classification, metadata)
            VALUES %s
            """,
            batch,
            template="(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)",
            page_size=BATCH_SIZE,
        )
        inserted += len(batch)
    conn.commit()
    cur.close()

    log(
        f"GEIPAN: {inserted} sightings imported ({sum(1 for r in rows if r[6] is not None)} with coordinates)"
    )
    return inserted


def main():
    ap = argparse.ArgumentParser(description="Import NUFORC + GEIPAN sighting data")
    ap.add_argument("--nuforc-only", action="store_true", help="Only import NUFORC")
    ap.add_argument("--geipan-only", action="store_true", help="Only import GEIPAN")
    args = ap.parse_args()

    conn = psycopg2.connect(DB_DSN)

    nuforc_count = 0
    geipan_count = 0

    if not args.geipan_only:
        nuforc_count = ingest_nuforc(conn)

    if not args.nuforc_only:
        geipan_count = ingest_geipan(conn)

    total = nuforc_count + geipan_count

    # Final stats
    cur = conn.cursor()
    cur.execute(
        "SELECT source, count(*) FROM sighting GROUP BY source ORDER BY count(*) DESC"
    )
    stats = cur.fetchall()
    cur.execute("SELECT count(*) FROM sighting WHERE latitude IS NOT NULL")
    geo_count = cur.fetchone()[0]
    cur.close()

    log("=" * 50)
    log("IMPORT COMPLETE")
    log(f"  NUFORC: {nuforc_count:,}")
    log(f"  GEIPAN: {geipan_count:,}")
    log(f"  Total:  {total:,}")
    log(f"  With coordinates: {geo_count:,}")
    log("  By source in DB:")
    for source, count in stats:
        log(f"    {source}: {count:,}")

    conn.close()


if __name__ == "__main__":
    main()
