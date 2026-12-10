"""Concurrent job detail scraping with retries and partial results."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field

from playwright.async_api import Browser
from playwright.async_api import Error as PlaywrightError

from jobgrep.flow.detail_page import extract_job
from jobgrep.model import JobRecord
from jobgrep.schema import DetailSection

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class JobFailure:
    url: str
    error: str


@dataclass(slots=True)
class DetailResult:
    records: list[JobRecord] = field(default_factory=list)
    failures: list[JobFailure] = field(default_factory=list)


async def run_job_info(
    connector_id: str,
    detail: DetailSection,
    browser: Browser,
    urls: list[str],
    *,
    concurrency: int = 4,
    retries: int = 2,
    retry_delay_ms: int = 1000,
    navigation_timeout_ms: int = 30000,
    term: str | None = None,
) -> DetailResult:
    """Scrape every URL concurrently, collecting successful records and failures."""
    semaphore = asyncio.Semaphore(concurrency)

    async def worker(url: str) -> JobRecord:
        async with semaphore:
            return await _scrape_with_retries(
                browser,
                detail,
                connector_id=connector_id,
                url=url,
                term=term,
                navigation_timeout_ms=navigation_timeout_ms,
                retries=retries,
                retry_delay_ms=retry_delay_ms,
            )

    outcomes = await asyncio.gather(*(worker(url) for url in urls), return_exceptions=True)

    result = DetailResult()
    for url, outcome in zip(urls, outcomes, strict=True):
        if isinstance(outcome, BaseException):
            logger.warning("failed to scrape %s: %s", url, outcome)
            result.failures.append(JobFailure(url=url, error=str(outcome)))
        else:
            result.records.append(outcome)

    logger.info("scraped %d job(s), %d failure(s)", len(result.records), len(result.failures))
    return result


async def _scrape_with_retries(
    browser: Browser,
    detail: DetailSection,
    *,
    connector_id: str,
    url: str,
    term: str | None,
    navigation_timeout_ms: int,
    retries: int,
    retry_delay_ms: int,
) -> JobRecord:
    for attempt in range(retries + 1):
        page = await browser.new_page()
        try:
            return await extract_job(
                page,
                detail,
                connector_id=connector_id,
                url=url,
                term=term,
                navigation_timeout_ms=navigation_timeout_ms,
            )
        except PlaywrightError as exc:
            if attempt >= retries:
                raise
            delay_s = retry_delay_ms * (attempt + 1) / 1000
            logger.warning(
                "retrying %s in %.1fs (attempt %d/%d): %s",
                url,
                delay_s,
                attempt + 1,
                retries,
                exc,
            )
            await asyncio.sleep(delay_s)
        finally:
            await page.close()

    raise AssertionError("unreachable")  # pragma: no cover
