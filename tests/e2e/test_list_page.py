from __future__ import annotations

from pathlib import Path

from playwright.async_api import Page

from jobgrep.config import load_connector
from jobgrep.flow import resolve_list_url, run_job_list
from jobgrep.schema import (
    Action,
    ActionType,
    ListSection,
    Locator,
    Pagination,
    PaginationMode,
    Step,
    Strategy,
)


def _list_section() -> ListSection:
    return ListSection(
        pagination=Pagination(
            mode=PaginationMode.NONE,
            extract=Step(
                name="links",
                action=Action(type=ActionType.EXTRACT),
                locator=Locator(strategy=Strategy.CSS, value="a"),
            ),
        )
    )


def test_resolve_list_url_for_local_file(tmp_path: Path) -> None:
    mock = tmp_path / "page.html"
    mock.write_text("<html></html>", encoding="utf-8")

    job_list = _list_section()
    job_list.url = str(mock)

    assert resolve_list_url(job_list) == mock.resolve().as_uri()


def test_resolve_list_url_relative_to_base() -> None:
    job_list = _list_section()
    job_list.url = "backend"

    assert (
        resolve_list_url(job_list, base_url="https://example.com/vagas/")
        == "https://example.com/vagas/backend"
    )


async def test_run_job_list_on_example_connector(page: Page, repo_root: Path) -> None:
    connector = load_connector(repo_root / "connectors" / "example.yml")
    connector.list.url = (repo_root / "tests/e2e/html_mocks/index.html").as_uri()
    connector.list.pagination.wait.timeout_ms = 300

    links = await run_job_list(connector.list, page)

    assert len(links) == 1
    assert links[0].endswith("/tests/e2e/html_mocks/detail.html")
