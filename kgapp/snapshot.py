"""Reading the pipeline's graph snapshots (format 1, `docs/DATA.md`).

A snapshot is a gzipped JSON object with every node as a flat property map and every
relationship naming its ends by label and key. Dates are tagged `{"$date": "YYYY-MM-DD"}` and
come back as `datetime.date`, so Neo4j stores them as dates. Only reading is implemented: the
snapshots are inputs, never written here.
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
from pathlib import Path

FORMAT = 1
KEYS = {"Source": "article_id", "Entity": "key", "Predicate": "key", "Statement": "id"}


def decode(value):
    if isinstance(value, dict):
        if "$date" in value:
            return dt.date.fromisoformat(value["$date"])
        if "$datetime" in value:
            return dt.datetime.fromisoformat(value["$datetime"])
    if isinstance(value, list):
        return [decode(v) for v in value]
    return value


def read_snapshot(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        snap = json.load(f)
    if snap.get("format") != FORMAT:
        raise ValueError(f"{path}: unsupported snapshot format {snap.get('format')!r}")
    if snap.get("keys", KEYS) != KEYS:
        raise ValueError(f"{path}: unexpected keys {snap.get('keys')!r}")
    unknown = set(snap["nodes"]) - set(KEYS)
    if unknown:
        raise ValueError(f"{path}: labels without a known key: {sorted(unknown)}")
    return snap


def counts_of(snap: dict) -> dict[str, int]:
    """Counts as the file holds them (the snapshot's own `counts` can be checked against these)."""
    counts = {label: len(rows) for label, rows in snap["nodes"].items() if rows}
    counts["relationships"] = len(snap["relationships"])
    return counts
