"""Indication normalization — MeSH synonym table + passthrough fallback."""

import json
from pathlib import Path

_TABLE: dict[str, list[str]] | None = None


def _load() -> dict[str, list[str]]:
    global _TABLE
    if _TABLE is None:
        path = Path(__file__).parent / "data" / "indications.json"
        with open(path) as f:
            _TABLE = json.load(f)
    return _TABLE


def normalize(indication: str) -> str:
    """Return canonical MeSH term if known, else return the raw input."""
    table = _load()
    lower = indication.lower().strip()
    for canonical, synonyms in table.items():
        if lower == canonical.lower() or lower in [s.lower() for s in synonyms]:
            # Return the first synonym (full MeSH name) for API query
            return synonyms[0] if synonyms else canonical
    return indication  # passthrough — ClinicalTrials.gov handles free text
