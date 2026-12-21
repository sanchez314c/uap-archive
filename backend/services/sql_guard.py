"""Validation + execution for LLM-generated analytical queries.

Defense in depth. The real boundary is the `archivist_ro` Postgres role
(read-only, view-only grants, resource caps — see 004_agent_views.sql). This
module is a fast-fail front door that rejects obvious non-SELECT input before
it ever reaches the database and returns clear, retryable error strings to the
model. It does NOT try to be a SQL parser — the role is what makes it safe.
"""

from __future__ import annotations

import re

from backend.db import get_ro_pool

# Cap rows the model sees, independent of any LIMIT it writes.
MAX_RESULT_ROWS = 50
# Cap serialized result size handed back to the model (chars).
MAX_RESULT_CHARS = 6000
# Hard ceiling wrapped around every query so a missing LIMIT can't scan-dump.
HARD_LIMIT = 200

# Only these may start a statement.
_ALLOWED_START = re.compile(r"^\s*(SELECT|WITH)\b", re.IGNORECASE)

# Word-boundary denylist: writes, DDL, session/admin verbs, and file/process
# functions that have no place in an analytical read. Matched case-insensitive.
_DENY = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|GRANT|REVOKE|TRUNCATE|MERGE|"
    r"COPY|CALL|DO|EXECUTE|PREPARE|DEALLOCATE|VACUUM|REINDEX|CLUSTER|REFRESH|"
    r"LOCK|RESET|DISCARD|LISTEN|NOTIFY|UNLISTEN|"
    r"pg_read_file|pg_read_binary_file|pg_ls_dir|pg_stat_file|"
    r"lo_import|lo_export|lo_get|dblink|pg_sleep|"
    r"pg_terminate_backend|pg_cancel_backend|pg_reload_conf|set_config"
    r")\b",
    re.IGNORECASE,
)

# `SET` is denied as a leading/standalone verb but must not false-match OFFSET
# or identifiers; handled by the start-allowlist + word boundaries above. A
# bare `SET ...` statement fails the start allowlist anyway.


class SqlGuardError(ValueError):
    """Raised when a query fails validation. Message is model-facing."""


def validate(sql: str) -> str:
    """Validate a single read-only statement and return it stripped.

    Raises SqlGuardError with a retryable message on any violation.
    """
    if not sql or not sql.strip():
        raise SqlGuardError("Empty query.")

    stripped = sql.strip()

    # Comments can smuggle intent past simple checks — reject outright.
    if "--" in stripped or "/*" in stripped or "*/" in stripped:
        raise SqlGuardError("Comments are not allowed in queries.")

    # Allow exactly one optional trailing semicolon, nothing internal.
    if stripped.endswith(";"):
        stripped = stripped[:-1].rstrip()
    if ";" in stripped:
        raise SqlGuardError("Only a single statement is allowed (no ';').")

    if not _ALLOWED_START.match(stripped):
        raise SqlGuardError("Only SELECT or WITH queries are allowed.")

    deny_hit = _DENY.search(stripped)
    if deny_hit:
        raise SqlGuardError(
            f"Disallowed keyword '{deny_hit.group(1)}'. "
            "Queries must be read-only SELECTs against the agent views."
        )

    return stripped


def wrap_limited(sql: str) -> str:
    """Wrap a validated query so a missing LIMIT can't dump the table.

    Subquery wrap (not string append) so the query's own trailing
    ORDER BY/LIMIT can't break the outer cap.
    """
    return f"SELECT * FROM (\n{sql}\n) _guarded LIMIT {HARD_LIMIT}"


async def run_query(sql: str) -> dict:
    """Validate and execute a read-only query via the archivist_ro pool.

    Returns {columns, rows, row_count, truncated, sql, error}. Never raises
    for a bad query — returns {error: ...} so the agent can self-correct.
    """
    try:
        clean = validate(sql)
    except SqlGuardError as exc:
        return {"error": str(exc), "sql": sql}

    pool = get_ro_pool()
    if pool is None:
        return {"error": "Analytical database is not available.", "sql": sql}

    wrapped = wrap_limited(clean)
    try:
        async with pool.acquire() as conn:
            records = await conn.fetch(wrapped)
    except Exception as exc:  # noqa: BLE001 — surface DB errors to the model
        # asyncpg messages are safe to show: they describe SQL/column errors,
        # not infra. Trim to keep the retry prompt tight.
        return {"error": f"Query failed: {str(exc)[:300]}", "sql": clean}

    columns = list(records[0].keys()) if records else []
    rows = [list(r.values()) for r in records]
    truncated = len(rows) > MAX_RESULT_ROWS
    rows = rows[:MAX_RESULT_ROWS]

    result = {
        "columns": columns,
        "rows": _stringify(rows),
        "row_count": len(records),
        "truncated": truncated,
        "sql": clean,
    }
    return result


def _stringify(rows: list[list]) -> list[list]:
    """Coerce non-JSON-native cell types (date, Decimal, UUID) to str so the
    result serializes cleanly into the model's tool message."""
    out = []
    for row in rows:
        out.append(
            [v if isinstance(v, (int, float, bool, type(None))) else str(v) for v in row]
        )
    return out
