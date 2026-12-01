"""Screenshots of the running app: the explorer's, for docs/EXPLORER.md, and the figures of the
report's chapter 6 and its annex.

    .venv/Scripts/python docs/explorer/shoot.py [name ...]                       # docs/explorer/sketches/
    .venv/Scripts/python docs/explorer/shoot.py --set informe --out informe/imagenes --scale 2

Needs the app with both corpus graphs (http://localhost:8080) and Edge for Playwright, as
tests/test_ui.py. Every shot is a URL of the app, so each can be opened and looked at live.
"""

import argparse
import json
import urllib.request
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PAC, MISTRAL, INSTITUTO = "e_e76a6a4ae998", "e_0aaf67b5ace7", "e_e49fbc1d0dc7"
PORTALES, JARA = "e_12be5ef24594", "e_f9a33f8a517c"
NOMBRAR, ESTUDIAR = "p_aba1c00c537a", "p_1d4d6c819a82"
MINISITE = quote("Pedro Aguirre Cerda (1879-1941)")
NAMED_1924 = "s_f5f78d8c7897"       # «1924. Es nombrado ministro del Interior por el Presidente Arturo Alessandri Palma.»
WIDE = (1600, 1000)                 # room for the filters, the drawing and the detail side by side
PAGE = (1200, 700)                  # a figure of the report: text still legible at the width of a page

# name: (path and query, (width, height), what to do before the shot, what of the page to keep)
SHOTS = {
    "01-inicio": ("/explorar", None, "examples", None),
    "02-una-entidad": (f"/explorar?e={PAC}&desde=1938&hasta=1941", None, None, None),
    "03-afirmacion": (f"/explorar?e={PAC}&desde=1918&hasta=1930&sel={NAMED_1924}", WIDE, None, None),
    "04-dos-entidades": (f"/explorar?e={MISTRAL}&e={PAC}", None, None, None),
    "05-predicado-y-periodo": (f"/explorar?p={NOMBRAR}&desde=1920&hasta=1940", None, None, None),
    "06-entidad-en-un-rol": (f"/explorar?e={INSTITUTO}~en&p={ESTUDIAR}", None, None, None),
    "07-minisitio": (f"/explorar?fuente={MINISITE}", None, None, None),
    "08-entidad": (f"/explorar?e={PAC}&desde=1918&hasta=1930&sel={MISTRAL}", WIDE, None, None),
    "09-grafo-final": (f"/explorar?e={PAC}&desde=1918&hasta=1930", None, None, None),
    "10-grafo-de-tripletas": (f"/explorar?e={PAC}&desde=1918&hasta=1930&grafo=corpus-final-triples", None, None, None),
    "11-oracion-al-apuntar": (f"/explorar?e={INSTITUTO}~en&p={ESTUDIAR}", None, "point", None),
    "12-periodo-y-mas-amplios": (f"/explorar?e={PAC}&desde=1938&hasta=1938", None, "section", None),
}

# The report's figures (informe/imagenes/app-*.png): the first five are chapter 6's.
INFORME = {
    "app-explorador": (f"/explorar?e={PAC}&desde=1938&hasta=1941", (1200, 620), None, None),
    "app-detalle": (f"/explorar?e={PAC}&desde=1918&hasta=1930&sel={NAMED_1924}", (1200, 884), None, ".ex"),
    "app-grafo-final": (f"/explorar?e={PAC}&desde=1924&hasta=1924&amplios=no", PAGE, None, "drawing"),
    "app-grafo-tripletas": (f"/explorar?e={PAC}&desde=1924&hasta=1924&amplios=no&grafo=corpus-final-triples", PAGE, None, "drawing"),
    "app-inicio": ("/", (1200, 690), None, None),
    "app-explorar-inicio": ("/explorar", (1200, 900), None, None),
    "app-dos-entidades": (f"/explorar?e={MISTRAL}&e={PAC}", (1200, 800), None, None),
    "app-rol": (f"/explorar?e={INSTITUTO}~en&p={ESTUDIAR}", (1200, 720), "point", None),
    "app-periodo": (f"/explorar?e={PAC}&desde=1938&hasta=1938", (1200, 720), "section", None),
    "app-entidad": (f"/explorar?e={PAC}&desde=1918&hasta=1930&sel={MISTRAL}", (1200, 884), None, ".ex"),
    "app-puentes": (f"/explorar?e={PORTALES}&e={JARA}", (1200, 560), None, None),
    "app-lector": (f"/fuentes/{MINISITE}?parte=cronologia&desde=380&hasta=461", (860, 620), None, None),
    "app-cypher": ("/cypher", (1440, 860), "cypher", None),     # narrower, the Browser's own panel covers its editor
}


def point(page, base):
    """Point at the first row that several sentences state: the card shows them all."""
    pill = page.locator('.g-pill[aria-label*="Lo afirman"]').first
    pill.scroll_into_view_if_needed()
    page.wait_for_timeout(250)
    at = pill.bounding_box()
    page.mouse.move(at["x"] + at["width"] / 2, at["y"] + at["height"] / 2)
    page.mouse.move(at["x"] + at["width"] / 2 + 3, at["y"] + at["height"] / 2 + 1)
    page.locator(".ex-quote").wait_for()


def section(page, base):
    """Scroll to where the statements of the period end and the wider spans begin."""
    page.evaluate("""() => {
        const pane = document.querySelector('.ex-canvas'), mark = document.querySelector('.ex-graph .g-section')
        pane.scrollTop += mark.getBoundingClientRect().top - pane.getBoundingClientRect().top - pane.clientHeight / 2
    }""")
    page.wait_for_timeout(250)


def cypher(page, base):
    """Run the example «La misma vida, como grafo» in Neo4j's Browser, as the view's button does,
    and let its force layout settle: Neo4j's own drawing of what the explorer draws."""
    with urllib.request.urlopen(base + "/api/examples") as answer:
        query = next(e["query"] for e in json.load(answer) if e["number"] == "5")
    with urllib.request.urlopen(base + "/api/graphs") as answer:
        counts = next(g["counts"] for g in json.load(answer)["graphs"] if g["name"] == "corpus-final")
    frame = page.frame_locator("iframe")
    # Connected by itself: its database overview counts the graph's nodes.
    nodes = sum(n for label, n in counts.items() if label != "relationships")
    frame.get_by_text(f"Nodes ({nodes:,})").first.wait_for(timeout=30000)
    page.evaluate("""q => { const f = document.querySelector('iframe');
        f.contentDocument.dispatchEvent(new f.contentWindow.CustomEvent('seteditorvalue', {detail: q})) }""", query)
    frame.locator(".cm-content").first.click()
    page.keyboard.press("Control+Enter")
    frame.get_by_role("button", name="Zoom to fit").wait_for(timeout=30000)
    # Room for the drawing: the Browser's panel of the database and the result's own are closed.
    frame.locator('[aria-label="Database overview"]').click()
    frame.locator('[aria-label="Toggle graph details panel"]').click()
    page.wait_for_timeout(8000)
    frame.get_by_role("button", name="Zoom to fit").click()
    page.mouse.move(8, 400)                     # off the button: its tooltip is not part of the picture
    page.wait_for_timeout(1500)


def examples(page, base):
    """Open the start page's examples, which are shown on request."""
    page.get_by_text("Ver ejemplos", exact=True).click()
    page.locator(".ex-examples a").first.wait_for()
    page.locator(".ex-hist svg").wait_for()     # the whole graph over time, which may come later
    page.mouse.move(8, 400)                     # off the examples: nothing pointed at in the picture


BEFORE = {"point": point, "section": section, "cypher": cypher, "examples": examples}


def kept(page, keep):
    """The part of the page a shot keeps: all of it, one element, or the drawing alone (the
    columns' header and the rows, across the pane)."""
    if keep is None:
        return {}
    if keep != "drawing":
        return {"clip": page.locator(keep).first.bounding_box()}
    return {"clip": page.evaluate("""() => {
        const pane = document.querySelector('.ex-pane').getBoundingClientRect()
        const head = document.querySelector('.ex-colhead').getBoundingClientRect()
        const rows = document.querySelector('svg.ex-graph').getBoundingClientRect()
        return {x: pane.left, y: head.top, width: pane.width, height: rows.bottom - head.top + 4}
    }""")}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("names", nargs="*", help="the shots to take (all of the set when none is named)")
    parser.add_argument("--set", choices=("sketches", "informe"), default="sketches")
    parser.add_argument("--out", type=Path, help="where to write them (the sketches go to docs/explorer/sketches)")
    parser.add_argument("--base", default="http://localhost:8080")
    parser.add_argument("--scale", type=float, default=1, help="pixels per CSS pixel (2 or 3 for print)")
    args = parser.parse_args()
    shots = SHOTS if args.set == "sketches" else INFORME
    unknown = [n for n in args.names if n not in shots]
    if unknown:
        parser.error(f"no such shot: {', '.join(unknown)} (there are: {', '.join(shots)})")
    if args.set == "informe" and not args.out:
        parser.error("--set informe needs --out (the report's folder of images)")
    out = args.out or HERE / "sketches"
    out.mkdir(parents=True, exist_ok=True)
    base = args.base.rstrip("/")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        for name in args.names or shots:
            path, size, before, keep = shots[name]
            width, height = size or (1440, 900)
            # A context per shot: the graph one shot names is not the graph of the next.
            context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=args.scale)
            page = context.new_page()
            page.goto(base + path)
            if path.startswith("/explorar"):
                page.locator("svg.ex-graph, .ex-start, .ex-nothing").first.wait_for()
                page.wait_for_function("!document.querySelector('.ex.loading')")
                if "sel=" in path:
                    page.locator(".ex-detail h3").first.wait_for()
            elif path.startswith("/fuentes/"):
                page.locator("mark.sentence-mark").wait_for()
            page.wait_for_timeout(600)
            if before:
                BEFORE[before](page, base)
            page.screenshot(path=str(out / f"{name}.png"), **kept(page, keep))
            context.close()
            print(name)
        browser.close()


if __name__ == "__main__":
    main()
