"""Tests for export formats."""

import csv
import io
import json

import pytest

from oncoci.output.export import to_csv, to_json, to_markdown
from oncoci.scoring.schema import QueryResult, RankedAsset


@pytest.fixture
def result_with_assets(sample_query_result):
    return sample_query_result


@pytest.fixture
def empty_result():
    return QueryResult(
        ranked_assets=[],
        total_candidates_considered=0,
        landscape_summary="No assets found.",
    )


def test_json_valid(result_with_assets):
    output = to_json(result_with_assets)
    data = json.loads(output)
    assert "ranked_assets" in data
    assert len(data["ranked_assets"]) == 2
    assert data["ranked_assets"][0]["drug_name"] == "Osimertinib"


def test_json_empty_result(empty_result):
    output = to_json(empty_result)
    data = json.loads(output)
    assert data["ranked_assets"] == []


def test_csv_headers(result_with_assets):
    output = to_csv(result_with_assets)
    reader = csv.DictReader(io.StringIO(output))
    assert "drug_name" in reader.fieldnames
    assert "moa_similarity_score" in reader.fieldnames
    assert "competition_rationale" in reader.fieldnames


def test_csv_values(result_with_assets):
    output = to_csv(result_with_assets)
    reader = csv.DictReader(io.StringIO(output))
    rows = list(reader)
    assert len(rows) == 2
    assert rows[0]["drug_name"] == "Osimertinib"
    assert rows[0]["sponsor"] == "AstraZeneca"


def test_csv_empty_result(empty_result):
    output = to_csv(empty_result)
    reader = csv.DictReader(io.StringIO(output))
    rows = list(reader)
    assert rows == []


def test_markdown_table(result_with_assets):
    output = to_markdown(result_with_assets)
    assert "| # |" in output
    assert "Osimertinib" in output
    assert "AstraZeneca" in output
    assert "0.95" in output


def test_markdown_empty(empty_result):
    output = to_markdown(empty_result)
    assert "No competing assets" in output
