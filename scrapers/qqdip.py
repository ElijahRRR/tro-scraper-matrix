import re
from scrapers.base import BaseScraper
from models.case import TROCase


class QqdipScraper(BaseScraper):
    name = "qqdip"
    base_url = "https://www.qqdip.com"
    list_path = "/article/xinwenzixun.html"

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        if page == 1:
            url = f"{self.base_url}{self.list_path}"
        else:
            url = f"{self.base_url}/article/xinwenzixun/list_3_{page}.html"
        adaptor = self.fetch_page(url)
        return self._parse_articles(adaptor)

    def _parse_articles(self, adaptor) -> list[TROCase]:
        cases = []
        lis = adaptor.css("ul li")
        for li in lis:
            info_a = li.css(".info_a")
            if not info_a:
                continue
            title = info_a[0].text.strip()
            link = li.css("a")
            href = link[0].attrib.get("href", "") if link else ""
            detail_url = f"{self.base_url}{href}" if href and href.startswith("/") else href

            info_b = li.css(".info_b")
            summary = info_b[0].text.strip() if info_b else ""

            date_span = li.css(".info_c1 span")
            date_text = ""
            if date_span:
                date_text = date_span[0].text.strip().replace("发布日期：", "")

            case_number = self._extract_case_from_title(title)
            cases.append(TROCase(
                source=self.name,
                case_number=case_number or title[:30],
                title=title,
                url=detail_url,
                filing_date=date_text,
                summary=summary,
            ))
        return cases

    @staticmethod
    def _extract_case_from_title(title: str) -> str:
        m = re.search(r'(\d{2,4})[- ]?cv[- ]?(\d+)', title, re.IGNORECASE)
        if m:
            return f"{m.group(1)}-cv-{m.group(2).zfill(5)}"
        bracket = re.search(r'[【\[](.+?)[】\]]', title)
        if bracket:
            return bracket.group(1)
        return ""


if __name__ == "__main__":
    with QqdipScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.title[:50]}")
