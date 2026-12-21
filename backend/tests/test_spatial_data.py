"""Integration spot-checks on the spatial enrichment (needs the live DB).

Skips cleanly when the database or PostGIS layers aren't present, so the
offline unit suite stays green on any machine.
"""

import os
import re

import pytest

psycopg2 = pytest.importorskip("psycopg2")

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _dsn() -> str:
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


@pytest.fixture(scope="module")
def cur():
    try:
        conn = psycopg2.connect(_dsn(), connect_timeout=3)
    except Exception:  # noqa: BLE001
        pytest.skip("uap_archive DB not reachable")
    c = conn.cursor()
    # require enrichment to have run
    c.execute("SELECT count(distance_to_water_km) FROM sighting")
    if c.fetchone()[0] == 0:
        pytest.skip("distance enrichment not run yet")
    yield c
    conn.close()


def _nearest(cur, lat, lon, layer):
    cur.execute(
        f"""
        SELECT round((ST_SetSRID(ST_MakePoint(%s,%s),4326)::geography <-> g.geog)/1000.0)
        FROM gis.{layer} g
        ORDER BY ST_SetSRID(ST_MakePoint(%s,%s),4326)::geography <-> g.geog
        LIMIT 1
        """,
        (lon, lat, lon, lat),
    )
    return float(cur.fetchone()[0])


class TestKnownCoordinates:
    def test_san_diego_on_the_coast(self, cur):
        assert _nearest(cur, 32.7157, -117.1611, "coast_segments") < 5

    def test_denver_far_from_ocean(self, cur):
        assert _nearest(cur, 39.7392, -104.9903, "coast_segments") > 800

    def test_chicago_on_a_lake(self, cur):
        assert _nearest(cur, 41.8781, -87.6298, "lake_segments") < 5

    def test_denver_near_a_river(self, cur):
        # South Platte runs through Denver
        assert _nearest(cur, 39.7392, -104.9903, "rivers") < 25


class TestEnrichmentCoverage:
    def test_all_geocoded_rows_have_water_distance(self, cur):
        cur.execute(
            "SELECT count(*) FILTER (WHERE distance_to_water_km IS NULL) "
            "FROM sighting WHERE geog IS NOT NULL"
        )
        assert cur.fetchone()[0] == 0

    def test_water_kind_is_constrained(self, cur):
        cur.execute(
            "SELECT DISTINCT water_kind FROM sighting WHERE water_kind IS NOT NULL"
        )
        kinds = {r[0] for r in cur.fetchall()}
        assert kinds <= {"ocean", "lake", "river"}

    def test_geipan_has_no_military_distance(self, cur):
        # MIRTA is US-only; foreign rows must stay NULL, not a bogus distance
        cur.execute(
            "SELECT count(*) FROM sighting "
            "WHERE source='GEIPAN' AND distance_to_military_km IS NOT NULL"
        )
        assert cur.fetchone()[0] == 0
