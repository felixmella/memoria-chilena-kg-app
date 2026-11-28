"""The example queries of the Cypher view, read from `queries/ejemplos.cypher`.

The file is plain Cypher that runs as is in any Neo4j client. Its structure is in comments:

    // ## Section title
    // === 3. Query title  [grafo]          (or [tabla]; "; APOC" if it needs the plugin)
    // Description, any number of comment lines.
    MATCH ...                               (the query: everything up to the next header)
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path

FILE = Path(__file__).resolve().parent / "queries" / "ejemplos.cypher"
SECTION = re.compile(r"^//\s*##\s*(.+?)\s*$")
HEADER = re.compile(r"^//\s*===\s*(\d+[a-z]?)\.\s*(.+?)\s*(?:\[([^\]]*)\])?\s*$")


@dataclass
class Example:
    number: str
    title: str
    section: str
    kind: str          # "grafo" or "tabla"
    apoc: bool
    description: str
    query: str


def parse(text: str) -> list[Example]:
    examples: list[Example] = []
    section = ""
    current: dict | None = None

    def finish():
        if current is None:
            return
        lines = current["body"]
        while lines and not lines[-1].strip():
            lines.pop()
        desc = []
        while lines and lines[0].startswith("//"):
            desc.append(lines.pop(0)[2:].strip())
        examples.append(Example(
            number=current["number"], title=current["title"], section=current["section"],
            kind=current["kind"], apoc=current["apoc"],
            description=" ".join(d for d in desc if d),
            query="\n".join(lines).strip()))

    for line in text.splitlines():
        if m := SECTION.match(line):
            finish()
            current = None
            section = m.group(1)
        elif m := HEADER.match(line):
            finish()
            tags = [t.strip().lower() for t in (m.group(3) or "").split(";")]
            current = {"number": m.group(1), "title": m.group(2), "section": section,
                       "kind": "grafo" if "grafo" in tags else "tabla",
                       "apoc": "apoc" in tags, "body": []}
        elif current is not None:
            current["body"].append(line)
    finish()
    return [e for e in examples if e.query]


def load(path: Path = FILE) -> list[dict]:
    return [asdict(e) for e in parse(path.read_text(encoding="utf-8"))]
