from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import load_workbook

from jobgrep.errors import ConfigError
from jobgrep.model import JobFailure, JobRecord
from jobgrep.report import (
    ConnectorReport,
    ExcelReportWriter,
    build_output_path,
    create_writer,
)
from jobgrep.schema import OutputFormat, Settings


def test_writes_metadata_and_fields(tmp_path: Path) -> None:
    report = ConnectorReport(
        "demo",
        records=[
            JobRecord(
                connector_id="demo",
                url="https://jobs.test/1",
                data={"Title": "Dev", "Description": "line 1\nline 2"},
                term="backend",
            )
        ],
    )

    path = ExcelReportWriter().write([report], tmp_path / "report.xlsx")

    assert path.exists()
    workbook = load_workbook(path)
    sheet = workbook["demo"]

    assert [cell.value for cell in sheet[1]] == [
        "url",
        "term",
        "scraped_at",
        "Title",
        "Description",
    ]
    assert sheet["A2"].value == "https://jobs.test/1"
    assert sheet["B2"].value == "backend"
    assert sheet["D2"].value == "Dev"
    assert sheet["E2"].value == "line 1\nline 2"


def test_empty_report_still_writes_headers(tmp_path: Path) -> None:
    path = ExcelReportWriter().write([ConnectorReport("empty")], tmp_path / "report.xlsx")

    sheet = load_workbook(path)["empty"]
    assert sheet.max_row == 1
    assert [cell.value for cell in sheet[1]] == ["url", "term", "scraped_at"]


def test_field_columns_are_a_union_preserving_order(tmp_path: Path) -> None:
    report = ConnectorReport(
        "demo",
        records=[
            JobRecord(connector_id="demo", url="https://jobs.test/1", data={"A": "1"}),
            JobRecord(
                connector_id="demo",
                url="https://jobs.test/2",
                data={"B": "2", "A": "3"},
            ),
        ],
    )

    path = ExcelReportWriter().write([report], tmp_path / "report.xlsx")
    sheet = load_workbook(path)["demo"]

    assert [cell.value for cell in sheet[1]] == [
        "url",
        "term",
        "scraped_at",
        "A",
        "B",
    ]
    assert sheet["D3"].value == "3"
    assert sheet["E3"].value == "2"


def test_failures_sheet(tmp_path: Path) -> None:
    report = ConnectorReport(
        "demo",
        failures=[JobFailure(url="https://jobs.test/1", error="boom")],
    )

    path = ExcelReportWriter().write([report], tmp_path / "report.xlsx")
    workbook = load_workbook(path)
    sheet = workbook["Failures"]

    assert [cell.value for cell in sheet[1]] == ["connector", "url", "error"]
    assert sheet["A2"].value == "demo"
    assert sheet["B2"].value == "https://jobs.test/1"
    assert sheet["C2"].value == "boom"


def test_long_cells_are_truncated(tmp_path: Path) -> None:
    report = ConnectorReport(
        "demo",
        records=[
            JobRecord(
                connector_id="demo",
                url="https://jobs.test/1",
                data={"Description": "x" * 40000},
            )
        ],
    )

    path = ExcelReportWriter().write([report], tmp_path / "report.xlsx")
    value = load_workbook(path)["demo"]["D2"].value

    assert isinstance(value, str)
    assert len(value) == 32767
    assert value.endswith("…")


def test_sheet_names_are_sanitised_and_unique(tmp_path: Path) -> None:
    reports = [ConnectorReport("a/b:c"), ConnectorReport("a/b:c")]

    path = ExcelReportWriter().write(reports, tmp_path / "report.xlsx")
    workbook = load_workbook(path)

    assert workbook.sheetnames == ["a_b_c", "a_b_c_2"]


def test_build_output_path() -> None:
    settings = Settings()
    settings.output.filename = "jobgrep-{timestamp}"

    path = build_output_path(settings, ".xlsx")

    assert path.parent == Path("reports")
    assert path.name.startswith("jobgrep-")
    assert path.suffix == ".xlsx"


def test_unsupported_output_format() -> None:
    with pytest.raises(ConfigError, match="not implemented yet"):
        create_writer(OutputFormat.CSV)
