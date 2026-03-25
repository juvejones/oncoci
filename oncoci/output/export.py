"""Export query results to JSON, CSV, or Markdown."""

import csv
import io
import json

from oncoci.scoring.schema import QueryResult


def to_json(result: QueryResult) -> str:
    return json.dumps(result.model_dump(), indent=2)


def to_csv(result: QueryResult) -> str:
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=[
            "rank", "nct_id", "drug_name", "sponsor", "phase",
            "modality", "moa_similarity_score", "patient_population_overlap",
            "competition_rationale",
        ],
        quoting=csv.QUOTE_ALL,
    )
    writer.writeheader()
    for asset in result.ranked_assets:
        writer.writerow(asset.model_dump())
    return output.getvalue()


def to_markdown(result: QueryResult) -> str:
    if not result.ranked_assets:
        return "_No competing assets found._\n"

    lines = [
        "| # | Asset | Sponsor | Phase | Modality | MOA Sim | Pop. Overlap | Why it competes |",
        "|---|-------|---------|-------|----------|---------|--------------|-----------------|",
    ]
    for a in result.ranked_assets:
        lines.append(
            f"| {a.rank} | {a.drug_name} | {a.sponsor} | {a.phase} "
            f"| {a.modality} | {a.moa_similarity_score:.2f} "
            f"| {a.patient_population_overlap} | {a.competition_rationale} |"
        )
    lines.append(f"\n_Landscape: {result.landscape_summary}_")
    return "\n".join(lines) + "\n"
