"""A US-style layout: Test | Result | Flag | Units | Reference Interval.

Conventional units (mg/dL, x10E3/uL), MM/DD/YYYY dates, mixed-case names,
flags spelled out as High/Low, and panels headed by bold order names.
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
from ..render import PageWriter

STYLE = "us_columns"
X_TEST, X_RESULT, X_FLAG, X_UNITS, X_REF = 40, 230, 290, 335, 420
PANEL_TITLES = {
    "hematology": "CBC With Differential/Platelet",
    "chemistry": "Comprehensive Metabolic Panel",
    "lipids": "Lipid Panel",
    "endocrine": "Thyroid, Iron and Vitamins",
}


def _date(d) -> str:
    return d.strftime("%m/%d/%Y")


def _range(low, high, decimals, sex) -> str:
    def f(v):
        return f"{v:.{decimals}f}"

    if low is not None and high is not None:
        return f"{f(low)}-{f(high)}"
    if high is not None:
        return f"0-{f(high)}" if decimals == 0 else f"<{f(high)}"
    return f">{f(low)}" if decimals else f">{int(low) - 1}"


def build(seed: int) -> SynthReport:
    rng = random.Random(f"{STYLE}:{seed}")
    sex = rng.choice(["M", "F"])
    requested, collected, reported = pick_dates(rng)
    report = SynthReport(
        style=STYLE,
        seed=seed,
        locale="en-US",
        lab="Sample Diagnostics Inc.",
        patient=rng.choice(FAKE_PATIENTS),
        sex=sex,
        birth_date=collected.replace(year=collected.year - rng.randrange(20, 80)),
        physician=rng.choice(FAKE_PHYSICIANS),
        collected_on=collected,
        requested_on=requested,
        reported_on=reported,
    )
    for key, analytes in pick_analytes(rng, ANALYTES, sex).items():
        rows = build_rows(
            rng, analytes, language="en-us", system="conventional", decimal_comma=False, format_range=_range
        )
        for r in rows:
            # US reports often print an upper limit as "0-44" and a lower limit
            # as ">39"; the expected bounds are the numbers as printed.
            if r.range_text and r.range_text.startswith("0-") and r.ref_low is None:
                r.ref_low = 0.0
            if r.range_text and r.range_text.startswith(">") and r.ref_low is not None:
                r.ref_low = float(r.range_text[1:])
        report.panels.append(SynthPanel(key=key, title=PANEL_TITLES[key], rows=rows))
    return report


def _column_header(w: PageWriter):
    for label, x in (
        ("Test", X_TEST),
        ("Result", X_RESULT),
        ("Flag", X_FLAG),
        ("Units", X_UNITS),
        ("Reference Interval", X_REF),
    ):
        w.text(x, label, size=8, bold=True)
    w.advance(11)
    w.line(X_TEST, 572)
    w.advance(6)


def render(report: SynthReport, path: Path) -> None:
    def footer(w: PageWriter):
        w.text(
            X_TEST,
            "This is a synthetic test report. It does not describe a real patient.",
            size=7,
            y=w.height - 45,
        )
        w.text(500, f"Page {w.page}", size=7, y=w.height - 45)

    def new_page(w: PageWriter):
        w.text(X_TEST, f"Patient: {report.patient}", size=8)
        w.text(400, f"Collected: {_date(report.collected_on)}", size=8)
        w.advance(16)
        _column_header(w)

    w = PageWriter(path, top=40, on_new_page=new_page, footer=footer)
    w.text(X_TEST, report.lab, size=15, bold=True)
    w.advance(24)
    w.text(X_TEST, f"Patient Name: {report.patient}", size=9)
    w.text(330, f"Date Collected: {_date(report.collected_on)}", size=9)
    w.advance(12)
    w.text(X_TEST, f"DOB: {_date(report.birth_date)}    Sex: {report.sex}", size=9)
    w.text(330, f"Date Received: {_date(report.requested_on)}", size=9)
    w.advance(12)
    w.text(X_TEST, f"Ordering Physician: {report.physician}", size=9)
    w.text(330, f"Date Reported: {_date(report.reported_on)}", size=9)
    w.advance(24)
    _column_header(w)

    for panel in report.panels:
        w.ensure(40)
        w.text(X_TEST, panel.title, size=10, bold=True)
        w.advance(15)
        for r in panel.rows:
            w.ensure(14 + 10 * len(r.comment or []))
            w.text(X_TEST + 10, r.name, size=9)
            w.text(X_RESULT, r.value_text, size=9, bold=bool(r.flag))
            if r.flag:
                w.text(X_FLAG, "High" if r.flag == "H" else "Low", size=9, bold=True)
            if r.unit:
                w.text(X_UNITS, r.unit, size=9)
            if r.range_text:
                w.text(X_REF, r.range_text, size=9)
            for line in r.comment or []:
                w.advance(10)
                w.text(X_TEST + 20, line, size=7)
            w.advance(14)
        w.advance(8)
    w.finish()
