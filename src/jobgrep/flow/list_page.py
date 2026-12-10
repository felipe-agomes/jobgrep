"""Navigate to a job list page and collect its job links."""

from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from playwright.async_api import Page

from jobgrep.engine import execute_steps
from jobgrep.errors import ConfigError
from jobgrep.flow.pagination import extract_all_pages
from jobgrep.schema import ListSection

logger = logging.getLogger(__name__)


def resolve_list_url(job_list: ListSection, base_url: str | None = None) -> str:
    """Resolve the entry URL from ``list.url`` / ``base_url``.

    Supports absolute URLs, URLs relative to *base_url* and local file paths
    (useful for the HTML mocks used in tests).
    """
    url = job_list.url or base_url
    if url is None:  # pragma: no cover - guarded by schema validation
        raise ConfigError("connector has no list url")

    if urlsplit(url).scheme:
        return url

    if base_url:
        return urljoin(base_url, url)

    path = Path(url)
    if path.exists():
        return path.resolve().as_uri()

    raise ConfigError(f"cannot resolve list url: {url!r}")


async def run_job_list(
    job_list: ListSection,
    page: Page,
    *,
    base_url: str | None = None,
    navigation_timeout_ms: int = 30000,
) -> list[str]:
    """Open the search page, run its steps and extract every job URL."""
    target = resolve_list_url(job_list, base_url)
    logger.info("navigating to %s", target)

    await page.goto(
        target,
        wait_until="domcontentloaded",
        timeout=navigation_timeout_ms,
    )
    await execute_steps(page, job_list.steps)

    return await extract_all_pages(
        page, job_list.pagination, navigation_timeout_ms=navigation_timeout_ms
    )
