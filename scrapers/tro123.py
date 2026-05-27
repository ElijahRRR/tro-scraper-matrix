"""123tro.com scraper using the public JSON API.

The admin.123tro.com API supports direct HTTP GET requests without
authentication for the case list endpoint. No browser automation needed.

API: GET https://admin.123tro.com/front/api/pacerCase/pageList
  ?pageNo=1&pageSize=50  (max pageSize=50; 100 returns code 310)

Response:
  { "code": 200, "msg": "成功", "data": { "count": N, "pageNo": 1, "pageSize": 50, "lists": [...] } }

Each list item has: webCaseNumber, caseNumberFull, uniqueCaseNumber,
dateFiled, plaintiff, lawOfficeName, lawOfficeShortName, brandName,
courtId, courtChineseName, caseTitle, etc.

Detail pages require login, so only list data is collected.
"""

from scrapers.base import BaseScraper
from models.case import TROCase


class Tro123Scraper(BaseScraper):
    name = "123tro"
    base_url = "https://admin.123tro.com"
    delay = 0.3  # API is fast; light delay to be polite

    API_URL = "https://admin.123tro.com/front/api/pacerCase/pageList"
    PAGE_SIZE = 50  # max allowed; 100 returns code 310

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        data = self.fetch_json(
            self.API_URL,
            params={"pageNo": page, "pageSize": self.PAGE_SIZE},
        )

        if data.get("code") != 200:
            self.logger.warning("API returned code %s: %s", data.get("code"), data.get("msg"))
            return []

        payload = data.get("data", {})
        items = payload.get("lists") or []

        if page == 1:
            total = payload.get("count", 0)
            self.logger.info("API reports %d total cases", total)

        cases = []
        for item in items:
            case_no = item.get("caseNumberFull") or item.get("webCaseNumber") or ""
            if not case_no:
                continue

            unique_case = item.get("uniqueCaseNumber") or ""
            detail_url = f"https://www.123tro.com/caseList/detail/{unique_case}" if unique_case else ""

            cases.append(TROCase(
                source=self.name,
                case_number=case_no,
                title=item.get("caseTitle") or item.get("brandName") or case_no,
                url=detail_url,
                filing_date=item.get("dateFiled") or "",
                court=item.get("courtChineseName") or item.get("courtId") or "",
                plaintiff=item.get("plaintiff") or "",
                law_firm=item.get("lawOfficeName") or "",
                law_firm_abbr=item.get("lawOfficeShortName") or "",
                brand=item.get("brandName") or "",
            ))
        return cases


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")
    with Tro123Scraper() as s:
        cases = s.run(max_pages=3, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.law_firm} | {c.brand}")
