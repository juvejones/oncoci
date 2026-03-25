"""Tests for indication normalization."""

from oncoci.normalize import normalize


def test_nsclc_abbreviation():
    assert normalize("NSCLC") == "non-small cell lung cancer"


def test_nsclc_full_name():
    assert normalize("non-small cell lung cancer") == "non-small cell lung cancer"


def test_nsclc_synonym():
    assert normalize("lung adenocarcinoma") == "non-small cell lung cancer"


def test_kras_indication_passthrough():
    # Unknown indication passes through unchanged
    result = normalize("EGFR+ NSCLC 2L")
    assert result == "EGFR+ NSCLC 2L"


def test_case_insensitive():
    assert normalize("nsclc") == normalize("NSCLC")


def test_tnbc():
    assert normalize("TNBC") == "triple negative breast cancer"


def test_unknown_passthrough():
    assert normalize("some rare cancer xyz") == "some rare cancer xyz"
