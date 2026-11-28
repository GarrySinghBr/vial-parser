"""Analytes the generator can put on a report, with printed names per
language and reference intervals per unit system.

Intervals are typical adult values used only to produce realistic-looking
test data. They are not clinical reference ranges.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

Kind = Literal["range", "upper", "lower"]


@dataclass(frozen=True)
class Interval:
    unit: Optional[str]  # as printed on the report
    low: Optional[float]
    high: Optional[float]
    decimals: int


@dataclass(frozen=True)
class SynthAnalyte:
    id: str  # matches the analyte catalog in data/analytes.json
    panel: str  # "hematology", "chemistry", "lipids" or "endocrine"
    names: dict[str, str]  # language -> printed name
    si: Interval
    conventional: Interval
    kind: Kind = "range"  # "upper": only a high limit; "lower": only a low limit
    sex: Optional[str] = None  # "M" or "F" when the interval only applies to one sex


def _i(unit, low, high, decimals):
    return Interval(unit, low, high, decimals)


ANALYTES: list[SynthAnalyte] = [
    # Hematology
    SynthAnalyte(
        "hemoglobin",
        "hematology",
        {"en": "Hemoglobin", "de": "Hämoglobin"},
        _i("g/L", 130, 170, 0),
        _i("g/dL", 13.0, 17.0, 1),
    ),
    SynthAnalyte(
        "hematocrit",
        "hematology",
        {"en": "Hematocrit", "de": "Hämatokrit"},
        _i("L/L", 0.40, 0.50, 2),
        _i("%", 40.0, 50.0, 1),
    ),
    SynthAnalyte(
        "rbc",
        "hematology",
        {"en": "RBC", "de": "Erythrozyten"},
        _i("x10E12/L", 4.2, 5.8, 1),
        _i("x10E6/uL", 4.2, 5.8, 2),
    ),
    SynthAnalyte(
        "wbc",
        "hematology",
        {"en": "WBC", "de": "Leukozyten"},
        _i("x10E9/L", 3.2, 9.4, 1),
        _i("x10E3/uL", 3.4, 10.8, 1),
    ),
    SynthAnalyte(
        "platelets",
        "hematology",
        {"en": "Platelets", "de": "Thrombozyten"},
        _i("x10E9/L", 150, 400, 0),
        _i("x10E3/uL", 150, 450, 0),
    ),
    SynthAnalyte("mcv", "hematology", {"en": "MCV", "de": "MCV"}, _i("fL", 80, 98, 0), _i("fL", 79, 97, 0)),
    SynthAnalyte(
        "mch", "hematology", {"en": "MCH", "de": "MCH"}, _i("pg", 27, 33, 0), _i("pg", 26.6, 33.0, 1)
    ),
    SynthAnalyte(
        "mchc", "hematology", {"en": "MCHC", "de": "MCHC"}, _i("g/L", 315, 345, 0), _i("g/dL", 31.5, 35.7, 1)
    ),
    SynthAnalyte(
        "rdw", "hematology", {"en": "RDW", "de": "RDW"}, _i("%", 11.5, 14.5, 1), _i("%", 11.6, 15.4, 1)
    ),
    SynthAnalyte(
        "neutrophils",
        "hematology",
        {"en": "Neutrophils", "de": "Neutrophile"},
        _i("x10E9/L", 1.4, 6.3, 1),
        _i("x10E3/uL", 1.4, 7.0, 1),
    ),
    SynthAnalyte(
        "lymphocytes",
        "hematology",
        {"en": "Lymphocytes", "de": "Lymphozyten"},
        _i("x10E9/L", 1.0, 3.2, 1),
        _i("x10E3/uL", 0.7, 3.1, 1),
    ),
    SynthAnalyte(
        "monocytes",
        "hematology",
        {"en": "Monocytes", "de": "Monozyten"},
        _i("x10E9/L", 0.2, 0.8, 1),
        _i("x10E3/uL", 0.1, 0.9, 1),
    ),
    SynthAnalyte(
        "eosinophils",
        "hematology",
        {"en": "Eosinophils", "de": "Eosinophile"},
        _i("x10E9/L", 0.0, 0.5, 1),
        _i("x10E3/uL", 0.0, 0.4, 1),
    ),
    SynthAnalyte(
        "basophils",
        "hematology",
        {"en": "Basophils", "de": "Basophile"},
        _i("x10E9/L", 0.0, 0.10, 2),
        _i("x10E3/uL", 0.0, 0.2, 1),
    ),
    # Chemistry
    SynthAnalyte(
        "glucose",
        "chemistry",
        {"en": "Glucose", "de": "Glukose"},
        _i("mmol/L", 3.6, 6.0, 1),
        _i("mg/dL", 65, 99, 0),
    ),
    SynthAnalyte(
        "creatinine",
        "chemistry",
        {"en": "Creatinine", "de": "Kreatinin"},
        _i("umol/L", 60, 110, 0),
        _i("mg/dL", 0.76, 1.27, 2),
    ),
    SynthAnalyte(
        "egfr",
        "chemistry",
        {"en": "eGFR", "de": "eGFR"},
        _i("mL/min/1.73m**2", 60, None, 0),
        _i("mL/min/1.73m2", 59, None, 0),
        kind="lower",
    ),
    SynthAnalyte(
        "sodium",
        "chemistry",
        {"en": "Sodium", "de": "Natrium"},
        _i("mmol/L", 135, 145, 0),
        _i("mmol/L", 134, 144, 0),
    ),
    SynthAnalyte(
        "potassium",
        "chemistry",
        {"en": "Potassium", "de": "Kalium"},
        _i("mmol/L", 3.5, 5.1, 1),
        _i("mmol/L", 3.5, 5.2, 1),
    ),
    SynthAnalyte(
        "albumin",
        "chemistry",
        {"en": "Albumin", "de": "Albumin"},
        _i("g/L", 35, 52, 0),
        _i("g/dL", 3.5, 5.2, 1),
    ),
    SynthAnalyte(
        "alt",
        "chemistry",
        {"en": "ALT", "en-us": "ALT (SGPT)", "de": "GPT (ALT)"},
        _i("U/L", None, 46, 0),
        _i("U/L", None, 44, 0),
        kind="upper",
    ),
    SynthAnalyte(
        "ast",
        "chemistry",
        {"en": "AST", "en-us": "AST (SGOT)", "de": "GOT (AST)"},
        _i("U/L", None, 37, 0),
        _i("U/L", None, 40, 0),
        kind="upper",
    ),
    SynthAnalyte(
        "alp",
        "chemistry",
        {"en": "Alkaline Phosphatase", "de": "Alkalische Phosphatase"},
        _i("U/L", 40, 129, 0),
        _i("U/L", 44, 121, 0),
    ),
    SynthAnalyte(
        "ggt",
        "chemistry",
        {"en": "GGT", "de": "Gamma-GT"},
        _i("U/L", None, 60, 0),
        _i("U/L", None, 65, 0),
        kind="upper",
    ),
    SynthAnalyte(
        "bilirubin_total",
        "chemistry",
        {"en": "Bilirubin Total", "en-us": "Bilirubin, Total", "de": "Bilirubin gesamt"},
        _i("umol/L", None, 23, 0),
        _i("mg/dL", None, 1.2, 1),
        kind="upper",
    ),
    # Lipids
    SynthAnalyte(
        "cholesterol_total",
        "lipids",
        {"en": "Cholesterol", "en-us": "Cholesterol, Total", "de": "Cholesterin gesamt"},
        _i("mmol/L", None, 5.2, 2),
        _i("mg/dL", None, 199, 0),
        kind="upper",
    ),
    SynthAnalyte(
        "hdl",
        "lipids",
        {"en": "HDL Cholesterol", "de": "HDL-Cholesterin"},
        _i("mmol/L", 1.0, None, 2),
        _i("mg/dL", 40, None, 0),
        kind="lower",
    ),
    SynthAnalyte(
        "ldl",
        "lipids",
        {"en": "LDL Cholesterol Calc.", "en-us": "LDL Chol Calc (NIH)", "de": "LDL-Cholesterin"},
        _i("mmol/L", None, 3.5, 2),
        _i("mg/dL", None, 99, 0),
        kind="upper",
    ),
    SynthAnalyte(
        "triglycerides",
        "lipids",
        {"en": "Triglycerides", "de": "Triglyceride"},
        _i("mmol/L", None, 1.7, 2),
        _i("mg/dL", None, 149, 0),
        kind="upper",
    ),
    # Endocrine and vitamins
    SynthAnalyte(
        "tsh",
        "endocrine",
        {"en": "TSH", "de": "TSH basal"},
        _i("mIU/L", 0.35, 5.00, 2),
        _i("uIU/mL", 0.450, 4.500, 3),
    ),
    SynthAnalyte(
        "ferritin",
        "endocrine",
        {"en": "Ferritin", "de": "Ferritin"},
        _i("ug/L", 30, 400, 0),
        _i("ng/mL", 30, 400, 0),
    ),
    SynthAnalyte(
        "vitamin_b12",
        "endocrine",
        {"en": "Vitamin B12", "de": "Vitamin B12"},
        _i("pmol/L", 221, 918, 0),
        _i("pg/mL", 232, 1245, 0),
    ),
    SynthAnalyte(
        "vitamin_d",
        "endocrine",
        {"en": "Vitamin D 25-OH", "en-us": "Vitamin D, 25-Hydroxy", "de": "25-OH-Vitamin D"},
        _i("nmol/L", 75, 250, 0),
        _i("ng/mL", 30, 100, 1),
    ),
    SynthAnalyte(
        "hba1c",
        "endocrine",
        {"en": "Hemoglobin A1c", "de": "HbA1c"},
        _i("%", None, 6.0, 1),
        _i("%", None, 5.6, 1),
        kind="upper",
    ),
    SynthAnalyte(
        "testosterone",
        "endocrine",
        {"en": "Testosterone", "de": "Testosteron"},
        _i("nmol/L", 7.6, 31.4, 1),
        _i("ng/dL", 264, 916, 0),
        sex="M",
    ),
]

PANEL_ORDER = ("hematology", "chemistry", "lipids", "endocrine")


def name_for(analyte: SynthAnalyte, language: str) -> str:
    """Printed name for a language, falling back from 'en-us' to 'en'."""
    if language in analyte.names:
        return analyte.names[language]
    return analyte.names[language.split("-")[0]]
