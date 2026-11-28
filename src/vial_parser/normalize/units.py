"""Unit spelling normalization (to UCUM-style codes) and per-analyte conversion.

Converting between mass and molar units needs the analyte's molar mass, so
conversion factors are listed per analyte rather than derived generically.
"""

from __future__ import annotations

import re
from typing import Optional

# Lowercased, whitespace-free spelling -> canonical unit.
_CANONICAL = {
    "umol/l": "umol/L",
    "µmol/l": "umol/L",
    "μmol/l": "umol/L",
    "mmol/l": "mmol/L",
    "nmol/l": "nmol/L",
    "pmol/l": "pmol/L",
    "mg/dl": "mg/dL",
    "g/dl": "g/dL",
    "g/l": "g/L",
    "mg/l": "mg/L",
    "ug/l": "ug/L",
    "µg/l": "ug/L",
    "μg/l": "ug/L",
    "ng/ml": "ng/mL",
    "pg/ml": "pg/mL",
    "ng/dl": "ng/dL",
    "u/l": "U/L",
    "iu/l": "U/L",
    "u/ml": "U/mL",
    "miu/l": "mIU/L",
    "mu/l": "mIU/L",
    "uiu/ml": "mIU/L",
    "h": "h",
    "hr": "h",
    "hrs": "h",
    "hour": "h",
    "hours": "h",
    "fl": "fL",
    "pg": "pg",
    "l/l": "L/L",
    "%": "%",
    "ml/min/1.73m**2": "mL/min/{1.73_m2}",
    "ml/min/1.73m2": "mL/min/{1.73_m2}",
    "ml/min/1.73m^2": "mL/min/{1.73_m2}",
}
_POWER_RE = re.compile(r"^x?10(?:e|\^|\*)(\d+)/l$")  # x10E9/L, 10^9/L, 10*9/L


def canonical_unit(unit: Optional[str]) -> Optional[str]:
    """Canonical spelling, or the input unchanged if it isn't known."""
    if not unit:
        return None
    key = re.sub(r"\s", "", unit).lower()
    if key in _CANONICAL:
        return _CANONICAL[key]
    m = _POWER_RE.match(key)
    if m:
        return f"10*{m.group(1)}/L"
    return unit.strip()


def is_known_unit(unit: Optional[str]) -> bool:
    if not unit:
        return False
    key = re.sub(r"\s", "", unit).lower()
    return key in _CANONICAL or bool(_POWER_RE.match(key))


# analyte id -> {(from_unit, to_unit): factor}; value_to = value_from * factor.
# Identical units across mass/volume scales (ng/mL == ug/L) are included so
# reports from different regions compare directly.
_FACTORS: dict[str, dict[tuple[str, str], float]] = {
    "glucose": {("mg/dL", "mmol/L"): 0.0555},
    "creatinine": {("mg/dL", "umol/L"): 88.4},
    "hemoglobin": {("g/dL", "g/L"): 10.0},
    "mchc": {("g/dL", "g/L"): 10.0},
    "albumin": {("g/dL", "g/L"): 10.0},
    "cholesterol_total": {("mg/dL", "mmol/L"): 0.02586},
    "hdl": {("mg/dL", "mmol/L"): 0.02586},
    "ldl": {("mg/dL", "mmol/L"): 0.02586},
    "non_hdl": {("mg/dL", "mmol/L"): 0.02586},
    "triglycerides": {("mg/dL", "mmol/L"): 0.01129},
    "bilirubin_total": {("mg/dL", "umol/L"): 17.1},
    "vitamin_b12": {("pg/mL", "pmol/L"): 0.738},
    "vitamin_d": {("ng/mL", "nmol/L"): 2.496},
    "ferritin": {("ng/mL", "ug/L"): 1.0},
    "testosterone": {("ng/dL", "nmol/L"): 0.0347},
}


class ConversionError(ValueError):
    pass


def convert(analyte_id: str, value: float, from_unit: str, to_unit: str) -> float:
    from_unit, to_unit = canonical_unit(from_unit), canonical_unit(to_unit)
    if from_unit == to_unit:
        return value
    factors = _FACTORS.get(analyte_id, {})
    if (from_unit, to_unit) in factors:
        return value * factors[(from_unit, to_unit)]
    if (to_unit, from_unit) in factors:
        return value / factors[(to_unit, from_unit)]
    raise ConversionError(f"no conversion for {analyte_id} from {from_unit} to {to_unit}")
