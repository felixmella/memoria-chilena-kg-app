"""The API, the example queries and the Browser proxy's headers and adaptations, without any
database."""

import io
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient

from kgapp import browser_proxy, config, examples, sources
from kgapp.main import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("KG_DEV", raising=False)
    return TestClient(app)


def test_graphs_lists_the_corpus_graphs(client):
    body = client.get("/api/graphs").json()
    assert body["default"] == "corpus-final"
    names = [g["name"] for g in body["graphs"]]
    assert names == ["corpus-final", "corpus-final-triples"]
    final = body["graphs"][0]
    assert final["counts"]["Statement"] == 53331 and final["label"] == "Grafo final"


def test_unknown_graph_is_404(client):
    assert client.get("/api/graphs/nope/status").status_code == 404
    assert client.get("/neo4j/nope/browser/").status_code == 404
    # A dev graph is not served outside dev mode.
    assert client.get("/neo4j/pilot-v3-01/browser/").status_code == 404


def test_sources_api(client):
    listing = client.get("/api/sources").json()
    assert len(listing["minisites"]) == 991 and listing["attribution"]["license"] == "CC BY-SA 3.0"
    doc = client.get("/api/sources/Pedro Aguirre Cerda (1879-1941)").json()
    assert doc["url"].startswith("https://www.memoriachilena.gob.cl/")
    assert client.get("/api/sources/nada").status_code == 404


def test_downloads(client):
    listing = {d["file"]: d for d in client.get("/api/downloads").json()}
    assert set(listing) == {"grafo-final.json.gz", "grafo-de-tripletas.json.gz", "textos-memoria-chilena.zip"}

    # A graph is its snapshot, byte for byte.
    res = client.get("/api/downloads/grafo-final.json.gz")
    assert res.status_code == 200 and res.headers["content-type"] == "application/gzip"
    assert res.content == config.served_graphs()["corpus-final"].snapshot.read_bytes()
    assert listing["grafo-final.json.gz"]["bytes"] == len(res.content)

    # The texts: every stored file, the manifest and the attribution.
    res = client.get("/api/downloads/textos-memoria-chilena.zip")
    assert "attachment" in res.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(res.content)) as z:
        names = z.namelist()
        assert "LEEME.txt" in names and "manifest.json" in names
        assert len([n for n in names if n.startswith("textos/")]) == len(list(sources.TEXT_ROOT.glob("*.txt")))
        leeme = z.read("LEEME.txt").decode("utf-8")
        assert "CC BY-SA 3.0" in leeme and "18 de noviembre de 2026" in leeme
        chronology = z.read("textos/Pedro Aguirre Cerda (1879-1941)_Chronology.txt").decode("utf-8")
        assert chronology[380:461].endswith("por el Presidente Arturo Alessandri Palma.")

    assert client.get("/api/downloads/pilot-v3-01.json.gz").status_code == 404
    assert client.get("/api/downloads/..%2Fgraphs.json").status_code == 404


def test_examples_file_parses_completely():
    exs = examples.load()
    numbers = [e["number"] for e in exs]
    assert len(exs) == 29 and len(set(numbers)) == len(numbers)
    assert {e["kind"] for e in exs} == {"grafo", "tabla"}
    assert [e["number"] for e in exs if e["apoc"]] == ["15", "25", "26", "27"]
    assert [e["number"] for e in exs if e["featured"]] == ["3", "5", "6", "7", "26"]
    assert all(e["kind"] == "grafo" for e in exs if e["featured"])
    # Where a query gives something else on the grafo de tripletas, its description there.
    assert [e["number"] for e in exs if e["triples"]] == [
        "3", "4", "5", "6", "7", "8", "9", "11", "12", "15", "17", "23", "26", "27"]
    assert len({e["section"] for e in exs}) == 3
    for e in exs:
        assert e["title"] and e["query"] and not e["query"].startswith("//")
        assert examples.TRIPLES not in e["description"] + e["triples"]


def test_example_format():
    text = """// preamble, ignored
// ## Sección uno
// === 1. Primera  [grafo]
// Una descripción
// en dos líneas.
MATCH (n) RETURN n
// un comentario dentro de la consulta
LIMIT 1

// === 1b. Segunda  [tabla; APOC; destacada]
// Lo que dice en el grafo final.
// Tripletas: Lo que dice en el de
// tripletas.
RETURN 1
"""
    first, second = examples.parse(text)
    assert first.title == "Primera" and first.section == "Sección uno" and first.kind == "grafo"
    assert first.description == "Una descripción en dos líneas." and first.triples == ""
    assert first.query == "MATCH (n) RETURN n\n// un comentario dentro de la consulta\nLIMIT 1"
    assert not first.featured
    assert second.number == "1b" and second.kind == "tabla" and second.apoc and second.featured
    assert second.description == "Lo que dice en el grafo final."
    assert second.triples == "Lo que dice en el de tripletas." and second.query == "RETURN 1"


def test_proxy_allows_framing_by_this_origin_only():
    neo4j_csp = ("default-src 'self'; script-src 'self' cdn.segment.com; base-uri 'none'; "
                 "frame-ancestors 'none'; connect-src 'self' ws: wss:")
    csp = browser_proxy.frameable_csp(neo4j_csp)
    assert "frame-ancestors 'self'" in csp and "'none'; connect-src" not in csp
    assert "base-uri 'none'" in csp and "script-src 'self' cdn.segment.com" in csp
    headers = browser_proxy.response_headers(httpx.Headers({
        "X-Frame-Options": "DENY", "Content-Security-Policy": neo4j_csp,
        "Content-Type": "text/html", "Content-Length": "10", "Connection": "keep-alive"}))
    lower = {k.lower(): v for k, v in headers.items()}
    assert "x-frame-options" not in lower and "content-length" not in lower and "connection" not in lower
    assert lower["content-type"] == "text/html"
    assert "frame-ancestors 'self'" in lower["content-security-policy"]
    # The Browser as the Cypher view shows it: its page with the style that hides what the view
    # leaves out, its entry script with two of its switches off, any other file as it is.
    page = browser_proxy.adapted("", b"<html><head><title>Neo4j</title></head><body></body></html>")
    assert page.count(b"<style>") == 1 and page.index(b"<style>") < page.index(b"</head>")
    assert b'aria-label="Settings"' in page and b'aria-label="History"' not in page
    entry = b'capabilities:{"framework:connection-bar":!0,"query:welcome-frame":!0,"query:community-punch-out":!0}'
    off = browser_proxy.adapted("assets/index-BssdZn5i.js", entry)
    assert off == entry.replace(b'welcome-frame":!0', b'welcome-frame":!1').replace(b'punch-out":!0', b'punch-out":!1')
    assert browser_proxy.adapted("assets/other-chunk.js", entry) == entry
