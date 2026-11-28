# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Synthetic report generator (`vial_parser.synth`, `vial-parser synth`) with three layout styles: `ontario_grid`, `us_columns` and `de_befund`. Each report comes with an exact expected-answers file. Requires the new `synth` extra.
- `analyte_id` is scored by `vial-parser eval` when an expected-answers file includes it.
- German and US name variants in the analyte catalog.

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

[Unreleased]: https://github.com/GarrySinghBr/vial-parser/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/GarrySinghBr/vial-parser/releases/tag/v0.1.0
