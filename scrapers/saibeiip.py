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

    # requestId cookie from manual captcha verification (required for page 11+)
    REQUEST_ID = "7FDA6F7B7312409D8BE90B676F198B07"

    delay = 3.0  # saibeiip rate-limits at ~60 pages with 1.5s delay

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.client.cookies.set("requestId", self.REQUEST_ID, domain="tro.saibeiip.com")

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
        import time as _time
        for attempt in range(3):
            resp = self._fetch_page_api(page)
            if resp.get("code") == 0:
                items = (resp.get("data") or {}).get("list") or []
                return self._parse_items(items) if items else []
            msg = resp.get("msg", "")
            if "频繁" in msg or "frequent" in msg.lower():
                wait = 10 * (attempt + 1)
                self.logger.warning("Rate limited on page %d, waiting %ds...", page, wait)
                _time.sleep(wait)
                continue
            self.logger.error("API error: %s", msg)
            return []
        self.logger.error("Rate limited 3 times on page %d, giving up", page)
        return []

    # With requestId cookie, standard run() pagination works for all 471 pages


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    with SaibeiipScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.law_firm} | {c.brand} | {c.case_type}")
