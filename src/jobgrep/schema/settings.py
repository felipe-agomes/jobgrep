"""Global runtime settings."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class OutputFormat(StrEnum):
    EXCEL = "excel"
    CSV = "csv"
    JSON = "json"


class BrowserSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headless: bool = True
    slow_mo_ms: int = Field(default=0, ge=0)
    channel: str | None = None
    viewport_width: int = Field(default=1280, ge=1)
    viewport_height: int = Field(default=720, ge=1)
    user_agent: str | None = None


class RuntimeSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    concurrency: int = Field(default=4, ge=1)
    retries: int = Field(default=2, ge=0)
    retry_delay_ms: int = Field(default=1000, ge=0)
    navigation_timeout_ms: int = Field(default=30000, ge=0)
    action_timeout_ms: int = Field(default=5000, ge=0)


class OutputSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    formats: list[OutputFormat] = Field(default_factory=lambda: [OutputFormat.EXCEL])
    directory: Path = Path("reports")
    filename: str = "jobgrep-{timestamp}"


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    browser: BrowserSettings = Field(default_factory=BrowserSettings)
    runtime: RuntimeSettings = Field(default_factory=RuntimeSettings)
    output: OutputSettings = Field(default_factory=OutputSettings)
