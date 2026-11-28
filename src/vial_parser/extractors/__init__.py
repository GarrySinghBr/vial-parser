"""Extractor registry. Add a new lab format by writing an Extractor subclass
and listing it here; `pick()` chooses whichever scores highest on a document."""

from __future__ import annotations

from ..document import Document
from .base import Extractor, NoResultsError, RawObservation, RawReport
from .gdml_ontario import GdmlOntarioExtractor
from .generic_table import GenericTableExtractor

# Templates score up to 1.0 on their own layouts; the generic table extractor
# caps its score below that, so it only wins when no template recognizes the
# report.
EXTRACTORS: list[Extractor] = [
    GdmlOntarioExtractor(),
    GenericTableExtractor(),
]

# Below this score no extractor is trusted, and the report is rejected.
MIN_SCORE = 0.5


def get(extractor_id: str) -> Extractor:
    for e in EXTRACTORS:
        if e.id == extractor_id:
            return e
    raise KeyError(f"unknown extractor {extractor_id!r}; known: {[e.id for e in EXTRACTORS]}")


def rank(doc: Document) -> list[tuple[float, Extractor]]:
    return sorted(((e.detect(doc), e) for e in EXTRACTORS), key=lambda t: t[0], reverse=True)


def pick(doc: Document) -> tuple[float, Extractor]:
    score, extractor = rank(doc)[0]
    if score < MIN_SCORE:
        raise NoResultsError(
            f"no extractor recognizes this report (best: {extractor.id} at {score:.2f}): "
            "no known template matches and no result-table header was found"
        )
    return score, extractor


__all__ = [
    "EXTRACTORS",
    "Extractor",
    "NoResultsError",
    "RawObservation",
    "RawReport",
    "get",
    "pick",
    "rank",
]
