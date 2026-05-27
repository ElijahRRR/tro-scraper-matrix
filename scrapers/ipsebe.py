"""ipsebe.com (贸易预警) scraper using the encrypted JSON API.

API: POST https://tro.ipsebe.com/api/TroSearch/queryTroSearchList
  Body: {"page": 1, "limit": 20}  (limit capped at 20 server-side)

The response `data` field is AES-CBC encrypted (base64-encoded):
  Key: 1234567890abddef
  IV:  absebe1234567890

Decrypted JSON: {"totalRow": N, "list": [{"columns": {...}}, ...]}

Each columns dict has: caseNo, plaintiff, law_firm_name, brand_name,
date_filed (epoch ms), suitTypeName, id, law_firm_id, brand_id.
"""

import base64
import json
import logging

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding as sym_padding

from scrapers.base import BaseScraper
from models.case import TROCase

LOGGER = logging.getLogger("scraper.ipsebe")

_AES_KEY = b"1234567890abddef"
_AES_IV = b"absebe1234567890"


def _decrypt(encrypted_b64: str) -> dict:
    """Decrypt AES-CBC base64-encoded API response."""
    cipher_bytes = base64.b64decode(encrypted_b64)
    cipher = Cipher(algorithms.AES(_AES_KEY), modes.CBC(_AES_IV))
    decryptor = cipher.decryptor()
    decrypted_padded = decryptor.update(cipher_bytes) + decryptor.finalize()
    unpadder = sym_padding.PKCS7(128).unpadder()
    decrypted = unpadder.update(decrypted_padded) + unpadder.finalize()
    return json.loads(decrypted)


def _epoch_ms_to_date(epoch_ms) -> str:
    """Convert epoch milliseconds to YYYY-MM-DD string."""
    if not epoch_ms:
        return ""
    try:
        from datetime import datetime, timezone
        dt = datetime.fromtimestamp(int(epoch_ms) / 1000, tz=timezone.utc)
        return dt.strftime("%Y-%m-%d")
    except (ValueError, TypeError, OSError):
        return ""


class IpsebeScraper(BaseScraper):
    name = "ipsebe"
    base_url = "https://tro.ipsebe.com"
    delay = 0.3

    API_URL = "https://tro.ipsebe.com/api/TroSearch/queryTroSearchList"
    PAGE_SIZE = 20  # server-side max

    def scrape_list(self, page: int = 1) -> list[TROCase]:
        resp = self.post_json(
            self.API_URL,
            json_data={"page": page, "limit": self.PAGE_SIZE},
        )

        if resp.get("code") != 0:
            self.logger.error("API error: code=%s", resp.get("code"))
            return []

        encrypted = resp.get("data", "")
        if not encrypted or not isinstance(encrypted, str):
            return []

        try:
            payload = _decrypt(encrypted)
        except Exception as exc:
            self.logger.error("Decrypt failed on page %d: %s", page, exc)
            return []

        if page == 1:
            total = payload.get("totalRow", 0)
            self.logger.info("API reports %d total cases", total)

        items = payload.get("list") or []
        cases = []
        for item in items:
            cols = item.get("columns") or item
            case_no = cols.get("caseNo") or ""
            if not case_no:
                continue

            filing_date = _epoch_ms_to_date(cols.get("date_filed"))

            cases.append(TROCase(
                source=self.name,
                case_number=case_no,
                title=case_no,
                url=f"{self.base_url}/#/troSearchDetail?id={cols.get('id', '')}",
                filing_date=filing_date,
                plaintiff=cols.get("plaintiff") or "",
                law_firm=cols.get("law_firm_name") or "",
                brand=cols.get("brand_name") or "",
                case_type=cols.get("suitTypeName") or "",
                extra={
                    "ipsebe_id": cols.get("id"),
                    "law_firm_id": cols.get("law_firm_id"),
                    "brand_id": cols.get("brand_id"),
                },
            ))
        return cases


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")
    with IpsebeScraper() as s:
        cases = s.run(max_pages=3, save=False)
        for c in cases[:5]:
            print(f"  {c.filing_date} | {c.case_number} | {c.law_firm} | {c.brand} | {c.case_type}")
