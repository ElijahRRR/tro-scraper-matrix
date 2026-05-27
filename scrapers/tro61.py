import re
from scrapers.base import BaseScraper
from models.case import TROCase


class Tro61Scraper(BaseScraper):
    name = "61tro"
    base_url = "https://61tro.com"

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        url = f"{self.base_url}/?page={page}" if page > 1 else self.base_url
        soup = self.fetch_page(url)
        return self._parse_bids(soup)

    def _parse_bids(self, soup) -> list[TROCase]:
        cases = []
        bids = soup.select(".bid")
        for bid in bids:
            h4_links = bid.select("h4 a")
            h5_links = bid.select("h5 a")
            case_no = h4_links[0].get_text(strip=True) if h4_links else ""
            title = h5_links[0].get_text(strip=True) if h5_links else ""
            href = h4_links[0].get("href", "") if h4_links else ""
            detail_url = f"{self.base_url}{href}" if href and href.startswith("/") else href

            date_text = ""
            court = ""
            brand = ""
            law_firm = ""

            p_items = bid.select(".p-item p")
            for p in p_items:
                spans = p.select("span")
                links = p.select("a")
                span_text = spans[0].get_text(strip=True) if spans else ""
                link_text = links[0].get_text(strip=True) if links else ""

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

    def scrape_detail(self, case: TROCase) -> TROCase:
        """Fetch detail page and enrich the case with additional data."""
        if not case.url:
            return case
        try:
            soup = self.fetch_page(case.url)
        except Exception:
            self.logger.warning("Failed to fetch detail for %s", case.case_number)
            return case

        # Extract detail fields from .post-item p > span
        detail_items = soup.select(".post-item p")
        for item in detail_items:
            spans = item.select("span")
            if not spans:
                continue
            span = spans[0]
            label = span.get_text(strip=True)
            link = span.select_one("a")
            value = link.get_text(strip=True) if link else ""

            if "日期" in label:
                date_val = label.replace("日期：", "").replace("日期:", "").strip()
                if date_val and not case.filing_date:
                    case.filing_date = date_val
            elif "法院" in label:
                if value and not case.court:
                    case.court = value
            elif "品牌" in label:
                if value and not case.brand:
                    case.brand = re.sub(r'\s+', ' ', value).strip()
            elif "律所" in label:
                if value and not case.law_firm:
                    law_firm = re.sub(r'\s+', ' ', value).strip()
                    if law_firm != "暂无数据":
                        case.law_firm = law_firm

        # Extract case timeline from .layui-timeline-item
        timeline_items = soup.select(".layui-timeline-item")
        if timeline_items:
            timeline = []
            for ti in timeline_items:
                date_el = ti.select_one(".layui-timeline-title")
                date_str = date_el.get_text(strip=True) if date_el else ""
                events = []
                for vt in ti.select(".v-text"):
                    # Remove translation links before extracting text
                    for cn in vt.select("a.cn"):
                        cn.decompose()
                    text = vt.get_text(strip=True)
                    if text:
                        events.append(text)
                entry = f"{date_str}: {', '.join(events)}" if events else date_str
                if entry:
                    timeline.append(entry)
            if timeline:
                case.extra["timeline"] = timeline

        return case


if __name__ == "__main__":
    with Tro61Scraper() as s:
        cases = s.run(max_pages=1, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.court} | {c.brand} | {c.law_firm}")
        # Test detail scraping on first case
        if cases:
            detail = s.scrape_detail(cases[0])
            print(f"\nDetail: {detail.case_number} | extra={detail.extra}")
