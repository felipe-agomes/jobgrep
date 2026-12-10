"""Shared Playwright fixtures and the engine mock page."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest_asyncio
from playwright.async_api import Browser, Page, Playwright, async_playwright

MOCK_HTML = """
<!DOCTYPE html>
<html lang="pt-BR">
<head><meta charset="UTF-8"><title>Engine Mock</title></head>
<body>
  <iframe id="cookie" srcdoc="<body><button>Decline</button></body>"></iframe>

  <label for="text-input">Text input</label>
  <input id="text-input" type="text" placeholder="Search jobs" />
  <label for="readonly-input">Readonly input</label>
  <input id="readonly-input" type="text" value="Readonly input" readonly />

  <button id="submit" onclick="globalThis.__submitted = true; document.title = 'submitted'">
    Submit
  </button>
  <button data-testid="save" onclick="globalThis.__saved = true">Save</button>

  <select id="level">
    <option value="">-</option>
    <option value="junior">Junior</option>
    <option value="senior">Senior</option>
  </select>
  <input type="checkbox" id="remote" />

  <div class="job"><a href="/vaga-1">Vaga 1</a></div>
  <div class="job"><a href="/vaga-2">Vaga 2</a></div>
  <div class="job"><a href="/vaga-3">Vaga 3</a></div>
</body>
</html>
"""


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def playwright_instance() -> AsyncIterator[Playwright]:
    async with async_playwright() as playwright:
        yield playwright


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def browser(playwright_instance: Playwright) -> AsyncIterator[Browser]:
    browser = await playwright_instance.chromium.launch(headless=True)
    yield browser
    await browser.close()


@pytest_asyncio.fixture(loop_scope="session")
async def page(browser: Browser) -> AsyncIterator[Page]:
    page = await browser.new_page()
    yield page
    await page.close()


@pytest_asyncio.fixture(autouse=True, loop_scope="session")
async def mock_page(page: Page) -> AsyncIterator[Page]:
    """Every e2e test starts from the engine mock document."""
    await page.set_content(MOCK_HTML)
    yield page
