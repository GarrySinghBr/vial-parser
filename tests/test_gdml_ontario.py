"""The GDML Ontario template.

Real reports contain personal health information, so they live only in the
gitignored corpus/private/ folder, along with their expected answers. The
tests against them are skipped wherever that folder is empty (including CI),
and they never hardcode a patient's values here: correctness is checked by
scoring against the private expected-answer files.
"""

import pytest

from vial_parser import NoResultsError, parse, parse_document
from vial_parser.document import Document, Page
from vial_parser.eval import expected_path, score_report
from vial_parser.extractors.gdml_ontario import clean_name, is_range_fragment, split_ref

from .conftest import PRIVATE_CORPUS

PRIVATE_GDML = sorted(PRIVATE_CORPUS.glob("gdml-ontario-*.pdf"))
# Lab-printed interpretive comment fragments; they must end up in notes, never as results.
COMMENT_SNIPPETS = ["CKD", "hematologic", "concomitant inflammation", "NON - DIABETIC"]


def _id(path):
    return path.stem


@pytest.fixture(params=PRIVATE_GDML or [None], ids=_id if PRIVATE_GDML else None)
def gdml_report(request):
    if request.param is None:
        pytest.skip("no private GDML sample reports present")
    return request.param


def test_matches_expected_answers_exactly(gdml_report):
    exp_file = expected_path(gdml_report)
    if not exp_file.exists():
        pytest.skip(f"{exp_file.name} not present")
    import json

    s = score_report(parse(gdml_report), json.loads(exp_file.read_text("utf-8")))
    assert not s.missing, s.missing
    assert not s.extra, s.extra
    assert not s.mismatches, s.mismatches


def test_generic_extractor_is_a_usable_fallback(gdml_report):
    """Without the template, the generic extractor should still recover most
    results. It can't handle this layout's wrapped names and units, which is
    why the template exists; this guards against the fallback regressing."""
    exp_file = expected_path(gdml_report)
    if not exp_file.exists():
        pytest.skip(f"{exp_file.name} not present")
    import json

    s = score_report(parse(gdml_report, "generic_table"), json.loads(exp_file.read_text("utf-8")))
    assert s.recall >= 0.55 and s.field_accuracy >= 0.85, (s.recall, s.field_accuracy)


def test_report_structure(gdml_report):
    r = parse(gdml_report)
    assert r.parser.extractor == "gdml_ontario"
    assert r.meta.lab == "GDML" and r.meta.locale == "en-CA"
    assert r.meta.collected_on is not None
    assert r.panels and all(p.isupper() for p in r.panels)
    for o in r.observations:
        assert o.provenance and o.provenance.bbox, f"{o.raw.name} has no source position"


def test_comments_become_notes_not_results(gdml_report):
    r = parse(gdml_report)
    names = " ".join(o.raw.name for o in r.observations)
    values = " ".join(o.value_text for o in r.observations)
    for snippet in COMMENT_SNIPPETS:
        assert snippet not in names and snippet not in values
    assert any(o.notes for o in r.observations)


def test_sign_off_and_group_headers_do_not_leak_into_notes(gdml_report):
    for o in parse(gdml_report).observations:
        assert "reviewed this file" not in (o.notes or "")
        assert "DIFFERENTIAL" not in (o.notes or "")


# --- layout helpers (no PDF needed) -----------------------------------------


def test_range_fragments_accept_ranges_and_units_reject_prose():
    assert is_range_fragment(["60", "-", "110", "umol/L"])
    assert is_range_fragment(["M:", "7.6", "-", "31.4", "nmol/L"])
    assert is_range_fragment(["x", "10E12/L"])
    assert is_range_fragment(["mL/min/", "1.73m**2"])
    assert not is_range_fragment(["LDL", "-", "C", "was"])
    assert not is_range_fragment(["Screening", "and", "Diagnosis:"])


def test_split_ref_dedupes_units_and_keeps_range_text():
    assert split_ref(["fL", "80", "-", "98", "fl"]) == ("80 - 98", "fl")
    assert split_ref(["M:", ">=1.00", "mmol/L", "mmol/L"]) == ("M: >=1.00", "mmol/L")
    assert split_ref(["mL/min/", "1.73m**2", ">=60."]) == (">=60", "mL/min/1.73m**2")


def test_clean_name():
    assert clean_name("NON-HDL- CHOLESTEROL (CALC") == "NON-HDL-CHOLESTEROL (CALC)"
    assert clean_name("  TC/HDL-C   RATIO ") == "TC/HDL-C RATIO"


def test_empty_document_is_rejected():
    with pytest.raises(NoResultsError):
        parse_document(Document(pages=[Page(index=0, width=612, height=792)]))
