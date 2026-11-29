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


@lru_cache(maxsize=8192)          # every text of the corpus (1,976 files, 5.7 MB) stays read
def read_text(text_root: Path, doc_id: str) -> str:
    # newline=None: universal newlines, as the pipeline computed the offsets.
    with open(text_path(text_root, doc_id), encoding="utf-8", newline=None) as f:
        return f.read()


def warm(text_root: Path) -> int:
    """Read every text of a root ahead of the first request, and say how many. Through a
    container's mount a file costs milliseconds to find and read, and one part of a result
    quotes a hundred texts."""
    read = 0
    for path in sorted(text_root.glob("*.txt")):
        try:
            read_text(text_root, path.name[:-len(".txt")])
            read += 1
        except (OSError, ValueError):
            pass
    return read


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


_words: dict[Path, frozenset[str]] = {}


def vocabulary(text_root: Path, build: bool = True) -> frozenset[str] | None:
    """Every word the texts of a root use, in lower case without accents: the dictionary that
    an answer written by a model is checked against (kgapp/ask.py). Reading it takes seconds,
    so it is built once, ahead of the first question (`build=False` only asks whether it is
    there yet)."""
    if text_root not in _words and build:
        import re
        import unicodedata
        found: set[str] = set()
        for path in sorted(text_root.glob("*.txt")):
            try:
                text = read_text(text_root, path.name[:-len(".txt")])
            except (OSError, ValueError):
                continue
            plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
            found.update(re.findall(r"[^\W_]+", plain))
        _words[text_root] = frozenset(found)
    return _words.get(text_root)
