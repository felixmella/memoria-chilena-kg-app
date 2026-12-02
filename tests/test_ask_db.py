"""The questions (view 3) against the pilot's database, with a model that answers from a script:
names are linked to the pilot's entities, a planned query is the explorer's own query and
widens when it finds nothing, an answer cites rows whose sentences are their spans in the stored
texts, and the API streams the steps and keeps the answer. No paid call.

Needs the pilot's container (`docker compose --profile dev up -d`, after importing it); skipped
when it is not serving.
"""

import json

import pytest
from fastapi.testclient import TestClient
from neo4j.exceptions import Neo4jError, ServiceUnavailable

from kgapp import ask, asklog, config, db, explorer, llm, main, texts

pytestmark = pytest.mark.integration
PILOT = config.all_graphs()["pilot-v3-01"]
PAC, RIOS, GGV = "e_e76a6a4ae998", "e_ba239fd2943f", "e_6aff7de8513c"
APPOINTED = "s_08a6f14a5025"       # nombrar {sujeto: Arturo Alessandri Palma, objeto: Pedro Aguirre Cerda, atributo: «ministro del Interior»}, 1924
NAMING = "p_aba1c00c537a"          # the pilot's canonical predicate of «nombrar» and «designar», which it labels «designar»
QUESTION = "¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?"
USING = {"leer": "guion", "consultar": "guion", "responder": "guion"}


@pytest.fixture(scope="module")
def pilot():
    try:
        db.read(PILOT, "MATCH (n) RETURN count(n) AS n LIMIT 1", timeout=3)
    except (ServiceUnavailable, Neo4jError, OSError) as exc:
        pytest.skip(f"the pilot's database is not serving: {exc}")
    explorer.forget()
    return PILOT


def scripted(read, plans, written):
    """A model that reads, plans and writes what the test says. `written` may be a function of
    what the writer was sent."""
    left = list(plans)

    def answer(step, system, user):
        if step == "leer":
            return read
        if step == "consultar":
            return left.pop(0)
        return written(user) if callable(written) else written
    return llm.Fake(answer)


def query(entities=(), verbs=(), words="", lo=None, hi=None, mode="todas"):
    return {"entidades": [{"id": h, "rol": r} for h, r in entities], "modo": mode, "predicados": list(verbs), "desde": lo, "hasta": hi,
            "palabras": words, "tipo_participante": None}


READ = {"ambito": "grafo", "menciones": ["Pedro Aguirre Cerda"], "desde": None, "hasta": None, "tipo": "hecho"}


# --- linking -------------------------------------------------------------------------------------------

def test_a_mention_is_linked_by_name_by_a_name_almost_like_it_or_not_at_all(pilot):
    found, how = ask.link(pilot, "Pedro Aguirre Cerda")
    assert how == "nombre" and found[0]["key"] == PAC and found[0]["type"] == "PERSON" and found[0]["statements"] > 30
    found, how = ask.link(pilot, "don Pedro Aguirre Cerda")
    assert how == "nombre" and found[0]["key"] == PAC
    found, how = ask.link(pilot, "Aguirre Serda")
    assert how == "parecido" and found[0]["key"] == PAC
    assert ask.link(pilot, "Violeta Parra") == ([], "") and ask.link(pilot, "¿?") == ([], "")


def test_a_profile_says_in_which_roles_and_predicates_an_entity_takes_part(pilot):
    prof = ask.profile(pilot, PAC)
    assert {"role", "pkey", "label", "n"} <= set(prof["rows"][0])
    assert any(r["role"] == "objeto" and r["pkey"] == NAMING for r in prof["rows"])
    total = db.read(pilot, "MATCH (:Entity {key: $k})<-[a:ARG]-(s:Statement) RETURN count(DISTINCT [s.id, a.role]) AS n", {"k": PAC})[0]["n"]
    assert sum(r["n"] for r in prof["rows"]) >= total - 2          # every statement by role (one without a canonical predicate may be missing)
    text = ask.profile_text(pilot, prof)
    assert text.startswith("     perfil: sujeto (") and "aparece con:" in text


# --- a planned query ---------------------------------------------------------------------------------------

def test_a_planned_query_is_the_explorers_own_and_widens(pilot):
    found = ask.run_query(pilot, query([("E1", "objeto")], ["nombrar", "designar"]), {"E1": PAC})
    assert [lv["name"] for lv in found["levels"]] == ["como se planteó", "sin fijar los roles", "todo lo de estas entidades"]
    totals = [lv["total"] for lv in found["levels"]]
    assert totals[0] == 3 and totals[0] <= totals[1] <= totals[2] == 39
    own = [st for st in found["statements"] if st["level"] == 0]
    assert APPOINTED in [st["id"] for st in own] and len(own) == 3
    # Each level is a page of the explorer: its URL gives the same statements there.
    asked = explorer.parse(e=[f"{PAC}~objeto"], p=[v.split("=")[1] for v in found["levels"][0]["url"].split("&") if v.startswith("p=")])
    assert {st["id"] for st in explorer.explore(pilot, asked)["statements"]} == {st["id"] for st in own}
    assert len({st["id"] for st in found["statements"]}) == len(found["statements"]) == 39
    for st in found["statements"]:
        assert texts.read_text(pilot.text_root, st["stem"] + ("_Chronology" if st["part"] == "cronologia" else ""))[st["char_start"]:st["char_end"]] == st["sentence"]


def test_a_query_that_names_nothing_the_graph_has_is_no_query(pilot):
    assert ask.run_query(pilot, query([("E9", None)]), {"E1": PAC}) is None
    assert ask.run_query(pilot, query(), {}) is None
    words = ask.run_query(pilot, query(words="boxeo"), {})
    assert len(words["levels"]) == 1 and words["levels"][0]["total"] > 0          # without entities the words are not dropped


# --- the whole of it ------------------------------------------------------------------------------------------

def test_a_question_is_answered_from_the_rows_its_queries_select(pilot):
    client = scripted(READ, [{"consultas": [query([("E1", "objeto")], ["nombrar"])], "ver_antes": False}],
                      lambda sent: {"respuesta": "Arturo Alessandri Palma lo nombró ministro del Interior en 1924 [2][77]. Fue en 1930.", "en_grafo": True})
    steps = list(ask.answer(pilot, QUESTION, client, USING))
    assert [s["step"] for s in steps] == ["leer", "enlazar", "consultar", "redactar", "respuesta"]
    found, trace = steps[-1]["answer"], steps[-1]["trace"]
    assert found["kind"] == "modelo" and found["inGraph"] and found["graph"] == "pilot-v3-01" and found["id"].startswith("a_")
    assert found["stats"]["dropped"] == 1 and "[77]" not in found["text"]            # a row that was not read
    assert [s["flags"] for s in found["sentences"]] == [[], ["sin cita"]]            # a year with no citation
    cited = [r for r in found["rows"] if r["cited"]]
    assert [r["n"] for r in cited] == [2] and cited[0]["statements"][0]["id"] == APPOINTED and cited[0]["own"]
    assert found["focal"] == [PAC] and found["entities"][PAC] == {"name": "Pedro Aguirre Cerda", "type": "PERSON"}
    assert found["queries"][0]["levels"][0]["title"] == "Pedro Aguirre Cerda (objeto) · «designar»"
    assert found["linked"][0]["candidates"][0]["chosen"] is True
    # What the writer was sent: the rows in the notation, and no sentence of a source.
    sent = client.calls[-1].sent
    assert "nombrar {sujeto: Arturo Alessandri Palma, objeto: Pedro Aguirre Cerda, atributo: «ministro del Interior»}, 1924" in sent
    assert "Es nombrado ministro del Interior" not in sent
    assert [c["step"] for c in trace["calls"]] == ["leer", "consultar", "responder"] and trace["setup"] == ask.setup(USING)
    for row in found["rows"]:
        for st in row["statements"]:
            doc = st["stem"] + ("_Chronology" if st["part"] == "cronologia" else "")
            assert texts.read_text(pilot.text_root, doc)[st["char_start"]:st["char_end"]] == st["sentence"]
            assert "level" not in st and st["tier"] in ("periodo", "sinfecha")


def test_a_question_in_two_steps_sees_the_first_result_before_the_second(pilot):
    plans = [{"consultas": [query([("E1", "objeto")], ["nombrar"])], "ver_antes": True},
             {"consultas": [query([("E2", None)])], "ver_antes": False}]
    client = scripted(READ, plans, {"respuesta": "Nada [1].", "en_grafo": True})
    found, trace = ask.ask(pilot, "¿Qué hizo quien nombró a Pedro Aguirre Cerda?", client, USING)
    second = client.calls[2].sent
    assert "Resultado de tus consultas anteriores" in second and "[E" in second.split("Resultado de tus consultas anteriores")[1]
    assert len(found["queries"]) == 2 and len(trace["steps"]) == 2 and [c["step"] for c in found["stats"]["calls"]].count("consultar") == 2


def test_when_no_query_finds_a_statement_no_model_writes(pilot):
    read = {**READ, "menciones": ["Pedro Aguirre Cerda", "Gabriel González Videla"]}
    client = scripted(read, [{"consultas": [query([("E1", None), ("E3", None)], ["nombrar"])], "ver_antes": False}], {"respuesta": "no", "en_grafo": True})
    found, _ = ask.ask(pilot, "¿Qué relación hubo entre ellos?", client, USING)
    handles = [c["key"] for item in found["linked"] for c in item["candidates"]]
    assert GGV in handles
    if found["kind"] == "aplicacion":                     # they share no statement in the pilot
        assert not found["inGraph"] and found["rows"] == [] and "a la vez" in found["text"]
        assert [c.step for c in client.calls] == ["leer", "consultar"]


def test_what_is_no_question_for_the_graph_stops_at_the_reading(pilot):
    client = scripted({"ambito": "fuera", "menciones": [], "desde": None, "hasta": None, "tipo": "hecho"}, [], {})
    found, _ = ask.ask(pilot, "Escribe un poema", client, USING)
    assert found["kind"] == "fuera" and not found["inGraph"] and found["text"] == ask.OUT_OF_SCOPE and len(client.calls) == 1


def test_a_model_that_fails_is_an_answer_too(pilot):
    # The provider refusing the key is no fault: the questions pause (the page shows a notice).
    def refuse(step, system, user):
        raise llm.ModelError("refused", "402")
    found, trace = ask.ask(pilot, QUESTION, llm.Fake(refuse), USING)
    assert found["kind"] == "pausa" and found["text"] == ask.PAUSED and trace["failed"].startswith("refused")

    def busy(step, system, user):
        raise llm.ModelError("busy", "503")
    found, _ = ask.ask(pilot, QUESTION, llm.Fake(busy), USING)
    assert found["kind"] == "error" and found["text"] == ask.FAILED["busy"]

    def write_badly(step, system, user):
        if step == "responder":
            raise llm.ModelError("invalid", "length")
        return READ if step == "leer" else {"consultas": [query([("E1", "objeto")], ["nombrar"])], "ver_antes": False}
    found, _ = ask.ask(pilot, QUESTION, llm.Fake(write_badly), USING)
    assert found["kind"] == "sin_texto" and found["text"] == ask.NOT_WRITTEN and len(found["rows"]) > 0      # the rows are still shown


# --- the API ---------------------------------------------------------------------------------------------------

def test_the_api_streams_the_steps_keeps_the_answer_and_gives_it_again(pilot, monkeypatch, tmp_path):
    monkeypatch.setenv("KG_DEV", "1")
    monkeypatch.setenv("KG_VAR", str(tmp_path))
    asked = []

    def answer(step, system, user):
        asked.append(step)
        if step == "leer":
            return READ
        if step == "consultar":
            return {"consultas": [query([("E1", "objeto")], ["nombrar"])], "ver_antes": False}
        return {"respuesta": "Arturo Alessandri Palma lo nombró en 1924 [2].", "en_grafo": True}
    monkeypatch.setattr(main, "_ask", {"client": llm.Fake(answer), "limits": asklog.Limits(visitor_per_minute=2)})
    client = TestClient(main.app)
    res = client.post("/api/graphs/pilot-v3-01/ask", json={"question": QUESTION})
    lines = [json.loads(line) for line in res.text.splitlines()]
    assert res.status_code == 200 and [e["step"] for e in lines] == ["leer", "enlazar", "consultar", "redactar", "respuesta"]
    first = lines[-1]["answer"]
    assert first["kind"] == "modelo" and "trace" not in lines[-1] and "kept" not in first
    assert client.get(f"/api/answers/{first['id']}").json()["text"] == first["text"]
    # The same question again: the kept answer, and no model.
    again = [json.loads(line) for line in client.post("/api/graphs/pilot-v3-01/ask", json={"question": QUESTION.lower()}).text.splitlines()]
    assert again[0]["answer"]["id"] == first["id"] and again[0]["answer"]["kept"] is True and asked.count("leer") == 1
    # Asked anew, it counts against the visitor's limit: the third question within the minute is refused.
    assert client.post("/api/graphs/pilot-v3-01/ask", json={"question": QUESTION, "again": True}).status_code == 200
    refused = client.post("/api/graphs/pilot-v3-01/ask", json={"question": QUESTION, "again": True})
    assert refused.status_code == 429 and "minuto" in refused.json()["detail"]
    assert asked.count("leer") == 2


def test_a_refused_key_pauses_the_questions_and_they_try_again_later(pilot, monkeypatch, tmp_path):
    monkeypatch.setenv("KG_DEV", "1")
    monkeypatch.setenv("KG_VAR", str(tmp_path))
    working, asked = [True], []

    def answer(step, system, user):
        asked.append(step)
        if not working[0]:
            raise llm.ModelError("refused", "402")
        if step == "leer":
            return READ
        if step == "consultar":
            return {"consultas": [query([("E1", "objeto")], ["nombrar"])], "ver_antes": False}
        return {"respuesta": "Arturo Alessandri Palma lo nombró en 1924 [2].", "en_grafo": True}
    monkeypatch.setattr(main, "_ask", {"client": llm.Fake(answer), "limits": asklog.Limits()})
    client = TestClient(main.app)
    events = lambda res: [json.loads(line) for line in res.text.splitlines()]
    assert client.post("/api/graphs/pilot-v3-01/ask", json={"question": QUESTION}).status_code == 200    # kept
    assert client.get("/api/ask").json()["pause"] is None

    # The balance runs out: a question gets the notice, not an answer, and the questions pause.
    working[0] = False
    other = "¿Quién fue Pedro Aguirre Cerda?"
    assert events(client.post("/api/graphs/pilot-v3-01/ask", json={"question": other})) == [{"step": "pausa", "message": ask.PAUSED}]
    status = client.get("/api/ask").json()
    assert status["available"] is False and status["pause"] == ask.PAUSED
    # Meanwhile nothing is asked of the provider, and the kept answers are still given.
    before = len(asked)
    assert events(client.post("/api/graphs/pilot-v3-01/ask", json={"question": other}))[0]["step"] == "pausa"
    assert events(client.post("/api/graphs/pilot-v3-01/ask", json={"question": QUESTION}))[0]["answer"]["kept"] is True
    assert len(asked) == before

    # After the pause, the next question tries again: a renewed balance takes over by itself.
    main._ask["paused"] -= main.PAUSE + 1
    working[0] = True
    assert client.get("/api/ask").json() | {"models": None} == {"available": True, "pause": None, "question_chars": 300, "models": None}
    assert events(client.post("/api/graphs/pilot-v3-01/ask", json={"question": other}))[-1]["step"] == "respuesta"
