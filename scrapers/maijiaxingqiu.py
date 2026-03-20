import time
from scrapers.base import BaseScraper
from models.case import TROCase


class MaijiaxingqiuScraper(BaseScraper):
    name = "maijiaxingqiu"
    base_url = "https://www.maijiaxingqiu.com"

    YEAR_PATHS = {
        2026: "/tro-case-lists/2026/",
        2025: "/tro-case-lists/2025/",
        2024: "/tro-case-lists/2024/",
        2023: "/tro-case-lists/2023/",
        2022: "/tro-case-lists/2022/",
    }

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        """Not used directly - run() handles multi-year + multi-page logic."""
        years = sorted(self.YEAR_PATHS.keys(), reverse=True)
        if page < 1 or page > len(years):
            return []
        year = years[page - 1]
        return self._scrape_year_page(year, htmx_page=1)

    def _scrape_year_page(self, year: int, htmx_page: int = 1) -> list[TROCase]:
        """Scrape a single HTMX page for a given year."""
        base_path = self.YEAR_PATHS[year]
        if htmx_page == 1:
            url = f"{self.base_url}{base_path}"
            soup = self.fetch_page(url)
        else:
            url = f"{self.base_url}{base_path}?page={htmx_page}"
            soup = self.fetch_html_fragment(url)

        return self._parse_rows(soup)

    def _parse_rows(self, soup) -> list[TROCase]:
        """Parse table rows from either full page or HTMX fragment."""
        cases = []
        rows = soup.select("tr")
        for row in rows:
            cells = row.select("td")
            if len(cells) < 6:
                continue

            date_text = cells[0].get_text(strip=True)
            if not date_text or date_text == "日期":
                continue

            # Case number in <a> tag
            case_links = cells[1].select("a")
            case_no = case_links[0].get_text(strip=True) if case_links else cells[1].get_text(strip=True)
            href = case_links[0].get("href", "") if case_links else ""
            detail_url = f"{self.base_url}{href}" if href and href.startswith("/") else href

            # Brand in <a> tag
            brand_links = cells[2].select("a")
            brand = brand_links[0].get_text(strip=True) if brand_links else cells[2].get_text(strip=True)

            # Plaintiff in <span> tag
            plaintiff_spans = cells[3].select("span")
            plaintiff = plaintiff_spans[0].get_text(strip=True) if plaintiff_spans else cells[3].get_text(strip=True)

            # Law firm in <a> tag
            law_firm_links = cells[4].select("a")
            law_firm = law_firm_links[0].get_text(strip=True) if law_firm_links else cells[4].get_text(strip=True)

            # State in <span> tag
            state_spans = cells[5].select("span")
            state = state_spans[0].get_text(strip=True) if state_spans else cells[5].get_text(strip=True)

            case_number = self.extract_case_number(case_no) if case_no else case_no
            cases.append(TROCase(
                source=self.name,
                case_number=case_number,
                title=brand or plaintiff or case_no,
                url=detail_url,
                filing_date=date_text,
                state=state,
                plaintiff=plaintiff,
                brand=brand,
                law_firm=law_firm,
            ))
        return cases

    def run(self, max_pages: int = 1, save: bool = True) -> list[TROCase]:
        """Override run() to handle multi-year + HTMX infinite scroll pagination.

        Each year page uses HTMX: page 1 returns full HTML, page 2+ returns
        HTML fragments (just <tr> rows). We paginate within each year until
        no more rows are found.
        """
        from db.database import upsert_case

        all_cases = []
        years = sorted(self.YEAR_PATHS.keys(), reverse=True)

        for year in years:
            self.logger.info("Scraping year %s", year)
            htmx_page = 1
            consecutive_empty = 0

            while True:
                self.logger.info("  Year %s, page %s", year, htmx_page)
                try:
                    cases = self._scrape_year_page(year, htmx_page=htmx_page)
                except Exception:
                    self.logger.error("Failed to scrape year %s page %s",
                                     year, htmx_page, exc_info=True)
                    break

                if not cases:
                    consecutive_empty += 1
                    self.logger.info("  No cases on year %s page %s (empty streak: %s)",
                                     year, htmx_page, consecutive_empty)
                    # For HTMX pagination, one empty page means we're done with this year
                    break

                consecutive_empty = 0
                for c in cases:
                    if save:
                        try:
                            upsert_case(c, db_path=self.db_path)
                        except Exception:
                            self.logger.error("Failed to persist case %s",
                                              c.case_number, exc_info=True)
                            continue
                    all_cases.append(c)

                self.logger.info("  Got %s cases from year %s page %s (total: %s)",
                                 len(cases), year, htmx_page, len(all_cases))

                htmx_page += 1
                time.sleep(self.delay)

        self.logger.info("Total: %s cases from %s years", len(all_cases), len(years))
        return all_cases


if __name__ == "__main__":
    with MaijiaxingqiuScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:10]:
            print(f"  {c.filing_date} | {c.case_number} | {c.brand} | "
                  f"{c.plaintiff[:30] if c.plaintiff else ''} | {c.law_firm} | {c.state}")
        print(f"\nTotal cases: {len(cases)}")
