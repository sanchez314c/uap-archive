-- Expose military classification to the analytical agent
-- 008_agent_military_views.sql
-- Created: 2026-06-09
--
-- Adds military_relation / military_confidence to agent.v_sightings so the
-- agent can answer the Ross-class question: military-related sightings AND a
-- spatial predicate (near water) in one query. A dedicated convenience view
-- v_military_sightings pre-filters to the headline definition.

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
    s.distance_to_water_km,
    s.water_kind,
    s.distance_to_military_km,
    s.nearest_base_name,
    -- Military classification (see 007_military.sql). 'military-related' headline
    -- = witness_military OR military_activity; near_installation is separate
    -- (largely a population-density proxy).
    s.military_relation,
    s.military_confidence
FROM public.sighting s;

-- Convenience view = the headline "military-related" definition only.
CREATE OR REPLACE VIEW agent.v_military_sightings AS
SELECT * FROM agent.v_sightings
WHERE military_relation IN ('witness_military', 'military_activity');

GRANT SELECT ON agent.v_sightings TO archivist_ro;
GRANT SELECT ON agent.v_military_sightings TO archivist_ro;

COMMIT;
