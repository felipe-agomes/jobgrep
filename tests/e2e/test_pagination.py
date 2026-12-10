from __future__ import annotations

from pathlib import Path

from playwright.async_api import Page

from jobgrep.flow import extract_all_pages
from jobgrep.schema import (
    Action,
    ActionType,
    ExtractAs,
    Locator,
    MultipleMode,
    Pagination,
    PaginationMode,
    PaginationWait,
    Step,
    Strategy,
    WaitChange,
)


def extract_links(selector: str = "a.job") -> Step:
    return Step(
        name="job links",
        action=Action(
            type=ActionType.EXTRACT,
            extract_as=ExtractAs.ATTRIBUTE,
            attribute="href",
            multiple=MultipleMode.LIST,
        ),
        locator=Locator(strategy=Strategy.CSS, value=selector),
    )


def click_css(selector: str) -> Step:
    return Step(
        name="next page",
        action=Action(type=ActionType.CLICK),
        locator=Locator(strategy=Strategy.CSS, value=selector),
    )


def pagination(
    mode: PaginationMode,
    *,
    next_step: Step | None = None,
    max_pages: int = 5,
    timeout_ms: int = 1000,
    url_template: str | None = None,
) -> Pagination:
    return Pagination(
        mode=mode,
        start_page=1,
        max_pages=max_pages,
        wait=PaginationWait(change=WaitChange.DOM, timeout_ms=timeout_ms),
        extract=extract_links(),
        next=next_step,
        url_template=url_template,
    )


async def test_none_mode_extracts_once(page: Page) -> None:
    await page.set_content(
        '<a class="job" href="https://jobs.test/job-1">1</a>'
        '<a class="job" href="https://jobs.test/job-2">2</a>'
    )

    links = await extract_all_pages(page, pagination(PaginationMode.NONE))

    assert links == ["https://jobs.test/job-1", "https://jobs.test/job-2"]


async def test_numbered_pagination_and_dedupe(page: Page) -> None:
    await page.set_content(
        """
        <div id="jobs"><a class="job" href="https://jobs.test/job-1">1</a></div>
        <button id="next-2" onclick="nextPage()">2</button>
        <script>
          function nextPage() {
            document.getElementById('jobs').innerHTML =
              '<a class="job" href="https://jobs.test/job-2">2</a>' +
              '<a class="job" href="https://jobs.test/job-1">dup</a>';
            document.getElementById('next-2').remove();
          }
        </script>
        """
    )

    links = await extract_all_pages(
        page,
        pagination(PaginationMode.NUMBERED, next_step=click_css("#next-{{next_page}}")),
    )

    assert links == ["https://jobs.test/job-1", "https://jobs.test/job-2"]


async def test_numbered_pagination_respects_max_pages(page: Page) -> None:
    await page.set_content(
        """
        <div id="jobs"><a class="job" href="https://jobs.test/job-1">1</a></div>
        <div id="nav"><button id="next-2" onclick="nextPage()">2</button></div>
        <script>
          let page = 1;
          function nextPage() {
            page++;
            document.getElementById('jobs').innerHTML =
              '<a class="job" href="https://jobs.test/job-' + page + '">' + page + '</a>';
            document.getElementById('nav').innerHTML =
              '<button id="next-' + (page + 1) + '" onclick="nextPage()">next</button>';
          }
        </script>
        """
    )

    links = await extract_all_pages(
        page,
        pagination(
            PaginationMode.NUMBERED,
            next_step=click_css("#next-{{next_page}}"),
            max_pages=2,
        ),
    )

    assert links == ["https://jobs.test/job-1", "https://jobs.test/job-2"]


async def test_next_link_mode(page: Page) -> None:
    await page.set_content(
        """
        <div id="jobs"><a class="job" href="https://jobs.test/job-1">1</a></div>
        <button id="go" onclick="nextPage()">Próxima</button>
        <script>
          function nextPage() {
            document.getElementById('jobs').innerHTML =
              '<a class="job" href="https://jobs.test/job-2">2</a>';
            document.getElementById('go').remove();
          }
        </script>
        """
    )

    links = await extract_all_pages(
        page,
        pagination(
            PaginationMode.NEXT_LINK,
            next_step=Step(
                name="next",
                action=Action(type=ActionType.CLICK),
                locator=Locator(strategy=Strategy.ROLE, role="button", name="Próxima"),
            ),
        ),
    )

    assert links == ["https://jobs.test/job-1", "https://jobs.test/job-2"]


async def test_load_more_mode(page: Page) -> None:
    await page.set_content(
        """
        <div id="jobs"><a class="job" href="https://jobs.test/job-1">1</a></div>
        <button id="more" onclick="loadMore()">Carregar mais</button>
        <script>
          function loadMore() {
            const link = document.createElement('a');
            link.className = 'job';
            link.href = 'https://jobs.test/job-2';
            link.textContent = '2';
            document.getElementById('jobs').appendChild(link);
            document.getElementById('more').remove();
          }
        </script>
        """
    )

    links = await extract_all_pages(
        page,
        pagination(
            PaginationMode.LOAD_MORE,
            next_step=Step(
                name="load more",
                action=Action(type=ActionType.CLICK),
                locator=Locator(strategy=Strategy.ROLE, role="button", name="Carregar mais"),
            ),
        ),
    )

    assert links == ["https://jobs.test/job-1", "https://jobs.test/job-2"]


async def test_scroll_mode(page: Page) -> None:
    await page.set_content(
        """
        <div id="jobs"><a class="job" href="https://jobs.test/job-1">1</a></div>
        <div style="height: 2000px"></div>
        <script>
          let added = false;
          window.addEventListener('scroll', () => {
            if (added || window.scrollY < 100) return;
            added = true;
            const link = document.createElement('a');
            link.className = 'job';
            link.href = 'https://jobs.test/job-2';
            link.textContent = '2';
            document.getElementById('jobs').appendChild(link);
          });
        </script>
        """
    )

    links = await extract_all_pages(page, pagination(PaginationMode.SCROLL))

    assert links == ["https://jobs.test/job-1", "https://jobs.test/job-2"]


async def test_url_template_mode(page: Page, repo_root: Path) -> None:
    base = (repo_root / "tests/e2e/html_mocks").resolve().as_uri()
    template = base + "/pagination-{{page}}.html"

    links = await extract_all_pages(
        page,
        pagination(PaginationMode.URL_TEMPLATE, url_template=template),
    )

    assert links == ["https://jobs.test/job-1", "https://jobs.test/job-2"]


async def test_url_template_stops_when_no_new_links(page: Page, repo_root: Path) -> None:
    base = (repo_root / "tests/e2e/html_mocks").resolve().as_uri()
    template = base + "/pagination-1.html"

    links = await extract_all_pages(
        page,
        pagination(
            PaginationMode.URL_TEMPLATE,
            url_template=template,
            max_pages=5,
        ),
    )

    assert links == ["https://jobs.test/job-1"]


async def test_stops_when_page_does_not_change(page: Page) -> None:
    await page.set_content(
        """
        <div id="jobs"><a class="job" href="https://jobs.test/job-1">1</a></div>
        <button id="next-2">2</button>
        """
    )

    links = await extract_all_pages(
        page,
        pagination(
            PaginationMode.NUMBERED,
            next_step=click_css("#next-{{next_page}}"),
            max_pages=10,
            timeout_ms=200,
        ),
    )

    assert links == ["https://jobs.test/job-1"]
