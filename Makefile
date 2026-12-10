.PHONY: install browsers hooks test lint format format-check typecheck check pre-commit validate clean

install:
	uv sync

browsers:
	uv run playwright install chromium

hooks:
	uv run pre-commit install

test:
	uv run pytest

lint:
	uv run ruff check .

format:
	uv run ruff format .
	uv run ruff check --fix .

format-check:
	uv run ruff format --check .

typecheck:
	uv run basedpyright

check: lint format-check typecheck test

pre-commit:
	uv run pre-commit run --all-files

validate:
	uv run jobgrep validate

clean:
	rm -rf .pytest_cache .ruff_cache .coverage htmlcov
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
