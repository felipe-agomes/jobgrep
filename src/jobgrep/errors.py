"""Domain errors with user-friendly messages."""

from __future__ import annotations

from pathlib import Path


class JobgrepError(Exception):
    """Base class for all expected jobgrep errors."""


class ConfigError(JobgrepError):
    """A configuration file is missing, unreadable or invalid."""

    def __init__(self, message: str, *, source: Path | str | None = None) -> None:
        self.source = Path(source) if source is not None else None
        self.message = message
        prefix = f"{self.source}: " if self.source else ""
        super().__init__(f"{prefix}{message}")


class ConnectorValidationError(ConfigError):
    """A connector failed schema validation."""


class UnknownConnectorError(ConfigError):
    """A search references a connector that does not exist."""


class DuplicateConnectorError(ConfigError):
    """Two connector files declare the same id."""
