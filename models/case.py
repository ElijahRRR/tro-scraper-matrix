from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from typing import Optional

from cleaning_engine import normalize_law_firm, normalize_plaintiff, normalize_text

_CASE_NUMBER_RE = re.compile(
    r"(?:\b\d{1,2}\s*:\s*)?(?P<year>\d{2,4})\s*[-_/ ]?\s*c\s*\.?\s*v\s*\.?\s*[-_/ ]?\s*(?P<sequence>\d{1,6})\b",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2}|\d{2})\b")


def _normalize_year(year_text: str) -> int:
    year = int(year_text)
    if len(year_text) == 2:
        return 2000 + year if year <= 69 else 1900 + year
    return year


def _extract_year(text: Optional[str]) -> Optional[int]:
    normalized = normalize_text(text)
    if not normalized:
        return None
    match = re.search(r"\b(19\d{2}|20\d{2})\b", normalized)
    if match:
        return int(match.group(1))
    match = _YEAR_RE.search(normalized)
    if not match:
        return None
    return _normalize_year(match.group(1))


def normalize_case_number(
    value: Optional[str],
    *,
    filing_date: Optional[str] = None,
    title: Optional[str] = None,
    serial_width: int = 5,
) -> str:
    raw = normalize_text(value) or ""
    title_text = normalize_text(title)

    for candidate in (raw, title_text):
        if not candidate:
            continue
        match = _CASE_NUMBER_RE.search(candidate)
        if match:
            year = _normalize_year(match.group("year"))
            sequence = int(match.group("sequence"))
            return f"{year}-cv-{sequence:0{serial_width}d}"

    if raw.isdigit():
        inferred_year = _extract_year(filing_date) or _extract_year(title_text)
        if inferred_year is not None:
            return f"{inferred_year}-cv-{int(raw):0{serial_width}d}"

    return raw


@dataclass
class TROCase:
    source: str  # site name e.g. "sellerdefense"
    case_number: str  # e.g. "2024-cv-12345"
    title: str
    url: str
    filing_date: Optional[str] = None
    court: Optional[str] = None
    plaintiff: Optional[str] = None
    brand: Optional[str] = None
    law_firm: Optional[str] = None
    state: Optional[str] = None
    case_type: Optional[str] = None  # Trademark / Copyright / Patent
    trademarks: list = field(default_factory=list)  # ["DUNDER MIFFLIN", "DUNDIE"]
    product_categories: list = field(default_factory=list)  # ["服装", "手机壳"]
    summary: Optional[str] = None
    extra: dict = field(default_factory=dict)

    def __post_init__(self):
        self.source = (self.source or "").strip().lower()
        self.case_number = normalize_case_number(
            self.case_number,
            filing_date=self.filing_date,
            title=self.title,
        )
        self.title = normalize_text(self.title) or self.case_number or "Untitled TRO Case"
        self.url = normalize_text(self.url) or ""
        self.filing_date = normalize_text(self.filing_date)
        self.court = normalize_text(self.court)
        self.plaintiff = normalize_plaintiff(self.plaintiff)
        self.brand = normalize_text(self.brand)
        self.law_firm = normalize_law_firm(self.law_firm)
        self.state = normalize_text(self.state)
        self.case_type = normalize_text(self.case_type)
        self.trademarks = list(self.trademarks or [])
        self.product_categories = list(self.product_categories or [])
        self.summary = normalize_text(self.summary)
        self.extra = dict(self.extra or {})

    def to_dict(self) -> dict:
        d = asdict(self)
        return d
