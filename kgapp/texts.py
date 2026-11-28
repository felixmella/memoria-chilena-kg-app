"""The stored source texts, and the lookup that gives a statement its sentence.

A statement's text is `<text_root>/<doc_id>.txt`. Its `char_start` and `char_end` index that
file read as UTF-8 with universal newlines (the hand-collected pilot files have CRLF line
ends, counted as one character), so the file is always read that way. Provenance is this
lookup, never a copy: `text[char_start:char_end]` must equal the statement's `sentence`.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path


def text_path(text_root: Path, doc_id: str) -> Path:
    path = (text_root / f"{doc_id}.txt").resolve()
    if text_root.resolve() not in path.parents:
        raise ValueError(f"doc_id escapes the text root: {doc_id!r}")
    return path


@lru_cache(maxsize=256)
def _read(path: Path) -> str:
    # newline=None: universal newlines, as the pipeline computed the offsets.
    with open(path, encoding="utf-8", newline=None) as f:
        return f.read()


def read_text(text_root: Path, doc_id: str) -> str:
    return _read(text_path(text_root, doc_id))


def check_offsets(statements: list[dict], text_root: Path) -> list[str]:
    """Every statement whose span in its text is not its sentence, as messages (empty if all
    match)."""
    problems = []
    for st in statements:
        try:
            text = read_text(text_root, st["doc_id"])
        except (OSError, ValueError) as exc:
            problems.append(f"{st['id']}: no text for {st.get('doc_id')!r} ({exc})")
            continue
        span = text[st["char_start"]:st["char_end"]]
        if span != st["sentence"]:
            problems.append(f"{st['id']}: {st['doc_id']} [{st['char_start']}:{st['char_end']}] "
                            f"is {span[:60]!r}, the statement says {st['sentence'][:60]!r}")
    return problems
