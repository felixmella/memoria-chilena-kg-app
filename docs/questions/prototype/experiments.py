"""The side experiments of the design session, on the runs of a pass (docs/QUESTIONS.md).

    PYTHONPATH=. .venv/Scripts/python docs/questions/prototype/experiments.py stats <pass>
    PYTHONPATH=. .venv/Scripts/python docs/questions/prototype/experiments.py naive <pass>
    PYTHONPATH=. .venv/Scripts/python docs/questions/prototype/experiments.py writer <pass> <model>

stats   what the pass cost and how long it took (no call)
naive   whether the planning step earns its call: of the rows each answer cites, how many a
        retrieval without it would have read (the likeliest entity of each mention, its
        statements, the nearest to the question's words) (no call)
writer  the same contexts written by another model: spelling, citations, length, cost (paid)
"""

import json
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ask  # noqa: E402
import llm  # noqa: E402
import prompts  # noqa: E402
from kgapp import config, explorer  # noqa: E402

HERE = Path(__file__).resolve().parent


def runs(name: str) -> list[dict]:
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted((HERE / "runs" / name).glob("*.json"))]


def stats(name: str) -> None:
    all_runs = [r for r in runs(name) if "error" not in r]
    written = [r for r in all_runs if any(c["step"] == "responder" for c in r["calls"])]
    print(f"{len(all_runs)} questions, {len(written)} with a written answer")
    for label, group in (("all", all_runs), ("written", written)):
        cost = [r["cost"] for r in group]
        secs = [r["seconds"] for r in group]
        calls = [len(r["calls"]) for r in group]
        print(f"  {label}: cost mean {statistics.mean(cost):.5f} median {statistics.median(cost):.5f} max {max(cost):.5f} "
              f"total {sum(cost):.4f} | seconds mean {statistics.mean(secs):.1f} median {statistics.median(secs):.1f} "
              f"max {max(secs):.1f} | calls mean {statistics.mean(calls):.2f}")
    for step in ("leer", "consultar", "responder"):
        cs = [c for r in all_runs for c in r["calls"] if c["step"] == step]
        print(f"  {step}: {len(cs)} calls, prompt {statistics.mean(c['prompt_tokens'] for c in cs):.0f} "
              f"(cached {statistics.mean(c['cached'] or 0 for c in cs):.0f}), completion "
              f"{statistics.mean(c['completion_tokens'] for c in cs):.0f}, {statistics.mean(c['seconds'] for c in cs):.2f} s, "
              f"USD {statistics.mean(c['cost'] for c in cs):.5f}")
    rows = [r["read_rows"] for r in written]
    cited = [len(r["check"]["cited"]) for r in written]
    print(f"  rows read: mean {statistics.mean(rows):.0f} median {statistics.median(rows)} max {max(rows)}; "
          f"cited: mean {statistics.mean(cited):.1f} max {max(cited)}")
    print(f"  rewritten: {sum(1 for r in written if r.get('rewritten'))}; with a flagged sentence: "
          f"{sum(1 for r in written if r['check']['unsupported'])}; citations taken out: "
          f"{sum(len(r['check']['dropped']) for r in written)}")
    multi = sum(1 for r in all_runs if len(r.get("steps", [])) > 1)
    widened = sum(1 for r in all_runs for q in r.get("queries", []) if q["own_level"] not in (0, None))
    print(f"  two planning rounds: {multi}; queries answered by a wider level: {widened} of "
          f"{sum(len(r.get('queries', [])) for r in all_runs)}")


def naive(name: str) -> None:
    graph = config.all_graphs()["corpus-final"]
    total = found = 0
    for run in runs(name):
        if not run.get("check") or not run["check"]["cited"]:
            continue
        by_n = {r["n"]: r for r in run["rows"]}
        cited = [set(by_n[n]["ids"]) for n in run["check"]["cited"]]
        keys = [item["candidates"][0]["key"] for item in run.get("linked", [])][:3]
        read = run["read"]
        q = explorer.Query(entities=tuple((k, None) for k in keys), any=len(keys) > 1,
                           year_from=read.get("desde"), year_to=read.get("hasta"), wider=bool(keys))
        if q.empty:
            got = set()
        else:
            res = {"planned": {}, "levels": [{}], "statements": [{**st, "level": 0} for st in ask.fetch(graph, q)["statements"]]}
            got = {st["id"] for g in ask.select(run["question"], [res]) for st in g["all"]}
        hit = sum(1 for ids in cited if ids & got)
        total += len(cited)
        found += hit
        mark = "" if hit == len(cited) else "   <-- the plan was needed"
        print(f"  {run['id']:9} cited {len(cited):3}  read without a plan {hit:3}{mark}")
    print(f"  of {total} cited rows, {found} ({found / total:.0%}) would have been read without the planning step")


def writer(name: str, model: str) -> None:
    graph = config.all_graphs()["corpus-final"]
    vocab = ask.vocabulary(graph) | ask.OWN_WORDS
    out = HERE / "runs" / f"{name}-writer-{model.split('/')[-1]}"
    out.mkdir(parents=True, exist_ok=True)
    for run in runs(name):
        if "context" not in run:
            continue
        file = out / f"{run['id']}.json"
        if file.exists():
            rec = json.loads(file.read_text(encoding="utf-8"))
        else:
            res = llm.chat([{"role": "system", "content": prompts.WRITE}, {"role": "user", "content": run["context"]}],
                           schema=prompts.WRITE_SCHEMA, model=model, max_tokens=900, tag=f"responder:{model}")
            try:
                answer = json.loads(res["content"])
            except json.JSONDecodeError:
                answer = {"respuesta": res["content"], "en_grafo": None}
            rec = {"id": run["id"], "question": run["question"], "answer": answer["respuesta"], "in_graph": answer["en_grafo"],
                   "cost": res["cost"], "seconds": res["seconds"], "completion_tokens": res["usage"].get("completion_tokens")}
            file.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        known = vocab | set(explorer.words(run["context"]))
        text = rec["answer"]
        unknown = [w for w in dict.fromkeys(explorer.words(re.sub(r"\[C?\d+\]", " ", text)))
                   if len(w) > 3 and not w.isdigit() and w not in known]
        cites = [int(x) for x in re.findall(r"\[(\d+)\]", text)]
        bad = [n for n in cites if not 1 <= n <= len(run["rows"])]
        print(f"### {run['id']}  {len(text.split())} words, {len(set(cites))} rows cited, out of range {bad}, unknown {unknown}, "
              f"{rec['seconds']} s, USD {rec['cost']:.5f}\n  A: {run['answer']}\n  B: {text}\n")
    print(f"spent so far: USD {llm.spent():.4f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"stats": stats, "naive": naive, "writer": writer}[sys.argv[1]](*sys.argv[2:])
