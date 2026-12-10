"""Report writers."""

from jobgrep.errors import ConfigError
from jobgrep.report.base import ConnectorReport, ReportWriter, build_output_path
from jobgrep.report.excel import ExcelReportWriter
from jobgrep.schema import OutputFormat


def create_writer(output_format: OutputFormat) -> ReportWriter:
    if output_format is OutputFormat.EXCEL:
        return ExcelReportWriter()
    raise ConfigError(f"output format not implemented yet: {output_format.value}")


__all__ = [
    "ConnectorReport",
    "ExcelReportWriter",
    "ReportWriter",
    "build_output_path",
    "create_writer",
]
