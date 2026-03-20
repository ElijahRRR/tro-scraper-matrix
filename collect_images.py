"""Collect trademark/copyright images from ipsebe via Playwright + httpx download."""

import logging
import time
import re

from config import DB_PATH, PROXY_URL
from db.database import init_db
from scrapers.image_downloader import download_image

logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")
LOGGER = logging.getLogger("image_collector")


def collect_ipsebe_images(max_pages: int = 20):
    """Use Playwright to browse ipsebe case list, click brand cells, extract image URLs."""
    from playwright.sync_api import sync_playwright
    from urllib.parse import urlparse

    LOGGER.info("=== Collecting ipsebe brand images via Playwright ===")
    init_db(DB_PATH)

    proxy_config = None  # ipsebe doesn't need proxy for browsing

    collected = 0
    seen_brands = set()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, proxy=proxy_config)
        context = browser.new_context(
            ignore_https_errors=True,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        )
        page = context.new_page()

        LOGGER.info("Loading ipsebe case list...")
        page.goto("https://tro.ipsebe.com/#/troSearchList", timeout=60000)
        time.sleep(5)
        page.wait_for_selector("table", timeout=30000)
        time.sleep(3)

        for pg in range(1, max_pages + 1):
            # Get all rows, extract brand text from column 3 (涉案知识产权)
            rows = page.query_selector_all("table tbody tr")
            brands_on_page = []

            for row in rows:
                tds = row.query_selector_all("td")
                if len(tds) < 7:
                    continue
                case_no = tds[0].inner_text().strip()
                brand_text = tds[3].inner_text().strip()
                # Skip empty or "密封未公开"
                if not brand_text or "密封" in brand_text or "未公开" in brand_text:
                    continue
                if brand_text in seen_brands:
                    continue
                brands_on_page.append((brand_text, case_no, tds[3]))

            for brand_text, case_no, brand_td in brands_on_page:
                seen_brands.add(brand_text)
                try:
                    # Click the brand cell to open modal
                    brand_td.click()
                    time.sleep(2)

                    # Check if modal opened with images
                    dialog = page.query_selector(".el-drawer__body")
                    if not dialog:
                        time.sleep(1)
                        dialog = page.query_selector(".el-drawer__body")

                    if dialog:
                        imgs = dialog.query_selector_all("img[src*='trofile'], img[src*='ipsebe'], img[src*='http']")
                        for img in imgs:
                            src = img.get_attribute("src") or ""
                            if not src or len(src) < 20:
                                continue
                            if any(skip in src.lower() for skip in ["qrcode", "icon", "avatar", "logo.png"]):
                                continue

                            path = download_image(
                                url=src, source="ipsebe",
                                case_number=case_no, brand=brand_text,
                                image_type="trademark_logo",
                            )
                            if path:
                                collected += 1
                                LOGGER.info("  Downloaded: %s [%s]", brand_text, path.split("/")[-1])

                    # Close modal
                    close_btn = page.query_selector(".el-drawer__close-btn, .el-drawer__body .el-icon-close")
                    if close_btn:
                        close_btn.click()
                        time.sleep(0.5)
                    else:
                        page.keyboard.press("Escape")
                        time.sleep(0.5)

                except Exception as exc:
                    LOGGER.debug("Failed for %s: %s", brand_text, exc)
                    try:
                        page.keyboard.press("Escape")
                        time.sleep(0.5)
                    except:
                        pass

            LOGGER.info("Page %d: %d brands, %d images total", pg, len(brands_on_page), collected)

            # Next page
            if pg < max_pages:
                try:
                    next_btn = page.query_selector("button.btn-next:not([disabled])")
                    if not next_btn:
                        LOGGER.info("No more pages")
                        break
                    next_btn.click()
                    time.sleep(2)
                    page.wait_for_selector("table tbody tr td", timeout=10000)
                except Exception:
                    LOGGER.info("Navigation failed, stopping")
                    break

        browser.close()

    LOGGER.info("=== ipsebe: %d images from %d brands ===", collected, len(seen_brands))
    return collected


if __name__ == "__main__":
    total = collect_ipsebe_images(max_pages=10)

    from db.database import get_connection
    conn = get_connection(DB_PATH)
    count = conn.execute("SELECT COUNT(*) FROM trademark_images").fetchone()[0]
    LOGGER.info("trademark_images table: %d records", count)
    for row in conn.execute(
        "SELECT source, image_type, COUNT(*) FROM trademark_images GROUP BY source, image_type"
    ).fetchall():
        LOGGER.info("  %s / %s: %d", row[0], row[1], row[2])
    conn.close()
