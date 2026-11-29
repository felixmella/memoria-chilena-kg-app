"""Which open model for which step of view 3: each candidate in each role, on the app's pipeline.

    .venv/Scripts/python docs/questions/models/compare.py reader  <model> [id ...]
    .venv/Scripts/python docs/questions/models/compare.py planner <model> [id ...]
    .venv/Scripts/python docs/questions/models/compare.py writer  <model> [--plans <model>] [id ...]
    .venv/Scripts/python docs/questions/models/compare.py table

A role is measured alone, the other two held fixed, on the development questions
(docs/questions/questions.json):

  reader   the model reads each question; its reading against what the question must name
  planner  the reading is the reference one; the model plans; what its queries make the writer
           read, against the statements the reference answers cite (docs/questions/prototype/
           runs/final), and how much it reads
  writer   reading and plan are fixed (the plans kept from a planner run, replayed); the model
           writes; the application's checks on what it wrote, its length, time and cost

Every answer is kept in runs/<role>/<model>/<id>.json and not asked again; every call goes to
ledger.jsonl, and nothing is called once it passes BUDGET_USD. All of it is paid calls.
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from kgapp import ask, ask_prompts, config, explorer, llm, texts  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
LEDGER = HERE / "ledger.jsonl"
REFERENCE = HERE.parent / "prototype" / "runs" / "final"
BUDGET_USD = 0.30
GRAPH = "corpus-final"

# The parameters of each candidate (as config/app.json keeps them for the models in use).
# A name with "@" is the same model called with other parameters.
PARAMS = {
    "deepseek-ai/DeepSeek-V4.1-Flash-1017": {"reasoning_effort": "none"},
    "deepseek-ai/DeepSeek-V4.1-Flash-1017@low": {"reasoning_effort": "low"},
    "deepseek-ai/DeepSeek-V4-Flash": {"reasoning_effort": "none"},
    "zai-org/GLM-5.3-Flash": {"reasoning_effort": "none"},
    "zai-org/GLM-5.3-Flash@low": {"reasoning_effort": "low"},
    "zai-org/GLM-5.2": {"reasoning_effort": "none"},
    "Qwen/Qwen3.8-Flash": {"reasoning_effort": "none"},
    "Qwen/Qwen3-235B-A22B-Instruct-2507": {},
    "google/gemma-4-31B-it-turbo": {},
    "meta-llama/Llama-4-Scout-17B-16E-Instruct": {},
    "mistralai/Mistral-Small-3.2-24B-Instruct-2506": {},
}
llm.params = lambda model: {"temperature": 0, **PARAMS.get(model, {})}      # the harness's own table
TOKENS = {"@low": 4000}                                                    # room for a model that thinks


def spent() -> float:
    if not LEDGER.exists():
        return 0.0
    return sum(json.loads(line)["cost"] or 0 for line in LEDGER.read_text(encoding="utf-8").splitlines() if line)


class Counted:
    """The endpoint, with every call written to the ledger and a stop at the budget."""

    def __init__(self):
        self.http = llm.from_env()

    def ask(self, step, model, system, user, schema, max_tokens):
        if spent() >= BUDGET_USD:
            raise SystemExit(f"Budget of USD {BUDGET_USD} reached ({spent():.4f}).")
        if "@" in model:
            max_tokens = max(max_tokens, TOKENS["@" + model.split("@")[1]])
        try:
            found, calls = self.http.ask(step, model, system, user, schema, max_tokens)
        except llm.ModelError as exc:
            with open(LEDGER, "a", encoding="utf-8") as f:
                f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "step": step, "model": model, "cost": 0, "error": str(exc)[:200]}) + "\n")
            raise
        with open(LEDGER, "a", encoding="utf-8") as f:
            for c in calls:
                f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **c.public()}) + "\n")
        return found, calls


class Routed:
    """A client that gives each step to whoever does it in this run: a fixed answer, or a model."""

    def __init__(self, **steps):
        self.steps = steps

    def ask(self, step, model, system, user, schema, max_tokens):
        return self.steps[step](step, model, system, user, schema, max_tokens)


def fixed(answers: list[dict]):
    """A step answered from a list, in order (the last one again when it runs out)."""
    left = list(answers)

    def give(step, model, system, user, schema, max_tokens):
        found = left.pop(0) if len(left) > 1 else left[0]
        return found, [llm.Call(step=step, model="fijo", sent=user, got=json.dumps(found, ensure_ascii=False))]
    return give


def questions(only: set[str]) -> list[dict]:
    found = json.loads((HERE.parent / "questions.json").read_text(encoding="utf-8"))["questions"]
    return [q for q in found if not only or q["id"] in only]


def reading(q: dict) -> dict:
    """The reference reading of a question: what it must name, its period, its kind."""
    kind = {"rol-2": "lista", "rol-3": "lista", "rol-4": "lista", "agr-1": "cuenta", "agr-2": "lista", "per-1": "periodo",
            "per-2": "lista", "salto-1": "lista", "amb-1": "periodo", "naive-6": "periodo", "rel-1": "relacion",
            "rel-2": "relacion", "rel-3": "relacion", "hecho-6": "lista"}.get(q["id"])
    if kind is None:
        kind = "vida" if q["id"].startswith(("vida", "naive")) else "hecho"
    return {"ambito": "fuera" if q["espera"] == "fuera" else "grafo", "menciones": q["menciones"],
            "desde": q.get("desde"), "hasta": q.get("hasta"), "tipo": kind}


def slug(model: str) -> str:
    return model.split("/")[-1].replace("@", "-")


def kept(role: str, model: str, qid: str, more: str = "") -> Path:
    path = RUNS / role / (slug(model) + more) / f"{qid}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


# --- reader ------------------------------------------------------------------------------------------

def names_it(gold: str, read: list[str]) -> bool:
    g = " ".join(explorer.words(gold))
    return any(g in r or r in g for r in (" ".join(explorer.words(m)) for m in read) if r)


def reader(model: str, only: set[str]) -> None:
    client = Counted()
    for q in questions(only):
        path = kept("reader", model, q["id"])
        if path.exists():
            continue
        try:
            found, calls = client.ask("leer", model, ask_prompts.READ, q["q"], ask_prompts.READ_SCHEMA, ask.TOKENS["leer"])
            rec = {"id": q["id"], "read": ask.clean_reading(found), "seconds": sum(c.seconds for c in calls),
                   "cost": sum(c.cost for c in calls), "calls": len(calls)}
        except llm.ModelError as exc:
            rec = {"id": q["id"], "error": str(exc)}
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        print(q["id"], rec.get("read") or rec.get("error"), flush=True)


def score_reader(model: str) -> dict | None:
    rows = []
    for q in questions(set()):
        path = kept("reader", model, q["id"])
        if not path.exists():
            continue
        rec = json.loads(path.read_text(encoding="utf-8"))
        if "error" in rec:
            rows.append({"ok": False, "why": "error", "id": q["id"], "seconds": 0, "cost": 0})
            continue
        read = rec["read"]
        scope = (read["ambito"] == "fuera") == (q["espera"] == "fuera") or q["espera"] == "libre"
        named = all(names_it(m, read["menciones"]) for m in q["menciones"]) or q["espera"] in ("fuera", "libre")
        period = ("desde" not in q) or (read["desde"] == q["desde"] and read["hasta"] == q["hasta"])
        extra = max(0, len(read["menciones"]) - len(q["menciones"])) if q["espera"] not in ("fuera", "libre") else 0
        why = "" if scope and named and period else ("ámbito " if not scope else "") + ("menciones " if not named else "") + ("período" if not period else "")
        rows.append({"ok": scope and named and period, "why": why.strip(), "id": q["id"], "extra": extra,
                     "seconds": rec["seconds"], "cost": rec["cost"]})
    if not rows:
        return None
    return {"n": len(rows), "ok": sum(r["ok"] for r in rows), "wrong": [f"{r['id']} ({r['why']})" for r in rows if not r["ok"]],
            "extra": sum(r.get("extra", 0) for r in rows), "seconds": statistics.mean(r["seconds"] for r in rows),
            "cost": sum(r["cost"] for r in rows)}


# --- planner -----------------------------------------------------------------------------------------

def reference_rows(qid: str) -> list[set[str]]:
    """The statements the reference answer of a question cites, row by row."""
    path = REFERENCE / f"{qid}.json"
    if not path.exists():
        return []
    run = json.loads(path.read_text(encoding="utf-8"))
    by_n = {r["n"]: set(r["ids"]) for r in run.get("rows", [])}
    return [by_n[n] for n in (run.get("check") or {}).get("cited", []) if n in by_n]


def planner(model: str, only: set[str]) -> None:
    graph = config.all_graphs()[GRAPH]
    client = Counted()
    silent = fixed([{"respuesta": "", "en_grafo": False}])
    for q in questions(only):
        if q["espera"] == "fuera":
            continue
        path = kept("planner", model, q["id"])
        if path.exists():
            continue
        made: list = []

        def plan(step, m, system, user, schema, max_tokens):
            found, calls = client.ask(step, model, system, user, schema, max_tokens)
            made.extend(calls)
            return found, calls
        found, trace = ask.ask(graph, q["q"], Routed(leer=fixed([reading(q)]), consultar=plan, responder=silent), {"leer": "fijo", "consultar": model, "responder": "fijo"})
        rec = {"id": q["id"], "kind": found["kind"], "plans": [s["plan"] for s in trace["steps"]], "failed": trace.get("failed"),
               "queries": found["queries"], "read": [[st["id"] for st in r["statements"]] for r in found["rows"]],
               "own": sum(1 for r in found["rows"] if r["own"]), "seconds": sum(c.seconds for c in made),
               "cost": sum(c.cost for c in made), "calls": len(made), "tokens_out": sum(c.completion_tokens for c in made)}
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        print(q["id"], [lv["title"] + f" → {lv['total']}" for qq in found["queries"] for lv in qq["levels"][:1]], len(found["rows"]), flush=True)


def score_planner(model: str) -> dict | None:
    rows = []
    for q in questions(set()):
        path = kept("planner", model, q["id"])
        if not path.exists():
            continue
        rec = json.loads(path.read_text(encoding="utf-8"))
        read = {i for row in rec["read"] for i in row}
        gold = reference_rows(q["id"])
        hit = sum(1 for ids in gold if ids & read)
        empty = q["espera"] == "si" and not rec["read"]
        rows.append({"id": q["id"], "gold": len(gold), "hit": hit, "rows": len(rec["read"]), "empty": empty,
                     "failed": bool(rec.get("failed")), "seconds": rec["seconds"], "cost": rec["cost"], "calls": rec["calls"]})
    if not rows:
        return None
    gold = sum(r["gold"] for r in rows)
    return {"n": len(rows), "recall": sum(r["hit"] for r in rows) / max(1, gold),
            "missed": [f"{r['id']} {r['hit']}/{r['gold']}" for r in rows if r["gold"] and r["hit"] < r["gold"] * 0.8],
            "empty": [r["id"] for r in rows if r["empty"]], "failed": [r["id"] for r in rows if r["failed"]],
            "rows": statistics.mean(r["rows"] for r in rows), "seconds": statistics.mean(r["seconds"] for r in rows),
            "cost": sum(r["cost"] for r in rows), "calls": statistics.mean(r["calls"] for r in rows)}


# --- writer ------------------------------------------------------------------------------------------

def writer(model: str, plans_of: str, only: set[str]) -> None:
    graph = config.all_graphs()[GRAPH]
    texts.vocabulary(graph.text_root)
    client = Counted()
    for q in questions(only):
        if q["espera"] == "fuera":
            continue
        source = kept("planner", plans_of, q["id"])
        path = kept("writer", model, q["id"])
        if path.exists() or not source.exists():
            continue
        plans = json.loads(source.read_text(encoding="utf-8"))["plans"]
        if not plans:
            continue
        made: list = []

        def write(step, m, system, user, schema, max_tokens):
            found, calls = client.ask(step, model, system, user, schema, max_tokens)
            made.extend(calls)
            return found, calls
        found, trace = ask.ask(graph, q["q"], Routed(leer=fixed([reading(q)]), consultar=fixed(plans), responder=write),
                               {"leer": "fijo", "consultar": "fijo", "responder": model})
        if not made:                      # nothing to write: the application answered
            continue
        rec = {"id": q["id"], "kind": found["kind"], "in_graph": found["inGraph"], "text": found["text"],
               "sentences": found["sentences"], "stats": {k: found["stats"][k] for k in ("readRows", "cited", "dropped", "flagged")},
               "unknown": trace.get("unknown_words", []), "rewritten": trace.get("rewritten"), "failed": trace.get("failed"),
               "seconds": sum(c.seconds for c in made), "cost": sum(c.cost for c in made), "calls": len(made),
               "tokens_in": sum(c.prompt_tokens for c in made), "tokens_out": sum(c.completion_tokens for c in made),
               "reasoning": sum(c.reasoning_tokens for c in made)}
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"### {q['id']} ({rec['seconds']:.1f} s, flagged {rec['stats']['flagged']}, unknown {rec['unknown']})\n{rec['text']}\n", flush=True)


def score_writer(model: str) -> dict | None:
    rows = []
    for q in questions(set()):
        path = kept("writer", model, q["id"])
        if not path.exists():
            continue
        rec = json.loads(path.read_text(encoding="utf-8"))
        words = len(rec["text"].split())
        expected = q["espera"] == "libre" or rec["in_graph"] == (q["espera"] == "si")
        rows.append({"id": q["id"], "words": words, "flagged": rec["stats"]["flagged"], "dropped": rec["stats"]["dropped"],
                     "cited": rec["stats"]["cited"], "unknown": len(rec["unknown"]), "rewritten": bool(rec["rewritten"]),
                     "failed": rec["kind"] != "modelo", "expected": expected, "seconds": rec["seconds"], "cost": rec["cost"],
                     "uncited": rec["kind"] == "modelo" and rec["in_graph"] and rec["stats"]["cited"] == 0})
    if not rows:
        return None
    return {"n": len(rows), "failed": [r["id"] for r in rows if r["failed"]],
            "flagged": sum(1 for r in rows if r["flagged"]), "flagged_ids": [r["id"] for r in rows if r["flagged"]],
            "dropped": sum(r["dropped"] for r in rows), "rewritten": sum(r["rewritten"] for r in rows),
            "unknown": sum(r["unknown"] for r in rows), "unexpected": [r["id"] for r in rows if not r["expected"]],
            "uncited": [r["id"] for r in rows if r["uncited"]], "long": sum(1 for r in rows if r["words"] > 190),
            "words": statistics.mean(r["words"] for r in rows), "cited": statistics.mean(r["cited"] for r in rows),
            "seconds": statistics.mean(r["seconds"] for r in rows), "cost": sum(r["cost"] for r in rows)}


def table() -> None:
    for role, score in (("reader", score_reader), ("planner", score_planner), ("writer", score_writer)):
        print(f"\n== {role}")
        for folder in sorted((RUNS / role).glob("*")) if (RUNS / role).exists() else []:
            model = next((m for m in PARAMS if slug(m) == folder.name), folder.name)
            found = score(model)
            if not found:
                continue
            if role == "reader":
                print(f"{folder.name:44} right {found['ok']}/{found['n']}  extra mentions {found['extra']}  {found['seconds']:.2f} s  USD {found['cost']:.4f}  wrong: {found['wrong']}")
            elif role == "planner":
                print(f"{folder.name:44} n {found['n']}  recall {found['recall']:.0%}  rows {found['rows']:.0f}  calls {found['calls']:.2f}  {found['seconds']:.2f} s  USD {found['cost']:.4f}  "
                      f"empty: {found['empty']}  failed: {found['failed']}  missed: {found['missed']}")
            else:
                print(f"{folder.name:44} n {found['n']}  flagged {found['flagged']} {found['flagged_ids']}  dropped {found['dropped']}  rewritten {found['rewritten']}  unknown {found['unknown']}  "
                      f"unexpected {found['unexpected']}  uncited {found['uncited']}  failed {found['failed']}  >190 words {found['long']}  "
                      f"words {found['words']:.0f}  cited {found['cited']:.1f}  {found['seconds']:.2f} s  USD {found['cost']:.4f}")
    print(f"\nspent on the comparison: USD {spent():.4f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    role = args.pop(0)
    if role == "table":
        table()
    else:
        model = args.pop(0)
        plans_of = "deepseek-ai/DeepSeek-V4.1-Flash-1017"
        if args[:1] == ["--plans"]:
            plans_of = args[1]
            args = args[2:]
        if role == "reader":
            reader(model, set(args))
        elif role == "planner":
            planner(model, set(args))
        else:
            writer(model, plans_of, set(args))
        print(f"spent on the comparison: USD {spent():.4f}")
