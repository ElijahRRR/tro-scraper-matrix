import re
from scrapers.base import BaseScraper
from models.case import TROCase


class IpsebeScraper(BaseScraper):
    name = "ipsebe"
    base_url = "https://tro.ipsebe.com"
    api_url = "https://tro.ipsebe.com//api"

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        resp = self.post_json(
            f"{self.api_url}/TroSearch/troContentSearchList",
            json_data={"page": page, "pageSize": 20},
        )
        if resp.get("code") != 0:
            self.logger.error("API error response: %s", resp)
            return []
        items = resp["data"]["list"]
        cases = []
        for item in items:
            title = item.get("title", "")
            case_number = self._extract_case_from_title(title)
            cases.append(TROCase(
                source=self.name,
                case_number=case_number or title[:30],
                title=title,
                url=f"{self.base_url}/#/detail?id={item.get('contentId', '')}",
                filing_date=item.get("inputTime", "").split(" ")[0] if item.get("inputTime") else None,
                summary=item.get("description"),
                extra={
                    "category": item.get("categoryName"),
                    "view_count": item.get("viewNum"),
                    "content_id": item.get("contentId"),
                },
            ))
        return cases

    @staticmethod
    def _extract_case_from_title(title: str) -> str:
        m = re.search(r'(\d{2,4})[- ]?cv[- ]?(\d+)', title, re.IGNORECASE)
        if m:
            return f"{m.group(1)}-cv-{m.group(2).zfill(5)}"
        return ""


if __name__ == "__main__":
    with IpsebeScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.title[:50]}")
