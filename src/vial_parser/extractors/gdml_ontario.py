"""Template extractor for GDML (Ontario, OHIP) lab reports.

Ported from MyHemogram's original parser. The report is a table:
NAME | RESULT | REF RANGE (UNITS) | ALERT | STATUS, split into panels (e.g.
CHEMISTRY, HEMATOLOGY), each with its own "Collected On" date, and
sub-grouped under bold labels (e.g. CREATININE, FERRITIN).

The table is rebuilt from word positions rather than raw text, because
interpretive comment paragraphs are interleaved with real result rows in the
same columns as the reference range, and long analyte names wrap across
lines with no reliable delimiter.

Nothing here hardcodes a list of analytes: new or removed tests in a future
report of this layout are picked up from column position and a few
structural heuristics. Interpretation (what the analyte is, numeric value,
range bounds, units) is left to the shared normalizer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import NamedTuple, Optional

from ..document import Document, Word
from ..schema import BBox
from .base import Extractor, NoResultsError, RawObservation, RawReport


@dataclass
class Columns:
    """Column boundaries (x0): a word left of `name_max` is in NAME, then
    RESULT, REF RANGE, ALERT, and anything past `alert_max` is STATUS.

    Defaults were calibrated from a sample report's header row;
    `_detect_columns` re-derives them from each PDF's own header so other
    margins or page widths still parse.
    """

    name_max: float = 160
    result_max: float = 355
    ref_max: float = 445
    alert_max: float = 485


def _detect_columns(header_words: dict[str, float]) -> Columns:
    """Boundaries from the x0 of the header labels, using the same offsets the
    hand-calibrated defaults had relative to them."""
    cols = Columns()
    if "RESULT" in header_words and "REF" in header_words:
        cols.name_max = header_words["RESULT"] - 4
        cols.result_max = header_words["REF"] - 15
        if "ALERT" in header_words:
            cols.ref_max = header_words["ALERT"] - 7
            if "STATUS" in header_words:
                cols.alert_max = header_words["STATUS"] - 8
            else:
                cols.alert_max = cols.ref_max + 40
    return cols


class Row(NamedTuple):
    words: list[Word]  # left to right
    page: int
    top: float
    size: float  # font size, used to judge "is this the next line of the same block"
    bold: bool  # every word bold: a group/section header, not an ordinary row
    first_on_page: bool = False
    last_on_page: bool = False


HEADER_LABELS = {"NAME", "RESULT", "REF", "RANGE", "(UNITS)", "ALERT", "STATUS"}
CHROME_PATTERNS = (
    re.compile(r"reviewed this file", re.I),  # reviewer sign-off at the end...
    re.compile(r"^[A-Z][a-z]{2} \d{1,2},? \d{4},? \d{1,2}:\d{2}\s*[AP]M$"),  # ...and its timestamp
)
CHROME_STARTS = (
    "ORDER PHYSICIAN",
    "REPORTED TO",
    "REQUESTED ON",
    "REPORTED ON",
    "ACCESSION NUMBER",
    "REPORTED BY",
    "LIST OF ABBREVIATIONS",
    "ABBREVIATION",
    "DEFINITION",
    "COMMENTS",
    "RE:",
    "PAGE",
)

NUMERIC_START_RE = re.compile(r"^(?:[<>]=?)?\s*-?\d")
DATE_RE = re.compile(r"[A-Za-z]{3}/\d{2}/\d{4}")

# Generic English function words, used only to decide whether a stray line is
# prose (an interpretive comment) rather than a reference range/unit fragment.
EXTRA_STOPWORDS = {
    "control",
    "optimal",
    "sub",
    "non",
    "diabetic",
    "inadequate",
    "is",
    "of",
    "to",
    "in",
    "on",
    "at",
    "by",
    "no",
    "an",
    "as",
    "be",
    "if",
    "are",
    "or",
    "and",
    "use",
    "was",
    "the",
    "for",
    "with",
    "not",
    "may",
    "see",
    "can",
    "has",
    "have",
    "this",
    "that",
    "than",
    "from",
    "when",
}

# Generic unit vocabulary, used only to recognise "this fragment is a range or
# unit, not prose". Anything containing / % * ^ is a unit on shape alone.
UNIT_WORDS = {
    "x",
    "fl",
    "pg",
    "ug",
    "mg",
    "g",
    "l",
    "dl",
    "ml",
    "hrs",
    "hr",
    "hours",
    "iu",
    "u",
    "mol",
    "min",
    "sec",
    "mm",
    "cm",
    "kg",
    "ng",
    "nmol",
    "umol",
    "mmol",
    "pmol",
    "meq",
    "mosm",
    "cells",
}
NUMBER_TOKEN_RE = re.compile(r"^[<>=]{0,2}-?\d[\d.,]*[.:]?$")
OPERATOR_TOKENS = {"-", "–", "=", "<", ">", "<=", ">=", "to"}
SEX_PREFIX_RE = re.compile(r"^(?:[MF]|male|female)s?:$", re.I)
FUSED_NUMBER_UNIT_RE = re.compile(r"^([<>=]{0,2}-?\d+\.?\d*)(x\d.*)$")  # "0.09x10E9/L"
UNIT_SHAPE_RE = re.compile(r"^[A-Za-z0-9µμ%*^./\-]{1,18}$")


def _row_text(row: Row) -> str:
    return " ".join(w.text for w in row.words)


def _is_wordy(token: str) -> bool:
    if not re.fullmatch(r"[A-Za-z]{2,}[.,:;]?", token):
        return False
    core = token.rstrip(".,:;")
    if core.lower() in EXTRA_STOPWORDS:
        return True
    # A short lowercase token is more likely a unit (pg, fl, ug) than a word.
    return core.islower() and len(core) >= 4


def _line_is_prose(tokens: list[str]) -> bool:
    return sum(1 for t in tokens if _is_wordy(t)) >= 2


def _join_name(parts: list[str]) -> str:
    """Join wrapped NAME-column fragments. A short (<=2 char) continuation is
    usually a hard mid-word wrap (TESTOSTERO/NE) and a fragment after a
    trailing hyphen continues the same word (NON-HDL- / CHOLESTEROL); a
    longer one is usually a separate word (HEMOGLOBIN/A1c)."""
    out = parts[0]
    for p in parts[1:]:
        out = out + p if (len(p) <= 2 or out.endswith("-")) else out + " " + p
    return out


def _dedupe_join(fragments: list[str]) -> str:
    """Join fragments, dropping one that repeats the previous (the PDF often
    prints a unit twice: inline and as a small badge)."""
    out: list[str] = []
    for frag in fragments:
        frag = frag.strip()
        if not frag:
            continue
        if out and out[-1].lower() == frag.lower():
            continue
        out.append(frag)
    return " ".join(out)


def clean_name(name: str) -> str:
    """Single spaces, no gap after a hyphen ("NON-HDL- CHOLESTEROL"), and a
    closing bracket if the PDF clipped one off ("(CALC")."""
    name = re.sub(r"\s+", " ", name).strip()
    name = re.sub(r"(?<=-) (?=[A-Za-z])", "", name)
    if name.count("(") > name.count(")"):
        name += ")" * (name.count("(") - name.count(")"))
    return name


def _name_from_raw(raw_name: str) -> str:
    # Some names carry an inline group prefix ("RBC INDICES: MCV").
    return clean_name(raw_name.split(":")[-1] if ":" in raw_name else raw_name)


def _clean_value(text: str) -> str:
    """This lab prints whole numbers with a trailing period ("67.", ">=120.")."""
    return re.sub(r"(?<=\d)\.$", "", text.strip())


# --- Reference range / unit fragments -------------------------------------


def _norm_unit(unit: str) -> str:
    # The lab prints each unit twice, human-style (x10E9/L) and UCUM-style
    # (10*9/L); collapse them to one spelling so they de-duplicate.
    return re.sub(r"10\*(\d+)", r"10E\1", unit)


def _is_unit_token(tok: str) -> bool:
    if not UNIT_SHAPE_RE.match(tok) or tok.endswith(":"):
        return False
    if re.fullmatch(r"[\d.,]+", tok):
        return False
    if any(c in tok for c in "/%*^"):
        return True
    return tok.lower() in UNIT_WORDS


def _tokenize_ref(tokens: list[str]) -> list[str]:
    """Split fused number+unit tokens ("0.09x10E9/L") and re-join a unit the
    PDF wrapped after a slash ("mL/min/" + "1.73m**2")."""
    out: list[str] = []
    for tok in " ".join(tokens).split():
        m = FUSED_NUMBER_UNIT_RE.match(tok)
        if m and _is_unit_token(m.group(2)):
            out.extend([m.group(1), m.group(2)])
        else:
            out.append(tok)
    joined: list[str] = []
    for tok in out:
        if joined and joined[-1].endswith("/") and _is_unit_token(tok):
            joined[-1] += tok
        else:
            joined.append(tok)
    return joined


def is_range_fragment(tokens: list[str]) -> bool:
    """True if every token is something a range/unit is made of (numbers,
    comparators, '-', 'M:'/'F:', unit-shaped words). Prose always contains
    at least one token that isn't."""
    toks = _tokenize_ref(tokens)
    if not toks:
        return False
    for tok in toks:
        if NUMBER_TOKEN_RE.match(tok) or tok.lower() in OPERATOR_TOKENS:
            continue
        if SEX_PREFIX_RE.match(tok) or _is_unit_token(tok):
            continue
        return False
    return True


def split_ref(tokens: list[str]) -> tuple[Optional[str], Optional[str]]:
    """(range_text, unit) from range-fragment tokens. The range text keeps
    comparators and sex prefixes ("M: >=1.00"); turning it into bounds is the
    normalizer's job."""
    toks = _tokenize_ref(tokens)
    body: list[str] = []
    units: dict[str, str] = {}  # de-duplicated key -> spelling; the later copy wins
    i = 0
    while i < len(toks):
        tok = toks[i]
        if tok.lower() == "x" and i + 1 < len(toks) and _is_unit_token(toks[i + 1]):
            tok = "x " + toks[i + 1]
            i += 1
        i += 1
        if tok.lower() in OPERATOR_TOKENS or NUMBER_TOKEN_RE.match(tok) or SEX_PREFIX_RE.match(tok):
            body.append(re.sub(r"(?<=\d)\.$", "", tok))
            continue
        unit = _norm_unit(tok)
        units[re.sub(r"\s", "", unit).lower()] = unit
    unit_list = list(units.values())
    return (" ".join(body) or None), (unit_list[0] if unit_list else None)


# --- Document -> rows ------------------------------------------------------


def _extract_rows(doc: Document) -> tuple[list[Row], Columns]:
    """One entry per visual row across all pages, with repeating page chrome
    (headers, footers, legend, boilerplate) stripped, plus the column layout
    read from the table header."""
    rows: list[Row] = []
    header_x: dict[str, float] = {}
    for page in doc.pages:
        page_rows: list[Row] = []
        for ws in page.lines():
            line_text = " ".join(w.text for w in ws)
            upper = line_text.upper()
            if upper.startswith("LIST OF ABBREVIATIONS"):
                # The abbreviation legend and sign-off run to the end of the doc.
                rows.extend(_mark_page_edges(page_rows))
                return rows, _detect_columns(header_x)
            if any(upper.startswith(c) for c in CHROME_STARTS):
                continue
            if any(p.search(line_text) for p in CHROME_PATTERNS):
                continue
            if {w.text for w in ws} <= HEADER_LABELS:
                for w in ws:
                    header_x.setdefault(w.text.upper(), w.x0)
                continue
            if re.match(r"^Page \d+ of \d+$", line_text.strip()):
                continue
            page_rows.append(
                Row(
                    words=ws,
                    page=page.index,
                    top=min(w.top for w in ws),
                    size=max(w.size for w in ws),
                    bold=all(w.bold for w in ws),
                )
            )
        rows.extend(_mark_page_edges(page_rows))
    return rows, _detect_columns(header_x)


def _mark_page_edges(page_rows: list[Row]) -> list[Row]:
    if page_rows:
        page_rows[0] = page_rows[0]._replace(first_on_page=True)
        page_rows[-1] = page_rows[-1]._replace(last_on_page=True)
    return page_rows


COLUMN_NAMES = ("name", "result", "ref", "alert", "status")


def _row_col_words(row: Row, layout: Columns) -> dict[str, list[Word]]:
    cols: dict[str, list[Word]] = {k: [] for k in COLUMN_NAMES}
    for w in row.words:
        if w.x0 < layout.name_max:
            cols["name"].append(w)
        elif w.x0 < layout.result_max:
            cols["result"].append(w)
        elif w.x0 < layout.ref_max:
            cols["ref"].append(w)
        elif w.x0 < layout.alert_max:
            cols["alert"].append(w)
        else:
            cols["status"].append(w)
    return cols


def _row_cols(row: Row, layout: Columns) -> dict[str, list[str]]:
    return {k: [w.text for w in ws] for k, ws in _row_col_words(row, layout).items()}


def _bbox(words: list[Word]) -> Optional[BBox]:
    if not words:
        return None
    return BBox(
        x0=min(w.x0 for w in words),
        top=min(w.top for w in words),
        x1=max(w.x1 for w in words),
        bottom=max(w.bottom for w in words),
    )


def _looks_like_result(name_tokens: list[str], result_tokens: list[str]) -> bool:
    """NAME + numeric RESULT, or a lone numeric token in the NAME slot (some
    rows render the value there when the name was a group header)."""
    name_txt = " ".join(name_tokens)
    result_txt = " ".join(result_tokens)
    if name_txt and NUMERIC_START_RE.match(result_txt.strip()):
        return True
    return not result_tokens and len(name_tokens) == 1 and bool(NUMERIC_START_RE.match(name_tokens[0]))


def _looks_like_categorical(cols: dict[str, list[str]]) -> bool:
    """A word-valued result ("NEGATIVE", "Not Detected"): an analyte-style
    NAME plus a short, non-prose RESULT. Deliberately narrow, since a false
    positive turns a comment line into a fake result."""
    name, result = cols["name"], cols["result"]
    if not name or not 1 <= len(result) <= 3:
        return False
    name_txt = " ".join(name)
    if not (name_txt == name_txt.upper() or len(name) == 1):
        return False
    if result[0][0].islower() or _line_is_prose(result) or _line_is_prose(name):
        return False
    return not cols["ref"] or is_range_fragment(cols["ref"])


def _panel_at(rows: list[Row], i: int, layout: Columns) -> Optional[str]:
    """Panel name if row i is a panel header: an all-caps label followed
    shortly by "Collected On <date>"."""

    def label_only(k: int) -> Optional[str]:
        cols = _row_cols(rows[k], layout)
        text = " ".join(cols["name"]).strip()
        return text if text and text.isupper() and not cols["result"] and not cols["ref"] else None

    name_txt = label_only(i)
    if not name_txt:
        return None
    for j in range(i + 1, min(i + 3, len(rows))):
        text = _row_text(rows[j])
        if "Collected" in text and "On" in text:
            return name_txt
        # Another all-caps label in between is the real panel header, and this
        # row is something else, such as the wrapped end of the previous
        # result's name ("BILIRUBIN" / "TOTAL") just above it.
        if label_only(j):
            return None
    return None


class GdmlOntarioExtractor(Extractor):
    id = "gdml_ontario"
    description = "GDML (Ontario) NAME | RESULT | REF RANGE | ALERT | STATUS reports"

    def detect(self, doc: Document) -> float:
        text = doc.text
        score = 0.0
        if re.search(r"\bREF\s+RANGE\b", text) and re.search(r"\bALERT\b", text):
            score += 0.5
        if "Collected On" in text:
            score += 0.3
        if "GDML" in text:
            score += 0.2
        return score

    def extract(self, doc: Document) -> RawReport:
        rows, layout = _extract_rows(doc)
        report = RawReport(date_formats=["%b/%d/%Y"], locale="en-CA", lab="GDML")

        current_panel: Optional[str] = None
        current_group: Optional[str] = None
        awaiting_group_value: Optional[str] = None
        just_set_group = False

        pending: Optional[RawObservation] = None
        ref_tokens: list[str] = []
        note_fragments: list[str] = []
        in_notes = False
        # Where the pending result's NAME column last had text: the next
        # name-only line is a wrap of that name only if it sits right below.
        name_pos: Optional[Row] = None
        # Name-only lines seen before their result row (some layouts put a
        # name's first line above the value, sometimes across a page break).
        prefix: list[Row] = []

        def near(prev: Row, row: Row) -> bool:
            """Is `row` the next line of the same table cell as `prev`?"""
            gap = 1.45 * (row.size or prev.size or 10.5)
            if row.page == prev.page:
                return 0 <= row.top - prev.top <= gap
            return row.page == prev.page + 1 and prev.last_on_page and row.first_on_page

        def flush_pending():
            nonlocal pending, ref_tokens, note_fragments, in_notes, name_pos
            if pending is not None:
                if ref_tokens:
                    pending.reference_range, pending.unit = split_ref(ref_tokens)
                if note_fragments:
                    pending.notes = _dedupe_join(note_fragments)
                report.observations.append(pending)
            pending = None
            ref_tokens = []
            note_fragments = []
            in_notes = False
            name_pos = None

        has_panels = any(_panel_at(rows, k, layout) for k in range(len(rows)))
        n = len(rows)
        i = 0
        while i < n:
            row = rows[i]
            col_words = _row_col_words(row, layout)
            cols = {k: [w.text for w in ws] for k, ws in col_words.items()}
            name_txt = " ".join(cols["name"])
            result_txt = " ".join(cols["result"])
            ref_txt = " ".join(cols["ref"])
            alert_txt = " ".join(cols["alert"])
            full_row_text = _row_text(row)

            # --- Panel header ---
            panel = _panel_at(rows, i, layout)
            if panel:
                flush_pending()
                prefix = []
                current_panel = panel
                current_group = None
                awaiting_group_value = None
                just_set_group = False
                report.panels.append(current_panel)
                for j in range(i + 1, min(i + 3, n)):
                    dm = DATE_RE.search(_row_text(rows[j]))
                    if dm:
                        if report.collected_on is None:
                            report.collected_on = dm.group(0)
                        break
                i += 1
                continue

            # --- Ordering physician: a short "X. Lastname" line outside the table ---
            if (
                re.match(r"^[A-Z]\.\s*[A-Za-z]+$", name_txt.strip())
                and not cols["result"]
                and not cols["ref"]
            ):
                if report.ordering_physician is None:
                    report.ordering_physician = name_txt.strip()
                i += 1
                continue

            # --- Requested-on / reported-on dates line ---
            dates_in_row = DATE_RE.findall(full_row_text)
            if len(dates_in_row) >= 2:
                if report.requested_on is None:
                    report.requested_on = dates_in_row[0]
                if report.reported_on is None:
                    report.reported_on = dates_in_row[1]
                i += 1
                continue

            # Patient/lab letterhead before the first panel isn't table content.
            if has_panels and current_panel is None:
                i += 1
                continue

            has_name = bool(cols["name"])
            is_numeric_row = _looks_like_result(cols["name"], cols["result"])
            is_categorical_row = (
                not is_numeric_row
                and not row.bold
                and (not in_notes or bool(cols["ref"]))
                and _looks_like_categorical(cols)
            )

            if is_numeric_row or is_categorical_row:
                flush_pending()
                bare_value = not cols["result"]
                if bare_value:
                    raw_name = awaiting_group_value or name_txt.strip()
                    value_source = cols["name"][0]
                    value_words = col_words["name"][:1]
                else:
                    raw_name = name_txt.strip()
                    value_source = result_txt
                    value_words = col_words["result"]
                if prefix and near(prefix[-1], row):
                    raw_name = _join_name([_row_text(p) for p in prefix] + [raw_name])
                prefix = []
                ref_ok = bool(cols["ref"]) and is_range_fragment(cols["ref"])
                pending = RawObservation(
                    name=_name_from_raw(raw_name),
                    raw_name=raw_name,
                    value=_clean_value(value_source),
                    # An ALERT flag is a short code (H, L, HH, *...); anything
                    # longer is stray text that landed in the column.
                    flag=alert_txt.strip() if 0 < len(alert_txt.strip()) <= 4 else None,
                    panel=current_panel,
                    group=current_group,
                    page=row.page,
                    bbox=_bbox(value_words),
                    # Word-valued rows come from a deliberately narrow heuristic.
                    confidence=0.7 if is_categorical_row else 1.0,
                )
                ref_tokens = list(cols["ref"]) if ref_ok else []
                if cols["ref"] and not ref_ok:
                    in_notes = True
                    note_fragments.append(ref_txt)
                name_pos = row
                current_group = None
                awaiting_group_value = None
                just_set_group = False
                i += 1
                continue

            # --- Bold non-result row: a group header ("CREATININE", "DIFFERENTIAL WBC'S") ---
            if row.bold and has_name:
                flush_pending()
                prefix = []
                text = " ".join(cols["name"] + cols["result"]).strip()
                current_group = _join_name([current_group or "", text]).strip() if just_set_group else text
                awaiting_group_value = current_group
                just_set_group = True
                i += 1
                continue

            if has_name and not cols["result"] and not cols["ref"]:
                fragment = name_txt.strip()
                nxt = rows[i + 1] if i + 1 < n else None
                if (
                    pending is not None
                    and name_pos is not None
                    and near(name_pos, row)
                    # A comment paragraph can also start in the NAME column, so
                    # once notes have begun only an all-caps line continues the name.
                    and (not in_notes or fragment == fragment.upper())
                ):
                    # Continuation of the pending result's name ("TESTOSTERO" + "NE").
                    pending.raw_name = _join_name([pending.raw_name, fragment])
                    pending.name = _name_from_raw(pending.raw_name)
                    name_pos = row
                elif (
                    nxt is not None
                    and _looks_like_result(*(_row_cols(nxt, layout)[k] for k in ("name", "result")))
                    and (near(row, nxt) or (row.last_on_page and nxt.first_on_page))
                ):
                    # First line(s) of the *next* result's name.
                    if prefix and not near(prefix[-1], row):
                        prefix = []
                    prefix.append(row)
                elif pending is not None:
                    # Stray word wrapped out of an in-progress comment paragraph.
                    in_notes = True
                    note_fragments.append(fragment)
                i += 1
                continue

            if has_name:
                # NAME populated but RESULT isn't a clean number: an interpretive
                # comment paragraph that repeats the analyte label.
                if pending is not None:
                    in_notes = True
                    note_fragments.append(_dedupe_join(cols["name"] + cols["result"] + cols["ref"]))
                i += 1
                continue

            if cols["result"] or cols["ref"] or cols["alert"]:
                fragment_tokens = cols["result"] + cols["ref"] + cols["alert"]
                if pending is not None:
                    if not in_notes and is_range_fragment(fragment_tokens):
                        ref_tokens.extend(fragment_tokens)
                    else:
                        in_notes = True
                        note_fragments.append(" ".join(fragment_tokens))
                i += 1
                continue

            i += 1

        flush_pending()
        if not report.observations:
            raise NoResultsError(
                "no lab results found: this doesn't look like a NAME / RESULT / REF RANGE lab report"
            )
        return report
