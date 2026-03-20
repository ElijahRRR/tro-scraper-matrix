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

    delay = 2.0  # slower to avoid triggering captcha

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        resp = self.fetch_json(
            self.base_url + self.api_url,
            params={"pageNum": page, "pageSize": 20, "caseNo": "", "caseYear": ""},
        )
        if resp.get("code") != 0:
            self.logger.error("API error: %s", resp.get("msg"))
            return []
        data = resp.get("data") or {}
        items = data.get("list") or []
        if not items:
            return []
        cases = []
        for item in items:
            case_number = item.get("caseNoFormat") or item.get("caseNo", "")
            nature = item.get("natureOfSuit") or ""
            case_type = _NATURE_MAP.get(nature, _NATURE_MAP.get(str(nature), None))

            # Extract process keywords for extra context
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
                state=None,  # extracted from court in cleaning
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


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    with SaibeiipScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.law_firm} | {c.brand} | {c.case_type}")
