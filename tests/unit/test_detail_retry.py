from __future__ import annotations

from typing import Any

from playwright.async_api import Error as PlaywrightError

from jobgrep.flow import detail as detail_module
from jobgrep.flow.detail import run_job_info
from jobgrep.model import JobRecord
from jobgrep.schema import DetailSection


class FakePage:
    async def close(self) -> None:
        return None


class FakeBrowser:
    def __init__(self) -> None:
        self.pages = 0

    async def new_page(self) -> FakePage:
        self.pages += 1
        return FakePage()


async def test_retries_transient_failures(monkeypatch: Any) -> None:
    attempts = {"count": 0}

    async def fake_extract_job(*_args: Any, **kwargs: Any) -> JobRecord:
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise PlaywrightError("temporary failure")
        return JobRecord(
            connector_id=kwargs["connector_id"],
            url=kwargs["url"],
            data={"Title": "ok"},
        )

    monkeypatch.setattr(detail_module, "extract_job", fake_extract_job)

    result = await run_job_info(
        "mock",
        DetailSection(fields=[]),
        FakeBrowser(),  # type: ignore[arg-type]
        ["https://jobs.test/job-1"],
        retries=1,
        retry_delay_ms=1,
    )

    assert attempts["count"] == 2
    assert len(result.records) == 1
    assert result.records[0].data == {"Title": "ok"}
    assert result.failures == []


async def test_records_failure_after_last_attempt(monkeypatch: Any) -> None:
    attempts = {"count": 0}

    async def always_fail(*_args: Any, **_kwargs: Any) -> JobRecord:
        attempts["count"] += 1
        raise PlaywrightError("persistent failure")

    monkeypatch.setattr(detail_module, "extract_job", always_fail)

    result = await run_job_info(
        "mock",
        DetailSection(fields=[]),
        FakeBrowser(),  # type: ignore[arg-type]
        ["https://jobs.test/job-1"],
        retries=2,
        retry_delay_ms=1,
    )

    assert attempts["count"] == 3
    assert result.records == []
    assert len(result.failures) == 1
    assert "persistent failure" in result.failures[0].error
