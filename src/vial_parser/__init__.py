"""vial-parser: turn lab report PDFs into structured, normalized results."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("vial-parser")
except PackageNotFoundError:  # running from a source checkout without install
    __version__ = "0.0.0"

from .extractors import NoResultsError  # noqa: E402
from .pipeline import parse, parse_document  # noqa: E402
from .schema import SCHEMA_VERSION, LabReport, Observation  # noqa: E402

__all__ = ["SCHEMA_VERSION", "LabReport", "NoResultsError", "Observation", "parse", "parse_document"]
