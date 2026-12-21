"""Unit tests for the analytical agent's tool plumbing (no network/DB)."""

import json

from backend.services import archivist


class TestCompactResult:
    def test_passes_through_columns_rows(self):
        raw = {
            "columns": ["state", "n"],
            "rows": [["TX", 6069], ["CA", 15886]],
            "row_count": 2,
            "truncated": False,
            "sql": "SELECT ...",
        }
        out = archivist._compact_result(raw)
        assert out == {
            "columns": ["state", "n"],
            "rows": [["TX", 6069], ["CA", 15886]],
            "row_count": 2,
            "truncated": False,
        }
        # sql is intentionally dropped from the model-facing result
        assert "sql" not in out

    def test_error_short_circuits(self):
        out = archivist._compact_result({"error": "Disallowed keyword 'DROP'."})
        assert out == {"error": "Disallowed keyword 'DROP'."}

    def test_serializable(self):
        out = archivist._compact_result(
            {"columns": ["n"], "rows": [[1]], "row_count": 1, "truncated": False}
        )
        json.dumps(out)  # must not raise


class TestToolDefinitions:
    def test_two_tools_registered(self):
        names = {t["function"]["name"] for t in archivist._AGENT_TOOLS}
        assert names == {"query_database", "semantic_search"}

    def test_query_tool_requires_sql(self):
        tool = next(
            t
            for t in archivist._AGENT_TOOLS
            if t["function"]["name"] == "query_database"
        )
        assert tool["function"]["parameters"]["required"] == ["sql"]

    def test_tools_are_json_serializable(self):
        json.dumps(archivist._AGENT_TOOLS)  # OpenAI sends these as JSON


class TestSseEvent:
    def test_tool_event_carries_sql_metadata(self):
        raw = archivist._sse_event(
            "tool", "query_database", metadata={"sql": "SELECT 1"}
        )
        assert raw.startswith("data: ")
        assert raw.endswith("\n\n")
        payload = json.loads(raw[6:].strip())
        assert payload["type"] == "tool"
        assert payload["metadata"]["sql"] == "SELECT 1"

    def test_plain_event_has_no_metadata_key(self):
        payload = json.loads(archivist._sse_event("token", "hi")[6:].strip())
        assert "metadata" not in payload


class TestSchemaPromptMentionsViews:
    def test_system_prompt_documents_both_views(self):
        assert "agent.v_sightings" in archivist.ANALYTICAL_SYSTEM_PROMPT
        assert "agent.v_documents" in archivist.ANALYTICAL_SYSTEM_PROMPT

    def test_rules_require_baseline_and_denominator(self):
        rules = archivist.ANALYTICAL_RULES.lower()
        assert "baseline" in rules
        assert "denominator" in rules
        assert "exclusion" in rules
