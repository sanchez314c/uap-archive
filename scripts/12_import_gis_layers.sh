#!/usr/bin/env bash
# 12_import_gis_layers.sh — download + load GIS layers for distance enrichment.
#
# Layers (all reprojected to EPSG:4326, geography-indexed):
#   gis.coast_segments  shoreline = ST_Boundary(GSHHG L1 land), subdivided
#   gis.lake_segments   GSHHG L2 lakes, subdivided polygons
#   gis.rivers          Natural Earth 10m major rivers (centerlines)
#   gis.military        HIFLD/MIRTA US installation BOUNDARY polygons, subdivided
#
# Subdivision (ST_Subdivide) is mandatory: raw GSHHG L1 holds continent-sized
# polygons whose bounding boxes cover everything, making the GiST index useless
# and every distance call O(full-ring). Subdivided segments restore index speed.
#
# Idempotent: re-running re-downloads only what's missing and rebuilds tables.
# Usage: bash scripts/12_import_gis_layers.sh
set -euo pipefail

PGUSER=postgres
PGHOST=localhost
PGDB=uap_archive
export PGPASSWORD=1234
PG="PG:host=${PGHOST} user=${PGUSER} password=${PGPASSWORD} dbname=${PGDB}"
PSQL=(psql -h "$PGHOST" -U "$PGUSER" -d "$PGDB" -v ON_ERROR_STOP=1 -q)

CACHE=/media/heathen-admin/RAID/Installed/gis-data/uap-archive
mkdir -p "$CACHE"
cd "$CACHE"

GSHHG_URL="https://www.soest.hawaii.edu/pwessel/gshhg/gshhg-shp-2.3.7.zip"
RIVERS_URL="https://naciscdn.org/naturalearth/10m/physical/ne_10m_rivers_lake_centerlines.zip"
MIRTA_URL="https://services7.arcgis.com/n1YM8pTrFmm7L4hs/arcgis/rest/services/mirta/FeatureServer/1/query?where=1%3D1&outFields=*&outSR=4326&f=geojson"
MIRTA_FALLBACK="https://geospatial-usace.opendata.arcgis.com/datasets/fc0f38c5a19a46dbacd92f2fb823ef8c_1.geojson"

echo "==> [1/4] Downloading datasets to $CACHE"
[ -f gshhg-shp.zip ]   || curl -fSL "$GSHHG_URL"  -o gshhg-shp.zip
[ -f rivers.zip ]      || curl -fSL "$RIVERS_URL" -o rivers.zip
if [ ! -f mirta.geojson ]; then
    curl -fSL "$MIRTA_URL" -o mirta.geojson \
      || curl -fSL "$MIRTA_FALLBACK" -o mirta.geojson
fi

echo "==> [2/4] Extracting shapefiles"
[ -d GSHHS_shp ] || unzip -oq gshhg-shp.zip
[ -f ne_10m_rivers_lake_centerlines.shp ] || unzip -oq rivers.zip

L1="GSHHS_shp/f/GSHHS_f_L1.shp"   # full-res land
L2="GSHHS_shp/f/GSHHS_f_L2.shp"   # full-res lakes
[ -f "$L1" ] || { echo "FATAL: $L1 missing after unzip"; exit 1; }

echo "==> [3/4] Loading raw layers into gis schema (ogr2ogr)"
load() {  # shapefile -> gis.<table>
    ogr2ogr -f PostgreSQL "$PG" "$1" \
        -nln "gis.$2" -nlt PROMOTE_TO_MULTI \
        -lco GEOMETRY_NAME=geom -lco SCHEMA=gis -lco OVERWRITE=YES \
        -t_srs EPSG:4326 -skipfailures
}
load "$L1" gshhg_land_raw
load "$L2" gshhg_lakes_raw
load ne_10m_rivers_lake_centerlines.shp rivers_raw
ogr2ogr -f PostgreSQL "$PG" mirta.geojson \
    -nln gis.military_raw -nlt PROMOTE_TO_MULTI \
    -lco GEOMETRY_NAME=geom -lco SCHEMA=gis -lco OVERWRITE=YES \
    -t_srs EPSG:4326 -skipfailures

echo "==> [4/4] Subdividing + geography-indexing"
"${PSQL[@]}" <<'SQL'
BEGIN;

-- ST_MakeValid + CollectionExtract guard against invalid GSHHG full-res rings
-- (GEOS throws "Ring edge missing" on raw subdivide near e.g. Hawaii).
-- Shoreline = boundary of valid land polygons, subdivided to <=256 vertices.
DROP TABLE IF EXISTS gis.coast_segments;
CREATE TABLE gis.coast_segments AS
    SELECT ST_Subdivide(ST_Boundary(ST_CollectionExtract(ST_MakeValid(geom), 3)), 256) AS geom
    FROM gis.gshhg_land_raw;

-- Lakes kept as polygons (point inside a lake => distance 0), subdivided.
DROP TABLE IF EXISTS gis.lake_segments;
CREATE TABLE gis.lake_segments AS
    SELECT ST_Subdivide(ST_CollectionExtract(ST_MakeValid(geom), 3), 256) AS geom
    FROM gis.gshhg_lakes_raw;

-- Rivers: centerlines are already small; keep as-is.
DROP TABLE IF EXISTS gis.rivers;
CREATE TABLE gis.rivers AS SELECT geom FROM gis.rivers_raw;

-- Military: installation boundary polygons, subdivided, name retained.
DROP TABLE IF EXISTS gis.military;
CREATE TABLE gis.military AS
    SELECT COALESCE(sitename, featurename, 'Unknown') AS name,
           ST_Subdivide(ST_CollectionExtract(ST_MakeValid(geom), 3), 256) AS geom
    FROM gis.military_raw;

COMMIT;

-- Geography columns + GiST indexes (geography KNN is index-backed in 3.4).
ALTER TABLE gis.coast_segments ADD COLUMN geog geography GENERATED ALWAYS AS (geom::geography) STORED;
ALTER TABLE gis.lake_segments  ADD COLUMN geog geography GENERATED ALWAYS AS (geom::geography) STORED;
ALTER TABLE gis.rivers         ADD COLUMN geog geography GENERATED ALWAYS AS (geom::geography) STORED;
ALTER TABLE gis.military       ADD COLUMN geog geography GENERATED ALWAYS AS (geom::geography) STORED;

CREATE INDEX ON gis.coast_segments USING GIST (geog);
CREATE INDEX ON gis.lake_segments  USING GIST (geog);
CREATE INDEX ON gis.rivers         USING GIST (geog);
CREATE INDEX ON gis.military       USING GIST (geog);

ANALYZE gis.coast_segments;
ANALYZE gis.lake_segments;
ANALYZE gis.rivers;
ANALYZE gis.military;

SELECT 'coast_segments=' || count(*) FROM gis.coast_segments
UNION ALL SELECT 'lake_segments='  || count(*) FROM gis.lake_segments
UNION ALL SELECT 'rivers='         || count(*) FROM gis.rivers
UNION ALL SELECT 'military='       || count(*) FROM gis.military;
SQL

echo "==> GIS layers ready."
