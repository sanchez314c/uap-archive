"""Tests for degenerate-summary suppression."""

from backend.services.text_quality import clean_summary, is_degenerate_summary


class TestDegenerateDetection:
    def test_whisper_you_loop(self):
        text = (
            'Video: PR 010 Resolved Balloon Europe 2022. Transcript excerpt: "'
            + "you " * 30
            + '"'
        )
        assert is_degenerate_summary(text)

    def test_pure_repetition(self):
        assert is_degenerate_summary("you you you you you you you you")

    def test_empty(self):
        assert is_degenerate_summary("")

    def test_none(self):
        assert is_degenerate_summary(None)

    def test_too_short(self):
        assert is_degenerate_summary("UAP video file")

    def test_low_diversity_loop(self):
        assert is_degenerate_summary("la la la la la la na na na na na na " * 4)


class TestRealProsePasses:
    def test_real_summary_passes(self):
        text = (
            "The DNI preliminary assessment on UAP submitted to Congress, "
            "covering 144 incidents reported by Navy personnel between 2004 and 2021."
        )
        assert not is_degenerate_summary(text)

    def test_short_but_real_passes(self):
        text = "FBI files on unidentified flying objects covering early Cold War reports."
        assert not is_degenerate_summary(text)

    def test_clean_summary_returns_text(self):
        text = "Full historical review of US government UAP investigations from 1945 to present."
        assert clean_summary(text) == text

    def test_clean_summary_nulls_garbage(self):
        assert clean_summary("you you you you you you you you you") is None
