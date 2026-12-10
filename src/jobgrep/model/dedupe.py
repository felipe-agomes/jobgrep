"""In-memory de-duplication of job URLs."""

from __future__ import annotations

from jobgrep.model.urls import canonical_url


class Deduplicator:
    """Keep the first occurrence of each canonical URL, preserving order."""

    def __init__(self) -> None:
        self._seen: set[str] = set()
        self._urls: list[str] = []

    def add(self, url: str) -> bool:
        """Add *url*; return ``True`` when it is new, ``False`` when repeated."""
        key = canonical_url(url)
        if key in self._seen:
            return False
        self._seen.add(key)
        self._urls.append(key)
        return True

    @property
    def urls(self) -> list[str]:
        return list(self._urls)

    def __len__(self) -> int:
        return len(self._urls)
