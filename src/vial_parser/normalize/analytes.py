"""Map a printed analyte name to a canonical analyte."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from typing import Optional


@dataclass(frozen=True)
class Analyte:
    id: str
    name: str
    aliases: tuple[str, ...]
    unit: Optional[str]
    loinc: Optional[str]
    plausible: Optional[tuple[float, float]]


def match_key(name: str) -> str:
    """Case, punctuation and spacing-insensitive key: 'LDL CHOLESTEROL CALC.'
    and 'ldl-cholesterol (calc)' both become 'LDLCHOLESTEROLCALC'. Letters
    outside ASCII are kept, so 'Hämoglobin' stays distinct from 'Hmoglobin'."""
    return re.sub(r"[\W_]", "", name.upper())


@lru_cache(maxsize=1)
def catalog() -> dict[str, Analyte]:
    raw = json.loads(resources.files("vial_parser.data").joinpath("analytes.json").read_text("utf-8"))
    out: dict[str, Analyte] = {}
    for a in raw["analytes"]:
        out[a["id"]] = Analyte(
            id=a["id"],
            name=a["name"],
            aliases=tuple(a.get("aliases", [])),
            unit=a.get("unit"),
            loinc=a.get("loinc"),
            plausible=tuple(a["plausible"]) if a.get("plausible") else None,
        )
    return out


@lru_cache(maxsize=1)
def _index() -> dict[str, str]:
    index: dict[str, str] = {}
    for a in catalog().values():
        for label in (a.id, a.name, *a.aliases):
            key = match_key(label)
            if key in index and index[key] != a.id:
                raise ValueError(f"alias {label!r} maps to both {index[key]!r} and {a.id!r}")
            index[key] = a.id
    return index


# Specimen words some labs put around a test name ("Serum ferritin",
# "Ferritin, plasma", "S-Ferritin"). Removing them never changes which test
# it is. Urine is deliberately not listed: a urine result is a different test.
_SPECIMEN_PREFIX = re.compile(r"^(?:serum|plasma|whole blood|blood|[spb])\s*[-:,]?\s+|^[spb]-", re.I)
_SPECIMEN_SUFFIX = re.compile(r"\s*(?:,\s*|\()\s*(?:serum|plasma|whole blood|blood)\s*\)?$", re.I)


def resolve(name: str) -> Optional[Analyte]:
    candidates = [name]
    stripped = _SPECIMEN_SUFFIX.sub("", _SPECIMEN_PREFIX.sub("", name.strip()))
    if stripped and stripped != name:
        candidates.append(stripped)
    for candidate in candidates:
        analyte_id = _index().get(match_key(candidate))
        if analyte_id:
            return catalog()[analyte_id]
    return None
