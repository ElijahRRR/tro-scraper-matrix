import re
from scrapers.base import BaseScraper
from models.case import TROCase


class IpsebeScraper(BaseScraper):
    name = "ipsebe"
    base_url = "https://tro.ipsebe.com"
    api_url = "https://tro.ipsebe.com/api"

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        resp = self.post_json(
            f"{self.api_url}/TroSearch/troContentSearchList",
            json_data={"page": page, "pageSize": 20},
        )
        if resp.get("code") != 0:
            self.logger.error("API error response: %s", resp)
            return []
        data = resp.get("data") or {}
        items = data.get("list") or []
        if not items:
            return []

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

    def scrape_detail(self, case: TROCase) -> TROCase:
        """Enrich case with brand details from getBrand API."""
        brand = case.brand
        if not brand:
            return case
        try:
            resp = self.post_json(
                f"{self.api_url}/TroSearch/getBrand",
                json_data={"brandName": brand},
            )
            if resp.get("code") == 0 and resp.get("data"):
                brand_data = resp["data"]
                if isinstance(brand_data, dict):
                    if brand_data.get("plaintiff") and not case.plaintiff:
                        case.plaintiff = brand_data["plaintiff"]
                    if brand_data.get("lawFirm") and not case.law_firm:
                        case.law_firm = brand_data["lawFirm"]
                    if brand_data.get("court") and not case.court:
                        case.court = brand_data["court"]
                    case.extra["brand_detail"] = brand_data
        except Exception:
            self.logger.warning("Failed to fetch brand details for %s", brand)
        return case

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
