# Contributing to vial-parser

Thanks for your interest in improving vial-parser. This guide covers how to set up a development environment, the standards a change needs to meet, and how to add support for a new lab format.

## Ground rule: no personal health information

Lab reports identify real people. **Do not commit, attach or paste a real report, a screenshot of one, or values copied from one**, in code, tests, fixtures, issues or pull requests. This includes "just the numbers".

- Keep real reports in `corpus/private/`, which is gitignored.
- Public tests and fixtures use synthetic reports or invented values.
- If you need to show a layout problem, describe it, or recreate the layout with invented data.

Pull requests that contain personal health information will be closed, and the history rewritten if necessary.

## Development setup

```bash
git clone https://github.com/GarrySinghBr/vial-parser.git
cd vial-parser
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Run the checks that CI runs:

```bash
pytest
ruff check .
ruff format --check .
```

Tests that need real reports from `corpus/private/` are skipped automatically when the folder is empty.

## Making a change

1. For anything beyond a small fix, open an issue first so the approach can be agreed before you invest time.
2. Create a branch from `main`.
3. Keep each pull request focused on one change, with tests.
4. Update `CHANGELOG.md` under **Unreleased**.
5. Make sure `pytest`, `ruff check .` and `ruff format --check .` pass.

### Code standards

- Keep the layers separate. Extractors deal only with layout and return raw printed text; meaning (analyte, units, ranges, flags, dates) belongs in `normalize/`. See [docs/architecture.md](docs/architecture.md).
- Prefer recording an `Issue` over guessing. A wrong value that looks right is the worst possible outcome for this project.
- Comments explain *why* something is done, especially for layout heuristics, where the reason is rarely obvious from the code.
- Public behaviour changes need tests.

### Changing the output schema

The schema in `src/vial_parser/schema.py` is a public contract. Adding an optional field is a minor version change. Renaming, removing or changing the meaning of a field is a major change and needs an issue discussing it first. Update `SCHEMA_VERSION` accordingly.

### Adding to the analyte catalog

Entries live in `src/vial_parser/data/analytes.json`. When adding one:

- Use a lowercase `snake_case` id that won't need to change.
- Only set `loinc` when the code matches the property of `unit` (for example, molar vs mass concentration). Leave it `null` if you aren't sure.
- `plausible` is a physiologically possible range used to catch parsing errors, not a reference range.

## Adding a lab format

See [docs/adding-a-lab-format.md](docs/adding-a-lab-format.md).

## Commit messages

Use the imperative mood and describe the change, for example `Add LifeLabs extractor` or `Fix range parsing for "3.5 to 5.0"`.

## Code of conduct

This project follows the [Code of Conduct](CODE_OF_CONDUCT.md). By participating, you agree to uphold it.
