"""The screenshots of view 3 (docs/questions/sketches/), taken from the running application.

    .venv/Scripts/python docs/questions/shoot.py [name ...] [--out DIR] [--scale N] [--width W] [--height H]

They show the answers kept in the repository (config/ask_examples), so taking them asks no
model. Needs the app at KG_APP_URL (default http://localhost:8080) and Edge for Playwright.
The report's figures, with --scale 2: 01-un-hecho-con-roles with --width 1560 --height 560
(app-pregunta.png), and 07-dos-pasos-y-como-se-respondio and 02-el-mismo-en-tripletas with
--width 1500 --height 800 (app-pregunta-como.png and app-pregunta-tripletas.png).
"""

import argparse
import json
import os
import urllib.request
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

BASE = os.environ.get("KG_APP_URL", "http://localhost:8080").rstrip("/")
FINAL, TRIPLES = "corpus-final", "corpus-final-triples"
APPOINTED = "¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?"

# name: (graph, the example's question or None for the start page, what to do before the picture)
SHOTS = {
    "00-inicio": (FINAL, None, None),
    "01-un-hecho-con-roles": (FINAL, APPOINTED, "cite"),
    "02-el-mismo-en-tripletas": (TRIPLES, APPOINTED, None),
    "03-dos-entidades": (FINAL, "¿Qué relación hubo entre Gabriela Mistral y Pedro Aguirre Cerda?", None),
    "04-dos-versiones": (FINAL, "¿En qué año nació Pedro Lemebel?", None),
    "05-una-lista": (FINAL, "¿Quiénes recibieron el Premio Nacional de Literatura en la década de 1950?", None),
    "06-un-periodo": (FINAL, "¿Qué pasó en Chile en 1891?", None),
    "07-dos-pasos-y-como-se-respondio": (FINAL, "¿Qué otras obras escribió el autor de Martín Rivas?", "how"),
    "08-una-cita-seleccionada": (FINAL, "¿Qué relación hubo entre Gabriela Mistral y Pedro Aguirre Cerda?", "select"),
    "09-no-esta-en-el-grafo": (FINAL, "¿En qué año recibió Vicente Huidobro el Premio Nobel de Literatura?", None),
    "10-lo-que-leyo": (FINAL, "¿En qué año nació Pedro Lemebel?", "read"),
    "11-al-apuntar-a-una-cita": (FINAL, "¿Qué relación hubo entre Gabriela Mistral y Pedro Aguirre Cerda?", "hover"),
    "12-quien-fue": (FINAL, "¿Quién fue Salvador Allende?", None),
}


def examples(graph: str) -> dict[str, str]:
    with urllib.request.urlopen(f"{BASE}/api/graphs/{graph}/ask/examples") as res:
        return {e["question"]: e["id"] for e in json.load(res)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*")
    parser.add_argument("--out", default=str(Path(__file__).resolve().parent / "sketches"))
    parser.add_argument("--scale", type=float, default=1.5)
    parser.add_argument("--width", type=int, default=1600)
    parser.add_argument("--height", type=int, default=900)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ids = {graph: examples(graph) for graph in (FINAL, TRIPLES)}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": args.width, "height": args.height}, device_scale_factor=args.scale)
        for name, (graph, question, action) in SHOTS.items():
            if args.names and name not in args.names:
                continue
            if question is None:
                page.goto(f"{BASE}/preguntar?grafo={graph}")
                page.get_by_text("Ver ejemplos", exact=True).click()       # shown on request
                page.locator(".ex-examples a").first.wait_for()
                page.mouse.move(8, 400)                                     # nothing pointed at
            else:
                page.goto(f"{BASE}/preguntar/{quote(ids[graph][question])}?grafo={graph}")
                page.locator(".ask-answer").first.wait_for()
                page.locator("svg.ex-graph, .ex-nothing").first.wait_for()
            page.wait_for_timeout(600)
            if action == "how":
                page.click(".ask-how summary")
                page.eval_on_selector(".ask-side", "el => { el.scrollTop = el.scrollHeight }")
            elif action == "select":
                page.locator(".ask-cite").nth(5).click()
                page.locator(".ex-detail .ex-sentence").wait_for()
            elif action == "read":
                page.locator(".ask-summary .ex-link").click()
                page.wait_for_url(lambda url: "ver=leidas" in url)
            elif action == "cite":                                         # the drawing lit, as in print
                page.locator(".ask-cite").first.hover()
            elif action == "hover":
                page.locator(".ask-cite").nth(6).hover()
                page.locator("svg.ex-graph .g-pill.hl").first.hover()
                page.locator(".ex-quote").wait_for()
            page.wait_for_timeout(400)
            page.screenshot(path=str(out / f"{name}.png"))
            print(name)
        browser.close()


if __name__ == "__main__":
    main()
