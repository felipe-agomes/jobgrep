"""Walk through the job list pages and collect job URLs."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from time import monotonic

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

from jobgrep.config.placeholders import render_placeholders
from jobgrep.engine import ActionResult, execute_step, resolve_locator
from jobgrep.model import Deduplicator, resolve_url
from jobgrep.schema import Pagination, PaginationMode, PaginationWait, Step, WaitChange

logger = logging.getLogger(__name__)

POLL_INTERVAL_S = 0.1


async def extract_all_pages(
    page: Page,
    pagination: Pagination,
    *,
    navigation_timeout_ms: int = 30000,
) -> list[str]:
    """Extract and de-duplicate job links from every result page."""
    found = Deduplicator()

    if pagination.mode is PaginationMode.NONE:
        await _collect(page, pagination.extract, found)
    elif pagination.mode is PaginationMode.URL_TEMPLATE:
        await _by_url_template(page, pagination, found, navigation_timeout_ms)
    elif pagination.mode is PaginationMode.SCROLL:
        await _by_scroll(page, pagination, found)
    else:
        await _by_next(page, pagination, found)

    logger.debug("collected %d unique job link(s)", len(found))
    return found.urls


async def _by_next(page: Page, pagination: Pagination, found: Deduplicator) -> None:
    for index in range(pagination.max_pages):
        raw_count, _ = await _collect(page, pagination.extract, found)
        if raw_count == 0:
            break

        next_step = pagination.next
        if index + 1 >= pagination.max_pages or next_step is None:
            break

        if pagination.mode is PaginationMode.NUMBERED:
            next_step = _render_step(next_step, {"next_page": pagination.start_page + index + 1})

        if not await _has_next(page, next_step):
            break

        previous = await _signature(page, pagination.extract)
        await execute_step(page, next_step)

        if not await _wait_for_change(page, pagination.extract, previous, pagination.wait):
            logger.warning("page did not change after the next step; stopping")
            break


async def _by_url_template(
    page: Page,
    pagination: Pagination,
    found: Deduplicator,
    navigation_timeout_ms: int,
) -> None:
    template = pagination.url_template
    if template is None:  # pragma: no cover - guarded by schema validation
        return

    for offset in range(pagination.max_pages):
        number = pagination.start_page + offset
        url = render_placeholders(template, {"page": number, "next_page": number})
        absolute = resolve_url(url, page.url)
        if absolute is None:
            break

        logger.debug("template page %d url=%s", number, absolute)
        await page.goto(
            absolute,
            wait_until="load",
            timeout=navigation_timeout_ms,
        )
        logger.debug("loaded url=%s", page.url)
        await _wait_for_extract(page, pagination.extract, pagination.wait.timeout_ms)
        raw_count, added = await _collect(page, pagination.extract, found)
        logger.debug("template page %d: %d link(s), %d new", number, raw_count, added)
        if raw_count == 0 or added == 0:
            break


async def _by_scroll(page: Page, pagination: Pagination, found: Deduplicator) -> None:
    for _ in range(pagination.max_pages):
        raw_count, _ = await _collect(page, pagination.extract, found)
        if raw_count == 0:
            break

        previous = await _signature(page, pagination.extract)
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

        if not await _wait_for_change(page, pagination.extract, previous, pagination.wait):
            break


async def _collect(page: Page, step: Step, found: Deduplicator) -> tuple[int, int]:
    """Extract links, add new ones to *found*, and return (raw, added) counts."""
    values = _as_list(await execute_step(page, step))
    added = 0
    for href in values:
        absolute = resolve_url(href, page.url)
        if absolute is not None and found.add(absolute):
            added += 1
    return len(values), added


async def _signature(page: Page, step: Step) -> tuple[str, str]:
    values = _as_list(await execute_step(page, step))
    return page.url, "\n".join(values)


async def _wait_for_change(
    page: Page,
    step: Step,
    previous: tuple[str, str],
    wait: PaginationWait,
) -> bool:
    if wait.change is WaitChange.NONE:
        return True

    deadline = monotonic() + wait.timeout_ms / 1000
    while monotonic() < deadline:
        await asyncio.sleep(POLL_INTERVAL_S)
        try:
            current = await _signature(page, step)
        except PlaywrightError:
            continue

        if wait.change is WaitChange.URL:
            if current[0] != previous[0]:
                return True
        elif current != previous:
            return True

    return False


async def _wait_for_extract(page: Page, step: Step, timeout_ms: int) -> None:
    if step.locator is None:  # pragma: no cover - guarded by schema validation
        return
    locator = resolve_locator(page, step.locator)
    with contextlib.suppress(PlaywrightError):
        await locator.first.wait_for(state="attached", timeout=timeout_ms)


async def _has_next(page: Page, step: Step) -> bool:
    if step.locator is None:  # pragma: no cover - guarded by schema validation
        return False
    locator = resolve_locator(page, step.locator)
    if await locator.count() == 0:
        return False
    try:
        return await locator.first.is_visible()
    except PlaywrightError:
        return False


def _render_step(step: Step, values: dict[str, object]) -> Step:
    data = step.model_dump(mode="python", by_alias=True)
    return Step.model_validate(render_placeholders(data, values))


def _as_list(result: ActionResult) -> list[str]:
    if result is None:
        return []
    if isinstance(result, list):
        return result
    return [str(result)]
