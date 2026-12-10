from __future__ import annotations

from jobgrep.model import Deduplicator, canonical_url, resolve_url


def test_resolve_relative_url() -> None:
    assert (
        resolve_url("/vagas/1", "https://example.com/lista?page=2") == "https://example.com/vagas/1"
    )
    assert resolve_url("vaga-2", "https://example.com/vagas/") == "https://example.com/vagas/vaga-2"
    assert resolve_url("https://other.test/v/3", "https://example.com") == "https://other.test/v/3"


def test_resolve_rejects_non_navigable() -> None:
    base = "https://example.com"
    assert resolve_url("", base) is None
    assert resolve_url("#section", base) is None
    assert resolve_url("javascript:void(0)", base) is None
    assert resolve_url("mailto:jobs@example.com", base) is None
    assert resolve_url("tel:+5511999999999", base) is None


def test_canonical_url_normalises() -> None:
    assert (
        canonical_url("HTTPS://Example.COM/Vagas/10/?utm_source=x&page=2#top")
        == "https://example.com/Vagas/10?page=2"
    )
    assert canonical_url("https://example.com/vagas/") == "https://example.com/vagas"
    assert canonical_url("https://example.com/") == "https://example.com/"


def test_canonical_url_drops_tracking_only() -> None:
    assert (
        canonical_url("https://example.com/job?id=7&fbclid=abc&gclid=xyz")
        == "https://example.com/job?id=7"
    )


def test_deduplicator_keeps_first_occurrence_in_order() -> None:
    dedupe = Deduplicator()

    assert dedupe.add("https://example.com/vaga/1") is True
    assert dedupe.add("https://example.com/vaga/1#apply") is False
    assert dedupe.add("https://EXAMPLE.com/vaga/1?utm_source=x") is False
    assert dedupe.add("https://example.com/vaga/2") is True

    assert dedupe.urls == [
        "https://example.com/vaga/1",
        "https://example.com/vaga/2",
    ]
    assert len(dedupe) == 2
