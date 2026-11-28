# Adding a lab format

A new format is a new extractor: a class that recognizes one layout and returns its rows as printed. Normalization (analyte matching, units, ranges, flags, dates) is shared and needs no changes, apart from new catalog aliases.

## 1. Prepare samples without exposing anyone's data

You need at least two reports in the format, ideally with different sets of tests.

- Put real reports in `corpus/private/`. They never leave your machine.
- For anything committed, such as a public test fixture, recreate the layout with invented values or use a published sample report from the lab.

Name samples `<extractor-id>-<anything>.pdf`, for example `lifelabs-ontario-1.pdf`.

## 2. Inspect the layout

```python
from vial_parser.document import load_pdf

doc = load_pdf("corpus/private/lifelabs-ontario-1.pdf")
for line in doc.pages[0].lines():
    print([(w.text, round(w.x0), w.bold) for w in line])
```

Look for:

- the header row and column positions
- how panels and groups are marked (bold text, capitals, rules)
- where comments and footnotes appear
- how names, ranges and units wrap
- what repeats on every page (headers, footers, patient banners)
- the printed date format and the locale (decimal comma or period)

## 3. Write the extractor

Create `src/vial_parser/extractors/<id>.py`:

```python
from ..document import Document
from .base import Extractor, NoResultsError, RawObservation, RawReport


class LifelabsOntarioExtractor(Extractor):
    id = "lifelabs_ontario"
    description = "LifeLabs (Ontario) patient reports"

    def detect(self, doc: Document) -> float:
        # Return a score from 0 to 1 using stable, distinctive features of the
        # layout: header labels, lab name text, footer wording.
        ...

    def extract(self, doc: Document) -> RawReport:
        report = RawReport(date_formats=["%d-%b-%Y"], locale="en-CA", lab="LifeLabs")
        # Append one RawObservation per printed result, with the text exactly
        # as printed (cleaned of wrapping), plus page and bounding box.
        ...
        if not report.observations:
            raise NoResultsError("no results found")
        return report
```

Then register it in `src/vial_parser/extractors/__init__.py`.

Guidelines:

- Return printed text. Don't convert units or split ranges into numbers; the normalizer does that the same way for every format.
- Set `bbox` from the value's words so a review UI can highlight it.
- Lower `confidence` for rows that came from a less certain heuristic.
- Keep detection specific. A high score on another lab's report causes wrong results instead of a clean "unsupported format" error. Check that `detect` scores the existing samples of other formats low.
- Explain each heuristic in a comment, with the layout quirk it handles.

## 4. Add expected answers and measure

```bash
vial-parser snapshot corpus/private/lifelabs-ontario-1.pdf
```

This drafts `lifelabs-ontario-1.expected.json` from the parser's current output. **Check every value against the PDF and fix the file by hand**; it is only useful as ground truth once verified. Then:

```bash
vial-parser eval corpus/private -v
```

Iterate until every expected result is found with correct fields and there are no extra rows.

## 5. Extend the catalog

If results come back with `unknown_analyte`, add aliases (or new entries) to `src/vial_parser/data/analytes.json`. See the catalog rules in [CONTRIBUTING.md](../CONTRIBUTING.md#adding-to-the-analyte-catalog).

## 6. Test and document

- Add unit tests for the extractor's helpers that don't need a PDF.
- Add tests over the private corpus that skip when it is absent, following `tests/test_gdml_ontario.py`. They must not hardcode real values.
- Add the format to the table in the README and to `CHANGELOG.md`.
