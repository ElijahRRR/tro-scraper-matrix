from scrapers.base import BaseScraper
from models.case import TROCase


class MaijiazhichiScraper(BaseScraper):
    name = "maijiazhichi"
    base_url = "https://case.maijiazhichi.com"

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        if page > 1:
            return []  # single-page table
        adaptor = self.fetch_page(f"{self.base_url}/trolist")
        return self._parse_table(adaptor)

    def _parse_table(self, adaptor) -> list[TROCase]:
        cases = []
        rows = adaptor.css("table#bodys tr")
        for row in rows[1:]:  # skip header
            cells = row.css("td")
            if len(cells) < 7:
                continue
            date_text = cells[0].text.strip()
            if not date_text or date_text == "日期":
                continue

            link_el = cells[1].css("a")
            case_no = link_el[0].text.strip() if link_el else cells[1].text.strip()
            href = link_el[0].attrib.get("href", "") if link_el else ""
            detail_url = f"{self.base_url}{href}" if href else ""

            p_el = cells[2].css("p")
            plaintiff = p_el[0].text.strip() if p_el else cells[2].text.strip()

            state = cells[3].text.strip()

            law_firm_link = cells[4].css("a")
            law_firm = law_firm_link[0].text.strip() if law_firm_link else cells[4].text.strip()

            brand_link = cells[5].css("a")
            brand = brand_link[0].text.strip() if brand_link else cells[5].text.strip()

            case_type = cells[6].text.strip()

            case_number = self.extract_case_number(case_no) if case_no else case_no
            cases.append(TROCase(
                source=self.name,
                case_number=case_number,
                title=plaintiff or brand or case_no,
                url=detail_url,
                filing_date=date_text,
                state=state,
                plaintiff=plaintiff,
                law_firm=law_firm,
                brand=brand,
                extra={"case_type": case_type} if case_type else {},
            ))
        return cases


if __name__ == "__main__":
    with MaijiazhichiScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.plaintiff[:30] if c.plaintiff else ''} | {c.state} | {c.brand}")
