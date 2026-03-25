"""ChEMBL REST API client — async, concurrency=10.

Name normalization pipeline:
  1. Strip dosage/route info
  2. Strip salt forms
  3. Brand → generic lookup (data/brand_names.json)
  4. ChEMBL exact match → fuzzy (Levenshtein ≤ 2)
  5. PubChem fallback for canonical name
  6. Unknown if all fail
"""

import asyncio
import json
import re
import sys
from pathlib import Path
from typing import Any

import aiohttp

CHEMBL_URL = "https://www.ebi.ac.uk/chembl/api/data/molecule"
PUBCHEM_URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{name}/JSON"

SALT_SUFFIXES = re.compile(
    r"\s+(mesylate|hydrochloride|sodium|acetate|phosphate|sulfate|tartrate|maleate|fumarate|citrate|tosylate|besylate)$",
    re.IGNORECASE,
)
DOSAGE_PATTERN = re.compile(
    r"\s+\d[\d.]*\s*(mg|mcg|g|ml|mg/ml|mg/kg)[^\s,]*",
    re.IGNORECASE,
)
ROUTE_PATTERN = re.compile(
    r"\s+(oral|iv|intravenous|subcutaneous|sc|im|intramuscular|topical|inhaled|infusion)$",
    re.IGNORECASE,
)

_BRAND_NAMES: dict[str, str] | None = None


def _load_brand_names() -> dict[str, str]:
    global _BRAND_NAMES
    if _BRAND_NAMES is None:
        path = Path(__file__).parent.parent / "data" / "brand_names.json"
        with open(path) as f:
            _BRAND_NAMES = json.load(f)
    return _BRAND_NAMES


def _normalize_name(name: str) -> str:
    """Strip dosage, salt forms, and route info."""
    name = DOSAGE_PATTERN.sub("", name).strip()
    name = ROUTE_PATTERN.sub("", name).strip()
    name = SALT_SUFFIXES.sub("", name).strip()
    # Strip trailing parenthetical: "Osimertinib (AZD9291)" → "Osimertinib"
    name = re.sub(r"\s*\(.*\)$", "", name).strip()
    return name


def _levenshtein(a: str, b: str) -> int:
    a, b = a.lower(), b.lower()
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a):
        curr = [i + 1]
        for j, cb in enumerate(b):
            curr.append(min(prev[j + 1] + 1, curr[j] + 1, prev[j] + (ca != cb)))
        prev = curr
    return prev[-1]


async def _chembl_lookup(session: aiohttp.ClientSession, name: str) -> dict | None:
    """Query ChEMBL by preferred name (exact then fuzzy)."""
    params = {"pref_name__icontains": name, "format": "json", "limit": 5}
    try:
        async with session.get(
            CHEMBL_URL, params=params, timeout=aiohttp.ClientTimeout(total=10)
        ) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            molecules = data.get("molecules", [])
            if not molecules:
                return None
            # Prefer exact match, then Levenshtein ≤ 2
            name_lower = name.lower()
            for mol in molecules:
                pref = (mol.get("pref_name") or "").lower()
                if pref == name_lower:
                    return mol
            for mol in molecules:
                pref = (mol.get("pref_name") or "").lower()
                if _levenshtein(pref, name_lower) <= 2:
                    return mol
            return None
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return None


async def _pubchem_canonical(session: aiohttp.ClientSession, name: str) -> str | None:
    """Look up canonical name via PubChem."""
    url = PUBCHEM_URL.format(name=name.replace(" ", "%20"))
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            props = data.get("PC_Compounds", [{}])[0].get("props", [])
            for prop in props:
                urn = prop.get("urn", {})
                if urn.get("label") == "IUPAC Name" and urn.get("name") == "Preferred":
                    return prop.get("value", {}).get("sval")
            # Fallback: try synonyms list
            synon_section = data.get("PC_Compounds", [{}])[0].get("synonyms", [])
            if synon_section:
                return synon_section[0]
            return None
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return None


def _extract_moa(mol: dict) -> dict:
    """Extract drug_type and mechanism from ChEMBL molecule record."""
    drug_type = (mol.get("molecule_type") or "unknown").title()
    mechanisms = mol.get("molecule_mechanisms", [])
    moa = mechanisms[0].get("mechanism_of_action", "unknown") if mechanisms else "unknown"
    return {"modality": drug_type, "moa": moa}


async def enrich_trial(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    trial: dict,
    chembl_down: list[bool],
) -> dict:
    """Enrich a single trial record with ChEMBL MOA/modality."""
    if chembl_down[0]:
        return trial  # already flagged as down, skip

    drug_names = trial.get("drug_names", [])
    if not drug_names:
        return trial

    primary_name = drug_names[0]
    brand_map = _load_brand_names()

    async with sem:
        # Step 1: brand → generic
        generic = brand_map.get(primary_name) or brand_map.get(primary_name.title())
        lookup_name = generic or primary_name

        # Step 2: normalize
        normalized = _normalize_name(lookup_name)

        # Step 3: ChEMBL lookup
        mol = await _chembl_lookup(session, normalized)

        # Step 4: PubChem fallback
        if mol is None:
            canonical = await _pubchem_canonical(session, normalized)
            if canonical:
                mol = await _chembl_lookup(session, canonical)

        if mol is not None:
            trial.update(_extract_moa(mol))

    return trial


async def enrich_trials(trials: list[dict]) -> list[dict]:
    """Enrich all trials with ChEMBL MOA/modality. Concurrency=10."""
    sem = asyncio.Semaphore(10)
    chembl_down = [False]

    async with aiohttp.ClientSession() as session:
        # Quick health check
        try:
            async with session.get(
                f"{CHEMBL_URL}?format=json&limit=1", timeout=aiohttp.ClientTimeout(total=5)
            ) as resp:
                if resp.status != 200:
                    chembl_down[0] = True
        except (aiohttp.ClientError, asyncio.TimeoutError):
            chembl_down[0] = True

        if chembl_down[0]:
            print(
                "[warning] ChEMBL unavailable — modality/MOA data will be incomplete.",
                file=sys.stderr,
            )
            return trials

        tasks = [enrich_trial(session, sem, trial, chembl_down) for trial in trials]
        return await asyncio.gather(*tasks)
