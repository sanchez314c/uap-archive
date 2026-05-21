-- UAP Archive: Initial Schema Migration
-- 001_initial_schema.sql
-- Created: 2026-05-21

BEGIN;

-- ============================================================
-- SOURCES (agencies/organizations)
-- ============================================================
CREATE TABLE IF NOT EXISTS source (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    country TEXT DEFAULT 'US',
    url TEXT,
    description TEXT,
    document_count INT DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- ============================================================
-- MAIN ASSET CATALOG
-- ============================================================
CREATE TABLE IF NOT EXISTS asset (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    original_path TEXT NOT NULL,
    canonical_path TEXT,
    filename TEXT NOT NULL,
    file_sha256 TEXT NOT NULL,
    source_id UUID REFERENCES source(id),
    source_slug TEXT,
    asset_type TEXT NOT NULL CHECK (asset_type IN ('pdf', 'video', 'image', 'data', 'html', 'zip', 'markdown', 'text', 'other')),
    doc_type TEXT,
    title TEXT,
    date_estimated DATE,
    date_precision TEXT DEFAULT 'unknown' CHECK (date_precision IN ('exact', 'year', 'decade', 'unknown')),
    file_size_bytes BIGINT NOT NULL,
    page_count INT,
    duration_seconds INT,
    width INT,
    height INT,
    classification TEXT DEFAULT 'unclassified',
    ocr_status TEXT DEFAULT 'pending' CHECK (ocr_status IN ('pending', 'done', 'failed', 'not_applicable')),
    processing_status TEXT DEFAULT 'pending' CHECK (processing_status IN ('pending', 'cataloged', 'processing', 'done', 'failed')),
    summary TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_asset_sha256 ON asset(file_sha256);
CREATE INDEX IF NOT EXISTS idx_asset_source ON asset(source_slug);
CREATE INDEX IF NOT EXISTS idx_asset_type ON asset(asset_type);
CREATE INDEX IF NOT EXISTS idx_asset_date ON asset(date_estimated);

-- ============================================================
-- NARA ZIP ENTRY INDEX
-- ============================================================
CREATE TABLE IF NOT EXISTS nara_zip_entry (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    zip_path TEXT NOT NULL,
    entry_path TEXT NOT NULL,
    compressed_size BIGINT,
    uncompressed_size BIGINT,
    file_type TEXT,
    nara_series TEXT,
    created_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE(zip_path, entry_path)
);

CREATE INDEX IF NOT EXISTS idx_nara_zip ON nara_zip_entry(zip_path);
CREATE INDEX IF NOT EXISTS idx_nara_series ON nara_zip_entry(nara_series);

-- ============================================================
-- DOCUMENT CHUNKS (for search/RAG)
-- ============================================================
CREATE TABLE IF NOT EXISTS chunk (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    asset_id UUID REFERENCES asset(id) ON DELETE CASCADE,
    chunk_index INT NOT NULL,
    text TEXT NOT NULL,
    page_number INT,
    char_start INT,
    char_end INT,
    token_count INT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_chunk_asset ON chunk(asset_id);

-- ============================================================
-- ENTITIES (people, programs, locations, phenomena)
-- ============================================================
CREATE TABLE IF NOT EXISTS entity (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    canonical_name TEXT,
    entity_type TEXT NOT NULL CHECK (entity_type IN ('person', 'organization', 'location', 'program', 'phenomenon', 'technology', 'aircraft', 'base', 'event', 'document')),
    description TEXT,
    aliases TEXT[],
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_entity_name_type ON entity(canonical_name, entity_type);

-- ============================================================
-- ENTITY MENTIONS IN DOCUMENTS
-- ============================================================
CREATE TABLE IF NOT EXISTS entity_mention (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_id UUID REFERENCES entity(id) ON DELETE CASCADE,
    asset_id UUID REFERENCES asset(id) ON DELETE CASCADE,
    chunk_id UUID REFERENCES chunk(id) ON DELETE CASCADE,
    page_number INT,
    char_start INT,
    char_end INT,
    confidence FLOAT DEFAULT 1.0,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_mention_entity ON entity_mention(entity_id);
CREATE INDEX IF NOT EXISTS idx_mention_asset ON entity_mention(asset_id);

-- ============================================================
-- VIDEO TRANSCRIPTS
-- ============================================================
CREATE TABLE IF NOT EXISTS video_transcript (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    asset_id UUID REFERENCES asset(id) ON DELETE CASCADE,
    start_ms INT NOT NULL,
    end_ms INT NOT NULL,
    text TEXT NOT NULL,
    confidence FLOAT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_transcript_asset ON video_transcript(asset_id);

-- ============================================================
-- SIGHTINGS (NUFORC + GEIPAN)
-- ============================================================
CREATE TABLE IF NOT EXISTS sighting (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source TEXT NOT NULL CHECK (source IN ('NUFORC', 'GEIPAN', 'MILITARY', 'OTHER')),
    date_occurred DATE,
    date_reported DATE,
    city TEXT,
    state TEXT,
    country TEXT,
    latitude FLOAT,
    longitude FLOAT,
    shape TEXT,
    duration_text TEXT,
    duration_seconds INT,
    summary TEXT,
    classification TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_sighting_date ON sighting(date_occurred);
CREATE INDEX IF NOT EXISTS idx_sighting_location ON sighting(latitude, longitude);
CREATE INDEX IF NOT EXISTS idx_sighting_source ON sighting(source);
CREATE INDEX IF NOT EXISTS idx_sighting_shape ON sighting(shape);

-- ============================================================
-- UAP PROGRAMS (Blue Book, AATIP, AAWSAP, AARO, etc.)
-- ============================================================
CREATE TABLE IF NOT EXISTS program (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    full_name TEXT,
    agency TEXT,
    start_date DATE,
    end_date DATE,
    status TEXT DEFAULT 'unknown' CHECK (status IN ('active', 'terminated', 'succeeded_by', 'unknown')),
    successor_id UUID REFERENCES program(id),
    description TEXT,
    key_personnel TEXT[],
    budget TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT now()
);

-- ============================================================
-- INSIGHTS (AI-generated analysis)
-- ============================================================
CREATE TABLE IF NOT EXISTS insight (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    insight_type TEXT NOT NULL CHECK (insight_type IN ('pattern', 'contradiction', 'gap', 'cluster', 'timeline_anomaly', 'technology_analysis', 'sighting_cluster')),
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    confidence FLOAT,
    related_asset_ids UUID[],
    related_entity_ids UUID[],
    prompt_hash TEXT,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_insight_hash ON insight(prompt_hash);

-- ============================================================
-- FULL-TEXT SEARCH COLUMNS + INDEXES
-- ============================================================
ALTER TABLE chunk ADD COLUMN IF NOT EXISTS tsv tsvector;
CREATE INDEX IF NOT EXISTS idx_chunk_fts ON chunk USING gin(tsv);

ALTER TABLE asset ADD COLUMN IF NOT EXISTS tsv tsvector;
CREATE INDEX IF NOT EXISTS idx_asset_fts ON asset USING gin(tsv);

-- ============================================================
-- TRIGGER: auto-update updated_at on asset
-- ============================================================
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_asset_updated_at ON asset;
CREATE TRIGGER trg_asset_updated_at
    BEFORE UPDATE ON asset
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();

-- ============================================================
-- TRIGGER: auto-update chunk tsvector
-- ============================================================
CREATE OR REPLACE FUNCTION update_chunk_tsv()
RETURNS TRIGGER AS $$
BEGIN
    NEW.tsv = to_tsvector('english', COALESCE(NEW.text, ''));
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_chunk_tsv ON chunk;
CREATE TRIGGER trg_chunk_tsv
    BEFORE INSERT OR UPDATE OF text ON chunk
    FOR EACH ROW
    EXECUTE FUNCTION update_chunk_tsv();

-- ============================================================
-- TRIGGER: auto-update asset tsvector
-- ============================================================
CREATE OR REPLACE FUNCTION update_asset_tsv()
RETURNS TRIGGER AS $$
BEGIN
    NEW.tsv = to_tsvector('english',
        COALESCE(NEW.title, '') || ' ' ||
        COALESCE(NEW.filename, '') || ' ' ||
        COALESCE(NEW.summary, '') || ' ' ||
        COALESCE(NEW.source_slug, '')
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_asset_tsv ON asset;
CREATE TRIGGER trg_asset_tsv
    BEFORE INSERT OR UPDATE OF title, filename, summary, source_slug ON asset
    FOR EACH ROW
    EXECUTE FUNCTION update_asset_tsv();

-- ============================================================
-- SEED: source table with all known agencies/organizations
-- ============================================================
INSERT INTO source (slug, name, country, url, description) VALUES
    -- US Government
    ('AARO', 'All-domain Anomaly Resolution Office', 'US', 'https://www.aaro.mil/', 'DoD office for UAP investigation, successor to UAPTF'),
    ('CIA', 'Central Intelligence Agency', 'US', 'https://www.cia.gov/', 'Foreign intelligence service, released UFO files via FOIA and Reading Room'),
    ('DIA', 'Defense Intelligence Agency', 'US', 'https://www.dia.mil/', 'DoD combat support agency, AAWSAP/AATIP oversight'),
    ('DNI', 'Office of the Director of National Intelligence', 'US', 'https://www.dni.gov/', 'IC oversight, published UAP preliminary assessment and annual reports'),
    ('DOD', 'Department of Defense', 'US', 'https://www.defense.gov/', 'UAP policy, released Navy videos, AARO parent org'),
    ('DOD-IG', 'Department of Defense Inspector General', 'US', 'https://www.dodig.mil/', 'DoD oversight, audited UAP reporting and AARO operations'),
    ('DOE', 'Department of Energy', 'US', 'https://www.energy.gov/', 'Nuclear site UAP incidents, NNSA facility reports'),
    ('DTIC', 'Defense Technical Information Center', 'US', 'https://discover.dtic.mil/', 'DoD research repository, AAWSAP/DIRD papers and technical reports'),
    ('FAA', 'Federal Aviation Administration', 'US', 'https://www.faa.gov/', 'Pilot UAP reports, radar data, near-miss incidents'),
    ('FBI', 'Federal Bureau of Investigation', 'US', 'https://vault.fbi.gov/', 'Domestic UAP investigations, The Vault FOIA releases'),
    ('NASA', 'National Aeronautics and Space Administration', 'US', 'https://www.nasa.gov/', 'UAP independent study team, mission transcripts with anomalous observations'),
    ('NARA', 'National Archives and Records Administration', 'US', 'https://www.archives.gov/', 'Project Blue Book records, historical military UFO files, textual and microfilm'),
    ('NAVY', 'United States Navy', 'US', 'https://www.navy.mil/', 'Navy FOIA releases, UAP encounter reports, pilot debriefs'),
    ('NOAA', 'National Oceanic and Atmospheric Administration', 'US', 'https://www.noaa.gov/', 'Atmospheric and ocean anomaly data, satellite observations'),
    ('NRC', 'Nuclear Regulatory Commission', 'US', 'https://www.nrc.gov/', 'UAP incidents near nuclear facilities, event notifications'),
    ('NRO', 'National Reconnaissance Office', 'US', 'https://www.nro.gov/', 'Satellite imagery, classified UAP observation platforms'),
    ('NSA', 'National Security Agency', 'US', 'https://www.nsa.gov/', 'SIGINT UAP intercepts, declassified UFO documents'),
    ('CBP', 'Customs and Border Protection', 'US', 'https://www.cbp.gov/', 'Border UAP encounters, infrared video captures'),
    ('GAO', 'Government Accountability Office', 'US', 'https://www.gao.gov/', 'Congressional audits of UAP programs and spending'),

    -- Congressional
    ('CONGRESS', 'United States Congress', 'US', 'https://www.congress.gov/', 'Hearings, legislation (UAPDA, Schumer amendment), CRS reports'),

    -- International
    ('UK-MOD', 'UK Ministry of Defence', 'GB', 'https://www.gov.uk/government/organisations/ministry-of-defence', 'Condign Report, Nick Pope era files, declassified UK sighting records'),
    ('AU-NAA', 'National Archives of Australia', 'AU', 'https://www.naa.gov.au/', 'RAAF UFO files, Westall incident docs, Australian sighting records'),
    ('GEIPAN', 'Groupe d''Etudes et d''Informations sur les Phenomenes Aerospatiaux Non-identifies', 'FR', 'https://www.cnes.fr/fr/geipan', 'French official UAP investigation unit under CNES, A/B/C/D classification'),
    ('NZ-DEFENCE', 'New Zealand Defence Force', 'NZ', 'https://www.nzdf.mil.nz/', 'Declassified NZ military UFO sighting reports'),
    ('CANADA', 'Government of Canada', 'CA', 'https://www.canada.ca/', 'Canadian UAP records, Project Magnet, Project Second Storey'),

    -- Academic/Think Tank
    ('ARXIV', 'arXiv Preprint Server', 'INT', 'https://arxiv.org/', 'Academic preprints on UAP physics, propulsion theory, observational analysis'),
    ('HARVARD', 'Harvard University', 'US', 'https://www.harvard.edu/', 'Galileo Project, Avi Loeb research, academic UAP studies'),
    ('NDU', 'National Defense University', 'US', 'https://www.ndu.edu/', 'Military strategic analysis, defense policy papers on UAP'),
    ('RAND', 'RAND Corporation', 'US', 'https://www.rand.com/', 'Defense policy research, historical UAP analysis papers'),
    ('SOL-FOUNDATION', 'Sol Foundation', 'US', 'https://thesolfoundation.org/', 'UAP academic symposium, peer-reviewed research, policy recommendations'),
    ('SCU', 'Scientific Coalition for UAP Studies', 'US', 'https://www.explorescu.org/', 'Scientific analysis of UAP cases, technical papers, data collection'),

    -- Archives/Media
    ('BLACKVAULT', 'The Black Vault', 'US', 'https://www.theblackvault.com/', 'Largest private FOIA archive, John Greenewald, CIA/FBI/DoD document collections'),
    ('ARCHIVE-ORG', 'Internet Archive', 'INT', 'https://archive.org/', 'Wayback Machine captures, preserved UAP documents and websites'),
    ('DVIDS', 'Defense Visual Information Distribution Service', 'US', 'https://www.dvidshub.net/', 'Official DoD media, UAP briefing videos, press conference footage'),
    ('NUFORC', 'National UFO Reporting Center', 'US', 'https://nuforc.org/', 'Civilian sighting database, Peter Davenport, 100k+ reports'),
    ('MUCKROCK', 'MuckRock', 'US', 'https://www.muckrock.com/', 'FOIA request platform, crowdsourced UAP document releases'),
    ('WIKILEAKS', 'WikiLeaks', 'INT', 'https://wikileaks.org/', 'Diplomatic cables mentioning UAP, leaked classified references'),

    -- Programs
    ('PURSUE', 'PURSUE UAP Files', 'US', 'https://war.gov/', 'war.gov FOIA release of military UAP encounter documents and media'),

    -- Other
    ('FEDERAL-REGISTER', 'Federal Register', 'US', 'https://www.federalregister.gov/', 'Official rules, notices, and executive orders related to UAP policy'),
    ('DOCUMENTCLOUD', 'DocumentCloud', 'INT', 'https://www.documentcloud.org/', 'Document hosting platform used by journalists for UAP FOIA releases'),

    -- Mixed/multi-source catch-all
    ('MIXED', 'Multiple/Unattributed Sources', 'INT', NULL, 'Files from multiple or unidentified sources, pending attribution')
ON CONFLICT (slug) DO NOTHING;

COMMIT;
