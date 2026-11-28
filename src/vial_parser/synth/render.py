"""A thin page writer over reportlab, measuring y from the top of the page
like pdfplumber does, with automatic page breaks."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.pdfgen import canvas
except ImportError as e:  # pragma: no cover - exercised only without the extra installed
    raise ImportError(
        "the synthetic report generator needs reportlab: pip install 'vial-parser[synth]'"
    ) from e

REGULAR = "Helvetica"
BOLD = "Helvetica-Bold"


class PageWriter:
    def __init__(
        self,
        path: Path,
        *,
        top: float = 50,
        bottom: float = 60,
        on_new_page: Optional[Callable[["PageWriter"], None]] = None,
        footer: Optional[Callable[["PageWriter"], None]] = None,
        title: str = "Synthetic lab report",
    ):
        self.width, self.height = letter
        self.c = canvas.Canvas(str(path), pagesize=letter, invariant=1)
        self.c.setTitle(title)
        self.c.setAuthor("vial-parser synthetic generator")
        self.top = top
        self.bottom = bottom
        self.y = top  # distance from the top of the page
        self.page = 1
        self._on_new_page = on_new_page
        self._footer = footer

    def text(self, x: float, s: str, *, size: float = 9, bold: bool = False, y: Optional[float] = None):
        self.c.setFont(BOLD if bold else REGULAR, size)
        # reportlab places text by its baseline from the bottom of the page.
        self.c.drawString(x, self.height - (self.y if y is None else y) - size, s)

    def advance(self, dy: float):
        self.y += dy

    def ensure(self, needed: float):
        """Start a new page if `needed` points don't fit above the bottom margin."""
        if self.y + needed > self.height - self.bottom:
            self.new_page()

    def new_page(self):
        if self._footer:
            self._footer(self)
        self.c.showPage()
        self.page += 1
        self.y = self.top
        if self._on_new_page:
            self._on_new_page(self)

    def line(self, x0: float, x1: float, *, width: float = 0.5):
        self.c.setLineWidth(width)
        y = self.height - self.y
        self.c.line(x0, y, x1, y)

    def finish(self):
        if self._footer:
            self._footer(self)
        self.c.save()


def text_width(s: str, size: float, bold: bool = False) -> float:
    return stringWidth(s, BOLD if bold else REGULAR, size)


def wrap(s: str, max_width: float, size: float, bold: bool = False) -> list[str]:
    """Split at spaces so each line fits in max_width."""
    lines: list[str] = []
    current = ""
    for word in s.split():
        candidate = f"{current} {word}".strip()
        if current and text_width(candidate, size, bold) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines
