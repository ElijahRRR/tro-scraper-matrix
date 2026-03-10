from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import main as main_module
from cleaning_engine import normalize_law_firm
from db.database import count_cases, init_db, query_cases, upsert_case
from models.case import TROCase, normalize_case_number
from scrapers.base import BaseScraper


class NormalizationTests(unittest.TestCase):
    def test_normalize_case_number_variants(self):
        self.assertEqual(normalize_case_number("24-cv-1234"), "2024-cv-01234")
        self.assertEqual(normalize_case_number("2024 cv 01234"), "2024-cv-01234")
        self.assertEqual(normalize_case_number("Case No. 1:26-cv-2454"), "2026-cv-02454")

    def test_normalize_case_number_infers_year_from_filing_date(self):
        self.assertEqual(
            normalize_case_number("123", filing_date="2026-03-10"),
            "2026-cv-00123",
        )

    def test_normalize_law_firm_aliases(self):
        self.assertEqual(normalize_law_firm("Greer, Burns & Crain"), "GBC")
        self.assertEqual(normalize_law_firm("GBC律所"), "GBC")
        self.assertEqual(normalize_law_firm("Hughes Socol Piers"), "HSP")
        self.assertEqual(normalize_law_firm("Stephen M. Gaffigan"), "SMG")


class DatabaseHardeningTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "tro_cases.db"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_upsert_case_deduplicates_across_sources(self):
        init_db(self.db_path)

        upsert_case(
            TROCase(
                source="sellerdefense",
                case_number="26-cv-2454",
                title="Short title",
                url="https://example.com/a",
                filing_date="2026-03-01",
                law_firm="Greer, Burns & Crain",
            ),
            db_path=self.db_path,
        )
        upsert_case(
            TROCase(
                source="maijiaxingqiu",
                case_number="2026 cv 02454",
                title="Longer and richer descriptive title",
                url="https://example.com/detail/2454",
                filing_date="2026-03-02",
                plaintiff="Example Plaintiff",
                law_firm="GBC律所",
                extra={"origin": "second"},
            ),
            db_path=self.db_path,
        )

        self.assertEqual(count_cases(db_path=self.db_path), 1)
        row = query_cases(limit=1, db_path=self.db_path)[0]
        self.assertEqual(row["case_number"], "2026-cv-02454")
        self.assertEqual(row["law_firm"], "GBC")
        self.assertEqual(row["title"], "Longer and richer descriptive title")

        extra = json.loads(row["extra"])
        self.assertEqual(extra["origin"], "second")
        self.assertEqual(extra["sources"], ["sellerdefense", "maijiaxingqiu"])

    def test_init_db_migrates_legacy_composite_uniqueness(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            """
            CREATE TABLE tro_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                case_number TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                filing_date TEXT,
                court TEXT,
                plaintiff TEXT,
                brand TEXT,
                law_firm TEXT,
                state TEXT,
                summary TEXT,
                extra TEXT DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(source, case_number)
            )
            """
        )
        conn.execute(
            """
            INSERT INTO tro_cases (source, case_number, title, url, filing_date, law_firm, extra)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "sellerdefense",
                "26-cv-2454",
                "Short title",
                "https://example.com/a",
                "2026-03-01",
                "Greer, Burns & Crain",
                "{}",
            ),
        )
        conn.execute(
            """
            INSERT INTO tro_cases (source, case_number, title, url, filing_date, law_firm, plaintiff, extra)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "maijiaxingqiu",
                "2026-cv-02454",
                "Longer and richer descriptive title",
                "https://example.com/detail/2454",
                "2026-03-02",
                "GBC律所",
                "Example Plaintiff",
                '{"origin": "legacy"}',
            ),
        )
        conn.commit()
        conn.close()

        init_db(self.db_path)

        self.assertEqual(count_cases(db_path=self.db_path), 1)
        row = query_cases(limit=1, db_path=self.db_path)[0]
        self.assertEqual(row["case_number"], "2026-cv-02454")
        self.assertEqual(row["law_firm"], "GBC")
        self.assertEqual(json.loads(row["extra"])["sources"], ["sellerdefense", "maijiaxingqiu"])


class ScraperResilienceTests(unittest.TestCase):
    def test_base_scraper_run_logs_and_stops_on_page_error(self):
        class FailingScraper(BaseScraper):
            name = "failing"

            def scrape_list(self, page: int = 1):
                raise RuntimeError("boom")

        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "cases.db"
            with self.assertLogs("scraper.failing", level="ERROR") as logs:
                with FailingScraper(db_path=db_path) as scraper:
                    cases = scraper.run(max_pages=1, save=True)

        self.assertEqual(cases, [])
        self.assertTrue(any("Failed to scrape page 1" in message for message in logs.output))

    def test_main_continues_after_scraper_failure(self):
        class ExplodingScraper:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def run(self, max_pages: int = 1, save: bool = True):
                raise RuntimeError("boom")

        class RecordingScraper:
            runs = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def run(self, max_pages: int = 1, save: bool = True):
                type(self).runs += 1
                return []

        RecordingScraper.runs = 0
        with patch.dict(main_module.SCRAPERS, {"broken": ExplodingScraper, "ok": RecordingScraper}, clear=True):
            with patch.object(sys, "argv", ["main.py", "all"]):
                with self.assertLogs(main_module.LOGGER.name, level="ERROR") as logs:
                    main_module.main()

        self.assertEqual(RecordingScraper.runs, 1)
        self.assertTrue(any("Scraper broken aborted" in message for message in logs.output))


if __name__ == "__main__":
    unittest.main()
