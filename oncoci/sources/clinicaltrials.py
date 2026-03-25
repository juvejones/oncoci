"""ClinicalTrials.gov v2.0 API client.

Two-pass fetch strategy:
  Pass 1: 200 most recently updated trials for the indication
  Pass 2: 50 COMPLETED trials sorted by enrollment (captures landmark approvals)
De-duplicated by NCT ID, then pre-filtered to top 30 by phase_weight × recency_score.
"""

import asyncio
import re
from typing import Any

import aiohttp

BASE_URL = "https://clinicaltrials.gov/api/v2/studies"
FIELDS = ",".join([
    "NCTId",
    "BriefTitle",
    "OfficialTitle",
    "OverallStatus",
    "Phase",
    "LeadSponsorName",
    "InterventionName",
    "InterventionType",
    "Condition",
    "StartDate",
    "LastUpdatePostDate",
    "EnrollmentCount",
    "EligibilityModule",
])

PHASE_WEIGHT = {
    "PHASE3": 3,
    "PHASE2": 2,
    "PHASE1": 1,
    "PHASE4": 3,
    "NA": 1,
}
COMPLETED_STATUS_WEIGHT = 3  # COMPLETED trials treated as phase 3 weight minimum


class ClinicalTrialsError(Exception):
    pass


class ClinicalTrialsNoResultsError(ClinicalTrialsError):
    pass


async def _fetch_page(
    session: aiohttp.ClientSession,
    indication: str,
    extra_params: dict,
    page_size: int,
) -> list[dict]:
    params = {
        "query.cond": indication,
        "fields": FIELDS,
        "pageSize": page_size,
        "format": "json",
        **extra_params,
    }
    try:
        async with session.get(BASE_URL, params=params, timeout=aiohttp.ClientTimeout(total=30)) as resp:
            if resp.status != 200:
                raise ClinicalTrialsError(
                    f"ClinicalTrials.gov returned HTTP {resp.status}. "
                    "Check https://clinicaltrials.gov/api/v2/info for service status."
                )
            data = await resp.json()
            return data.get("studies", [])
    except aiohttp.ClientConnectorError:
        raise ClinicalTrialsError(
            "ClinicalTrials.gov is unreachable. "
            "Check https://clinicaltrials.gov/api/v2/info for service status."
        )
    except aiohttp.ClientResponseError as e:
        raise ClinicalTrialsError(f"ClinicalTrials.gov API error: {e}")


def _parse_trial(study: dict) -> dict:
    """Flatten ClinicalTrials.gov v2 nested study record."""
    proto = study.get("protocolSection", {})
    id_module = proto.get("identificationModule", {})
    status_module = proto.get("statusModule", {})
    design_module = proto.get("designModule", {})
    sponsor_module = proto.get("sponsorCollaboratorsModule", {})
    arms_module = proto.get("armsInterventionsModule", {})
    eligibility_module = proto.get("eligibilityModule", {})

    # Interventions
    interventions = arms_module.get("interventions", [])
    drug_names = [
        i.get("name", "")
        for i in interventions
        if i.get("type", "").upper() in ("DRUG", "BIOLOGICAL", "COMBINATION_PRODUCT", "GENETIC")
    ]

    # Phase
    phases = design_module.get("phases", [])
    phase_str = phases[0] if phases else "NA"

    # Eligibility criteria — first 500 chars of inclusion criteria
    eligibility_text = eligibility_module.get("eligibilityCriteria", "")
    eligibility_snippet = eligibility_text[:500] if eligibility_text else ""

    return {
        "nct_id": id_module.get("nctId", ""),
        "brief_title": id_module.get("briefTitle", ""),
        "status": status_module.get("overallStatus", ""),
        "phase": phase_str,
        "sponsor": sponsor_module.get("leadSponsor", {}).get("name", ""),
        "drug_names": drug_names,
        "conditions": proto.get("conditionsModule", {}).get("conditions", []),
        "last_update": status_module.get("lastUpdatePostDateStruct", {}).get("date", ""),
        "enrollment": design_module.get("enrollmentInfo", {}).get("count", 0) or 0,
        "eligibility_snippet": eligibility_snippet,
        # enrichment fields (filled by chembl.py)
        "modality": "unknown",
        "moa": "unknown",
    }


def _phase_weight(trial: dict) -> int:
    if trial["status"] in ("COMPLETED", "APPROVED"):
        return COMPLETED_STATUS_WEIGHT
    raw = trial["phase"].upper().replace("/", "_").replace(" ", "")
    # Handle "PHASE1/PHASE2" → take highest
    for key in ("PHASE3", "PHASE4", "PHASE2", "PHASE1"):
        if key in raw:
            return PHASE_WEIGHT[key]
    return 1


def _recency_score(trial: dict) -> float:
    """Linear decay over 3 years. Min 0.1."""
    date_str = trial.get("last_update", "")
    if not date_str:
        return 0.1
    # Parse YYYY-MM-DD or YYYY-MM
    m = re.match(r"(\d{4})-(\d{2})", date_str)
    if not m:
        return 0.1
    from datetime import date
    try:
        year, month = int(m.group(1)), int(m.group(2))
        trial_date = date(year, month, 1)
        today = date.today()
        years_ago = (today - trial_date).days / 365.25
        return max(0.1, 1.0 - years_ago / 3.0)
    except ValueError:
        return 0.1


def _deduplicate(trials: list[dict]) -> list[dict]:
    """Keep one record per drug name (most advanced trial). De-dup by NCT ID first."""
    # NCT ID de-dup
    seen_nct: set[str] = set()
    unique: list[dict] = []
    for t in trials:
        if t["nct_id"] not in seen_nct:
            seen_nct.add(t["nct_id"])
            unique.append(t)

    # Drug name de-dup — keep most advanced per primary drug name
    by_drug: dict[str, dict] = {}
    for t in unique:
        primary = t["drug_names"][0].lower().strip() if t["drug_names"] else t["nct_id"]
        existing = by_drug.get(primary)
        if existing is None or _phase_weight(t) > _phase_weight(existing):
            by_drug[primary] = t
        elif _phase_weight(t) == _phase_weight(existing):
            # tiebreak: recency
            if _recency_score(t) > _recency_score(existing):
                by_drug[primary] = t

    return list(by_drug.values())


def _prefilter(trials: list[dict], top_n: int = 30) -> list[dict]:
    """Score each trial and return top N."""
    scored = [
        (t, _phase_weight(t) * _recency_score(t))
        for t in trials
    ]
    scored.sort(key=lambda x: x[1], reverse=True)
    return [t for t, _ in scored[:top_n]]


async def fetch_trials(indication: str, refresh: bool = False) -> list[dict]:
    """Fetch, de-duplicate, and pre-filter trials for an indication."""
    from oncoci import cache

    cached = cache.get("clinicaltrials", "", indication, refresh=refresh)
    if cached is not None:
        return cached

    async with aiohttp.ClientSession() as session:
        # Pass 1: 200 most recently updated (any status)
        pass1_task = _fetch_page(
            session,
            indication,
            extra_params={
                "filter.overallStatus": "RECRUITING,ACTIVE_NOT_RECRUITING,NOT_YET_RECRUITING,COMPLETED",
                "sort": "LastUpdatePostDate:desc",
            },
            page_size=200,
        )
        # Pass 2: 50 COMPLETED trials sorted by enrollment (captures landmark approvals)
        pass2_task = _fetch_page(
            session,
            indication,
            extra_params={
                "filter.overallStatus": "COMPLETED",
                "sort": "EnrollmentCount:desc",
            },
            page_size=50,
        )

        results = await asyncio.gather(pass1_task, pass2_task, return_exceptions=True)

    pass1_studies, pass2_studies = results

    # Degrade gracefully if pass 2 fails
    if isinstance(pass1_studies, Exception):
        raise ClinicalTrialsError(str(pass1_studies))

    if isinstance(pass2_studies, Exception):
        import sys
        print(f"[warning] Could not fetch completed trials: {pass2_studies}", file=sys.stderr)
        pass2_studies = []

    all_raw = (pass1_studies or []) + (pass2_studies or [])
    if not all_raw:
        raise ClinicalTrialsNoResultsError(
            f"No trials found for '{indication}'. "
            "Try a broader indication term (e.g., 'lung cancer' instead of 'EGFR+ NSCLC 2L')."
        )

    parsed = [_parse_trial(s) for s in all_raw]
    deduped = _deduplicate(parsed)
    filtered = _prefilter(deduped, top_n=30)

    cache.set("clinicaltrials", "", indication, [t for t in filtered])
    return filtered
