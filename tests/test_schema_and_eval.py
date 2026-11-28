import json

from vial_parser.cli import main
from vial_parser.eval import score_report, snapshot
from vial_parser.extractors.base import RawObservation
from vial_parser.normalize import normalize_observation
from vial_parser.schema import SCHEMA_VERSION, LabReport, ParserInfo, ReportMeta


def _report(*raws):
    return LabReport(
        meta=ReportMeta(),
        observations=[normalize_observation(r) for r in raws],
        parser=ParserInfo(version="test", extractor="test", extractor_score=1.0),
    )


def _raw(name, value, unit=None, rng=None):
    return RawObservation(name=name, raw_name=name, value=value, unit=unit, reference_range=rng)


def test_report_round_trips_through_json():
    r = _report(_raw("FERRITIN", "120", "ug/L", "30 - 334"))
    again = LabReport.model_validate_json(r.model_dump_json())
    assert again == r and again.schema_version == SCHEMA_VERSION


def test_json_schema_is_exportable(capsys):
    assert main(["schema"]) == 0
    schema = json.loads(capsys.readouterr().out)
    assert "observations" in schema["properties"]


def test_score_counts_found_missing_extra_and_wrong_fields():
    r = _report(_raw("FERRITIN", "120", "ug/L", "30 - 334"), _raw("ALT", "25", "U/L", "<46"))
    expected = {
        "observations": [
            {"name": "Ferritin", "value": 120, "unit": "ug/L", "ref_low": 30},
            {"name": "AST", "value": 30},
        ]
    }
    s = score_report(r, expected)
    assert (s.expected, s.matched) == (2, 1)
    assert s.missing == ["AST"] and s.extra == ["ALT"]
    assert s.field_accuracy == 1.0


def test_score_reports_mismatched_fields():
    r = _report(_raw("FERRITIN", "120", "ug/L"))
    s = score_report(r, {"observations": [{"name": "FERRITIN", "value": 121, "unit": "ng/mL"}]})
    assert s.field_correct == 0 and len(s.mismatches) == 2


def test_snapshot_scores_perfectly_against_itself():
    r = _report(_raw("FERRITIN", "120", "ug/L", "30 - 334"), _raw("HbA1c", "NEGATIVE"))
    s = score_report(r, snapshot(r))
    assert s.recall == 1.0 and s.field_accuracy == 1.0
