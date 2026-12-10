"""Report data structures and writer interface."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from jobgrep.model import JobFailure, JobRecord
from jobgrep.schema import Settings


@dataclass(slots=True)
class ConnectorReport:
    """Everything collected for one connector."""

    connector_id: str
    records: list[JobRecord] = field(default_factory=list)
    failures: list[JobFailure] = field(default_factory=list)


class ReportWriter:
    """Base class for report writers."""

    extension: str = ""

    def write(self, reports: list[ConnectorReport], destination: Path) -> Path:
        raise NotImplementedError


def build_output_path(settings: Settings, extension: str) -> Path:
    """Build a timestamped output path from the settings."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    name = settings.output.filename.replace("{timestamp}", stamp)
    if not name.endswith(extension):
        name += extension
    return settings.output.directory / name
