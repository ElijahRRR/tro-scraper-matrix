#!/usr/bin/env python3
import logging
import sys

from scrapers.sellerdefense import SellerDefenseScraper
from scrapers.saibeiip import SaibeiipScraper
from scrapers.worldtro import WorldtroScraper
from scrapers.tro123 import Tro123Scraper
from scrapers.tro61 import Tro61Scraper
from scrapers.qqdip import QqdipScraper
from scrapers.ipsebe import IpsebeScraper
from scrapers.maijiaxingqiu import MaijiaxingqiuScraper

LOGGER = logging.getLogger(__name__)

SCRAPERS = {
    "sellerdefense": SellerDefenseScraper,
    "saibeiip": SaibeiipScraper,
    "worldtro": WorldtroScraper,
    "123tro": Tro123Scraper,
    "61tro": Tro61Scraper,
    "qqdip": QqdipScraper,
    "ipsebe": IpsebeScraper,
    "maijiaxingqiu": MaijiaxingqiuScraper,
}

# Full-run page limits per scraper (used with --full)
FULL_PAGES = {
    "sellerdefense": 7,      # 7 years (2020-2026)
    "saibeiip": 500,          # 9400+ cases, 471 pages (requires requestId cookie from manual captcha)
    "worldtro": 7,            # 7 years (2020-2026)
    "123tro": 250,            # 4700+ cases, 20/page
    "61tro": 500,             # 9300+ cases, 469 pages
    "qqdip": 140,             # ~2200 articles
    "ipsebe": 25,             # ~190 articles
    "maijiaxingqiu": 999,     # handled by custom run() with HTMX
}


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s [%(name)s] %(message)s",
    )
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print("Usage: python main.py <site|all> [--pages N] [--full] [--export] [--clean]")
        print(f"Sites: {', '.join(SCRAPERS.keys())}")
        print("Flags:")
        print("  --pages N   Scrape N pages (default: 1)")
        print("  --full      Scrape all available pages")
        print("  --export    Export to Excel after scraping")
        print("  --clean     Run cleaning engine on existing DB")
        sys.exit(0)

    site = args[0]
    full_mode = "--full" in args
    do_export = "--export" in args
    do_clean = "--clean" in args
    max_pages = 1
    if "--pages" in args:
        idx = args.index("--pages")
        max_pages = int(args[idx + 1])

    if site == "--export":
        from export_excel import export_to_excel
        export_to_excel()
        return

    if site == "--clean":
        _run_clean()
        return

    if site == "all":
        targets = list(SCRAPERS.keys())
    elif site in SCRAPERS:
        targets = [site]
    else:
        print(f"Unknown site: {site}")
        print(f"Available: {', '.join(SCRAPERS.keys())}")
        sys.exit(1)

    for name in targets:
        pages = FULL_PAGES.get(name, 1) if full_mode else max_pages
        print(f"\n{'='*60}")
        print(f"Scraping: {name} (pages: {pages})")
        print(f"{'='*60}")
        try:
            with SCRAPERS[name]() as scraper:
                scraper.run(max_pages=pages, save=True)
        except Exception:
            LOGGER.error("Scraper %s aborted with an unhandled exception", name, exc_info=True)
            continue

    if do_clean:
        _run_clean()

    if do_export:
        from export_excel import export_to_excel
        export_to_excel()


def _run_clean():
    """Run brand cleaning on all existing DB records."""
    import sqlite3, re
    from config import DB_PATH
    from cleaning_engine import normalize_brand, normalize_court, normalize_state

    print("Running cleaning engine on existing DB...")
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT id, brand, plaintiff, title, court, state FROM tro_cases").fetchall()
    updated = 0
    for row in rows:
        brand = row["brand"]

        # Fill empty brand from plaintiff or title
        if not brand or brand.strip() == "":
            # Try plaintiff as brand
            if row["plaintiff"]:
                brand = row["plaintiff"]
            elif row["title"]:
                title = row["title"]
                # Skip if title looks like a case number
                if not re.match(r'^\d{4}-cv-\d+$', title) and not re.match(r'^\d{2}-cv-\d+$', title):
                    brand_from_title = re.sub(
                        r'\s+V\.?\s+.*$', '', title, flags=re.IGNORECASE
                    ).strip()
                    if brand_from_title and len(brand_from_title) >= 2:
                        brand = brand_from_title

        new_brand = normalize_brand(brand)
        new_court = normalize_court(row["court"])
        new_state = normalize_state(row["state"], court=row["court"])
        if new_brand != row["brand"] or new_court != row["court"] or new_state != row["state"]:
            conn.execute(
                "UPDATE tro_cases SET brand=?, court=?, state=? WHERE id=?",
                (new_brand, new_court, new_state, row["id"]),
            )
            updated += 1
    conn.commit()
    conn.close()
    print(f"Cleaned {updated} / {len(rows)} records")


if __name__ == "__main__":
    main()
