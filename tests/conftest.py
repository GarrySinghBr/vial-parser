from pathlib import Path

import pytest

PRIVATE_CORPUS = Path(__file__).resolve().parent.parent / "corpus" / "private"


@pytest.fixture()
def private_report():
    """Path to a real report in the gitignored private corpus; tests that need
    one are skipped on machines (and CI) that don't have it."""

    def get(name: str) -> Path:
        path = PRIVATE_CORPUS / name
        if not path.exists():
            pytest.skip(f"private sample {name} not present")
        return path

    return get
