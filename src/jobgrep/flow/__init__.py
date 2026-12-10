"""Scraping flows: list navigation, pagination and (later) job details."""

from jobgrep.flow.list_page import resolve_list_url, run_job_list
from jobgrep.flow.pagination import extract_all_pages

__all__ = ["extract_all_pages", "resolve_list_url", "run_job_list"]
