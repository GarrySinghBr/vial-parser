import pytest

from vial_parser.extractors.base import RawObservation
from vial_parser.normalize import analytes, normalize_observation, units, values


@pytest.mark.parametrize(
    "printed, expected_id",
    [
        ("FERRITIN", "ferritin"),
        ("Hemoglobin A1c", "hba1c"),
        ("HbA1c", "hba1c"),
        ("LDL CHOLESTEROL CALC.", "ldl"),
        ("NON-HDL-CHOLESTEROL (CALC)", "non_hdl"),
        ("TC/HDL-C RATIO", "chol_hdl_ratio"),
        ("Haemoglobin", "hemoglobin"),
        ("tTG-IgA", "ttg_iga"),
        ("Hämoglobin", "hemoglobin"),
        ("GPT (ALT)", "alt"),
        # Specimen words around a name don't change the test.
        ("Serum ferritin", "ferritin"),
        ("Ferritin, plasma", "ferritin"),
        ("Ferritin (serum)", "ferritin"),
        ("S-Ferritin", "ferritin"),
        ("P-Glucose", "glucose"),
    ],
)
def test_resolve_aliases(printed, expected_id):
    assert analytes.resolve(printed).id == expected_id


def test_unknown_analyte_resolves_to_none():
    assert analytes.resolve("SOMETHING NEW") is None
    # A urine result is a different test from the blood one, so it must not match.
    assert analytes.resolve("Urine glucose") is None


def test_catalog_has_no_conflicting_aliases():
    analytes._index()  # raises on an alias claimed by two analytes


@pytest.mark.parametrize(
    "printed, canonical",
    [
        ("umol/L", "umol/L"),
        ("µmol/L", "umol/L"),
        ("x10E9/L", "10*9/L"),
        ("x 10E12/L", "10*12/L"),
        ("10^9/L", "10*9/L"),
        ("x10E3/uL", "10*3/uL"),
        ("x10^6/µL", "10*6/uL"),
        ("fl", "fL"),
        ("mL/min/1.73m**2", "mL/min/{1.73_m2}"),
        ("IU/L", "U/L"),
        ("weird", "weird"),
    ],
)
def test_canonical_unit(printed, canonical):
    assert units.canonical_unit(printed) == canonical


def test_conversions_both_directions():
    assert units.convert("glucose", 100, "mg/dL", "mmol/L") == pytest.approx(5.55)
    assert units.convert("creatinine", 70, "umol/L", "mg/dL") == pytest.approx(0.7919, rel=1e-3)
    assert units.convert("ferritin", 120, "ng/mL", "ug/L") == 120
    with pytest.raises(units.ConversionError):
        units.convert("ferritin", 1, "mmol/L", "ug/L")


@pytest.mark.parametrize(
    "value, from_unit, to_unit, expected",
    [
        # Scale-only conversions work for any analyte, even one with no factors.
        (6.5, "x10E3/uL", "x10E9/L", 6.5),
        (5.4, "x10E6/uL", "10*12/L", 5.4),
        (250, "x10^3/µL", "10*9/L", 250),
        (14.2, "g/dL", "g/L", 142),
        (0.9, "mmol/L", "umol/L", 900),
        (450, "pg/mL", "ng/L", 450),
    ],
)
def test_scale_only_conversions(value, from_unit, to_unit, expected):
    assert units.convert("anything", value, from_unit, to_unit) == pytest.approx(expected)


def test_scale_conversions_never_cross_dimensions():
    # Mass to molar needs a molar mass, so only an analyte's own factor can do it.
    with pytest.raises(units.ConversionError):
        units.convert("anything", 1, "mg/dL", "mmol/L")
    assert units.convert("hematocrit", 45, "%", "L/L") == pytest.approx(0.45)


@pytest.mark.parametrize(
    "text, value, comparator",
    [
        ("70", 70.0, None),
        (">=120", 120.0, ">="),
        ("<0.5", 0.5, "<"),
        ("≥ 60", 60.0, ">="),
        ("NEGATIVE", None, None),
    ],
)
def test_parse_value(text, value, comparator):
    v = values.parse_value(text)
    assert (v.value, v.comparator) == (value, comparator)


def test_parse_value_decimal_comma():
    assert values.parse_value("1,5", decimal_comma=True).value == 1.5
    assert values.uses_decimal_comma("fr-CA") and not values.uses_decimal_comma("en-CA")


@pytest.mark.parametrize(
    "text, low, high",
    [
        ("60 - 110", 60.0, 110.0),
        (">=60", 60.0, None),
        ("<46", None, 46.0),
        ("M: >=1.00", 1.0, None),
        ("M: 7.6 - 31.4", 7.6, 31.4),
        ("3.5 to 5.0", 3.5, 5.0),
        (None, None, None),
    ],
)
def test_parse_range(text, low, high):
    r = values.parse_range(text)
    assert (r.low, r.high) == (low, high)


def test_parse_range_flags_sex_specific():
    assert values.parse_range("M: 13 - 17 F: 12 - 15").sex_specific


def test_parse_flag():
    assert values.parse_flag("H") == ("H", True)
    assert values.parse_flag("low") == ("L", True)
    assert values.parse_flag(None) == (None, True)
    assert values.parse_flag("??") == (None, False)


def test_parse_date():
    assert values.parse_date("Nov/03/2025", ["%b/%d/%Y"]) == "2025-11-03"
    assert values.parse_date("2025-11-03") == "2025-11-03"
    assert values.parse_date("03/04/2025") is None  # ambiguous without a hint


def _raw(**kw):
    base = dict(name="FERRITIN", raw_name="FERRITIN", value="120", unit="ug/L", reference_range="30 - 334")
    base.update(kw)
    return RawObservation(**base)


def test_normalize_clean_observation():
    obs = normalize_observation(_raw())
    assert obs.analyte_id == "ferritin" and obs.loinc == "2276-4"
    assert (obs.value, obs.unit, obs.ref_low, obs.ref_high) == (120.0, "ug/L", 30.0, 334.0)
    assert not obs.issues and not obs.needs_review


def test_normalize_records_issues_instead_of_guessing():
    obs = normalize_observation(_raw(name="MYSTERY", raw_name="MYSTERY", value="POSITIVE", flag="?!"))
    codes = {i.code for i in obs.issues}
    assert codes == {"unknown_analyte", "non_numeric_value", "unknown_flag"}
    assert obs.needs_review and obs.confidence < 0.5


def test_normalize_catches_implausible_values():
    obs = normalize_observation(_raw(name="HEMOGLOBIN", raw_name="HEMOGLOBIN", value="1520", unit="g/L"))
    assert "implausible_value" in {i.code for i in obs.issues}


def test_loinc_only_when_unit_matches_property():
    # LOINC for ferritin is a mass concentration; a molar unit must not get it.
    obs = normalize_observation(_raw(unit="pmol/L"))
    assert obs.analyte_id == "ferritin" and obs.loinc is None
