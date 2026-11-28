"""Generic extractor for reports laid out as a result table with a header row.

Used when no template recognizes a report. It finds a header row by its
vocabulary (Test / Result / Units / Reference Interval, Parameter /
Ergebnis / Einheit / Referenzbereich, ...), takes each column's position from
it, and reads every row below by which column its words fall in.

It assumes:

- one header row per page, repeated or not, with the name column first;
- left-aligned columns starting near their header label;
- one result per row (no names wrapped over several lines);
- panel headings as bold lines with no value.

Reports outside these assumptions need a template extractor. Results from
this extractor carry lower confidence than a template's.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from ..document import Document, Word
from ..normalize.units import canonical_unit
from ..schema import BBox
from .base import Extractor, NoResultsError, RawObservation, RawReport

# Header vocabulary: lowercase word -> (role, language). Only the first word
# of each column label needs to be listed; following words ("Interval",
# "RANGE") are absorbed into the same column.
HEADER_WORDS: dict[str, tuple[str, Optional[str]]] = {
    # name
    "test": ("name", "en"),
    "tests": ("name", "en"),
    "name": ("name", "en"),
    "analyte": ("name", "en"),
    "component": ("name", "en"),
    "description": ("name", "en"),
    "examination": ("name", "en"),
    "parameter": ("name", None),
    "untersuchung": ("name", "de"),
    "analyse": ("name", None),
    "examen": ("name", "fr"),
    "analysis": ("name", "en"),
    # result
    "result": ("result", "en"),
    "results": ("result", "en"),
    "value": ("result", "en"),
    "ergebnis": ("result", "de"),
    "wert": ("result", "de"),
    "résultat": ("result", "fr"),
    "resultat": ("result", "fr"),
    "résultats": ("result", "fr"),
    # unit
    "units": ("unit", "en"),
    "unit": ("unit", "en"),
    "einheit": ("unit", "de"),
    "einheiten": ("unit", "de"),
    "unité": ("unit", "fr"),
    "unités": ("unit", "fr"),
    # reference range
    "reference": ("ref", "en"),
    "ref": ("ref", "en"),
    "range": ("ref", "en"),
    "normal": ("ref", "en"),
    "interval": ("ref", "en"),
    "referenzbereich": ("ref", "de"),
    "normbereich": ("ref", "de"),
    "referenzwert": ("ref", "de"),
    "référence": ("ref", "fr"),
    "valeurs": ("ref", "fr"),
    # flag
    "flag": ("flag", "en"),
    "flags": ("flag", "en"),
    "alert": ("flag", "en"),
    "abnormal": ("flag", "en"),
    "kennzeichen": ("flag", "de"),
    "status": ("status", None),
}
REQUIRED_ROLES = {"name", "result"}

FLAG_WORDS = {
    "H",
    "L",
    "HH",
    "LL",
    "HI",
    "LO",
    "HIGH",
    "LOW",
    "A",
    "ABN",
    "ABNORMAL",
    "*",
    "+",
    "-",
    "++",
    "--",
}
VALUE_RE = re.compile(r"^(?:<=|>=|<|>|≤|≥)?-?\d[\d.,]*$")
COMPARATOR_RE = re.compile(r"^(?:<=|>=|<|>|≤|≥)$")
RANGE_PART_RE = re.compile(
    r"^(?:<=|>=|<|>|≤|≥|=)?-?\d[\d.,]*(?:-\d[\d.,]*)?$|^(?:-|–|to|bis|à)$|^[MF]:$", re.I
)

DATE_PATTERNS = (
    (re.compile(r"\b\d{1,2}\.\d{1,2}\.\d{4}\b"), "dot"),
    (re.compile(r"\b\d{4}-\d{2}-\d{2}\b"), "iso"),
    (re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b"), "slash"),
    (re.compile(r"\b[A-Z][a-z]{2}/\d{2}/\d{4}\b"), "mon"),
    (re.compile(r"\b\d{1,2}[- ][A-Z][a-z]{2}[- ]\d{4}\b"), "dmon"),
)
META_LABELS = {
    "collected_on": r"date collected|collection date|collected|specimen collected|sample collected|"
    r"sample taken|date taken|taken|abnahme|entnahme|prélevé le|date de prélèvement",
    "requested_on": r"date received|sample received|specimen received|received|requested|ordered|"
    r"eingang|auftragsdatum|reçu le",
    "reported_on": r"date reported|reported|report date|authorised|authorized|date authorised|"
    r"verified|validated|befund vom|befunddatum|ausgang|édité le|rapporté le",
}
PHYSICIAN_RE = re.compile(
    r"(?:ordering physician|ordering provider|physician|doctor|einsender|médecin prescripteur)\s*:\s*(.+)",
    re.I,
)


@dataclass
class Line:
    words: list[Word]
    page: int
    top: float

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def bold(self) -> bool:
        return all(w.bold for w in self.words)

    @property
    def size(self) -> float:
        return max(w.size for w in self.words)


@dataclass
class Header:
    columns: list[tuple[str, float]]  # (role, x0), left to right
    language: Optional[str]
    page: int
    top: float
    words: frozenset[str] = field(default_factory=frozenset)

    def role_of(self, w: Word, tolerance: float = 6.0) -> Optional[str]:
        role = None
        for r, x in self.columns:
            if w.x0 + tolerance >= x:
                role = r
        return role or self.columns[0][0]


def _lines(doc: Document) -> list[Line]:
    """Words clustered into lines by vertical position. Words of different
    sizes on one visual line have slightly different tops, so this groups by
    proximity rather than exact position."""
    out: list[Line] = []
    for page in doc.pages:
        current: list[Word] = []
        for w in sorted(page.words, key=lambda w: (w.top, w.x0)):
            if current and abs(w.top - current[0].top) > 2.5:
                out.append(Line(sorted(current, key=lambda w: w.x0), page.index, current[0].top))
                current = []
            current.append(w)
        if current:
            out.append(Line(sorted(current, key=lambda w: w.x0), page.index, current[0].top))
    return out


def _cells(line: Line) -> list[str]:
    """Phrases in a line, split where the horizontal gap is wider than a space."""
    cells: list[list[Word]] = []
    for w in line.words:
        if cells and w.x0 - cells[-1][-1].x1 < 0.6 * (w.size or 9):
            cells[-1].append(w)
        else:
            cells.append([w])
    return [" ".join(w.text for w in c) for c in cells]


def _normalize_word(text: str) -> str:
    return text.strip("()[]:.,").lower()


def _header(line: Line) -> Optional[Header]:
    columns: list[tuple[str, float]] = []
    languages: list[str] = []
    for w in line.words:
        entry = HEADER_WORDS.get(_normalize_word(w.text))
        if entry and (not columns or columns[-1][0] != entry[0]):
            # A unit word inside a reference label ("REF RANGE (UNITS)") is
            # part of that column, not a column of its own.
            if entry[0] == "unit" and columns and columns[-1][0] == "ref" and w.text.startswith("("):
                continue
            columns.append((entry[0], w.x0))
            if entry[1]:
                languages.append(entry[1])
        elif not entry and not columns:
            return None  # a header row starts with a header word
    roles = [r for r, _ in columns]
    if not REQUIRED_ROLES <= set(roles) or len(set(roles)) < 3 or roles[0] != "name":
        return None
    language = max(set(languages), key=languages.count) if languages else None
    return Header(
        columns=columns,
        language=language,
        page=line.page,
        top=line.top,
        words=frozenset(_normalize_word(w.text) for w in line.words),
    )


def _is_header_repeat(line: Line, header: Header) -> bool:
    """A line made only of header words: the header repeated on a later page,
    or one line of a header that spans several lines."""
    words = {_normalize_word(w.text) for w in line.words}
    return bool(words) and words <= header.words


def _header_only(line: Line) -> bool:
    return all(_normalize_word(w.text) in HEADER_WORDS for w in line.words)


def _find_header(lines: list[Line]) -> Optional[Header]:
    """The first header row. Header labels are sometimes split over two or
    three lines ("REF RANGE" above "(UNITS)", with NAME and RESULT centred
    between), so neighbouring lines made only of header words are merged in."""
    for i, line in enumerate(lines):
        if not any(_normalize_word(w.text) in HEADER_WORDS for w in line.words):
            continue
        group = [line]
        for j in (i - 1, i + 1, i + 2):
            if 0 <= j < len(lines) and j != i:
                other = lines[j]
                if other.page == line.page and abs(other.top - line.top) <= 16 and _header_only(other):
                    group.append(other)
        merged = Line(
            sorted((w for ln in group for w in ln.words), key=lambda w: w.x0),
            line.page,
            max(ln.top for ln in group),
        )
        header = _header(merged)
        if header:
            return header
    return None


def _split_result(tokens: list[str]) -> tuple[Optional[str], Optional[str]]:
    """(value, flag) from the result column: '226 +' -> ('226', '+'),
    '< 0.5' -> ('<0.5', None). None if the column holds no value."""
    if not tokens:
        return None, None
    toks = list(tokens)
    if len(toks) >= 2 and COMPARATOR_RE.match(toks[0]) and VALUE_RE.match(toks[1]):
        toks = [toks[0] + toks[1], *toks[2:]]
    if VALUE_RE.match(toks[0]):
        rest = toks[1:]
        if all(t.upper() in FLAG_WORDS for t in rest):
            return toks[0], " ".join(rest) or None
        return None, None  # a number followed by words is prose, not a result
    return None, None


def _split_ref(tokens: list[str]) -> tuple[Optional[str], Optional[str]]:
    """(range text, unit) from a combined 'range and units' column."""
    rng = [t for t in tokens if RANGE_PART_RE.match(t)]
    units: list[str] = []
    for t in tokens:
        if RANGE_PART_RE.match(t):
            continue
        # Some labs print a unit twice, in two notations ("x10E9/L 10*9/L").
        if any(canonical_unit(t) == canonical_unit(u) for u in units):
            continue
        units.append(t)
    return (" ".join(rng) or None), (" ".join(units) or None)


def _bbox(words: list[Word]) -> Optional[BBox]:
    if not words:
        return None
    return BBox(
        x0=min(w.x0 for w in words),
        top=min(w.top for w in words),
        x1=max(w.x1 for w in words),
        bottom=max(w.bottom for w in words),
    )


def _date_formats(dates: list[tuple[str, str]], locale: Optional[str]) -> list[str]:
    """strptime formats for the dates found. Numeric day/month order is
    decided from the dates themselves when one component exceeds 12, and
    otherwise from the locale (US: month first; elsewhere: day first)."""
    kinds = {k for _, k in dates}
    formats = []
    if "dot" in kinds:
        formats.append("%d.%m.%Y")
    if "slash" in kinds:
        parts = [tuple(int(p) for p in d.split("/")[:2]) for d, k in dates if k == "slash"]
        if any(a > 12 for a, _ in parts):
            month_first = False
        elif any(b > 12 for _, b in parts):
            month_first = True
        else:
            month_first = locale == "en-US"
        formats.append("%m/%d/%Y" if month_first else "%d/%m/%Y")
    formats += ["%Y-%m-%d", "%b/%d/%Y", "%d-%b-%Y", "%d %b %Y"]
    return formats


def _find_dates(text: str) -> list[tuple[str, str]]:
    found = []
    for pattern, kind in DATE_PATTERNS:
        found += [(m.group(0), kind) for m in pattern.finditer(text)]
    return found


class GenericTableExtractor(Extractor):
    id = "generic_table"
    description = "Any report with a recognizable result-table header (fallback when no template matches)"

    # Templates score up to 1.0; this stays below them so a matching template wins.
    MAX_SCORE = 0.7

    def _find_header(self, lines: list[Line]) -> Optional[Header]:
        return _find_header(lines)

    def detect(self, doc: Document) -> float:
        header = self._find_header(_lines(doc))
        if not header:
            return 0.0
        return min(self.MAX_SCORE, 0.5 + 0.05 * len(header.columns))

    def extract(self, doc: Document) -> RawReport:
        lines = _lines(doc)
        header = self._find_header(lines)
        if header is None:
            raise NoResultsError("no result table header found")
        roles = {r for r, _ in header.columns}

        report = RawReport(lab=None)
        before_table = [ln for ln in lines if (ln.page, ln.top) < (header.page, header.top)]
        self._read_meta(report, before_table, header)

        pending: Optional[RawObservation] = None
        last_line: Optional[Line] = None
        notes: list[str] = []
        panel: Optional[str] = None
        seen_header_on: set[int] = {header.page}
        decimal_comma_votes = 0

        def flush():
            nonlocal pending, notes
            if pending is not None:
                if notes:
                    pending.notes = " ".join(notes)
                report.observations.append(pending)
            pending, notes = None, []

        for line in lines:
            if (line.page, line.top) <= (header.page, header.top):
                continue
            if _is_header_repeat(line, header):
                seen_header_on.add(line.page)
                last_line = None
                continue
            # On later pages, anything above the repeated header is a page banner.
            if line.page != header.page and line.page not in seen_header_on:
                continue

            cols: dict[str, list[Word]] = {}
            for w in line.words:
                cols.setdefault(header.role_of(w), []).append(w)
            texts = {r: [w.text for w in ws] for r, ws in cols.items()}
            value, flag_in_result = _split_result(texts.get("result", []))

            if value is not None and texts.get("name"):
                flush()
                if "unit" in roles:
                    unit = " ".join(texts.get("unit", [])) or None
                    rng = " ".join(texts.get("ref", [])) or None
                else:
                    rng, unit = _split_ref(texts.get("ref", []))
                flag = " ".join(texts.get("flag", [])) or flag_in_result
                name = " ".join(texts["name"])
                if re.search(r"\d,\d", value):
                    decimal_comma_votes += 1
                elif re.search(r"\d\.\d", value):
                    decimal_comma_votes -= 1
                pending = RawObservation(
                    name=re.sub(r"\s+", " ", name).strip(),
                    raw_name=name,
                    value=value,
                    unit=unit,
                    reference_range=rng,
                    flag=flag,
                    panel=panel,
                    page=line.page,
                    bbox=_bbox(cols.get("result", [])),
                    confidence=0.85,
                )
                last_line = line
                continue

            if line.bold and set(cols) == {"name"}:
                flush()
                panel = line.text
                last_line = None
                continue

            # A comment belongs to the result directly above it; anything
            # further away (footers, disclaimers) is ignored.
            if pending is not None and last_line is not None and self._continues(last_line, line):
                notes.append(line.text)
                last_line = line
                continue

        flush()
        if not report.observations:
            raise NoResultsError("a result table header was found, but no result rows")

        report.locale = self._locale(header, report, decimal_comma_votes)
        dates = _find_dates(" ".join(ln.text for ln in before_table))
        report.date_formats = _date_formats(dates, report.locale)
        return report

    @staticmethod
    def _continues(prev: Line, line: Line) -> bool:
        return line.page == prev.page and 0 < line.top - prev.top <= 1.6 * prev.size

    @staticmethod
    def _locale(header: Header, report: RawReport, decimal_comma_votes: int) -> Optional[str]:
        units = {(o.unit or "").lower() for o in report.observations}
        if header.language == "de":
            return "de-DE"
        if header.language == "fr":
            return "fr-FR" if decimal_comma_votes >= 0 else "fr-CA"
        if decimal_comma_votes > 0:
            return None  # decimal commas but an English header: don't guess
        if {"mg/dl", "g/dl", "ng/dl"} & units:
            return "en-US"
        return "en"

    @staticmethod
    def _read_meta(report: RawReport, lines: list[Line], header: Header) -> None:
        page_lines = [ln for ln in lines if ln.page == header.page]
        if page_lines:
            biggest = max(page_lines, key=lambda ln: ln.size)
            report.lab = biggest.text
        for line in lines:
            for cell in _cells(line):
                for key, labels in META_LABELS.items():
                    m = re.match(rf"(?:{labels})\s*:?\s*(.*)$", cell, re.I)
                    if m and getattr(report, key) is None:
                        dates = _find_dates(m.group(1))
                        if dates:
                            setattr(report, key, dates[0][0])
                pm = PHYSICIAN_RE.match(cell)
                if pm and report.ordering_physician is None:
                    report.ordering_physician = pm.group(1).strip()
