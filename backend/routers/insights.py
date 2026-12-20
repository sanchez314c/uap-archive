"""Computed insights from the archive corpus."""

from __future__ import annotations

import re

from fastapi import APIRouter, Request
from slowapi import Limiter

from backend.db import get_pool

# spaCy NER mislabels planets, platforms, and abbreviations as PERSON.
# Names must look like real names; known non-persons are dropped outright.
_PERSON_BLOCKLIST = {
    "venus", "mars", "jupiter", "saturn", "mercury", "neptune", "uranus", "pluto",
    "twitter", "facebook", "facebook messenger", "youtube", "instagram", "reddit",
    "tiktok", "linkedin", "google", "wikipedia", "casimir", "mach", "doppler",
    "roswell", "pentagon", "congress", "senate", "navy", "army", "kremlin",
    "main building", "ann rept", "det", "ill", "supt", "sgt", "lt", "col",
    "gen", "maj", "capt", "cmdr", "adm", "hon", "rept", "encl", "atch",
    "ufo", "uap", "usaf", "foia", "cia", "fbi", "nsa", "dia", "dod", "nasa",
    "tic tac", "blue book", "el paso", "las vegas", "los angeles", "new york",
    "new mexico", "fort worth", "san diego", "santa fe", "white house",
    # Common NER false-positive tokens: any name containing one is not a person
    "building", "date", "expiry", "report", "annex", "section", "page",
    "street", "avenue", "road", "room", "office", "department", "division",
    "exhibit", "appendix", "figure", "table", "volume", "registry",
}

_NAME_PATTERN = re.compile(r"^[A-Z][a-zA-Z'’.\-]+(?: [A-Z][a-zA-Z'’.\-]+){1,3}$")


def is_probable_person(name: str) -> bool:
    """Heuristic filter for NER 'person' entities that are actually people.

    Requires 2-4 capitalized tokens (First Last), rejects blocklisted
    non-persons, all-caps acronyms, and digit-bearing strings.
    """
    if not name:
        return False
    cleaned = name.strip()
    if cleaned.lower() in _PERSON_BLOCKLIST:
        return False
    if any(ch.isdigit() for ch in cleaned):
        return False
    if cleaned.isupper():
        return False
    if not _NAME_PATTERN.match(cleaned):
        return False
    # Reject if any single token is blocklisted (e.g. "Lt Col")
    tokens = {t.lower().strip(".") for t in cleaned.split()}
    if tokens & _PERSON_BLOCKLIST:
        return False
    return True


def _get_real_ip(request: Request) -> str:
    cf_ip = request.headers.get("CF-Connecting-IP")
    if cf_ip:
        return cf_ip
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[-1].strip()
    return request.client.host if request.client else "0.0.0.0"


router = APIRouter(prefix="/api/insights", tags=["insights"])

_limiter = Limiter(key_func=_get_real_ip)


@router.get("/computed", summary="Live computed insights from archive data")
@_limiter.limit("10/minute")
async def computed_insights(request: Request):
    pool = get_pool()

    top_entities = await pool.fetch("""
        SELECT e.name, e.entity_type, count(em.id) as mention_count
        FROM entity e JOIN entity_mention em ON e.id = em.entity_id
        GROUP BY e.id, e.name, e.entity_type
        ORDER BY mention_count DESC
        LIMIT 20
    """)

    top_people_raw = await pool.fetch("""
        SELECT e.name, count(em.id) as mentions
        FROM entity e JOIN entity_mention em ON e.id = em.entity_id
        WHERE e.entity_type = 'person'
        GROUP BY e.id, e.name
        ORDER BY mentions DESC
        LIMIT 200
    """)
    top_people = [r for r in top_people_raw if is_probable_person(r["name"])][:10]

    top_orgs = await pool.fetch("""
        SELECT e.name, count(em.id) as mentions
        FROM entity e JOIN entity_mention em ON e.id = em.entity_id
        WHERE e.entity_type = 'organization'
        GROUP BY e.id, e.name
        ORDER BY mentions DESC
        LIMIT 10
    """)

    top_locations = await pool.fetch("""
        SELECT e.name, count(em.id) as mentions
        FROM entity e JOIN entity_mention em ON e.id = em.entity_id
        WHERE e.entity_type = 'location'
        GROUP BY e.id, e.name
        ORDER BY mentions DESC
        LIMIT 10
    """)

    sighting_years = await pool.fetch("""
        SELECT EXTRACT(YEAR FROM date_occurred)::int AS year, count(*) as count
        FROM sighting
        WHERE date_occurred IS NOT NULL AND EXTRACT(YEAR FROM date_occurred) > 1940
        GROUP BY year
        ORDER BY year
    """)

    sighting_shapes = await pool.fetch("""
        SELECT shape, count(*) as count
        FROM sighting
        WHERE shape IS NOT NULL AND shape != ''
        GROUP BY shape
        ORDER BY count DESC
        LIMIT 15
    """)

    top_states = await pool.fetch("""
        SELECT state, count(*) as count
        FROM sighting
        WHERE state IS NOT NULL AND state != ''
        GROUP BY state
        ORDER BY count DESC
        LIMIT 15
    """)

    source_dist = await pool.fetch("""
        SELECT source_slug, asset_type, count(*) as count
        FROM asset
        WHERE source_slug IS NOT NULL
        GROUP BY source_slug, asset_type
        ORDER BY count DESC
        LIMIT 30
    """)

    return {
        "top_entities": [dict(r) for r in top_entities],
        "top_people": [dict(r) for r in top_people],
        "top_organizations": [dict(r) for r in top_orgs],
        "top_locations": [dict(r) for r in top_locations],
        "sighting_by_year": [dict(r) for r in sighting_years],
        "sighting_shapes": [dict(r) for r in sighting_shapes],
        "top_states": [dict(r) for r in top_states],
        "source_distribution": [dict(r) for r in source_dist],
    }
