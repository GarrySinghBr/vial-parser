"""The synthetic report generator, and the parser scored against its output."""

import json

import pytest

from vial_parser import NoResultsError, parse
from vial_parser.eval import expected_path, score_report
from vial_parser.normalize import analytes
from vial_parser.normalize.values import parse_range
from vial_parser.synth import build, generate, styles

pytest.importorskip("reportlab")

STYLES = styles()


@pytest.mark.parametrize("style", STYLES)
def test_generation_is_deterministic_per_seed(style):
    assert build(style, 7).expected() == build(style, 7).expected()
    assert build(style, 7).expected() != build(style, 8).expected()


def test_styles_do_not_share_data_for_the_same_seed():
    values = {s: [o["value"] for o in build(s, 3).expected()["observations"]] for s in STYLES}
    assert len({tuple(v) for v in values.values()}) == len(STYLES)


@pytest.mark.parametrize("style", STYLES)
def test_every_printed_name_resolves_to_its_analyte(style):
    for seed in range(15):
        for o in build(style, seed).expected()["observations"]:
            found = analytes.resolve(o["name"])
            assert found is not None and found.id == o["analyte_id"], o["name"]


@pytest.mark.parametrize("style", STYLES)
def test_flags_agree_with_ranges(style):
    for seed in range(15):
        for o in build(style, seed).expected()["observations"]:
            low, high, v = o["ref_low"], o["ref_high"], o["value"]
            if o["flag"] == "H":
                assert high is not None and v > high
            elif o["flag"] == "L":
                assert low is not None and v < low
            else:
                assert (low is None or v >= low) and (high is None or v <= high)


@pytest.mark.parametrize("style", STYLES)
def test_printed_ranges_parse_to_the_expected_bounds(style):
    report = build(style, 4)
    decimal_comma = report.locale.startswith("de")
    for panel in report.panels:
        for r in panel.rows:
            parsed = parse_range(r.range_text, decimal_comma)
            assert (parsed.low, parsed.high) == (r.ref_low, r.ref_high), r.range_text


@pytest.mark.parametrize("style", STYLES)
def test_writes_pdf_and_expected_answers(style, tmp_path):
    (pdf,) = generate(tmp_path, style, count=1, seed=11)
    assert pdf.exists() and pdf.stat().st_size > 1000
    expected = json.loads(expected_path(pdf).read_text("utf-8"))
    assert expected["observations"]


def test_ontario_extractor_reads_synthetic_ontario_reports_exactly(tmp_path):
    for pdf in generate(tmp_path, "ontario_grid", count=25, seed=100):
        s = score_report(parse(pdf), json.loads(expected_path(pdf).read_text("utf-8")))
        assert not s.missing and not s.extra and not s.mismatches, (
            pdf.name,
            s.missing,
            s.extra,
            s.mismatches,
        )


@pytest.mark.parametrize("style", [s for s in STYLES if s != "ontario_grid"])
@pytest.mark.xfail(raises=NoResultsError, strict=True, reason="no extractor for this layout yet")
def test_layouts_without_an_extractor_are_not_supported_yet(style, tmp_path):
    (pdf,) = generate(tmp_path, style, count=1)
    parse(pdf)
