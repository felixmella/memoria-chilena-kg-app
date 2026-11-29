"""The explorer against the pilot's database: what a query returns is what a reference filter,
written here in plain Python over the pilot's snapshot file, says it must; every sentence is
its span in the stored text; the counts of the lists add up.

Needs the pilot's container (`docker compose --profile dev up -d`, after importing it); skipped
when it is not serving.
"""

import datetime as dt
import json
import math
from collections import Counter

import pytest
from fastapi.testclient import TestClient
from neo4j.exceptions import Neo4jError, ServiceUnavailable

from kgapp import config, db, explorer, texts
from kgapp.explorer import Query, parse
from kgapp.main import app
from kgapp.snapshot import decode, read_snapshot

pytestmark = pytest.mark.integration
PILOT = config.all_graphs()["pilot-v3-01"]
RIOS, GGV, PAC, RADICAL = "e_ba239fd2943f", "e_6aff7de8513c", "e_e76a6a4ae998", "e_c3b52a90d5de"
FAR = dt.date(9999, 12, 31)


@pytest.fixture(scope="module")
def pilot():
    try:
        db.read(PILOT, "MATCH (n) RETURN count(n) AS n LIMIT 1", timeout=3)
    except (ServiceUnavailable, Neo4jError, OSError) as exc:
        pytest.skip(f"the pilot's database is not serving: {exc}")
    explorer.forget()
    return Reference(read_snapshot(PILOT.snapshot))


class Reference:
    """The pilot's snapshot, and the explorer's rules applied to it by hand."""

    def __init__(self, snap):
        self.statements = [{k: decode(v) for k, v in st.items()} for st in snap["nodes"]["Statement"]]
        self.types = {e["key"]: e["type"] for e in snap["nodes"]["Entity"]}
        self.predicate = {r["start"][1]: r["end"][1] for r in snap["relationships"] if r["type"] == "HAS_PREDICATE"}
        self.args = {st["id"]: [(a["role"], a["entity"]) for a in json.loads(st["args_json"]) if "entity" in a]
                     for st in self.statements}

    def select(self, q: Query) -> list[dict]:
        """The statements of a query, in the order of the drawing, each with its tier."""
        p = explorer.params(q)
        searched = [w for w in explorer.words(q.text) if w not in explorer.STOP_WORDS]
        if q.text and not searched:              # only words the index drops: nothing to find
            return []
        found = []
        for st in self.statements:
            args = self.args[st["id"]]
            named = sum(1 for key, role in q.entities if any(e == key and role in (None, r) for r, e in args))
            sits = st.get("time_start") or st.get("time_end")
            if named < p["atLeast"]:
                continue
            if q.predicates and self.predicate[st["id"]] not in q.predicates:
                continue
            if p["docs"] and st["doc_id"] not in p["docs"]:
                continue
            if q.part and st["doc_part"] != q.part:
                continue
            if q.nary and st["n_args"] < 3:
                continue
            if q.types and not any(self.types[e] in q.types and e not in p["focalKeys"] for _, e in args):
                continue
            if searched and not set(searched) <= set(explorer.words(st["sentence"])):
                continue
            if q.timed:
                inside = sits is not None and (p["lo"] is None or sits >= p["lo"]) and (p["hi"] is None or sits <= p["hi"])
                wider = (q.wider and p["lo"] is not None and st.get("time_start") is not None and st["time_start"] < p["lo"]
                         and (st.get("time_end") is None or st["time_end"] >= p["lo"]))
                if not (inside or wider):
                    continue
            elif sits is None and not q.undated:
                continue
            tier = 2 if sits is None else 1 if q.timed and p["lo"] is not None and sits < p["lo"] else 0
            start, end = st.get("time_start"), st.get("time_end")
            found.append({**st, "tier": tier, "sits": sits, "order": (
                tier,
                sits.year if tier == 0 else ((end or p["hi"] or FAR) - start).days if tier == 1 else 0,
                (end or FAR) if tier == 0 else FAR,
                start is None, -(start.toordinal() if start else 0), st["doc_id"], st["sentence_index"], st["id"])})
        return sorted(found, key=lambda st: st["order"])


QUERIES = [
    dict(e=[RIOS]), dict(e=[PAC]), dict(e=[GGV + "~sujeto"]), dict(e=[PAC + "~objeto"]), dict(e=[RADICAL + "~de"]),
    dict(e=[RIOS, RADICAL]), dict(e=[RIOS, RADICAL], modo="cualquiera"), dict(e=[RIOS, GGV, PAC]),
    dict(e=[RIOS, GGV, PAC], modo="cualquiera"), dict(e=[RIOS + "~sujeto", RADICAL]),
    dict(desde=1938, hasta=1941), dict(desde=1938, hasta=1941, amplios="no"), dict(desde=1946), dict(hasta=1900),
    dict(desde=1920, hasta=1920), dict(e=[PAC], desde=1938, hasta=1941), dict(sinfecha="no", e=[RIOS]),
    dict(tipo=["ORG"]), dict(tipo=["PLACE", "ROLE"], e=[GGV]), dict(participantes=3), dict(parte="cronologia"),
    dict(parte="presentacion", e=[PAC]), dict(fuente=["Pedro Aguirre Cerda (1879-1941)"]),
    dict(fuente=["Juan Antonio Ríos (1888-1946)", "El boxeo en Chile (1897-1985)"], parte="presentacion"),
    dict(texto="radical"), dict(texto="Presidente de la República"), dict(texto="terremoto", e=[PAC]),
    dict(texto="no"), dict(e=["e_000000000000"]),
]


@pytest.mark.parametrize("request_", QUERIES, ids=lambda r: json.dumps(r, ensure_ascii=False)[:60])
def test_a_query_returns_what_the_reference_selects(pilot, request_):
    q = parse(**request_)
    out = explorer.explore(PILOT, q, limit=explorer.MAX_PAGE)
    if out["missing"]["entities"]:                    # an entity this graph does not have is left out, and said
        assert out["missing"]["entities"] == ["e_000000000000"] and out["query"]["entities"] == []
        q = Query()
    want = pilot.select(q) if not q.empty else []
    assert [st["id"] for st in out["statements"]] == [st["id"] for st in want]
    assert [st["tier"] for st in out["statements"]] == [("periodo", "amplio", "sinfecha")[st["tier"]] for st in want]
    assert out["next"] is None
    tiers = Counter(st["tier"] for st in (want if not q.empty else pilot.select(q)))
    assert (out["total"], out["in_period"], out["wider"], out["undated"]) == (sum(tiers.values()), tiers[0], tiers[1], tiers[2])


def test_the_order_puts_a_date_before_the_spans_that_contain_it(pilot):
    out = explorer.explore(PILOT, parse(e=[PAC], desde=1938, hasta=1941))
    times = [(st["tier"], st["time"]["value"]) for st in out["statements"]]
    year = [t for tier, t in times if tier == "periodo" and t.startswith("1938")]
    days, whole, spans = ([t for t in year if len(t) == n] for n in (10, 4, 9))
    assert days and whole and spans
    assert year.index(days[-1]) < year.index(whole[0]) and year.index(whole[-1]) < year.index(spans[0])
    wider = [t for tier, t in times if tier == "amplio"]
    assert wider and times.index(("amplio", wider[0])) > max(i for i, (tier, _) in enumerate(times) if tier == "periodo")
    assert all(t.split("/")[0] < "1938" for t in wider)


def test_every_sentence_is_its_span_in_the_stored_text(pilot):
    out = explorer.explore(PILOT, parse(parte="cronologia"), limit=explorer.MAX_PAGE)
    by_id = {st["id"]: st for st in pilot.statements}
    assert out["statements"]
    for st in out["statements"]:
        text = texts.read_text(PILOT.text_root, by_id[st["id"]]["doc_id"])
        assert st["sentence"] == text[st["char_start"]:st["char_end"]] == by_id[st["id"]]["sentence"]
        assert st["stem"] + "_Chronology" == by_id[st["id"]]["doc_id"] and st["title"]


def test_statements_come_in_parts(pilot):
    whole = [st["id"] for st in pilot.select(parse(e=[RIOS]))]
    first = explorer.explore(PILOT, parse(e=[RIOS]), limit=30)
    second = explorer.explore(PILOT, parse(e=[RIOS]), skip=first["next"], limit=30)
    assert first["next"] == 30 and second["next"] == 60 and "total" in first and "total" not in second
    assert [st["id"] for st in first["statements"] + second["statements"]] == whole[:60]
    assert set(first["entities"]) >= {a["entity"] for st in first["statements"] for a in st["args"] if "entity" in a}


def test_the_lists_count_what_each_value_would_leave(pilot):
    q = parse(e=[RIOS], desde=1938, hasta=1946)
    out = explorer.explore(PILOT, q)
    rows = pilot.select(q)
    others = Counter(e for st in rows for e in {e for _, e in pilot.args[st["id"]]} if e != RIOS)
    assert {f["key"]: f["n"] for f in out["facets"]["entities"]["top"]} == dict(others.most_common(explorer.LISTED))
    assert out["facets"]["entities"]["total"] == len(others)
    assert {f["key"]: f["n"] for f in out["facets"]["predicates"]["top"]} == dict(
        Counter(pilot.predicate[st["id"]] for st in rows).most_common(explorer.LISTED))
    kinds = Counter(t for st in rows for t in {pilot.types[e] for _, e in pilot.args[st["id"]] if e != RIOS})
    assert {f["type"]: f["n"] for f in out["facets"]["types"]} == dict(kinds)
    assert sum(f["n"] for f in out["facets"]["sources"]["top"]) == len(rows) == out["total"]
    roles = Counter(r for st in rows for r in {r for r, e in pilot.args[st["id"]] if e == RIOS})
    assert {f["role"]: f["n"] for f in out["facets"]["roles"][RIOS]} == dict(roles)
    # A list is counted without its own filter, so that the other values stay in sight.
    narrowed = explorer.explore(PILOT, parse(e=[RIOS], desde=1938, hasta=1946, p=[out["facets"]["predicates"]["top"][0]["key"]]))
    assert narrowed["facets"]["predicates"] == out["facets"]["predicates"] and narrowed["total"] < out["total"]
    # The histogram is the result over time without the period: it holds every dated statement.
    assert sum(n for _, n in out["histogram"]) == sum(1 for st in pilot.select(parse(e=[RIOS])) if st["sits"])


def test_the_start_page_has_the_whole_graph_over_time(pilot):
    out = explorer.explore(PILOT, Query())
    dated = [st for st in pilot.statements if st.get("time_start") or st.get("time_end")]
    assert out["total"] == len(pilot.statements) == 213 and out["minisites"] == 4
    assert sum(n for _, n in out["histogram"]) == len(dated) and out["statements"] == [] and "facets" not in out


def test_two_entities_that_share_nothing_get_what_connects_them(pilot):
    pairs = {frozenset(e for _, e in args) for args in pilot.args.values()}
    apart = next((a, b) for a in (GGV, PAC) for b in pilot.types if a != b and not any({a, b} <= p for p in pairs)
                 and any(a in p for p in pairs) and any({b, x} <= p and {a, x} <= {e for q in pairs if a in q for e in q}
                                                        for p in pairs for x in p if x not in (a, b)))
    out = explorer.explore(PILOT, parse(e=list(apart)))
    assert out["total"] == 0 and out["bridges"]
    for bridge in out["bridges"]:
        assert bridge["a"] == sum(1 for args in pilot.args.values() if {apart[0], bridge["key"]} <= {e for _, e in args})
        assert bridge["b"] == sum(1 for args in pilot.args.values() if {apart[1], bridge["key"]} <= {e for _, e in args})


def test_search_finds_an_entity_by_any_name_without_accents(pilot):
    found = explorer.search(PILOT, "rios")
    assert found[0]["key"] == RIOS and found[0]["name"] == "Juan Antonio Ríos" and found[0]["type"] == "PERSON"
    assert found[0]["statements"] == sum(1 for args in pilot.args.values() if RIOS in {e for _, e in args})
    assert found[0]["years"] and found[0]["minisites"] >= 1
    assert explorer.search(PILOT, "AGUIRRE cer")[0]["key"] == PAC          # as typed so far
    assert explorer.search(PILOT, "  ") == [] and explorer.search(PILOT, "zzzz") == []


def test_search_puts_first_the_entity_the_graph_says_most_about(pilot):
    uses = Counter(e for args in pilot.args.values() for _, e in args)
    for typed in ("de", "chile", "partido", "pedro", "gobierno", "aguirre"):
        found = explorer.search(PILOT, typed, 30)
        assert found and len({f["key"] for f in found}) == len(found)
        scores = [math.log1p(uses[f["key"]]) + explorer.FIT[explorer.fit(" ".join(explorer.words(f["name"])), typed)]
                  for f in found]
        assert scores == sorted(scores, reverse=True)
        for f in found:
            if typed in " ".join(explorer.words(f["name"])):
                assert f["matched"] is None
            elif f["matched"] is not None:            # found by another of its names: the one that holds the words
                assert typed in " ".join(explorer.words(f["matched"]))


def test_statement_detail(pilot):
    for st in pilot.statements[::9]:
        out = explorer.statement(PILOT, st["id"])
        assert out["excerpt"]["sentence"] == st["sentence"] and out["compact"] == st["compact"]
        assert [(a["role"], a.get("entity")) for a in out["args"] if "entity" in a] == pilot.args[st["id"]]
        assert out["source"]["url"].startswith("https://www.memoriachilena.gob.cl/")
        text = texts.read_text(PILOT.text_root, st["doc_id"])
        assert out["excerpt"]["before"].lstrip("…") in text and out["excerpt"]["after"].rstrip("… ") in text
        mine = sorted(pilot.args[st["id"]])
        for v in out["versions"]:                     # the same predicate and entities in the same roles, elsewhere
            assert sorted(pilot.args[v["id"]]) == mine and pilot.predicate[v["id"]] == pilot.predicate[st["id"]]
    assert explorer.statement(PILOT, "s_000000000000") is None


def test_entity_card(pilot):
    card = explorer.entity(PILOT, PAC)
    mine = [args for args in pilot.args.values() if PAC in {e for _, e in args}]
    assert card["name"] == "Pedro Aguirre Cerda" and card["statements"] == len(mine)
    assert {r["role"]: r["n"] for r in card["roles"]} == dict(Counter(r for args in mine for r in {r for r, e in args if e == PAC}))
    assert card["with"][0]["n"] == Counter(e for args in mine for e in {e for _, e in args} if e != PAC).most_common(1)[0][1]
    assert card["mentions"] and all(m["name"] and m["route"] for m in card["mentions"])
    assert explorer.entity(PILOT, "e_000000000000") is None


def test_api_serves_the_explorer(pilot, monkeypatch):
    monkeypatch.setenv("KG_DEV", "1")
    client = TestClient(app)
    out = client.get("/api/graphs/pilot-v3-01/explore", params={"e": [PAC], "desde": 1938, "hasta": 1941}).json()
    assert out == json.loads(json.dumps(explorer.explore(PILOT, parse(e=[PAC], desde=1938, hasta=1941))))
    assert client.get("/api/graphs/pilot-v3-01/entities", params={"q": "aguirre"}).json()[0]["key"] == PAC
    assert client.get(f"/api/graphs/pilot-v3-01/entities/{PAC}").json()["name"] == "Pedro Aguirre Cerda"
    sid = out["statements"][0]["id"]
    assert client.get(f"/api/graphs/pilot-v3-01/statements/{sid}").json()["id"] == sid
    assert client.get("/api/graphs/pilot-v3-01/statements/s_000000000000").status_code == 404
