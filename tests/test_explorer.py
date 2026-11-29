"""The explorer's queries without any database: reading a request, the words of a search, the
Cypher a query becomes, and the small functions that shape an answer."""

import datetime as dt
import math

import pytest
from fastapi.testclient import TestClient

from kgapp import explorer
from kgapp.explorer import BadQuery, Query, parse
from kgapp.main import app

PAC, MISTRAL, OTHER = "e_e76a6a4ae998", "e_0aaf67b5ace7", "e_fefa0102d749"


def test_a_request_becomes_a_query():
    q = parse(e=[PAC + "~objeto", MISTRAL, PAC], modo="cualquiera", desde=1941, hasta=1938, p=["p_aba1c00c537a"],
              tipo=["PERSON", "PERSON"], fuente=["Pedro Aguirre Cerda (1879-1941)"], parte="cronologia",
              participantes=3, texto="  ministro   del Interior ")
    assert q.entities == ((PAC, "objeto"), (MISTRAL, None))        # an entity once, with the role it came with
    assert q.any and (q.year_from, q.year_to) == (1938, 1941)      # the years in order
    assert q.types == ("PERSON",) and q.part == "cronologia" and q.nary and q.text == "ministro del Interior"
    assert q.undated and q.wider and not q.empty
    assert parse().empty and not parse(modo="cualquiera", e=[PAC]).any   # "any of them" needs several
    assert not parse(sinfecha="no").undated and not parse(amplios="no").wider


@pytest.mark.parametrize("bad", [
    dict(e=["Pedro Aguirre Cerda"]), dict(e=["e_123"]), dict(e=[PAC, MISTRAL, OTHER, "e_000000000000"]),
    dict(desde=0), dict(hasta=10000), dict(p=["nombrar"]), dict(tipo=["PERSONA"]), dict(parte="notas"),
    dict(texto="x" * 201), dict(fuente=["x" * 301]),
])
def test_what_cannot_be_a_filter_is_refused(bad):
    with pytest.raises(BadQuery):
        parse(**bad)


def test_words_of_a_search():
    assert explorer.words("Ibáñez del CAMPO, O'Higgins (1810)") == ["ibanez", "del", "campo", "o", "higgins", "1810"]
    assert explorer.lucene_all("Es nombrado ministro del Interior") == "+es +nombrado +ministro +del +interior"
    # The index drops English stop words: asked for, they would find nothing.
    assert explorer.lucene_all("no aceptar") == "+aceptar" and explorer.lucene_all("a no") is None
    assert explorer.lucene_prefix("junta de gob") == "+junta +de +gob*"
    assert explorer.lucene_prefix("no") == "+no*" and explorer.lucene_prefix("¿?") is None
    # Whatever is typed, only letters and digits reach the full-text query.
    assert explorer.lucene_all('x" OR *:* AND (~) +y') == "+x +y"


def test_a_search_weighs_the_name_against_what_the_graph_says():
    fits = [explorer.fit(name, "neruda") for name in ("neruda", "neruda y yo", "pablo neruda", "neftali reyes")]
    assert fits == ["exact", "begins", "holds", "alias"]

    def score(statements, how):
        return math.log1p(statements) + explorer.FIT[how]

    # "neruda": Pablo Neruda (610 statements) before the book named "Neruda" (7), which still
    # comes before a prize that holds the name (23) and an entity found by an alias (67).
    assert score(610, "holds") > score(7, "exact") > score(23, "holds") > score(67, "alias")
    # A name that is what was typed is not passed by every larger entity that holds the word.
    assert score(1, "exact") > score(15, "holds") and score(40, "begins") > score(60, "holds")


def test_a_choice_that_does_not_apply_does_not_split_the_answers():
    # The wider spans are of a period; the statements with no time, of a query without one.
    assert explorer.settled(parse(desde=1938, sinfecha="no")) == explorer.settled(parse(desde=1938))
    assert explorer.settled(parse(e=[PAC], amplios="no")) == explorer.settled(parse(e=[PAC]))
    assert explorer.settled(parse(desde=1938, amplios="no")).wider is False
    assert explorer.settled(parse(e=[PAC], sinfecha="no")).undated is False


def test_a_query_starts_from_its_most_selective_condition():
    one, two, three = ((PAC, None),), ((PAC, None), (MISTRAL, None)), ((PAC, None), (MISTRAL, None), (OTHER, None))
    assert "fulltext.queryNodes('statement_text'" in explorer.match(Query(text="terremoto", entities=one))
    assert explorer.match(Query(entities=one)) == explorer.match(Query(entities=two)) != explorer.match(Query(entities=three))
    assert "$anchor" in explorer.match(Query(entities=two)) and "$focalKeys" in explorer.match(Query(entities=two, any=True))
    assert "doc_id IN $docs" in explorer.match(Query(sources=("x",), predicates=("p_aba1c00c537a",)))
    assert "p0.key IN $preds" in explorer.match(Query(predicates=("p_aba1c00c537a",), year_from=1920))
    assert explorer.match(Query(year_from=1920, types=("ROLE",))) == "MATCH (st:Statement)"


def test_what_a_visitor_types_is_only_ever_a_parameter():
    marker = "DETACH DELETE"
    q = parse(e=[PAC + "~" + marker], texto=marker, fuente=[marker])
    for tail in (explorer.ROWS, explorer.TOTALS, explorer.HISTOGRAM, explorer.BY_PREDICATE, explorer.BY_ENTITY,
                 explorer.BY_TYPE, explorer.BY_SOURCE, explorer.BY_ROLE):
        assert marker not in explorer.cypher(q, tail)
    p = explorer.params(q)
    assert p["focal"] == [{"key": PAC, "role": marker}] and p["docs"] == [marker, marker + "_Chronology"]
    assert p["lucene"] == "+detach +delete"


def test_the_parameters_of_a_query():
    p = explorer.params(Query(entities=((PAC, None), (MISTRAL, "a")), year_from=1938, year_to=1941,
                              sources=("Pedro Aguirre Cerda (1879-1941)",)))
    assert p["atLeast"] == 2 and p["anchor"] == PAC and p["focalKeys"] == [PAC, MISTRAL]
    assert (p["lo"], p["hi"], p["timed"]) == (dt.date(1938, 1, 1), dt.date(1941, 12, 31), True)
    assert p["docs"] == ["Pedro Aguirre Cerda (1879-1941)", "Pedro Aguirre Cerda (1879-1941)_Chronology"]
    three = ((PAC, None), (MISTRAL, None), (OTHER, None))
    # One entity: that one. Several: at least two of them, or any of them.
    assert [explorer.params(Query(entities=e, any=a))["atLeast"] for e, a in
            [((), False), (three[:1], False), (three[:2], False), (three, False), (three, True)]] == [0, 1, 2, 2, 1]
    only_from = explorer.params(Query(year_from=1900))
    assert only_from["timed"] and only_from["hi"] is None


def test_display_name_is_the_name_most_mentions_use():
    assert explorer.display_name("Arturo Alessandri", {"Arturo Alessandri Palma": 30, "Arturo Alessandri": 9}) == "Arturo Alessandri Palma"
    assert explorer.display_name("Alone", {"Alone": 3, "Hernán Díaz Arrieta": 3}) == "Alone"      # a tie stays canonical
    assert explorer.display_name("B", {"C": 2, "A": 2}) == "A" and explorer.display_name("Solo", {}) == "Solo"


def test_excerpt_is_the_unit_in_its_text():
    text = "Primera oración del texto. " + "palabra " * 60 + "La oración citada. " + "final " * 80
    start = text.index("La oración citada.")
    ex = explorer.excerpt(text, start, start + len("La oración citada."))
    assert ex["sentence"] == "La oración citada."
    assert ex["before"].startswith("…") and ex["before"].endswith("palabra ") and "Primera" not in ex["before"]
    assert ex["after"].endswith(" …") and ex["after"].startswith(" final")
    whole = explorer.excerpt("Corto. Citada. Fin.", 7, 14)
    assert whole == {"before": "Corto. ", "sentence": "Citada.", "after": " Fin."}


def test_times_that_do_not_overlap_are_another_date():
    d = dt.date
    assert explorer.apart(d(1952, 1, 1), d(1952, 12, 31), d(1955, 1, 1), d(1955, 12, 31))
    assert not explorer.apart(d(1920, 1, 1), d(1925, 12, 31), d(1923, 1, 1), d(1923, 12, 31))   # a year inside a period
    assert not explorer.apart(None, None, d(1955, 1, 1), d(1955, 12, 31))                        # one of them undated
    assert explorer.apart(d(1938, 1, 1), None, None, d(1930, 12, 31))                            # "desde 1938", "hasta 1930"


def test_arguments_keep_their_order_and_what_the_text_calls_them():
    known = {PAC: ("Pedro Aguirre Cerda", "PERSON")}
    args = explorer.arguments('[{"role": "objeto", "entity": "%s", "name": "Aguirre Cerda", "type": "PERSON"},'
                              ' {"role": "atributo", "literal": "ministro"},'
                              ' {"role": "por", "entity": "e_000000000000", "name": "alguien"}]' % PAC, known)
    assert args == [{"role": "objeto", "entity": PAC, "as": "Aguirre Cerda"}, {"role": "atributo", "literal": "ministro"},
                    {"role": "por", "literal": "alguien"}]        # an entity the graph does not have stays as text
    assert explorer.stem_of("X (1900)_Chronology") == explorer.stem_of("X (1900)") == "X (1900)"


def test_api_refuses_before_reaching_a_database(monkeypatch):
    monkeypatch.delenv("KG_DEV", raising=False)
    client = TestClient(app)
    assert client.get("/api/graphs/corpus-final/explore?e=Pedro").status_code == 400
    assert "hasta 3 entidades" in client.get("/api/graphs/corpus-final/explore", params={
        "e": [PAC, MISTRAL, OTHER, "e_000000000000"]}).json()["detail"]
    assert client.get("/api/graphs/corpus-final/explore?desde=mil").status_code == 422
    assert client.get("/api/graphs/nope/explore").status_code == 404
    assert client.get("/api/graphs/pilot-v3-01/explore").status_code == 404        # not served outside dev mode
    assert client.get("/api/graphs/corpus-final/entities/e_1").status_code == 404
    assert client.get("/api/graphs/corpus-final/statements/..%2Fx").status_code == 404
