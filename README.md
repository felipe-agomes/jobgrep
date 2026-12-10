# jobgrep

Configurable job listing scraper driven by declarative YAML **connectors**.
Each connector describes how to search a portal, walk through the result
pages and extract job details. Results are exported to a report.

> Status: stage 6 (live connectors). The full pipeline works end to end and the
> NTT DATA and Nexti connectors have been ported and validated against the live
> portals. Next up: hardening (waits/retries per site) and optional history.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

## Installation

```bash
uv sync
uv run playwright install chromium
```

On Linux/WSL, install the browser system dependencies once:

```bash
sudo env "PATH=$PATH" uv run playwright install-deps chromium
```


## Usage

```bash
# Validate settings, searches and connectors (no browser required)
uv run jobgrep validate

# List available connectors
uv run jobgrep list-connectors

# Run every configured search and write reports/
uv run jobgrep run

# Run a single connector/term with a visible browser
uv run jobgrep run --connector my-portal --term backend --headed

# Show the CLI help
uv run jobgrep --help
```

## Included connectors

- `example` — local HTML mock used by tests; the safe default in `searches.yaml`.
- `nttdata` — NTT DATA EMEAL careers (search form, numbered pagination, detail
  tabs). The detail flow waits for the Lightning page and opens the second tab
  so the requirements are included in the description.
- `nexti` — Nexti/TalentBrand (search via GET query + `url_template`
  pagination, detail fields: title, location, tags, description).

Real connectors live in `connectors/`. Add an entry to `searches.yaml` (or a
local, gitignored `searches.local.yaml`) and run
`jobgrep run --connector <id> [--term <term>]`.

## Project layout

```
settings.yaml        # browser / runtime / output settings
searches.yaml        # connectors to run and their search terms
connectors/*.yml     # one file per job portal
src/jobgrep/
  schema/            # pydantic models (connector, search, settings)
  config/            # YAML loading + {{placeholder}} rendering
  cli.py             # typer commands
tests/               # unit and end-to-end tests
Makefile             # developer shortcuts
.github/workflows/   # CI (ruff + basedpyright + pytest)
```

## Connector schema

```yaml
id: my-portal
source: dom                  # dom (http is reserved for a future API source)
base_url: https://example.com

list:
  url: https://example.com/jobs   # optional, defaults to base_url
  steps:
    - name: Accept cookies
      optional: true             # a failure here does not abort the run
      timeout_ms: 2000
      wait_after_ms: 300
      action: { type: click }
      locator:
        frame: ["#cookie-iframe"]   # zero or more nested iframes
        strategy: role
        role: button
        name: Decline
        exact: true

    - name: Fill search term
      action: { type: fill, value: "{{term}}" }
      locator: { strategy: placeholder, value: "Search jobs" }

  pagination:
    mode: numbered               # numbered | next_link | url_template | scroll | load_more | none
    start_page: 1
    max_pages: 50
    wait: { change: dom, timeout_ms: 5000 }
    extract:
      action: { type: extract, as: attribute, attribute: href, multiple: list }
      locator: { strategy: css, value: "a.job-link" }
    next:
      action: { type: click }
      locator: { strategy: text, value: "{{next_page}}", exact: true }

detail:
  steps:
    - name: Open requirements
      action: { type: click }
      locator: { strategy: role, role: tab, name: Requirements }

  fields:
    - name: Title
      locator: { strategy: css, value: "h1" }

    - name: Description
      action: { type: extract, as: text, multiple: join }
      locator: { strategy: css, value: ".job-description" }
```

### Locator strategies

`css`, `role`, `text`, `placeholder`, `label`, `testid`.

Common options: `frame` (list of iframe selectors), `exact`, `nth`, `has_text`.
`role` requires `role`; the other strategies require `value`.

### Actions

| Action | Required fields | Description |
|---|---|---|
| `click` | — | Click the element |
| `fill` | `value` | Type into an input |
| `press` | `key` | Press a keyboard key |
| `select_option` | `option` | Select one or more options |
| `check` | — | Check a checkbox/radio |
| `hover` | — | Hover the element |
| `scroll` | — | Scroll the element into view |
| `wait` | `ms` | Wait for a fixed amount of time |
| `goto` | `url` | Navigate to a URL (no locator) |
| `extract` | `as` | Extract `text`, `attribute`, `value`, `html` or `count` |

Extraction also supports `attribute` (for `as: attribute`) and
`multiple`: `first`, `join` or `list`.

### Pagination modes

| Mode | Description | Requires |
|---|---|---|
| `none` | Single page | `extract` |
| `numbered` | Clicks page-number buttons; `{{next_page}}` is rendered per page | `extract`, `next` |
| `next_link` | Clicks a fixed "next" link/button | `extract`, `next` |
| `url_template` | Navigates to a URL template using `{{page}}` / `{{next_page}}` | `extract`, `url_template` |
| `load_more` | Clicks a load-more button until it disappears | `extract`, `next` |
| `scroll` | Scrolls to the bottom until no new links appear | `extract` |

The walker stops at `max_pages`, when the next element disappears, or when the
page content/URL does not change within `pagination.wait.timeout_ms`. Links are
resolved against the page URL and de-duplicated by canonical URL (fragments,
`utm_*`/click-id parameters and trailing slashes are ignored).

## Searches

```yaml
- connector: my-portal
  terms: [developer, backend]
  params:
    seniority: senior      # available as {{seniority}} in the connector
```

Every term becomes a separate task. Unknown placeholders are left untouched so
the engine can resolve them later (for example `{{next_page}}`).

## Detail extraction

Each job URL is opened in its own page (up to `runtime.concurrency` at once).
`detail.steps` run on the page and every `detail.fields` entry becomes a report
column. `multiple` can be overridden per field.

Failures are retried up to `runtime.retries` times with linear backoff
(`runtime.retry_delay_ms`). A job that still fails is kept as a failure entry
so a partial report can still be produced.

## Reports

`jobgrep run` writes an `.xlsx` report with one sheet per connector and a
`Failures` sheet when any job failed. Columns are `url`, `term`, `scraped_at`
plus every extracted field (union across jobs, in order of first appearance).
A connector that found no jobs still gets a header-only sheet.

The output path comes from `settings.yaml`: `output.directory`,
`output.filename` (supports `{timestamp}`) and `output.formats`. Excel is the
only implemented format; CSV/JSON plug into the same writer interface later.

## Tests and quality checks

```bash
make test          # uv run pytest
make lint          # ruff check
make format        # ruff format + ruff check --fix
make typecheck     # basedpyright
make check         # lint + format-check + typecheck + tests
make pre-commit    # run pre-commit on every file
```

`make hooks` installs the git pre-commit hook (ruff check, ruff format and
basedpyright). CI runs the same checks on every push and pull request.

Configuration lives in `pyproject.toml`:
- `[tool.ruff]` — linter + formatter
- `[tool.basedpyright]` — type checker

