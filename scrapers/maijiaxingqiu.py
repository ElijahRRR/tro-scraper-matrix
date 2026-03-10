from scrapers.base import BaseScraper
from models.case import TROCase


class MaijiaxingqiuScraper(BaseScraper):
    name = "maijiaxingqiu"
    base_url = "https://www.maijiaxingqiu.com"

    YEAR_PATHS = {
        2026: "/tro-case-lists/2026/",
        2025: "/tro-case-lists/2025/",
        2024: "/tro-case-lists/2024/",
        2023: "/tro-case-lists/2023/",
    }

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        years = sorted(self.YEAR_PATHS.keys(), reverse=True)
        if page < 1 or page > len(years):
            return []
        year = years[page - 1]
        url = self.base_url + self.YEAR_PATHS[year]
        adaptor = self.fetch_page(url)
        return self._parse_table(adaptor)

    def _parse_table(self, adaptor) -> list[TROCase]:
        cases = []
        tables = adaptor.css("table")
        if not tables:
            return []
        rows = tables[0].css("tr")
        for row in rows[1:]:  # skip header
            cells = row.css("td")
            if len(cells) < 6:
                continue

            date_text = cells[0].text.strip()
            if not date_text or date_text == "日期":
                continue

            # Case number in <a> tag
            case_link = cells[1].css("a")
            case_no = case_link[0].text.strip() if case_link else cells[1].text.strip()
            href = case_link[0].attrib.get("href", "") if case_link else ""
            detail_url = f"{self.base_url}{href}" if href else ""

            # Brand in <a> tag
            brand_link = cells[2].css("a")
            brand = brand_link[0].text.strip() if brand_link else cells[2].text.strip()

            # Plaintiff in <span> tag
            plaintiff_span = cells[3].css("span")
            plaintiff = plaintiff_span[0].text.strip() if plaintiff_span else cells[3].text.strip()

            # Law firm in <a> tag
            law_firm_link = cells[4].css("a")
            law_firm = law_firm_link[0].text.strip() if law_firm_link else cells[4].text.strip()

            # State in <span> tag
            state_span = cells[5].css("span")
            state = state_span[0].text.strip() if state_span else cells[5].text.strip()

            case_number = self.extract_case_number(case_no) if case_no else case_no
            cases.append(TROCase(
                source=self.name,
                case_number=case_number,
                title=brand or plaintiff or case_no,
                url=detail_url,
                filing_date=date_text,
                state=state,
                plaintiff=plaintiff,
                brand=brand,
                law_firm=law_firm,
            ))
        return cases


if __name__ == "__main__":
    with MaijiaxingqiuScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.brand} | {c.plaintiff[:30] if c.plaintiff else ''} | {c.law_firm} | {c.state}")
