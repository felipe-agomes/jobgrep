"""jobgrep command line interface."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from jobgrep import __version__
from jobgrep.config import (
    load_connectors,
    load_for_searches,
    load_searches,
    load_settings,
    render_connector,
)
from jobgrep.errors import JobgrepError
from jobgrep.schema import Connector, Settings

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Configurable job listing scraper driven by YAML connectors.",
)
console = Console()


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"jobgrep {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show the version and exit.",
    ),
) -> None:
    """Search job portals using declarative connectors."""


def _connectors_table(connectors: dict[str, Connector]) -> Table:
    table = Table(title="Connectors")
    table.add_column("id", style="cyan", no_wrap=True)
    table.add_column("source")
    table.add_column("list url")
    table.add_column("steps", justify="right")
    table.add_column("fields", justify="right")

    for connector in connectors.values():
        table.add_row(
            connector.id,
            connector.source.value,
            connector.list.url or connector.base_url or "",
            str(len(connector.list.steps)),
            str(len(connector.detail.fields)),
        )
    return table


def _print_settings(settings: Settings) -> None:
    runtime = settings.runtime
    output = settings.output
    formats = ", ".join(fmt.value for fmt in output.formats)
    console.print(
        "[dim]settings:[/] "
        f"headless={settings.browser.headless} "
        f"concurrency={runtime.concurrency} "
        f"retries={runtime.retries} "
        f"formats={formats}"
    )


@app.command()
def validate(
    connectors: Path = typer.Option(
        Path("connectors"), "--connectors", "-c", help="Directory with connector YAML files."
    ),
    searches: Path = typer.Option(Path("searches.yaml"), "--searches", "-s", help="Searches file."),
    settings: Path = typer.Option(
        Path("settings.yaml"), "--settings", help="Global settings file."
    ),
) -> None:
    """Validate settings, searches and every connector without a browser."""
    try:
        if settings.exists():
            runtime_settings = load_settings(settings)
            _print_settings(runtime_settings)
        else:
            console.print(f"[dim]settings:[/] {settings} not found, using defaults")

        search_entries = load_searches(searches)
        loaded = load_for_searches(connectors, search_entries)

        # Render every term too, so bad placeholders fail before the browser.
        for search in search_entries:
            connector = loaded[search.connector]
            terms = search.terms or [None]
            for term in terms:
                render_connector(connector, search.placeholder_values(term))
    except JobgrepError as exc:
        console.print(f"[bold red]error:[/] {exc}")
        raise typer.Exit(code=1) from exc

    console.print(_connectors_table(loaded))
    console.print(
        f"[green]OK[/] {len(loaded)} connector(s), "
        f"{len(search_entries)} search entr{'y' if len(search_entries) == 1 else 'ies'}."
    )


@app.command("list-connectors")
def list_connectors(
    connectors: Path = typer.Option(
        Path("connectors"), "--connectors", "-c", help="Directory with connector YAML files."
    ),
) -> None:
    """List the available connectors and their ids."""
    try:
        loaded = load_connectors(connectors)
    except JobgrepError as exc:
        console.print(f"[bold red]error:[/] {exc}")
        raise typer.Exit(code=1) from exc

    console.print(_connectors_table(loaded))


@app.command()
def run(
    searches: Path = typer.Option(Path("searches.yaml"), "--searches", "-s", help="Searches file."),
    connectors: Path = typer.Option(
        Path("connectors"), "--connectors", "-c", help="Directory with connector YAML files."
    ),
) -> None:
    """Run the configured searches (available from stage 3 onwards)."""
    console.print(
        f"[yellow]not available yet:[/] would run [cyan]{searches}[/] using connectors "
        f"from [cyan]{connectors}[/].\n"
        "The scraper engine arrives in stage 2 and pagination/reporting in stage 3."
    )
    raise typer.Exit(code=2)


if __name__ == "__main__":
    app()
