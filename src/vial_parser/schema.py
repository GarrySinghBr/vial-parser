"""The output contract: what `vial_parser.parse()` returns, as JSON.

This is the boundary between the parser and anything that uses it (the Vial
app, scripts, the eval harness). Every field is versioned through
SCHEMA_VERSION: add fields freely in a minor bump, but renaming or removing
one is a major bump, because consumers read this format directly.

Each observation carries two layers:

- `raw`: exactly what the report printed, untouched. Never rewritten after
  extraction, so normalization can be improved later and re-run over old
  reports without re-parsing the PDFs.
- the normalized fields (`analyte_id`, `value`, `unit`, `ref_low`, ...):
  the parser's best interpretation, which a person may correct.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0"


class BBox(BaseModel):
    """Position on a page, in PDF points from the top-left corner."""

    x0: float
    top: float
    x1: float
    bottom: float


class Provenance(BaseModel):
    """Where on the source document a value was read from, so a review UI can
    highlight it and the LLM extractor's output can be checked against it."""

    page: int = Field(description="0-based page index")
    bbox: Optional[BBox] = None


class RawFields(BaseModel):
    """The observation as printed, before any interpretation."""

    name: str = Field(description="Analyte name as printed, wrapped lines joined")
    value: str
    unit: Optional[str] = None
    reference_range: Optional[str] = None
    flag: Optional[str] = None


class Issue(BaseModel):
    """A reason this observation might be wrong. Anything with issues should
    be shown to a person before it's trusted."""

    code: str = Field(description="Stable machine-readable code, e.g. 'unknown_analyte'")
    message: str


class Observation(BaseModel):
    # Normalized identity
    analyte_id: Optional[str] = Field(
        None, description="Vial's stable analyte id (e.g. 'ferritin'), None if unrecognized"
    )
    loinc: Optional[str] = Field(None, description="LOINC code when known for this analyte and unit")
    display_name: str = Field(description="Canonical name if recognized, else the cleaned printed name")

    # Normalized value
    value: Optional[float] = Field(None, description="Numeric value, None for qualitative results")
    value_text: str = Field(description="Value as text, e.g. '5.5', 'NEGATIVE'")
    comparator: Optional[Literal["<", "<=", ">", ">="]] = None
    unit: Optional[str] = Field(None, description="Canonical (UCUM-style) unit")

    # Reference range
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    ref_text: Optional[str] = None

    flag: Optional[Literal["H", "L", "HH", "LL", "A"]] = Field(
        None, description="H/L = high/low, HH/LL = critical, A = abnormal (non-numeric)"
    )

    # Context from the report's structure
    panel: Optional[str] = None
    group: Optional[str] = None
    notes: Optional[str] = Field(None, description="Interpretive comments the lab printed for this result")

    raw: RawFields
    provenance: Optional[Provenance] = None
    confidence: float = Field(1.0, ge=0.0, le=1.0)
    issues: list[Issue] = Field(default_factory=list)

    @property
    def needs_review(self) -> bool:
        return bool(self.issues) or self.confidence < 0.8


class ReportMeta(BaseModel):
    collected_on: Optional[str] = Field(None, description="ISO date (YYYY-MM-DD)")
    requested_on: Optional[str] = None
    reported_on: Optional[str] = None
    ordering_physician: Optional[str] = None
    lab: Optional[str] = Field(None, description="Lab or report format, if identified")
    locale: Optional[str] = Field(None, description="BCP 47 locale of the report, e.g. 'en-CA'")


class ParserInfo(BaseModel):
    version: str
    extractor: str = Field(description="Id of the extractor that produced this report")
    extractor_score: float = Field(description="How confident detection was that this extractor fits")


class LabReport(BaseModel):
    schema_version: str = SCHEMA_VERSION
    meta: ReportMeta
    panels: list[str] = Field(default_factory=list)
    observations: list[Observation] = Field(default_factory=list)
    parser: ParserInfo
