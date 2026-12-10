"""URL resolution and canonicalisation for job links."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

NAVIGABLE_SCHEMES = frozenset({"http", "https", "file"})
NON_NAVIGABLE_SCHEMES = frozenset({"javascript", "mailto", "tel", "data", "blob"})

TRACKING_PREFIXES = ("utm_",)
TRACKING_KEYS = frozenset({"fbclid", "gclid", "mc_cid", "mc_eid", "igshid"})


def resolve_url(href: str, base: str) -> str | None:
    """Resolve *href* against *base*, returning ``None`` when not navigable."""
    href = href.strip()
    if not href or href.startswith("#"):
        return None

    absolute = urljoin(base, href)
    scheme = urlsplit(absolute).scheme.lower()
    if scheme in NON_NAVIGABLE_SCHEMES or scheme not in NAVIGABLE_SCHEMES:
        return None
    return absolute


def canonical_url(url: str) -> str:
    """Normalise a URL for de-duplication.

    Drops fragments, tracking parameters and a trailing slash; lowercases the
    scheme and host. The path and other query parameters are preserved.
    """
    parts = urlsplit(url)
    path = parts.path.rstrip("/") if len(parts.path) > 1 else parts.path
    query = urlencode(
        [
            (key, value)
            for key, value in parse_qsl(parts.query, keep_blank_values=True)
            if not _is_tracking(key)
        ],
        doseq=True,
    )
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, query, ""))


def _is_tracking(key: str) -> bool:
    lowered = key.lower()
    return lowered.startswith(TRACKING_PREFIXES) or lowered in TRACKING_KEYS
