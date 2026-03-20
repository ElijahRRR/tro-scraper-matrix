from scrapers.base import BaseScraper
from models.case import TROCase


class WorldtroScraper(BaseScraper):
    name = "worldtro"
    base_url = "https://worldtro.com"

    # Yearly case list pages (page param maps to year)
    YEAR_URLS = {
        2026: "/2026/",
        2025: "/2025nianzuixintroanjian/",
        2024: "/2024niantroanjian/",
        2023: "/2023niantroanjian/",
        2022: "/2022niantroanjian/",
        2021: "/2021niantroanjian/",
        2020: "/2020niantroanjian/",
    }

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        years = sorted(self.YEAR_URLS.keys(), reverse=True)
        if page < 1 or page > len(years):
            return []
        year = years[page - 1]
        url = self.base_url + self.YEAR_URLS[year]
        self.logger.info("Fetching year %d: %s", year, url)
        try:
            soup = self.fetch_page(url)
        except Exception:
            self.logger.warning("Failed to fetch year %d", year)
            return []
        return self._parse_table(soup)

    def _parse_table(self, soup) -> list[TROCase]:
        cases = []
        rows = soup.select("table tr")
        for row in rows:
            cells = row.select("td")
            if len(cells) < 6:
                continue

            date_text = cells[0].get_text(strip=True)
            if not date_text or date_text == "日期":
                continue

            # Case number
            link_el = cells[1].select_one("a")
            case_no = link_el.get_text(strip=True) if link_el else cells[1].get_text(strip=True)
            href = link_el.get("href", "") if link_el else ""
            detail_url = href if href.startswith("http") else f"{self.base_url}{href}" if href else ""

            # Plaintiff
            plaintiff = cells[2].get_text(strip=True)

            # State
            state = cells[3].get_text(strip=True)

            # Law firm
            law_firm = cells[4].get_text(strip=True)

            # Brand
            brand_el = cells[5].select_one("a")
            brand = brand_el.get_text(strip=True) if brand_el else cells[5].get_text(strip=True)

            # Case type (column 6 if exists)
            case_type = cells[6].get_text(strip=True) if len(cells) > 6 else None

            case_number = self.extract_case_number(case_no) if case_no else ""
            if not case_number or not any(c.isdigit() for c in case_number):
                continue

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
    import logging
    logging.basicConfig(level=logging.INFO)
    with WorldtroScraper() as s:
        cases = s.run(max_pages=7, save=False)
        print(f"Total: {len(cases)}")
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.plaintiff} | {c.brand}")
