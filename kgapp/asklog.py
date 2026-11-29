"""What the questions keep: every answer, with how it was reached, and the limits on asking.

The log is one SQLite file (var/ask.sqlite, or under KG_VAR; gitignored). It never holds
anything of a graph that the graph does not have: an answer is the page's own data (the
question, the text, the rows read with their statements, the queries) and its trace (the plan
of each round and every model call with what was sent and what came back).

From it: the answer of a question already asked, so that the same question on the same graph
with the same models and prompts costs nothing; the permanent link of an answer; and an export
for whoever evaluates the view. Example answers are files of the repository
(config/ask_examples/<graph>/<id>.json): the start page offers them, and they need no key.

The limits are not a budget (the key's own limit is that): they keep one visitor, or a script,
from spending it. They live in memory, per process.

    python -m kgapp.asklog                    the last questions
    python -m kgapp.asklog --export FILE      every answer with its trace, one JSON per line
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path

from . import config

EXAMPLES = config.ROOT / "config" / "ask_examples"
KEPT = ("modelo", "aplicacion", "fuera")       # the kinds of answer worth giving again

SCHEMA = """
CREATE TABLE IF NOT EXISTS answers (
  id TEXT PRIMARY KEY, graph TEXT NOT NULL, question TEXT NOT NULL, key TEXT NOT NULL, setup TEXT NOT NULL,
  asked_at TEXT NOT NULL, kind TEXT NOT NULL, in_graph INTEGER NOT NULL, seconds REAL, cost REAL,
  answer TEXT NOT NULL, trace TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS answers_key ON answers (graph, key, setup, asked_at);
"""


def path() -> Path:
    return Path(os.environ.get("KG_VAR") or config.ROOT / "var") / "ask.sqlite"


def _open() -> sqlite3.Connection:
    file = path()
    file.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(file, timeout=10)
    con.executescript(SCHEMA)
    return con


def save(answer: dict, trace: dict, key: str, setup: str) -> None:
    with _open() as con:
        con.execute("INSERT OR REPLACE INTO answers VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
            answer["id"], answer["graph"], answer["question"], key, setup, answer["asked_at"], answer["kind"],
            int(answer["inGraph"]), answer["stats"]["seconds"], answer["stats"]["cost"],
            json.dumps(answer, ensure_ascii=False), json.dumps(trace, ensure_ascii=False)))


def get(answer_id: str) -> dict | None:
    """An answer by its id: one of the log, or an example of the repository."""
    if answer_id in examples_by_id():
        return examples_by_id()[answer_id]
    try:
        with _open() as con:
            row = con.execute("SELECT answer FROM answers WHERE id = ?", (answer_id,)).fetchone()
    except sqlite3.Error:
        return None
    return json.loads(row[0]) if row else None


def find(graph: str, key: str, setup: str) -> dict | None:
    """The last answer worth giving again to this question, on this graph, with these models
    and prompts. An example of the repository answers whatever the models now are."""
    for example in examples(graph):
        if example.get("key") == key:
            return example
    try:
        with _open() as con:
            row = con.execute(
                f"SELECT answer FROM answers WHERE graph = ? AND key = ? AND setup = ? AND kind IN ({','.join('?' * len(KEPT))}) "
                "ORDER BY asked_at DESC LIMIT 1", (graph, key, setup, *KEPT)).fetchone()
    except sqlite3.Error:
        return None
    return json.loads(row[0]) if row else None


@lru_cache(maxsize=1)
def _examples() -> dict[str, list[dict]]:
    found: dict[str, list[dict]] = {}
    index = EXAMPLES / "index.json"
    if not index.is_file():
        return found
    for graph, ids in json.loads(index.read_text(encoding="utf-8")).items():
        for answer_id in ids:
            file = EXAMPLES / graph / f"{answer_id}.json"
            if file.is_file():
                found.setdefault(graph, []).append(json.loads(file.read_text(encoding="utf-8")))
    return found


def examples(graph: str) -> list[dict]:
    """The example answers of a graph, in the order the start page lists them."""
    return _examples().get(graph, [])


def examples_by_id() -> dict[str, dict]:
    return {a["id"]: a for answers in _examples().values() for a in answers}


def keep_example(answer: dict, key: str) -> Path:
    """Write an answer as an example of the repository (a command does this, never a request)."""
    folder = EXAMPLES / answer["graph"]
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f"{answer['id']}.json"
    file.write_text(json.dumps({**answer, "key": key, "example": True}, ensure_ascii=False), encoding="utf-8")
    index = EXAMPLES / "index.json"
    listed = json.loads(index.read_text(encoding="utf-8")) if index.is_file() else {}
    # One example per question: a new answer takes the place of the old one.
    old = [a["id"] for a in examples(answer["graph"]) if a.get("key") == key]
    ids = [i for i in listed.get(answer["graph"], []) if i not in old] + [answer["id"]]
    for gone in old:
        (folder / f"{gone}.json").unlink(missing_ok=True)
    listed[answer["graph"]] = ids
    index.write_text(json.dumps(listed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _examples.cache_clear()
    return file


# --- the limits ---------------------------------------------------------------------------------------

class Limits:
    """Who may ask now. A visitor asks a few questions a minute and some dozens an hour;
    everyone together, so many a minute; and only so many are being answered at once. A
    question that is answered from what is kept is not counted: it costs nothing."""

    def __init__(self, visitor_per_minute: int = 4, visitor_per_hour: int = 30, everyone_per_minute: int = 20, at_once: int = 4, **_):
        self.per_minute, self.per_hour, self.everyone = visitor_per_minute, visitor_per_hour, everyone_per_minute
        self.lock = threading.Lock()
        self.asked: dict[str, deque] = defaultdict(deque)
        self.all: deque = deque()
        self.slots = threading.BoundedSemaphore(max(1, at_once))

    def take(self, visitor: str, now: float | None = None) -> str | None:
        """Count a question of a visitor, or say (in Spanish) why it cannot be asked now."""
        now = time.monotonic() if now is None else now
        with self.lock:
            mine = self.asked[visitor]
            while mine and now - mine[0] > 3600:
                mine.popleft()
            while self.all and now - self.all[0] > 60:
                self.all.popleft()
            if len(self.asked) > 5000:                     # visitors long gone
                for gone in [v for v, times in self.asked.items() if not times or now - times[-1] > 3600]:
                    del self.asked[gone]
                mine = self.asked[visitor]
            if sum(1 for t in mine if now - t <= 60) >= self.per_minute:
                return "Son muchas preguntas seguidas. Espere un minuto antes de preguntar de nuevo."
            if len(mine) >= self.per_hour:
                return "Alcanzó el número de preguntas por hora de esta demostración. Vuelva a intentarlo más tarde."
            if len(self.all) >= self.everyone:
                return "Hay muchas preguntas en este momento. Intente de nuevo en un minuto."
            mine.append(now)
            self.all.append(now)
        return None


# --- the command ---------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> None:
    import argparse
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="The log of the questions")
    parser.add_argument("--export", metavar="FILE", help="write every answer with its trace, one JSON per line")
    args = parser.parse_args(argv)
    with _open() as con:
        if args.export:
            n = 0
            with open(args.export, "w", encoding="utf-8") as out:
                for answer, trace in con.execute("SELECT answer, trace FROM answers ORDER BY asked_at"):
                    out.write(json.dumps({"answer": json.loads(answer), "trace": json.loads(trace)}, ensure_ascii=False) + "\n")
                    n += 1
            print(f"{n} answers written to {args.export}")
            return
        rows = con.execute("SELECT asked_at, graph, kind, cost, seconds, question, id FROM answers ORDER BY asked_at DESC LIMIT 40").fetchall()
        total = con.execute("SELECT count(*), coalesce(sum(cost), 0) FROM answers").fetchone()
    for asked_at, graph, kind, cost, seconds, question, answer_id in rows:
        print(f"{asked_at[:19]}  {graph:22} {kind:10} USD {cost or 0:.5f} {seconds or 0:5.1f} s  {answer_id}  {question[:70]}")
    print(f"{total[0]} answers, USD {total[1]:.4f}")


if __name__ == "__main__":
    main()
