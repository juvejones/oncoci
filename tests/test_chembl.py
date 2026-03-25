"""Tests for ChEMBL name normalization."""

from oncoci.sources.chembl import _normalize_name, _levenshtein, _load_brand_names


def test_strip_dosage():
    assert _normalize_name("Osimertinib 80mg oral") == "Osimertinib"


def test_strip_dosage_mcg():
    assert _normalize_name("Drug 100mcg") == "Drug"


def test_strip_salt_mesylate():
    assert _normalize_name("Osimertinib mesylate") == "Osimertinib"


def test_strip_salt_hydrochloride():
    assert _normalize_name("Erlotinib hydrochloride") == "Erlotinib"


def test_strip_parenthetical():
    assert _normalize_name("Osimertinib (AZD9291)") == "Osimertinib"


def test_no_change_clean_name():
    assert _normalize_name("Osimertinib") == "Osimertinib"


def test_brand_tagrisso():
    brand_map = _load_brand_names()
    assert brand_map.get("Tagrisso") == "Osimertinib"


def test_brand_keytruda():
    brand_map = _load_brand_names()
    assert brand_map.get("Keytruda") == "Pembrolizumab"


def test_levenshtein_identical():
    assert _levenshtein("osimertinib", "osimertinib") == 0


def test_levenshtein_one_typo():
    assert _levenshtein("osimertinib", "osimertinb") == 1


def test_levenshtein_two_typos():
    assert _levenshtein("osimertinib", "osimertib") == 2


def test_levenshtein_case_insensitive():
    assert _levenshtein("Osimertinib", "osimertinib") == 0
