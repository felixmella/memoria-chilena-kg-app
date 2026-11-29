"""The app in a browser: every page renders, with no script error, no failed request and no
request outside this machine; the reader highlights a statement's sentence; the Cypher view
connects Neo4j's Browser by itself.

Needs the app running with both corpus graphs (`docker compose up -d`, or the development
server) and Edge installed for Playwright. KG_APP_URL says where the app is (default
http://localhost:8080); the tests are skipped when it does not answer.
"""

import os
import urllib.request
from urllib.parse import urlparse

import pytest

pytestmark = pytest.mark.integration

BASE = os.environ.get("KG_APP_URL", "http://localhost:8080").rstrip("/")
LOCAL = {"localhost", "127.0.0.1"}
READER = "/fuentes/Pedro%20Aguirre%20Cerda%20(1879-1941)?parte=cronologia&desde=380&hasta=461"
SENTENCE = "1924\nEs nombrado ministro del Interior por el Presidente Arturo Alessandri Palma."


@pytest.fixture(scope="module")
def browser_page():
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
        page = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
        problems: list[str] = []
        page.on("pageerror", lambda e: problems.append(f"script error: {e}"))
        page.on("response", lambda r: r.status >= 400 and problems.append(f"{r.status} {r.url}"))
        page.on("request", lambda r: urlparse(r.url).scheme in ("http", "https", "ws", "wss")
                and urlparse(r.url).hostname not in LOCAL and problems.append(f"outside request: {r.url}"))
        yield page, problems
        browser.close()


@pytest.fixture
def page(browser_page):
    page, problems = browser_page
    problems.clear()
    yield page
    assert problems == []


@pytest.mark.parametrize("path, heading", [
    ("/", "La historia de Chile en un grafo de conocimiento"),
    ("/explorar", "Explorar"),
    ("/preguntar", "Preguntar"),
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


def run_in_browser(page, query):
    """Put a query in the Browser's editor, as "Llevar al editor" does, and run it."""
    page.evaluate("""q => { const f = document.querySelector('iframe');
        f.contentDocument.dispatchEvent(new f.contentWindow.CustomEvent('seteditorvalue', {detail: q})) }""", query)
    page.frame_locator("iframe").locator(".cm-content").first.click()
    page.keyboard.press("Control+Enter")


def test_cypher_view_cannot_write(page):
    page.goto(BASE + "/cypher")
    browser = page.frame_locator("iframe")
    browser.get_by_text("Grafo final (corpus-final)").first.wait_for(timeout=30000)
    # The Browser connects in read access mode and refuses a write itself...
    run_in_browser(page, "CREATE (n:Intruso) RETURN n")
    browser.get_by_text("Writing in read access mode not allowed").first.wait_for(timeout=15000)
    # ...and a visitor who switches it to write mode meets the read-only database.
    run_in_browser(page, ":access-mode write")
    browser.get_by_text("Access mode set to write").first.wait_for(timeout=15000)
    run_in_browser(page, "CREATE (n:Intruso) RETURN n")
    browser.get_by_text("The database is in read-only mode").first.wait_for(timeout=15000)


def test_cypher_view_connects_each_graph(page):
    page.goto(BASE + "/cypher")
    frame = page.locator("iframe")
    assert frame.get_attribute("src") == "/neo4j/corpus-final/browser/"
    page.frame_locator("iframe").get_by_text("Grafo final (corpus-final)").first.wait_for(timeout=30000)

    page.get_by_role("button", name="Grafo de tripletas", exact=True).click()
    page.wait_for_url("**/cypher?grafo=corpus-final-triples")
    assert frame.get_attribute("src") == "/neo4j/corpus-final-triples/browser/"
    page.frame_locator("iframe").get_by_text("Grafo de tripletas (corpus-final-triples)").first.wait_for(timeout=30000)
