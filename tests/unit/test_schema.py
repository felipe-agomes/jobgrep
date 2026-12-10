from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

from jobgrep.schema import (
    ActionType,
    Connector,
    ExtractAs,
    PaginationMode,
    SourceType,
    Step,
)

BASE_CONNECTOR: dict = {
    "id": "demo",
    "base_url": "https://example.com",
    "list": {
        "steps": [],
        "pagination": {
            "mode": "none",
            "extract": {
                "name": "Job links",
                "action": {"type": "extract", "as": "attribute", "attribute": "href"},
                "locator": {"strategy": "css", "value": "a.job"},
            },
        },
    },
    "detail": {
        "steps": [],
        "fields": [
            {"name": "Title", "locator": {"strategy": "css", "value": "h1"}},
        ],
    },
}


def connector_data() -> dict:
    return copy.deepcopy(BASE_CONNECTOR)


def test_connector_defaults() -> None:
    connector = Connector.model_validate(connector_data())

    assert connector.id == "demo"
    assert connector.source is SourceType.DOM
    assert connector.list.pagination.mode is PaginationMode.NONE
    assert connector.list.pagination.max_pages == 50

    field = connector.detail.fields[0]
    assert field.action.type is ActionType.EXTRACT
    assert field.action.extract_as is ExtractAs.TEXT


def test_role_strategy_requires_role() -> None:
    data = connector_data()
    data["detail"]["fields"][0]["locator"] = {"strategy": "role", "name": "Title"}
    with pytest.raises(ValidationError, match="requires the 'role' field"):
        Connector.model_validate(data)


def test_css_strategy_requires_value() -> None:
    data = connector_data()
    data["detail"]["fields"][0]["locator"] = {"strategy": "css"}
    with pytest.raises(ValidationError, match="requires the 'value' field"):
        Connector.model_validate(data)


def test_fill_requires_value() -> None:
    with pytest.raises(ValidationError, match="requires the 'value' field"):
        Step.model_validate(
            {
                "name": "Fill",
                "action": {"type": "fill"},
                "locator": {"strategy": "css", "value": "input"},
            }
        )


def test_extract_attribute_requires_attribute_name() -> None:
    with pytest.raises(ValidationError, match="requires the 'attribute' field"):
        Step.model_validate(
            {
                "name": "Extract",
                "action": {"type": "extract", "as": "attribute"},
                "locator": {"strategy": "css", "value": "a"},
            }
        )


def test_action_without_locator_is_rejected() -> None:
    with pytest.raises(ValidationError, match="requires a locator"):
        Step.model_validate({"name": "Click", "action": {"type": "click"}})


def test_locatorless_actions_are_allowed() -> None:
    wait = Step.model_validate({"name": "Wait", "action": {"type": "wait", "ms": 100}})
    assert wait.locator is None

    goto = Step.model_validate(
        {"name": "Goto", "action": {"type": "goto", "url": "https://example.com"}}
    )
    assert goto.locator is None


def test_numbered_pagination_requires_next_step() -> None:
    data = connector_data()
    data["list"]["pagination"]["mode"] = "numbered"
    with pytest.raises(ValidationError, match="requires a 'next' step"):
        Connector.model_validate(data)


def test_url_template_pagination_requires_template() -> None:
    data = connector_data()
    data["list"]["pagination"]["mode"] = "url_template"
    with pytest.raises(ValidationError, match="requires the 'url_template' field"):
        Connector.model_validate(data)


def test_duplicate_field_names_are_rejected() -> None:
    data = connector_data()
    data["detail"]["fields"].append(
        {"name": "Title", "locator": {"strategy": "css", "value": "h2"}}
    )
    with pytest.raises(ValidationError, match="duplicate field names: Title"):
        Connector.model_validate(data)


def test_unknown_keys_are_rejected() -> None:
    data = connector_data()
    data["surprise"] = True
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Connector.model_validate(data)


def test_connector_needs_entry_url() -> None:
    data = connector_data()
    del data["base_url"]
    with pytest.raises(ValidationError, match=r"needs 'list\.url' or 'base_url'"):
        Connector.model_validate(data)


def test_http_source_is_not_available_yet() -> None:
    data = connector_data()
    data["source"] = "http"
    with pytest.raises(ValidationError, match="not implemented yet"):
        Connector.model_validate(data)


def test_invalid_connector_id() -> None:
    data = connector_data()
    data["id"] = "Not Valid!"
    with pytest.raises(ValidationError):
        Connector.model_validate(data)
