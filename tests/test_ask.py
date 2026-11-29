"""The questions (view 3) without a database and without a model: the model client against a
made-up endpoint, what a model's answer is reduced to before it is used, the choice of rows,
the checks of an answer, the log and the limits, and the API's refusals."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from kgapp import ask, ask_prompts, asklog, explorer, llm, main

NAMES = {"entities": {"e_a": ("Pedro Aguirre Cerda", "PERSON"), "e_b": ("Arturo Alessandri Palma", "PERSON"),
                      "e_c": ("Ministro del Interior", "ROLE"), "e_d": ("Gabriela Mistral", "PERSON")},
         "predicates": {"p_1": "nombrar", "p_2": "designar"}, "sources": {}}


class Graph:
    name = "fake"
    text_root = "nowhere"


@pytest.fixture
def named(monkeypatch):
    monkeypatch.setattr(explorer, "names", lambda graph: NAMES)
    return Graph()


def statement(sid, predicate, args, when=None, title="Un minisitio", sentence="Una oración.", level=0):
    start = f"{when}-01-01" if when else None
    return {"id": sid, "tier": "periodo", "predicate": predicate, "predicate_text": predicate, "canonical": "p_1",
            "args": args, "time": {"value": str(when) if when else None, "kind": "year", "start": start, "end": start, "explicit": True},
            "stem": title, "title": title, "part": "cronologia", "unit": 1, "char_start": 0, "char_end": 12,
            "sentence": sentence, "level": level}


def ent(role, key):
    return {"role": role, "entity": key, "as": NAMES["entities"][key][0]}


def result(statements, levels=1, entities=("e_a",), open_=False, verbs=()):
    return {"planned": {"predicados": list(verbs), "palabras": "", "modo": "todas"}, "entities": list(entities), "open": open_,
            "levels": [{"name": f"nivel {i}", "title": f"consulta {i}", "url": "", "total": len(statements), "minisites": 2,
                        "years": [1918, 1924], "top": [], "kinds": {"PERSON": 3}, "bridges": []} for i in range(levels)],
            "statements": statements, "unresolved": []}


# --- notation ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("value, words", [
    ("1924", "1924"), ("1973-09-11", "11 sep 1973"), ("1973-09", "sep 1973"), ("1938/1941", "1938–1941"),
    ("1920/..", "desde 1920"), ("../1900", "hasta 1900"), ("XIX", "s. XIX"), (None, ""),
])
def test_a_time_reads_as_the_explorer_writes_it(value, words):
    assert ask.fmt_time(value) == words


def test_a_statement_is_written_in_the_reports_notation(named):
    st = statement("s_1", "nombrar", [ent("sujeto", "e_b"), ent("objeto", "e_a"), {"role": "atributo", "literal": "ministro"}], 1924)
    assert ask.notation(st, NAMES["entities"]) == "nombrar {sujeto: Arturo Alessandri Palma, objeto: Pedro Aguirre Cerda, atributo: «ministro»}, 1924"


def test_identical_statements_have_one_key_whatever_their_sentence():
    a = statement("s_1", "nombrar", [ent("sujeto", "e_b"), {"role": "atributo", "literal": "Ministro"}], 1924, sentence="Una.")
    b = statement("s_2", "nombrar", [{"role": "atributo", "literal": "ministro"}, ent("sujeto", "e_b")], 1924, sentence="Otra.")
    c = statement("s_3", "nombrar", [ent("sujeto", "e_b"), {"role": "atributo", "literal": "ministro"}], 1925)
    assert ask.same_key(a) == ask.same_key(b) != ask.same_key(c)


# --- what a model says is reduced to what it may say ------------------------------------------------

def test_a_reading_holds_only_what_a_reading_may_hold():
    read = ask.clean_reading({"ambito": "grafo", "menciones": ["  Pedro   Aguirre Cerda ", "pedro aguirre cerda", "x" * 200, 7, *"abcdefgh"],
                              "desde": 1941, "hasta": 1938, "tipo": "poema", "otra": "cosa"})
    assert read["menciones"][0] == "Pedro Aguirre Cerda" and len(read["menciones"]) == ask.MAX_MENTIONS
    assert all(len(m) <= 80 for m in read["menciones"])
    assert (read["desde"], read["hasta"], read["tipo"], read["ambito"]) == (1938, 1941, "hecho", "grafo")
    assert set(read) == {"ambito", "menciones", "desde", "hasta", "tipo"}
    assert ask.clean_reading({"ambito": "fuera"})["ambito"] == "fuera"
    assert ask.clean_reading({"desde": True, "hasta": "1900"})["desde"] is None


def test_a_plan_holds_only_queries_of_the_shape_and_size_allowed():
    plan = ask.clean_plan({"consultas": [
        {"entidades": [{"id": "[E1]", "rol": " OBJETO "}, {"id": 3}, "E2", {"id": "E2", "rol": ""}, {"id": "E3"}, {"id": "E4"}],
         "modo": "borrar", "predicados": ["nombrar", 5, "x" * 99] + ["v"] * 20, "desde": 1924, "hasta": 99999,
         "palabras": "y" * 200, "tipo_participante": "ANIMAL"},
        "no es una consulta", {}, {}, {}], "ver_antes": "sí"})
    first = plan["consultas"][0]
    assert first["entidades"] == [{"id": "E1", "rol": "objeto"}, {"id": "E2", "rol": None}, {"id": "E3", "rol": None}]
    assert first["modo"] == "todas" and first["tipo_participante"] is None
    assert first["predicados"][0] == "nombrar" and len(first["predicados"]) <= 12 and all(len(p) <= 60 for p in first["predicados"])
    assert (first["desde"], first["hasta"], len(first["palabras"])) == (1924, None, 60)
    assert len(plan["consultas"]) <= ask.MAX_QUERIES and plan["ver_antes"] is False


def test_a_verb_names_the_predicates_with_that_label_or_a_member_of_weight(monkeypatch):
    known = {"uses": {"p_nombrar": 449, "p_director": 3, "p_estudiar": 419, "p_recibir": 1079},
             "labels": {"nombrar": {"p_nombrar"}, "nombrar director": {"p_director"}, "estudiar": {"p_estudiar"}, "recibir": {"p_recibir"}},
             "members": {"designar": {"p_nombrar"}, "obtener": {"p_recibir"}}}       # «recibir estudios», used once, is not here
    monkeypatch.setattr(ask, "_predicates", lambda name: known)
    assert ask.resolve_predicates(Graph(), ["Nombrar"], None) == ["p_nombrar", "p_director"]
    assert ask.resolve_predicates(Graph(), ["designar", "obtener"], None) == ["p_recibir", "p_nombrar"]
    assert ask.resolve_predicates(Graph(), ["recibir"], None) == ["p_recibir"]
    assert ask.resolve_predicates(Graph(), ["nombrar"], {"p_director"}) == ["p_director"]
    assert ask.resolve_predicates(Graph(), ["volar", ""], None) == []


# --- the rows the writer reads ----------------------------------------------------------------------

def test_identical_statements_fold_and_a_querys_own_rows_come_before_its_context(named):
    own = [statement("s_1", "nombrar", [ent("objeto", "e_a")], 1924, sentence="Una."),
           statement("s_2", "nombrar", [ent("objeto", "e_a")], 1924, sentence="Otra.")]
    wider = [statement(f"s_c{i}", "viajar", [ent("sujeto", "e_a"), {"role": "a", "literal": f"lugar {i}"}], 1930 + i, level=1) for i in range(50)]
    res = result(own + wider, levels=2, verbs=["nombrar"])
    rows = ask.select(named, "¿Quién nombró a Pedro Aguirre Cerda?", [res])
    assert [len(g["all"]) for g in rows if g["own"]] == [2]
    assert rows[0]["n"] == 1 and rows[0]["own"] and [g["n"] for g in rows] == list(range(1, len(rows) + 1))
    assert sum(1 for g in rows if not g["own"]) == ask.CONTEXT_ROWS
    assert (res["own_level"], res["own_rows"], res["read"]) == (0, 1, 1 + ask.CONTEXT_ROWS)


def test_a_query_that_only_found_everything_about_its_entities_reads_little(named):
    wider = [statement(f"s_{i}", "viajar", [ent("sujeto", "e_a"), {"role": "a", "literal": f"lugar {i}"}], 1900 + i, level=2) for i in range(90)]
    res = result(wider, levels=3, verbs=["medir"])
    assert len(ask.select(named, "¿Cuánto medía?", [res])) == ask.FALLBACK_ROWS and res["own_level"] == 2


def test_a_life_is_read_across_its_decades_within_the_budget(named):
    many = [statement(f"s_{i}", "viajar", [ent("sujeto", "e_a"), {"role": "a", "literal": f"lugar {i}"}], 1900 + i % 80) for i in range(400)]
    rows = ask.select(named, "quien fue pedro aguirre cerda", [result(many, open_=True)])
    assert len(rows) == ask.BUDGET_ROWS
    decades = {int(g["st"]["time"]["start"][:3]) for g in rows}
    assert decades == set(range(190, 198))
    assert [g["order"] for g in rows] == sorted(g["order"] for g in rows)            # still in the explorer's order


def test_two_queries_share_the_budget_and_no_statement_is_read_twice(named):
    a = [statement(f"s_{i}", "viajar", [ent("sujeto", "e_a"), {"role": "a", "literal": f"lugar {i}"}], 1900 + i % 50) for i in range(200)]
    rows = ask.select(named, "q", [result(a, open_=True), result(a[:30] + [statement("s_x", "morir", [ent("sujeto", "e_a")], 1941)], open_=True)])
    ids = [st["id"] for g in rows for st in g["all"]]
    assert len(ids) == len(set(ids)) and len(rows) <= ask.BUDGET_ROWS and rows[-1]["query"] == 1


# --- the checks ---------------------------------------------------------------------------------------

@pytest.fixture
def read_rows(named):
    statements = [
        statement("s_1", "nombrar", [ent("sujeto", "e_b"), ent("objeto", "e_a"), ent("atributo", "e_c")], 1924, title="Pedro Aguirre Cerda (1879-1941)"),
        statement("s_2", "nombrar", [ent("sujeto", "e_a"), ent("objeto", "e_d"), {"role": "atributo", "literal": "profesora de Castellano"}], 1918),
    ]
    res = result(statements)
    rows = ask.select(named, "¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?", [res])
    return named, rows, [res]


QUESTION = "¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?"


def test_a_citation_of_a_row_that_was_not_read_is_taken_out(read_rows):
    graph, rows, results = read_rows
    got = ask.check(graph, "Arturo Alessandri Palma lo nombró en 1924 [1][7]. También [C3] nombró a Gabriela Mistral en 1918 [2, 9].", rows, results, QUESTION)
    assert got["dropped"] == ["7", "9", "C3"] and got["cited"] == [1, 2] and "[7]" not in got["text"] and "[C3]" not in got["text"]
    assert got["flagged"] == 0


def test_a_year_or_a_name_that_its_citation_does_not_hold_is_marked(read_rows):
    graph, rows, results = read_rows
    got = ask.check(graph, "Arturo Alessandri Palma lo nombró en 1925 [1]. Lo nombró Carlos Ibáñez [1]. Fue ministro del Interior [1].", rows, results, QUESTION)
    assert [s["flags"] for s in got["sentences"]] == [["año 1925"], ["nombre Carlos", "nombre Ibáñez"], []]
    assert got["flagged"] == 2


def test_a_sentence_that_states_a_year_without_citing_is_marked_and_a_comment_is_not(read_rows):
    graph, rows, results = read_rows
    got = ask.check(graph, "Fue ministro entre 1924 y 1925. Arturo Alessandri Palma lo nombró [1]. Ambas versiones provienen de minisitios distintos "
                           "(«Pedro Aguirre Cerda (1879-1941)»).", rows, results, QUESTION)
    assert [s["flags"] for s in got["sentences"]] == [["sin cita"], [], []]


def test_a_count_must_be_the_databases_and_cite_its_query(read_rows):
    graph, rows, results = read_rows
    ask.context(graph, QUESTION, "lista", results, rows)                     # a list: the query is counted
    assert results[0]["counted"]
    got = ask.check(graph, "El grafo registra 2 afirmaciones de 2 minisitios [C1]. Son 57 personas [C1].", rows, results, QUESTION)
    assert [s["flags"] for s in got["sentences"]] == [[], ["número 57"]] and got["queries_cited"] == ["C1"]
    ask.context(graph, QUESTION, "hecho", results, rows)                     # a fact that fits: no count to cite
    assert not results[0]["counted"]
    assert ask.check(graph, "Son 2 afirmaciones [C1].", rows, results, QUESTION)["dropped"] == ["C1"]


def test_the_writer_reads_rows_in_the_notation_with_their_minisites(read_rows):
    graph, rows, results = read_rows
    text = ask.context(graph, QUESTION, "hecho", results, rows)
    assert "[1] nombrar {sujeto: Arturo Alessandri Palma, objeto: Pedro Aguirre Cerda, atributo: Ministro del Interior}, 1924 — «Pedro Aguirre Cerda (1879-1941)»" in text
    assert text.startswith(f"Pregunta: «{QUESTION}»") and "Una oración." not in text      # statements, never sentences


def test_a_miscopied_word_asks_for_another_writing_and_good_spanish_does_not():
    assert ask.near("lastrria", "lastarria") and ask.near("interio", "interior") and ask.near("afirmasiones", "afirmaciones")
    assert not ask.near("socorrio", "socorrer") and not ask.near("caben", "caben")
    given = "José Victorino Lastarria ingresó al Instituto Nacional; 58 afirmaciones"
    plain = {"unknown_words": [], "sentences": [{"flags": []}]}
    assert ask.miscopied({**plain, "sentences": [{"flags": ["nombre Lastrria"]}]}, given)
    assert ask.miscopied({**plain, "unknown_words": ["afirmasiones"]}, given)
    assert not ask.miscopied({**plain, "unknown_words": ["socorrio", "caben"]}, given)
    assert not ask.miscopied({**plain, "sentences": [{"flags": ["nombre Europa", "año 1906"]}]}, given)


def test_when_nothing_is_found_the_application_says_what_it_looked_for(named):
    both = result([], entities=("e_a", "e_d"))
    both["levels"][-1]["bridges"] = [{"key": "e_b", "name": "Arturo Alessandri Palma"}]
    text, bridges = ask.nothing_found(named, [{}], [], [both])
    assert text == "El grafo no tiene ninguna afirmación en que participen a la vez Pedro Aguirre Cerda y Gabriela Mistral." and bridges
    assert ask.nothing_found(named, [{}], [], [result([])])[0] == "El grafo no tiene afirmaciones de Pedro Aguirre Cerda que respondan esta pregunta."
    assert ask.nothing_found(named, [], ["Mundial de 2010"], [])[0] == "El grafo no tiene ninguna entidad con el nombre «Mundial de 2010»."


def test_the_prompts_ask_for_what_the_code_reads():
    for schema, fields in ((ask_prompts.READ_SCHEMA, {"ambito", "menciones", "desde", "hasta", "tipo"}),
                           (ask_prompts.PLAN_SCHEMA, {"consultas", "ver_antes"}), (ask_prompts.WRITE_SCHEMA, {"respuesta", "en_grafo"})):
        assert set(schema["required"]) == fields == set(schema["properties"]) and schema["additionalProperties"] is False
    assert set(ask.models()) == {"leer", "consultar", "responder"} and "OPENAI" not in json.dumps(llm.settings()).upper()


# --- the model client -----------------------------------------------------------------------------------

def endpoint(*replies):
    """A made-up endpoint that answers each call with the next reply: (status, content)."""
    seen, left = [], list(replies)

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        status, content = left.pop(0)
        if status != 200:
            return httpx.Response(status, text=str(content))
        return httpx.Response(200, json={"choices": [{"message": {"content": content}, "finish_reason": "stop"}],
                                         "usage": {"prompt_tokens": 100, "completion_tokens": 20, "estimated_cost": 0.00002,
                                                   "prompt_tokens_details": {"cached_tokens": 64}}})
    return llm.Http("https://example.invalid/v1", "clave", transport=httpx.MockTransport(handler)), seen


def test_a_call_sends_the_models_own_parameters_and_reads_its_json():
    client, seen = endpoint((200, '{"respuesta": "Sí [1].", "en_grafo": true}'))
    model = ask.models()["consultar"]
    found, calls = client.ask("consultar", model, "sistema", "usuario", ask_prompts.PLAN_SCHEMA, 700)
    assert found == {"respuesta": "Sí [1].", "en_grafo": True} and len(calls) == 1
    sent = seen[0]
    assert sent["model"] == model and sent["max_tokens"] == 700 and sent["temperature"] == 0 and sent["reasoning_effort"] == "none"
    assert sent["response_format"]["json_schema"]["schema"] == ask_prompts.PLAN_SCHEMA and "json" not in sent
    assert [m["role"] for m in sent["messages"]] == ["system", "user"]
    call = calls[0]
    assert (call.prompt_tokens, call.completion_tokens, call.cached_tokens, call.cost) == (100, 20, 64, 0.00002)
    assert "sent" not in call.public() and call.sent == "usuario"


def test_an_answer_that_is_not_json_is_asked_for_once_more():
    client, seen = endpoint((200, 'Claro: {"a": 1'), (200, '```json\n{"a": 1}\n```'))
    found, calls = client.ask("leer", "org/modelo@variante", "s", "u", {}, 100)
    assert found == {"a": 1} and len(calls) == 2 and seen[0]["model"] == "org/modelo"
    client, _ = endpoint((200, "no"), (200, "[1, 2]"))
    with pytest.raises(llm.ModelError) as failed:
        client.ask("leer", "m", "s", "u", {}, 100)
    assert failed.value.kind == "invalid"


@pytest.mark.parametrize("status, kind", [(401, "refused"), (402, "refused"), (429, "busy"), (503, "busy"), (422, "request")])
def test_a_refusal_of_the_endpoint_says_whose_it_is(status, kind):
    client, _ = endpoint((status, "no"))
    with pytest.raises(llm.ModelError) as failed:
        client.ask("leer", "m", "s", "u", {}, 100)
    assert failed.value.kind == kind


def test_without_a_key_there_is_no_client(monkeypatch):
    monkeypatch.setattr(llm, "load_env", lambda: None)
    monkeypatch.delenv("DEEPINFRA_API_KEY", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    assert llm.from_env() is None
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434/v1")
    assert llm.from_env().base_url == "http://localhost:11434/v1"


# --- the log and the limits ---------------------------------------------------------------------------------

def an_answer(answer_id="a_1", kind="modelo", graph="corpus-final", question="¿Quién fue Allende?"):
    return {"id": answer_id, "graph": graph, "question": question, "asked_at": f"2026-11-30T10:00:0{answer_id[-1]}+00:00",
            "kind": kind, "inGraph": kind == "modelo", "text": "…", "stats": {"seconds": 3.1, "cost": 0.0004}}


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setenv("KG_VAR", str(tmp_path))
    monkeypatch.setattr(asklog, "EXAMPLES", tmp_path / "ejemplos")
    asklog._examples.cache_clear()
    yield tmp_path
    asklog._examples.cache_clear()


def test_an_answer_is_kept_and_found_again_for_the_same_question_graph_and_setup(log):
    key = ask.normal("¿Quién fue  ALLENDE?")
    assert key == "quien fue allende" == ask.normal("quien fue allende")
    asklog.save(an_answer("a_1"), {"calls": []}, key, "v1|m")
    asklog.save(an_answer("a_2"), {"calls": []}, key, "v1|m")
    asklog.save(an_answer("a_3", kind="error"), {"calls": []}, key, "v1|m")
    assert asklog.get("a_1")["id"] == "a_1" and asklog.get("a_9") is None
    assert asklog.find("corpus-final", key, "v1|m")["id"] == "a_2"            # the last one worth giving again
    assert asklog.find("corpus-final", key, "v2|m") is None                   # other prompts or models: ask again
    assert asklog.find("corpus-final-triples", key, "v1|m") is None
    assert (log / "ask.sqlite").is_file()


def test_an_example_of_the_repository_answers_without_the_log(log):
    key = ask.normal("¿Quién fue Allende?")
    file = asklog.keep_example(an_answer("a_5"), key)
    assert file.is_file() and [a["id"] for a in asklog.examples("corpus-final")] == ["a_5"]
    assert asklog.get("a_5")["example"] and asklog.find("corpus-final", key, "cualquiera")["id"] == "a_5"
    asklog.keep_example(an_answer("a_6"), key)                                # a new answer to the same question replaces it
    assert [a["id"] for a in asklog.examples("corpus-final")] == ["a_6"] and not file.exists()


def test_a_visitor_and_everyone_may_ask_only_so_much():
    limits = asklog.Limits(visitor_per_minute=2, visitor_per_hour=3, everyone_per_minute=4, at_once=1)
    assert limits.take("a", 0) is None and limits.take("a", 1) is None
    assert "minuto" in limits.take("a", 2)                                    # a third within the minute
    assert limits.take("a", 100) is None
    assert "hora" in limits.take("a", 200)                                    # a fourth within the hour
    assert limits.take("a", 3700) is None                                     # the hour has passed
    assert limits.take("b", 3701) is None and limits.take("c", 3702) is None and limits.take("d", 3703) is None
    assert "muchas preguntas" in limits.take("e", 3704)                       # everyone together
    assert limits.slots.acquire(blocking=False) and not limits.slots.acquire(blocking=False)


# --- the API's refusals ---------------------------------------------------------------------------------------

@pytest.fixture
def client(monkeypatch, log):
    monkeypatch.delenv("KG_DEV", raising=False)
    monkeypatch.setattr(main, "_ask", {"client": None, "limits": asklog.Limits()})
    return TestClient(main.app)


def test_the_api_says_whether_questions_can_be_asked(client):
    body = client.get("/api/ask").json()
    assert body["available"] is False and body["question_chars"] == 300 and set(body["models"]) == {"leer", "consultar", "responder"}
    assert client.get("/api/graphs/corpus-final/ask/examples").json() == []
    assert client.get("/api/answers/a_nada").status_code == 404


def test_a_question_is_refused_before_any_model_or_database(client):
    ask_ = lambda q: client.post("/api/graphs/corpus-final/ask", json={"question": q})  # noqa: E731
    assert ask_("  ¿? ").status_code == 400
    assert ask_("a" * 301).status_code == 400
    assert client.post("/api/graphs/nope/ask", json={"question": "¿Quién?"}).status_code == 404
    assert ask_("¿Quién fue Allende?").status_code == 503                    # no key: nothing to ask


def test_a_kept_answer_is_given_without_a_model(client):
    key = ask.normal("¿Quién fue Allende?")
    asklog.save(an_answer("a_1"), {"calls": []}, key, ask.setup(ask.models()))
    res = client.post("/api/graphs/corpus-final/ask", json={"question": "quien fue allende"})
    lines = [json.loads(line) for line in res.text.splitlines()]
    assert res.status_code == 200 and lines == [{"step": "respuesta", "answer": {**an_answer("a_1"), "kept": True}}]
    assert client.post("/api/graphs/corpus-final/ask", json={"question": "quien fue allende", "again": True}).status_code == 503
    assert client.get("/api/answers/a_1").json()["id"] == "a_1"
