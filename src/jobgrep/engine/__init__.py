"""Playwright engine: locator resolution and action execution."""

from jobgrep.engine.actions import (
    ActionResult,
    Extracted,
    execute_action,
    execute_step,
    execute_steps,
)
from jobgrep.engine.locator import resolve_locator

__all__ = [
    "ActionResult",
    "Extracted",
    "execute_action",
    "execute_step",
    "execute_steps",
    "resolve_locator",
]
