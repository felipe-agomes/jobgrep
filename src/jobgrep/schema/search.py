"""Search configuration: what to run and with which terms."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Search(BaseModel):
    """One connector executed with one or more search terms.

    Each term becomes a separate task. ``params`` holds extra placeholder
    values that are available in the connector as ``{{key}}``.
    """

    model_config = ConfigDict(extra="forbid")

    connector: str
    terms: list[str] = Field(default_factory=list)
    params: dict[str, Any] = Field(default_factory=dict)

    @field_validator("terms")
    @classmethod
    def _strip_terms(cls, terms: list[str]) -> list[str]:
        cleaned = [term.strip() for term in terms]
        return [term for term in cleaned if term]

    def placeholder_values(self, term: str | None = None) -> dict[str, Any]:
        """Values used to render ``{{placeholders}}`` in the connector."""
        values: dict[str, Any] = dict(self.params)
        if term is not None:
            values["term"] = term
        return values
