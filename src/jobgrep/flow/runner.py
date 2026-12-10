"""Orchestrate searches: list pages, detail scraping and report grouping."""

from __future__ import annotations

import logging

from playwright.async_api import Browser, BrowserContext, Playwright, async_playwright
from playwright.async_api import Error as PlaywrightError

from jobgrep.config import render_connector
from jobgrep.errors import ConfigError, JobgrepError, UnknownConnectorError
from jobgrep.flow.detail import run_job_info
from jobgrep.flow.list_page import run_job_list
from jobgrep.model import JobFailure
from jobgrep.report.base import ConnectorReport
from jobgrep.schema import Connector, Search, Settings

logger = logging.getLogger(__name__)


async def run_searches(
    settings: Settings,
    connectors: dict[str, Connector],
    searches: list[Search],
    *,
    connector: str | None = None,
    term: str | None = None,
) -> list[ConnectorReport]:
    """Run every selected search and return one report per connector."""
    selected = _select_searches(connectors, searches, connector=connector, term=term)

    reports: dict[str, ConnectorReport] = {}
    seen: dict[str, set[str]] = {}

    async with async_playwright() as playwright:
        browser = await _launch(playwright, settings)
        context = await browser.new_context(
            viewport={
                "width": settings.browser.viewport_width,
                "height": settings.browser.viewport_height,
            },
            user_agent=settings.browser.user_agent,
        )
        try:
            for search, current_term in selected:
                await _run_one(
                    context,
                    settings,
                    connectors[search.connector],
                    search,
                    current_term,
                    reports,
                    seen,
                )
        finally:
            await context.close()
            await browser.close()

    return list(reports.values())


def _select_searches(
    connectors: dict[str, Connector],
    searches: list[Search],
    *,
    connector: str | None,
    term: str | None,
) -> list[tuple[Search, str | None]]:
    if connector is not None and connector not in connectors:
        available = ", ".join(sorted(connectors)) or "<none>"
        raise UnknownConnectorError(f"unknown connector '{connector}' (available: {available})")

    selected: list[tuple[Search, str | None]] = []
    for search in searches:
        if connector is not None and search.connector != connector:
            continue

        if term is not None:
            terms: list[str | None] = [t for t in search.terms if t == term]
            if not terms:
                continue
        else:
            terms = list(search.terms) or [None]

        selected.extend((search, item) for item in terms)

    if not selected:
        raise ConfigError("no searches matched the given filters")
    return selected


async def _run_one(
    context: BrowserContext,
    settings: Settings,
    connector: Connector,
    search: Search,
    term: str | None,
    reports: dict[str, ConnectorReport],
    seen: dict[str, set[str]],
) -> None:
    report = reports.setdefault(connector.id, ConnectorReport(connector.id))
    rendered = render_connector(connector, search.placeholder_values(term))
    logger.info("[%s] searching term=%s", connector.id, term or "-")

    page = await context.new_page()
    try:
        links = await run_job_list(
            rendered.list,
            page,
            base_url=rendered.base_url,
            navigation_timeout_ms=settings.runtime.navigation_timeout_ms,
        )
    except (PlaywrightError, JobgrepError) as exc:
        logger.error("[%s] list page failed: %s", connector.id, exc)
        report.failures.append(
            JobFailure(
                url=rendered.list.url or rendered.base_url or "",
                error=f"list page failed: {exc}",
            )
        )
        return
    finally:
        await page.close()

    known = seen.setdefault(connector.id, set())
    new_links = [link for link in links if link not in known]
    known.update(new_links)
    logger.info("[%s] found %d link(s), %d new", connector.id, len(links), len(new_links))
    if not new_links:
        return

    detail = await run_job_info(
        connector.id,
        rendered.detail,
        context,
        new_links,
        concurrency=settings.runtime.concurrency,
        retries=settings.runtime.retries,
        retry_delay_ms=settings.runtime.retry_delay_ms,
        navigation_timeout_ms=settings.runtime.navigation_timeout_ms,
        term=term,
    )
    report.records.extend(detail.records)
    report.failures.extend(detail.failures)


async def _launch(playwright: Playwright, settings: Settings) -> Browser:
    headless = settings.browser.headless
    slow_mo = settings.browser.slow_mo_ms
    if settings.browser.channel:
        return await playwright.chromium.launch(
            headless=headless, slow_mo=slow_mo, channel=settings.browser.channel
        )
    return await playwright.chromium.launch(headless=headless, slow_mo=slow_mo)
