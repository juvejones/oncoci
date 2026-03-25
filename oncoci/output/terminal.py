"""Rich terminal output for oncoci query results."""

from rich.console import Console
from rich.table import Table
from rich import box

from oncoci.scoring.schema import QueryResult

console = Console()


def _truncate(s: str, max_len: int = 35) -> str:
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


def _phase_display(phase: str) -> str:
    mapping = {
        "PHASE3": "Phase III",
        "PHASE2": "Phase II",
        "PHASE1": "Phase I",
        "PHASE4": "Phase IV",
        "COMPLETED": "Approved",
        "NA": "N/A",
    }
    upper = phase.upper().replace(" ", "").replace("/", "_")
    return mapping.get(upper, phase)


def _score_bar(score: float) -> str:
    """Visual bar for MOA similarity score."""
    filled = round(score * 5)
    return "█" * filled + "░" * (5 - filled)


def _overlap_color(overlap: str) -> str:
    colors = {"high": "green", "medium": "yellow", "low": "red"}
    color = colors.get(overlap.lower(), "white")
    return f"[{color}]{overlap.title()}[/{color}]"


def print_results(result: QueryResult, target: str, indication: str) -> None:
    """Print ranked results as a Rich table."""
    if not result.ranked_assets:
        console.print(f"\n[yellow]No competing assets found for {target} in {indication}.[/yellow]")
        console.print("Try a broader indication term or check the spelling of the target.")
        return

    table = Table(
        title=f"Competing Assets: [bold]{target}[/bold] in [bold]{indication}[/bold]",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan",
        expand=False,
    )

    table.add_column("#", style="dim", width=3, justify="right")
    table.add_column("Asset", min_width=15, max_width=25)
    table.add_column("Sponsor", min_width=12, max_width=20)
    table.add_column("Phase", width=10)
    table.add_column("Modality", min_width=12, max_width=18)
    table.add_column("MOA Sim", width=10, justify="center")
    table.add_column("Pop. Overlap", width=12, justify="center")
    table.add_column("Why it competes", min_width=30)

    for asset in result.ranked_assets:
        table.add_row(
            str(asset.rank),
            _truncate(asset.drug_name, 25),
            _truncate(asset.sponsor, 20),
            _phase_display(asset.phase),
            _truncate(asset.modality, 18),
            f"{_score_bar(asset.moa_similarity_score)} {asset.moa_similarity_score:.2f}",
            _overlap_color(asset.patient_population_overlap),
            asset.competition_rationale,
        )

    console.print()
    console.print(table)
    console.print(f"\n[dim]Landscape: {result.landscape_summary}[/dim]")
    console.print(
        f"[dim]Candidates evaluated: {result.total_candidates_considered} · "
        "Data: ClinicalTrials.gov + ChEMBL · Ranked by: Claude AI[/dim]\n"
    )
