"""The app in a browser: every page renders, with no script error, no failed request and no
request outside this machine; the reader highlights a statement's sentence; the explorer finds
an entity, draws its statements in time order and leads from each to its sentence; an answer
to a question cites rows that lead to their sentences and opens its queries in the explorer (on
the answers kept in the repository: no test asks a model); the Cypher view connects Neo4j's
Browser by itself, shows it without what the view leaves out, its featured examples first and
each example described for the graph shown; the examples of the start pages and what each
graph is are shown on request.

Needs the app running with both corpus graphs (`docker compose up -d`, or the development
server) and Edge installed for Playwright. KG_APP_URL says where the app is (default
http://localhost:8080); the tests are skipped when it does not answer.
"""

import json
import os
import re
import urllib.request
from urllib.parse import urlparse

import pytest

pytestmark = pytest.mark.integration

BASE = os.environ.get("KG_APP_URL", "http://localhost:8080").rstrip("/")
LOCAL = {"localhost", "127.0.0.1"}
READER = "/fuentes/Pedro%20Aguirre%20Cerda%20(1879-1941)?parte=cronologia&desde=380&hasta=461"
SENTENCE = "1924\nEs nombrado ministro del Interior por el Presidente Arturo Alessandri Palma."
PAC = "e_e76a6a4ae998"


@pytest.fixture(scope="module")
def browser():
    try:
        urllib.request.urlopen(BASE + "/api/graphs", timeout=3)
    except OSError:
        pytest.skip(f"the app is not running at {BASE}")
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge")
        except Exception as e:  # no Edge on this machine
            pytest.skip(f"Playwright cannot start Edge: {e}")
        yield browser
        browser.close()


@pytest.fixture
def page(browser):
    """A page of a visitor who comes for the first time: the browser remembers nothing (the graph
    chosen in one test is not the graph of the next)."""
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    problems: list[str] = []
    page.on("pageerror", lambda e: problems.append(f"script error: {e}"))
    # The console's 4xx are Neo4j's answers to queries it refuses (a write; a procedure Community
    # Edition lacks, which the Browser asks for on connecting), not failures of the page.
    page.on("response", lambda r: r.status >= 400 and not (r.status < 500 and "/query/v2" in r.url)
            and problems.append(f"{r.status} {r.url}"))
    page.on("request", lambda r: urlparse(r.url).scheme in ("http", "https", "ws", "wss")
            and urlparse(r.url).hostname not in LOCAL and problems.append(f"outside request: {r.url}"))
    yield page
    context.close()
    assert problems == []


@pytest.mark.parametrize("path, heading", [
    ("/", "La historia de Chile en un grafo de conocimiento"),
    ("/explorar", "Explorar el grafo"),
    ("/preguntar", "Preguntar al grafo"),
    ("/fuentes", "Fuentes"),
    ("/acerca", "Acerca del proyecto"),
    ("/no-existe", "Página no encontrada"),
])
def test_page_renders(page, path, heading):
    page.goto(BASE + path)
    page.get_by_role("heading", level=1, name=heading).wait_for()


def test_home_offers_the_four_sections(page):
    page.goto(BASE + "/")
    names = page.locator(".offer-name").all_inner_texts()
    assert names == ["Explorar", "Preguntar", "Cypher", "Fuentes"]


def test_reader_highlights_the_sentence(page):
    page.goto(BASE + READER)
    mark = page.locator("mark.sentence-mark")
    mark.wait_for()
    assert mark.text_content() == SENTENCE


def test_sources_filter_ignores_accents(page):
    page.goto(BASE + "/fuentes")
    page.get_by_role("searchbox").fill("ibanez")
    page.get_by_role("link", name="Carlos Ibáñez del Campo (1877-1960)").wait_for()


def test_downloads_are_offered(page):
    page.goto(BASE + "/acerca#datos")
    links = page.locator(".downloads a")
    links.first.wait_for()
    hrefs = [links.nth(i).get_attribute("href") for i in range(links.count())]
    assert hrefs == ["/api/downloads/grafo-final.json.gz", "/api/downloads/grafo-de-tripletas.json.gz",
                     "/api/downloads/textos-memoria-chilena.zip"]


# --- the explorer (view 2) -----------------------------------------------------------------------

def drawn(page):
    """Wait until the explorer shows the answer to the query in the URL."""
    page.locator("svg.ex-graph, .ex-nothing").first.wait_for()
    page.wait_for_function("!document.querySelector('.ex.loading')")


def headline(page):
    return page.locator(".ex-summary h1").inner_text(), page.locator(".ex-sub span").inner_text()


def test_explorer_finds_an_entity_and_draws_its_statements(page):
    page.goto(BASE + "/explorar")
    box = page.get_by_role("combobox")
    box.fill("ibanez del campo")                                  # without accents
    first = page.locator(".ex-suggest .name").first
    first.wait_for()
    assert first.inner_text() == "Carlos Ibáñez del Campo"
    box.press("Enter")
    page.wait_for_url(lambda url: "/explorar?e=e_" in url)
    drawn(page)
    assert headline(page)[0] == "Carlos Ibáñez del Campo"
    assert page.locator(".g-row").count() > 20 and page.locator(".ex-graph .g-lane").count() >= 1
    # A chronology: the years in the margin only grow. And the drawing fits its pane.
    years = [int(y) for y in page.locator(".ex-graph .g-year").all_text_contents() if y.isdigit()]
    assert len(years) > 5 and years == sorted(years)
    assert page.evaluate("(c => c.scrollWidth <= c.clientWidth)(document.querySelector('.ex-canvas'))")


def test_explorer_search_puts_first_whom_the_graph_says_most_about(page):
    page.goto(BASE + "/explorar")
    box = page.get_by_role("combobox")
    box.fill("ohiggins")                                          # the apostrophe left out
    first = page.locator(".ex-suggest .name").first
    first.wait_for()
    assert first.inner_text() == "Bernardo O'Higgins"
    box.fill("")
    box.press_sequentially("neruda")                              # entered at once: the poet, not the books named after him
    box.press("Enter")
    page.wait_for_url(lambda url: "/explorar?e=e_" in url)
    drawn(page)
    assert headline(page)[0] == "Pablo Neruda"


def test_explorer_statement_leads_to_its_sentence(page):
    page.goto(BASE + "/explorar?fuente=Pedro%20Aguirre%20Cerda%20(1879-1941)&parte=cronologia")
    drawn(page)
    page.locator('.g-pill[aria-label^="nombrar {sujeto: Arturo Alessandri Palma"][aria-label$="1924"]').first.click()
    mark = page.locator(".ex-detail .ex-sentence mark").first
    mark.wait_for()
    assert mark.text_content() == SENTENCE
    assert "sel=s_" in page.url and page.locator(".g-pill.sel").count() == 1
    source = page.locator(".ex-detail .ex-source").first
    assert "Memoria Chilena, Biblioteca Nacional de Chile. CC BY-SA 3.0." in source.inner_text()
    source.get_by_role("link", name="Ver en el texto").click()
    highlighted = page.locator("mark.sentence-mark")
    highlighted.wait_for()
    assert highlighted.text_content() == SENTENCE
    page.go_back()                                                # back in the graph, the statement still selected
    drawn(page)
    page.locator(".g-pill.sel").wait_for()


def test_explorer_filters_are_the_url(page):
    page.goto(f"{BASE}/explorar?e={PAC}")
    drawn(page)
    before = headline(page)
    page.locator(".ex-block", has_text="Predicado").locator(".ex-facet button").first.click()
    page.wait_for_url(lambda url: "p=p_" in url)
    drawn(page)
    assert headline(page)[0].startswith("Pedro Aguirre Cerda · «") and headline(page) != before
    page.go_back()
    drawn(page)
    assert "p=p_" not in page.url and headline(page) == before


def test_explorer_period_keeps_its_own_statements_then_the_wider_spans(page):
    page.goto(f"{BASE}/explorar?e={PAC}&desde=1938&hasta=1938")
    drawn(page)
    assert "de 1938 y" in headline(page)[1] and "de períodos más amplios" in headline(page)[1]
    section = page.locator(".ex-graph .g-section")
    assert section.count() == 1 and section.text_content().startswith("Períodos más amplios")
    years = page.locator(".ex-graph .g-year")
    assert set(years.all_text_contents()) == {"1938"}
    assert years.last.bounding_box()["y"] < section.bounding_box()["y"]
    page.get_by_label("Incluir períodos más amplios").uncheck()
    page.wait_for_url(lambda url: "amplios=no" in url)
    drawn(page)
    assert page.locator(".ex-graph .g-section").count() == 0 and "amplios" not in headline(page)[1]


def test_explorer_row_of_several_sentences_shows_them_all(page):
    page.goto(f"{BASE}/explorar?e={PAC}")
    drawn(page)
    pill = page.locator('.g-pill[aria-label*="Lo afirman"]').first
    n = int(re.search(r"Lo afirman (\d+) oraciones", pill.get_attribute("aria-label")).group(1))
    pill.scroll_into_view_if_needed()
    page.wait_for_timeout(200)                                    # the scroll hides any card
    at = pill.bounding_box()
    page.mouse.move(at["x"] + at["width"] / 2, at["y"] + at["height"] / 2)
    page.mouse.move(at["x"] + at["width"] / 2 + 3, at["y"] + at["height"] / 2 + 1)
    page.locator(".ex-quote").wait_for()
    assert page.locator(".ex-quote-item").count() == min(n, 5) >= 2
    pill.click()
    page.get_by_role("heading", name=f"Las {n} oraciones que lo afirman").wait_for()
    assert page.locator(".ex-detail .ex-sentence mark").count() >= n
    page.keyboard.press("Escape")                                 # closes the detail
    page.locator(".ex-detail").wait_for(state="detached")
    assert "sel=" not in page.url


def test_explorer_keeps_the_query_in_the_other_graph(page):
    page.goto(f"{BASE}/explorar?e={PAC}&desde=1918&hasta=1930")
    drawn(page)
    assert headline(page)[0] == "Pedro Aguirre Cerda · 1918–1930"
    page.locator(".g-pill").first.click()                         # a statement selected: it is of this graph only
    page.locator(".ex-detail .ex-sentence mark").first.wait_for()
    page.get_by_role("button", name="Cerrar").click()
    page.locator(".g-pill").nth(1).click()
    page.wait_for_url(lambda url: "sel=s_" in url)
    page.set_viewport_size({"width": 1700, "height": 900})        # wide enough for the filters beside the detail
    page.get_by_role("button", name="Grafo de tripletas", exact=True).click()
    page.wait_for_url(lambda url: "grafo=corpus-final-triples" in url)
    drawn(page)
    assert f"e={PAC}" in page.url and "sel=" not in page.url and page.locator(".ex-detail").count() == 0
    assert headline(page)[0] == "Pedro Aguirre Cerda · 1918–1930" and page.locator(".g-row").count() > 5


def test_statement_link_opens_it_in_its_graph_among_its_minisite(page):
    with urllib.request.urlopen(f"{BASE}/api/graphs/corpus-final/explore?e={PAC}&desde=1924&hasta=1924") as answer:
        sid = json.load(answer)["statements"][0]["id"]
    # In a browser that remembers the other graph: the link names its own, and selects it.
    page.goto(f"{BASE}/explorar?grafo=corpus-final-triples")
    page.get_by_role("button", name="Grafo de tripletas", exact=True).and_(page.locator("[aria-pressed=true]")).wait_for()
    page.goto(f"{BASE}/afirmacion/{sid}?grafo=corpus-final")
    page.wait_for_url(lambda url: "/explorar?fuente=" in url and f"sel={sid}" in url)
    drawn(page)
    selected = page.locator(".g-pill.sel")
    selected.wait_for()
    assert selected.count() == 1
    page.locator(".ex-detail .ex-sentence mark").first.wait_for()
    assert page.locator(".graph-switch button.active").first.text_content() == "Grafo final"
    # The detail gives that link, with its graph in it.
    page.locator(".ex-details summary").click()
    link = page.get_by_role("link", name="Enlace permanente a esta afirmación")
    assert link.get_attribute("href") == f"/afirmacion/{sid}?grafo=corpus-final"


def test_explorer_entity_card_and_what_joins_two_entities(page):
    page.goto(f"{BASE}/explorar?e={PAC}&desde=1918&hasta=1930")
    drawn(page)
    box = page.locator(".g-ent").first
    name = box.get_attribute("aria-label").rsplit(", ", 1)[0]
    box.click()                                                   # one click: its card
    page.locator(".ex-detail h2", has_text=name).wait_for()
    assert "sel=e_" in page.url and "afirmaci" in page.locator(".ex-detail .ex-hint").first.inner_text()
    page.locator(".ex-details summary").click()
    assert page.locator(".ex-mentions li .route").first.inner_text()
    page.get_by_role("button", name="Ver junto a Pedro Aguirre Cerda").click()
    page.wait_for_url(lambda url: url.count("e=e_") == 2)
    drawn(page)
    assert headline(page)[0].startswith(f"Pedro Aguirre Cerda y {name}")
    assert page.locator(".ex-head .g-headlane").count() >= 2      # each of the two is a lane


# --- the questions ---------------------------------------------------------------------------------
# On the answers kept in the repository (config/ask_examples) only: no test asks a model.

APPOINTED = "¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?"


def open_example(page, question, graph=None):
    page.goto(BASE + "/preguntar" + (f"?grafo={graph}" if graph else ""))
    page.get_by_text("Ver ejemplos", exact=True).click()
    page.get_by_role("link", name=re.compile(re.escape(question))).click()
    page.locator(".ask-answer").first.wait_for()


def test_questions_start_with_the_kept_examples(page):
    page.goto(BASE + "/preguntar")
    shown = page.get_by_text("Ver ejemplos", exact=True)
    shown.wait_for()
    assert not page.locator(".ex-examples").is_visible()          # the examples are shown on request
    assert "Aguirre Cerda" not in page.locator("#ask-q").get_attribute("placeholder")
    shown.click()
    page.locator(".ex-examples a").first.wait_for()
    assert len(page.locator(".ex-examples a").all()) >= 8
    assert page.locator(".ex-examples a").first.inner_text().startswith(APPOINTED)
    assert page.get_by_role("link", name="¿Cómo se responde una pregunta?").get_attribute("href") == "/acerca#preguntas"


def test_an_answer_cites_rows_that_lead_to_their_sentences(page):
    open_example(page, APPOINTED)
    page.locator("svg.ex-graph .g-pill").first.wait_for()
    assert re.search(r"/preguntar/a_[0-9a-f]+$", page.url)
    answer = page.locator(".ask-answer").first.inner_text()
    assert "Arturo Alessandri Palma" in answer and "1924" in answer
    # The answer leads the page: its heading is the page's, and it takes the focus.
    assert page.get_by_role("heading", level=1).all_inner_texts() == ["Respuesta"]
    assert page.evaluate("document.activeElement.classList.contains('ask-result')")
    cites = page.locator(".ask-cite")
    numbers = cites.all_inner_texts()
    # The rows drawn are the rows cited, each beside the number of its citation.
    assert sorted(set(numbers)) == sorted(page.locator("svg.ex-graph .g-label.strong text").all_text_contents())
    assert page.locator("svg.ex-graph .g-pill").count() == len(set(numbers))
    assert "comprobada" in page.locator(".ask-check").first.inner_text()
    cites.first.hover()                                           # pointing at a citation lights its row
    page.locator("svg.ex-graph .g-pill.hl").first.wait_for()
    assert page.locator("svg.ex-graph .g-label.on text").text_content() == numbers[0]
    cites.first.click()                                           # selecting it opens the statement's detail
    page.wait_for_url(lambda url: "sel=s_" in url)
    quoted = page.locator(".ex-detail .ex-sentence mark").first
    quoted.wait_for()
    assert "nombrado ministro del Interior por el Presidente Arturo Alessandri Palma" in quoted.inner_text()
    page.locator(".ex-detail").get_by_role("link", name="Ver en el texto").first.click()
    mark = page.locator("mark.sentence-mark")                     # and from there, the sentence in its stored text
    mark.wait_for()
    assert mark.text_content() == SENTENCE
    page.go_back()
    page.locator(".ask-answer").first.wait_for()


def test_an_answer_shows_what_was_asked_of_the_graph_and_opens_it_in_the_explorer(page):
    open_example(page, APPOINTED)
    query = page.locator(".ask-queries li").first
    assert "Pedro Aguirre Cerda (objeto) y Ministro del Interior (atributo)" in query.locator(".ask-query").inner_text()
    found = int(re.match(r"(\d+) afirmaci", query.locator(".ask-found").inner_text()).group(1))
    page.locator(".ask-how summary").click()                      # how it was answered, for whoever asks
    how = page.locator(".ask-how").inner_text()
    assert "Un modelo leyó la pregunta" in how and "Pedro Aguirre Cerda" in how and "La aplicación comprobó el texto" in how
    query.get_by_role("link", name="Ver en el explorador").click()
    page.wait_for_url(lambda url: "/explorar?" in url and f"e={PAC}" in url)
    drawn(page)
    assert headline(page)[1].startswith(f"{found} afirmaci")      # the explorer finds what the answer said it found


def test_every_row_the_model_read_can_be_seen(page):
    open_example(page, "¿En qué año nació Pedro Lemebel?")
    page.locator("svg.ex-graph .g-pill").first.wait_for()
    cited = page.locator("svg.ex-graph .g-pill").count()
    assert "1952" in page.locator(".ask-answer").first.inner_text() and "1955" in page.locator(".ask-answer").first.inner_text()
    page.get_by_role("button", name=re.compile("Ver las \\d+ que leyó")).click()
    page.wait_for_url(lambda url: "ver=leidas" in url)
    page.wait_for_function(f"document.querySelectorAll('svg.ex-graph .g-pill').length > {cited}")
    assert page.locator("svg.ex-graph .g-label.strong").count() == cited
    assert page.locator("svg.ex-graph .g-label").count() == page.locator("svg.ex-graph .g-pill").count()


def test_when_the_graph_has_no_answer_the_application_says_so(page):
    open_example(page, "¿En qué año recibió Vicente Huidobro el Premio Nobel de Literatura?")
    assert "no tiene ninguna afirmación en que participen a la vez Vicente Huidobro y Premio Nobel de Literatura" in page.locator(".ask-answer").first.inner_text()
    assert "ningún modelo la redactó" in page.locator(".ask-check").first.inner_text()
    page.get_by_role("heading", level=2, name="Ninguna afirmación").wait_for()
    assert page.locator("svg.ex-graph").count() == 0
    bridge = page.locator(".ask-answer a").first                  # the entities that join the two, as in the explorer
    assert bridge.get_attribute("href").count("e=e_") == 3


def test_the_same_question_on_the_other_graph(page):
    open_example(page, APPOINTED, graph="corpus-final-triples")
    assert "grafo=corpus-final-triples" in page.url
    assert page.locator(".ask-form .panel-label").inner_text() == "Pregunta al grafo de tripletas"
    assert "no indica quién lo nombró" in page.locator(".ask-answer").first.inner_text()
    final = page.locator(".ask-answer").first.inner_text()
    # The other graph's answer is kept too: asking it there costs no model call.
    page.get_by_role("link", name="Preguntar lo mismo al grafo final").click()
    page.wait_for_url(lambda url: re.search(r"/preguntar/a_[0-9a-f]+", url) is not None and "corpus-final-triples" not in url)
    page.locator(".ask-answer").first.wait_for()
    assert page.locator(".ask-form .panel-label").inner_text() == "Pregunta al grafo final"
    assert "Arturo Alessandri Palma nombró" in page.locator(".ask-answer").first.inner_text() != final


# --- the Cypher view -----------------------------------------------------------------------------

def run_in_browser(page, query):
    """Put a query in the Browser's editor, as "Llevar al editor" does, and run it."""
    page.evaluate("""q => { const f = document.querySelector('iframe');
        f.contentDocument.dispatchEvent(new f.contentWindow.CustomEvent('seteditorvalue', {detail: q})) }""", query)
    page.frame_locator("iframe").locator(".cm-content").first.click()
    page.keyboard.press("Control+Enter")


def browser_connected(page, graph):
    """Wait until the Browser has connected by itself to this graph's database: its database
    overview counts the graph's nodes, as the catalogue does."""
    with urllib.request.urlopen(BASE + "/api/graphs") as answer:
        counts = next(g["counts"] for g in json.load(answer)["graphs"] if g["name"] == graph)
    nodes = sum(n for label, n in counts.items() if label != "relationships")
    page.frame_locator("iframe").get_by_text(f"Nodes ({nodes:,})").first.wait_for(timeout=30000)


def test_cypher_view_cannot_write(page):
    page.goto(BASE + "/cypher")
    browser = page.frame_locator("iframe")
    browser_connected(page, "corpus-final")
    # The console reads, whatever the Browser asks (kgapp/console.py), on a database that is
    # read-only besides (tests/test_readonly_db.py)...
    run_in_browser(page, "CREATE (n:Intruso) RETURN n")
    browser.get_by_text("Writing in read access mode not allowed").first.wait_for(timeout=15000)
    # ...even after a visitor switches the Browser to write mode.
    run_in_browser(page, ":access-mode write")
    browser.get_by_text("Access mode set to write").first.wait_for(timeout=15000)
    run_in_browser(page, "CREATE (n:Intruso) RETURN n")
    browser.get_by_text("Writing in read access mode not allowed").nth(1).wait_for(timeout=15000)


def test_cypher_view_connects_each_graph(page):
    page.goto(BASE + "/cypher")
    frame = page.locator("iframe")
    assert frame.get_attribute("src") == "/neo4j/corpus-final/browser/"
    browser_connected(page, "corpus-final")
    # The Browser shows its editor and results, with the database overview and the history
    # beside them; not its welcome frame, connection bar or other panels (kgapp/browser_proxy.py),
    # nor a first frame of its own (`:access-mode read` was one until 2026-12-02).
    browser = page.frame_locator("iframe")
    shown = [b.get_attribute("aria-label") for b in browser.locator('[data-testid="query-side-nav"] button[aria-label]').all()
             if b.is_visible()]
    assert shown == ["Database overview", "History"]
    assert not browser.get_by_test_id("instance-menu-button").is_visible()
    assert browser.get_by_text(":welcome").count() == 0
    assert browser.get_by_text(":access-mode").count() == 0
    # The examples that draw the graph best come first, all of them on request; what each graph
    # is, also on request (the same beside the graph's choice in every view).
    examples = page.locator(".cypher-panel-list .example")
    examples.first.wait_for()
    assert examples.count() == 5
    page.get_by_role("button", name="Ver los 29 ejemplos").click()
    examples.nth(28).wait_for()
    assert examples.count() == 29
    assert page.locator(".graph-info-pop").count() == 0
    page.get_by_role("button", name="¿Qué es cada grafo?").click()
    assert "Grafo de tripletas." in page.locator(".graph-info-pop").inner_text()
    page.keyboard.press("Escape")
    page.locator(".graph-info-pop").wait_for(state="detached")

    page.get_by_role("button", name="Grafo de tripletas", exact=True).click()
    page.wait_for_url("**/cypher?grafo=corpus-final-triples")
    assert frame.get_attribute("src") == "/neo4j/corpus-final-triples/browser/"
    browser_connected(page, "corpus-final-triples")
    # An example says what its query gives on the graph shown.
    page.locator(".example-head", has_text="Un hecho es un nodo").click()
    assert page.locator(".example.open p").inner_text().startswith("En este grafo no.")
