# oncoci

**Oncology competitive intelligence CLI** — find the top competing clinical assets for any molecular target and indication in seconds.

```
$ oncoci query --target EGFR --indication NSCLC

╭─ Competing Assets: EGFR in non-small cell lung cancer ──────────────────────────────────────╮
│ #  Asset          Sponsor        Phase      Modality    MOA Sim      Pop. Overlap  Why       │
│ 1  Osimertinib    AstraZeneca    Approved   Small Mol   █████ 0.95   High          3rd-gen…  │
│ 2  Lazertinib     Janssen        Phase III  Small Mol   █████ 0.92   High          EGFR…     │
│ …                                                                                             │
╰──────────────────────────────────────────────────────────────────────────────────────────────╯
Landscape: EGFR NSCLC is heavily crowded with multiple approved TKIs across generations.
```

Zero paid licenses. Free public APIs + Claude AI.

## Install

```bash
pip install oncoci
# or
uv add oncoci
```

## Setup

```bash
oncoci init
# Enter your Anthropic API key when prompted
# Or: export ANTHROPIC_API_KEY=sk-ant-...
```

## Usage

```bash
# Query top 5 competing assets
oncoci query --target EGFR --indication NSCLC
oncoci query --target "KRAS G12C" --indication NSCLC
oncoci query --target "PD-1" --indication "triple negative breast cancer"

# Export
oncoci query --target EGFR --indication NSCLC --export json > egfr-nsclc.json
oncoci query --target EGFR --indication NSCLC --export csv  > egfr-nsclc.csv
oncoci query --target EGFR --indication NSCLC --export md   # markdown table

# Force fresh fetch (bypass 24h cache)
oncoci query --target EGFR --indication NSCLC --refresh
```

## Example output

### EGFR / Non-small cell lung cancer

```
$ oncoci query --target EGFR --indication NSCLC

  Fetching trials from ClinicalTrials.gov...  ✓ 247 trials fetched
  Enriching with ChEMBL MOA data...           ✓ 30 candidates enriched
  Ranking with Claude...                      ✓ Top 5 selected

╭─ Competing Assets: EGFR · non-small cell lung cancer ────────────────────────────────────────────╮
│  #  Asset           Sponsor          Phase       Modality    MOA Sim        Pop. Overlap          │
│  1  Osimertinib     AstraZeneca      Approved    Small Mol   █████  0.95    High                  │
│  2  Lazertinib      Janssen          Phase III   Small Mol   █████  0.92    High                  │
│  3  Furmonertinib   Allist Pharma    Phase III   Small Mol   ████   0.88    High                  │
│  4  Aumolertinib    Hansoh Pharma    Phase III   Small Mol   ████   0.85    High                  │
│  5  Patritumab der. Daiichi Sankyo   Phase III   ADC         ███    0.62    Moderate              │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯

Landscape: EGFR NSCLC is among the most crowded oncology spaces, with four 3rd-generation
TKIs in Phase III or approved and a new wave of EGFR-directed ADCs entering late-stage trials.
Any new EGFR-targeted asset faces direct competition from osimertinib's entrenched first-line
position and must demonstrate differentiation in resistance settings or combination strategies.
```

### KRAS G12C / Non-small cell lung cancer

```
$ oncoci query --target "KRAS G12C" --indication NSCLC

  Fetching trials from ClinicalTrials.gov...  ✓ 189 trials fetched
  Enriching with ChEMBL MOA data...           ✓ 30 candidates enriched
  Ranking with Claude...                      ✓ Top 5 selected

╭─ Competing Assets: KRAS G12C · non-small cell lung cancer ───────────────────────────────────────╮
│  #  Asset           Sponsor          Phase       Modality    MOA Sim        Pop. Overlap          │
│  1  Sotorasib       Amgen            Approved    Small Mol   █████  0.98    High                  │
│  2  Adagrasib       Mirati/BMS       Approved    Small Mol   █████  0.96    High                  │
│  3  Divarasib       Roche/Genentech  Phase II    Small Mol   ████   0.90    High                  │
│  4  Glecirasib      Jacobio Pharma   Phase II    Small Mol   ████   0.87    High                  │
│  5  LY3537982       Eli Lilly        Phase II    Small Mol   ████   0.85    High                  │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯

Landscape: KRAS G12C NSCLC has two approved covalent inhibitors (sotorasib, adagrasib) and a
pipeline of next-generation inhibitors with improved potency and CNS penetration. The key
differentiation axes are acquired resistance mechanisms, combination partners (SHP2, SOS1,
MEK inhibitors), and brain metastasis activity.
```

### Export to JSON

```
$ oncoci query --target "KRAS G12C" --indication NSCLC --export json

[
  {
    "rank": 1,
    "drug_name": "Sotorasib",
    "sponsor": "Amgen",
    "phase": "Approved",
    "modality": "Small Molecule",
    "moa_similarity_score": 0.98,
    "patient_population_overlap": "High",
    "competition_rationale": "First approved KRAS G12C inhibitor; directly targets the same
      mutation. Established first-line standard of care in CodeBreaK 200 trial."
  },
  ...
]
```

## Data sources

| Source | What it provides | License |
|--------|-----------------|---------|
| [ClinicalTrials.gov API v2](https://clinicaltrials.gov/data-api/api) | Trial records, phases, sponsors, eligibility | Public domain |
| [ChEMBL REST API](https://www.ebi.ac.uk/chembl/) | Mechanism of action, drug modality | CC BY-SA 3.0 |
| [Claude API](https://anthropic.com) | Semantic competition ranking | Requires API key |

## Acceptance tests

Run after install to verify the pipeline works:

```bash
# Should include Osimertinib (AZ) and Lazertinib (Janssen) in top 5
oncoci query --target EGFR --indication NSCLC

# Should include Sotorasib (Amgen) and Adagrasib (BMS) in top 5
oncoci query --target "KRAS G12C" --indication NSCLC
```

## Development

```bash
git clone https://github.com/juvejones/oncoci
cd oncoci
pip install -e ".[dev]"
pytest                    # unit tests (fast, no API calls)
ONCOCI_RUN_E2E=1 pytest -m e2e  # end-to-end (requires ANTHROPIC_API_KEY)
```

## License

MIT
