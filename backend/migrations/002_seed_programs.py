"""Seed known UAP programs into the program table."""

import asyncio
import os
from datetime import date

import asyncpg


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    return date.fromisoformat(s)


PROGRAMS = [
    {
        "slug": "sign",
        "name": "Project Sign",
        "full_name": "Project Sign (USAF Technical Intelligence Division)",
        "agency": "USAF",
        "start_date": "1947-12-30",
        "end_date": "1949-02-11",
        "status": "terminated",
        "description": "First official USAF investigation into UFO reports. Produced the controversial 'Estimate of the Situation' concluding some UFOs were extraterrestrial, which was rejected by USAF Chief of Staff Hoyt Vandenberg.",
    },
    {
        "slug": "grudge",
        "name": "Project Grudge",
        "full_name": "Project Grudge (USAF Air Materiel Command)",
        "agency": "USAF",
        "start_date": "1949-02-11",
        "end_date": "1951-10-27",
        "status": "succeeded_by",
        "description": "Successor to Project Sign, took a more skeptical approach to UFO reports. Published final report in August 1949 concluding sightings were misidentifications, hysteria, or hoaxes.",
    },
    {
        "slug": "blue-book",
        "name": "Project Blue Book",
        "full_name": "Project Blue Book (USAF Air Technical Intelligence Center)",
        "agency": "USAF",
        "start_date": "1952-03-01",
        "end_date": "1969-12-17",
        "status": "terminated",
        "description": "Longest-running official USAF investigation (1952-1969). Cataloged 12,618 sightings, 701 remained 'unidentified'. Terminated after the Condon Report. Records now at NARA.",
    },
    {
        "slug": "aawsap",
        "name": "AAWSAP",
        "full_name": "Advanced Aerospace Weapon System Applications Program",
        "agency": "DIA",
        "start_date": "2007-09-01",
        "end_date": "2012-01-01",
        "status": "terminated",
        "description": "DIA program initiated by Sen. Harry Reid, contracted to Bigelow Aerospace Advanced Space Studies (BAASS). Produced 38 Defense Intelligence Reference Documents (DIRDs) on advanced physics and UAP topics. $22M budget.",
    },
    {
        "slug": "aatip",
        "name": "AATIP",
        "full_name": "Advanced Aerospace Threat Identification Program",
        "agency": "DoD/OUSD(I)",
        "start_date": "2012-01-01",
        "end_date": "2017-10-01",
        "status": "succeeded_by",
        "description": "Continuation of AAWSAP analysis work within the Office of the Under Secretary of Defense for Intelligence. Led by Luis Elizondo. Existence revealed publicly in Dec 2017 by NYT.",
    },
    {
        "slug": "uaptf",
        "name": "UAP Task Force",
        "full_name": "Unidentified Aerial Phenomena Task Force",
        "agency": "USN/ODNI",
        "start_date": "2020-08-04",
        "end_date": "2021-11-23",
        "status": "succeeded_by",
        "description": "Navy-led task force under Deputy Secretary of Defense. Produced the June 2021 ODNI Preliminary Assessment identifying 144 UAP reports from 2004-2021, explaining only 1.",
    },
    {
        "slug": "aoimsg",
        "name": "AOIMSG",
        "full_name": "Airborne Object Identification and Management Synchronization Group",
        "agency": "DoD/USD(I&S)",
        "start_date": "2021-11-23",
        "end_date": "2022-07-20",
        "status": "succeeded_by",
        "description": "Short-lived successor to UAPTF under USD(I&S). Criticized by Congress for lack of transparency, leading to its rapid replacement by AARO.",
    },
    {
        "slug": "aaro",
        "name": "AARO",
        "full_name": "All-domain Anomaly Resolution Office",
        "agency": "DoD",
        "start_date": "2022-07-20",
        "end_date": None,
        "status": "active",
        "description": "Current DoD office for UAP investigation, established by NDAA 2022. Led initially by Dr. Sean Kirkpatrick. Scope includes airborne, transmedium, and space-based anomalous objects. Published Historical Record Report Vol 1 (2024).",
    },
]


async def seed_programs():
    db_url = os.environ.get(
        "DATABASE_URL", "postgresql://postgres@localhost:5432/uap_archive"
    )
    conn = await asyncpg.connect(db_url)

    try:
        # Link successors after all programs inserted
        for prog in PROGRAMS:
            await conn.execute(
                """
                INSERT INTO program (slug, name, full_name, agency, start_date, end_date, status, description)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (slug) DO UPDATE SET
                    name = EXCLUDED.name,
                    full_name = EXCLUDED.full_name,
                    agency = EXCLUDED.agency,
                    start_date = EXCLUDED.start_date,
                    end_date = EXCLUDED.end_date,
                    status = EXCLUDED.status,
                    description = EXCLUDED.description
                """,
                prog["slug"],
                prog["name"],
                prog["full_name"],
                prog["agency"],
                _parse_date(prog["start_date"]),
                _parse_date(prog["end_date"]),
                prog["status"],
                prog["description"],
            )

        # Link succession chain
        succession = [
            ("sign", "grudge"),
            ("grudge", "blue-book"),
            ("aatip", "uaptf"),
            ("uaptf", "aoimsg"),
            ("aoimsg", "aaro"),
        ]
        for pred, succ in succession:
            succ_id = await conn.fetchval(
                "SELECT id FROM program WHERE slug = $1",
                succ,
            )
            if succ_id:
                await conn.execute(
                    "UPDATE program SET successor_id = $1 WHERE slug = $2",
                    succ_id,
                    pred,
                )

        count = await conn.fetchval("SELECT count(*) FROM program")
        print(f"Seeded {count} programs with succession chain.")

    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(seed_programs())
