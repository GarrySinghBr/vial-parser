"""Turn an extractor's raw rows into normalized observations.

Shared by every extractor: this is where printed text gets meaning (which
analyte, what number, which unit, what range), and where anything doubtful
is recorded as an Issue instead of being silently guessed.
"""

from __future__ import annotations

from ..extractors.base import RawObservation, RawReport
from ..schema import Issue, Observation, Provenance, RawFields, ReportMeta
from . import analytes, units, values

# How much each issue lowers an observation's confidence.
_ISSUE_PENALTY = 0.2


def normalize_observation(raw: RawObservation, locale: str | None = None) -> Observation:
    decimal_comma = values.uses_decimal_comma(locale)
    issues: list[Issue] = []

    analyte = analytes.resolve(raw.name)
    if analyte is None:
        issues.append(Issue(code="unknown_analyte", message=f"{raw.name!r} isn't in the analyte catalog"))

    parsed = values.parse_value(raw.value, decimal_comma)
    if parsed.value is None:
        issues.append(Issue(code="non_numeric_value", message=f"value {raw.value!r} isn't a number"))

    unit = units.canonical_unit(raw.unit)
    if raw.unit and not units.is_known_unit(raw.unit):
        issues.append(Issue(code="unknown_unit", message=f"unit {raw.unit!r} isn't recognized"))

    rng = values.parse_range(raw.reference_range, decimal_comma)
    if rng.sex_specific:
        issues.append(Issue(code="sex_specific_range", message="several ranges by sex; used the first one"))

    flag, flag_ok = values.parse_flag(raw.flag)
    if not flag_ok:
        issues.append(Issue(code="unknown_flag", message=f"flag {raw.flag!r} isn't recognized"))

    if analyte and analyte.plausible and parsed.value is not None and unit == analyte.unit:
        lo, hi = analyte.plausible
        if not lo <= parsed.value <= hi:
            issues.append(
                Issue(
                    code="implausible_value",
                    message=f"{parsed.value} {unit} is outside what's physiologically possible ({lo}-{hi})",
                )
            )

    confidence = max(0.0, raw.confidence - _ISSUE_PENALTY * len(issues))
    return Observation(
        analyte_id=analyte.id if analyte else None,
        loinc=analyte.loinc if analyte and unit == analyte.unit else None,
        display_name=analyte.name if analyte else raw.name,
        value=parsed.value,
        value_text=parsed.text,
        comparator=parsed.comparator,
        unit=unit,
        ref_low=rng.low,
        ref_high=rng.high,
        ref_text=raw.reference_range,
        flag=flag,
        panel=raw.panel,
        group=raw.group,
        notes=raw.notes,
        raw=RawFields(
            name=raw.raw_name,
            value=raw.value,
            unit=raw.unit,
            reference_range=raw.reference_range,
            flag=raw.flag,
        ),
        provenance=Provenance(page=raw.page, bbox=raw.bbox),
        confidence=round(confidence, 3),
        issues=issues,
    )


def normalize_meta(raw: RawReport) -> ReportMeta:
    return ReportMeta(
        collected_on=values.parse_date(raw.collected_on, raw.date_formats),
        requested_on=values.parse_date(raw.requested_on, raw.date_formats),
        reported_on=values.parse_date(raw.reported_on, raw.date_formats),
        ordering_physician=raw.ordering_physician,
        lab=raw.lab,
        locale=raw.locale,
    )
