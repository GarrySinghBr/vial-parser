# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.1] - 2026-11-28

### Added

- Unit conversions that differ only by scale now work for any analyte: mass concentrations (g/dL, mg/dL, ng/mL, pg/mL, ...), molar concentrations (mmol/L, umol/L, ...) and cell counts per litre or microlitre (x10E3/uL to 10*9/L).
- Cell counts per microlitre are canonicalized (`x10E3/uL` to `10*3/uL`), and hematocrit converts between % and L/L.

## [0.2.0] - 2026-11-28

### Added

- `generic_table` extractor: reads any report with a result-table header row in English, German or French, as a fallback when no template matches. Handles headers split over several lines, flags printed beside the value, comments under a result, and infers locale and numeric date order.
- Synthetic report generator (`vial_parser.synth`, `vial-parser synth`) with four layout styles: `ontario_grid`, `us_columns`, `de_befund` and the held-out `uk_hospital`. Each report comes with an exact expected-answers file. Requires the new `synth` extra.
- `vial-parser eval` scores `analyte_id`, and report dates (`collected_on`, `requested_on`, `reported_on`), when an expected-answers file includes them.
- German, US and British name variants in the analyte catalog, and matching that ignores specimen words ("Serum ferritin", "Ferritin, plasma", "S-Ferritin").

### Fixed

- `gdml_ontario`: the wrapped last line of a result name directly above a panel heading (for example "BILIRUBIN" / "TOTAL") was mistaken for the panel heading.
- Analyte name matching kept only ASCII letters, so names such as "Hämoglobin" lost characters before matching.

## [0.1.0] - 2026-11-28

### Added

- Format-independent document model of positioned words, loaded from text PDFs.
- Extractor interface and registry with automatic format detection.
- `gdml_ontario` extractor for GDML (Ontario) reports.
- Shared normalizer: analyte catalog with LOINC codes where known, UCUM-style unit canonicalization, per-analyte unit conversion, and parsing of values, reference ranges, flags and dates with locale-aware decimals.
- Review signals: per-result confidence, source position and issues.
- Versioned output schema (`schema_version` 1.0), exportable as JSON Schema.
- `vial-parser` CLI with `parse`, `eval`, `snapshot`, `schema` and `extractors` commands.
- Evaluation harness that scores parsing against expected-answer files.

[Unreleased]: https://github.com/GarrySinghBr/vial-parser/compare/v0.2.1...HEAD
[0.2.1]: https://github.com/GarrySinghBr/vial-parser/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/GarrySinghBr/vial-parser/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/GarrySinghBr/vial-parser/releases/tag/v0.1.0
