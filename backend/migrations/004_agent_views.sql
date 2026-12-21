-- Analytical query agent: read-only role + curated views
-- 004_agent_views.sql
-- Created: 2026-06-09
--
-- Gives the LLM-driven SQL tool a hardened, least-privilege surface:
--   * role `archivist_ro` can ONLY see the `agent.*` views (no base tables,
--     no monitor/IP tables, no filesystem paths), read-only, resource-capped.
--   * views normalize known data defects (GEIPAN country) and expose only
--     curated columns so a future ALTER TABLE can't silently leak a new field.
--
-- The role password is injected at apply time via psql -v ro_pw=...
-- (kept out of source). Re-runnable.

-- ── Read-only role (idempotent) ───────────────────────────────────────────────
-- Role DDL is cluster-global, kept outside the transaction. \gexec runs the
-- CREATE only when the role is absent; the password is (re)set unconditionally.
-- psql interpolates :'ro_pw' here because it is NOT inside a dollar-quoted block.
SELECT 'CREATE ROLE archivist_ro LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'archivist_ro')
\gexec

ALTER ROLE archivist_ro LOGIN PASSWORD :'ro_pw';

-- Hardening: survives any session, enforced by the server not the app.
ALTER ROLE archivist_ro SET statement_timeout = '5s';
ALTER ROLE archivist_ro SET work_mem = '32MB';
ALTER ROLE archivist_ro SET temp_file_limit = '100MB';
ALTER ROLE archivist_ro SET idle_in_transaction_session_timeout = '10s';
ALTER ROLE archivist_ro SET default_transaction_read_only = on;
ALTER ROLE archivist_ro SET search_path = agent;
ALTER ROLE archivist_ro CONNECTION LIMIT 4;

BEGIN;

-- ── Curated schema ────────────────────────────────────────────────────────────
CREATE SCHEMA IF NOT EXISTS agent;

-- Lock the schema down: revoke public, grant the ro role usage only.
REVOKE ALL ON SCHEMA agent FROM PUBLIC;
GRANT USAGE ON SCHEMA agent TO archivist_ro;

-- ── v_sightings ───────────────────────────────────────────────────────────────
-- Explicit columns only. country_norm fixes GEIPAN holding French departments
-- (Ain, Gironde, ...) instead of a country code. has_coords/has_text let the
-- agent state denominators and exclusions honestly.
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
    (s.metadata ? 'full_text')                        AS has_text
FROM public.sighting s;

-- ── v_documents ───────────────────────────────────────────────────────────────
-- No original_path / canonical_path (filesystem layout stays private).
CREATE OR REPLACE VIEW agent.v_documents AS
SELECT
    a.id,
    a.title,
    a.source_slug,
    a.asset_type,
    a.doc_type,
    a.date_estimated                                  AS date,
    EXTRACT(YEAR FROM a.date_estimated)::int          AS year,
    a.page_count,
    a.classification
FROM public.asset a
WHERE a.asset_type = 'pdf';

-- Views are owned by postgres; archivist_ro reads through them (security_invoker
-- off by default) without any grant on the underlying public tables.
GRANT SELECT ON agent.v_sightings TO archivist_ro;
GRANT SELECT ON agent.v_documents TO archivist_ro;

COMMIT;
