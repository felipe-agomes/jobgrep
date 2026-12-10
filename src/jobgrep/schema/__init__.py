"""Pydantic schemas for connectors, searches and settings."""

from jobgrep.schema.connector import (
    Action,
    ActionType,
    Connector,
    DetailSection,
    ExtractAs,
    FieldSpec,
    ListSection,
    Locator,
    MultipleMode,
    Pagination,
    PaginationMode,
    PaginationWait,
    SourceType,
    Step,
    Strategy,
    WaitChange,
)
from jobgrep.schema.search import Search
from jobgrep.schema.settings import (
    BrowserSettings,
    OutputFormat,
    OutputSettings,
    RuntimeSettings,
    Settings,
)

__all__ = [
    "Action",
    "ActionType",
    "BrowserSettings",
    "Connector",
    "DetailSection",
    "ExtractAs",
    "FieldSpec",
    "ListSection",
    "Locator",
    "MultipleMode",
    "OutputFormat",
    "OutputSettings",
    "Pagination",
    "PaginationMode",
    "PaginationWait",
    "RuntimeSettings",
    "Search",
    "Settings",
    "SourceType",
    "Step",
    "Strategy",
    "WaitChange",
]
