"""
Saibeiip scraper using Playwright browser automation.

Anti-scraping mechanism:
  - API at /api/tro/o-api/v1/troCase/pageList requires a `requestId` cookie
  - requestId is obtained by completing a Captcha4 (AliCaptcha) challenge
  - Rate limit: code 10011 "操作频繁" if requests are too fast; recovers after ~10s
  - requestId expires after 24h or on 401/10005 response

Strategy:
  1. Launch a real Chromium browser via Playwright
  2. Navigate to tro.saibeiip.com (first page is SSR, doesn't need requestId)
  3. Try API call — if returns 10005/401, trigger captcha via JS and wait for user
  4. Once requestId cookie is obtained, scrape all pages via browser fetch()
  5. On rate limit (10011), back off and retry
  6. On captcha expired (10005/401), re-trigger captcha
"""

import json
import logging
import time
from pathlib import Path

from models.case import TROCase, normalize_case_number
from db.database import init_db, upsert_case
from config import DB_PATH

LOGGER = logging.getLogger("scraper.saibeiip")

_NATURE_MAP = {
    "Trademark": "Trademark",
    "Copyright": "Copyright",
    "Patent": "Patent",
    "Copyrights": "Copyright",
    "Patents": "Patent",
    "Trademarks": "Trademark",
    "830": "Trademark",
    "840": "Copyright",
    "820": "Patent",
    "Trademark Infringement": "Trademark",
    "Copyright Infringement": "Copyright",
    "Patent Infringement": "Patent",
    "Trademark Infringement (Lanham Act)": "Trademark",
}

BASE_URL = "https://tro.saibeiip.com"
API_PATH = "/api/tro/o-api/v1/troCase/pageList"
PAGE_SIZE = 20
REQUEST_DELAY = 3.0


def _parse_items(items: list) -> list[TROCase]:
    cases = []
    for item in items:
        case_number_raw = item.get("caseNoFormat") or item.get("caseNo", "")
        nature = item.get("natureOfSuit") or ""
        case_type = _NATURE_MAP.get(nature, _NATURE_MAP.get(str(nature), None))
        # Fall back to cause field for case_type
        if not case_type:
            cause = (item.get("cause") or "").lower()
            if "trademark" in cause:
                case_type = "Trademark"
            elif "copyright" in cause:
                case_type = "Copyright"
            elif "patent" in cause:
                case_type = "Patent"

        keywords = item.get("processKeyWords") or []
        if isinstance(keywords, list):
            keywords = [k.get("name", k) if isinstance(k, dict) else str(k) for k in keywords]

        case_number = normalize_case_number(case_number_raw) if case_number_raw else case_number_raw

        # Normalize filing_date to YYYY-MM-DD
        filing_date = item.get("dateFiled") or ""
        if filing_date and "/" in filing_date:
            parts = filing_date.split("/")
            if len(parts) == 3 and len(parts[2]) == 4:
                filing_date = f"{parts[2]}-{parts[0].zfill(2)}-{parts[1].zfill(2)}"

        # Brand: API brand > brandTitle > plaintiffCn (what the website shows as "品牌")
        brand = item.get("brand") or item.get("brandTitle") or item.get("plaintiffCn")

        # Plaintiff: prefer plaintiff (English), fall back to plaintiffCn
        plaintiff = item.get("plaintiff") or item.get("plaintiffCn")

        # Court: direct from API
        court = item.get("court") or ""

        # Law firm: prefer abbreviation
        law_firm = item.get("lawFirmsAbbreviation") or item.get("lawFirms")

        # Lawyer name
        lawyer = item.get("lawyer") or ""

        cases.append(TROCase(
            source="saibeiip",
            case_number=case_number,
            title=item.get("caseName", ""),
            url=f"{BASE_URL}/caseList/{item.get('id', '')}",
            filing_date=filing_date,
            court=court,
            plaintiff=plaintiff,
            brand=brand,
            law_firm=law_firm,
            state=None,
            case_type=case_type,
            # v3 extended fields
            plaintiff_cn=item.get("plaintiffCn"),
            brand_title=item.get("brandTitle"),
            law_firm_abbr=item.get("lawFirmsAbbreviation"),
            lawyer=lawyer,
            description=item.get("description"),
            judge=item.get("judge"),
            cause=item.get("cause"),
            date_hit=item.get("dateHit"),
            summary=None,
            extra={
                "nature_of_suit": nature,
                "saibei_id": item.get("id"),
                "status": item.get("status"),
                "has_defendant": item.get("hashDefendant"),
                "has_complaint": item.get("hashComplaint"),
                "process_keywords": keywords,
                "plaintiff_names": item.get("plaintiffNames"),
                "is_mark": item.get("isMark"),
                "case_number_full": item.get("caseNo"),
            },
        ))
    return cases


def _fetch_page_via_browser(page, page_num: int) -> dict:
    """Call API via browser's fetch() to inherit cookies/session."""
    js = """
    (async () => {
        const resp = await fetch('%s?pageNum=%d&pageSize=%d&caseNo=&caseYear=');
        return await resp.json();
    })()
    """ % (API_PATH, page_num, PAGE_SIZE)
    return page.evaluate(js)


def _has_request_id(page) -> bool:
    """Check if the browser has a valid requestId cookie."""
    return page.evaluate("document.cookie.includes('requestId=')")


def _auto_solve_slider(page, max_attempts: int = 3) -> bool:
    """
    Automatically solve the AliCaptcha slider using in-browser Canvas
    image analysis + Playwright mouse drag.

    Returns True if solved successfully.
    """
    import random

    for attempt in range(1, max_attempts + 1):
        LOGGER.info("Auto-solving slider captcha (attempt %d/%d)...", attempt, max_attempts)

        # Wait for slider elements to appear
        try:
            page.wait_for_selector("#alicaptcha-1-bg_img, .alicaptcha-img-bg, img[id*='bg_img']",
                                   timeout=10000)
        except Exception:
            LOGGER.warning("Slider background image not found, captcha may not be slider type")
            return False

        time.sleep(1)  # Let images load fully

        # Use Canvas JS to analyze the gap position
        gap_info = page.evaluate("""
        (() => {
            // Find captcha images - AliCaptcha uses specific ID patterns
            const bgImg = document.querySelector('#alicaptcha-1-bg_img')
                       || document.querySelector('.alicaptcha-img-bg img')
                       || document.querySelector('img[id*="bg_img"]');
            const slideBtn = document.querySelector('#alicaptcha-1-slidebar')
                          || document.querySelector('.alicaptcha-slide-btn')
                          || document.querySelector('[class*="slide-btn"]')
                          || document.querySelector('[class*="slidebar"]');
            const slideTrack = document.querySelector('#alicaptcha-1-slide_indicator')
                            || document.querySelector('.alicaptcha-slide-track')
                            || document.querySelector('[class*="slide-track"]')
                            || document.querySelector('[class*="slide_indicator"]');

            if (!bgImg) return { error: 'no background image found' };
            if (!slideBtn) return { error: 'no slide button found' };

            // Get background image dimensions and position
            const bgRect = bgImg.getBoundingClientRect();
            const btnRect = slideBtn.getBoundingClientRect();
            const trackRect = slideTrack ? slideTrack.getBoundingClientRect() : btnRect.parentElement?.getBoundingClientRect();

            // Draw image to canvas for pixel analysis
            const canvas = document.createElement('canvas');
            canvas.width = bgImg.naturalWidth || bgImg.width;
            canvas.height = bgImg.naturalHeight || bgImg.height;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(bgImg, 0, 0, canvas.width, canvas.height);

            let imgData;
            try {
                imgData = ctx.getImageData(0, 0, canvas.width, canvas.height);
            } catch (e) {
                return { error: 'canvas tainted: ' + e.message };
            }

            // Find gap by looking for the rectangular notch in the image
            // The gap is typically a darker/lighter rectangular area
            const w = canvas.width, h = canvas.height;
            const data = imgData.data;

            // Sobel edge detection
            function getGray(x, y) {
                const i = (y * w + x) * 4;
                return data[i] * 0.299 + data[i+1] * 0.587 + data[i+2] * 0.114;
            }

            // Compute column-wise edge energy (high energy = likely gap boundary)
            const colEnergy = new Float64Array(w);
            for (let x = 1; x < w - 1; x++) {
                let energy = 0;
                for (let y = 1; y < h - 1; y++) {
                    const gx = -getGray(x-1,y-1) - 2*getGray(x-1,y) - getGray(x-1,y+1)
                              + getGray(x+1,y-1) + 2*getGray(x+1,y) + getGray(x+1,y+1);
                    const gy = -getGray(x-1,y-1) - 2*getGray(x,y-1) - getGray(x+1,y-1)
                              + getGray(x-1,y+1) + 2*getGray(x,y+1) + getGray(x+1,y+1);
                    energy += Math.sqrt(gx*gx + gy*gy);
                }
                colEnergy[x] = energy;
            }

            // Find the gap: look for a column with sudden high edge energy
            // Skip the left 20% (slider start area) and look for the first major spike
            const startX = Math.floor(w * 0.2);
            const endX = Math.floor(w * 0.85);
            let maxEnergy = 0, gapX = 0;

            // Use sliding window to find the region with highest average edge energy
            const windowSize = Math.floor(w * 0.08); // ~8% of width is typical gap width
            for (let x = startX; x < endX - windowSize; x++) {
                let windowEnergy = 0;
                for (let dx = 0; dx < windowSize; dx++) {
                    windowEnergy += colEnergy[x + dx];
                }
                if (windowEnergy > maxEnergy) {
                    maxEnergy = windowEnergy;
                    gapX = x;
                }
            }

            // Scale gap position from image coordinates to screen coordinates
            const scaleX = bgRect.width / canvas.width;
            const screenGapX = gapX * scaleX;

            // Calculate drag distance: from button center to gap position
            const trackLeft = trackRect ? trackRect.left : btnRect.parentElement?.getBoundingClientRect()?.left || btnRect.left;
            const dragDistance = screenGapX - (btnRect.left - trackLeft) - btnRect.width / 2;

            return {
                gapX: gapX,
                screenGapX: screenGapX,
                dragDistance: Math.round(dragDistance),
                btnX: Math.round(btnRect.left + btnRect.width / 2),
                btnY: Math.round(btnRect.top + btnRect.height / 2),
                bgWidth: bgRect.width,
                imgWidth: canvas.width,
                scaleX: scaleX,
            };
        })()
        """)

        if isinstance(gap_info, dict) and gap_info.get("error"):
            LOGGER.warning("Gap detection failed: %s", gap_info["error"])
            time.sleep(2)
            continue

        if not isinstance(gap_info, dict) or not gap_info.get("dragDistance"):
            LOGGER.warning("Could not detect gap position: %s", gap_info)
            time.sleep(2)
            continue

        distance = gap_info["dragDistance"]
        btn_x = gap_info["btnX"]
        btn_y = gap_info["btnY"]
        LOGGER.info("Gap detected: gapX=%d, dragDistance=%dpx, button=(%d,%d)",
                     gap_info.get("gapX", 0), distance, btn_x, btn_y)

        # Execute human-like drag using Playwright
        # Bezier curve with acceleration and jitter
        page.mouse.move(btn_x, btn_y)
        time.sleep(0.1 + random.uniform(0, 0.2))
        page.mouse.down()
        time.sleep(0.05)

        # Generate trajectory points with acceleration curve
        steps = random.randint(20, 35)
        overshoot = random.randint(3, 8)
        for i in range(steps):
            t = (i + 1) / steps
            # Ease-in-out curve
            if t < 0.5:
                progress = 2 * t * t
            else:
                progress = 1 - (-2 * t + 2) ** 2 / 2
            # Overshoot at the end, then correct
            if i == steps - 1:
                dx = distance
            elif i >= steps - 3:
                dx = distance + overshoot * (1 - (i - (steps - 3)) / 3)
            else:
                dx = distance * progress
            jitter_y = random.uniform(-1, 1)
            page.mouse.move(btn_x + dx, btn_y + jitter_y)
            time.sleep(random.uniform(0.008, 0.025))

        time.sleep(0.05 + random.uniform(0, 0.1))
        page.mouse.up()

        LOGGER.info("Drag completed, waiting for verification...")
        time.sleep(3)

        # Check if requestId was obtained
        if _has_request_id(page):
            LOGGER.info("Captcha solved automatically!")
            return True

        LOGGER.warning("Captcha not solved on attempt %d, retrying...", attempt)
        time.sleep(2)

    return False


def _trigger_and_wait_captcha(page, timeout_seconds: int = 300) -> bool:
    """
    Trigger AliCaptcha and attempt to solve it automatically.
    Falls back to waiting for manual user completion if auto-solve fails.
    """
    LOGGER.info("Triggering AliCaptcha verification...")

    # Trigger captcha via JS
    page.evaluate("""
    (async () => {
        if (window.initAlicom4) {
            window._captchaResult = null;
            window._captchaError = null;
            window.initAlicom4(
                { captchaId: 'c03cc98a45b1f17bd019bb5fdd20d3fc', product: 'bind' },
                (captchaObj) => {
                    captchaObj.onNextReady(() => {
                        captchaObj.showCaptcha();
                    }).onSuccess(() => {
                        const validate = captchaObj.getValidate();
                        if (validate) {
                            window._captchaResult = validate;
                            fetch('/api/system/o-api/v1/requestId', {
                                method: 'POST',
                                headers: { 'Content-Type': 'application/json' },
                                body: JSON.stringify({
                                    captchaId: validate.captcha_id,
                                    lotNumber: validate.lot_number,
                                    passToken: validate.pass_token,
                                    genTime: validate.gen_time,
                                    captchaOutput: validate.captcha_output,
                                    captchaType: 'troCase'
                                })
                            })
                            .then(r => r.json())
                            .then(data => {
                                const rid = data.data || data;
                                if (rid && typeof rid === 'string') {
                                    const expires = new Date(Date.now() + 86400000).toUTCString();
                                    document.cookie = 'requestId=' + rid + '; expires=' + expires + '; path=/';
                                    window._captchaResult = { requestId: rid };
                                }
                            })
                            .catch(e => { window._captchaError = e.message; });
                        }
                    }).onError((e) => {
                        window._captchaError = 'Captcha verification failed';
                    });
                }
            );
        }
    })()
    """)

    time.sleep(2)  # Let captcha render

    # Try auto-solve first
    if _auto_solve_slider(page):
        return True

    # Fallback: wait for manual completion
    LOGGER.info("=" * 60)
    LOGGER.info("AUTO-SOLVE FAILED — Please complete captcha manually in browser")
    LOGGER.info("=" * 60)

    start = time.time()
    while time.time() - start < timeout_seconds:
        if _has_request_id(page):
            LOGGER.info("requestId cookie obtained!")
            return True

        result = page.evaluate("window._captchaResult")
        if result and isinstance(result, dict) and result.get("requestId"):
            LOGGER.info("Captcha completed, requestId obtained")
            return True

        error = page.evaluate("window._captchaError")
        if error:
            LOGGER.warning("Captcha error: %s, retrying...", error)
            page.evaluate("window._captchaError = null")
            time.sleep(3)
            return _trigger_and_wait_captcha(page, timeout_seconds=timeout_seconds - int(time.time() - start))

        time.sleep(2)

    LOGGER.error("Captcha timeout after %ds", timeout_seconds)
    return False


def _ensure_request_id(page) -> bool:
    """
    Ensure we have a valid requestId. Try API first; if it fails, trigger captcha.
    """
    # Quick check: do we already have a cookie?
    if _has_request_id(page):
        # Validate it
        result = _fetch_page_via_browser(page, 1)
        if result.get("code") == 0:
            LOGGER.info("Existing requestId is valid")
            return True
        LOGGER.warning("Existing requestId expired (code=%s), need re-verification", result.get("code"))

    # Try an API call to see what happens
    result = _fetch_page_via_browser(page, 1)
    if result.get("code") == 0:
        LOGGER.info("API works without requestId (session may have it)")
        return True

    # Need captcha
    LOGGER.info("API returned code=%s, triggering captcha...", result.get("code"))
    return _trigger_and_wait_captcha(page)


def run(max_pages: int = 500, save: bool = True, db_path: Path = DB_PATH,
        headless: bool = False):
    """
    Main entry point. Launches Playwright browser and scrapes saibeiip.

    Args:
        max_pages: Maximum pages to scrape (473 pages = ~9460 cases)
        save: Whether to persist to database
        headless: If False (default), shows browser for captcha interaction
        db_path: Database file path
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        LOGGER.error("playwright required: pip install playwright && playwright install chromium")
        return []

    if save:
        init_db(db_path)

    all_cases = []
    consecutive_empty = 0
    consecutive_failures = 0
    rate_limit_count = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--window-size=1280,900"],
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            locale="zh-CN",
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()

        # Step 1: Navigate to site
        LOGGER.info("Navigating to %s ...", BASE_URL)
        page.goto(BASE_URL, wait_until="networkidle", timeout=30000)
        time.sleep(2)

        # Step 2: Ensure requestId
        if not _ensure_request_id(page):
            LOGGER.error("Failed to obtain requestId. Aborting.")
            browser.close()
            return []

        # Step 3: Scrape pages
        last_page_fingerprint = None

        for page_num in range(1, max_pages + 1):
            LOGGER.info("Scraping page %d / %d", page_num, max_pages)

            result = None
            for attempt in range(5):
                try:
                    result = _fetch_page_via_browser(page, page_num)
                except Exception as e:
                    LOGGER.warning("Fetch error page %d attempt %d: %s", page_num, attempt + 1, e)
                    time.sleep(5)
                    continue

                code = result.get("code", -1)

                if code == 0:
                    break

                if code == 10011:  # Rate limited
                    rate_limit_count += 1
                    wait = 10 * (attempt + 1)
                    LOGGER.warning("Rate limited on page %d, waiting %ds...", page_num, wait)
                    time.sleep(wait)
                    continue

                if code in (10005,) or (isinstance(result.get("status"), int) and result["status"] == 401):
                    LOGGER.warning("requestId expired on page %d, re-triggering captcha...", page_num)
                    if _trigger_and_wait_captcha(page):
                        continue
                    else:
                        LOGGER.error("Re-verification failed. Stopping.")
                        browser.close()
                        return all_cases

                LOGGER.error("Unknown API error page %d: %s", page_num, result)
                result = None
                break

            if result is None or result.get("code") != 0:
                consecutive_failures += 1
                if consecutive_failures >= 5:
                    LOGGER.error("5 consecutive failures – aborting")
                    break
                continue

            consecutive_failures = 0

            items = (result.get("data") or {}).get("list") or []
            if not items:
                consecutive_empty += 1
                LOGGER.info("Empty page %d (streak: %d)", page_num, consecutive_empty)
                if consecutive_empty >= 3:
                    LOGGER.info("3 consecutive empty – stopping")
                    break
                continue

            consecutive_empty = 0

            # Duplicate detection
            current_fp = {item.get("caseNoFormat") or item.get("caseNo", "") for item in items}
            if current_fp and current_fp == last_page_fingerprint:
                LOGGER.info("Page %d identical to previous – stopping", page_num)
                break
            last_page_fingerprint = current_fp

            cases = _parse_items(items)
            for c in cases:
                if save and c.case_number:
                    try:
                        upsert_case(c, db_path=db_path)
                    except Exception:
                        LOGGER.error("Failed to persist %s", c.case_number, exc_info=True)
                        continue
                all_cases.append(c)

            total_pages = (result.get("data") or {}).get("pages", "?")
            LOGGER.info("Got %d cases from page %d (total: %d, pages: %s)",
                         len(cases), page_num, len(all_cases), total_pages)

            if page_num < max_pages:
                time.sleep(REQUEST_DELAY)

        LOGGER.info("Done. Total: %d cases, rate limited %d times", len(all_cases), rate_limit_count)
        browser.close()

    return all_cases


class SaibeiipScraper:
    """Wrapper class for compatibility with main.py's SCRAPERS dict."""
    name = "saibeiip"

    def __init__(self, **kwargs):
        self._db_path = kwargs.get("db_path", DB_PATH)
        init_db(self._db_path)
        self.logger = LOGGER

    def run(self, max_pages: int = 1, save: bool = True) -> list[TROCase]:
        return run(max_pages=max_pages, save=save, db_path=self._db_path, headless=False)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s [%(name)s] %(message)s",
    )
    cases = run(max_pages=5, save=False)
    print(f"\nTotal cases: {len(cases)}")
    for c in cases[:5]:
        print(f"  {c.filing_date} | {c.case_number} | {c.law_firm} | {c.brand} | {c.case_type}")
