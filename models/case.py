from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from typing import Optional

from cleaning_engine import normalize_law_firm, normalize_plaintiff, normalize_text

# Date normalization: convert MM/DD/YYYY → YYYY-MM-DD
_DATE_MDY_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def normalize_date(value: Optional[str]) -> Optional[str]:
    """Normalize date string to YYYY-MM-DD format."""
    if not value:
        return value
    text = value.strip()
    m = _DATE_MDY_RE.match(text)
    if m:
        month, day, year = m.groups()
        return f"{year}-{int(month):02d}-{int(day):02d}"
    return text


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
    source: str  # site name e.g. "61tro"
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
    plaintiff_cn: Optional[str] = None  # Chinese name of plaintiff
    brand_title: Optional[str] = None  # Brand display title
    law_firm_abbr: Optional[str] = None  # Law firm abbreviation
    lawyer: Optional[str] = None  # Attorney name
    description: Optional[str] = None  # e.g. "Defendant"
    judge: Optional[str] = None
    cause: Optional[str] = None  # e.g. "Trademark Infringement"
    date_hit: Optional[str] = None  # Date case was flagged/hit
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
        self.filing_date = normalize_date(normalize_text(self.filing_date))
        self.court = normalize_text(self.court)
        self.plaintiff = normalize_plaintiff(self.plaintiff)
        self.brand = normalize_text(self.brand)
        self.law_firm = normalize_law_firm(self.law_firm)
        self.state = normalize_text(self.state)
        self.case_type = normalize_text(self.case_type)
        self.plaintiff_cn = normalize_text(self.plaintiff_cn)
        self.brand_title = normalize_text(self.brand_title)
        self.law_firm_abbr = normalize_text(self.law_firm_abbr)
        self.lawyer = normalize_text(self.lawyer)
        self.description = normalize_text(self.description)
        self.judge = normalize_text(self.judge)
        self.cause = normalize_text(self.cause)
        self.date_hit = normalize_text(self.date_hit)
        self.trademarks = list(self.trademarks or [])
        self.product_categories = list(self.product_categories or [])
        self.summary = normalize_text(self.summary)
        self.extra = dict(self.extra or {})

    def to_dict(self) -> dict:
        d = asdict(self)
        return d
