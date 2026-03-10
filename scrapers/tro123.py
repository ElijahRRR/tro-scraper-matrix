import json
import re
from scrapers.base import BaseScraper
from models.case import TROCase


class Tro123Scraper(BaseScraper):
    name = "123tro"
    base_url = "https://www.123tro.com"

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        resp = self.client.get(
            f"{self.base_url}/caseList",
            params={"pageNo": page, "pageSize": 20},
        )
        resp.raise_for_status()
        return self._parse_nuxt_payload(resp.text)

    def _parse_nuxt_payload(self, html: str) -> list[TROCase]:
        match = re.search(
            r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', html, re.DOTALL
        )
        if not match:
            return []
        arr = json.loads(match.group(1))

        # Find the lists array index from the page data
        # Structure: arr[42] = [case_idx1, case_idx2, ...]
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
                extra={
                    "case_number_full": resolved.get("caseNumberFull"),
                    "nature_of_suit": resolved.get("natureOfSuit"),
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
            print(f"  {c.filing_date} | {c.case_number} | {c.court} | {c.law_firm} | {c.brand}")
