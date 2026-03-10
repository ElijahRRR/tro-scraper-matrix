from scrapers.base import BaseScraper
from models.case import TROCase


class SaibeiipScraper(BaseScraper):
    name = "saibeiip"
    base_url = "https://tro.saibeiip.com"
    api_url = "/api/tro/o-api/v1/troCase/pageList"

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        resp = self.fetch_json(
            self.base_url + self.api_url,
            params={"page": page, "pageSize": 20},
        )
        if resp.get("code") != 0:
            print(f"[{self.name}] API error: {resp.get('msg')}")
            return []
        items = resp["data"]["list"]
        cases = []
        for item in items:
            case_number = item.get("caseNoFormat") or item.get("caseNo", "")
            cases.append(TROCase(
                source=self.name,
                case_number=self.extract_case_number(case_number) if case_number else case_number,
                title=item.get("caseName", ""),
                url=f"{self.base_url}/caseList",
                filing_date=item.get("dateFiled"),
                court=item.get("court"),
                plaintiff=item.get("plaintiff") or item.get("plaintiffCn"),
                brand=item.get("brand") or item.get("brandTitle"),
                law_firm=item.get("lawFirmsAbbreviation") or item.get("lawFirms"),
                summary=item.get("description"),
                extra={
                    "nature_of_suit": item.get("natureOfSuit"),
                    "cause": item.get("cause"),
                    "judge": item.get("judge"),
                    "saibei_id": item.get("id"),
                },
            ))
        return cases


if __name__ == "__main__":
    with SaibeiipScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.court} | {c.title[:60]}")
