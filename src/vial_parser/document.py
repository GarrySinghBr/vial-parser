"""The format-independent document model every extractor works on.

Whatever the input (a text PDF today; OCR'd scans and photos later), it is
turned into pages of positioned words. Extractors never touch pdfplumber or
an OCR engine directly, so a scanned report can go through the same
layout-based extractors as a text PDF once OCR produces words with boxes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

# PDF icon glyphs (checkmarks, warning signs) live in the Unicode Private Use
# Area and carry no text meaning.
_PUA_RE = re.compile("[" + chr(0xE000) + "-" + chr(0xF8FF) + "]")


@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float
    page: int
    fontname: str = ""
    size: float = 0.0

    @property
    def bold(self) -> bool:
        return "bold" in self.fontname.lower()


@dataclass
class Page:
    index: int
    width: float
    height: float
    words: list[Word] = field(default_factory=list)

    def lines(self, tolerance: float = 1.0) -> list[list[Word]]:
        """Words grouped into visual lines (same rounded top), left to right."""
        by_top: dict[int, list[Word]] = {}
        for w in self.words:
            by_top.setdefault(round(w.top / tolerance), []).append(w)
        return [sorted(ws, key=lambda w: w.x0) for _, ws in sorted(by_top.items())]

    @property
    def text(self) -> str:
        return "\n".join(" ".join(w.text for w in line) for line in self.lines())


@dataclass
class Document:
    pages: list[Page]
    source: str | None = None
    kind: Literal["pdf_text", "pdf_scanned", "image"] = "pdf_text"

    @property
    def text(self) -> str:
        return "\n".join(p.text for p in self.pages)

    @property
    def word_count(self) -> int:
        return sum(len(p.words) for p in self.pages)


def load_pdf(path: str | Path) -> Document:
    import pdfplumber

    pages: list[Page] = []
    with pdfplumber.open(str(path)) as pdf:
        for i, page in enumerate(pdf.pages):
            words = []
            for w in page.extract_words(
                use_text_flow=False, keep_blank_chars=False, extra_attrs=["fontname", "size"]
            ):
                text = _PUA_RE.sub("", w["text"]).strip()
                if not text:
                    continue
                words.append(
                    Word(
                        text=text,
                        x0=w["x0"],
                        x1=w["x1"],
                        top=w["top"],
                        bottom=w["bottom"],
                        page=i,
                        fontname=w.get("fontname") or "",
                        size=w.get("size") or 0.0,
                    )
                )
            pages.append(Page(index=i, width=page.width, height=page.height, words=words))
    doc = Document(pages=pages, source=str(path))
    # A PDF with pages but (almost) no text layer is a scan; it needs OCR.
    if pages and doc.word_count < 5 * len(pages):
        doc.kind = "pdf_scanned"
    return doc
