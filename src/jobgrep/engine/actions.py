"""Execute connector actions and steps against a Playwright page."""

from __future__ import annotations

import logging

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Locator, Page

from jobgrep.engine.locator import resolve_locator
from jobgrep.schema import Action, ActionType, ExtractAs, MultipleMode, Step

logger = logging.getLogger(__name__)

Extracted = str | int
ActionResult = Extracted | list[str] | None


async def execute_action(
    page: Page,
    action: Action,
    locator: Locator | None,
    *,
    timeout_ms: int,
) -> ActionResult:
    """Run one action. Returns extracted data for extract actions."""
    match action.type:
        case ActionType.CLICK:
            await _require(locator).click(timeout=timeout_ms)
        case ActionType.FILL:
            await _require(locator).fill(action.value or "", timeout=timeout_ms)
        case ActionType.PRESS:
            await _require(locator).press(action.key or "", timeout=timeout_ms)
        case ActionType.SELECT_OPTION:
            await _require(locator).select_option(action.option, timeout=timeout_ms)
        case ActionType.CHECK:
            await _require(locator).check(timeout=timeout_ms)
        case ActionType.HOVER:
            await _require(locator).hover(timeout=timeout_ms)
        case ActionType.SCROLL:
            await _require(locator).scroll_into_view_if_needed(timeout=timeout_ms)
        case ActionType.WAIT:
            await page.wait_for_timeout(action.ms or 0)
        case ActionType.GOTO:
            await page.goto(action.url or "", timeout=timeout_ms)
        case ActionType.EXTRACT:
            return await _extract(_require(locator), action)

    return None


async def execute_step(page: Page, step: Step) -> ActionResult:
    """Run one step. Optional steps swallow Playwright failures."""
    logger.debug("step: %s (%s)", step.name, step.action.type.value)

    locator = resolve_locator(page, step.locator) if step.locator else None
    try:
        result = await execute_action(page, step.action, locator, timeout_ms=step.timeout_ms)
    except PlaywrightError:
        if not step.optional:
            raise
        logger.debug("optional step failed, continuing: %s", step.name)
        result = None

    if step.wait_after_ms:
        await page.wait_for_timeout(step.wait_after_ms)

    return result


async def execute_steps(page: Page, steps: list[Step]) -> list[Extracted]:
    """Run steps in order, flattening the extracted values they return."""
    results: list[Extracted] = []
    for step in steps:
        result = await execute_step(page, step)
        if result is None:
            continue
        if isinstance(result, list):
            results.extend(result)
        else:
            results.append(result)
    return results


async def _extract(locator: Locator, action: Action) -> ActionResult:
    if action.extract_as is ExtractAs.COUNT:
        return await locator.count()

    values = await _extract_values(locator, action)
    return _collapse(values, action.multiple)


async def _extract_values(locator: Locator, action: Action) -> list[str]:
    if action.extract_as is ExtractAs.TEXT:
        return await locator.all_inner_texts()

    if action.extract_as is ExtractAs.HTML:
        raw = await locator.evaluate_all("(elements) => elements.map((el) => el.innerHTML)")
    elif action.extract_as is ExtractAs.VALUE:
        raw = await locator.evaluate_all("(elements) => elements.map((el) => el.value)")
    else:
        raw = await locator.evaluate_all(
            "(elements, name) => elements.map((el) => el.getAttribute(name))",
            action.attribute,
        )

    return [str(item) for item in raw if item is not None]


def _collapse(values: list[str], mode: MultipleMode) -> ActionResult:
    if mode is MultipleMode.LIST:
        return values
    if not values:
        return None
    if mode is MultipleMode.FIRST:
        return values[0]
    return "\n".join(values)


def _require(locator: Locator | None) -> Locator:
    if locator is None:  # pragma: no cover - guarded by schema validation
        raise ValueError("this action requires a locator")
    return locator
