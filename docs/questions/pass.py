"""The development questions through the application's own pipeline (kgapp/ask.py), with the
models of config/app.json: what each got, against what is expected of it.

    .venv/Scripts/python docs/questions/pass.py <name of the pass> [graph=<graph>] [id ...]

Writes runs/<pass>/<id>.json (the answer as the page receives it, and its trace) and
runs/<pass>/report.txt. A question already answered in that pass is not asked again. Paid calls:
about USD 0.02 for the 45 questions.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from kgapp import ask, config, llm, texts  # noqa: E402

HERE = Path(__file__).resolve().parent


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    name = sys.argv[1]
    options = dict(a.split("=", 1) for a in sys.argv[2:] if "=" in a)
    only = {a for a in sys.argv[2:] if "=" not in a}
    graph = config.all_graphs()[options.get("graph", "corpus-final")]
    out = HERE / "runs" / name
    out.mkdir(parents=True, exist_ok=True)
    client = llm.from_env()
    if client is None:
        raise SystemExit("No key in .env.")
    texts.vocabulary(graph.text_root)
    questions = [q for q in json.loads((HERE / "questions.json").read_text(encoding="utf-8"))["questions"] if not only or q["id"] in only]
    lines, rows = [], []
    for q in questions:
        file = out / f"{q['id']}.json"
        if file.exists():
            rec = json.loads(file.read_text(encoding="utf-8"))
        else:
            found, trace = ask.ask(graph, q["q"], client)
            rec = {"id": q["id"], "espera": q["espera"], "answer": found, "trace": trace}
            file.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        found = rec["answer"]
        outcome = "fuera" if found["kind"] == "fuera" else "error" if found["kind"] in ("error", "sin_texto") else "si" if found["inGraph"] else "no"
        expected = q["espera"] == "libre" or outcome == q["espera"] or (q["espera"] == "fuera" and outcome == "no")
        rows.append({"id": q["id"], "expected": expected, "outcome": outcome, "kind": found["kind"], **found["stats"]})
        text = f"### {q['id']}  ({'como se espera' if expected else 'NO ES LO ESPERADO: ' + q['espera']})\n" + ask.report(found)
        if rec["trace"].get("rewritten"):
            text += f"\n  REESCRITA: {rec['trace']['rewritten']['unknown']}"
        lines.append(text)
        print(text + "\n", flush=True)
    written = [r for r in rows if r["kind"] == "modelo"]
    summary = (
        f"{len(rows)} questions on {graph.name}: {sum(r['expected'] for r in rows)} as expected; not: {[r['id'] for r in rows if not r['expected']]}\n"
        f"written by the model {len(written)}, by the application {sum(1 for r in rows if r['kind'] in ('aplicacion', 'fuera'))}, "
        f"failed {[r['id'] for r in rows if r['kind'] in ('error', 'sin_texto')]}\n"
        f"seconds: mean {statistics.mean(r['seconds'] for r in rows):.1f}, median {statistics.median(r['seconds'] for r in rows):.1f}, "
        f"max {max(r['seconds'] for r in rows):.1f} | cost: mean USD {statistics.mean(r['cost'] for r in rows):.5f}, "
        f"max {max(r['cost'] for r in rows):.5f}, total {sum(r['cost'] for r in rows):.4f}\n"
        f"rows read: mean {statistics.mean(r['readRows'] for r in written):.0f}; cited: mean {statistics.mean(r['cited'] for r in written):.1f}; "
        f"answers with a marked sentence: {[r['id'] for r in written if r['flagged']]}; citations taken out: {sum(r['dropped'] for r in written)}; "
        f"written with no citation: {[r['id'] for r in written if r['outcome'] == 'si' and r['cited'] == 0]}"
    )
    print(summary)
    (out / "report.txt").write_text("\n\n".join(lines) + "\n\n" + summary + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
