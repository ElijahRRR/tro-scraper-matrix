#!/usr/bin/env python3
import logging
import sys

from scrapers.sellerdefense import SellerDefenseScraper
from scrapers.saibeiip import SaibeiipScraper
from scrapers.maijiazhichi import MaijiazhichiScraper
from scrapers.tro123 import Tro123Scraper
from scrapers.tro61 import Tro61Scraper
from scrapers.qqdip import QqdipScraper
from scrapers.ipsebe import IpsebeScraper
from scrapers.maijiaxingqiu import MaijiaxingqiuScraper

LOGGER = logging.getLogger(__name__)

SCRAPERS = {
    "sellerdefense": SellerDefenseScraper,
    "saibeiip": SaibeiipScraper,
    "maijiazhichi": MaijiazhichiScraper,
    "123tro": Tro123Scraper,
    "61tro": Tro61Scraper,
    "qqdip": QqdipScraper,
    "ipsebe": IpsebeScraper,
    "maijiaxingqiu": MaijiaxingqiuScraper,
}


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s [%(name)s] %(message)s",
    )
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print("Usage: python main.py <site|all> [--pages N]")
        print(f"Sites: {', '.join(SCRAPERS.keys())}")
        sys.exit(0)

    site = args[0]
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
        print(f"\n{'='*60}")
        print(f"Scraping: {name}")
        print(f"{'='*60}")
        try:
            with SCRAPERS[name]() as scraper:
                scraper.run(max_pages=max_pages, save=True)
        except Exception:
            LOGGER.error("Scraper %s aborted with an unhandled exception", name, exc_info=True)
            continue


if __name__ == "__main__":
    main()
