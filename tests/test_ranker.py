"""Tests for the Claude API ranker."""

import json
from unittest.mock import MagicMock, patch

import pytest

from oncoci.scoring.ranker import RankerError, rank
from oncoci.scoring.schema import QueryResult


VALID_RESPONSE = {
    "ranked_assets": [
        {
            "rank": 1,
            "nct_id": "NCT01234567",
            "drug_name": "Osimertinib",
            "sponsor": "AstraZeneca",
            "phase": "PHASE3",
            "modality": "Small Molecule",
            "moa_similarity_score": 0.95,
            "patient_population_overlap": "high",
            "competition_rationale": "3rd-gen EGFR TKI, same T790M target.",
        }
    ],
    "total_candidates_considered": 5,
    "landscape_summary": "EGFR NSCLC is heavily crowded.",
}


def _mock_client(response_text: str):
    mock_message = MagicMock()
    mock_message.content = [MagicMock(text=response_text)]
    mock_client = MagicMock()
    mock_client.messages.create.return_value = mock_message
    return mock_client


def test_rank_happy_path(sample_trials):
    with patch("oncoci.scoring.ranker.anthropic.Anthropic") as mock_anthropic:
        mock_anthropic.return_value = _mock_client(json.dumps(VALID_RESPONSE))
        result = rank("EGFR", "NSCLC", sample_trials, "sk-ant-test")

    assert isinstance(result, QueryResult)
    assert len(result.ranked_assets) == 1
    assert result.ranked_assets[0].drug_name == "Osimertinib"
    assert result.ranked_assets[0].moa_similarity_score == 0.95


def test_rank_strips_markdown_fences(sample_trials):
    fenced = f"```json\n{json.dumps(VALID_RESPONSE)}\n```"
    with patch("oncoci.scoring.ranker.anthropic.Anthropic") as mock_anthropic:
        mock_anthropic.return_value = _mock_client(fenced)
        result = rank("EGFR", "NSCLC", sample_trials, "sk-ant-test")

    assert result.ranked_assets[0].drug_name == "Osimertinib"


def test_rank_malformed_json_retries(sample_trials):
    """First call returns invalid JSON, second returns valid."""
    mock_client = MagicMock()
    bad_msg = MagicMock()
    bad_msg.content = [MagicMock(text="not json at all")]
    good_msg = MagicMock()
    good_msg.content = [MagicMock(text=json.dumps(VALID_RESPONSE))]
    mock_client.messages.create.side_effect = [bad_msg, good_msg]

    with patch("oncoci.scoring.ranker.anthropic.Anthropic", return_value=mock_client):
        result = rank("EGFR", "NSCLC", sample_trials, "sk-ant-test")

    assert mock_client.messages.create.call_count == 2
    assert result.ranked_assets[0].drug_name == "Osimertinib"


def test_rank_malformed_json_exhausted_raises(sample_trials):
    mock_client = MagicMock()
    bad_msg = MagicMock()
    bad_msg.content = [MagicMock(text="invalid")]
    mock_client.messages.create.return_value = bad_msg

    with patch("oncoci.scoring.ranker.anthropic.Anthropic", return_value=mock_client):
        with pytest.raises(RankerError, match="Unexpected response"):
            rank("EGFR", "NSCLC", sample_trials, "sk-ant-test")


def test_rank_auth_error_raises(sample_trials):
    import anthropic as anthropic_lib

    mock_client = MagicMock()
    mock_client.messages.create.side_effect = anthropic_lib.AuthenticationError(
        message="Invalid API key", response=MagicMock(), body={}
    )

    with patch("oncoci.scoring.ranker.anthropic.Anthropic", return_value=mock_client):
        with pytest.raises(RankerError, match="Invalid Anthropic API key"):
            rank("EGFR", "NSCLC", sample_trials, "sk-ant-bad")


def test_rank_partial_results(sample_trials):
    """Claude returns 1 asset (sparse indication) — no crash."""
    with patch("oncoci.scoring.ranker.anthropic.Anthropic") as mock_anthropic:
        mock_anthropic.return_value = _mock_client(json.dumps(VALID_RESPONSE))
        result = rank("rare target", "rare indication", sample_trials[:1], "sk-ant-test")

    assert len(result.ranked_assets) >= 1
