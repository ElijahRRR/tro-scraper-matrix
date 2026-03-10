from scrapling.parser import Adaptor
from scrapers.base import BaseScraper
from models.case import TROCase


class SellerDefenseScraper(BaseScraper):
    name = "sellerdefense"
    base_url = "https://sellerdefense.cn"

    YEAR_URLS = {
        2026: "/allcase2026/",
        2025: "/allcase2025/",
        2024: "/allcase2024/",
        2023: "/allcase2023/",
        2022: "/allcase2022/",
        2021: "/allcase2021/",
        2020: "/allcase-2020/",
    }

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        # page param maps to year: 1=2026, 2=2025, etc.
        years = sorted(self.YEAR_URLS.keys(), reverse=True)
        if page < 1 or page > len(years):
            return []
        year = years[page - 1]
        url = self.base_url + self.YEAR_URLS[year]
        adaptor = self.fetch_page(url)
        return self._parse_table(adaptor, year)

    def _parse_table(self, adaptor: Adaptor, year: int) -> list[TROCase]:
        cases = []
        rows = adaptor.css("table.wp-block-table tr")
        for row in rows:
            cells = row.css("td")
            if len(cells) < 5:
                continue
            date_text = cells[0].text.strip()
            if date_text in ("起诉时间", ""):
                continue
            case_num = cells[1].text.strip()
            state = cells[2].text.strip()
            law_firm = cells[3].text.strip()
            brand_el = cells[4]
            link_el = brand_el.css("a")
            detail_url = ""
            if link_el:
                detail_url = link_el[0].attrib.get("href", "")
                brand = link_el[0].text.strip() or brand_el.text.strip()
            else:
                brand = brand_el.text.strip()

            case_number = self.extract_case_number(case_num) if case_num else case_num
            cases.append(TROCase(
                source=self.name,
                case_number=case_number,
                title=brand,
                url=detail_url or f"{self.base_url}/allcase{year}/",
                filing_date=date_text,
                state=state,
                law_firm=law_firm,
                brand=brand,
            ))
        return cases


if __name__ == "__main__":
    with SellerDefenseScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.state} | {c.law_firm} | {c.brand}")
