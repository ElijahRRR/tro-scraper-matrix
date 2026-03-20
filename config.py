"""Centralized configuration for TRO Scraper Matrix."""

from pathlib import Path

# --- Paths ---
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "tro_cases.db"
IMAGES_DIR = BASE_DIR / "images"

# --- Proxy (lthttp tunnel, per-request IP rotation) ---
PROXY_URL = "http://yH9d1ep7SO:Xvh6zjb8Ym@tunnel.proxy.lthttp.com:9001"

# --- HTTP defaults ---
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/json,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
REQUEST_TIMEOUT = 30
MAX_RETRIES = 5
RETRY_BASE_DELAY = 3

# --- Scraper defaults ---
DEFAULT_PAGE_DELAY = 1.0  # seconds between page requests
DEFAULT_PAGE_SIZE = 20
