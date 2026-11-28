"""A German-style layout ("Befund"): Parameter | Ergebnis | Einheit | Referenzbereich.

German analyte names, decimal commas, DD.MM.YYYY dates, conventional units
and +/- flags printed right after the value.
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
    format_number,
    pick_analytes,
    pick_dates,
)
from ..render import PageWriter

STYLE = "de_befund"
X_PARAM, X_RESULT, X_FLAG, X_UNIT, X_REF = 40, 215, 262, 290, 380
PANEL_TITLES = {
    "hematology": "Hämatologie",
    "chemistry": "Klinische Chemie",
    "lipids": "Fettstoffwechsel",
    "endocrine": "Endokrinologie und Vitamine",
}


def _date(d) -> str:
    return d.strftime("%d.%m.%Y")


def _range(low, high, decimals, sex) -> str:
    def f(v):
        return format_number(v, decimals, decimal_comma=True)

    if low is not None and high is not None:
        return f"{f(low)} - {f(high)}"
    if high is not None:
        return f"< {f(high)}"
    return f"> {f(low)}"


def build(seed: int) -> SynthReport:
    rng = random.Random(f"{STYLE}:{seed}")
    sex = rng.choice(["M", "F"])
    requested, collected, reported = pick_dates(rng)
    report = SynthReport(
        style=STYLE,
        seed=seed,
        locale="de-DE",
        lab="Musterlabor Beispielstadt",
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
            rng, analytes, language="de", system="conventional", decimal_comma=True, format_range=_range
        )
        report.panels.append(SynthPanel(key=key, title=PANEL_TITLES[key], rows=rows))
    return report


def _column_header(w: PageWriter):
    for label, x in (
        ("Parameter", X_PARAM),
        ("Ergebnis", X_RESULT),
        ("Einheit", X_UNIT),
        ("Referenzbereich", X_REF),
    ):
        w.text(x, label, size=8, bold=True)
    w.advance(10)
    w.line(X_PARAM, 560, width=0.3)
    w.advance(7)


def render(report: SynthReport, path: Path) -> None:
    def footer(w: PageWriter):
        w.text(X_PARAM, "Synthetischer Testbefund - keine echte Person.", size=7, y=w.height - 42)
        w.text(510, f"Seite {w.page}", size=7, y=w.height - 42)

    def new_page(w: PageWriter):
        w.text(X_PARAM, f"{report.patient}, geb. {_date(report.birth_date)}", size=8)
        w.advance(14)
        _column_header(w)

    w = PageWriter(path, top=40, on_new_page=new_page, footer=footer)
    w.text(X_PARAM, report.lab, size=14, bold=True)
    w.advance(18)
    w.text(X_PARAM, "Laborbefund", size=11)
    w.advance(22)
    w.text(X_PARAM, f"Patient: {report.patient}", size=9)
    w.text(330, f"Abnahme: {_date(report.collected_on)}", size=9)
    w.advance(12)
    w.text(
        X_PARAM,
        f"Geburtsdatum: {_date(report.birth_date)}   Geschlecht: {'m' if report.sex == 'M' else 'w'}",
        size=9,
    )
    w.text(330, f"Eingang: {_date(report.requested_on)}", size=9)
    w.advance(12)
    w.text(X_PARAM, f"Einsender: Dr. {report.physician}", size=9)
    w.text(330, f"Befund vom: {_date(report.reported_on)}", size=9)
    w.advance(24)
    _column_header(w)

    for panel in report.panels:
        w.ensure(36)
        w.text(X_PARAM, panel.title, size=9.5, bold=True)
        w.advance(14)
        for r in panel.rows:
            w.ensure(13 + 10 * len(r.comment or []))
            w.text(X_PARAM, r.name, size=9)
            w.text(X_RESULT, r.value_text, size=9, bold=bool(r.flag))
            if r.flag:
                w.text(X_FLAG, "+" if r.flag == "H" else "-", size=9, bold=True)
            if r.unit:
                w.text(X_UNIT, r.unit, size=9)
            if r.range_text:
                w.text(X_REF, r.range_text, size=9)
            for line in r.comment or []:
                w.advance(10)
                w.text(X_PARAM + 12, line, size=7.5)
            w.advance(13)
        w.advance(7)
    w.finish()
