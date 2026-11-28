"""Score the parser against a corpus of reports with hand-checked answers.

A corpus is a folder of `<name>.pdf` files, each next to a
`<name>.expected.json`:

    {
      "observations": [
        {"name": "FERRITIN", "value": 65, "unit": "ug/L", "ref_low": 30, "ref_high": 334, "flag": null}
      ]
    }

Expected observations are matched to parsed ones by printed name (case,
spacing and punctuation ignored). Any field left out of an expected
observation isn't scored.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .normalize.analytes import match_key
from .normalize.units import canonical_unit
from .pipeline import parse
from .schema import LabReport, Observation

SCORED_FIELDS = ("analyte_id", "value", "unit", "ref_low", "ref_high", "flag")
SCORED_META_FIELDS = ("collected_on", "requested_on", "reported_on")


@dataclass
class DocScore:
    name: str
    expected: int = 0
    matched: int = 0
    extra: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    field_total: int = 0
    field_correct: int = 0
    mismatches: list[str] = field(default_factory=list)
    error: str | None = None

    @property
    def recall(self) -> float:
        return self.matched / self.expected if self.expected else 0.0

    @property
    def field_accuracy(self) -> float:
        return self.field_correct / self.field_total if self.field_total else 0.0


def _field_value(obs: Observation, name: str, want: Any) -> Any:
    # A text expected value ("NEGATIVE") is compared with the printed text.
    if name == "value" and isinstance(want, str):
        return obs.value_text
    return getattr(obs, name)


def _equal(field_name: str, got: Any, want: Any) -> bool:
    if field_name == "unit":
        return canonical_unit(got) == canonical_unit(want)
    if isinstance(want, (int, float)) and isinstance(got, (int, float)):
        return abs(got - want) <= 1e-9 * max(1.0, abs(want))
    return got == want


def score_report(report: LabReport, expected: dict, name: str = "") -> DocScore:
    score = DocScore(name=name)
    by_key: dict[str, Observation] = {}
    for obs in report.observations:
        by_key.setdefault(match_key(obs.raw.name.split(":")[-1]), obs)
    seen: set[str] = set()
    for exp in expected.get("observations", []):
        score.expected += 1
        key = match_key(exp["name"])
        obs = by_key.get(key)
        if obs is None:
            score.missing.append(exp["name"])
            continue
        seen.add(key)
        score.matched += 1
        for f in SCORED_FIELDS:
            if f not in exp:
                continue
            score.field_total += 1
            got = _field_value(obs, f, exp[f])
            if _equal(f, got, exp[f]):
                score.field_correct += 1
            else:
                score.mismatches.append(f"{exp['name']}.{f}: got {got!r}, expected {exp[f]!r}")
    score.extra = [o.raw.name for k, o in by_key.items() if k not in seen]
    for f in SCORED_META_FIELDS:
        if f not in expected.get("meta", {}):
            continue
        score.field_total += 1
        got, want = getattr(report.meta, f), expected["meta"][f]
        if got == want:
            score.field_correct += 1
        else:
            score.mismatches.append(f"meta.{f}: got {got!r}, expected {want!r}")
    return score


def expected_path(pdf: Path) -> Path:
    return pdf.with_name(pdf.stem + ".expected.json")


def evaluate(corpus: Path) -> list[DocScore]:
    scores: list[DocScore] = []
    for pdf in sorted(corpus.rglob("*.pdf")):
        exp_file = expected_path(pdf)
        if not exp_file.exists():
            continue
        name = str(pdf.relative_to(corpus))
        try:
            report = parse(pdf)
        except Exception as e:  # a crash on one document shouldn't stop the run
            s = DocScore(name=name, error=f"{type(e).__name__}: {e}")
            s.expected = len(json.loads(exp_file.read_text("utf-8")).get("observations", []))
            scores.append(s)
            continue
        scores.append(score_report(report, json.loads(exp_file.read_text("utf-8")), name))
    return scores


def snapshot(report: LabReport) -> dict:
    """An expected-answers file drafted from the parser's own output. It must
    be checked by hand before it's used as ground truth."""
    return {
        "_comment": "Drafted by `vial-parser snapshot`. Check every value against the PDF before trusting it.",
        "observations": [
            {
                "name": o.raw.name.split(":")[-1].strip(),
                "value": o.value if o.value is not None else o.value_text,
                "unit": o.unit,
                "ref_low": o.ref_low,
                "ref_high": o.ref_high,
                "flag": o.flag,
            }
            for o in report.observations
        ],
    }
