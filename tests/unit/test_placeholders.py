from __future__ import annotations

from pathlib import Path

from jobgrep.config import load_connector, render_connector, render_placeholders
from jobgrep.schema import ActionType


def test_render_nested_structures() -> None:
    data = {
        "a": "{{term}}",
        "b": ["x-{{term}}", {"c": "{{extra}}"}],
        "d": 42,
        "e": None,
    }
    result = render_placeholders(data, {"term": "backend", "extra": "senior"})

    assert result == {
        "a": "backend",
        "b": ["x-backend", {"c": "senior"}],
        "d": 42,
        "e": None,
    }


def test_unknown_placeholders_are_preserved() -> None:
    assert render_placeholders("page {{next_page}}", {"term": "x"}) == "page {{next_page}}"


def test_whitespace_inside_braces_is_accepted() -> None:
    assert render_placeholders("{{ term }}", {"term": "dev"}) == "dev"


def test_render_connector_replaces_term(repo_root: Path) -> None:
    connector = load_connector(repo_root / "connectors" / "example.yml")
    fill_step = next(
        step
        for step in connector.list.steps
        if step.action.type is ActionType.FILL
    )
    assert fill_step.action.value == "{{term}}"

    rendered = render_connector(connector, {"term": "python"})
    rendered_fill = next(
        step
        for step in rendered.list.steps
        if step.action.type is ActionType.FILL
    )
    assert rendered_fill.action.value == "python"


def test_render_connector_keeps_engine_placeholders(repo_root: Path) -> None:
    connector = load_connector(repo_root / "connectors" / "example.yml")
    rendered = render_connector(connector, {"term": "python"})
    assert rendered.list.pagination.next is not None
    assert rendered.list.pagination.next.locator is not None
    assert rendered.list.pagination.next.locator.value == "{{next_page}}"
