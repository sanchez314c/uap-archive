-- Spatial enrichment: geography point + precomputed distance columns
-- 005_spatial.sql
-- Created: 2026-06-09
--
-- Requires: PostGIS (CREATE EXTENSION postgis) and schema `gis`.
-- Distances are filled by scripts/13_enrich_distances.py after the GIS layers
-- are imported by scripts/12_import_gis_layers.sh. Columns are nullable so the
-- migration is safe to apply before any enrichment runs.

BEGIN;

-- Geography point, generated from existing lat/lon. NULL for rows without
-- coordinates. ST_MakePoint/ST_SetSRID/::geography are all immutable, so this
-- is a valid STORED generated column.
ALTER TABLE public.sighting
    ADD COLUMN IF NOT EXISTS geog geography(Point, 4326)
    GENERATED ALWAYS AS (
        CASE
            WHEN latitude IS NOT NULL AND longitude IS NOT NULL
            THEN ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
        END
    ) STORED;

CREATE INDEX IF NOT EXISTS idx_sighting_geog ON public.sighting USING GIST (geog);

-- Precomputed nearest-feature distances (km). water_kind in (ocean|lake|river).
ALTER TABLE public.sighting
    ADD COLUMN IF NOT EXISTS distance_to_water_km    double precision,
    ADD COLUMN IF NOT EXISTS water_kind              text,
    ADD COLUMN IF NOT EXISTS distance_to_military_km double precision,
    ADD COLUMN IF NOT EXISTS nearest_base_name       text;

-- B-tree indexes so map/query filters on the thresholds are fast.
CREATE INDEX IF NOT EXISTS idx_sighting_water_km ON public.sighting (distance_to_water_km);
CREATE INDEX IF NOT EXISTS idx_sighting_military_km ON public.sighting (distance_to_military_km);

COMMIT;
