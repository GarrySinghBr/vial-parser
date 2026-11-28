"""Synthetic lab report generator.

Produces PDFs in several regional layouts, filled with random but plausible
values, each with an exact expected-answers file. This gives a shareable
test corpus for any number of layouts without using anyone's real data.

    from vial_parser.synth import generate
    generate("corpus/synthetic", style="us_columns", count=20, seed=1)

Requires the `synth` extra (reportlab).
"""

from __future__ import annotations

import json
from pathlib import Path

from .model import SynthReport

__all__ = ["SynthReport", "build", "generate", "styles", "write"]


def styles() -> list[str]:
    from .styles import STYLES

    return list(STYLES)


def build(style: str, seed: int) -> SynthReport:
    from .styles import STYLES

    if style not in STYLES:
        raise KeyError(f"unknown style {style!r}; known: {sorted(STYLES)}")
    return STYLES[style].build(seed)


def write(report: SynthReport, out_dir: str | Path) -> Path:
    """Render `report` into out_dir as <style>-<seed>.pdf plus its expected answers."""
    from .styles import STYLES

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pdf = out / f"{report.style}-{report.seed:04d}.pdf"
    STYLES[report.style].render(report, pdf)
    pdf.with_name(pdf.stem + ".expected.json").write_text(
        json.dumps(report.expected(), indent=2, ensure_ascii=False) + "\n", "utf-8"
    )
    return pdf


def generate(out_dir: str | Path, style: str, count: int, seed: int = 0) -> list[Path]:
    """Write `count` reports of one style, with seeds seed..seed+count-1."""
    return [write(build(style, s), out_dir) for s in range(seed, seed + count)]
