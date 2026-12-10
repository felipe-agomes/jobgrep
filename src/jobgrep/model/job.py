"""Job records produced by the scraping flows."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class JobRecord:
    """One scraped job listing."""

    connector_id: str
    url: str
    data: dict[str, str] = field(default_factory=dict)
    term: str | None = None


@dataclass(frozen=True, slots=True)
class JobFailure:
    """A job URL that could not be scraped."""

    url: str
    error: str
