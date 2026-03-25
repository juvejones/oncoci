"""Tests for ClinicalTrials.gov client."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from oncoci.sources.clinicaltrials import (
    _deduplicate,
    _parse_trial,
    _phase_weight,
    _prefilter,
    ClinicalTrialsNoResultsError,
)


RAW_STUDY = {
    "protocolSection": {
        "identificationModule": {"nctId": "NCT01234567", "briefTitle": "Test Study"},
        "statusModule": {"overallStatus": "COMPLETED", "lastUpdatePostDateStruct": {"date": "2023-06-01"}},
        "designModule": {
            "phases": ["PHASE3"],
            "enrollmentInfo": {"count": 500},
        },
        "sponsorCollaboratorsModule": {"leadSponsor": {"name": "AstraZeneca"}},
        "armsInterventionsModule": {
            "interventions": [{"type": "DRUG", "name": "Osimertinib"}]
        },
        "conditionsModule": {"conditions": ["Non-small cell lung cancer"]},
        "eligibilityModule": {"eligibilityCriteria": "Inclusion: EGFR exon 19 deletion. 1L only."},
    }
}


def test_parse_trial_extracts_fields():
    trial = _parse_trial(RAW_STUDY)
    assert trial["nct_id"] == "NCT01234567"
    assert trial["sponsor"] == "AstraZeneca"
    assert trial["drug_names"] == ["Osimertinib"]
    assert trial["phase"] == "PHASE3"
    assert "EGFR exon 19" in trial["eligibility_snippet"]


def test_parse_trial_missing_eligibility():
    study = {k: v for k, v in RAW_STUDY.items()}
    study["protocolSection"] = dict(RAW_STUDY["protocolSection"])
    study["protocolSection"]["eligibilityModule"] = {}
    trial = _parse_trial(study)
    assert trial["eligibility_snippet"] == ""


def test_parse_trial_eligibility_truncated_at_500():
    long_criteria = "X" * 1000
    study = {**RAW_STUDY}
    study["protocolSection"] = dict(RAW_STUDY["protocolSection"])
    study["protocolSection"]["eligibilityModule"] = {"eligibilityCriteria": long_criteria}
    trial = _parse_trial(study)
    assert len(trial["eligibility_snippet"]) == 500


def test_phase_weight_completed():
    trial = {"phase": "PHASE3", "status": "COMPLETED"}
    assert _phase_weight(trial) == 3


def test_phase_weight_phase2():
    trial = {"phase": "PHASE2", "status": "RECRUITING"}
    assert _phase_weight(trial) == 2


def test_deduplicate_removes_nct_dups():
    t1 = {"nct_id": "NCT1", "drug_names": ["DrugA"], "phase": "PHASE2", "status": "RECRUITING", "last_update": "2024-01-01"}
    t2 = {"nct_id": "NCT1", "drug_names": ["DrugA"], "phase": "PHASE2", "status": "RECRUITING", "last_update": "2024-01-01"}
    result = _deduplicate([t1, t2])
    assert len(result) == 1


def test_deduplicate_keeps_most_advanced_phase():
    t1 = {"nct_id": "NCT1", "drug_names": ["DrugA"], "phase": "PHASE1", "status": "RECRUITING", "last_update": "2024-01-01"}
    t2 = {"nct_id": "NCT2", "drug_names": ["DrugA"], "phase": "PHASE3", "status": "RECRUITING", "last_update": "2024-01-01"}
    result = _deduplicate([t1, t2])
    assert len(result) == 1
    assert result[0]["phase"] == "PHASE3"


def test_prefilter_returns_top_n():
    trials = [
        {"nct_id": f"NCT{i}", "drug_names": [f"Drug{i}"], "phase": "PHASE1",
         "status": "RECRUITING", "last_update": "2024-01-01"}
        for i in range(50)
    ]
    result = _prefilter(trials, top_n=30)
    assert len(result) == 30
