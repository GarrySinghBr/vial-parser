"""An Ontario-style layout: NAME | RESULT | REF RANGE (UNITS) | ALERT | STATUS.

Structurally like the reports the gdml_ontario extractor handles (and
exercising its quirks: whole numbers printed with a trailing period, names
wrapped onto a second line, bold group headers, comment paragraphs, page
breaks), with invented lab details. SI units, Mon/DD/YYYY dates, en-CA.
"""

from __future__ import annotations

import random
from pathlib import Path

from ..catalog import ANALYTES
from ..model import (
    FAKE_PATIENTS,
    FAKE_PHYSICIANS,
    SynthPanel,
    SynthReport,
    build_rows,
    pick_analytes,
    pick_dates,
)
from ..render import PageWriter, text_width

STYLE = "ontario_grid"
X_NAME, X_RESULT, X_REF, X_ALERT, X_STATUS = 40, 168, 374, 466, 500
HEADER_X = {"NAME": 40, "RESULT": 164, "REF RANGE (UNITS)": 370, "ALERT": 463, "STATUS": 496}
SIZE = 9
ROW = 15  # spacing between result rows
LINE = 11  # spacing between wrapped lines of one cell
NAME_WIDTH = 118
PANEL_TITLES = {
    "hematology": "HEMATOLOGY",
    "chemistry": "CHEMISTRY",
    "lipids": "LIPIDS",
    "endocrine": "ENDOCRINOLOGY",
}
DIFFERENTIAL = {"neutrophils", "lymphocytes", "monocytes", "eosinophils", "basophils"}


def _date(d) -> str:
    return d.strftime("%b/%d/%Y")


def _range(low, high, decimals, sex) -> str:
    def f(v):
        return f"{v:.{decimals}f}"

    if low is not None and high is not None:
        text = f"{f(low)} - {f(high)}"
    elif high is not None:
        text = f"<{f(high)}"
    else:
        text = f">={f(low)}"
    return f"{sex}: {text}" if sex else text


def build(seed: int) -> SynthReport:
    rng = random.Random(f"{STYLE}:{seed}")
    sex = rng.choice(["M", "F"])
    requested, collected, reported = pick_dates(rng)
    report = SynthReport(
        style=STYLE,
        seed=seed,
        locale="en-CA",
        lab="Example Community Laboratory",
        patient=rng.choice(FAKE_PATIENTS),
        sex=sex,
        birth_date=collected.replace(year=collected.year - rng.randrange(20, 80)),
        physician=rng.choice(FAKE_PHYSICIANS),
        collected_on=collected,
        requested_on=requested,
        reported_on=reported,
    )
    for key, analytes in pick_analytes(rng, ANALYTES, sex).items():
        rows = build_rows(rng, analytes, language="en", system="si", decimal_comma=False, format_range=_range)
        for r in rows:
            r.name = r.name.upper().replace("HEMOGLOBIN A1C", "HEMOGLOBIN A1c").replace("EGFR", "eGFR")
            # This lab prints whole numbers with a trailing period ("67.").
            if "." not in r.value_text and rng.random() < 0.5:
                r.value_text += "."
        report.panels.append(SynthPanel(key=key, title=PANEL_TITLES[key], rows=rows))
    return report


def _table_header(w: PageWriter):
    for label, x in HEADER_X.items():
        w.text(x, label, size=8, bold=True)
    w.advance(16)


def render(report: SynthReport, path: Path) -> None:
    def footer(w: PageWriter):
        w.text(X_NAME, f"Page {w.page}", size=7, y=w.height - 40)

    w = PageWriter(path, top=40, on_new_page=_table_header, footer=footer)

    # Letterhead: not part of the table, and ignored by the extractor.
    w.text(X_NAME, report.lab, size=14, bold=True)
    w.advance(20)
    w.text(X_NAME, "SYNTHETIC TEST REPORT - NOT A REAL PATIENT", size=8)
    w.advance(14)
    w.text(X_NAME, f"Patient: {report.patient}", size=9)
    w.text(300, f"DOB: {_date(report.birth_date)}  Sex: {report.sex}", size=9)
    w.advance(18)
    w.text(X_NAME, "ORDER PHYSICIAN", size=7, bold=True)
    w.advance(10)
    w.text(X_NAME, report.physician, size=SIZE)
    w.advance(16)
    w.text(X_NAME, "REQUESTED ON", size=7, bold=True)
    w.text(300, "REPORTED ON", size=7, bold=True)
    w.advance(10)
    w.text(X_NAME, _date(report.requested_on), size=SIZE)
    w.text(300, _date(report.reported_on), size=SIZE)
    w.advance(22)
    _table_header(w)

    for panel in report.panels:
        w.ensure(ROW * 3)
        w.text(X_NAME, panel.title, size=10)
        w.advance(13)
        w.text(X_RESULT, f"Collected On {_date(report.collected_on)}", size=8)
        w.advance(16)
        in_differential = False
        for r in panel.rows:
            name_lines = [r.name]
            if text_width(r.name, SIZE) > NAME_WIDTH or (len(r.name) > 14 and " " in r.name):
                head, _, tail = r.name.rpartition(" ")
                # A continuation of 1-2 characters reads as a mid-word wrap, and
                # one starting with a digit as a value, so keep those on one line.
                if len(tail) > 2 and not tail[0].isdigit():
                    name_lines = [head, tail]
            height = ROW + LINE * (len(name_lines) - 1) + LINE * len(r.comment or [])
            if r.analyte_id in DIFFERENTIAL and not in_differential:
                height += ROW
            w.ensure(height)
            if r.analyte_id in DIFFERENTIAL and not in_differential:
                w.text(X_NAME, "DIFFERENTIAL WBC'S", size=SIZE, bold=True)
                w.advance(ROW)
                in_differential = True
            w.text(X_NAME, name_lines[0], size=SIZE)
            w.text(X_RESULT, r.value_text, size=SIZE)
            ref = " ".join(t for t in (r.range_text, r.unit) if t)
            w.text(X_REF, ref, size=8)
            if r.flag:
                w.text(X_ALERT, r.flag, size=SIZE, bold=True)
            w.text(X_STATUS, "Final", size=8)
            for extra in name_lines[1:]:
                w.advance(LINE)
                w.text(X_NAME, extra, size=SIZE)
            for line in r.comment or []:
                w.advance(LINE)
                w.text(X_RESULT, line, size=8)
            w.advance(ROW)
        w.advance(6)

    w.ensure(30)
    w.advance(10)
    w.text(X_NAME, "LIST OF ABBREVIATIONS", size=8, bold=True)
    w.advance(11)
    w.text(X_NAME, "H = above reference range, L = below reference range", size=8)
    w.finish()
