"""Claude API ranker — semantic MOA similarity + competition ranking."""

import json
import time

import anthropic
from pydantic import ValidationError

from oncoci.scoring.schema import QueryResult

MODEL = "claude-sonnet-4-6"
MAX_RETRIES = 3
BACKOFF_BASE = 2.0  # seconds


SYSTEM_PROMPT = """\
You are an oncology drug development expert with deep knowledge of clinical-stage assets,
mechanisms of action, and patient population selection strategies.
Always respond with valid JSON only — no preamble, no explanation outside the JSON object.
"""

USER_PROMPT_TEMPLATE = """\
Your task: identify which of these clinical assets compete most directly with a new drug
targeting {target} in {indication}.

Two assets compete if they:
1. Target the same or overlapping patient population (similar eligibility criteria,
   same biomarker selection, same line of therapy)
2. Have similar mechanism of action or target the same pathway
3. Are in an active or advanced clinical stage (approved, phase III, or phase II weighted higher)

Here are the {n_candidates} candidate assets (JSON):
{trial_records}

Return a JSON object with this EXACT schema (no other text):
{{
  "ranked_assets": [
    {{
      "rank": 1,
      "nct_id": "NCT...",
      "drug_name": "string",
      "sponsor": "string",
      "phase": "Approved|III|II|I",
      "modality": "Small Molecule|Antibody|ADC|Cell Therapy|unknown",
      "moa_similarity_score": 0.95,
      "patient_population_overlap": "high",
      "competition_rationale": "1-2 sentence explanation"
    }}
  ],
  "total_candidates_considered": {n_candidates},
  "landscape_summary": "1-2 sentence summary of the competitive landscape for {target} in {indication}"
}}

MOA similarity score rubric (0.0–1.0) — calibrated anchors:
- 1.0: Same target, same mechanism (e.g., both 3rd-gen EGFR TKIs targeting T790M)
- 0.8: Same target, different modality (e.g., EGFR TKI vs. EGFR antibody)
- 0.5: Adjacent pathway, likely same patient population (e.g., EGFR TKI vs. ALK inhibitor in NSCLC)
- 0.2: Unrelated MOA but competing in same indication/patient selection
- 0.0: Completely unrelated mechanism and patient population

Think step by step:
1. Does this drug target the same molecular target as {target}? → 0.8–1.0
2. Same signaling pathway, different target? → 0.6–0.8
3. Different pathway but same histology/biomarker selection? → 0.3–0.5
4. Same indication, unrelated biology? → 0.1–0.2
If MOA is unknown, estimate from drug class in trial title and flag: "MOA inferred from trial data."

patient_population_overlap values: "high" (same biomarker selection + line of therapy),
"medium" (same histology, different selection), "low" (broad indication overlap only).

Return the top 5 assets by combined competition score. If fewer than 5 candidates exist,
return all of them.
"""


def _build_trial_record(trial: dict) -> dict:
    """Select fields relevant for ranking."""
    return {
        "nct_id": trial.get("nct_id", ""),
        "brief_title": trial.get("brief_title", ""),
        "status": trial.get("status", ""),
        "phase": trial.get("phase", ""),
        "sponsor": trial.get("sponsor", ""),
        "drug_names": trial.get("drug_names", []),
        "conditions": trial.get("conditions", []),
        "modality": trial.get("modality", "unknown"),
        "moa": trial.get("moa", "unknown"),
        "eligibility_snippet": trial.get("eligibility_snippet", ""),
    }


class RankerError(Exception):
    pass


def rank(target: str, indication: str, trials: list[dict], api_key: str) -> QueryResult:
    """Call Claude to rank trials by competition relevance. Retries on malformed JSON."""
    client = anthropic.Anthropic(api_key=api_key)

    records = [_build_trial_record(t) for t in trials]
    user_prompt = USER_PROMPT_TEMPLATE.format(
        target=target,
        indication=indication,
        n_candidates=len(records),
        trial_records=json.dumps(records, indent=2),
    )

    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            extra = ""
            if attempt > 1:
                extra = "\n\nIMPORTANT: Respond ONLY with valid JSON. No text before or after the JSON object."

            message = client.messages.create(
                model=MODEL,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt + extra}],
            )
            raw = message.content[0].text.strip()

            # Strip accidental markdown fences
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()

            data = json.loads(raw)
            return QueryResult(**data)

        except anthropic.AuthenticationError:
            raise RankerError(
                "Invalid Anthropic API key. Run `oncoci init` to reconfigure."
            )
        except anthropic.RateLimitError as e:
            last_error = e
            if attempt < MAX_RETRIES:
                wait = BACKOFF_BASE ** attempt
                time.sleep(wait)
            continue
        except (json.JSONDecodeError, ValidationError, KeyError) as e:
            last_error = e
            if attempt < MAX_RETRIES:
                continue
            break

    if isinstance(last_error, anthropic.RateLimitError):
        raise RankerError(
            "Claude API rate limit exceeded after 3 attempts. Try again in 60 seconds."
        )

    raise RankerError(
        f"Unexpected response from Claude after {MAX_RETRIES} attempts: {last_error}\n"
        "Please file an issue at https://github.com/yourusername/oncoci/issues"
    )
