"""Questions in natural language (view 3): a question in Spanish, answered from the graph.

The model operates the explorer (docs/QUESTIONS.md). In order:

  1. leer       (model)  what the question names, its period, its kind
  2. enlazar    (graph)  each name to the entities it may be, with how each takes part
  3. consultar  (model)  the question as queries of the explorer, chosen from what step 2 offers
  4. recuperar  (graph)  the queries, run by explorer.py and widened when they find nothing;
                         the rows the writer will read, within a budget
  5. redactar   (model)  the answer, from the numbered rows only, citing them
  6. comprobar  (code)   every citation, the years, names and counts of every sentence, the spelling

No model writes a query: it fills the explorer's filters with what the graph offered, and every
value it gives is checked here before it reaches the database, as a parameter. No model answers
from memory: the writer is given the rows and nothing else. When no query finds a statement, no
model writes at all: the application says what it looked for.

    python -m kgapp.ask "¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?"     (a paid call)
    python -m kgapp.ask --example "…" [--graph corpus-final-triples]     and keep the answer as an example
"""

from __future__ import annotations

import datetime as dt
import math
import re
import secrets
import time
from dataclasses import replace
from functools import lru_cache
from typing import Iterator

from . import ask_prompts as prompts
from . import config, db, explorer, llm, texts

BUDGET_ROWS = 120        # rows the writer reads at most
CONTEXT_ROWS = 30        # of them, rows that only share the entities, when the query found its own
FALLBACK_ROWS = 40       # rows read of a query that found nothing but "everything about its entities"
CANDIDATES = 4           # entities offered per mention
PROFILED = 2             # of them, with their profile
PROFILE_LABELS = 90      # predicates a profile lists at most
MAX_MENTIONS = 6
MAX_ROUNDS = 3           # planning rounds (a question with an intermediate step needs two)
MAX_QUERIES = 3          # queries per round
CAP = 1500               # statements of a query that are looked at
TOKENS = {"leer": 300, "consultar": 700, "responder": 1200}

TYPE_ES = {"PERSON": "persona", "ORG": "organización", "PLACE": "lugar", "EVENT": "acontecimiento",
           "WORK": "obra", "ROLE": "cargo", "OTHER": "otro"}
TYPE_PLURAL = {"PERSON": "personas", "ORG": "organizaciones", "PLACE": "lugares", "EVENT": "acontecimientos",
               "WORK": "obras", "ROLE": "cargos", "OTHER": "otras"}
KINDS = ("hecho", "lista", "cuenta", "vida", "relacion", "periodo")
LEADING = {"el", "la", "los", "las", "un", "una", "don", "dona", "del", "de", "al", "san"}
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

OUT_OF_SCOPE = ("Esta vista responde preguntas sobre lo que el grafo contiene: personas, instituciones, obras, lugares, "
                "hechos y períodos de la historia y la cultura de Chile.")
NOT_WRITTEN = "No se pudo redactar la respuesta. Estas son las afirmaciones que el grafo tiene sobre la pregunta."
# The provider refused the key (401, 402, 403: not active, or out of balance): not a fault of the
# app's, nor of the question's, but the service to be renewed. The app pauses the questions
# (kgapp/main.py) and the page says so, as a notice and not as an answer.
PAUSED = ("Las preguntas están en pausa: el acceso de esta instalación al servicio de modelos de lenguaje "
          "terminó o agotó su saldo, y debe renovarse. No es una falla de la aplicación: las respuestas "
          "guardadas y el resto del sitio siguen disponibles.")
FAILED = {
    "busy": "El modelo de lenguaje no respondió. Intente de nuevo en un momento.",
    "request": "El modelo de lenguaje rechazó la consulta.",
    "invalid": "El modelo de lenguaje no entregó una respuesta que se pudiera leer. Intente de nuevo.",
}


def models() -> dict[str, str]:
    """Which model does which step (config/app.json, "ask")."""
    return dict(llm.settings().get("models", {}))


def setup(using: dict[str, str]) -> str:
    """What an answer depends on besides its question and its graph: the prompts and the models."""
    return prompts.VERSION + "|" + "|".join(using.get(step, "") for step in ("leer", "consultar", "responder"))


def normal(question: str) -> str:
    """A question as the log finds it again: its words, without case, accents or punctuation."""
    return " ".join(explorer.words(question))


# --- time and notation, as the explorer writes them (web/src/explorer/time.ts, fold.ts) --------

def _part(p: str) -> str:
    if not p or p == "..":
        return ""
    if m := re.fullmatch(r"(-?\d+)-(\d\d)-(\d\d)", p):
        return f"{int(m[3])} {MONTHS[int(m[2]) - 1]} {m[1]}"
    if m := re.fullmatch(r"(-?\d+)-(\d\d)", p):
        return f"{MONTHS[int(m[2]) - 1]} {m[1]}"
    if m := re.fullmatch(r"-(\d+)", p):
        return f"{m[1]} a. C."
    if re.fullmatch(r"[IVXLC]+", p):
        return f"s. {p}"
    return p


def fmt_time(value: str | None) -> str:
    """A time in words: '11 sep 1973', '1938–1941', 'desde 1920', 'hasta 1900', 's. XIX'."""
    if not value:
        return ""
    a, _, b = value.partition("/")
    if "/" not in value:
        return _part(a)
    if a in ("..", ""):
        return f"hasta {_part(b)}"
    if b in ("..", ""):
        return f"desde {_part(a)}"
    return f"{_part(a)}–{_part(b)}"


def notation(st: dict, names: dict) -> str:
    """A statement in the report's notation, with the graph's display names."""
    args = ", ".join(f"{a['role']}: " + (names[a["entity"]][0] if "entity" in a else f"«{a['literal']}»")
                     for a in st["args"])
    when = fmt_time(st["time"]["value"])
    return f"{st['predicate']} {{{args}}}" + (f", {when}" if when else "")


def same_key(st: dict) -> tuple:
    """Statements that say the same of the same participants at the same time are one row
    (web/src/explorer/fold.ts)."""
    args = sorted(a["role"] + ":" + (a["entity"] if "entity" in a else "«" + explorer.fold(a["literal"])) for a in st["args"])
    return (st["canonical"] or "", st["predicate"], st["time"]["value"] or "", tuple(args))


def stems(text: str) -> set[str]:
    """Words as crude stems (their first five letters): a lexical match without a stemmer."""
    return {w[:5] for w in explorer.words(text) if len(w) > 3}


# --- 2. enlazar: a name to the entities it may be ----------------------------------------------

def _details(graph: config.Graph, keys: list[str]) -> list[dict]:
    known = explorer.names(graph)["entities"]
    rows = {r["key"]: r for r in db.read(graph, explorer.FOUND, {"keys": keys})}
    return [{"key": key, "name": known[key][0], "type": known[key][1], "statements": rows[key]["statements"],
             "minisites": rows[key]["minisites"], "years": explorer.years(rows[key]),
             "description": explorer.description(rows[key]["descriptions"])}
            for key in keys if key in rows and key in known]


def link(graph: config.Graph, mention: str) -> tuple[list[dict], str]:
    """The entities a mention may be, the likeliest first, and how they were found: by a name
    (the explorer's search), by a form some minisite writes («la Mistral»), or by a name written
    almost like it («Aguirre Serda»)."""
    found = explorer.search(graph, mention, CANDIDATES)
    if found:
        return found, "nombre"
    words = explorer.words(mention)
    while len(words) > 1 and words[0] in LEADING:
        words = words[1:]
    if words != explorer.words(mention):
        found = explorer.search(graph, " ".join(words), CANDIDATES)
        if found:
            return found, "nombre"
    words = [w for w in words if w not in explorer.STOP_WORDS]
    if not words:
        return [], ""
    rows = db.read(graph, """
        CALL db.index.fulltext.queryRelationships('mention_names', $lucene) YIELD relationship AS m
        WITH startNode(m) AS e, count(*) AS n ORDER BY n DESC LIMIT $limit RETURN e.key AS key
        """, {"lucene": '"' + " ".join(words) + '"', "limit": CANDIDATES})
    if rows:
        return _details(graph, [r["key"] for r in rows]), "forma"
    lucene = " ".join(f"+{w}~" if len(w) > 3 else f"+{w}" for w in words)
    rows = db.read(graph, """
        CALL db.index.fulltext.queryNodes('entity_names', $lucene, {limit: 200}) YIELD node AS e, score
        WITH e, score * log(2 + COUNT { (e)<-[:ARG]-() }) AS rank ORDER BY rank DESC LIMIT $limit RETURN e.key AS key
        """, {"lucene": lucene, "limit": CANDIDATES})
    return (_details(graph, [r["key"] for r in rows]), "parecido") if rows else ([], "")


@lru_cache(maxsize=4096)
def _profile(graph_name: str, key: str) -> dict:
    graph = config.all_graphs()[graph_name]
    rows = db.read(graph, """
        MATCH (:Entity {key: $key})<-[a:ARG]-(s:Statement)-[:HAS_PREDICATE]->(p:Predicate)
        RETURN a.role AS role, p.key AS pkey, p.label AS label, count(DISTINCT s) AS n ORDER BY n DESC, label
        """, {"key": key})
    company = db.read(graph, """
        MATCH (e:Entity {key: $key})<-[:ARG]-(st:Statement)-[:ARG]->(x:Entity) WHERE x <> e
        RETURN x.key AS key, count(DISTINCT st) AS n ORDER BY n DESC, key LIMIT 8
        """, {"key": key})
    return {"rows": rows, "company": company}


def profile(graph: config.Graph, key: str) -> dict:
    """How an entity takes part: its roles, the predicates of each, and its company. A graph
    never changes after its import, so it is read once."""
    return _profile(graph.name, key)


def profile_text(graph: config.Graph, prof: dict) -> str:
    names = explorer.names(graph)["entities"]
    by_role: dict[str, list] = {}
    for r in prof["rows"]:
        by_role.setdefault(r["role"], []).append(r)
    everything = max(1, sum(r["n"] for r in prof["rows"]))
    left, parts = PROFILE_LABELS, []
    for role in sorted(by_role, key=lambda role: -sum(r["n"] for r in by_role[role])):
        rows = by_role[role]
        total = sum(r["n"] for r in rows)
        if left <= 0:
            parts.append(f"{role} ({total})")
            continue
        shown = rows[:max(3, min(len(rows), left * total // everything + 3))]
        left -= len(shown)
        text = ", ".join(r["label"] + (f" {r['n']}" if r["n"] > 1 else "") for r in shown)
        parts.append(f"{role} ({total}): {text}" + (f", y {len(rows) - len(shown)} más" if len(rows) > len(shown) else ""))
    out = "     perfil: " + "; ".join(parts)
    if prof["company"]:
        out += "\n     aparece con: " + ", ".join(f"{names[c['key']][0]} {c['n']}" for c in prof["company"] if c["key"] in names)
    return out


def entity_line(handle: str, e: dict) -> str:
    years = f" · {e['years'][0]}–{e['years'][1]}" if e.get("years") else ""
    desc = f" · «{e['description']}»" if e.get("description") else ""
    return (f"[{handle}] {e['name']} · {TYPE_ES.get(e['type'], 'otro')} · {e['statements']} afirmaciones en "
            f"{e['minisites']} minisitios{years}{desc}")


# --- predicates: a verb to the canonical predicates of the graph --------------------------------

@lru_cache(maxsize=16)
def _predicates(graph_name: str) -> dict:
    graph = config.all_graphs()[graph_name]
    rows = db.read(graph, "MATCH (p:Predicate) RETURN p.key AS key, p.label AS label, p.members AS members, "
                          "p['member_counts'] AS counts, coalesce(p['n_statements'], 0) AS n", timeout=30)
    labels: dict[str, set] = {}
    members: dict[str, set] = {}
    for r in rows:
        labels.setdefault(" ".join(explorer.words(r["label"] or "")), set()).add(r["key"])
        counts = r["counts"] or [1] * len(r["members"] or [])
        for form, uses in zip(r["members"] or [], counts):
            if uses >= 5 or uses * 20 >= max(1, r["n"]):
                members.setdefault(" ".join(explorer.words(form)), set()).add(r["key"])
    return {"uses": {r["key"]: r["n"] for r in rows}, "labels": labels, "members": members}


def resolve_predicates(graph: config.Graph, verbs: list[str], within: set[str] | None) -> list[str]:
    """The canonical predicates a list of verbs names: one whose label is the verb or begins
    with it ("nombrar" finds «nombrar director»), or that has the verb as a member that carries
    weight in it (five statements, or one in twenty: «recibir estudios», used once in
    «estudiar», does not make "recibir" bring it). `within`: only those the queried entities
    have; without entities, the most used of the graph. At most twenty."""
    known = _predicates(graph.name)
    found: dict[str, int] = {}
    for verb in verbs:
        v = " ".join(explorer.words(verb))
        if not v:
            continue
        keys = set(known["members"].get(v, ()))
        for label, ks in known["labels"].items():
            if label == v or label.startswith(v + " "):
                keys |= ks
        for key in keys:
            if within is None or key in within:
                found[key] = known["uses"][key]
    return sorted(found, key=lambda k: (-found[k], k))[:20]


# --- 3. consultar: what the model planned, made safe -----------------------------------------------

def clean_reading(raw: dict) -> dict:
    """The model's reading of a question, with nothing in it but what a reading may hold."""
    mentions = []
    for m in raw.get("menciones") or []:
        m = " ".join(str(m).split())[:80]
        if m and explorer.fold(m) not in [explorer.fold(x) for x in mentions]:
            mentions.append(m)
    year = lambda v: v if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 9999 else None  # noqa: E731
    lo, hi = year(raw.get("desde")), year(raw.get("hasta"))
    if lo is not None and hi is not None and lo > hi:
        lo, hi = hi, lo
    return {"ambito": "fuera" if raw.get("ambito") == "fuera" else "grafo", "menciones": mentions[:MAX_MENTIONS],
            "desde": lo, "hasta": hi, "tipo": raw.get("tipo") if raw.get("tipo") in KINDS else "hecho"}


def clean_plan(raw: dict) -> dict:
    """The model's queries, with every field of the shape and size a query may have. What they
    name (entities by handle, predicates by label) is resolved against the graph afterwards."""
    queries = []
    for c in (raw.get("consultas") or [])[:MAX_QUERIES]:
        if not isinstance(c, dict):
            continue
        ents: list[dict] = []
        for e in c.get("entidades") or []:
            if isinstance(e, dict) and isinstance(e.get("id"), str) and len(ents) < explorer.MAX_ENTITIES:
                handle = e["id"].strip("[] ")[:8]
                role = " ".join(e["rol"].lower().split())[:40] if isinstance(e.get("rol"), str) else ""
                if handle and handle not in [x["id"] for x in ents]:
                    ents.append({"id": handle, "rol": role or None})
        year = lambda v: v if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 9999 else None  # noqa: E731
        queries.append({
            "entidades": ents, "modo": "cualquiera" if c.get("modo") == "cualquiera" else "todas",
            "predicados": [str(p)[:60] for p in (c.get("predicados") or [])[:12] if isinstance(p, str)],
            "desde": year(c.get("desde")), "hasta": year(c.get("hasta")),
            "palabras": str(c.get("palabras") or "")[:60],
            "tipo_participante": c.get("tipo_participante") if c.get("tipo_participante") in explorer.TYPES else None,
        })
    return {"consultas": queries, "ver_antes": raw.get("ver_antes") is True}


# --- 4. recuperar: a planned query, run by the explorer ---------------------------------------------

def title(graph: config.Graph, q: explorer.Query) -> str:
    """A query in words, as the explorer titles it (web/src/explorer/query.ts)."""
    known = explorer.names(graph)
    parts = []
    if q.entities:
        names = [known["entities"][k][0] + (f" ({r})" if r else "") for k, r in q.entities]
        parts.append((" o " if q.any else " y ").join(names))
    if q.predicates:
        labels = list(dict.fromkeys(known["predicates"].get(p, "…") for p in q.predicates))
        parts.append(" o ".join(f"«{label}»" for label in labels[:6]) + (" …" if len(labels) > 6 else ""))
    if q.types:
        parts.append("con " + ", ".join(TYPE_ES[t] for t in q.types))
    if q.text:
        parts.append(f"oraciones con «{q.text}»")
    if q.timed:
        a, b = q.year_from, q.year_to
        parts.append(str(a) if a == b else f"{a}–{b}" if a and b else f"desde {a}" if a else f"hasta {b}")
    return " · ".join(parts) or "todas las afirmaciones"


def run_query(graph: config.Graph, planned: dict, handles: dict[str, str]) -> dict | None:
    """One planned query as queries of the explorer: as planned, and then wider (without its
    roles, without its words, with everything the graph says of its entities). A model that
    fixes a role or a predicate can be wrong, and a passive sentence has no subject. Each
    statement keeps the first of them that finds it (its `level`)."""
    ents: list[tuple[str, str | None]] = []
    for item in planned["entidades"]:
        key = handles.get(item["id"])
        if key and key not in [k for k, _ in ents]:
            ents.append((key, item["rol"]))
    within = {r["pkey"] for k, _ in ents for r in profile(graph, k)["rows"]} if ents else None
    preds = resolve_predicates(graph, planned["predicados"], within)
    text = " ".join(w for w in explorer.words(planned["palabras"]) if w not in explorer.STOP_WORDS and w not in LEADING)
    kind = planned["tipo_participante"]
    if not (ents or preds or text or planned["desde"] or planned["hasta"]):
        return None
    base = explorer.Query(
        entities=tuple(ents), any=planned["modo"] == "cualquiera" and len(ents) > 1,
        year_from=planned["desde"], year_to=planned["hasta"], wider=bool(ents),
        predicates=tuple(preds), types=(kind,) if kind else (), text=text)
    bare = tuple((k, None) for k, _ in ents)
    levels = [("como se planteó", base)]

    def widen(name: str, q: explorer.Query) -> None:
        if q != levels[-1][1] and not q.empty:
            levels.append((name, q))

    if any(r for _, r in ents):
        widen("sin fijar los roles", replace(base, entities=bare))
    if text and ents:           # without entities the words are all that ties the query to its subject
        widen("sin exigir las palabras", replace(base, entities=bare, text=""))
    if ents:
        widen("todo lo de estas entidades", replace(base, entities=bare, predicates=(), types=(), text=""))
    elif base.types and (preds or text):
        widen("sin exigir el tipo", replace(base, types=()))

    out = {"planned": planned, "levels": [], "statements": [], "entities": [k for k, _ in ents],
           "unresolved": planned["predicados"] if planned["predicados"] and not preds else [],
           "open": not (preds or text)}
    seen: set[str] = set()
    for i, (name, q) in enumerate(levels):
        got = explorer.selection(graph, q, CAP)
        out["levels"].append({"name": name, "title": title(graph, q), "url": explorer.as_url(q), "total": got["total"],
                              "minisites": got["minisites"], "years": got["years"], "top": got["top"],
                              "kinds": got["kinds"], "bridges": got["bridges"]})
        for st in got["statements"]:
            if st["id"] not in seen:
                seen.add(st["id"])
                out["statements"].append({**st, "level": i})
    return out


def _decade(st: dict) -> int | None:
    at = st["time"]["start"] or st["time"]["end"]
    try:
        return int(at[:at.index("-", 1)]) // 10 if at else None
    except ValueError:
        return None


def spread(pool: list[dict], room: int, score) -> list[dict]:
    """A choice of rows across time: the best of each decade in turn, so that a life or a
    history is read from its beginning to its end and not only where the texts say most."""
    decades: dict[int | None, list[dict]] = {}
    for g in pool:
        decades.setdefault(_decade(g["st"]), []).append(g)
    for rows in decades.values():
        rows.sort(key=score, reverse=True)
    order = sorted(decades, key=lambda d: (d is None, d or 0))
    chosen: list[dict] = []
    while len(chosen) < room and any(decades.values()):
        for d in order:
            if decades[d] and len(chosen) < room:
                chosen.append(decades[d].pop(0))
    return chosen


def select(graph: config.Graph, question: str, results: list[dict], budget: int = BUDGET_ROWS) -> list[dict]:
    """The rows the writer reads: identical statements folded into one row; a query's own rows
    (those of the first level that finds any) before the rows of wider levels, which are
    context; all within the budget. Where a level does not fit, the rows nearest to the
    question's words and the ones most sentences repeat stay; for a query with no predicate
    and no words (who someone was, what happened in a year) they are taken across time."""
    names = explorer.names(graph)["entities"]
    rows: list[dict] = []
    taken: set[str] = set()
    for n, res in enumerate(results):
        focal = set(res["entities"])
        hints = " ".join([question, *res["planned"]["predicados"], res["planned"]["palabras"]])
        asked = stems(hints) - stems(" ".join(names[k][0] for k in focal if k in names))
        share = max(10, (budget - len(rows)) // (len(results) - n))
        groups: dict[tuple, dict] = {}
        for st in res["statements"]:
            if st["id"] in taken:
                continue
            key = same_key(st)
            if key in groups:
                groups[key]["all"].append(st)
                groups[key]["level"] = min(groups[key]["level"], st["level"])
            else:
                groups[key] = {"st": st, "all": [st], "level": st["level"], "query": n, "order": len(groups),
                               "acts": any(a["role"] == "sujeto" and a.get("entity") in focal for a in st["args"])}
        present = sorted({g["level"] for g in groups.values()})
        res["own_level"] = present[0] if present else None
        # A query that found nothing until it became "everything about these entities" did not
        # find its subject: what is read then is only the nearest rows, to say what there is.
        if present and present[0] > 0 and present[0] == len(res["levels"]) - 1:
            share = min(share, FALLBACK_ROWS)

        def score(g: dict) -> tuple:
            words = stems(g["st"]["predicate"] + " " + g["st"]["sentence"])
            return (len(asked & words), min(len(g["all"]), 4), g["acts"], -g["order"])

        chosen: list[dict] = []
        for level in present:
            own = level == present[0]
            room = share - len(chosen)
            if not own:                                # context: little, and the nearest
                room = min(room, CONTEXT_ROWS - sum(1 for g in chosen if g["level"] != present[0]))
            if room <= 0:
                break
            pool = [g for g in groups.values() if g["level"] == level]
            if len(pool) > room:
                pool = spread(pool, room, score) if own and res["open"] and level == 0 else sorted(pool, key=score, reverse=True)[:room]
            chosen += sorted(pool, key=lambda g: g["order"])
        res["read"] = len(chosen)
        res["own_rows"] = sum(1 for g in groups.values() if g["level"] == res["own_level"])
        for g in chosen:
            g["own"] = g["level"] == res["own_level"]
            taken.update(st["id"] for st in g["all"])
        rows += chosen
    for i, g in enumerate(rows, 1):
        g["n"] = i
    return rows


# --- 5. redactar: what the writer reads ---------------------------------------------------------------

def row_line(graph: config.Graph, g: dict) -> str:
    names = explorer.names(graph)["entities"]
    titles = list(dict.fromkeys(st["title"] for st in g["all"]))
    src = " · ".join(f"«{t}»" for t in titles[:3]) + (" …" if len(titles) > 3 else "")
    times = f" ×{len(g['all'])}" if len(g["all"]) > 1 else ""
    return f"[{g['n']}] {notation(g['st'], names)}{times} — {src}"


def context(graph: config.Graph, question: str, kind: str, results: list[dict], rows: list[dict]) -> str:
    """What the writer reads: per query, what the database counts (where a question can need
    it) and the rows, numbered, in the report's notation with their minisites."""
    out = [f"Pregunta: «{question}»", ""]
    for n, res in enumerate(results):
        res["counted"] = False
        if res["own_level"] is None:
            out += [f"Consulta {n + 1}: {res['levels'][0]['title']}. Ninguna afirmación, ni al ampliarla.", ""]
            continue
        own = res["levels"][res["own_level"]]
        first = [g for g in rows if g["query"] == n and g["own"]]
        rest = [g for g in rows if g["query"] == n and not g["own"]]
        fallback = res["own_level"] > 0 and res["own_level"] == len(res["levels"]) - 1
        counted = not fallback and (kind in ("lista", "cuenta", "periodo") or len(first) < res["own_rows"])
        res["counted"] = counted
        if fallback:
            out.append(f"Consulta {n + 1} ({res['levels'][0]['title']}): ninguna afirmación la cumple. Como referencia, "
                       f"lo más cercano a la pregunta entre todo lo que el grafo dice de estas entidades:")
        elif res["own_level"] > 0:
            out.append(f"Consulta {n + 1}, tal como se planteó ({res['levels'][0]['title']}): ninguna afirmación. Se amplió:")
        if counted:
            years = f", entre {own['years'][0]} y {own['years'][1]}" if own.get("years") else ""
            out.append(f"[C{n + 1}] Consulta {n + 1}: {own['title']}. La base de datos cuenta {own['total']} afirmaciones "
                       f"de {own['minisites']} minisitios{years}.")
            if own["kinds"]:
                kinds = ", ".join(f"{k} {TYPE_PLURAL.get(t, 'otras')}" for t, k in own["kinds"].items())
                top = ", ".join(f"{e['name']} ({e['n']})" for e in own["top"])
                out.append(f"En ellas participan, en cualquier rol y además de lo consultado, estas entidades distintas: {kinds} "
                           f"(no todas son lo que se pregunta). Las más frecuentes, con su número de afirmaciones: {top}.")
        elif not fallback:
            out.append(f"Consulta {n + 1}: {own['title']}.")
        if len(first) < res["own_rows"]:
            out.append(f"Se muestran {len(first)} de {res['own_rows']} filas:")
        out += [row_line(graph, g) for g in first]
        if rest:
            out.append(f"Otras afirmaciones de las mismas entidades, como contexto ({len(rest)} de {res['levels'][-1]['total']}):")
            out += [row_line(graph, g) for g in rest]
        out.append("")
    return "\n".join(out).strip()


# --- 6. comprobar ---------------------------------------------------------------------------------------

CITE = re.compile(r"\[(C?\d+(?:\s*[,;y]\s*C?\d+)*)\]")
OWN_WORDS = {"grafo", "minisitio", "minisitios", "afirmacion", "afirmaciones"}
COMMON = {"chile", "grafo", "memoria", "chilena", "segun", "estado", "gobierno", "republica"}


def check(graph: config.Graph, answer: str, rows: list[dict], results: list[dict], question: str = "") -> dict:
    """What the application can compute about an answer. A citation of a row that was not read
    is taken out of the text. Then, per sentence: whether it cites (when it states something of
    its own: a year, or a name the question did not give); whether its years and names are in
    the rows it cites; whether the numbers it gives for a query are the database's. And for the
    whole answer: the words that neither the stored texts nor what the model read contain,
    which is how a model's misspellings show."""
    names = explorer.names(graph)["entities"]
    by_n = {g["n"]: g for g in rows}
    support = {n: explorer.fold(" ".join(notation(st, names) + " " + (st["time"]["value"] or "") + " " + st["title"]
                                         for st in g["all"])) for n, g in by_n.items()}
    counts: dict[str, set] = {}
    for i, res in enumerate(results):
        if res.get("own_level") is not None and res.get("counted"):
            own = res["levels"][res["own_level"]]
            counts[f"C{i + 1}"] = {str(own["total"]), str(own["minisites"]), str(res["read"]), str(res["own_rows"]),
                                   *(str(v) for v in own["kinds"].values()), str(sum(own["kinds"].values())),
                                   *(str(y) for y in own["years"] or [])}
    dropped: list[str] = []
    asked = set(explorer.words(question))

    def clean(m: re.Match) -> str:
        marks = re.findall(r"C?\d+", m[1])
        ok = [x for x in marks if (x in counts if x.startswith("C") else int(x) in by_n)]
        dropped.extend(x for x in marks if x not in ok)
        return "".join(f"[{x}]" for x in ok)

    text = re.sub(r" +([.,;:])", r"\1", CITE.sub(clean, answer)).strip()
    everywhere = " ".join(support[int(n)] for n in set(re.findall(r"\[(\d+)\]", text)))
    sentences, cited_all, queries_cited = [], [], []
    for raw in re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿«\-•\d])|\n+", text):
        s = raw.strip()
        if not s:
            continue
        cites = [int(x) for x in re.findall(r"\[(\d+)\]", s)]
        qcites = re.findall(r"\[(C\d+)\]", s)
        cited_all += cites
        queries_cited += qcites
        plain = re.sub(r"\[C?\d+\]", "", s)
        words = re.findall(r"[^\W\d_]+", plain)
        proper = [w for i, w in enumerate(words) if i > 0 and w[0].isupper() and len(w) > 3 and explorer.fold(w) not in COMMON]
        years = set(re.findall(r"\b(1[0-9]{3}|20[0-9]{2})\b", plain))
        flags = []
        # A sentence without a citation is a fault when it states something of its own: a year,
        # or a name that neither the question nor the cited rows give. A title between «» is not.
        bare = re.sub(r"«[^»]*»", " ", plain)
        if not cites and not qcites and (re.search(r"\b(1[0-9]{3}|20[0-9]{2})\b", bare) or any(
                w in bare and explorer.fold(w) not in asked and explorer.fold(w)[:5] not in everywhere for w in proper)):
            flags.append("sin cita")
        if cites:
            sup = " ".join(support[n] for n in cites) + " " + " ".join(" ".join(counts[c]) for c in qcites)
            flags += [f"año {y}" for y in sorted(years) if y not in sup]
            flags += [f"nombre {w}" for w in proper if explorer.fold(w)[:5] not in sup and explorer.fold(w) not in asked]
        elif qcites:
            given = set().union(*(counts[c] for c in qcites))
            flags += [f"número {x}" for x in re.findall(r"\b\d+\b", plain) if x not in given]
        sentences.append({"text": s, "cites": cites, "queries": qcites, "flags": list(dict.fromkeys(flags))})
    known = texts.vocabulary(graph.text_root, build=False)
    unknown: list[str] = []
    if known is not None:
        given = OWN_WORDS | asked | set(explorer.words(" ".join(support.values())))
        unknown = [w for w in dict.fromkeys(explorer.words(re.sub(r"\[C?\d+\]", " ", text)))
                   if len(w) > 3 and not w.isdigit() and w not in known and w not in given]
    return {"text": text, "sentences": sentences, "cited": list(dict.fromkeys(cited_all)),
            "queries_cited": list(dict.fromkeys(queries_cited)), "dropped": sorted(set(dropped)),
            "flagged": sum(1 for s in sentences if s["flags"]), "unknown_words": unknown}


def near(a: str, b: str) -> bool:
    """Whether two words differ by one letter put in, left out or changed."""
    if abs(len(a) - len(b)) > 1 or a == b:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:] or (len(a) == len(b) and a[i + 1:] == b[i + 1:])


def miscopied(checked: dict, read_text: str) -> bool:
    """Whether an answer looks miscopied, which some models do now and then from some point of
    an answer on («ministro del Interio», «Lastrria»): a word that no stored text has, or a
    name that is not in the rows it cites, one letter away from a word the model was given.
    A word the texts merely do not use («socorrió») is not that."""
    given = {w for w in explorer.words(read_text) if len(w) > 4}
    suspects = set(checked["unknown_words"]) | {explorer.fold(f.split(" ", 1)[1]) for s in checked["sentences"]
                                                for f in s["flags"] if f.startswith("nombre ")}
    return any(near(u, w) for u in suspects for w in given)


def nothing_found(graph: config.Graph, linked: list[dict], missing: list[str], results: list[dict]) -> tuple[str, list[dict]]:
    """The answer when no query found a statement: what was looked for, said by the application,
    and for two entities the entities that join them."""
    names = explorer.names(graph)["entities"]
    tried = [r for r in results if r["entities"]]
    if tried:
        res = tried[0]
        who = [names[k][0] for k in res["entities"]]
        if len(who) > 1 and res["planned"]["modo"] != "cualquiera":
            return (f"El grafo no tiene ninguna afirmación en que participen a la vez {', '.join(who[:-1])} y {who[-1]}.",
                    res["levels"][-1]["bridges"])
        return f"El grafo no tiene afirmaciones de {who[0]} que respondan esta pregunta.", []
    if missing and not linked:
        return "El grafo no tiene ninguna entidad con el nombre " + " ni ".join(f"«{m}»" for m in missing) + ".", []
    return "El grafo no contiene afirmaciones con las que responder esta pregunta.", []


# --- the whole of it ---------------------------------------------------------------------------------

def _row(g: dict, cited: set[int]) -> dict:
    """A row as the page draws it: every statement folded into it, as the explorer gives them."""
    def plain(st: dict) -> dict:
        out = {k: v for k, v in st.items() if k != "level"}
        out["tier"] = "periodo" if (st["time"]["start"] or st["time"]["end"]) else "sinfecha"
        return out
    return {"n": g["n"], "own": g["own"], "query": g["query"], "cited": g["n"] in cited, "statements": [plain(st) for st in g["all"]]}


def answer(graph: config.Graph, question: str, client: llm.Client, using: dict[str, str] | None = None) -> Iterator[dict]:
    """A question, answered. Yields what each step found, as the page shows it while it waits,
    and last {"step": "respuesta", "answer": what the page shows, "trace": what the log keeps
    besides}. It never raises for a model's failure: that is an answer too, of kind "error", or of
    kind "pausa" when the provider refuses the key (the page shows that one as a notice)."""
    using = using or models()
    started = time.monotonic()
    question = " ".join(question.split())
    calls: list[llm.Call] = []
    trace: dict = {"steps": []}
    names = explorer.names(graph)["entities"]
    state: dict = {"read": None, "linked": [], "missing": [], "queries": [], "rows": [], "focal": [], "bridges": []}

    def call(step: str, system: str, user: str, schema: dict) -> dict:
        found, made = client.ask(step, using[step], system, user, schema, TOKENS[step])
        calls.extend(made)
        return found

    def done(kind: str, text: str, in_graph: bool, checked: dict | None = None, rows: list[dict] | None = None) -> dict:
        cited = set(checked["cited"]) if checked else set()
        drawn = [_row(g, cited) for g in rows or []]
        entities = {a["entity"]: {"name": names[a["entity"]][0], "type": names[a["entity"]][1]}
                    for r in drawn for st in r["statements"] for a in st["args"] if "entity" in a and a["entity"] in names}
        entities |= {k: {"name": names[k][0], "type": names[k][1]} for k in state["focal"] if k in names}
        payload = {
            "id": "a_" + secrets.token_hex(6), "graph": graph.name, "question": question,
            "asked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "kind": kind, "inGraph": in_graph, "text": checked["text"] if checked else text,
            "sentences": checked["sentences"] if checked else [{"text": text, "cites": [], "queries": [], "flags": []}],
            "rows": drawn, "entities": entities, "focal": state["focal"][:explorer.MAX_ENTITIES],
            "queries": state["queries"], "bridges": state["bridges"],
            "linked": state["linked"], "missing": state["missing"], "read": state["read"],
            "stats": {"seconds": round(time.monotonic() - started, 2), "cost": round(sum(c.cost for c in calls), 6),
                      "readRows": len(drawn), "cited": len(cited), "dropped": len(checked["dropped"]) if checked else 0,
                      "flagged": checked["flagged"] if checked else 0, "calls": [c.public() for c in calls]},
        }
        trace["calls"] = [{"step": c.step, "model": c.model, "sent": c.sent, "got": c.got} for c in calls]
        trace["setup"] = setup(using)
        return {"step": "respuesta", "answer": payload, "trace": trace}

    try:
        # 1. leer
        read = clean_reading(call("leer", prompts.READ, question, prompts.READ_SCHEMA))
        state["read"] = read
        yield {"step": "leer", "mentions": read["menciones"], "from": read["desde"], "to": read["hasta"], "scope": read["ambito"]}
        if read["ambito"] == "fuera":
            yield done("fuera", OUT_OF_SCOPE, False)
            return

        # 2. enlazar
        handles: dict[str, str] = {}
        blocks = []
        for mention in read["menciones"]:
            found, how = link(graph, mention)
            if not found:
                state["missing"].append(mention)
                continue
            lines = [f"Entidades del grafo para «{mention}»" + (" (por un nombre parecido)" if how == "parecido" else "") + ":"]
            item = {"mention": mention, "how": how, "candidates": []}
            for i, e in enumerate(found):
                handle = next((h for h, k in handles.items() if k == e["key"]), None) or f"E{len(handles) + 1}"
                handles[handle] = e["key"]
                lines.append(entity_line(handle, e))
                if i < PROFILED:
                    lines.append(profile_text(graph, profile(graph, e["key"])))
                item["candidates"].append({k: e[k] for k in ("key", "name", "type", "statements", "minisites", "years", "description")})
            blocks.append("\n".join(lines))
            state["linked"].append(item)
        yield {"step": "enlazar", "linked": state["linked"], "missing": state["missing"]}

        # 3. consultar, 4. recuperar (again when the plan asks to see a result first)
        period = "no dice" if read["desde"] is None and read["hasta"] is None else f"{read['desde'] or '…'}–{read['hasta'] or '…'}"
        base = (f"Pregunta: «{question}»\nLeído de la pregunta: tipo «{read['tipo']}»; período: {period}.\n\n"
                + ("\n\n".join(blocks) if blocks else "La pregunta no menciona ninguna entidad que el grafo tenga.")
                + (("\n\nSin entidad en el grafo: " + ", ".join(f"«{m}»" for m in state["missing"]) + ".") if state["missing"] else ""))
        results: list[dict] = []
        seen = ""
        for round_ in range(MAX_ROUNDS):
            plan = clean_plan(call("consultar", prompts.PLAN, base + seen, prompts.PLAN_SCHEMA))
            got = [r for r in (run_query(graph, c, handles) for c in plan["consultas"]) if r]
            results += got
            trace["steps"].append({"round": round_ + 1, "plan": plan})
            yield {"step": "consultar", "queries": [{"title": r["levels"][0]["title"], "total": r["levels"][0]["total"]} for r in results]}
            if not plan["ver_antes"] or not got or round_ == MAX_ROUNDS - 1:
                break
            # What the queries found, with a handle for every entity in it, to plan the next step.
            lines = ["\n\nResultado de tus consultas anteriores (puedes usar estas entidades en las siguientes):"]
            for r in got:
                lines.append(f"- {r['levels'][0]['title']}: {r['levels'][0]['total']} afirmaciones.")
                if not r["statements"]:
                    continue
                first = min(st["level"] for st in r["statements"])
                for st in [s for s in r["statements"] if s["level"] == first][:25]:
                    for a in st["args"]:
                        if "entity" in a and a["entity"] not in handles.values():
                            handles[f"E{len(handles) + 1}"] = a["entity"]
                    back = {k: h for h, k in handles.items()}
                    args = ", ".join(f"{a['role']}: " + (f"{names[a['entity']][0]} [{back[a['entity']]}]" if "entity" in a else f"«{a['literal']}»")
                                     for a in st["args"])
                    lines.append(f"  {st['predicate']} {{{args}}}" + (f", {fmt_time(st['time']['value'])}" if st["time"]["value"] else ""))
            seen += "\n".join(lines) + "\nAhora devuelve solo las consultas que faltan, con \"ver_antes\": false si ya no necesitas ver más."

        rows = select(graph, question, results)
        state["focal"] = list(dict.fromkeys(k for r in results for k in r["entities"]))
        for item in state["linked"]:
            for c in item["candidates"]:
                c["chosen"] = c["key"] in state["focal"]
        state["queries"] = [{"label": f"C{i + 1}", "ownLevel": r["own_level"], "read": r["read"], "ownRows": r["own_rows"],
                             "levels": [{k: lv[k] for k in ("name", "title", "url", "total", "minisites")} for lv in r["levels"]]}
                            for i, r in enumerate(results)]
        if not rows:
            text, state["bridges"] = nothing_found(graph, state["linked"], state["missing"], results)
            yield done("aplicacion", text, False)
            return

        # 5. redactar
        user = context(graph, question, read["tipo"], results, rows)
        yield {"step": "redactar", "rows": len(rows)}
        try:
            written = call("responder", prompts.WRITE, user, prompts.WRITE_SCHEMA)
        except llm.ModelError as exc:
            if exc.kind != "invalid":
                raise
            trace["failed"] = str(exc)     # what was found is still an answer of a kind
            yield done("sin_texto", NOT_WRITTEN, True, None, rows)
            return

        # 6. comprobar; an answer that looks misspelt is written once more, and the better one kept
        checked = check(graph, str(written.get("respuesta") or ""), rows, results, question)
        if miscopied(checked, user + " " + question):
            try:
                again = call("responder", prompts.WRITE, user, prompts.WRITE_SCHEMA)
                second = check(graph, str(again.get("respuesta") or ""), rows, results, question)
                trace["rewritten"] = {"first": checked["text"], "unknown": checked["unknown_words"]}
                if len(second["unknown_words"]) < len(checked["unknown_words"]) or (second["flagged"] < checked["flagged"]
                                                                                 and len(second["unknown_words"]) <= len(checked["unknown_words"])):
                    written, checked = again, second
            except llm.ModelError:
                pass
        trace["unknown_words"] = checked["unknown_words"]
        yield done("modelo", checked["text"], written.get("en_grafo") is not False, checked, rows)
    except llm.ModelError as exc:
        trace["failed"] = str(exc)
        if exc.kind == "refused":
            yield done("pausa", PAUSED, False)
        else:
            yield done("error", FAILED.get(exc.kind, FAILED["busy"]), False)


def ask(graph: config.Graph, question: str, client: llm.Client, using: dict[str, str] | None = None) -> tuple[dict, dict]:
    """The answer to a question and its trace, without the steps on the way."""
    last = None
    for last in answer(graph, question, client, using):
        pass
    assert last is not None and last["step"] == "respuesta"
    return last["answer"], last["trace"]


def report(found: dict) -> str:
    """An answer as text, for the command line."""
    out = [f"PREGUNTA  {found['question']}  ({found['graph']})"]
    for q in found["queries"]:
        out.append("  " + " | ".join(f"{lv['name']}: {lv['title']} → {lv['total']}" for lv in q["levels"]))
    out.append(f"RESPUESTA ({found['kind']}{'' if found['inGraph'] else ', no está en el grafo'})  {found['text']}")
    names = {k: (v["name"], v["type"]) for k, v in found["entities"].items()}
    for row in found["rows"]:
        if row["cited"]:
            st = row["statements"][0]
            out.append(f"    [{row['n']}] {notation(st, names)} — {st['title']}")
    flagged = [(s["flags"], s["text"][:60]) for s in found["sentences"] if s["flags"]]
    if flagged:
        out.append(f"  MARCADAS: {flagged}")
    stats = found["stats"]
    out.append("  " + ", ".join(f"{c['step']} {c['prompt_tokens']}+{c['completion_tokens']} {c['seconds']} s" for c in stats["calls"])
               + f" · leídas {stats['readRows']}, citadas {stats['cited']} · USD {stats['cost']:.5f} · {stats['seconds']} s")
    return "\n".join(out)


if __name__ == "__main__":
    import argparse
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Ask the graph a question (a paid model call)")
    parser.add_argument("question")
    parser.add_argument("--graph", default=config.default_graph())
    parser.add_argument("--example", action="store_true", help="keep the answer as an example of the repository (config/ask_examples)")
    args = parser.parse_args()
    http = llm.from_env()
    if http is None:
        raise SystemExit("No key: set DEEPINFRA_API_KEY in .env (or LLM_BASE_URL for a local server).")
    texts.vocabulary(config.all_graphs()[args.graph].text_root)
    found, _ = ask(config.all_graphs()[args.graph], args.question, http)
    print(report(found))
    if args.example and found["kind"] in ("modelo", "aplicacion"):
        from . import asklog
        print("kept as", asklog.keep_example(found, normal(found["question"])).relative_to(config.ROOT))
