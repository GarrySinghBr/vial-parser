"""Parse printed values, reference ranges, flags and dates."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional

# Locales that write 1,5 for one and a half. Anything not listed uses a period.
_DECIMAL_COMMA_LANGS = {"de", "fr", "es", "it", "nl", "pt", "pl", "sv", "da", "nb", "fi", "cs", "tr", "ru"}


def uses_decimal_comma(locale: Optional[str]) -> bool:
    if not locale:
        return False
    if locale == "en-ZA":
        return True
    # French Canada uses a comma; English Canada a period.
    return locale.split("-")[0].lower() in _DECIMAL_COMMA_LANGS


def to_float(text: str, decimal_comma: bool = False) -> Optional[float]:
    t = text.strip().replace(" ", "")
    if decimal_comma:
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None


_NUM = r"-?\d+(?:[.,]\d+)?"
_VALUE_RE = re.compile(rf"^(<=|>=|≤|≥|<|>)?\s*({_NUM})\.?$")
_COMPARATORS = {"≤": "<=", "≥": ">="}


@dataclass
class ParsedValue:
    value: Optional[float]
    comparator: Optional[str]
    text: str


def parse_value(text: str, decimal_comma: bool = False) -> ParsedValue:
    """'>=120' -> (120.0, '>='); 'NEGATIVE' -> (None, None). A value with
    trailing words ('5.5 %') isn't treated as numeric: the extractor should
    have split those off, so it's left for review."""
    t = text.strip()
    m = _VALUE_RE.match(t)
    if not m:
        return ParsedValue(None, None, t)
    comparator = _COMPARATORS.get(m.group(1), m.group(1))
    return ParsedValue(to_float(m.group(2), decimal_comma), comparator, t)


@dataclass
class ParsedRange:
    low: Optional[float]
    high: Optional[float]
    sex_specific: bool = False


_SEX_RE = re.compile(r"\b(?:M|F|male|female)s?:", re.I)


def parse_range(text: Optional[str], decimal_comma: bool = False) -> ParsedRange:
    """Bounds from range text: '60 - 110', '>=60', '<46', 'M: 7.6 - 31.4'.
    When male and female ranges are both printed, the first one wins and the
    range is marked sex_specific so it gets reviewed."""
    if not text:
        return ParsedRange(None, None)
    sexes = {m.group(0)[0].upper() for m in _SEX_RE.finditer(text)}
    sex_specific = len(sexes) > 1
    t = text.replace("–", "-").replace("≤", "<=").replace("≥", ">=")
    m = re.search(rf"({_NUM})\s*(?:-|to)\s*({_NUM})", t)
    if m:
        return ParsedRange(
            to_float(m.group(1), decimal_comma), to_float(m.group(2), decimal_comma), sex_specific
        )
    low = high = None
    m_low = re.search(rf"(?:>=?|=)\s*({_NUM})", t)
    if m_low:
        low = to_float(m_low.group(1), decimal_comma)
    m_high = re.search(rf"<=?\s*({_NUM})", t)
    if m_high:
        high = to_float(m_high.group(1), decimal_comma)
    return ParsedRange(low, high, sex_specific)


_FLAGS = {
    "H": "H",
    "HI": "H",
    "HIGH": "H",
    "+": "H",
    "L": "L",
    "LO": "L",
    "LOW": "L",
    "-": "L",
    "HH": "HH",
    "H*": "HH",
    "CRIT H": "HH",
    "LL": "LL",
    "L*": "LL",
    "CRIT L": "LL",
    "A": "A",
    "ABN": "A",
    "ABNORMAL": "A",
    "*": "A",
}


def parse_flag(text: Optional[str]) -> tuple[Optional[str], bool]:
    """(canonical flag, recognized). An unrecognized non-empty flag returns
    (None, False) so it can be surfaced for review."""
    if not text or not text.strip():
        return None, True
    flag = _FLAGS.get(text.strip().upper())
    return flag, flag is not None


_FALLBACK_DATE_FORMATS = ("%Y-%m-%d", "%b/%d/%Y", "%d-%b-%Y", "%b %d, %Y", "%d %b %Y", "%Y/%m/%d")


def parse_date(text: Optional[str], formats: Optional[list[str]] = None) -> Optional[str]:
    """ISO date from printed text, trying the extractor's format hints first.
    Purely numeric day/month formats (03/04/2025) are deliberately not in the
    fallbacks, because they're ambiguous without knowing the lab's locale."""
    if not text:
        return None
    for fmt in [*(formats or []), *_FALLBACK_DATE_FORMATS]:
        try:
            return datetime.strptime(text.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


def is_iso_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
        return True
    except ValueError:
        return False
