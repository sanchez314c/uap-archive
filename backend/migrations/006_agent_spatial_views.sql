-- Expose spatial enrichment columns to the analytical agent
-- 006_agent_spatial_views.sql
-- Created: 2026-06-09
--
-- Adds distance_to_water_km / water_kind / distance_to_military_km /
-- nearest_base_name to agent.v_sightings so the agent can answer spatial
-- aggregate questions. CREATE OR REPLACE keeps the leading columns identical
-- and appends the new ones.

BEGIN;

CREATE OR REPLACE VIEW agent.v_sightings AS
SELECT
    s.id,
    s.source,
    s.date_occurred                                   AS date,
    EXTRACT(YEAR FROM s.date_occurred)::int            AS year,
    s.city,
    s.state,
    CASE
        WHEN s.source = 'GEIPAN' THEN 'FR'
        ELSE COALESCE(s.country, 'US')
    END                                               AS country_norm,
    s.latitude,
    s.longitude,
    s.shape,
    s.duration_seconds,
    (s.latitude IS NOT NULL AND s.longitude IS NOT NULL) AS has_coords,
    (s.metadata ? 'full_text')                        AS has_text,
    -- Spatial enrichment (NULL where not geocoded; military NULL for non-US)
    s.distance_to_water_km,
    s.water_kind,
    s.distance_to_military_km,
    s.nearest_base_name
FROM public.sighting s;

GRANT SELECT ON agent.v_sightings TO archivist_ro;

COMMIT;
