"""Run the development questions (questions.json) and keep each run as a file.

    PYTHONPATH=. .venv/Scripts/python docs/questions/prototype/run_all.py <name of the pass> [graph=<graph>] [id ...]

Writes runs/<pass>/<id>.json and runs/<pass>/report.txt. A question already run in that pass is
not asked again (delete its file to repeat it).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ask  # noqa: E402
import llm  # noqa: E402

HERE = Path(__file__).resolve().parent


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    name = sys.argv[1]
    options = dict(a.split("=", 1) for a in sys.argv[2:] if "=" in a)
    only = {a for a in sys.argv[2:] if "=" not in a}
    graph = options.get("graph", "corpus-final")
    out = HERE / "runs" / name
    out.mkdir(parents=True, exist_ok=True)
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))["questions"]
    reports = []
    for item in questions:
        if only and item["id"] not in only:
            continue
        file = out / f"{item['id']}.json"
        if file.exists():
            run = json.loads(file.read_text(encoding="utf-8"))
        else:
            try:
                run = ask.ask(item["q"], graph)
            except Exception as exc:  # noqa: BLE001 (a failed question is a result of the pass)
                run = {"question": item["q"], "error": f"{type(exc).__name__}: {exc}"}
            run["id"], run["kind"] = item["id"], item["kind"]
            file.write_text(json.dumps(run, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        text = f"### {item['id']} ({item['kind']})\n" + (ask.report(run) if "error" not in run else f"ERROR {run['error']}")
        print(text + "\n", flush=True)
        reports.append(text)
    (out / "report.txt").write_text("\n\n".join(reports) + "\n", encoding="utf-8")
    print(f"gastado hasta ahora: USD {llm.spent():.4f}")


if __name__ == "__main__":
    main()
