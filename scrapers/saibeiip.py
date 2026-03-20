import time
from scrapers.base import BaseScraper
from models.case import TROCase


# Map natureOfSuit codes to case types
_NATURE_MAP = {
    "Trademark": "Trademark",
    "Copyright": "Copyright",
    "Patent": "Patent",
    "830": "Trademark",
    "840": "Copyright",
    "820": "Patent",
}


class SaibeiipScraper(BaseScraper):
    name = "saibeiip"
    base_url = "https://tro.saibeiip.com"
    api_url = "/api/tro/o-api/v1/troCase/pageList"

    delay = 1.5

    def _fetch_page_api(self, page: int, case_no: str = "", case_year: str = "") -> dict:
        """Fetch one API page with given filters."""
        resp = self.fetch_json(
            self.base_url + self.api_url,
            params={"pageNum": page, "pageSize": 20, "caseNo": case_no, "caseYear": case_year},
        )
        return resp

    def _parse_items(self, items: list) -> list[TROCase]:
        cases = []
        for item in items:
            case_number = item.get("caseNoFormat") or item.get("caseNo", "")
            nature = item.get("natureOfSuit") or ""
            case_type = _NATURE_MAP.get(nature, _NATURE_MAP.get(str(nature), None))

            keywords = item.get("processKeyWords") or []
            if isinstance(keywords, list):
                keywords = [k.get("name", k) if isinstance(k, dict) else str(k) for k in keywords]

            cases.append(TROCase(
                source=self.name,
                case_number=self.extract_case_number(case_number) if case_number else case_number,
                title=item.get("caseName", ""),
                url=f"{self.base_url}/caseList/{item.get('id', '')}",
                filing_date=item.get("dateFiled"),
                court=item.get("court"),
                plaintiff=item.get("plaintiff") or item.get("plaintiffCn"),
                brand=item.get("brand") or item.get("brandTitle"),
                law_firm=item.get("lawFirmsAbbreviation") or item.get("lawFirms"),
                state=None,
                case_type=case_type,
                summary=item.get("description"),
                extra={
                    "nature_of_suit": nature,
                    "cause": item.get("cause"),
                    "judge": item.get("judge"),
                    "saibei_id": item.get("id"),
                    "status": item.get("status"),
                    "date_hit": item.get("dateHit"),
                    "has_defendant": item.get("hashDefendant"),
                    "has_complaint": item.get("hashComplaint"),
                    "process_keywords": keywords,
                    "plaintiff_names": item.get("plaintiffNames"),
                    "is_mark": item.get("isMark"),
                },
            ))
        return cases

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        """Standard single-page scrape (limited to 10 pages without auth)."""
        resp = self._fetch_page_api(page)
        if resp.get("code") != 0:
            self.logger.error("API error: %s", resp.get("msg"))
            return []
        items = (resp.get("data") or {}).get("list") or []
        return self._parse_items(items) if items else []

    def _scrape_segment(self, case_no_prefix: str, case_year: str, save: bool) -> int:
        """Scrape up to 10 pages for a specific caseNo prefix + year filter."""
        count = 0
        for page in range(1, 11):
            resp = self._fetch_page_api(page, case_no=case_no_prefix, case_year=case_year)
            if resp.get("code") != 0:
                break
            items = (resp.get("data") or {}).get("list") or []
            if not items:
                break
            cases = self._parse_items(items)
            for c in cases:
                if save:
                    try:
                        from db.database import upsert_case
                        upsert_case(c, db_path=self.db_path)
                    except Exception:
                        continue
                count += 1
            time.sleep(self.delay)
        return count

    def run(self, max_pages: int = 1, save: bool = True) -> list[TROCase]:
        """Override run() to use segmented queries bypassing 10-page limit.

        Strategy: query by year + case number prefix segments.
        Each segment stays within 10 pages (200 cases).
        """
        if max_pages <= 10:
            # Simple mode for quick tests
            return super().run(max_pages=max_pages, save=save)

        # Full mode: segmented by year + case_no prefix
        self.logger.info("Full scrape mode: segmented queries to bypass 10-page limit")
        total = 0
        years = ["2026", "2025", "2024", "2023", "2022", "2021"]

        for year in years:
            # First check total for this year
            resp = self._fetch_page_api(1, case_year=year)
            if resp.get("code") != 0:
                continue
            year_total = (resp.get("data") or {}).get("total", 0)
            self.logger.info("Year %s: %d cases total", year, year_total)

            if year_total <= 200:
                # Fits in 10 pages, scrape directly
                count = self._scrape_segment("", year, save)
                total += count
                self.logger.info("Year %s: scraped %d cases directly", year, count)
            else:
                # Need to split by case number prefix
                # Case numbers are like YY-cv-NNNNN, split by first 2 digits of NNNNN
                for prefix_num in range(100):
                    prefix = f"{year[2:]}-cv-{prefix_num:02d}"
                    resp_check = self._fetch_page_api(1, case_no=prefix, case_year=year)
                    if resp_check.get("code") != 0:
                        continue
                    seg_total = (resp_check.get("data") or {}).get("total", 0)
                    if seg_total == 0:
                        continue

                    if seg_total > 200:
                        # Further split by 3rd digit
                        for sub in range(10):
                            sub_prefix = f"{prefix}{sub}"
                            count = self._scrape_segment(sub_prefix, year, save)
                            if count > 0:
                                total += count
                                self.logger.info("  %s: %d cases", sub_prefix, count)
                            time.sleep(0.5)
                    else:
                        count = self._scrape_segment(prefix, year, save)
                        if count > 0:
                            total += count
                            self.logger.info("  %s: %d cases", prefix, count)
                    time.sleep(0.5)

        self.logger.info("Total: %d cases from segmented queries", total)
        return []  # Cases already saved via upsert during scraping


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    with SaibeiipScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.law_firm} | {c.brand} | {c.case_type}")
