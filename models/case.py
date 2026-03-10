from dataclasses import dataclass, field, asdict
from typing import Optional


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
    summary: Optional[str] = None
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d
