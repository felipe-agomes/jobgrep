"""Load and validate YAML configuration files."""

from __future__ import annotations

from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel, ValidationError

from jobgrep.errors import (
    ConfigError,
    ConnectorValidationError,
    DuplicateConnectorError,
    UnknownConnectorError,
)
from jobgrep.schema import Connector, Search, Settings

YAML_SUFFIXES = frozenset({".yml", ".yaml"})

ModelT = TypeVar("ModelT", bound=BaseModel)


def format_validation_error(exc: ValidationError) -> str:
    """Turn a pydantic error into an indented, human-readable list."""
    lines = ["invalid configuration:"]
    for error in exc.errors():
        location = ".".join(str(part) for part in error["loc"]) or "<root>"
        lines.append(f"  - {location}: {error['msg']}")
    return "\n".join(lines)


def _read_yaml(path: Path) -> Any:
    if not path.exists():
        raise ConfigError("file not found", source=path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read file: {exc}", source=path) from exc

    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"invalid YAML: {exc}", source=path) from exc

    if data is None:
        raise ConfigError("file is empty", source=path)
    return data


def _validate(
    model: type[ModelT],
    data: Any,
    path: Path,
    *,
    error_cls: type[ConfigError] = ConnectorValidationError,
) -> ModelT:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise error_cls(format_validation_error(exc), source=path) from exc


def load_connector(path: str | Path) -> Connector:
    path = Path(path)
    return _validate(Connector, _read_yaml(path), path)


def load_connectors(directory: str | Path) -> dict[str, Connector]:
    """Load every connector file in *directory*, keyed by connector id."""
    directory = Path(directory)
    if not directory.is_dir():
        raise ConfigError("connectors directory not found", source=directory)

    connectors: dict[str, Connector] = {}
    files = sorted(
        path
        for path in directory.iterdir()
        if path.is_file() and path.suffix in YAML_SUFFIXES
    )
    for path in files:
        connector = load_connector(path)
        if connector.id in connectors:
            raise DuplicateConnectorError(
                f"duplicate connector id '{connector.id}'", source=path
            )
        connectors[connector.id] = connector
    return connectors


def load_for_searches(
    directory: str | Path, searches: list[Search]
) -> dict[str, Connector]:
    """Load all connectors and ensure every search target exists."""
    connectors = load_connectors(directory)
    missing = sorted(
        {search.connector for search in searches if search.connector not in connectors}
    )
    if missing:
        available = ", ".join(sorted(connectors)) or "<none>"
        raise UnknownConnectorError(
            "searches reference unknown connector(s): "
            f"{', '.join(missing)} (available: {available})"
        )
    return connectors


def load_searches(path: str | Path) -> list[Search]:
    path = Path(path)
    data = _read_yaml(path)
    if not isinstance(data, list):
        raise ConfigError(
            "searches file must contain a list of entries", source=path
        )
    try:
        return [Search.model_validate(entry) for entry in data]
    except ValidationError as exc:
        raise ConfigError(format_validation_error(exc), source=path) from exc


def load_settings(path: str | Path) -> Settings:
    path = Path(path)
    return _validate(Settings, _read_yaml(path), path, error_cls=ConfigError)
