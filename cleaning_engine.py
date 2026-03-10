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
