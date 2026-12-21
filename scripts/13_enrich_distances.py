#!/usr/bin/env python3
"""
13_enrich_distances.py — fill sighting.distance_to_water_km / water_kind /
distance_to_military_km / nearest_base_name via geography KNN.

Uses PostGIS geography <-> KNN (index-backed, returns metres) against the
subdivided gis.* layers from 12_import_gis_layers.sh. Batched + resumable:
only rows still NULL are processed, so a re-run resumes and Ctrl-C is safe.

Foreign (GEIPAN) rows get military = NULL — the MIRTA layer is US-only, so a
"nearest base" thousands of km away would be meaningless.

Usage:
  python3 scripts/13_enrich_distances.py            # full run
  python3 scripts/13_enrich_distances.py --batch 5000
  python3 scripts/13_enrich_distances.py --reset    # clear + recompute all
"""

import argparse
import os
import re
import sys
import time

import psycopg2

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Nearest water across ocean shoreline / lakes / rivers, with its kind.
# Three separate LATERAL joins (each correlates to s at top level — a single
# nested UNION cannot see s two levels deep), then LEAST + CASE pick the winner.
WATER_SQL = """
UPDATE sighting s
SET distance_to_water_km = d.water_km,
    water_kind = d.kind
FROM (
    SELECT sub.id,
           LEAST(oc.d, lk.d, rv.d) AS water_km,
           CASE
               WHEN oc.d <= lk.d AND oc.d <= rv.d THEN 'ocean'
               WHEN lk.d <= rv.d THEN 'lake'
               ELSE 'river'
           END AS kind
    FROM (SELECT id, geog FROM sighting
          WHERE geog IS NOT NULL AND distance_to_water_km IS NULL
          LIMIT %s) sub,
         LATERAL (SELECT (sub.geog <-> c.geog) / 1000.0 AS d
                  FROM gis.coast_segments c ORDER BY sub.geog <-> c.geog LIMIT 1) oc,
         LATERAL (SELECT (sub.geog <-> l.geog) / 1000.0 AS d
                  FROM gis.lake_segments l ORDER BY sub.geog <-> l.geog LIMIT 1) lk,
         LATERAL (SELECT (sub.geog <-> r.geog) / 1000.0 AS d
                  FROM gis.rivers r ORDER BY sub.geog <-> r.geog LIMIT 1) rv
) d
WHERE s.id = d.id
"""

# Nearest US installation. US rows only (source <> 'GEIPAN'). Same
# derived-subquery LATERAL pattern (UPDATE target can't be the lateral's
# correlation source).
MILITARY_SQL = """
UPDATE sighting s
SET distance_to_military_km = d.dist_km,
    nearest_base_name = d.name
FROM (
    SELECT sub.id, m.name, m.dist_km
    FROM (SELECT id, geog FROM sighting
          WHERE geog IS NOT NULL AND source <> 'GEIPAN'
            AND distance_to_military_km IS NULL
          LIMIT %s) sub,
         LATERAL (SELECT b.name, (sub.geog <-> b.geog) / 1000.0 AS dist_km
                  FROM gis.military b ORDER BY sub.geog <-> b.geog LIMIT 1) m
) d
WHERE s.id = d.id
"""


def resolve_dsn() -> str:
    dsn = os.environ.get("DATABASE_URL")
    if dsn:
        return dsn
    try:
        with open(os.path.join(PROJECT_ROOT, ".env")) as f:
            m = re.search(r"^DATABASE_URL=(.+)$", f.read(), re.M)
            if m:
                return m.group(1).strip()
    except OSError:
        pass
    return "postgresql://postgres:1234@localhost:5432/uap_archive"


def run_layer(cur, conn, label: str, sql: str, batch: int) -> None:
    done = 0
    start = time.time()
    while True:
        cur.execute(sql, (batch,))
        n = cur.rowcount
        conn.commit()
        if n == 0:
            break
        done += n
        rate = done / max(time.time() - start, 0.001)
        print(f"  {label}: {done:,} rows ({rate:.0f}/s)")
    print(f"  {label}: complete — {done:,} rows in {time.time() - start:.0f}s")


def spot_checks(cur) -> None:
    """Deterministic sanity checks on known geography."""
    checks = [
        ("San Diego CA (coastal)", "San Diego", "CA", "ocean", 0, 15),
        ("Wichita KS (inland)", "Wichita", "KS", None, 200, 99999),
    ]
    print("\nSpot checks:")
    for label, city, state, _kind, lo, hi in checks:
        cur.execute(
            "SELECT round(avg(distance_to_water_km)::numeric, 1), "
            "mode() WITHIN GROUP (ORDER BY water_kind) "
            "FROM sighting WHERE city=%s AND state=%s AND distance_to_water_km IS NOT NULL",
            (city, state),
        )
        row = cur.fetchone()
        dist, kind = (row or (None, None))
        ok = dist is not None and lo <= float(dist) <= hi
        flag = "OK" if ok else "CHECK"
        print(f"  [{flag}] {label}: avg {dist} km to water (kind={kind})")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--batch", type=int, default=5000)
    ap.add_argument("--reset", action="store_true", help="clear and recompute all")
    args = ap.parse_args()

    conn = psycopg2.connect(resolve_dsn())
    cur = conn.cursor()

    if args.reset:
        print("Resetting distance columns...")
        cur.execute(
            "UPDATE sighting SET distance_to_water_km=NULL, water_kind=NULL, "
            "distance_to_military_km=NULL, nearest_base_name=NULL"
        )
        conn.commit()

    print("Enriching water distances (ocean/lake/river KNN)...")
    run_layer(cur, conn, "water", WATER_SQL, args.batch)

    print("Enriching military distances (US installations KNN)...")
    run_layer(cur, conn, "military", MILITARY_SQL, args.batch)

    spot_checks(cur)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
