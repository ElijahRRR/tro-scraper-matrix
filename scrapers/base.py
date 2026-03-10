from __future__ import annotations

import logging
import time
import httpx
from abc import ABC, abstractmethod
from pathlib import Path

from scrapling.parser import Adaptor
from db.database import DB_PATH, init_db, upsert_case
from models.case import TROCase, normalize_case_number


class BaseScraper(ABC):
    name: str = "base"
    base_url: str = ""
    headers: dict = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    delay: float = 1.0

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        init_db(self.db_path)
        self.logger = logging.getLogger(f"scraper.{self.name}")
        self.client = httpx.Client(
            headers=self.headers,
            timeout=30.0,
            follow_redirects=True,
        )

    def fetch_page(self, url: str) -> Adaptor:
        try:
            resp = self.client.get(url)
            resp.raise_for_status()
            return Adaptor(resp.text, url=url)
        except Exception as exc:
            self.logger.error("Failed to fetch page %s: %s", url, exc)
            raise

    def fetch_json(self, url: str, **kwargs) -> dict:
        try:
            resp = self.client.get(url, **kwargs)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            self.logger.error("Failed to fetch JSON %s: %s", url, exc)
            raise

    def post_json(self, url: str, data: dict = None, json_data: dict = None) -> dict:
        try:
            resp = self.client.post(url, data=data, json=json_data)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            self.logger.error("Failed to POST JSON %s: %s", url, exc)
            raise

    @abstractmethod
    def scrape_list(self, page: int = 1) -> list[TROCase]:
        """Scrape case list page. Return list of TROCase with basic info."""
        ...

    def scrape_detail(self, case: TROCase) -> TROCase:
        """Optional: enrich a case with detail page data. Default: no-op."""
        return case

    def run(self, max_pages: int = 1, save: bool = True) -> list[TROCase]:
        all_cases = []
        for p in range(1, max_pages + 1):
            self.logger.info("Scraping page %s", p)
            try:
                cases = self.scrape_list(page=p)
            except Exception:
                self.logger.error("Failed to scrape page %s", p, exc_info=True)
                break
            if not cases:
                self.logger.info("No cases on page %s, stopping", p)
                break
            for c in cases:
                if save:
                    try:
                        upsert_case(c, db_path=self.db_path)
                    except Exception:
                        self.logger.error("Failed to persist case %s", c.case_number, exc_info=True)
                        continue
                all_cases.append(c)
            self.logger.info("Got %s cases from page %s", len(cases), p)
            if p < max_pages:
                time.sleep(self.delay)
        self.logger.info("Total: %s cases", len(all_cases))
        return all_cases

    @staticmethod
    def extract_case_number(text: str, *, filing_date: str | None = None, title: str | None = None) -> str:
        return normalize_case_number(text, filing_date=filing_date, title=title)

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
