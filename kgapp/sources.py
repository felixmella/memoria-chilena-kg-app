"""The corpus as stored: the 991 minisites of Memoria Chilena, collected on 2026-11-18.

Each minisite has a presentation (`<stem>.txt`, doc_id `<stem>`) and usually a chronology
(`<stem>_Chronology.txt`, doc_id `<stem>_Chronology`). The manifest gives each one's title,
URL on memoriachilena.gob.cl, epigraph and site notes (text the site shows apart from the
presentation). These copies are what every statement's offsets point into, whatever the site
publishes today.
"""

from __future__ import annotations

import json
import unicodedata
from functools import lru_cache

from . import config
from .texts import read_text

MANIFEST = config.CORPUS / "manifest.json"
TEXT_ROOT = config.CORPUS / "text"
ATTRIBUTION = {
    "author": "Memoria Chilena, Biblioteca Nacional de Chile",
    "license": "CC BY-SA 3.0",
    "license_url": "https://creativecommons.org/licenses/by-sa/3.0/deed.es",
}


def fold(text: str) -> str:
    """Lower case without accents, for accent-insensitive matching."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower())
                   if unicodedata.category(c) != "Mn")


@lru_cache(maxsize=1)
def manifest() -> dict:
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def by_stem() -> dict[str, dict]:
    return {m["stem"]: m for m in manifest()["minisites"]}


def summary(m: dict) -> dict:
    return {
        "stem": m["stem"], "title": m["title"], "url": m["url"],
        "narrative_chars": m["narrative_chars"], "chronology_chars": m["chronology_chars"],
        "chronology_entries": m["chronology_entries"], "links": m["links"],
    }


def list_sources() -> dict:
    meta = manifest()
    items = sorted(meta["minisites"], key=lambda m: fold(m["title"]))
    return {"source": meta["source"], "license": meta["license"], "listing": meta["listing"],
            "collected_at": meta["parsed_at"], "attribution": ATTRIBUTION,
            "minisites": [summary(m) for m in items]}


def get_source(stem: str) -> dict | None:
    m = by_stem().get(stem)
    if m is None:
        return None
    parts = [{"part": "presentacion", "doc_id": stem,
              "text": read_text(TEXT_ROOT, stem)}]
    if m["files"].get("chronology"):
        parts.append({"part": "cronologia", "doc_id": f"{stem}_Chronology",
                      "text": read_text(TEXT_ROOT, f"{stem}_Chronology")})
    return {**summary(m), "epigraph": m.get("epigraph"), "site_notes": m.get("site_notes"),
            "collected_at": manifest()["parsed_at"], "attribution": ATTRIBUTION,
            "parts": parts}
