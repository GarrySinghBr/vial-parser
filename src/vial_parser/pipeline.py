"""document -> extractor -> normalizer -> LabReport."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from . import extractors
from .document import Document, load_pdf
from .extractors import NoResultsError
from .normalize import normalize_meta, normalize_observation
from .schema import LabReport, ParserInfo


def parse_document(doc: Document, extractor_id: Optional[str] = None) -> LabReport:
    from . import __version__

    if doc.kind == "pdf_scanned":
        raise NoResultsError("this PDF has no text layer (a scan or photo); OCR isn't supported yet")
    if extractor_id:
        extractor = extractors.get(extractor_id)
        score = extractor.detect(doc)
    else:
        score, extractor = extractors.pick(doc)

    raw = extractor.extract(doc)
    return LabReport(
        meta=normalize_meta(raw),
        panels=raw.panels,
        observations=[normalize_observation(o, raw.locale) for o in raw.observations],
        parser=ParserInfo(version=__version__, extractor=extractor.id, extractor_score=round(score, 3)),
    )


def parse(path: str | Path, extractor_id: Optional[str] = None) -> LabReport:
    """Parse a lab report file into a LabReport."""
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"unsupported file type {path.suffix!r}; only PDFs are supported so far")
    return parse_document(load_pdf(path), extractor_id)
