"""Build the design prototype of the explorer (view 2): self-contained pages, one per graph.

    python docs/explorer/prototype/build.py
        the two corpus graphs: explorar-grafo-final.html and explorar-grafo-de-tripletas.html,
        beside this file, each linking to the other (about 10 MB each; they open from disk)

    python docs/explorer/prototype/build.py --graph pilot-v3-01 --out pilot.html
        one graph of data/graphs.json

    python docs/explorer/prototype/build.py --graph corpus-final --out dev.html --data-url cf.json
        the page without the graph, which it fetches from that URL (export.py writes it):
        for working on the template

A page embeds its graph (export.py's compact form, gzipped) and the app's fonts, so that it
measures and draws text as the app will. It is a design document that runs: `docs/EXPLORER.md`
describes what it shows. Nothing in the app imports it, and the built pages are not committed.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from export import export  # noqa: E402

FONTSOURCE = ROOT / "web" / "node_modules" / "@fontsource"
FONTS = [
    ("Roboto", 400, "normal", "roboto/files/roboto-latin-400-normal.woff2"),
    ("Roboto", 400, "italic", "roboto/files/roboto-latin-400-italic.woff2"),
    ("Roboto", 500, "normal", "roboto/files/roboto-latin-500-normal.woff2"),
    ("Roboto", 500, "italic", "roboto/files/roboto-latin-500-italic.woff2"),
    ("Roboto", 700, "normal", "roboto/files/roboto-latin-700-normal.woff2"),
    ("Source Serif 4", 400, "normal", "source-serif-4/files/source-serif-4-latin-400-normal.woff2"),
    ("Source Serif 4", 400, "italic", "source-serif-4/files/source-serif-4-latin-400-italic.woff2"),
]
# The graphs the app offers, as the interface names them (config/app.json).
PAIR = [("corpus-final", "Grafo final", "explorar-grafo-final.html"),
        ("corpus-final-triples", "Grafo de tripletas", "explorar-grafo-de-tripletas.html")]


def font_css() -> str:
    if not FONTSOURCE.is_dir():
        raise SystemExit(f"The fonts are not installed ({FONTSOURCE}): run `npm install` in web/.")
    rules = []
    for family, weight, style, rel in FONTS:
        data = base64.b64encode((FONTSOURCE / rel).read_bytes()).decode("ascii")
        rules.append(f"@font-face{{font-family:'{family}';font-style:{style};font-weight:{weight};"
                     f"font-display:block;src:url(data:font/woff2;base64,{data}) format('woff2')}}")
    return "\n".join(rules)


def snapshot_of(graph: str) -> Path:
    catalogue = json.loads((ROOT / "data" / "graphs.json").read_text(encoding="utf-8"))["graphs"]
    for g in catalogue:
        if g["name"] == graph:
            return ROOT / g["file"]
    raise SystemExit(f"data/graphs.json has no graph {graph!r}.")


def build(graph: str, out: Path, label: str = "", other: tuple[str, str] | None = None,
          data_url: str | None = None, reader: str = "http://localhost:8080") -> None:
    page = (HERE / "template.html").read_text(encoding="utf-8")
    page = page.replace("/*FONTS*/", font_css())
    page = page.replace('/*READER*/"http://localhost:8080"', json.dumps(reader))
    page = page.replace('/*GRAPH_LABEL*/""', json.dumps(label, ensure_ascii=False))
    if other:
        page = page.replace("/*OTHER*/null", json.dumps(list(other), ensure_ascii=False))
    if data_url:
        page = page.replace("/*DATA_URL*/null", json.dumps(data_url))
    else:
        data = json.dumps(export(snapshot_of(graph)), ensure_ascii=False, separators=(",", ":"))
        packed = base64.b64encode(gzip.compress(data.encode("utf-8"), compresslevel=9)).decode("ascii")
        page = page.replace('/*DATA_GZIP*/""', '"' + packed + '"')
    out.write_text(page, encoding="utf-8")
    print(f"{out}: {out.stat().st_size / 1e6:.1f} MB")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--graph", help="a graph of data/graphs.json (default: the two corpus graphs)")
    parser.add_argument("--out", type=Path, help="the page to write (with --graph)")
    parser.add_argument("--label", default="", help="what the interface calls the graph")
    parser.add_argument("--data-url", help="fetch the graph from this URL instead of embedding it")
    parser.add_argument("--reader", default="http://localhost:8080",
                        help="where the app's source reader is, for 'Ver en el texto'")
    args = parser.parse_args()
    if args.graph:
        if not args.out:
            parser.error("--graph needs --out")
        build(args.graph, args.out, label=args.label, data_url=args.data_url, reader=args.reader)
        return
    for k, (graph, label, file) in enumerate(PAIR):
        o_graph, o_label, o_file = PAIR[1 - k]
        build(graph, HERE / file, label=label, other=(o_label.lower(), o_file), reader=args.reader)


if __name__ == "__main__":
    main()
