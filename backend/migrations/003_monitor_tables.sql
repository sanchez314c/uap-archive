-- Monitor: request persistence + IP intelligence cache
-- 003_monitor_tables.sql
-- Created: 2026-05-28

BEGIN;

CREATE TABLE IF NOT EXISTS monitor_request (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    ip INET NOT NULL,
    method TEXT NOT NULL,
    path TEXT NOT NULL,
    status SMALLINT NOT NULL,
    duration_ms REAL,
    user_agent TEXT,
    country TEXT,
    flag TEXT
);

CREATE INDEX IF NOT EXISTS idx_monreq_ip_ts ON monitor_request (ip, ts DESC);
CREATE INDEX IF NOT EXISTS idx_monreq_ts ON monitor_request (ts DESC);
CREATE INDEX IF NOT EXISTS idx_monreq_flagged ON monitor_request (ip, ts DESC) WHERE flag IS NOT NULL;

CREATE TABLE IF NOT EXISTS monitor_ip_intel (
    ip INET PRIMARY KEY,
    first_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
    total_requests INT DEFAULT 0,
    total_threats INT DEFAULT 0,

    rdns TEXT,

    city TEXT,
    region TEXT,
    country TEXT,
    country_code TEXT,
    lat REAL,
    lon REAL,
    timezone TEXT,
    isp TEXT,
    org TEXT,
    as_number TEXT,
    as_name TEXT,

    is_mobile BOOLEAN,
    is_proxy BOOLEAN,
    is_hosting BOOLEAN,
    is_tor BOOLEAN,
    is_vpn BOOLEAN,
    is_bot BOOLEAN,

    whois_netname TEXT,
    whois_description TEXT,
    whois_country TEXT,
    whois_range TEXT,
    whois_abuse_contact TEXT,
    whois_raw JSONB,

    abuse_confidence_score INT,
    abuse_total_reports INT,
    abuse_last_reported TIMESTAMPTZ,

    threat_level TEXT CHECK (threat_level IN ('clean', 'low', 'medium', 'high', 'critical')),
    threat_reasons TEXT[],

    top_paths JSONB,
    user_agents JSONB,
    status_distribution JSONB,
    hourly_pattern JSONB,
    request_rate_per_min REAL,

    enriched_at TIMESTAMPTZ,
    enrichment_version INT DEFAULT 1,
    raw_intel JSONB
);

COMMIT;
