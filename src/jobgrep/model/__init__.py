"""Job data model and de-duplication helpers."""

from jobgrep.model.dedupe import Deduplicator
from jobgrep.model.job import JobRecord
from jobgrep.model.urls import canonical_url, resolve_url

__all__ = ["Deduplicator", "JobRecord", "canonical_url", "resolve_url"]
