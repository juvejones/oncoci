"""Shared pytest fixtures."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    """Redirect cache DB to a temp dir so tests don't share state."""
    monkeypatch.setattr("oncoci.cache.CACHE_DIR", tmp_path)
    monkeypatch.setattr("oncoci.cache.CACHE_FILE", tmp_path / "cache.db")


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    """Redirect config dir to a temp dir."""
    monkeypatch.setattr("oncoci.config.CONFIG_DIR", tmp_path)
    monkeypatch.setattr("oncoci.config.CONFIG_FILE", tmp_path / "config.yaml")
    # Clear env var so tests don't accidentally pick it up
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


@pytest.fixture
def sample_trials():
    """Minimal trial records for unit tests."""
    return [
        {
            "nct_id": "NCT01234567",
            "brief_title": "Study of Osimertinib in EGFR+ NSCLC",
            "status": "COMPLETED",
            "phase": "PHASE3",
            "sponsor": "AstraZeneca",
            "drug_names": ["Osimertinib"],
            "conditions": ["Non-small cell lung cancer"],
            "last_update": "2023-06-01",
            "enrollment": 556,
            "eligibility_snippet": "Inclusion: EGFR exon 19 deletion or L858R mutation. 1L only.",
            "modality": "Small Molecule",
            "moa": "EGFR tyrosine kinase inhibitor",
        },
        {
            "nct_id": "NCT02345678",
            "brief_title": "Lazertinib Phase III NSCLC",
            "status": "ACTIVE_NOT_RECRUITING",
            "phase": "PHASE3",
            "sponsor": "Janssen",
            "drug_names": ["Lazertinib"],
            "conditions": ["Non-small cell lung cancer"],
            "last_update": "2024-01-01",
            "enrollment": 300,
            "eligibility_snippet": "Inclusion: EGFR T790M positive. 2L after EGFR TKI.",
            "modality": "Small Molecule",
            "moa": "EGFR tyrosine kinase inhibitor",
        },
    ]


@pytest.fixture
def sample_query_result():
    from oncoci.scoring.schema import QueryResult, RankedAsset
    return QueryResult(
        ranked_assets=[
            RankedAsset(
                rank=1,
                nct_id="NCT01234567",
                drug_name="Osimertinib",
                sponsor="AstraZeneca",
                phase="PHASE3",
                modality="Small Molecule",
                moa_similarity_score=0.95,
                patient_population_overlap="high",
                competition_rationale="3rd-gen EGFR TKI, same T790M target.",
            ),
            RankedAsset(
                rank=2,
                nct_id="NCT02345678",
                drug_name="Lazertinib",
                sponsor="Janssen",
                phase="PHASE3",
                modality="Small Molecule",
                moa_similarity_score=0.92,
                patient_population_overlap="high",
                competition_rationale="EGFR/T790M TKI, overlapping patient population.",
            ),
        ],
        total_candidates_considered=10,
        landscape_summary="EGFR NSCLC is heavily crowded with multiple approved TKIs.",
    )
