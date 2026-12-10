"""Connector schema.

A connector is a declarative description of how to scrape one job portal.
It is intentionally small: a list stage (search + pagination), a detail
stage (per-job extraction) and a set of extraction fields.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class SourceType(StrEnum):
    """Where the job list comes from."""

    DOM = "dom"
    HTTP = "http"  # reserved for a future API/JSON source


class Strategy(StrEnum):
    """How to locate an element on the page."""

    CSS = "css"
    ROLE = "role"
    TEXT = "text"
    PLACEHOLDER = "placeholder"
    LABEL = "label"
    TESTID = "testid"


class ActionType(StrEnum):
    CLICK = "click"
    FILL = "fill"
    PRESS = "press"
    SELECT_OPTION = "select_option"
    CHECK = "check"
    HOVER = "hover"
    SCROLL = "scroll"
    WAIT = "wait"
    EXTRACT = "extract"
    GOTO = "goto"


class ExtractAs(StrEnum):
    TEXT = "text"
    ATTRIBUTE = "attribute"
    VALUE = "value"
    HTML = "html"
    COUNT = "count"


class MultipleMode(StrEnum):
    """Behaviour when a locator matches more than one element."""

    FIRST = "first"
    JOIN = "join"
    LIST = "list"


class PaginationMode(StrEnum):
    NUMBERED = "numbered"
    NEXT_LINK = "next_link"
    URL_TEMPLATE = "url_template"
    SCROLL = "scroll"
    LOAD_MORE = "load_more"
    NONE = "none"


class WaitChange(StrEnum):
    """What to wait for before extracting the next page."""

    URL = "url"
    DOM = "dom"
    NONE = "none"


# Actions that do not need a locator.
LOCATORLESS_ACTIONS = frozenset({ActionType.GOTO, ActionType.WAIT})

# Pagination modes that must configure a `next` step.
MODES_WITH_NEXT = frozenset(
    {
        PaginationMode.NUMBERED,
        PaginationMode.NEXT_LINK,
        PaginationMode.LOAD_MORE,
    }
)


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------


class Locator(BaseModel):
    """An element locator, optionally inside a chain of iframes."""

    model_config = ConfigDict(extra="forbid")

    strategy: Strategy
    value: str | None = None
    role: str | None = None
    name: str | None = None
    exact: bool = False
    nth: int | None = Field(default=None, ge=0)
    has_text: str | None = None
    frame: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_required_fields(self) -> "Locator":
        if self.strategy is Strategy.ROLE:
            if not self.role:
                raise ValueError("strategy 'role' requires the 'role' field")
        elif not self.value:
            raise ValueError(
                f"strategy '{self.strategy.value}' requires the 'value' field"
            )
        return self


class Action(BaseModel):
    """A single interaction or extraction instruction."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    type: ActionType
    value: str | None = None
    url: str | None = None
    key: str | None = None
    option: str | list[str] | None = None
    ms: int | None = Field(default=None, ge=0)

    # Extraction options.
    extract_as: ExtractAs = Field(default=ExtractAs.TEXT, alias="as")
    attribute: str | None = None
    multiple: MultipleMode = MultipleMode.JOIN

    @model_validator(mode="after")
    def _validate_required_fields(self) -> "Action":
        required: dict[ActionType, tuple[str, object]] = {
            ActionType.FILL: ("value", self.value),
            ActionType.PRESS: ("key", self.key),
            ActionType.GOTO: ("url", self.url),
            ActionType.SELECT_OPTION: ("option", self.option),
            ActionType.WAIT: ("ms", self.ms),
        }
        rule = required.get(self.type)
        if rule is not None:
            field_name, field_value = rule
            if field_value is None:
                raise ValueError(
                    f"action '{self.type.value}' requires the '{field_name}' field"
                )

        if self.type is ActionType.EXTRACT:
            if self.extract_as is ExtractAs.ATTRIBUTE and not self.attribute:
                raise ValueError(
                    "action 'extract' with as='attribute' requires the 'attribute' field"
                )
        return self


class Step(BaseModel):
    """A named action + locator pair."""

    model_config = ConfigDict(extra="forbid")

    name: str
    action: Action
    locator: Locator | None = None
    optional: bool = False
    timeout_ms: int = Field(default=5000, ge=0)
    wait_after_ms: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _validate_locator(self) -> "Step":
        if self.action.type not in LOCATORLESS_ACTIONS and self.locator is None:
            raise ValueError(
                f"step '{self.name}': action '{self.action.type.value}' requires a locator"
            )
        return self


class PaginationWait(BaseModel):
    model_config = ConfigDict(extra="forbid")

    change: WaitChange = WaitChange.DOM
    timeout_ms: int = Field(default=5000, ge=0)


class Pagination(BaseModel):
    """How to walk through the job list pages."""

    model_config = ConfigDict(extra="forbid")

    mode: PaginationMode = PaginationMode.NONE
    start_page: int = Field(default=1, ge=1)
    max_pages: int = Field(default=50, ge=1)
    wait: PaginationWait = Field(default_factory=PaginationWait)
    extract: Step
    next: Step | None = None
    url_template: str | None = None

    @model_validator(mode="after")
    def _validate_mode(self) -> "Pagination":
        if self.extract.action.type is not ActionType.EXTRACT:
            raise ValueError("pagination 'extract' step must use the 'extract' action")
        if self.mode in MODES_WITH_NEXT and self.next is None:
            raise ValueError(
                f"pagination mode '{self.mode.value}' requires a 'next' step"
            )
        if self.mode is PaginationMode.URL_TEMPLATE and not self.url_template:
            raise ValueError(
                "pagination mode 'url_template' requires the 'url_template' field"
            )
        return self


class FieldSpec(BaseModel):
    """One extracted value / report column."""

    model_config = ConfigDict(extra="forbid")

    name: str
    locator: Locator
    action: Action = Field(default_factory=lambda: Action(type=ActionType.EXTRACT))
    multiple: MultipleMode | None = None

    @model_validator(mode="after")
    def _validate_action(self) -> "FieldSpec":
        if self.action.type is not ActionType.EXTRACT:
            raise ValueError(
                f"field '{self.name}' must use the 'extract' action, "
                f"got '{self.action.type.value}'"
            )
        return self


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------


class ListSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str | None = None
    steps: list[Step] = Field(default_factory=list)
    pagination: Pagination


class DetailSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    steps: list[Step] = Field(default_factory=list)
    fields: list[FieldSpec] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_unique_names(self) -> "DetailSection":
        names = [field.name for field in self.fields]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise ValueError(f"duplicate field names: {', '.join(duplicates)}")
        return self


# ---------------------------------------------------------------------------
# Root model
# ---------------------------------------------------------------------------


class Connector(BaseModel):
    """A complete scraper definition for one portal."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    source: SourceType = SourceType.DOM
    base_url: str | None = None
    list: ListSection
    detail: DetailSection

    @model_validator(mode="after")
    def _validate_entry_url(self) -> "Connector":
        if not self.list.url and not self.base_url:
            raise ValueError("connector needs 'list.url' or 'base_url'")
        if self.source is SourceType.HTTP:
            raise ValueError("source 'http' is not implemented yet")
        return self
