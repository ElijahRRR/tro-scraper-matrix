"""Centralized configuration for TRO Scraper Matrix."""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

# --- Paths ---
BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "tro_cases.db"
IMAGES_DIR = BASE_DIR / "images"

# --- Proxy (lthttp tunnel, per-request IP rotation) ---
# Set PROXY_URL in .env (see .env.example). Leave unset to disable proxy.
PROXY_URL = os.getenv("PROXY_URL", "")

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
