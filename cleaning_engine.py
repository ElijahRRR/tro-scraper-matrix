from __future__ import annotations

import re
from typing import Optional

_TEXT_TRANSLATIONS = str.maketrans({
    "（": "(",
    "）": ")",
    "【": "[",
    "】": "]",
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
    "，": ",",
    "。": ".",
    "：": ":",
    "；": ";",
    "＆": "&",
    "－": "-",
    "—": "-",
    "–": "-",
    "\u00a0": " ",
})

_WHITESPACE_RE = re.compile(r"\s+")
_ENTITY_KEY_RE = re.compile(r"[^a-z0-9\u4e00-\u9fff]+")

_LAW_FIRM_ALIASES = {
    "gbc": "GBC",
    "greerburnscrain": "GBC",
    "hsp": "HSP",
    "hughessocolpiers": "HSP",
    "hughessocolpiersresnickdym": "HSP",
    "hughessocolpiersresnickdymltd": "HSP",
    "smg": "SMG",
    "stephenmgaffigan": "SMG",
    "stephenmgaffiganpa": "SMG",
    "stpehenmgaffiganpa": "SMG",
    "keith": "Keith",
    "keithferenceassociatesllc": "Keith",
    "tme": "TME",
    "tmelawpc": "TME",
    "bayramoglulaw": "Bayramoglu Law Offices",
    "bayramoglulawofficesllc": "Bayramoglu Law Offices",
    "concordsage": "Concord & Sage",
    "sullivancarterllp": "Sullivan & Carter",
    "whitewood": "Whitewood Law",
    "whitewoodlaw": "Whitewood Law",
    "whitewoodlawpllc": "Whitewood Law",
    "yklaw": "YK Law",
    "yklawllp": "YK Law",
    "youngzeal": "YoungZeal",
    "youngzealllp": "YoungZeal",
    "sriplaw": "SRIPLAW",
    "sriplawpa": "SRIPLAW",
    "yunting": "Yunting Law",
    "yuntinglaw": "Yunting Law",
    "yuntinglawfirm": "Yunting Law",
    "云亭": "Yunting Law",
    "云亭律所": "Yunting Law",
}

_PLAINTIFF_ALIASES = {
    "nbcuniversalmediallc": "NBCUniversal Media, LLC",
    "casiocomputercoltd": "Casio Computer Co., Ltd.",
}


def normalize_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    text = str(value).translate(_TEXT_TRANSLATIONS).strip()
    text = _WHITESPACE_RE.sub(" ", text)
    return text or None


def _entity_key(value: str) -> str:
    return _ENTITY_KEY_RE.sub("", value.casefold())


def normalize_law_firm(value: Optional[str]) -> Optional[str]:
    text = normalize_text(value)
    if not text:
        return None

    normalized = text.replace("律所", "").strip() or text
    key = _entity_key(normalized)
    return _LAW_FIRM_ALIASES.get(key, normalized)


def normalize_plaintiff(value: Optional[str]) -> Optional[str]:
    text = normalize_text(value)
    if not text:
        return None
    key = _entity_key(text)
    return _PLAINTIFF_ALIASES.get(key, text)


# --- Brand cleaning (local rules, NO LLM) ---

_CORPORATE_SUFFIXES_RE = re.compile(
    r",?\s*\b(LLC|Inc\.?|Corp\.?|Co\.?\s*,?\s*Ltd\.?|Limited|L\.?P\.?|GmbH|S\.A\.|PLC|PLLC|LLP)\b\.?\s*$",
    re.IGNORECASE,
)

_LAWSUIT_JUNK_RE = re.compile(
    r"\s*(V\.?\s+the\s+Partnerships.*|V\.?\s+Does?\s+\d.*|"
    r"Identified\s+On\s+Schedule\s+A.*|"
    r"et\s+al\.?|v\.\s+.*|V\.\s+The\s+.*)\s*$",
    re.IGNORECASE,
)

_CHINESE_SUFFIX_RE = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9&\s\.\-\']+?)\s*[\u4e00-\u9fff].*$"
)
_CHINESE_PREFIX_RE = re.compile(
    r"^[\u4e00-\u9fff\s《》\u3000]+\s*([A-Za-z][A-Za-z0-9&\s\.\-\']+)$"
)

_BRAND_ALIASES = {
    "nbcuniversalmediallc": "NBCUniversal",
    "casiocomputercoltd": "Casio",
    "casio": "Casio",
    "hyundaimotorcompany": "Hyundai",
    "hyundai": "Hyundai",
    "robertboschgmbh": "BOSCH",
    "robertboschllc": "BOSCH",
    "bosch": "BOSCH",
    "fearofgodllc": "Fear of God",
    "fearofgod": "Fear of God",
    "kellytoysholdingsllc": "Squishmallows",
    "nike": "Nike",
    "nikeinc": "Nike",
    "adidas": "Adidas",
    "adidasag": "Adidas",
    "louisvuitton": "Louis Vuitton",
    "chanel": "Chanel",
    "chanelinc": "Chanel",
    "gucci": "Gucci",
    "gucciamericainc": "Gucci",
    "stussy": "Stussy",
    "stussyinc": "Stussy",
    "harleydavidson": "Harley-Davidson",
    "harleydavidsonmotorcompany": "Harley-Davidson",
    "cartier": "Cartier",
    "rayban": "Ray-Ban",
    "ugg": "UGG",
    "deckersoutdoorcorporation": "UGG",
    "skechers": "Skechers",
    "skechersusainc": "Skechers",
    "stanley": "Stanley",
    "yeti": "YETI",
    "crocs": "Crocs",
    "crocsinc": "Crocs",
}


def normalize_brand(value: Optional[str]) -> Optional[str]:
    """Clean brand name using local rules (no LLM)."""
    text = normalize_text(value)
    if not text:
        return None

    # Try alias first (exact match on cleaned key)
    key = _entity_key(text)
    if key in _BRAND_ALIASES:
        return _BRAND_ALIASES[key]

    cleaned = text

    # Remove lawsuit junk from end
    cleaned = _LAWSUIT_JUNK_RE.sub("", cleaned).strip()

    # Remove corporate suffixes
    cleaned = _CORPORATE_SUFFIXES_RE.sub("", cleaned).strip()

    # If brand has "English BrandName 中文描述", keep only English part
    m = _CHINESE_SUFFIX_RE.match(cleaned)
    if m:
        english_part = m.group(1).strip()
        if len(english_part) >= 2:
            cleaned = english_part
    else:
        # If brand has "中文描述 English BrandName", keep only English part
        m2 = _CHINESE_PREFIX_RE.match(cleaned)
        if m2:
            english_part = m2.group(1).strip()
            if len(english_part) >= 2:
                cleaned = english_part

    # Final trim
    cleaned = cleaned.strip(" ,.-")
    return cleaned or text


# --- Court / State normalization ---

_COURT_TO_STATE = {
    "ilnd": "IL", "illinois northern": "IL", "伊利诺伊州北区": "IL",
    "伊利诺伊州北区法院": "IL", "northern district of illinois": "IL",
    "flsd": "FL", "florida southern": "FL", "佛罗里达州南区": "FL",
    "佛罗里达州南区法院": "FL", "southern district of florida": "FL",
    "nysd": "NY", "new york southern": "NY", "纽约州南区": "NY",
    "纽约南区法院": "NY", "southern district of new york": "NY",
    "cacd": "CA", "california central": "CA", "加州中区": "CA",
    "central district of california": "CA",
    "txnd": "TX", "texas northern": "TX", "德州北区": "TX",
    "northern district of texas": "TX",
    "njd": "NJ", "new jersey": "NJ", "新泽西": "NJ",
    "district of new jersey": "NJ",
    "vaed": "VA", "virginia eastern": "VA", "弗吉尼亚东区": "VA",
    "eastern district of virginia": "VA",
    "paed": "PA", "pennsylvania eastern": "PA",
    "eastern district of pennsylvania": "PA",
}

_COURT_NAME_MAP = {
    "伊利诺伊州北区法院": "Northern District of Illinois",
    "佛罗里达州南区法院": "Southern District of Florida",
    "纽约南区法院": "Southern District of New York",
    "纽约州南区法院": "Southern District of New York",
    "加州中区法院": "Central District of California",
    "德州北区法院": "Northern District of Texas",
}


def normalize_court(value: Optional[str]) -> Optional[str]:
    text = normalize_text(value)
    if not text:
        return None
    return _COURT_NAME_MAP.get(text, text)


def normalize_state(value: Optional[str], court: Optional[str] = None) -> Optional[str]:
    """Extract state from explicit value or infer from court name."""
    text = normalize_text(value)
    if text and len(text) == 2 and text.isalpha():
        return text.upper()
    if text:
        key = text.casefold().strip()
        if key in _COURT_TO_STATE:
            return _COURT_TO_STATE[key]

    if court:
        court_lower = court.casefold().strip()
        for pattern, state in _COURT_TO_STATE.items():
            if pattern in court_lower:
                return state
    return text
