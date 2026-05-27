from __future__ import annotations

import logging
import random
import time
import httpx
from abc import ABC, abstractmethod
from pathlib import Path

from bs4 import BeautifulSoup

from config import (
    PROXY_URL, DEFAULT_HEADERS, REQUEST_TIMEOUT,
    MAX_RETRIES, RETRY_BASE_DELAY, DEFAULT_PAGE_DELAY, DB_PATH,
)
from db.database import init_db, upsert_case
from models.case import TROCase, normalize_case_number


def _retry_request(func, logger, retries=MAX_RETRIES):
    """Execute *func* with exponential-backoff retries on transient errors."""
    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            return func()
        except (httpx.TimeoutException, httpx.ConnectError, httpx.ProxyError,
                httpx.RemoteProtocolError, httpx.ReadError) as exc:
            last_exc = exc
            wait = RETRY_BASE_DELAY * (2 ** (attempt - 1)) + random.uniform(0, 2)
            logger.warning("Transient error (attempt %s/%s): %s – retrying in %.1fs",
                           attempt, retries, exc, wait)
            time.sleep(wait)
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status in (429, 502, 503, 504, 520, 521, 522, 523, 524):
                last_exc = exc
                wait = RETRY_BASE_DELAY * (2 ** (attempt - 1)) + random.uniform(0, 2)
                logger.warning("HTTP %s (attempt %s/%s) – retrying in %.1fs",
                               status, attempt, retries, wait)
                time.sleep(wait)
            else:
                raise
    raise last_exc  # type: ignore[misc]


class BaseScraper(ABC):
    name: str = "base"
    base_url: str = ""
    delay: float = DEFAULT_PAGE_DELAY

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        init_db(self.db_path)
        self.logger = logging.getLogger(f"scraper.{self.name}")

        proxy = PROXY_URL
        if proxy:
            self.logger.info("Using proxy: %s", proxy.split("@")[-1])

        self.client = httpx.Client(
            headers=DEFAULT_HEADERS,
            timeout=REQUEST_TIMEOUT,
            follow_redirects=True,
            proxy=proxy,
            verify=False,
        )

    # --- HTTP helpers ---

    def fetch_page(self, url: str) -> BeautifulSoup:
        """Fetch a full HTML page and return a BeautifulSoup object."""
        def _do():
            resp = self.client.get(url)
            resp.raise_for_status()
            return BeautifulSoup(resp.text, "lxml")
        return _retry_request(_do, self.logger)

    def fetch_html_fragment(self, url: str) -> BeautifulSoup:
        """Fetch an HTML fragment (e.g. HTMX partial) and return BS4 soup."""
        def _do():
            resp = self.client.get(url)
            resp.raise_for_status()
            return BeautifulSoup(resp.text, "lxml")
        return _retry_request(_do, self.logger)

    def fetch_json(self, url: str, **kwargs) -> dict:
        def _do():
            resp = self.client.get(url, **kwargs)
            resp.raise_for_status()
            return resp.json()
        return _retry_request(_do, self.logger)

    def post_json(self, url: str, data: dict = None, json_data: dict = None) -> dict:
        def _do():
            resp = self.client.post(url, data=data, json=json_data)
            resp.raise_for_status()
            return resp.json()
        return _retry_request(_do, self.logger)

    def fetch_bytes(self, url: str) -> bytes:
        """Fetch raw bytes (for image downloads)."""
        def _do():
            resp = self.client.get(url)
            resp.raise_for_status()
            return resp.content
        return _retry_request(_do, self.logger)

    # --- Scraping interface ---

    @abstractmethod
    def scrape_list(self, page: int = 1) -> list[TROCase]:
        """Scrape case list page. Return list of TROCase with basic info."""
        ...

    def scrape_detail(self, case: TROCase) -> TROCase:
        """Optional: enrich a case with detail page data. Default: no-op."""
        return case

    def run(self, max_pages: int = 1, save: bool = True, start_page: int = 1) -> list[TROCase]:
        all_cases = []
        consecutive_failures = 0
        consecutive_empty = 0
        last_page_fingerprint = None

        end_page = start_page + max_pages
        for p in range(start_page, end_page):
            self.logger.info("Scraping page %s", p)
            try:
                cases = self.scrape_list(page=p)
                consecutive_failures = 0
            except Exception:
                self.logger.error("Failed to scrape page %s (after retries)", p, exc_info=True)
                consecutive_failures += 1
                if consecutive_failures >= 5:
                    self.logger.error("5 consecutive page failures – aborting scraper")
                    break
                time.sleep(5)
                continue

            if not cases:
                consecutive_empty += 1
                self.logger.info("No cases on page %s (empty streak: %s)", p, consecutive_empty)
                if consecutive_empty >= 3:
                    self.logger.info("3 consecutive empty pages – stopping")
                    break
                continue

            current_fingerprint = {c.case_number for c in cases if c.case_number}
            if current_fingerprint and current_fingerprint == last_page_fingerprint:
                self.logger.info("Page %s identical to previous (loop detected) – stopping", p)
                break
            last_page_fingerprint = current_fingerprint

            consecutive_empty = 0
            for c in cases:
                if save:
                    try:
                        upsert_case(c, db_path=self.db_path)
                    except Exception:
                        self.logger.error("Failed to persist case %s", c.case_number, exc_info=True)
                        continue
                all_cases.append(c)
            self.logger.info("Got %s cases from page %s (total so far: %s)",
                             len(cases), p, len(all_cases))
            if p < max_pages:
                time.sleep(self.delay)

        self.logger.info("Total: %s cases", len(all_cases))
        return all_cases

    @staticmethod
    def extract_case_number(text: str, *, filing_date: str | None = None,
                            title: str | None = None) -> str:
        return normalize_case_number(text, filing_date=filing_date, title=title)

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
