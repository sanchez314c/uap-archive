"""Tests for the military-classification lexicon and SQL-pattern parity."""

import importlib.util
import os

_SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "scripts",
    "14_classify_military.py",
)
_spec = importlib.util.spec_from_file_location("classify_military", _SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


class TestStrongLexicon:
    def test_matches_branch_acronyms(self):
        assert mod.STRONG.search("observed by USAF radar")
        assert mod.STRONG.search("a USN vessel nearby")

    def test_matches_anchored_base_patterns(self):
        assert mod.STRONG.search("near Edwards AFB that night")
        assert mod.STRONG.search("stationed at Fort Bragg")
        assert mod.STRONG.search("driving past Camp Pendleton")
        assert mod.STRONG.search("the Naval Air Station fence line")

    def test_matches_scramble_verb(self):
        assert mod.STRONG.search("jets were scrambled to intercept")

    def test_does_not_match_unrelated_words(self):
        # 'comfort' contains 'fort' but not the anchored 'Fort \w+'
        assert not mod.STRONG.search("a great comfort to us all")
        assert not mod.STRONG.search("the campground was quiet")


class TestWeakLexicon:
    def test_matches_weak_terms(self):
        for t in ["navy ship", "army base", "military jet", "tracked on radar"]:
            assert mod.WEAK.search(t), t

    def test_weak_catches_known_false_positive_surfaces(self):
        # These MATCH the weak lexicon (so they go to the LLM, which downgrades
        # them) — the lexicon is intentionally high-recall here.
        assert mod.WEAK.search("a navy blue disc")
        assert mod.WEAK.search("the salvation army truck")


class TestSqlPatternParity:
    def test_sql_pattern_uses_postgres_word_boundary(self):
        # Python \b is a backspace in Postgres POSIX regex; the SQL variant must
        # use \y. This parity bug previously matched zero rows.
        assert r"\b" not in mod.CANDIDATE_SQL
        assert r"\y" in mod.CANDIDATE_SQL

    def test_sql_pattern_covers_same_terms(self):
        for term in ["USAF", "navy", "scrambled", "radar", "Fort"]:
            assert term.lower() in mod.CANDIDATE_SQL.lower()


class TestClassifierMetadata:
    def test_version_tag_present(self):
        assert mod.CLASSIFIER_VERSION
        assert "glm" in mod.CLASSIFIER_VERSION.lower()

    def test_system_prompt_names_all_categories(self):
        for cat in [
            "witness_military",
            "military_activity",
            "mentions_military",
            "none",
        ]:
            assert cat in mod.SYSTEM_PROMPT

    def test_system_prompt_flags_navy_blue_fp(self):
        assert "navy blue" in mod.SYSTEM_PROMPT.lower()
