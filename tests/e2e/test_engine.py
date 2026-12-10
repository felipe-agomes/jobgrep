from __future__ import annotations

from pathlib import Path

import pytest
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

from jobgrep.engine import (
    execute_action,
    execute_step,
    execute_steps,
    resolve_locator,
)
from jobgrep.schema import Action, ActionType, ExtractAs, MultipleMode, Step, Strategy
from jobgrep.schema import Locator as LocatorSpec


def role(name: str, role: str = "button", **kwargs: object) -> LocatorSpec:
    return LocatorSpec(strategy=Strategy.ROLE, role=role, name=name, **kwargs)


def css(value: str, **kwargs: object) -> LocatorSpec:
    return LocatorSpec(strategy=Strategy.CSS, value=value, **kwargs)


async def test_resolve_locator_strategies(page: Page) -> None:
    submit = resolve_locator(page, role("Submit", exact=True))
    assert await submit.count() == 1
    assert await submit.inner_text() == "Submit"

    assert await resolve_locator(page, css("#text-input")).count() == 1
    assert (
        await resolve_locator(
            page, LocatorSpec(strategy=Strategy.PLACEHOLDER, value="Search jobs")
        ).count()
        == 1
    )
    assert (
        await resolve_locator(
            page, LocatorSpec(strategy=Strategy.LABEL, value="Text input", exact=True)
        ).count()
        == 1
    )
    assert (
        await resolve_locator(page, LocatorSpec(strategy=Strategy.TESTID, value="save")).count()
        == 1
    )

    assert await resolve_locator(page, css(".job a")).count() == 3
    assert await resolve_locator(page, css(".job a", nth=1)).inner_text() == "Vaga 2"
    assert await resolve_locator(page, css(".job a", has_text="Vaga 2")).count() == 1

    framed = resolve_locator(page, role("Decline", frame=["#cookie"]))
    assert await framed.count() == 1
    assert await framed.inner_text() == "Decline"


async def test_fill_extract_and_click_actions(page: Page) -> None:
    textbox = resolve_locator(page, LocatorSpec(strategy=Strategy.LABEL, value="Text input"))
    await execute_action(
        page, Action(type=ActionType.FILL, value="Teste"), textbox, timeout_ms=2000
    )
    assert await textbox.input_value() == "Teste"

    extracted = await execute_action(
        page,
        Action(type=ActionType.EXTRACT, extract_as=ExtractAs.VALUE),
        textbox,
        timeout_ms=2000,
    )
    assert extracted == "Teste"

    readonly = resolve_locator(page, LocatorSpec(strategy=Strategy.LABEL, value="Readonly input"))
    attribute = await execute_action(
        page,
        Action(
            type=ActionType.EXTRACT,
            extract_as=ExtractAs.ATTRIBUTE,
            attribute="value",
        ),
        readonly,
        timeout_ms=2000,
    )
    assert attribute == "Readonly input"

    submit = resolve_locator(page, role("Submit", exact=True))
    await execute_action(page, Action(type=ActionType.CLICK), submit, timeout_ms=2000)
    assert await page.evaluate("() => globalThis.__submitted") is True


async def test_execute_step(page: Page) -> None:
    step = Step(
        name="Submit",
        action=Action(type=ActionType.CLICK),
        locator=role("Submit", exact=True),
    )
    await execute_step(page, step)
    assert await page.evaluate("() => globalThis.__submitted") is True


async def test_execute_steps_accumulates_values(page: Page) -> None:
    textbox = LocatorSpec(strategy=Strategy.LABEL, value="Text input")
    steps = [
        Step(name="fill 1", action=Action(type=ActionType.FILL, value="Teste 1"), locator=textbox),
        Step(
            name="read 1",
            action=Action(type=ActionType.EXTRACT, extract_as=ExtractAs.VALUE),
            locator=textbox,
        ),
        Step(name="fill 2", action=Action(type=ActionType.FILL, value="Teste 2"), locator=textbox),
        Step(
            name="read 2",
            action=Action(type=ActionType.EXTRACT, extract_as=ExtractAs.VALUE),
            locator=textbox,
        ),
        Step(
            name="submit", action=Action(type=ActionType.CLICK), locator=role("Submit", exact=True)
        ),
    ]

    assert await execute_steps(page, steps) == ["Teste 1", "Teste 2"]


async def test_optional_step_swallows_failures(page: Page) -> None:
    step = Step(
        name="missing",
        action=Action(type=ActionType.CLICK),
        locator=css("#does-not-exist"),
        optional=True,
        timeout_ms=100,
    )
    assert await execute_step(page, step) is None


async def test_required_step_raises(page: Page) -> None:
    step = Step(
        name="missing",
        action=Action(type=ActionType.CLICK),
        locator=css("#does-not-exist"),
        timeout_ms=100,
    )
    with pytest.raises(PlaywrightError):
        await execute_step(page, step)


async def test_extraction_modes(page: Page) -> None:
    links = resolve_locator(page, css(".job a"))

    as_list = Action(
        type=ActionType.EXTRACT,
        extract_as=ExtractAs.ATTRIBUTE,
        attribute="href",
        multiple=MultipleMode.LIST,
    )
    assert await execute_action(page, as_list, links, timeout_ms=1000) == [
        "/vaga-1",
        "/vaga-2",
        "/vaga-3",
    ]

    text_list = Action(
        type=ActionType.EXTRACT, extract_as=ExtractAs.TEXT, multiple=MultipleMode.LIST
    )
    assert await execute_action(page, text_list, links, timeout_ms=1000) == [
        "Vaga 1",
        "Vaga 2",
        "Vaga 3",
    ]

    text_first = Action(
        type=ActionType.EXTRACT, extract_as=ExtractAs.TEXT, multiple=MultipleMode.FIRST
    )
    assert await execute_action(page, text_first, links, timeout_ms=1000) == "Vaga 1"

    text_join = Action(type=ActionType.EXTRACT, extract_as=ExtractAs.TEXT)
    assert await execute_action(page, text_join, links, timeout_ms=1000) == "Vaga 1\nVaga 2\nVaga 3"

    count = Action(type=ActionType.EXTRACT, extract_as=ExtractAs.COUNT)
    assert await execute_action(page, count, links, timeout_ms=1000) == 3

    html = Action(type=ActionType.EXTRACT, extract_as=ExtractAs.HTML, multiple=MultipleMode.FIRST)
    first_job = resolve_locator(page, css(".job", nth=0))
    assert "Vaga 1" in str(await execute_action(page, html, first_job, timeout_ms=1000))


async def test_extraction_without_matches(page: Page) -> None:
    missing = resolve_locator(page, css("#missing"))
    text = Action(type=ActionType.EXTRACT, multiple=MultipleMode.FIRST)
    assert await execute_action(page, text, missing, timeout_ms=1000) is None

    count = Action(type=ActionType.EXTRACT, extract_as=ExtractAs.COUNT)
    assert await execute_action(page, count, missing, timeout_ms=1000) == 0


async def test_select_check_hover_scroll_and_press(page: Page) -> None:
    level = resolve_locator(page, css("#level"))
    await execute_action(
        page, Action(type=ActionType.SELECT_OPTION, option="senior"), level, timeout_ms=1000
    )
    assert await level.input_value() == "senior"

    remote = resolve_locator(page, css("#remote"))
    await execute_action(page, Action(type=ActionType.CHECK), remote, timeout_ms=1000)
    assert await remote.is_checked()

    job = resolve_locator(page, css(".job", nth=0))
    await execute_action(page, Action(type=ActionType.HOVER), job, timeout_ms=1000)
    await execute_action(page, Action(type=ActionType.SCROLL), job, timeout_ms=1000)

    textbox = resolve_locator(page, LocatorSpec(strategy=Strategy.LABEL, value="Text input"))
    await execute_action(page, Action(type=ActionType.FILL, value="abc"), textbox, timeout_ms=1000)
    await execute_action(page, Action(type=ActionType.PRESS, key="End"), textbox, timeout_ms=1000)


async def test_click_inside_iframe(page: Page) -> None:
    step = Step(
        name="Decline cookies",
        action=Action(type=ActionType.CLICK),
        locator=role("Decline", frame=["#cookie"]),
        timeout_ms=2000,
    )
    assert await execute_step(page, step) is None


async def test_goto_action(page: Page, repo_root: Path) -> None:
    url = (repo_root / "tests/e2e/html_mocks/index.html").resolve().as_uri()
    await execute_action(page, Action(type=ActionType.GOTO, url=url), None, timeout_ms=5000)
    assert await page.title() == "Mock Job Portal - Busca"
