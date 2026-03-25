"""oncoci CLI — oncology competitive intelligence."""

import asyncio
import sys

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from oncoci import cache as cache_mod
from oncoci.config import ConfigError, get_api_key, write_api_key
from oncoci.normalize import normalize
from oncoci.scoring.ranker import RankerError, rank
from oncoci.sources.chembl import enrich_trials
from oncoci.sources.clinicaltrials import ClinicalTrialsError, ClinicalTrialsNoResultsError, fetch_trials

console = Console()


@click.group()
def cli():
    """oncoci — find competing clinical assets for any oncology target."""
    pass


@cli.command()
def init():
    """Set up your Anthropic API key."""
    import os

    existing_env = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if existing_env:
        console.print(
            "[yellow]ANTHROPIC_API_KEY is already set as an environment variable.[/yellow]"
        )
        if not click.confirm("Overwrite with a config file entry?", default=False):
            console.print("[green]Using environment variable. No changes made.[/green]")
            return

    key = click.prompt("Enter your Anthropic API key", hide_input=True).strip()
    if not key:
        console.print("[red]Error: API key cannot be blank.[/red]")
        sys.exit(1)

    write_api_key(key)
    console.print("[green]✓ API key saved to ~/.oncoci/config.yaml[/green]")
    console.print("Run [bold]oncoci query --target EGFR --indication NSCLC[/bold] to test.")


@cli.command()
@click.option("--target", "-t", required=True, help="Molecular target (e.g. EGFR, KRAS G12C, PD-1)")
@click.option("--indication", "-i", required=True, help="Oncology indication (e.g. NSCLC, TNBC)")
@click.option(
    "--export",
    type=click.Choice(["json", "csv", "md"]),
    default=None,
    help="Export format (outputs to stdout)",
)
@click.option("--refresh", is_flag=True, help="Bypass cache and fetch fresh data")
def query(target: str, indication: str, export: str | None, refresh: bool):
    """Find the top 5 competing clinical assets for a target/indication."""
    try:
        api_key = get_api_key()
    except ConfigError as e:
        console.print(f"[red]{e}[/red]")
        sys.exit(1)

    normalized_indication = normalize(indication)

    # Check full result cache first (warm path)
    cached_result = cache_mod.get("result", target, indication, refresh=refresh)
    if cached_result is not None:
        from oncoci.scoring.schema import QueryResult
        result = QueryResult(**cached_result)
        _output(result, target, indication, export)
        return

    # Cold path — fetch, enrich, rank
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
        console=console,
    ) as progress:
        task = progress.add_task("Fetching trials from ClinicalTrials.gov…", total=None)

        try:
            trials = asyncio.run(fetch_trials(normalized_indication, refresh=refresh))
        except ClinicalTrialsNoResultsError as e:
            console.print(f"[yellow]{e}[/yellow]")
            sys.exit(1)
        except ClinicalTrialsError as e:
            console.print(f"[red]{e}[/red]")
            sys.exit(1)

        progress.update(task, description=f"Enriching {len(trials)} candidates with ChEMBL…")
        trials = asyncio.run(enrich_trials(trials))

        progress.update(task, description="Ranking with Claude AI…")
        try:
            result = rank(target, normalized_indication, trials, api_key)
        except RankerError as e:
            console.print(f"[red]{e}[/red]")
            sys.exit(1)

    # Cache the result
    cache_mod.set("result", target, indication, result.model_dump())

    _output(result, target, indication, export)


def _output(result, target: str, indication: str, export: str | None) -> None:
    if export == "json":
        from oncoci.output.export import to_json
        click.echo(to_json(result))
    elif export == "csv":
        from oncoci.output.export import to_csv
        click.echo(to_csv(result))
    elif export == "md":
        from oncoci.output.export import to_markdown
        click.echo(to_markdown(result))
    else:
        from oncoci.output.terminal import print_results
        print_results(result, target, indication)
