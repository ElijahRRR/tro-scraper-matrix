from scrapers.base import BaseScraper
from models.case import TROCase


class WorldtroScraper(BaseScraper):
    name = "worldtro"
    base_url = "https://worldtro.com"

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        if page > 1:
            return []  # single-page table
        soup = self.fetch_page(f"{self.base_url}/tro/")
        return self._parse_table(soup)

    def _parse_table(self, soup) -> list[TROCase]:
        cases = []
        rows = soup.select("table tr")
        for row in rows[1:]:  # skip header
            cells = row.select("td")
            if len(cells) < 7:
                continue

            date_text = cells[0].get_text(strip=True)
            if not date_text or date_text == "日期":
                continue

            # Case number - may be in <a> tag
            link_el = cells[1].select("a")
            case_no = link_el[0].get_text(strip=True) if link_el else cells[1].get_text(strip=True)
            href = link_el[0].get("href", "") if link_el else ""
            detail_url = f"{self.base_url}{href}" if href and href.startswith("/") else href

            # Plaintiff - may be in <p> tag
            p_el = cells[2].select("p")
            plaintiff = p_el[0].get_text(strip=True) if p_el else cells[2].get_text(strip=True)

            state = cells[3].get_text(strip=True)

            # Law firm - may be in <a> tag
            law_firm_link = cells[4].select("a")
            law_firm = law_firm_link[0].get_text(strip=True) if law_firm_link else cells[4].get_text(strip=True)

            # Brand - may be in <a> tag
            brand_link = cells[5].select("a")
            brand = brand_link[0].get_text(strip=True) if brand_link else cells[5].get_text(strip=True)

            # Case type
            case_type = cells[6].get_text(strip=True)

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
                case_type=case_type if case_type else None,
            ))
        return cases


if __name__ == "__main__":
    with WorldtroScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.plaintiff[:30] if c.plaintiff else ''} | {c.state} | {c.brand} | {c.case_type}")
