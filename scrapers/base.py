import re
import time
import httpx
from abc import ABC, abstractmethod
from scrapling.parser import Adaptor
from models.case import TROCase
from db.database import upsert_case, init_db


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

    def __init__(self):
        init_db()
        self.client = httpx.Client(
            headers=self.headers,
            timeout=30.0,
            follow_redirects=True,
        )

    def fetch_page(self, url: str) -> Adaptor:
        resp = self.client.get(url)
        resp.raise_for_status()
        return Adaptor(resp.text, url=url)

    def fetch_json(self, url: str, **kwargs) -> dict:
        resp = self.client.get(url, **kwargs)
        resp.raise_for_status()
        return resp.json()

    def post_json(self, url: str, data: dict = None, json_data: dict = None) -> dict:
        resp = self.client.post(url, data=data, json=json_data)
        resp.raise_for_status()
        return resp.json()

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
            print(f"[{self.name}] Scraping page {p}...")
            cases = self.scrape_list(page=p)
            if not cases:
                print(f"[{self.name}] No cases on page {p}, stopping.")
                break
            for c in cases:
                if save:
                    upsert_case(c)
                all_cases.append(c)
            print(f"[{self.name}] Got {len(cases)} cases from page {p}")
            if p < max_pages:
                time.sleep(self.delay)
        print(f"[{self.name}] Total: {len(all_cases)} cases")
        return all_cases

    @staticmethod
    def extract_case_number(text: str) -> str:
        m = re.search(r'(\d{2,4})[- ]?cv[- ]?(\d+)', text, re.IGNORECASE)
        if m:
            return f"{m.group(1)}-cv-{m.group(2).zfill(5)}"
        return text.strip()

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
