"""Render ``{{placeholder}}`` values inside connector data."""

from __future__ import annotations

import re
from typing import Any

from jobgrep.schema import Connector

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")


def render_placeholders(data: Any, values: dict[str, Any]) -> Any:
    """Recursively substitute known placeholders, leaving unknown ones intact.

    Unknown placeholders are preserved on purpose: some are resolved later by
    the engine (e.g. ``{{next_page}}``).
    """
    if isinstance(data, str):
        return PLACEHOLDER_PATTERN.sub(
            lambda match: (
                str(values[match.group(1)]) if match.group(1) in values else match.group(0)
            ),
            data,
        )
    if isinstance(data, dict):
        return {key: render_placeholders(value, values) for key, value in data.items()}
    if isinstance(data, list):
        return [render_placeholders(item, values) for item in data]
    return data


def render_connector(connector: Connector, values: dict[str, Any]) -> Connector:
    """Return a validated copy of *connector* with placeholders resolved."""
    data = connector.model_dump(mode="python", by_alias=True)
    return Connector.model_validate(render_placeholders(data, values))
