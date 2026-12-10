from __future__ import annotations

from pathlib import Path

from jobgrep.config import load_connector
from jobgrep.flow import run_searches
from jobgrep.schema import Search, Settings


async def test_run_searches_dedupes_across_terms(repo_root: Path) -> None:
    connector = load_connector(repo_root / "connectors" / "example.yml")
    connector.list.url = (repo_root / "tests/e2e/html_mocks/index.html").as_uri()
    connector.list.pagination.wait.timeout_ms = 200

    settings = Settings()
    settings.runtime.concurrency = 2
    settings.runtime.retries = 0
    settings.runtime.navigation_timeout_ms = 5000

    reports = await run_searches(
        settings,
        {"example": connector},
        [Search(connector="example", terms=["dev", "backend"])],
    )

    assert len(reports) == 1
    assert reports[0].connector_id == "example"
    assert len(reports[0].records) == 1
    assert reports[0].records[0].term == "dev"
    assert reports[0].records[0].data["Title"] == "Desenvolvedor Backend (Node.js)"


async def test_run_searches_filters_term(repo_root: Path) -> None:
    connector = load_connector(repo_root / "connectors" / "example.yml")
    connector.list.url = (repo_root / "tests/e2e/html_mocks/index.html").as_uri()
    connector.list.pagination.wait.timeout_ms = 200

    settings = Settings()
    settings.runtime.retries = 0
    settings.runtime.navigation_timeout_ms = 5000

    reports = await run_searches(
        settings,
        {"example": connector},
        [Search(connector="example", terms=["dev", "backend"])],
        term="backend",
    )

    assert len(reports) == 1
    assert reports[0].records[0].term == "backend"
