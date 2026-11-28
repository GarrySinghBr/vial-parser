"""The extractor interface.

An extractor's only job is layout: find the rows of a report and return what
each one printed (RawObservation). It does not decide what an analyte is,
convert units or parse reference ranges into numbers. That's the shared
normalizer's job, so every extractor (templates, the generic table reader,
an LLM) gets the same interpretation for free.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional

from ..document import Document
from ..schema import BBox


@dataclass
class RawObservation:
    name: str  # cleaned display name (wraps joined, group prefixes removed)
    raw_name: str  # name text as printed
    value: str
    unit: Optional[str] = None
    reference_range: Optional[str] = None  # range text without the unit, e.g. "60 - 110", "M: >=1.00"
    flag: Optional[str] = None
    panel: Optional[str] = None
    group: Optional[str] = None
    notes: Optional[str] = None
    page: int = 0
    bbox: Optional[BBox] = None
    # The extractor's own certainty about the row's *layout* (not its meaning).
    confidence: float = 1.0


@dataclass
class RawReport:
    observations: list[RawObservation] = field(default_factory=list)
    panels: list[str] = field(default_factory=list)
    collected_on: Optional[str] = None  # dates exactly as printed
    requested_on: Optional[str] = None
    reported_on: Optional[str] = None
    ordering_physician: Optional[str] = None
    date_formats: list[str] = field(default_factory=list)  # strptime hints, tried first
    locale: Optional[str] = None
    lab: Optional[str] = None


class NoResultsError(ValueError):
    pass


class Extractor(ABC):
    id: str
    description: str

    @abstractmethod
    def detect(self, doc: Document) -> float:
        """0..1: how sure this extractor is that it understands `doc`'s layout."""

    @abstractmethod
    def extract(self, doc: Document) -> RawReport:
        """Raises NoResultsError if no results could be found."""
