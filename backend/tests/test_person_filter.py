"""Tests for the NER person-entity quality filter."""

from backend.routers.insights import is_probable_person


class TestRejectsKnownGarbage:
    """Every name in this class appeared in the live top-10 'people' list."""

    def test_rejects_casimir(self):
        assert not is_probable_person("Casimir")

    def test_rejects_venus(self):
        assert not is_probable_person("Venus")

    def test_rejects_twitter(self):
        assert not is_probable_person("Twitter")

    def test_rejects_mach(self):
        assert not is_probable_person("Mach")

    def test_rejects_roswell(self):
        assert not is_probable_person("Roswell")

    def test_rejects_facebook_messenger(self):
        assert not is_probable_person("Facebook Messenger")

    def test_rejects_ill(self):
        assert not is_probable_person("Ill")

    def test_rejects_main_building(self):
        assert not is_probable_person("Main Building")

    def test_rejects_det(self):
        assert not is_probable_person("Det")

    def test_rejects_ann_rept(self):
        assert not is_probable_person("Ann Rept")


class TestRejectsStructuralGarbage:
    def test_rejects_empty(self):
        assert not is_probable_person("")

    def test_rejects_none_like_whitespace(self):
        assert not is_probable_person("   ")

    def test_rejects_single_token(self):
        assert not is_probable_person("Fravor")

    def test_rejects_all_caps_acronym(self):
        assert not is_probable_person("AARO")

    def test_rejects_multi_token_all_caps(self):
        assert not is_probable_person("PROJECT BLUE BOOK")

    def test_rejects_digits(self):
        assert not is_probable_person("F-16 Pilot 2")

    def test_rejects_lowercase_start(self):
        assert not is_probable_person("david Fravor")

    def test_rejects_rank_prefix_combo(self):
        assert not is_probable_person("Lt Col")

    def test_rejects_five_or_more_tokens(self):
        assert not is_probable_person("The Quick Brown Fox Jumps")


class TestAcceptsRealPeople:
    def test_accepts_david_fravor(self):
        assert is_probable_person("David Fravor")

    def test_accepts_kevin_day(self):
        assert is_probable_person("Kevin Day")

    def test_accepts_jacques_vallee(self):
        assert is_probable_person("Jacques Vallee")

    def test_accepts_j_allen_hynek(self):
        assert is_probable_person("J. Allen Hynek")

    def test_accepts_apostrophe_name(self):
        assert is_probable_person("Sean O'Brien")

    def test_accepts_hyphenated_surname(self):
        assert is_probable_person("Mary Smith-Jones")

    def test_accepts_three_token_name(self):
        assert is_probable_person("David Charles Grusch")


class TestRejectsCompoundFalsePositives:
    """Stragglers caught in live verification 2026-06-09."""

    def test_rejects_metropole_building(self):
        assert not is_probable_person("Metropole Building")

    def test_rejects_expiry_date(self):
        assert not is_probable_person("Expiry Date")

    def test_rejects_annual_report(self):
        assert not is_probable_person("Annual Report")

    def test_still_accepts_people_after_tightening(self):
        assert is_probable_person("Nick Pope")
        assert is_probable_person("Hal Puthoff")
