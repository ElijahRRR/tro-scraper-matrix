import json
import re
from scrapers.base import BaseScraper
from models.case import TROCase


class Tro123Scraper(BaseScraper):
    name = "123tro"
    base_url = "https://www.123tro.com"

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        soup = self.fetch_page(
            f"{self.base_url}/caseList?pageNo={page}&pageSize=20",
        )
        return self._parse_nuxt_payload(soup)

    def _parse_nuxt_payload(self, soup) -> list[TROCase]:
        script_el = soup.select_one('script#__NUXT_DATA__')
        if not script_el:
            return []
        raw_text = script_el.get_text()
        if not raw_text:
            return []
        arr = json.loads(raw_text)

        # Find the lists array index from the page data
        lists_idx = self._find_lists_index(arr)
        if lists_idx is None:
            return []

        case_indices = arr[lists_idx]
        if not isinstance(case_indices, list):
            return []

        cases = []
        for ci in case_indices:
            case_obj = arr[ci]
            if not isinstance(case_obj, dict):
                continue
            resolved = {}
            for key, idx in case_obj.items():
                if isinstance(idx, int) and 0 <= idx < len(arr):
                    resolved[key] = arr[idx]
                else:
                    resolved[key] = idx

            case_number = resolved.get("webCaseNumber", "")
            nature = resolved.get("natureOfSuit", "")
            case_type = self._nature_to_case_type(nature)

            cases.append(TROCase(
                source=self.name,
                case_number=self.extract_case_number(case_number) if case_number else case_number,
                title=resolved.get("caseTitle", ""),
                url=f"{self.base_url}/caseList/detail/{resolved.get('id', '')}",
                filing_date=resolved.get("dateFiled"),
                court=resolved.get("courtChineseName") or resolved.get("courtName"),
                plaintiff=resolved.get("plaintiff"),
                brand=resolved.get("brandName"),
                law_firm=resolved.get("lawOfficeShortName") or resolved.get("lawOfficeName"),
                state=self._court_to_state(resolved.get("courtId", "")),
                case_type=case_type,
                extra={
                    "case_number_full": resolved.get("caseNumberFull"),
                    "nature_of_suit": nature,
                    "tro123_id": resolved.get("id"),
                },
            ))
        return cases

    @staticmethod
    def _find_lists_index(arr: list) -> int | None:
        for i, item in enumerate(arr):
            if isinstance(item, dict) and "lists" in item:
                return item["lists"]
        return None

    @staticmethod
    def _nature_to_case_type(nature: str) -> str | None:
        if not nature:
            return None
        nature_lower = nature.lower()
        if "trademark" in nature_lower or "商标" in nature:
            return "Trademark"
        if "copyright" in nature_lower or "版权" in nature or "著作权" in nature:
            return "Copyright"
        if "patent" in nature_lower or "专利" in nature:
            return "Patent"
        return nature if nature else None

    @staticmethod
    def _court_to_state(court_id: str) -> str:
        mapping = {
            "ilnd": "IL", "ilcd": "IL", "ilsd": "IL",
            "flsd": "FL", "flmd": "FL", "flnd": "FL",
            "nysd": "NY", "nyed": "NY", "nynd": "NY", "nywd": "NY",
            "cacd": "CA", "cand": "CA", "casd": "CA", "caed": "CA",
            "txnd": "TX", "txsd": "TX", "txed": "TX", "txwd": "TX",
            "njd": "NJ", "vaed": "VA", "vawd": "VA",
        }
        return mapping.get(court_id, court_id[:2].upper() if court_id else "")


if __name__ == "__main__":
    with Tro123Scraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.court} | {c.law_firm} | {c.brand} | {c.case_type}")
