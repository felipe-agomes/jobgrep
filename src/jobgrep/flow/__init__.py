"""Scraping flows: list navigation, pagination and job details."""

from jobgrep.flow.detail import DetailResult, run_job_info
from jobgrep.flow.detail_page import extract_job
from jobgrep.flow.list_page import resolve_list_url, run_job_list
from jobgrep.flow.pagination import extract_all_pages
from jobgrep.flow.runner import run_searches
from jobgrep.model import JobFailure

__all__ = [
    "DetailResult",
    "JobFailure",
    "extract_all_pages",
    "extract_job",
    "resolve_list_url",
    "run_job_info",
    "run_job_list",
    "run_searches",
]
