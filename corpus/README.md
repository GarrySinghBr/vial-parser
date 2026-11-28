# Corpus

Test reports with known correct answers, used by `vial-parser eval` and the test suite.

## Layout

```
corpus/
├── private/      gitignored: real reports, never committed
└── synthetic/    generated reports with known answers (planned)
```

Each report is a `<name>.pdf` next to a `<name>.expected.json`.

## Expected-answers format

```json
{
  "observations": [
    { "name": "FERRITIN", "value": 120, "unit": "ug/L", "ref_low": 30, "ref_high": 334, "flag": null },
    { "name": "HEMOGLOBIN A1c", "value": 5.2, "unit": "%" },
    { "name": "URINE PROTEIN", "value": "NEGATIVE" }
  ]
}
```

- `name` is the analyte name as printed. Matching ignores case, spacing and punctuation.
- A numeric `value` is compared with the parsed number; a text `value` is compared with the printed text.
- Units are compared after canonicalization, so `x10E9/L` and `10*9/L` match.
- Fields that are left out are not scored.

Draft a file from the parser's output with `vial-parser snapshot <file>.pdf`, then check every value against the PDF before relying on it.

## Private reports

Real reports contain personal health information. Keep them only in `corpus/private/`, and never commit them or values copied from them. Tests that use them are skipped when the folder is empty, including in CI.
