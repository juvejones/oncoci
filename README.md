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
git clone https://github.com/yourusername/oncoci
cd oncoci
pip install -e ".[dev]"
pytest                    # unit tests (fast, no API calls)
ONCOCI_RUN_E2E=1 pytest -m e2e  # end-to-end (requires ANTHROPIC_API_KEY)
```

## License

MIT
