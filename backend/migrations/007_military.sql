-- Military classification of sightings
-- 007_military.sql
-- Created: 2026-06-09
--
-- Filled by scripts/14_classify_military.py. Decomposed label so the headline
-- "military-related" stat (witness_military ∪ military_activity) is separable
-- from near_installation (largely a population-density proxy). Versioned +
-- timestamped so re-runs are incremental and audits reference a version.

BEGIN;

ALTER TABLE public.sighting
    ADD COLUMN IF NOT EXISTS military_relation        text,
    ADD COLUMN IF NOT EXISTS military_confidence      real,
    ADD COLUMN IF NOT EXISTS military_evidence        jsonb,
    ADD COLUMN IF NOT EXISTS military_classifier_version text,
    ADD COLUMN IF NOT EXISTS military_classified_at   timestamptz;

-- relation ∈ {witness_military, military_activity, mentions_military,
--             near_installation, none}; enforced by the classifier, checked here.
ALTER TABLE public.sighting
    DROP CONSTRAINT IF EXISTS sighting_military_relation_check;
ALTER TABLE public.sighting
    ADD CONSTRAINT sighting_military_relation_check
    CHECK (military_relation IS NULL OR military_relation IN (
        'witness_military', 'military_activity', 'mentions_military',
        'near_installation', 'none'
    ));

CREATE INDEX IF NOT EXISTS idx_sighting_military_relation
    ON public.sighting (military_relation);

COMMIT;
