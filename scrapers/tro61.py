import re
from scrapers.base import BaseScraper
from models.case import TROCase


class Tro61Scraper(BaseScraper):
    name = "61tro"
    base_url = "https://61tro.com"

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        url = f"{self.base_url}/?page={page}" if page > 1 else self.base_url
        adaptor = self.fetch_page(url)
        return self._parse_bids(adaptor)

    def _parse_bids(self, adaptor) -> list[TROCase]:
        cases = []
        bids = adaptor.css(".bid")
        for bid in bids:
            h4_link = bid.css("h4 a")
            h5_link = bid.css("h5 a")
            case_no = h4_link[0].text.strip() if h4_link else ""
            title = h5_link[0].text.strip() if h5_link else ""
            href = h4_link[0].attrib.get("href", "") if h4_link else ""
            detail_url = f"{self.base_url}{href}" if href else ""

            date_text = ""
            court = ""
            brand = ""
            law_firm = ""

            p_items = bid.css(".p-item p")
            for p in p_items:
                span = p.css("span")
                link = p.css("a")
                span_text = span[0].text.strip() if span else ""
                link_text = link[0].text.strip() if link else ""

                if span_text.startswith("日期"):
                    date_text = span_text.replace("日期：", "").strip()
                elif span_text.startswith("法院"):
                    court = link_text or span_text.replace("法院：", "").strip()
                elif span_text.startswith("品牌"):
                    brand = link_text or span_text.replace("品牌：", "").strip()
                    brand = re.sub(r'\s+', ' ', brand).strip()
                elif span_text.startswith("律所"):
                    law_firm = link_text or span_text.replace("律所：", "").strip()
                    law_firm = re.sub(r'\s+', ' ', law_firm).strip()
                    if law_firm == "暂无数据":
                        law_firm = ""

            case_number = self.extract_case_number(case_no) if case_no else case_no
            cases.append(TROCase(
                source=self.name,
                case_number=case_number,
                title=title,
                url=detail_url,
                filing_date=date_text,
                court=court,
                brand=brand,
                law_firm=law_firm,
            ))
        return cases


if __name__ == "__main__":
    with Tro61Scraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.court} | {c.brand} | {c.law_firm}")
