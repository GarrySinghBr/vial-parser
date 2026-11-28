# Architecture

This document describes how vial-parser is structured, why, and where planned components fit.

## Goals

1. **Correct over complete.** A missing value is recoverable; a wrong value that looks right is not. Anything uncertain is reported as an issue for a person to check.
2. **Any lab, any region.** Adding a format should mean writing layout code only, never re-implementing units, ranges or analyte matching.
3. **Reproducible.** The raw printed text is always kept, so interpretation can improve and be re-run over old reports.
4. **Local by default.** No network access unless a user explicitly opts into a component that needs it.

## Pipeline

```
           ┌──────────────┐   ┌───────────────┐   ┌───────────────┐   ┌──────────────┐
 input ──▶ │   Document   │──▶│   Extractor   │──▶│  Normalizer   │──▶│  LabReport   │
           │  (document)  │   │ (extractors/) │   │ (normalize/)  │   │  (schema)    │
           └──────────────┘   └───────────────┘   └───────────────┘   └──────────────┘
            positioned          layout only:        meaning: analyte,    versioned JSON
            words, pages        RawObservation      value, unit, range,  contract
                                rows                flag, date, issues
```

Each stage has one responsibility and a typed boundary, so stages can be replaced independently.

### 1. Document (`document.py`)

Every input becomes a `Document`: pages of `Word`s, each with text, bounding box, font name and size. Text PDFs are loaded with pdfplumber. A PDF with almost no text layer is marked `pdf_scanned`.

Extractors depend only on this model, never on pdfplumber. When OCR is added, it produces the same `Word`s with boxes, and every layout-based extractor works on scans without changes.

### 2. Extractors (`extractors/`)

An extractor implements two methods:

- `detect(doc) -> float`: how confident it is that it understands this layout (0 to 1).
- `extract(doc) -> RawReport`: the result rows exactly as printed, plus panel names, printed dates, and hints such as the date format and locale.

The registry runs `detect` on every extractor and uses the highest scorer above a threshold. Extractors return printed text only (`"x10E9/L"`, `">=60"`, `"M: 7.6 - 31.4"`); they do not convert or interpret it.

Extractor kinds, all behind the same interface:

| Kind | Purpose | Status |
|---|---|---|
| Template | One known lab layout, deterministic and fast | `gdml_ontario` |
| Generic table | Reports with a recognizable result-table header but no template | `generic_table` |
| LLM | Fallback for anything else, opt-in | Planned |

The generic table extractor finds the header row by its vocabulary in English, German or French, merging header labels split over several lines, and takes each column's position from it. Rows are read by which column their words fall in; a value column may also carry the flag ("226 +"); bold lines with no value are panel headings; lines directly under a result are its comments. It infers the locale from the header language, decimal separators and units, and the order of numeric dates from the dates themselves where possible. It caps its detection score below a template's, so a matching template always wins, and gives its results a lower confidence.

Known limits: one result per row (no wrapped names or units), and reports with no header row at all.

The LLM extractor must **ground** every value: the returned value string has to appear in the document's words near the position it claims, or the row is rejected. This guards against invented values, the main risk of using a language model on health data.

### 3. Normalizer (`normalize/`)

Shared by every extractor:

| Module | Responsibility |
|---|---|
| `analytes.py` | Match printed names to the canonical catalog (`data/analytes.json`) by case-, spacing- and punctuation-insensitive alias matching |
| `units.py` | Canonicalize unit spellings to UCUM-style codes; convert between units using per-analyte factors |
| `values.py` | Parse values and comparators, reference ranges, flags and dates, with locale-aware decimal separators |
| `__init__.py` | Combine these into an `Observation`, record issues and compute confidence |

Rules the normalizer follows:

- It never invents data. If something can't be parsed, the field is left empty and an issue explains why.
- A LOINC code is attached only when the printed unit matches the property the code describes (mass vs molar concentration).
- Values stay in the printed unit; conversion is an explicit call.
- Ambiguous numeric dates (`03/04/2025`) are not guessed; an extractor must supply its lab's format.

### 4. Output schema (`schema.py`)

`LabReport` is the public contract, versioned by `SCHEMA_VERSION`. Each `Observation` holds:

- `raw`: the printed fields, never modified after extraction
- normalized fields: `analyte_id`, `loinc`, `value`, `unit`, `ref_low`, `ref_high`, `flag`, ...
- `provenance`: page and bounding box, for highlighting in a review UI
- `confidence` and `issues`: whether a person should check it

## Evaluation (`eval.py`)

Accuracy is measured, not assumed. A corpus pairs each report with an expected-answers file; `vial-parser eval` reports, per document, how many expected results were found, how many fields are correct, and any extra rows. Any change to an extractor or the normalizer should be checked against the corpus.

Corpus sources, in order of how much they can be shared:

1. **Synthetic reports** (`synth/`): generated in several regional layouts with random but plausible values, so the correct answers are known exactly. Each style chooses its own names, language, units, number and date notation, range notation and flags, and the Ontario style also reproduces structural quirks such as wrapped names, group headers, comment paragraphs and page breaks. Simulated scanning artefacts for OCR are planned.
2. **Public sample reports** published by labs and vendors, labelled by hand.
3. **Private real reports**, kept outside the repository and used only locally.

## Learning from corrections (planned)

When a person corrects a parsed result in an application such as Vial:

- a corrected analyte name becomes a new alias candidate for the catalog;
- a report from an unknown format, once fully reviewed, can produce a draft template extractor, so the next report from that lab is parsed deterministically without the LLM;
- with consent and after removing personal information, the reviewed report can become a corpus entry.

This lets the system rely less on the LLM fallback over time.

## Planned stages not yet built

- **OCR** for scans and photos, producing the standard `Document`.
- **Format fingerprinting** beyond keyword scoring: header structure, footer text and layout features.
- **Validation** across observations, such as white-cell differential percentages adding up to about 100%, or a flag that contradicts the range.
- **Cumulative reports**, where several collection dates are printed as columns.
- **Structured inputs** (FHIR, HL7, CSV) that bypass extraction and go straight to the normalizer.
