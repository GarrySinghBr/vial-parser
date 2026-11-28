"""The generic table extractor's building blocks, on hand-built documents."""

import pytest

from vial_parser import NoResultsError, parse_document
from vial_parser.document import Document, Page, Word
from vial_parser.extractors import generic_table as g


def _word(text, x0, top, size=9.0, bold=False, page=0):
    width = 5.0 * len(text)
    return Word(
        text=text,
        x0=x0,
        x1=x0 + width,
        top=top,
        bottom=top + size,
        page=page,
        fontname="Helvetica-Bold" if bold else "Helvetica",
        size=size,
    )


def _line(*cells, top, bold=False):
    """cells: (x0, 'text with spaces'), each word placed 5pt per character apart."""
    words = []
    for x0, text in cells:
        x = x0
        for part in text.split():
            words.append(_word(part, x, top, bold=bold))
            x += 5.0 * len(part) + 3
    return words


def _doc(*lines):
    return Document(pages=[Page(index=0, width=612, height=792, words=[w for ln in lines for w in ln])])


HEADER = _line(
    (40, "Test"), (230, "Result"), (290, "Flag"), (335, "Units"), (420, "Reference Interval"), top=100
)


def test_reads_rows_by_column():
    doc = _doc(
        HEADER,
        _line((40, "Chemistry"), top=120, bold=True),
        _line((50, "Glucose"), (230, "105"), (290, "High"), (335, "mg/dL"), (420, "65-99"), top=135),
        _line((50, "Sodium"), (230, "140"), (335, "mmol/L"), (420, "134-144"), top=150),
    )
    report = parse_document(doc, "generic_table")
    glucose, sodium = report.observations
    assert (glucose.raw.name, glucose.value, glucose.unit, glucose.flag) == ("Glucose", 105.0, "mg/dL", "H")
    assert (glucose.ref_low, glucose.ref_high, glucose.panel) == (65.0, 99.0, "Chemistry")
    assert (sodium.value, sodium.flag) == (140.0, None)


def test_comment_lines_attach_to_the_result_above_and_footers_do_not():
    doc = _doc(
        HEADER,
        _line((50, "Glucose"), (230, "105"), (335, "mg/dL"), (420, "65-99"), top=135),
        _line((60, "Fasting status was not recorded."), top=146),
        _line((40, "This report is for testing only."), top=700),
    )
    (glucose,) = parse_document(doc, "generic_table").observations
    assert glucose.notes == "Fasting status was not recorded."


def test_header_split_over_two_lines():
    header = _line((40, "NAME"), (164, "RESULT"), (370, "REF RANGE"), (455, "ALERT"), top=100)
    units = _line((372, "(UNITS)"), top=111)
    found = g._find_header(g._lines(_doc(header, units)))
    assert [role for role, _ in found.columns] == ["name", "result", "ref", "flag"]


@pytest.mark.parametrize(
    "tokens, value, flag",
    [
        (["226", "+"], "226", "+"),
        (["<", "0.5"], "<0.5", None),
        (["0,102", "-"], "0,102", "-"),
        (["5.4", "H"], "5.4", "H"),
        (["see", "comment"], None, None),
        (["12", "hours", "fasting"], None, None),
    ],
)
def test_split_result(tokens, value, flag):
    assert g._split_result(tokens) == (value, flag)


def test_split_combined_range_and_units_dedupes_unit_notations():
    assert g._split_ref(["3.2", "-", "9.4", "x10E9/L", "10*9/L"]) == ("3.2 - 9.4", "x10E9/L")
    assert g._split_ref(["65-99", "mg/dL"]) == ("65-99", "mg/dL")


def test_numeric_date_order_is_inferred_from_the_dates_themselves():
    assert g._date_formats([("25/03/2024", "slash")], "en-US")[0] == "%d/%m/%Y"
    assert g._date_formats([("03/25/2024", "slash")], None)[0] == "%m/%d/%Y"
    # Ambiguous dates fall back to the locale.
    assert g._date_formats([("03/04/2024", "slash")], "en-US")[0] == "%m/%d/%Y"
    assert g._date_formats([("03/04/2024", "slash")], "en")[0] == "%d/%m/%Y"


def test_metadata_labels():
    doc = _doc(
        _line((40, "Sample Lab"), top=40),
        _line((40, "Sample taken: 18-Jun-2021 09:14"), (330, "Authorised: 22-Jun-2021"), top=60),
        HEADER,
        _line((50, "Glucose"), (230, "105"), (335, "mg/dL"), (420, "65-99"), top=135),
    )
    meta = parse_document(doc, "generic_table").meta
    assert (meta.collected_on, meta.reported_on) == ("2021-06-18", "2021-06-22")


def test_no_header_means_not_detected():
    doc = _doc(_line((50, "Glucose"), (230, "105"), top=135))
    assert g.GenericTableExtractor().detect(doc) == 0.0
    with pytest.raises(NoResultsError):
        parse_document(doc)
