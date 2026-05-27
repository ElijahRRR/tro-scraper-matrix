#!/usr/bin/env python3
"""TRO Scraper Matrix — CLI entry point.

Usage:
    python main.py <site|all> [--pages N] [--full] [--export] [--clean]
    python main.py --workflow     # Incremental scrape → merge → export
    python main.py --export       # Export only
    python main.py --clean        # Run cleaning engine only
"""

import logging
import sys
from pathlib import Path

from scrapers.saibeiip import SaibeiipScraper
from scrapers.worldtro import WorldtroScraper
from scrapers.tro123 import Tro123Scraper
from scrapers.tro61 import Tro61Scraper
from scrapers.ipsebe import IpsebeScraper

LOGGER = logging.getLogger(__name__)

SCRAPERS = {
    "saibeiip": SaibeiipScraper,
    "worldtro": WorldtroScraper,
    "123tro": Tro123Scraper,
    "61tro": Tro61Scraper,
    "ipsebe": IpsebeScraper,
}

# Full-run page limits per scraper (used with --full)
FULL_PAGES = {
    "saibeiip": 500,
    "worldtro": 7,
    "123tro": 200,          # 4826/50 ≈ 97 pages, give headroom
    "61tro": 10000,
    "ipsebe": 500,           # 8999/20 = 450 pages, give headroom
}

# ── Workflow configuration ──────────────────────────────────────────────

# Standard DB file per source
WORKFLOW_DBS = {
    "saibeiip":  "saibeiip.db",
    "123tro":    "123tro.db",
    "61tro":     "61tro.db",
    "ipsebe":    "ipsebe.db",
    "worldtro":  "worldtro.db",
}

# Incremental page limits (--workflow mode)
WORKFLOW_PAGES = {
    "saibeiip": 10,
    "123tro":   10,
    "ipsebe":   10,
    "worldtro": 1,      # page=1 = 2026 year only
    # 61tro: special handling via last_page file
}

# 61tro incremental tracking
_61TRO_LAST_PAGE_FILE = Path("61tro.last_page")
_61TRO_INCREMENT = 200

# Legacy DB name → standard name migration
_DB_MIGRATIONS = {
    "123tro_v2.db": "123tro.db",
    "ipsebe_v2.db": "ipsebe.db",
}

# Workflow scrape order: saibeiip last (needs captcha)
_WORKFLOW_ORDER = ["123tro", "ipsebe", "worldtro", "61tro", "saibeiip"]


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s [%(name)s] %(message)s",
    )
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        print(f"Sites: {', '.join(SCRAPERS.keys())}")
        sys.exit(0)

    site = args[0]
    full_mode = "--full" in args
    do_export = "--export" in args
    do_clean = "--clean" in args
    max_pages = 1
    if "--pages" in args:
        idx = args.index("--pages")
        max_pages = int(args[idx + 1])

    if site == "--workflow":
        _run_workflow()
        return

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


# ── Workflow ────────────────────────────────────────────────────────────

def _migrate_dbs():
    """Rename legacy DB files to standard names."""
    for old_name, new_name in _DB_MIGRATIONS.items():
        old_path = Path(old_name)
        new_path = Path(new_name)
        if old_path.exists() and not new_path.exists():
            old_path.rename(new_path)
            LOGGER.info("Migrated %s → %s", old_name, new_name)


def _get_61tro_start_page() -> int:
    """Read the last scraped page for 61tro."""
    if _61TRO_LAST_PAGE_FILE.exists():
        try:
            return int(_61TRO_LAST_PAGE_FILE.read_text().strip())
        except ValueError:
            pass
    return 1


def _save_61tro_last_page(page: int):
    """Save the last scraped page for 61tro."""
    _61TRO_LAST_PAGE_FILE.write_text(str(page))


def _run_workflow():
    """Incremental scrape → merge → export workflow."""
    print("=" * 60)
    print("WORKFLOW: Incremental Scrape → Merge → Export")
    print("=" * 60)

    # Step 0: Migrate legacy DB names
    _migrate_dbs()

    # Step 1: Incremental scrape all sources
    for name in _WORKFLOW_ORDER:
        db_path = Path(WORKFLOW_DBS[name])

        if name == "61tro":
            # Special: incremental from last_page
            start_page = _get_61tro_start_page()
            pages = _61TRO_INCREMENT
            print(f"\n{'='*60}")
            print(f"Scraping: {name} (pages {start_page} → {start_page + pages - 1})")
            print(f"{'='*60}")
            try:
                with Tro61Scraper(db_path=db_path) as scraper:
                    cases = scraper.run(max_pages=pages, start_page=start_page, save=True)
                # Update last_page: start_page + actual pages scraped
                new_last = start_page + pages
                _save_61tro_last_page(new_last)
                LOGGER.info("61tro: updated last_page to %d", new_last)
            except Exception:
                LOGGER.error("61tro scraper failed", exc_info=True)
        else:
            pages = WORKFLOW_PAGES[name]
            print(f"\n{'='*60}")
            print(f"Scraping: {name} ({pages} pages)")
            print(f"{'='*60}")
            try:
                with SCRAPERS[name](db_path=db_path) as scraper:
                    scraper.run(max_pages=pages, save=True)
            except Exception:
                LOGGER.error("Scraper %s failed", name, exc_info=True)
                continue

    # Step 2: Merge all sources
    print(f"\n{'='*60}")
    print("MERGING all sources...")
    print(f"{'='*60}")
    from merge_databases import main as merge_main
    merge_main()

    print("\nWorkflow complete!")


# ── Cleaning ────────────────────────────────────────────────────────────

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
            if row["plaintiff"]:
                brand = row["plaintiff"]
            elif row["title"]:
                title = row["title"]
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
