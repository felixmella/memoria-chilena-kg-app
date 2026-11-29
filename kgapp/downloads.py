"""The data for download: each served graph's snapshot as it is, and the stored texts as a zip.

The graphs are derived from the texts and shared under their licence, CC BY-SA 3.0; the zip
carries a LEEME.txt with the attribution and how the graphs' offsets point into the texts.
Snapshots are served from data/snapshots unchanged (docs/DATA.md describes their format).
"""

from __future__ import annotations

import io
import re
import zipfile
from datetime import datetime
from functools import lru_cache

from . import config, sources

TEXTS = "textos-memoria-chilena.zip"
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre")


def slug(label: str) -> str:
    """'Grafo de tripletas' -> 'grafo-de-tripletas'."""
    return re.sub(r"[^a-z0-9]+", "-", sources.fold(label)).strip("-")


def graph_files() -> dict[str, config.Graph]:
    """The served graphs by the name of their download."""
    return {f"{slug(g.label)}.json.gz": g for g in config.served_graphs().values()}


def collected_on() -> str:
    day = datetime.fromisoformat(sources.manifest()["parsed_at"])
    return f"{day.day} de {MONTHS[day.month - 1]} de {day.year}"


def leeme() -> str:
    return f"""Textos de los 991 minisitios de Memoria Chilena (https://www.memoriachilena.gob.cl),
Biblioteca Nacional de Chile, tal como se guardaron el {collected_on()}, sin modificaciones.
Licencia: CC BY-SA 3.0 (https://creativecommons.org/licenses/by-sa/3.0/deed.es).

Cada minisitio tiene su presentación (textos/<título>.txt) y casi siempre su cronología
(textos/<título>_Chronology.txt). manifest.json da, para cada uno, su título, su URL en Memoria
Chilena, su epígrafe y sus notas.

Las afirmaciones de los grafos señalan su oración en estos textos por posición: el nombre del
archivo es el doc_id de la afirmación, y char_start y char_end son índices de caracteres en el
texto leído como UTF-8.

Recopilados para la Memoria de Título «Desarrollo de un Knowledge Graph sobre la Historia
Chilena usando IA», Departamento de Ciencias de la Computación, Universidad de Chile.
"""


@lru_cache(maxsize=1)
def texts_zip() -> bytes:
    """The stored texts, the manifest and LEEME.txt, built once (the data is read-only)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("LEEME.txt", leeme())
        z.write(sources.MANIFEST, "manifest.json")
        for path in sorted(sources.TEXT_ROOT.glob("*.txt")):
            z.write(path, f"textos/{path.name}")
    return buf.getvalue()


def listing() -> list[dict]:
    items = [{"file": name, "kind": "graph", "graph": g.name, "label": g.label,
              "triples": "document-triples" in (g.catalogue.get("extraction_method") or []),
              "bytes": g.snapshot.stat().st_size, "counts": g.counts}
             for name, g in graph_files().items()]
    items.append({"file": TEXTS, "kind": "texts", "label": "Textos de los minisitios",
                  "bytes": len(texts_zip()), "minisites": len(sources.manifest()["minisites"])})
    return items
