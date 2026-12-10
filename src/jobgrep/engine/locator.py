"""Turn connector locator specs into Playwright locators."""

from __future__ import annotations

from typing import Any, cast

from playwright.async_api import FrameLocator, Locator, Page

from jobgrep.schema import Locator as LocatorSpec
from jobgrep.schema import Strategy

Context = Page | FrameLocator


def resolve_locator(page: Page, spec: LocatorSpec) -> Locator:
    """Build a locator, descending into the configured iframe chain first."""
    base: Context = page
    for frame_selector in spec.frame:
        base = base.frame_locator(frame_selector)

    locator = _by_strategy(base, spec)

    if spec.has_text is not None:
        locator = locator.filter(has_text=spec.has_text)
    if spec.nth is not None:
        locator = locator.nth(spec.nth)
    return locator


def _value(spec: LocatorSpec) -> str:
    if spec.value is None:  # pragma: no cover - guarded by schema validation
        raise ValueError(f"strategy '{spec.strategy.value}' requires a value")
    return spec.value


def _by_strategy(base: Context, spec: LocatorSpec) -> Locator:
    if spec.strategy is Strategy.CSS:
        return base.locator(_value(spec))
    if spec.strategy is Strategy.TEXT:
        return base.get_by_text(_value(spec), exact=spec.exact)
    if spec.strategy is Strategy.PLACEHOLDER:
        return base.get_by_placeholder(_value(spec), exact=spec.exact)
    if spec.strategy is Strategy.LABEL:
        return base.get_by_label(_value(spec), exact=spec.exact)
    if spec.strategy is Strategy.TESTID:
        return base.get_by_test_id(_value(spec))

    # Role names are a large Literal union in Playwright; the schema accepts any
    # ARIA role string, so the cast keeps the call sites readable.
    return base.get_by_role(cast(Any, spec.role), name=spec.name, exact=spec.exact)
