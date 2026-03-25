"""E2E tests — require real APIs. Run with: pytest -m e2e

These tests call live APIs (ClinicalTrials.gov, ChEMBL, Claude).
Set ONCOCI_RUN_E2E=1 to enable.
"""

import os
import time

import pytest

pytestmark = pytest.mark.e2e

if not os.environ.get("ONCOCI_RUN_E2E"):
    pytest.skip("Set ONCOCI_RUN_E2E=1 to run E2E tests", allow_module_level=True)


@pytest.fixture(autouse=True)
def real_cache(tmp_path, monkeypatch):
    """Use a real (non-isolated) cache for E2E warm-path tests."""
    pass  # Override the autouse isolation fixture


def test_e2e_egfr_nsclc(monkeypatch):
    """Acceptance test: EGFR/NSCLC must return Osimertinib in top 5."""
    import asyncio
    from oncoci.sources.clinicaltrials import fetch_trials
    from oncoci.sources.chembl import enrich_trials
    from oncoci.scoring.ranker import rank

    api_key = os.environ["ANTHROPIC_API_KEY"]
    trials = asyncio.run(fetch_trials("non-small cell lung cancer", refresh=True))
    assert len(trials) > 0

    trials = asyncio.run(enrich_trials(trials))
    result = rank("EGFR", "non-small cell lung cancer", trials, api_key)

    drug_names = [a.drug_name.lower() for a in result.ranked_assets]
    assert any("osimertinib" in n or "tagrisso" in n for n in drug_names), (
        f"Osimertinib not in top 5: {drug_names}"
    )
    # Top result should have high MOA similarity
    assert result.ranked_assets[0].moa_similarity_score >= 0.70


def test_e2e_kras_g12c_nsclc():
    """Acceptance test: KRAS G12C/NSCLC must return Sotorasib and Adagrasib."""
    import asyncio
    from oncoci.sources.clinicaltrials import fetch_trials
    from oncoci.sources.chembl import enrich_trials
    from oncoci.scoring.ranker import rank

    api_key = os.environ["ANTHROPIC_API_KEY"]
    trials = asyncio.run(fetch_trials("non-small cell lung cancer", refresh=True))
    trials = asyncio.run(enrich_trials(trials))
    result = rank("KRAS G12C", "non-small cell lung cancer", trials, api_key)

    drug_names = [a.drug_name.lower() for a in result.ranked_assets]
    assert any("sotorasib" in n or "lumakras" in n for n in drug_names), (
        f"Sotorasib not in results: {drug_names}"
    )
    assert any("adagrasib" in n or "krazati" in n for n in drug_names), (
        f"Adagrasib not in results: {drug_names}"
    )


def test_e2e_warm_cache_speed():
    """Warm cache should return in < 2 seconds."""
    import asyncio
    from oncoci.sources.clinicaltrials import fetch_trials

    # First call (cold)
    asyncio.run(fetch_trials("non-small cell lung cancer"))

    # Second call (warm)
    start = time.time()
    asyncio.run(fetch_trials("non-small cell lung cancer"))
    elapsed = time.time() - start

    assert elapsed < 2.0, f"Warm cache took {elapsed:.1f}s, expected < 2s"
