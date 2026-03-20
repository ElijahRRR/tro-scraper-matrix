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
        soup = self.fetch_page(url)
        return self._parse_articles(soup)

    def _parse_articles(self, soup) -> list[TROCase]:
        cases = []
        lis = soup.select("ul li")
        for li in lis:
            info_a = li.select(".info_a")
            if not info_a:
                continue
            title = info_a[0].get_text(strip=True)
            links = li.select("a")
            href = links[0].get("href", "") if links else ""
            detail_url = f"{self.base_url}{href}" if href and href.startswith("/") else href

            info_b = li.select(".info_b")
            summary = info_b[0].get_text(strip=True) if info_b else ""

            date_spans = li.select(".info_c1 span")
            date_text = ""
            if date_spans:
                date_text = date_spans[0].get_text(strip=True).replace("发布日期：", "")

            case_number = self._extract_case_from_title(title)
            if not case_number:
                self.logger.debug("Skipping non-case article: %s", title[:50])
                continue
            cases.append(TROCase(
                source=self.name,
                case_number=case_number,
                title=title,
                url=detail_url,
                filing_date=date_text,
                summary=summary,
            ))
        return cases

    def scrape_detail(self, case: TROCase) -> TROCase:
        """Fetch article detail page and extract structured case info."""
        if not case.url:
            return case
        try:
            soup = self.fetch_page(case.url)
        except Exception:
            self.logger.warning("Failed to fetch detail for %s", case.case_number)
            return case

        # Get article body text
        body = soup.select_one(".article-content, .content, .news-content, .detail-content, article")
        if not body:
            body = soup.select_one("body")
        if not body:
            return case

        text = body.get_text()

        # Extract structured "案件信息" fields
        case_no_match = re.search(r'案件号[：:]\s*(.+?)(?:\n|$)', text)
        if case_no_match:
            extracted = case_no_match.group(1).strip()
            parsed = self.extract_case_number(extracted)
            if parsed:
                case.case_number = parsed

        plaintiff_match = re.search(r'品牌原告[：:]\s*(.+?)(?:\n|$)', text)
        if plaintiff_match and not case.plaintiff:
            case.plaintiff = plaintiff_match.group(1).strip()

        case_type_match = re.search(r'起诉类型[：:]\s*(.+?)(?:\n|$)', text)
        if case_type_match:
            case.case_type = case_type_match.group(1).strip()

        date_match = re.search(r'起诉日期[：:]\s*(.+?)(?:\n|$)', text)
        if date_match:
            case.filing_date = date_match.group(1).strip()

        law_firm_match = re.search(r'代理律所[：:]\s*(.+?)(?:\n|$)', text)
        if law_firm_match and not case.law_firm:
            case.law_firm = law_firm_match.group(1).strip()

        # Extract trademarks from quoted strings (e.g. "DUNDER MIFFLIN")
        trademarks = re.findall(r'["\u201c]([A-Z][A-Z\s\-\']+)["\u201d]', text)
        if trademarks:
            # Deduplicate while preserving order
            seen = set()
            unique = []
            for tm in trademarks:
                tm_clean = tm.strip()
                if tm_clean and tm_clean not in seen:
                    seen.add(tm_clean)
                    unique.append(tm_clean)
            case.trademarks = unique

        # Extract product categories from "包括...等" pattern
        cat_matches = re.findall(r'包括([\u4e00-\u9fff\w、（）\(\)]+?)等', text)
        if cat_matches:
            categories = []
            for match in cat_matches:
                parts = re.split(r'[、,，]', match)
                categories.extend(p.strip() for p in parts if p.strip())
            case.product_categories = categories

        return case

    @staticmethod
    def _extract_case_from_title(title: str) -> str:
        # Try direct cv pattern first (e.g. "26-cv-3038" or "[26-cv-3038]")
        m = re.search(r'(\d{2,4})[- ]?cv[- ]?(\d+)', title, re.IGNORECASE)
        if m:
            return f"{m.group(1)}-cv-{m.group(2).zfill(5)}"
        # Try bracket with case number inside (e.g. 【26-cv-3038】)
        bracket = re.search(r'[【\[]\s*(\d{2,4}[- ]?cv[- ]?\d+)\s*[】\]]', title, re.IGNORECASE)
        if bracket:
            return bracket.group(1)
        return ""


if __name__ == "__main__":
    with QqdipScraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.title[:50]}")
        # Test detail scraping on first case with a URL
        for c in cases:
            if c.url:
                detail = s.scrape_detail(c)
                print(f"\nDetail: {detail.case_number} | plaintiff={detail.plaintiff} | "
                      f"type={detail.case_type} | trademarks={detail.trademarks} | "
                      f"categories={detail.product_categories}")
                break
