from __future__ import annotations

from pathlib import Path

from playwright.async_api import Browser, Page

from jobgrep.flow import extract_job, run_job_info
from jobgrep.schema import (
    Action,
    ActionType,
    DetailSection,
    ExtractAs,
    FieldSpec,
    Locator,
    MultipleMode,
    Step,
    Strategy,
)


def _detail() -> DetailSection:
    return DetailSection(
        steps=[
            Step(
                name="Reject cookie",
                optional=True,
                action=Action(type=ActionType.CLICK),
                locator=Locator(
                    strategy=Strategy.ROLE,
                    role="button",
                    name="Decline",
                    frame=["#ifrmCookieBanner"],
                ),
            )
        ],
        fields=[
            FieldSpec(name="Title", locator=Locator(strategy=Strategy.CSS, value="h1")),
            FieldSpec(
                name="Description",
                action=Action(
                    type=ActionType.EXTRACT,
                    extract_as=ExtractAs.TEXT,
                    multiple=MultipleMode.JOIN,
                ),
                locator=Locator(strategy=Strategy.CSS, value=".slds-tabs_scoped__content"),
            ),
            FieldSpec(
                name="Requirements",
                action=Action(type=ActionType.EXTRACT, extract_as=ExtractAs.TEXT),
                locator=Locator(strategy=Strategy.CSS, value="li"),
                multiple=MultipleMode.LIST,
            ),
            FieldSpec(
                name="Missing",
                locator=Locator(strategy=Strategy.CSS, value="#does-not-exist"),
            ),
        ],
    )


async def test_extract_job_fields(page: Page, repo_root: Path) -> None:
    url = (repo_root / "tests/e2e/html_mocks/detail.html").as_uri()

    record = await extract_job(page, _detail(), connector_id="mock", url=url)

    assert record.connector_id == "mock"
    assert record.url == url
    assert record.data["Title"] == "Desenvolvedor Backend (Node.js)"
    assert "TypeScript" in record.data["Description"]
    assert len(record.data["Requirements"].splitlines()) == 3
    assert record.data["Missing"] == ""


async def test_run_job_info_collects_failures(browser: Browser, repo_root: Path) -> None:
    detail = DetailSection(
        fields=[FieldSpec(name="Title", locator=Locator(strategy=Strategy.CSS, value="h1"))]
    )
    good = (repo_root / "tests/e2e/html_mocks/detail.html").as_uri()
    bad = (repo_root / "tests/e2e/html_mocks/does-not-exist.html").as_uri()

    result = await run_job_info(
        "mock",
        detail,
        browser,
        [good, bad, good],
        concurrency=2,
        retries=0,
    )

    assert len(result.records) == 2
    assert len(result.failures) == 1
    assert result.failures[0].url == bad
    assert all(
        record.data["Title"] == "Desenvolvedor Backend (Node.js)" for record in result.records
    )
