from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from jobgrep.cli import app

runner = CliRunner()


def test_validate_repository_config(repo_root: Path) -> None:
    result = runner.invoke(
        app,
        [
            "validate",
            "--connectors",
            str(repo_root / "connectors"),
            "--searches",
            str(repo_root / "searches.yaml"),
            "--settings",
            str(repo_root / "settings.yaml"),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "Connectors" in result.output
    assert "example" in result.output
    assert "OK" in result.output


def test_validate_reports_missing_connector(repo_root: Path, tmp_path: Path) -> None:
    searches = tmp_path / "searches.yaml"
    searches.write_text("- connector: ghost\n  terms: [x]\n", encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "validate",
            "--connectors",
            str(repo_root / "connectors"),
            "--searches",
            str(searches),
            "--settings",
            str(repo_root / "settings.yaml"),
        ],
    )

    assert result.exit_code == 1
    assert "ghost" in result.output


def test_validate_without_settings_uses_defaults(repo_root: Path, tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "validate",
            "--connectors",
            str(repo_root / "connectors"),
            "--searches",
            str(repo_root / "searches.yaml"),
            "--settings",
            str(tmp_path / "missing.yaml"),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "using defaults" in result.output


def test_list_connectors(repo_root: Path) -> None:
    result = runner.invoke(
        app,
        ["list-connectors", "--connectors", str(repo_root / "connectors")],
    )

    assert result.exit_code == 0, result.output
    assert "example" in result.output


def test_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "jobgrep" in result.output


def test_run_rejects_unknown_connector(repo_root: Path) -> None:
    result = runner.invoke(
        app,
        [
            "run",
            "--connectors",
            str(repo_root / "connectors"),
            "--searches",
            str(repo_root / "searches.yaml"),
            "--settings",
            str(repo_root / "settings.yaml"),
            "--connector",
            "ghost",
        ],
    )

    assert result.exit_code == 1
    assert "ghost" in result.output
