"""Tests for the analytical SQL validator.

The Postgres role is the real security boundary (verified separately against
the live DB); these cover the fast-fail front door and its retry messages.
"""

import pytest

from backend.services.sql_guard import (
    HARD_LIMIT,
    SqlGuardError,
    validate,
    wrap_limited,
)


class TestAccepts:
    def test_simple_select(self):
        assert validate("SELECT count(*) FROM agent.v_sightings") == (
            "SELECT count(*) FROM agent.v_sightings"
        )

    def test_with_cte(self):
        q = "WITH x AS (SELECT 1 AS n) SELECT n FROM x"
        assert validate(q) == q

    def test_lowercase_select(self):
        assert validate("select shape from agent.v_sightings") is not None

    def test_trailing_semicolon_stripped(self):
        assert validate("SELECT 1;") == "SELECT 1"

    def test_leading_whitespace(self):
        assert validate("   SELECT 1  ") == "SELECT 1"

    def test_group_by_having_offset_ok(self):
        # OFFSET contains 'SET' but must not trip the denylist (word boundary)
        q = "SELECT state, count(*) FROM agent.v_sightings GROUP BY state HAVING count(*) > 5 OFFSET 2"
        assert validate(q) == q


class TestRejectsWrites:
    @pytest.mark.parametrize(
        "q",
        [
            "INSERT INTO agent.v_sightings VALUES (1)",
            "UPDATE sighting SET shape='x'",
            "DELETE FROM sighting",
            "DROP TABLE sighting",
            "ALTER TABLE sighting ADD COLUMN x int",
            "TRUNCATE sighting",
            "CREATE TABLE x (i int)",
            "GRANT SELECT ON x TO y",
        ],
    )
    def test_write_verbs_rejected(self, q):
        with pytest.raises(SqlGuardError):
            validate(q)

    def test_select_then_write_smuggle(self):
        # leading SELECT passes start check but write keyword is caught
        with pytest.raises(SqlGuardError):
            validate("SELECT 1; DROP TABLE sighting")


class TestRejectsAdminAndFiles:
    @pytest.mark.parametrize(
        "q",
        [
            "SELECT pg_read_file('/etc/passwd')",
            "SELECT pg_ls_dir('/')",
            "SELECT lo_import('/etc/passwd')",
            "SELECT pg_sleep(10)",
            "SELECT dblink('', '')",
            "SELECT set_config('x', 'y', false)",
        ],
    )
    def test_dangerous_functions_rejected(self, q):
        with pytest.raises(SqlGuardError):
            validate(q)


class TestRejectsStructural:
    def test_empty(self):
        with pytest.raises(SqlGuardError):
            validate("")

    def test_whitespace_only(self):
        with pytest.raises(SqlGuardError):
            validate("   ")

    def test_multi_statement(self):
        with pytest.raises(SqlGuardError):
            validate("SELECT 1; SELECT 2")

    def test_line_comment(self):
        with pytest.raises(SqlGuardError):
            validate("SELECT 1 -- comment")

    def test_block_comment(self):
        with pytest.raises(SqlGuardError):
            validate("SELECT 1 /* x */")

    def test_non_select_start(self):
        with pytest.raises(SqlGuardError):
            validate("EXPLAIN SELECT 1")


class TestWrapLimited:
    def test_wraps_as_subquery(self):
        wrapped = wrap_limited("SELECT 1")
        assert wrapped.startswith("SELECT * FROM (")
        assert f"LIMIT {HARD_LIMIT}" in wrapped

    def test_inner_limit_survives_outer_cap(self):
        # an inner ORDER BY/LIMIT must not break the outer wrap
        wrapped = wrap_limited("SELECT shape FROM agent.v_sightings ORDER BY 1 LIMIT 5")
        assert wrapped.count("LIMIT") == 2
        assert wrapped.rstrip().endswith(str(HARD_LIMIT))
