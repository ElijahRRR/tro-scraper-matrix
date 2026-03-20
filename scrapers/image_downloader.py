"""Image download infrastructure for trademark logos, copyright works, and product examples."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Optional

import httpx

from config import IMAGES_DIR, PROXY_URL, DEFAULT_HEADERS, REQUEST_TIMEOUT
from db.database import upsert_image

LOGGER = logging.getLogger(__name__)


def _ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)


def _url_hash(url: str) -> str:
    return hashlib.md5(url.encode()).hexdigest()[:12]


def _guess_extension(url: str, content_type: str = "") -> str:
    url_lower = url.lower().split("?")[0]
    if url_lower.endswith(".png"):
        return ".png"
    if url_lower.endswith(".jpg") or url_lower.endswith(".jpeg"):
        return ".jpg"
    if url_lower.endswith(".gif"):
        return ".gif"
    if url_lower.endswith(".webp"):
        return ".webp"
    if "png" in content_type:
        return ".png"
    if "jpeg" in content_type or "jpg" in content_type:
        return ".jpg"
    return ".png"


def download_image(
    url: str,
    *,
    source: str,
    case_number: str = None,
    brand: str = None,
    image_type: str = "trademark_logo",
    registration_no: str = None,
    db_path=None,
) -> Optional[str]:
    """Download an image and save to local storage.

    Returns the local file path on success, None on failure.
    """
    if not url:
        return None

    # Build local path
    subdir = IMAGES_DIR / source
    if case_number:
        subdir = subdir / case_number.replace("/", "_")
    _ensure_dir(subdir)

    url_id = _url_hash(url)
    ext = _guess_extension(url)
    filename = f"{image_type}_{url_id}{ext}"
    local_path = subdir / filename

    # Skip if already downloaded
    if local_path.exists() and local_path.stat().st_size > 0:
        LOGGER.debug("Already downloaded: %s", local_path)
        _save_to_db(
            url=url, local_path=str(local_path), source=source,
            case_number=case_number, brand=brand, image_type=image_type,
            registration_no=registration_no, db_path=db_path,
        )
        return str(local_path)

    try:
        with httpx.Client(
            headers=DEFAULT_HEADERS,
            timeout=REQUEST_TIMEOUT,
            follow_redirects=True,
            proxy=PROXY_URL,
            verify=False,
        ) as client:
            resp = client.get(url)
            resp.raise_for_status()
            content = resp.content

        if len(content) < 100:
            LOGGER.warning("Image too small (%d bytes), skipping: %s", len(content), url)
            return None

        # Check content type for extension correction
        ct = resp.headers.get("content-type", "")
        actual_ext = _guess_extension(url, ct)
        if actual_ext != ext:
            filename = f"{image_type}_{url_id}{actual_ext}"
            local_path = subdir / filename

        local_path.write_bytes(content)
        LOGGER.info("Downloaded: %s -> %s (%d bytes)", url[:80], local_path, len(content))

    except Exception as exc:
        LOGGER.warning("Failed to download %s: %s", url[:80], exc)
        return None

    _save_to_db(
        url=url, local_path=str(local_path), source=source,
        case_number=case_number, brand=brand, image_type=image_type,
        registration_no=registration_no, db_path=db_path,
    )
    return str(local_path)


def _save_to_db(*, url, local_path, source, case_number, brand,
                image_type, registration_no, db_path):
    try:
        kwargs = dict(
            case_number=case_number, brand=brand, image_type=image_type,
            image_url=url, local_path=local_path, registration_no=registration_no,
            source=source,
        )
        if db_path:
            kwargs["db_path"] = db_path
        upsert_image(**kwargs)
    except Exception as exc:
        LOGGER.warning("Failed to save image record to DB: %s", exc)
