#!/usr/bin/env python3
"""
10_geocode_sightings.py — Batch geocode sightings using US Census Gazetteer data.

Downloads the 2024 Census Gazetteer places file (free, ~2MB CSV), builds a
city+state lookup, and batch-updates sightings that have city+state but no coords.
"""

import csv
import io
import os
import re
import urllib.request
import zipfile
from datetime import datetime

import psycopg2

DB_DSN = os.environ.get(
    "DATABASE_URL", "host=localhost dbname=uap_archive user=postgres"
)

GAZETTEER_URL = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/2024_Gaz_place_national.zip"
GAZETTEER_CACHE = "/tmp/census_gazetteer_places.txt"

US_STATE_ABBREVS = {
    "AL": "01",
    "AK": "02",
    "AZ": "04",
    "AR": "05",
    "CA": "06",
    "CO": "08",
    "CT": "09",
    "DE": "10",
    "DC": "11",
    "FL": "12",
    "GA": "13",
    "HI": "15",
    "ID": "16",
    "IL": "17",
    "IN": "18",
    "IA": "19",
    "KS": "20",
    "KY": "21",
    "LA": "22",
    "ME": "23",
    "MD": "24",
    "MA": "25",
    "MI": "26",
    "MN": "27",
    "MS": "28",
    "MO": "29",
    "MT": "30",
    "NE": "31",
    "NV": "32",
    "NH": "33",
    "NJ": "34",
    "NM": "35",
    "NY": "36",
    "NC": "37",
    "ND": "38",
    "OH": "39",
    "OK": "40",
    "OR": "41",
    "PA": "42",
    "PR": "72",
    "RI": "44",
    "SC": "45",
    "SD": "46",
    "TN": "47",
    "TX": "48",
    "UT": "49",
    "VT": "50",
    "VA": "51",
    "WA": "53",
    "WV": "54",
    "WI": "55",
    "WY": "56",
}

FIPS_TO_STATE = {v: k for k, v in US_STATE_ABBREVS.items()}


def log(msg):
    ts = datetime.now().isoformat(timespec="seconds")
    print(f"[{ts}] {msg}", flush=True)


def download_gazetteer():
    if os.path.exists(GAZETTEER_CACHE):
        log(f"Using cached gazetteer: {GAZETTEER_CACHE}")
        with open(GAZETTEER_CACHE, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

    log("Downloading Census Gazetteer places ZIP...")
    req = urllib.request.Request(
        GAZETTEER_URL, headers={"User-Agent": "UAP-Archive/1.0"}
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        zip_bytes = resp.read()
    log(f"Downloaded ZIP ({len(zip_bytes)} bytes), extracting...")

    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        txt_names = [n for n in zf.namelist() if n.endswith(".txt")]
        if not txt_names:
            raise RuntimeError(f"No .txt file found in ZIP, contents: {zf.namelist()}")
        data = zf.read(txt_names[0]).decode("utf-8", errors="replace")

    with open(GAZETTEER_CACHE, "w") as f:
        f.write(data)
    log(f"Extracted and cached {txt_names[0]} ({len(data)} bytes)")
    return data


def normalize_city(name):
    name = name.lower().strip()
    name = re.sub(r"\s+(city|town|village|borough|cdp|municipality)$", "", name)
    name = re.sub(r"\s+", " ", name)
    return name


def build_lookup(text):
    lookup = {}
    reader = csv.DictReader(io.StringIO(text), delimiter="\t")
    for row in reader:
        try:
            row = {
                k.strip(): v.strip() if isinstance(v, str) else v
                for k, v in row.items()
            }
            state_fips = row.get("USPS", "") or FIPS_TO_STATE.get(
                row.get("STATEFP", ""), ""
            )
            name = row.get("NAME", "")
            lat = float(row.get("INTPTLAT", "0"))
            lng = float(row.get("INTPTLONG", "0"))
            if not state_fips or not name or lat == 0:
                continue
            key = (normalize_city(name), state_fips.upper())
            if key not in lookup:
                lookup[key] = (lat, lng)
        except (ValueError, KeyError):
            continue
    log(f"Built lookup with {len(lookup)} city+state entries")
    return lookup


def main():
    log("ANALYZING... Starting sighting geocoding")

    raw = download_gazetteer()
    lookup = build_lookup(raw)

    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()

    cur.execute("""
        SELECT LOWER(city) as city, UPPER(state) as state, count(*) as cnt
        FROM sighting
        WHERE city IS NOT NULL AND state IS NOT NULL
            AND city != '' AND state != ''
        GROUP BY LOWER(city), UPPER(state)
        ORDER BY cnt DESC
    """)
    pairs = cur.fetchall()
    log(
        f"Found {len(pairs)} unique city+state pairs to geocode (overwriting any centroid coords)"
    )

    matched = 0
    updated = 0
    for i, (city, state, cnt) in enumerate(pairs):
        key = (normalize_city(city), state)
        coords = lookup.get(key)
        if not coords:
            key_alt = (city.lower().strip(), state)
            coords = lookup.get(key_alt)

        if coords:
            lat, lng = coords
            cur.execute(
                """
                UPDATE sighting SET latitude = %s, longitude = %s
                WHERE LOWER(city) = %s AND UPPER(state) = %s
            """,
                (lat, lng, city, state),
            )
            updated += cur.rowcount
            matched += 1

        if (i + 1) % 1000 == 0:
            conn.commit()
            log(f"  [{i + 1}/{len(pairs)}] matched={matched} updated={updated}")

    conn.commit()
    cur.close()
    conn.close()
    log(
        f"PROTOCOL COMPLETE — pairs={len(pairs)} matched={matched} sightings_updated={updated}"
    )
    log("END OF LINE.")


if __name__ == "__main__":
    main()
