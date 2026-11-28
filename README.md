# vial-parser

[![CI](https://github.com/GarrySinghBr/vial-parser/actions/workflows/ci.yml/badge.svg)](https://github.com/GarrySinghBr/vial-parser/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

Lab report PDF extraction engine with LOINC and UCUM normalization.

Every lab prints results differently: different layouts, analyte names, units, reference-range notation, date formats and languages. vial-parser reads a report and returns one consistent JSON format. Each result is mapped to a canonical analyte, carries its source position on the page, and has a confidence score and a list of anything that needs a human to check it.

It is the parsing engine behind [Vial](https://github.com/GarrySinghBr/vial), and is usable on its own.

> **Status: early development (0.x).** One lab format is supported so far. The output schema is versioned, but may still change before 1.0.

## Contents

- [Features](#features)
- [Installation](#installation)
- [Usage](#usage)
- [Output format](#output-format)
- [Supported formats](#supported-formats)
- [How it works](#how-it-works)
- [Measuring accuracy](#measuring-accuracy)
- [Privacy](#privacy)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Features

- **Layout-aware extraction.** Tables are rebuilt from word positions, not raw text, so comment paragraphs, wrapped names and page breaks don't corrupt results.
- **Pluggable extractors.** Each lab format is a self-contained extractor; the best match is picked automatically.
- **Shared normalization.** Analyte names are matched to a canonical catalog (with LOINC codes where known), units are canonicalized to UCUM-style codes, and ranges, comparators, flags and dates are parsed consistently for every format.
- **Two layers per result.** The raw printed text is kept beside the normalized interpretation, so normalization can improve without re-parsing documents.
- **Provenance and review signals.** Every result records its page and bounding box, a confidence score and machine-readable issues (`unknown_analyte`, `implausible_value`, `sex_specific_range`, ...).
- **Evaluation harness.** Score the parser against a corpus of reports with expected answers.
- **Synthetic test reports.** Generate reports in several regional layouts with exact expected answers, so accuracy can be measured without anyone's real data.

## Installation

Requires Python 3.11 or later.

```bash
pip install "git+https://github.com/GarrySinghBr/vial-parser@v0.1.0"
```

For development:

```bash
git clone https://github.com/GarrySinghBr/vial-parser.git
cd vial-parser
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Usage

### Command line

```bash
vial-parser parse report.pdf --pretty     # print the parsed report as JSON
vial-parser extractors                    # list supported formats
vial-parser schema                        # print the output JSON Schema
vial-parser eval corpus/                  # score against expected answers
vial-parser snapshot report.pdf           # draft an expected-answers file
vial-parser synth out/ --count 20         # generate synthetic reports
```

The `synth` command needs the optional `synth` extra: `pip install "vial-parser[synth] @ git+https://github.com/GarrySinghBr/vial-parser"`.

### Python

```python
from vial_parser import parse

report = parse("report.pdf")

print(report.meta.collected_on)
for obs in report.observations:
    print(obs.display_name, obs.value, obs.unit, obs.ref_low, obs.ref_high, obs.flag)
    if obs.needs_review:
        print("  check:", [issue.code for issue in obs.issues])
```

## Output format

`parse()` returns a `LabReport` ([`schema.py`](src/vial_parser/schema.py)). An abbreviated example, with illustrative values:

```json
{
  "schema_version": "1.0",
  "meta": { "collected_on": "2025-01-15", "lab": "GDML", "locale": "en-CA" },
  "panels": ["CHEMISTRY", "HEMATOLOGY"],
  "observations": [
    {
      "analyte_id": "ferritin",
      "loinc": "2276-4",
      "display_name": "Ferritin",
      "value": 120.0,
      "value_text": "120",
      "unit": "ug/L",
      "ref_low": 30.0,
      "ref_high": 334.0,
      "flag": null,
      "panel": "CHEMISTRY",
      "raw": { "name": "FERRITIN", "value": "120", "unit": "ug/L", "reference_range": "30 - 334" },
      "provenance": { "page": 0, "bbox": { "x0": 182.1, "top": 402.6, "x1": 196.4, "bottom": 411.2 } },
      "confidence": 1.0,
      "issues": []
    }
  ],
  "parser": { "version": "0.1.0", "extractor": "gdml_ontario", "extractor_score": 1.0 }
}
```

Values are reported in the unit the lab printed. Use `vial_parser.normalize.units.convert()` to convert between units for a given analyte, for example glucose from mg/dL to mmol/L.

The `schema_version` follows semantic versioning: new fields are a minor change, and renamed or removed fields are a major change.

## Supported formats

| Extractor | Handles | Region |
|---|---|---|
| `gdml_ontario` | GDML (OHIP) reports | Ontario, Canada |
| `generic_table` | Any report with a result-table header row in English, German or French, such as *Test / Result / Units / Reference Interval* | Any |

Templates are tried first. The generic extractor is a fallback: it reads one result per row and doesn't handle names or units wrapped over several lines, so its results carry lower confidence.

Adding a format is described in [docs/adding-a-lab-format.md](docs/adding-a-lab-format.md). Requests for new formats are welcome as [issues](https://github.com/GarrySinghBr/vial-parser/issues/new/choose).

## How it works

```
PDF ──▶ Document ──▶ Extractor ──▶ Normalizer ──▶ LabReport
        positioned    layout:        meaning: analyte,
        words         rows and       value, unit, range,
                      columns        flag, date, issues
```

1. **Document.** The input is loaded into pages of positioned words. Extractors never touch the PDF library directly, so OCR output can feed the same pipeline later.
2. **Extractor.** Each registered extractor scores how well it recognizes the document; the best one rebuilds the result table and returns the raw printed rows.
3. **Normalizer.** Shared by all extractors: resolves the analyte, parses the value, range, flag and dates for the report's locale, and records anything doubtful as an issue rather than guessing.

See [docs/architecture.md](docs/architecture.md) for the design and planned stages.

## Measuring accuracy

A corpus is a folder of `<name>.pdf` files, each next to a `<name>.expected.json` with the correct answers (format in [corpus/README.md](corpus/README.md)).

```bash
vial-parser eval corpus/ -v
```

```
document                  found     fields    extra
gdml-ontario-a.pdf         25/25    100.0%      0
gdml-ontario-b.pdf         35/35    100.0%      0

total: 100.0% of results found, 100.0% of fields correct
```

`--min-accuracy 0.98` makes the command exit non-zero below a threshold, for use in CI.

### Synthetic reports

Real reports can't be shared, so the generator produces reports in several regional layouts, filled with random but plausible values, each with an exact expected-answers file. Output is deterministic for a given seed.

| Style | Modelled on | Units | Notation |
|---|---|---|---|
| `ontario_grid` | Ontario NAME / RESULT / REF RANGE / ALERT reports | SI | `Mon/DD/YYYY`, wrapped names, group headers, comments |
| `us_columns` | US Test / Result / Flag / Units / Reference Interval reports | Conventional | `MM/DD/YYYY`, `High`/`Low` flags, `0-44` and `>39` ranges |
| `de_befund` | German *Laborbefund* | Conventional | German names, decimal commas, `DD.MM.YYYY`, `+`/`-` flags |
| `uk_hospital` | UK hospital pathology reports | SI, HbA1c in mmol/mol | British names, right-aligned results, bracketed ranges, `DD-Mon-YYYY` |

`uk_hospital` was written after the generic table extractor and is used as a held-out check that the extractor generalizes beyond the layouts it was developed against.

```bash
vial-parser synth corpus/synthetic --count 50
vial-parser eval corpus/synthetic
```

All lab names, patients and physicians in generated reports are fictional, and every page is marked as a synthetic test report.

## Privacy

Lab reports contain personal health information. vial-parser runs entirely locally and makes no network calls.

**Never commit a real lab report, or values copied from one, to this repository, and never attach one to an issue.** Real reports belong in `corpus/private/`, which is gitignored; tests that use them are skipped when it is empty. See [SECURITY.md](SECURITY.md).

## Roadmap

- [x] Document model, extractor interface and output schema
- [x] GDML Ontario extractor
- [x] Normalizer: analyte catalog, units, ranges, flags, dates
- [x] Evaluation harness
- [x] Synthetic report generator for test data across layouts and locales
- [x] Generic table extractor for unknown layouts
- [ ] Wrapped names and units in the generic table extractor
- [ ] OCR for scanned reports and photos
- [ ] Optional LLM fallback, with every value checked against the source text
- [ ] Extractor drafts generated from reviewed corrections
- [ ] Additional formats (LifeLabs, Dynacare, Quest, Labcorp, ...)
- [ ] FHIR export

## Contributing

Contributions are welcome, especially support for new lab formats. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first, and the [privacy rules](#privacy) above.

## Disclaimer

vial-parser extracts data; it does not interpret it. It is not a medical device and must not be used for diagnosis or treatment decisions. Always check parsed values against the original report.

## License

[MIT](LICENSE)
