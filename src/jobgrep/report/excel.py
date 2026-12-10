"""Excel (.xlsx) report writer."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from jobgrep.report.base import ConnectorReport, ReportWriter

logger = logging.getLogger(__name__)

EXCEL_CELL_LIMIT = 32767
MAX_COLUMN_WIDTH = 60
MIN_COLUMN_WIDTH = 10
META_COLUMNS = ("url", "term", "scraped_at")
INVALID_SHEET_CHARS = re.compile(r"[\[\]:*?/\\]")


class ExcelReportWriter(ReportWriter):
    extension = ".xlsx"

    def write(self, reports: list[ConnectorReport], destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)

        workbook = Workbook()
        default_sheet = workbook.active
        if default_sheet is not None:
            workbook.remove(default_sheet)

        used_names: set[str] = set()
        scraped_at = datetime.now().astimezone().isoformat(timespec="seconds")
        for report in reports:
            sheet = workbook.create_sheet(_sheet_name(report.connector_id, used_names))
            _write_sheet(sheet, report, scraped_at)

        if any(report.failures for report in reports):
            _write_failures(workbook.create_sheet("Failures"), reports)

        if not workbook.sheetnames:
            workbook.create_sheet("Empty")

        workbook.save(destination)
        logger.info("report saved to %s", destination)
        return destination


def _write_sheet(sheet: Worksheet, report: ConnectorReport, scraped_at: str) -> None:
    field_names = _field_names(report)
    headers = [*META_COLUMNS, *field_names]
    sheet.append(headers)

    for record in report.records:
        sheet.append(
            [
                _cell(record.url),
                _cell(record.term or ""),
                _cell(scraped_at),
                *[_cell(record.data.get(name, "")) for name in field_names],
            ]
        )

    _style_sheet(sheet)


def _write_failures(sheet: Worksheet, reports: list[ConnectorReport]) -> None:
    sheet.append(["connector", "url", "error"])
    for report in reports:
        for failure in report.failures:
            sheet.append([_cell(report.connector_id), _cell(failure.url), _cell(failure.error)])
    _style_sheet(sheet)


def _field_names(report: ConnectorReport) -> list[str]:
    names: dict[str, None] = {}
    for record in report.records:
        for name in record.data:
            names.setdefault(name, None)
    return list(names)


def _cell(value: str) -> str:
    text = ILLEGAL_CHARACTERS_RE.sub("", value)
    if len(text) > EXCEL_CELL_LIMIT:
        text = text[: EXCEL_CELL_LIMIT - 1] + "…"
    return text


def _sheet_name(connector_id: str, used: set[str]) -> str:
    base = INVALID_SHEET_CHARS.sub("_", connector_id)[:31] or "connector"
    name = base
    counter = 2
    while name in used:
        suffix = f"_{counter}"
        name = base[: 31 - len(suffix)] + suffix
        counter += 1
    used.add(name)
    return name


def _style_sheet(sheet: Worksheet) -> None:
    for cell in sheet[1]:
        cell.font = Font(bold=True)

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    for index, column in enumerate(sheet.columns, start=1):
        cells = list(column)
        if not cells:
            continue

        width = MIN_COLUMN_WIDTH
        for cell in cells:
            text = "" if cell.value is None else str(cell.value)
            longest = max((len(line) for line in text.splitlines()), default=0)
            width = max(width, longest)
            cell.alignment = Alignment(wrap_text=True, vertical="top")

        letter = get_column_letter(index)
        sheet.column_dimensions[letter].width = min(width + 2, MAX_COLUMN_WIDTH)
