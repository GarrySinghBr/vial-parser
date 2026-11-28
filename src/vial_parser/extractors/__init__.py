"""Extractor registry. Add a new lab format by writing an Extractor subclass
and listing it here; `pick()` chooses whichever scores highest on a document."""

from __future__ import annotations

from ..document import Document
from .base import Extractor, NoResultsError, RawObservation, RawReport
from .gdml_ontario import GdmlOntarioExtractor

EXTRACTORS: list[Extractor] = [
    GdmlOntarioExtractor(),
]

# Below this detection score no template is trusted; once a generic table
# extractor and an LLM fallback exist, they take over here.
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
            f"no extractor recognizes this report (best: {extractor.id} at {score:.2f}). "
            "Unknown formats need the generic or LLM extractor, which don't exist yet."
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
