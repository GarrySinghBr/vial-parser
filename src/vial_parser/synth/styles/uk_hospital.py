"""A UK hospital-style layout: Test | Result | Units | Ref. Range.

British spellings and test names, SI units with HbA1c in mmol/mol (IFCC),
right-aligned results with H/L flags after the value, reference ranges in
brackets, DD-Mon-YYYY dates with times, and "Sample taken" for collection.

Added as a held-out layout: written after the generic table extractor, to
measure how that extractor handles a layout it wasn't developed against.
"""

from __future__ import annotations

import random
from dataclasses import replace
from pathlib import Path

from ..catalog import ANALYTES, Interval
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

STYLE = "uk_hospital"
X_TEST, X_RESULT_RIGHT, X_UNITS, X_REF = 40, 268, 290, 380
X_RESULT_HEADER = 230
PANEL_TITLES = {
    "hematology": "Full Blood Count",
    "chemistry": "Renal and Liver Profile",
    "lipids": "Lipid Profile",
    "endocrine": "Endocrinology and Haematinics",
}
UK_NAMES = {
    "hemoglobin": "Haemoglobin",
    "hematocrit": "Haematocrit",
    "rbc": "Red cell count",
    "wbc": "White cell count",
    "platelets": "Platelet count",
    "neutrophils": "Neutrophils",
    "lymphocytes": "Lymphocytes",
    "monocytes": "Monocytes",
    "eosinophils": "Eosinophils",
    "basophils": "Basophils",
    "alp": "Alkaline phosphatase",
    "ggt": "Gamma GT",
    "bilirubin_total": "Bilirubin",
    "cholesterol_total": "Total cholesterol",
    "hdl": "HDL cholesterol",
    "ldl": "LDL cholesterol",
    "ferritin": "Serum ferritin",
    "vitamin_b12": "Serum vitamin B12",
    "vitamin_d": "25-OH Vitamin D",
    "hba1c": "HbA1c",
}
UK_INTERVALS = {
    "hba1c": Interval("mmol/mol", None, 41, 0),
    "vitamin_b12": Interval("ng/L", 197, 771, 0),
    "tsh": Interval("mU/L", 0.27, 4.20, 2),
    "wbc": Interval("x10^9/L", 4.0, 11.0, 1),
    "rbc": Interval("x10^12/L", 4.5, 5.9, 2),
    "platelets": Interval("x10^9/L", 150, 410, 0),
}


def _date(d) -> str:
    return d.strftime("%d-%b-%Y")


def _range(low, high, decimals, sex) -> str:
    def f(v):
        return f"{v:.{decimals}f}"

    if low is not None and high is not None:
        return f"({f(low)} - {f(high)})"
    if high is not None:
        return f"(< {f(high)})"
    return f"(> {f(low)})"


def _uk_analytes():
    out = []
    for a in ANALYTES:
        interval = UK_INTERVALS.get(a.id, a.si)
        # Cell counts use the same 10^9 notation everywhere on this report.
        if interval.unit and interval.unit.startswith("x10E"):
            interval = replace(interval, unit=interval.unit.replace("x10E", "x10^"))
        names = {**a.names, "en-gb": UK_NAMES.get(a.id, a.names["en"])}
        out.append(replace(a, si=interval, names=names))
    return out


def build(seed: int) -> SynthReport:
    rng = random.Random(f"{STYLE}:{seed}")
    sex = rng.choice(["M", "F"])
    requested, collected, reported = pick_dates(rng)
    report = SynthReport(
        style=STYLE,
        seed=seed,
        locale="en-GB",
        lab="Example General Hospital Pathology",
        patient=rng.choice(FAKE_PATIENTS),
        sex=sex,
        birth_date=collected.replace(year=collected.year - rng.randrange(20, 80)),
        physician=rng.choice(FAKE_PHYSICIANS),
        collected_on=collected,
        requested_on=collected,  # received the day it was taken
        reported_on=reported,
    )
    for key, analytes in pick_analytes(rng, _uk_analytes(), sex).items():
        rows = build_rows(
            rng, analytes, language="en-gb", system="si", decimal_comma=False, format_range=_range
        )
        report.panels.append(SynthPanel(key=key, title=PANEL_TITLES[key], rows=rows))
    return report


def _column_header(w: PageWriter):
    for label, x in (
        ("Test", X_TEST),
        ("Result", X_RESULT_HEADER),
        ("Units", X_UNITS),
        ("Ref. Range", X_REF),
    ):
        w.text(x, label, size=8.5, bold=True)
    w.advance(10)
    w.line(X_TEST, 560, width=0.4)
    w.advance(6)


def render(report: SynthReport, path: Path) -> None:
    def footer(w: PageWriter):
        w.text(X_TEST, "Synthetic test report - not a real patient.", size=7, y=w.height - 42)
        w.text(500, f"Page {w.page}", size=7, y=w.height - 42)

    def new_page(w: PageWriter):
        w.text(X_TEST, f"{report.patient}   (continued)", size=8)
        w.advance(14)
        _column_header(w)

    w = PageWriter(path, top=40, on_new_page=new_page, footer=footer)
    w.text(X_TEST, report.lab, size=13, bold=True)
    w.advance(22)
    w.text(X_TEST, f"Name: {report.patient}", size=9)
    w.text(330, f"Sample taken: {_date(report.collected_on)} 09:14", size=9)
    w.advance(12)
    w.text(X_TEST, f"DOB: {_date(report.birth_date)}   Sex: {report.sex}", size=9)
    w.text(330, f"Sample received: {_date(report.requested_on)} 11:02", size=9)
    w.advance(12)
    w.text(X_TEST, f"Requested by: Dr {report.physician}", size=9)
    w.text(330, f"Authorised: {_date(report.reported_on)} 16:40", size=9)
    w.advance(24)
    _column_header(w)

    for panel in report.panels:
        w.ensure(36)
        w.text(X_TEST, panel.title, size=9.5, bold=True)
        w.advance(14)
        for r in panel.rows:
            w.ensure(13 + 10 * len(r.comment or []))
            w.text(X_TEST, r.name, size=9)
            result = f"{r.value_text} {r.flag}" if r.flag else r.value_text
            w.text(X_RESULT_RIGHT - text_width(result, 9), result, size=9)
            if r.unit:
                w.text(X_UNITS, r.unit, size=9)
            if r.range_text:
                w.text(X_REF, r.range_text, size=9)
            for line in r.comment or []:
                w.advance(10)
                w.text(X_TEST + 10, line, size=7.5)
            w.advance(13)
        w.advance(7)
    w.finish()
