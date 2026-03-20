from scrapers.base import BaseScraper
from models.case import TROCase


class SellerDefenseScraper(BaseScraper):
    name = "sellerdefense"
    base_url = "https://sellerdefense.cn"

    # 2021-2023 pages return 404 (confirmed 2026-03-20)
    YEAR_URLS = {
        2026: "/allcase2026/",
        2025: "/allcase2025/",
        2024: "/allcase2024/",
        2020: "/allcase-2020/",
    }

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        years = sorted(self.YEAR_URLS.keys(), reverse=True)
        if page < 1 or page > len(years):
            return []
        year = years[page - 1]
        url = self.base_url + self.YEAR_URLS[year]
        soup = self.fetch_page(url)
        return self._parse_table(soup, year)

    def _parse_table(self, soup, year: int) -> list[TROCase]:
        cases = []
        rows = soup.select("table tr")
        for row in rows:
            cells = row.select("td")
            if len(cells) < 5:
                continue
            date_text = cells[0].get_text(strip=True)
            if date_text in ("起诉时间", ""):
                continue
            case_num = cells[1].get_text(strip=True)
            state = cells[2].get_text(strip=True)
            law_firm = cells[3].get_text(strip=True)
            brand_cell = cells[4]
            link_el = brand_cell.select_one("a")
            if link_el:
                detail_url = link_el.get("href", "")
                brand = link_el.get_text(strip=True) or brand_cell.get_text(strip=True)
            else:
                detail_url = ""
                brand = brand_cell.get_text(strip=True)

            case_number = self.extract_case_number(case_num) if case_num else ""
            if not case_number or not any(c.isdigit() for c in case_number):
                self.logger.debug("Skipping row with invalid case number: %s", case_num)
                continue
            cases.append(TROCase(
                source=self.name,
                case_number=case_number,
                title=brand,
                url=detail_url or f"{self.base_url}/allcase{year}/",
                filing_date=date_text,
                state=state,
                law_firm=law_firm,
                brand=brand,
                case_type="Trademark",
            ))
        return cases


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    with SellerDefenseScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.state} | {c.law_firm} | {c.brand}")
