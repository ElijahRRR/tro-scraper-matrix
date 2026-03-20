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
    "saibeiip": 500,          # 9400+ cases, 471 pages
    "worldtro": 1,            # single page, all cases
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
        print("Usage: python main.py <site|all> [--pages N] [--full]")
        print(f"Sites: {', '.join(SCRAPERS.keys())}")
        print("Flags:")
        print("  --pages N   Scrape N pages (default: 1)")
        print("  --full      Scrape all available pages")
        sys.exit(0)

    site = args[0]
    full_mode = "--full" in args
    max_pages = 1
    if "--pages" in args:
        idx = args.index("--pages")
        max_pages = int(args[idx + 1])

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


if __name__ == "__main__":
    main()
