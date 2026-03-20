"""123tro.com scraper using Playwright for pagination.

The 123tro API (admin.123tro.com) only responds to requests from within
the Nuxt app context. We use Playwright to automate the browser and
extract table data from the DOM.
"""

import logging
import time
from pathlib import Path

from models.case import TROCase, normalize_case_number
from config import DB_PATH, PROXY_URL
from db.database import init_db, upsert_case

LOGGER = logging.getLogger("scraper.123tro")


class Tro123Scraper:
    name = "123tro"

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        init_db(self.db_path)
        self.logger = LOGGER

    def _parse_table_from_page(self, page) -> list[TROCase]:
        """Extract cases from the current DOM table."""
        cases = []
        rows = page.query_selector_all("table tr")
        for row in rows:
            cells = row.query_selector_all("td")
            if len(cells) < 5:
                continue
            date_text = cells[0].inner_text().strip()
            if not date_text or date_text == "起诉时间":
                continue

            case_no_el = cells[1].query_selector("a")
            case_no = case_no_el.inner_text().strip() if case_no_el else cells[1].inner_text().strip()
            href = case_no_el.get_attribute("href") if case_no_el else ""

            law_firm_el = cells[2].query_selector("a")
            law_firm = law_firm_el.inner_text().strip() if law_firm_el else cells[2].inner_text().strip()

            plaintiff = cells[3].inner_text().strip()

            brand_el = cells[4].query_selector("a")
            brand = brand_el.inner_text().strip() if brand_el else cells[4].inner_text().strip()

            case_number = normalize_case_number(case_no) if case_no else ""
            if not case_number or not any(c.isdigit() for c in case_number):
                continue

            detail_url = f"https://www.123tro.com{href}" if href and href.startswith("/") else href or ""

            cases.append(TROCase(
                source=self.name,
                case_number=case_number,
                title=brand or plaintiff or case_no,
                url=detail_url,
                filing_date=date_text,
                plaintiff=plaintiff,
                law_firm=law_firm,
                brand=brand,
            ))
        return cases

    def run(self, max_pages: int = 1, save: bool = True) -> list[TROCase]:
        from playwright.sync_api import sync_playwright

        all_cases = []

        proxy_config = None
        if PROXY_URL:
            from urllib.parse import urlparse
            p = urlparse(PROXY_URL)
            proxy_config = {
                "server": f"{p.scheme}://{p.hostname}:{p.port}",
                "username": p.username,
                "password": p.password,
            }

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, proxy=proxy_config)
            context = browser.new_context(
                ignore_https_errors=True,
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            )
            page = context.new_page()

            self.logger.info("Loading 123tro.com/caseList...")
            page.goto("https://www.123tro.com/caseList", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector("table tr td", timeout=30000)

            # Page 1
            cases = self._parse_table_from_page(page)
            for c in cases:
                if save:
                    try:
                        upsert_case(c, db_path=self.db_path)
                    except Exception:
                        continue
                all_cases.append(c)
            self.logger.info("Page 1: %d cases (total: %d)", len(cases), len(all_cases))

            prev_first_case = cases[0].case_number if cases else ""

            # Paginate via input box
            for p_num in range(2, max_pages + 1):
                try:
                    # Find page input (el-pagination)
                    input_el = page.query_selector(".el-pagination input[type='number']")
                    if not input_el:
                        # Broader search
                        for inp in page.query_selector_all("input"):
                            inp_type = inp.get_attribute("type") or ""
                            inp_class = inp.get_attribute("class") or ""
                            if inp_type == "number" or "pagination" in inp_class:
                                input_el = inp
                                break

                    if not input_el:
                        self.logger.warning("Page input not found, stopping at page %d", p_num - 1)
                        break

                    input_el.click()
                    input_el.fill("")
                    input_el.fill(str(p_num))
                    input_el.press("Enter")

                    time.sleep(2)
                    page.wait_for_load_state("networkidle", timeout=15000)

                    cases = self._parse_table_from_page(page)

                    # Check for duplicate page (loop detection)
                    curr_first = cases[0].case_number if cases else ""
                    if curr_first and curr_first == prev_first_case:
                        self.logger.info("Page %d same as previous, stopping", p_num)
                        break
                    prev_first_case = curr_first

                    if not cases:
                        self.logger.info("Page %d: empty, stopping", p_num)
                        break

                    for c in cases:
                        if save:
                            try:
                                upsert_case(c, db_path=self.db_path)
                            except Exception:
                                continue
                        all_cases.append(c)

                    if p_num % 20 == 0 or p_num <= 5:
                        self.logger.info("Page %d: %d cases (total: %d)", p_num, len(cases), len(all_cases))

                except Exception as exc:
                    self.logger.error("Error on page %d: %s", p_num, exc)
                    break

            browser.close()

        self.logger.info("Total: %d cases", len(all_cases))
        return all_cases

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")
    with Tro123Scraper() as s:
        cases = s.run(max_pages=3, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.law_firm} | {c.brand}")
