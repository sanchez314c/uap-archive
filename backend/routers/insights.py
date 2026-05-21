"""Computed insights from the archive corpus."""

from __future__ import annotations

from fastapi import APIRouter

from backend.db import get_pool

router = APIRouter(prefix="/api/insights", tags=["insights"])


@router.get("/computed", summary="Live computed insights from archive data")
async def computed_insights():
    pool = get_pool()

    top_entities = await pool.fetch("""
        SELECT e.name, e.entity_type, count(em.id) as mention_count
        FROM entity e JOIN entity_mention em ON e.id = em.entity_id
        GROUP BY e.id, e.name, e.entity_type
        ORDER BY mention_count DESC
        LIMIT 20
    """)

    top_people = await pool.fetch("""
        SELECT e.name, count(em.id) as mentions
        FROM entity e JOIN entity_mention em ON e.id = em.entity_id
        WHERE e.entity_type = 'person'
        GROUP BY e.id, e.name
        ORDER BY mentions DESC
        LIMIT 10
    """)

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
