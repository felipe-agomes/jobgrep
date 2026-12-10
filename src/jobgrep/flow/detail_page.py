"""Extract structured data from a single job detail page."""

from __future__ import annotations

import logging

from playwright.async_api import Page

from jobgrep.engine import ActionResult, execute_step, execute_steps
from jobgrep.model import JobRecord
from jobgrep.schema import DetailSection, FieldSpec, Step

logger = logging.getLogger(__name__)


async def extract_job(
    page: Page,
    detail: DetailSection,
    *,
    connector_id: str,
    url: str,
    term: str | None = None,
    navigation_timeout_ms: int = 30000,
) -> JobRecord:
    """Open *url*, run the detail steps and extract every configured field."""
    logger.debug("scraping job %s", url)

    await page.goto(url, wait_until="domcontentloaded", timeout=navigation_timeout_ms)
    await execute_steps(page, detail.steps)

    data: dict[str, str] = {}
    for field_spec in detail.fields:
        result = await execute_step(page, _field_step(field_spec))
        data[field_spec.name] = _as_text(result)

    return JobRecord(connector_id=connector_id, url=url, data=data, term=term)


def _field_step(field_spec: FieldSpec) -> Step:
    action = field_spec.action
    if field_spec.multiple is not None:
        action = action.model_copy(update={"multiple": field_spec.multiple})
    return Step(name=field_spec.name, action=action, locator=field_spec.locator)


def _as_text(result: ActionResult) -> str:
    if result is None:
        return ""
    if isinstance(result, list):
        return "\n".join(result).strip()
    return str(result).strip()
