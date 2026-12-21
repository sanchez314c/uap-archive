"""IP intelligence enrichment: multi-layer OSINT for inbound IPs.

Layer 1 (free, no key): reverse DNS, ip-api.com geolocation, WHOIS
Layer 2 (free, key required): AbuseIPDB, GreyNoise, Shodan
Layer 3 (local): behavioral analysis from monitor_request table
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import socket
from datetime import datetime, timedelta, timezone

import httpx

from backend.db import get_pool

log = logging.getLogger(__name__)

_ENRICHMENT_TTL = timedelta(hours=24)
_HTTP_TIMEOUT = 5.0
_GEO_SEMAPHORE = asyncio.Semaphore(40)

ABUSEIPDB_KEY = os.environ.get("ABUSEIPDB_API_KEY", "")
GREYNOISE_KEY = os.environ.get("GREYNOISE_API_KEY", "")
SHODAN_KEY = os.environ.get("SHODAN_API_KEY", "")


async def get_or_enrich_ip(ip: str) -> dict:
    """Return full intel for an IP. Uses cache if fresh, otherwise enriches."""
    pool = get_pool()

    row = await pool.fetchrow("SELECT * FROM monitor_ip_intel WHERE ip = $1::inet", ip)

    if row and row["enriched_at"]:
        age = datetime.now(timezone.utc) - row["enriched_at"]
        if age < _ENRICHMENT_TTL:
            return _serialize_intel(dict(row))

    intel = await _enrich_ip(ip)
    return _serialize_intel(intel)


_JSONB_FIELDS = frozenset(
    {
        "top_paths",
        "user_agents",
        "status_distribution",
        "hourly_pattern",
        "whois_raw",
        "raw_intel",
    }
)


def _serialize_intel(d: dict) -> dict:
    """Convert non-JSON-serializable types for API response.

    asyncpg returns JSONB columns as raw strings (no codec configured),
    so decode them back to native Python objects here.
    """
    out = {}
    for k, v in d.items():
        if isinstance(v, datetime):
            out[k] = v.isoformat()
        elif hasattr(v, "packed"):
            out[k] = str(v)
        elif k in _JSONB_FIELDS and isinstance(v, str):
            try:
                out[k] = json.loads(v)
            except (json.JSONDecodeError, TypeError):
                out[k] = v
        else:
            out[k] = v
    return out


async def get_ip_requests(ip: str, limit: int = 500) -> list[dict]:
    """Fetch recent requests for this IP from the DB."""
    pool = get_pool()
    rows = await pool.fetch(
        """SELECT ts, method, path, status, duration_ms, user_agent, country, flag
           FROM monitor_request
           WHERE ip = $1::inet
           ORDER BY ts DESC
           LIMIT $2""",
        ip,
        limit,
    )
    return [
        {
            "ts": r["ts"].isoformat() if r["ts"] else None,
            "method": r["method"],
            "path": r["path"],
            "status": r["status"],
            "ms": round(r["duration_ms"], 1) if r["duration_ms"] else 0,
            "ua": r["user_agent"] or "",
            "country": r["country"] or "",
            "flag": r["flag"],
        }
        for r in rows
    ]


async def _enrich_ip(ip: str) -> dict:
    """Run all enrichment layers and upsert results."""
    layer1_tasks = [
        _resolve_rdns(ip),
        _geolocate(ip),
        _whois_lookup(ip),
    ]

    layer2_tasks = []
    if ABUSEIPDB_KEY:
        layer2_tasks.append(_abuseipdb_check(ip))
    if GREYNOISE_KEY:
        layer2_tasks.append(_greynoise_check(ip))
    if SHODAN_KEY:
        layer2_tasks.append(_shodan_check(ip))

    all_results = await asyncio.gather(
        *layer1_tasks, *layer2_tasks, return_exceptions=True
    )

    rdns_result = all_results[0] if not isinstance(all_results[0], Exception) else {}
    geo_result = all_results[1] if not isinstance(all_results[1], Exception) else {}
    whois_result = all_results[2] if not isinstance(all_results[2], Exception) else {}

    abuse_result = {}
    greynoise_result = {}
    shodan_result = {}

    idx = 3
    if ABUSEIPDB_KEY:
        abuse_result = (
            all_results[idx] if not isinstance(all_results[idx], Exception) else {}
        )
        idx += 1
    if GREYNOISE_KEY:
        greynoise_result = (
            all_results[idx] if not isinstance(all_results[idx], Exception) else {}
        )
        idx += 1
    if SHODAN_KEY:
        shodan_result = (
            all_results[idx] if not isinstance(all_results[idx], Exception) else {}
        )

    behavioral = await _behavioral_analysis(ip)

    threat_level, threat_reasons = _compute_threat_level(
        geo_result, abuse_result, greynoise_result, behavioral
    )

    raw_intel = {}
    if geo_result:
        raw_intel["geo"] = geo_result
    if whois_result.get("raw"):
        raw_intel["whois"] = whois_result["raw"]
    if abuse_result:
        raw_intel["abuseipdb"] = abuse_result
    if greynoise_result:
        raw_intel["greynoise"] = greynoise_result
    if shodan_result:
        raw_intel["shodan"] = shodan_result

    intel = {
        "ip": ip,
        "rdns": rdns_result.get("rdns"),
        "city": geo_result.get("city"),
        "region": geo_result.get("regionName"),
        "country": geo_result.get("country"),
        "country_code": geo_result.get("countryCode"),
        "lat": geo_result.get("lat"),
        "lon": geo_result.get("lon"),
        "timezone": geo_result.get("timezone"),
        "isp": geo_result.get("isp"),
        "org": geo_result.get("org"),
        "as_number": _extract_asn(geo_result.get("as", "")),
        "as_name": _extract_as_name(geo_result.get("as", "")),
        "is_mobile": geo_result.get("mobile", False),
        "is_proxy": geo_result.get("proxy", False),
        "is_hosting": geo_result.get("hosting", False),
        "is_tor": abuse_result.get("is_tor", False),
        "is_vpn": False,
        "is_bot": behavioral.get("is_bot", False),
        "whois_netname": whois_result.get("netname"),
        "whois_description": whois_result.get("description"),
        "whois_country": whois_result.get("country"),
        "whois_range": whois_result.get("range"),
        "whois_abuse_contact": whois_result.get("abuse_contact"),
        "whois_raw": whois_result.get("raw"),
        "abuse_confidence_score": abuse_result.get("abuse_confidence_score"),
        "abuse_total_reports": abuse_result.get("total_reports"),
        "abuse_last_reported": abuse_result.get("last_reported_at"),
        "threat_level": threat_level,
        "threat_reasons": threat_reasons,
        "top_paths": behavioral.get("top_paths", []),
        "user_agents": behavioral.get("user_agents", []),
        "status_distribution": behavioral.get("status_distribution", {}),
        "hourly_pattern": behavioral.get("hourly_pattern", [0] * 24),
        "request_rate_per_min": behavioral.get("request_rate_per_min", 0),
        "total_requests": behavioral.get("total_requests", 0),
        "total_threats": behavioral.get("total_threats", 0),
        "first_seen": behavioral.get("first_seen"),
        "last_seen": behavioral.get("last_seen"),
        "raw_intel": raw_intel,
    }

    await _upsert_intel(ip, intel)
    return intel


async def _resolve_rdns(ip: str) -> dict:
    loop = asyncio.get_event_loop()
    try:
        result = await asyncio.wait_for(
            loop.run_in_executor(None, socket.gethostbyaddr, ip),
            timeout=3.0,
        )
        return {"rdns": result[0]}
    except Exception:
        return {}


async def _geolocate(ip: str) -> dict:
    async with _GEO_SEMAPHORE:
        async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT) as client:
            resp = await client.get(
                f"http://ip-api.com/json/{ip}",
                params={"fields": "66846719"},
            )
            if resp.status_code == 200:
                data = resp.json()
                if data.get("status") == "success":
                    return data
    return {}


async def _whois_lookup(ip: str) -> dict:
    loop = asyncio.get_event_loop()
    try:
        result = await asyncio.wait_for(
            loop.run_in_executor(None, _sync_whois, ip),
            timeout=20.0,
        )
        return result
    except Exception as e:
        log.warning("WHOIS failed for %s: %s", ip, e)
        return {}


def _sync_whois(ip: str) -> dict:
    try:
        from ipwhois import IPWhois

        obj = IPWhois(ip)
        result = obj.lookup_rdap(depth=1)

        net = result.get("network", {})
        netname = net.get("name")
        cidr_range = net.get("cidr")
        country = net.get("country")

        asn_desc = result.get("asn_description", "")
        if not country and asn_desc and ", " in asn_desc:
            country = asn_desc.rsplit(", ", 1)[-1]

        description = asn_desc or netname

        start = net.get("start_address", "")
        end = net.get("end_address", "")
        if start and end and not cidr_range:
            cidr_range = f"{start} - {end}"

        abuse_contact = None
        registrant_address = None
        for obj_key in result.get("objects", {}):
            obj_data = result["objects"][obj_key]
            contact = obj_data.get("contact", {})
            if not contact:
                continue
            if not abuse_contact:
                for email_entry in contact.get("email") or []:
                    if isinstance(email_entry, dict):
                        abuse_contact = email_entry.get("value")
                    elif isinstance(email_entry, str):
                        abuse_contact = email_entry
                    if abuse_contact:
                        break
            if not registrant_address:
                for addr in contact.get("address") or []:
                    if isinstance(addr, dict) and addr.get("value"):
                        registrant_address = addr["value"].replace("\n", ", ")[:200]
                        break

        raw_trimmed = {
            "asn": result.get("asn"),
            "asn_description": asn_desc,
            "asn_registry": result.get("asn_registry"),
            "network_name": netname,
            "network_cidr": cidr_range,
            "network_country": country,
            "registrant_address": registrant_address,
        }

        return {
            "netname": netname,
            "description": str(description)[:200] if description else None,
            "country": country,
            "range": cidr_range,
            "abuse_contact": abuse_contact,
            "raw": raw_trimmed,
        }
    except Exception as e:
        log.warning("WHOIS (ipwhois) failed for %s: %s", ip, e, exc_info=True)
        return {}


async def _abuseipdb_check(ip: str) -> dict:
    async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT) as client:
        resp = await client.get(
            "https://api.abuseipdb.com/api/v2/check",
            params={"ipAddress": ip, "maxAgeInDays": "90"},
            headers={
                "Key": ABUSEIPDB_KEY,
                "Accept": "application/json",
            },
        )
        if resp.status_code == 200:
            data = resp.json().get("data", {})
            return {
                "abuse_confidence_score": data.get("abuseConfidenceScore", 0),
                "total_reports": data.get("totalReports", 0),
                "last_reported_at": data.get("lastReportedAt"),
                "usage_type": data.get("usageType"),
                "is_tor": data.get("isTor", False),
                "is_whitelisted": data.get("isWhitelisted", False),
                "isp": data.get("isp"),
                "domain": data.get("domain"),
            }
    return {}


async def _greynoise_check(ip: str) -> dict:
    async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT) as client:
        resp = await client.get(
            f"https://api.greynoise.io/v3/community/{ip}",
            headers={
                "key": GREYNOISE_KEY,
                "Accept": "application/json",
            },
        )
        if resp.status_code == 200:
            data = resp.json()
            return {
                "classification": data.get("classification"),
                "name": data.get("name"),
                "noise": data.get("noise", False),
                "riot": data.get("riot", False),
                "link": data.get("link"),
            }
    return {}


async def _shodan_check(ip: str) -> dict:
    async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT) as client:
        resp = await client.get(
            f"https://api.shodan.io/shodan/host/{ip}",
            params={"key": SHODAN_KEY},
        )
        if resp.status_code == 200:
            data = resp.json()
            ports = data.get("ports", [])
            vulns = data.get("vulns", [])
            services = []
            for svc in data.get("data", [])[:20]:
                services.append(
                    {
                        "port": svc.get("port"),
                        "transport": svc.get("transport"),
                        "product": svc.get("product"),
                        "version": svc.get("version"),
                    }
                )
            return {
                "ports": ports,
                "vulns": vulns,
                "services": services,
                "os": data.get("os"),
                "hostnames": data.get("hostnames", []),
                "last_update": data.get("last_update"),
            }
    return {}


async def _behavioral_analysis(ip: str) -> dict:
    pool = get_pool()

    summary = await pool.fetchrow(
        """SELECT
               count(*) AS total,
               count(*) FILTER (WHERE flag IS NOT NULL) AS threats,
               min(ts) AS first_seen,
               max(ts) AS last_seen
           FROM monitor_request
           WHERE ip = $1::inet""",
        ip,
    )

    if not summary or summary["total"] == 0:
        return {
            "total_requests": 0,
            "total_threats": 0,
            "top_paths": [],
            "user_agents": [],
            "status_distribution": {},
            "hourly_pattern": [0] * 24,
            "request_rate_per_min": 0,
            "is_bot": False,
        }

    paths = await pool.fetch(
        """SELECT path, count(*) AS cnt
           FROM monitor_request
           WHERE ip = $1::inet
           GROUP BY path
           ORDER BY cnt DESC
           LIMIT 20""",
        ip,
    )

    agents = await pool.fetch(
        """SELECT user_agent, count(*) AS cnt
           FROM monitor_request
           WHERE ip = $1::inet AND user_agent IS NOT NULL AND user_agent != ''
           GROUP BY user_agent
           ORDER BY cnt DESC
           LIMIT 10""",
        ip,
    )

    statuses = await pool.fetch(
        """SELECT status, count(*) AS cnt
           FROM monitor_request
           WHERE ip = $1::inet
           GROUP BY status
           ORDER BY status""",
        ip,
    )

    hourly = await pool.fetch(
        """SELECT extract(hour FROM ts)::int AS hr, count(*) AS cnt
           FROM monitor_request
           WHERE ip = $1::inet
           GROUP BY hr
           ORDER BY hr""",
        ip,
    )

    hourly_pattern = [0] * 24
    for r in hourly:
        hourly_pattern[r["hr"]] = r["cnt"]

    total = summary["total"]
    first_seen = summary["first_seen"]
    last_seen = summary["last_seen"]

    rate = 0.0
    if first_seen and last_seen and first_seen != last_seen:
        span_minutes = (last_seen - first_seen).total_seconds() / 60
        if span_minutes > 0:
            rate = round(total / span_minutes, 2)

    ua_list = [{"ua": r["user_agent"], "count": r["cnt"]} for r in agents]
    is_bot = any(
        kw in (ua_list[0]["ua"].lower() if ua_list else "")
        for kw in [
            "bot",
            "crawler",
            "spider",
            "scraper",
            "curl",
            "wget",
            "python-requests",
        ]
    )

    return {
        "total_requests": total,
        "total_threats": summary["threats"],
        "first_seen": first_seen,
        "last_seen": last_seen,
        "top_paths": [{"path": r["path"], "count": r["cnt"]} for r in paths],
        "user_agents": ua_list,
        "status_distribution": {str(r["status"]): r["cnt"] for r in statuses},
        "hourly_pattern": hourly_pattern,
        "request_rate_per_min": rate,
        "is_bot": is_bot,
    }


def _compute_threat_level(
    geo: dict, abuse: dict, greynoise: dict, behavioral: dict
) -> tuple[str, list[str]]:
    score = 0
    reasons = []

    abuse_score = abuse.get("abuse_confidence_score", 0)
    if abuse_score and abuse_score > 75:
        score += 3
        reasons.append(f"AbuseIPDB confidence {abuse_score}%")
    elif abuse_score and abuse_score > 50:
        score += 2
        reasons.append(f"AbuseIPDB confidence {abuse_score}%")
    elif abuse_score and abuse_score > 25:
        score += 1
        reasons.append(f"AbuseIPDB confidence {abuse_score}%")

    if geo.get("proxy"):
        score += 1
        reasons.append("Proxy detected")
    if geo.get("hosting"):
        score += 1
        reasons.append("Hosting/datacenter IP")
    if abuse.get("is_tor"):
        score += 2
        reasons.append("Tor exit node")

    gn_class = greynoise.get("classification")
    if gn_class == "malicious":
        score += 3
        reasons.append(f"GreyNoise: malicious ({greynoise.get('name', 'unknown')})")
    elif gn_class == "benign":
        score -= 1

    threat_count = behavioral.get("total_threats", 0)
    if threat_count > 10:
        score += 2
        reasons.append(f"{threat_count} threat flags from our detection")
    elif threat_count > 3:
        score += 1
        reasons.append(f"{threat_count} threat flags from our detection")

    rate = behavioral.get("request_rate_per_min", 0)
    if rate > 30:
        score += 1
        reasons.append(f"High request rate: {rate:.0f}/min")

    if behavioral.get("is_bot"):
        reasons.append("Bot user-agent detected")

    if score >= 5:
        level = "critical"
    elif score >= 3:
        level = "high"
    elif score >= 2:
        level = "medium"
    elif score >= 1:
        level = "low"
    else:
        level = "clean"

    return level, reasons


def _extract_asn(as_str: str) -> str | None:
    if not as_str:
        return None
    parts = as_str.split(" ", 1)
    return parts[0] if parts else None


def _extract_as_name(as_str: str) -> str | None:
    if not as_str:
        return None
    parts = as_str.split(" ", 1)
    return parts[1] if len(parts) > 1 else None


def _to_datetime(val) -> datetime | None:
    """Convert a value to datetime for asyncpg. Handles str, datetime, or None."""
    if val is None:
        return None
    if isinstance(val, datetime):
        return val
    if isinstance(val, str):
        try:
            from datetime import datetime as dt

            return dt.fromisoformat(val.replace("Z", "+00:00"))
        except (ValueError, TypeError):
            return None
    return None


async def _upsert_intel(ip: str, intel: dict) -> None:
    pool = get_pool()
    await pool.execute(
        """INSERT INTO monitor_ip_intel (
               ip, first_seen, last_seen, total_requests, total_threats,
               rdns, city, region, country, country_code, lat, lon, timezone,
               isp, org, as_number, as_name,
               is_mobile, is_proxy, is_hosting, is_tor, is_vpn, is_bot,
               whois_netname, whois_description, whois_country, whois_range,
               whois_abuse_contact, whois_raw,
               abuse_confidence_score, abuse_total_reports, abuse_last_reported,
               threat_level, threat_reasons,
               top_paths, user_agents, status_distribution, hourly_pattern,
               request_rate_per_min, enriched_at, raw_intel
           ) VALUES (
               $1::inet, COALESCE($2, now()), COALESCE($3, now()), $4, $5,
               $6, $7, $8, $9, $10, $11, $12, $13,
               $14, $15, $16, $17,
               $18, $19, $20, $21, $22, $23,
               $24, $25, $26, $27,
               $28, $29,
               $30, $31, $32,
               $33, $34,
               $35, $36, $37, $38,
               $39, now(), $40
           )
           ON CONFLICT (ip) DO UPDATE SET
               last_seen = COALESCE($3, now()),
               total_requests = $4,
               total_threats = $5,
               rdns = $6,
               city = $7, region = $8, country = $9, country_code = $10,
               lat = $11, lon = $12, timezone = $13,
               isp = $14, org = $15, as_number = $16, as_name = $17,
               is_mobile = $18, is_proxy = $19, is_hosting = $20,
               is_tor = $21, is_vpn = $22, is_bot = $23,
               whois_netname = $24, whois_description = $25,
               whois_country = $26, whois_range = $27,
               whois_abuse_contact = $28, whois_raw = $29,
               abuse_confidence_score = $30, abuse_total_reports = $31,
               abuse_last_reported = $32,
               threat_level = $33, threat_reasons = $34,
               top_paths = $35, user_agents = $36,
               status_distribution = $37, hourly_pattern = $38,
               request_rate_per_min = $39,
               enriched_at = now(),
               raw_intel = $40""",
        ip,
        _to_datetime(intel.get("first_seen")),
        _to_datetime(intel.get("last_seen")),
        intel.get("total_requests", 0),
        intel.get("total_threats", 0),
        intel.get("rdns"),
        intel.get("city"),
        intel.get("region"),
        intel.get("country"),
        intel.get("country_code"),
        intel.get("lat"),
        intel.get("lon"),
        intel.get("timezone"),
        intel.get("isp"),
        intel.get("org"),
        intel.get("as_number"),
        intel.get("as_name"),
        intel.get("is_mobile", False),
        intel.get("is_proxy", False),
        intel.get("is_hosting", False),
        intel.get("is_tor", False),
        intel.get("is_vpn", False),
        intel.get("is_bot", False),
        intel.get("whois_netname"),
        intel.get("whois_description"),
        intel.get("whois_country"),
        intel.get("whois_range"),
        intel.get("whois_abuse_contact"),
        json.dumps(intel.get("whois_raw")) if intel.get("whois_raw") else None,
        intel.get("abuse_confidence_score"),
        intel.get("abuse_total_reports"),
        _to_datetime(intel.get("abuse_last_reported")),
        intel.get("threat_level"),
        intel.get("threat_reasons", []),
        json.dumps(intel.get("top_paths", [])),
        json.dumps(intel.get("user_agents", [])),
        json.dumps(intel.get("status_distribution", {})),
        json.dumps(intel.get("hourly_pattern", [0] * 24)),
        intel.get("request_rate_per_min", 0),
        json.dumps(intel.get("raw_intel", {})),
    )
