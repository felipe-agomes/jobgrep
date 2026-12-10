from __future__ import annotations

from pathlib import Path

import pytest

from jobgrep.config import (
    load_connector,
    load_connectors,
    load_for_searches,
    load_searches,
    load_settings,
)
from jobgrep.errors import (
    ConfigError,
    ConnectorValidationError,
    DuplicateConnectorError,
    UnknownConnectorError,
)
from jobgrep.schema import PaginationMode, Search


def test_load_example_connector(repo_root: Path) -> None:
    connector = load_connector(repo_root / "connectors" / "example.yml")

    assert connector.id == "example"
    assert connector.list.pagination.mode is PaginationMode.NUMBERED
    assert connector.list.pagination.max_pages == 10
    assert connector.list.pagination.next is not None
    assert [field.name for field in connector.detail.fields] == ["Title", "Description"]


def test_load_connectors_keys_by_id(repo_root: Path) -> None:
    connectors = load_connectors(repo_root / "connectors")
    assert set(connectors) == {"example", "nexti", "nttdata"}


def test_missing_connectors_directory(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="directory not found"):
        load_connectors(tmp_path / "nope")


def test_invalid_connector_raises_with_location(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yml"
    bad.write_text("id: bad\nlist: {}\n", encoding="utf-8")

    with pytest.raises(ConnectorValidationError) as exc_info:
        load_connector(bad)

    message = str(exc_info.value)
    assert "bad.yml" in message
    assert "list.pagination" in message


def test_duplicate_connector_ids(tmp_path: Path, repo_root: Path) -> None:
    source = (repo_root / "connectors" / "example.yml").read_text(encoding="utf-8")
    (tmp_path / "one.yml").write_text(source, encoding="utf-8")
    (tmp_path / "two.yml").write_text(source, encoding="utf-8")

    with pytest.raises(DuplicateConnectorError, match="duplicate connector id"):
        load_connectors(tmp_path)


def test_broken_yaml(tmp_path: Path) -> None:
    broken = tmp_path / "broken.yml"
    broken.write_text("id: [unclosed", encoding="utf-8")

    with pytest.raises(ConfigError, match="invalid YAML"):
        load_connector(broken)


def test_empty_file(tmp_path: Path) -> None:
    empty = tmp_path / "empty.yml"
    empty.write_text("", encoding="utf-8")

    with pytest.raises(ConfigError, match="file is empty"):
        load_connector(empty)


def test_load_searches(repo_root: Path) -> None:
    searches = load_searches(repo_root / "searches.yaml")

    assert [search.connector for search in searches] == ["example", "nttdata", "nexti"]
    assert searches[0].terms == ["developer"]


def test_search_placeholder_values() -> None:
    search = Search(connector="demo", terms=["dev"], params={"seniority": "senior"})
    assert search.placeholder_values("backend") == {
        "seniority": "senior",
        "term": "backend",
    }
    assert search.placeholder_values() == {"seniority": "senior"}


def test_empty_terms_are_stripped() -> None:
    search = Search(connector="demo", terms=["  dev  ", "", "   "])
    assert search.terms == ["dev"]


def test_searches_must_be_a_list(tmp_path: Path) -> None:
    path = tmp_path / "searches.yaml"
    path.write_text("connector: demo\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="must contain a list"):
        load_searches(path)


def test_unknown_connector_in_searches(repo_root: Path) -> None:
    searches = [Search(connector="ghost", terms=["x"])]
    with pytest.raises(UnknownConnectorError, match="ghost"):
        load_for_searches(repo_root / "connectors", searches)


def test_load_settings(repo_root: Path) -> None:
    settings = load_settings(repo_root / "settings.yaml")

    assert settings.browser.headless is True
    assert settings.runtime.concurrency == 4
    assert settings.runtime.retries == 2
    assert settings.output.directory == Path("reports")
