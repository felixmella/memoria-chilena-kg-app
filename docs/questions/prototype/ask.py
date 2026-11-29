"""The prototype of view 3 (docs/QUESTIONS.md): a question in Spanish, answered from the graph.

    PYTHONPATH=. .venv/Scripts/python docs/questions/prototype/ask.py "¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?"

The steps, in order:
  1. read      (model)   what the question names, its period, its kind
  2. link      (graph)   each name to the entities of the graph it may be, with their profiles
  3. plan      (model)   the question as queries of the explorer, chosen from what the graph offers
  4. retrieve  (graph)   the queries, run by kgapp/explorer.py and widened when they find nothing;
                         a selection of rows within a budget
  5. write     (model)   the answer, from the numbered rows only, citing them
  6. check     (code)    every citation, the years, names and counts of every sentence, the spelling

It reads the app's own read-only databases through kgapp (never the pipeline's), and calls the
model through llm.py, which keeps a ledger of what was spent. It is a reference for behaviour:
the app imports none of it.
"""

from __future__ import annotations

import json
import math
import re
import sys
import time
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlencode

from kgapp import config, db, explorer

sys.path.insert(0, str(Path(__file__).resolve().parent))
import llm  # noqa: E402
import prompts  # noqa: E402

BUDGET_ROWS = 120        # rows the writer reads at most
CONTEXT_ROWS = 30        # of them, rows that only share the entities, when the query found its own
FALLBACK_ROWS = 40       # rows read of a query that found nothing but "everything about its entities"
CANDIDATES = 4           # entities offered per mention
PROFILED = 2             # of them, with their profile
PROFILE_LABELS = 90      # predicates a profile lists at most
MAX_ROUNDS = 3           # planning rounds (a question with an intermediate step needs two)
PAGE = 300

TYPE_ES = {"PERSON": "persona", "ORG": "organización", "PLACE": "lugar", "EVENT": "acontecimiento",
           "WORK": "obra", "ROLE": "cargo", "OTHER": "otro"}
TYPE_PLURAL = {"PERSON": "personas", "ORG": "organizaciones", "PLACE": "lugares", "EVENT": "acontecimientos",
               "WORK": "obras", "ROLE": "cargos", "OTHER": "otras"}
LEADING = {"el", "la", "los", "las", "un", "una", "don", "dona", "del", "de", "al", "san"}
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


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
    """Statements that say the same of the same participants at the same time are one row."""
    args = sorted(a["role"] + ":" + (a["entity"] if "entity" in a else "«" + explorer.fold(a["literal"])) for a in st["args"])
    return (st["canonical"] or "", st["predicate"], st["time"]["value"] or "", tuple(args))


# --- 2. link: a name to the entities it may be ---------------------------------------------------

def _details(graph, keys: list[str]) -> list[dict]:
    known = explorer.names(graph)["entities"]
    rows = {r["key"]: r for r in db.read(graph, explorer.FOUND, {"keys": keys})}
    out = []
    for key in keys:
        if key in rows and key in known:
            r = rows[key]
            out.append({"key": key, "name": known[key][0], "type": known[key][1], "statements": r["statements"],
                        "minisites": r["minisites"], "years": explorer.years(r),
                        "description": explorer.description(r["descriptions"])})
    return out


def link(graph, mention: str) -> tuple[list[dict], str]:
    """The entities a mention may be, the likeliest first, and how they were found."""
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
    if not words:
        return [], ""
    # A form some minisite writes it in ("la Mistral"), by how many mentions use it.
    rows = db.read(graph, """
        CALL db.index.fulltext.queryRelationships('mention_names', $lucene) YIELD relationship AS m
        WITH startNode(m) AS e, count(*) AS n ORDER BY n DESC LIMIT $limit RETURN e.key AS key
        """, {"lucene": '"' + " ".join(words) + '"', "limit": CANDIDATES})
    if rows:
        return _details(graph, [r["key"] for r in rows]), "forma"
    # A name written almost like it ("Aguirre Serda").
    lucene = " ".join(f"+{w}~" if len(w) > 3 else f"+{w}" for w in words)
    rows = db.read(graph, """
        CALL db.index.fulltext.queryNodes('entity_names', $lucene, {limit: 200}) YIELD node AS e, score
        WITH e, score * log(2 + COUNT { (e)<-[:ARG]-() }) AS rank ORDER BY rank DESC LIMIT $limit RETURN e.key AS key
        """, {"lucene": lucene, "limit": CANDIDATES})
    return (_details(graph, [r["key"] for r in rows]), "parecido") if rows else ([], "")


def profile(graph, key: str) -> dict:
    """How an entity takes part: its roles, the predicates of each, and its company."""
    rows = db.read(graph, """
        MATCH (:Entity {key: $key})<-[a:ARG]-(s:Statement)-[:HAS_PREDICATE]->(p:Predicate)
        RETURN a.role AS role, p.key AS pkey, p.label AS label, count(DISTINCT s) AS n ORDER BY n DESC, label
        """, {"key": key})
    company = db.read(graph, """
        MATCH (e:Entity {key: $key})<-[:ARG]-(st:Statement)-[:ARG]->(x:Entity) WHERE x <> e
        RETURN x.key AS key, count(DISTINCT st) AS n ORDER BY n DESC, key LIMIT 8
        """, {"key": key})
    return {"rows": rows, "company": company}


def profile_text(graph, prof: dict) -> str:
    names = explorer.names(graph)["entities"]
    by_role: dict[str, list] = {}
    for r in prof["rows"]:
        by_role.setdefault(r["role"], []).append(r)
    roles = sorted(by_role, key=lambda role: -sum(r["n"] for r in by_role[role]))
    everything = max(1, sum(r["n"] for r in prof["rows"]))
    left, parts = PROFILE_LABELS, []
    for role in roles:
        rows = by_role[role]
        total = sum(r["n"] for r in rows)
        if left <= 0:
            parts.append(f"{role} ({total})")
            continue
        shown = rows[:max(3, min(len(rows), left * total // everything + 3))]
        left -= len(shown)
        text = ", ".join(r["label"] + (f" {r['n']}" if r["n"] > 1 else "") for r in shown)
        more = f", y {len(rows) - len(shown)} más" if len(rows) > len(shown) else ""
        parts.append(f"{role} ({total}): {text}{more}")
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

_predicates: dict[str, dict] = {}


def predicates(graph) -> dict:
    """Every canonical predicate by the forms that name it: its label, and each member that
    carries weight in it (five statements, or one in twenty). A member used once does not
    name its predicate: «recibir estudios» is in «estudiar», and "recibir" must not bring it."""
    if graph.name not in _predicates:
        rows = db.read(graph, "MATCH (p:Predicate) RETURN p.key AS key, p.label AS label, p.members AS members, "
                              "p.member_counts AS counts, coalesce(p.n_statements, 0) AS n", timeout=30)
        labels: dict[str, set] = {}
        members: dict[str, set] = {}
        for r in rows:
            labels.setdefault(" ".join(explorer.words(r["label"] or "")), set()).add(r["key"])
            counts = r["counts"] or [1] * len(r["members"] or [])
            for form, uses in zip(r["members"] or [], counts):
                if uses >= 5 or uses * 20 >= max(1, r["n"]):
                    members.setdefault(" ".join(explorer.words(form)), set()).add(r["key"])
        _predicates[graph.name] = {"rows": {r["key"]: r for r in rows}, "labels": labels, "members": members}
    return _predicates[graph.name]


def resolve_predicates(graph, verbs: list[str], within: set[str] | None) -> list[str]:
    """The canonical predicates a list of verbs names: one whose label is the verb or begins
    with it ("nombrar" finds «nombrar director»), or that has the verb as a member of weight.
    `within`: only those the queried entities have; without entities, the most used."""
    known = predicates(graph)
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
                found[key] = known["rows"][key]["n"]
    return sorted(found, key=lambda k: -found[k])[:20]


# --- 4. retrieve: a planned query, run by the explorer ---------------------------------------------

def explorer_url(q: explorer.Query) -> str:
    """The same query as a page of the explorer (web/src/explorer/query.ts)."""
    pairs = [("e", f"{k}~{r}" if r else k) for k, r in q.entities]
    if q.any and len(q.entities) > 1:
        pairs.append(("modo", "cualquiera"))
    if q.year_from is not None:
        pairs.append(("desde", q.year_from))
    if q.year_to is not None:
        pairs.append(("hasta", q.year_to))
    if q.timed and not q.wider:
        pairs.append(("amplios", "no"))
    pairs += [("p", p) for p in q.predicates] + [("tipo", t) for t in q.types]
    if q.text:
        pairs.append(("texto", q.text))
    return "/explorar?" + urlencode(pairs)


def title(graph, q: explorer.Query) -> str:
    """A query in words, as the explorer titles it."""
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


def fetch(graph, q: explorer.Query, cap: int = 3 * PAGE) -> dict:
    """A query's totals and its statements (the first `cap`, in the explorer's order)."""
    head = explorer.explore(graph, q, 0, PAGE)
    statements, nxt = list(head["statements"]), head["next"]
    while nxt is not None and len(statements) < cap:
        part = explorer.explore(graph, q, nxt, PAGE)
        statements += part["statements"]
        nxt = part["next"]
    return {"total": head.get("total", 0), "minisites": head.get("minisites", 0), "years": head.get("years"),
            "facets": head.get("facets"), "bridges": head.get("bridges"), "statements": statements}


def distinct(graph, q: explorer.Query) -> dict[str, int]:
    """How many different entities of each type take part in a query's statements, besides
    the queried ones: counted by the database, for the questions that ask how many."""
    if q.text and explorer.lucene_all(q.text) is None:
        return {}
    rows = db.read(graph, explorer.cypher(q, """
        MATCH (st)-[:ARG]->(x:Entity) WHERE NOT x.key IN $focalKeys
        RETURN x.type AS type, count(DISTINCT x) AS n ORDER BY n DESC"""), explorer.params(q))
    return {r["type"]: r["n"] for r in rows}


def run_query(graph, planned: dict, handles: dict[str, str]) -> dict | None:
    """One planned query as explorer queries: as planned, and then wider (without its roles,
    without its words, with everything the graph says of its entities). Each statement keeps
    the first of them that finds it (its `level`)."""
    ents = []
    for item in planned.get("entidades") or []:
        key = handles.get((item.get("id") or "").strip("[] "))
        role = (item.get("rol") or "").strip().lower() or None
        if key and key not in [k for k, _ in ents]:
            ents.append((key, role))
    ents = ents[:explorer.MAX_ENTITIES]
    within = {r["pkey"] for k, _ in ents for r in profile(graph, k)["rows"]} if ents else None
    preds = resolve_predicates(graph, planned.get("predicados") or [], within)
    kind = planned.get("tipo_participante")
    text = " ".join(w for w in explorer.words(planned.get("palabras") or "") if w not in explorer.STOP_WORDS and w not in LEADING)
    lo, hi = planned.get("desde"), planned.get("hasta")
    if not (ents or preds or text or lo or hi):
        return None
    base = explorer.Query(
        entities=tuple(ents), any=planned.get("modo") == "cualquiera" and len(ents) > 1,
        year_from=lo if isinstance(lo, int) and 1 <= lo <= 9999 else None,
        year_to=hi if isinstance(hi, int) and 1 <= hi <= 9999 else None,
        wider=bool(ents), predicates=tuple(preds), types=(kind,) if kind in explorer.TYPES else (), text=text)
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

    out = {"planned": planned, "levels": [], "statements": [], "unresolved": [],
           "entities": [k for k, _ in ents]}
    if planned.get("predicados") and not preds:
        out["unresolved"] = planned["predicados"]
    seen: set[str] = set()
    for i, (name, q) in enumerate(levels):
        got = fetch(graph, q)
        out["levels"].append({"name": name, "title": title(graph, q), "url": explorer_url(q), "total": got["total"],
                              "minisites": got["minisites"], "years": got["years"],
                              "top_entities": (got["facets"] or {}).get("entities", {}).get("top", [])[:15],
                              "distinct": distinct(graph, q) if got["total"] else {},
                              "bridges": got["bridges"]})
        for st in got["statements"]:
            if st["id"] not in seen:
                seen.add(st["id"])
                out["statements"].append({**st, "level": i})
    return out


def stems(text: str) -> set[str]:
    """Words as crude stems (their first five letters), for a lexical match without a stemmer."""
    return {w[:5] for w in explorer.words(text) if len(w) > 3}


def select(question: str, results: list[dict], budget: int = BUDGET_ROWS) -> list[dict]:
    """The rows the writer reads: identical statements folded into one row; a query's own rows
    (those of the first level that finds any) before the rows of wider levels, which are
    context; all within the budget. Where a level does not fit, the rows nearest to the
    question's words and the most repeated stay."""
    rows, taken = [], set()
    for n, res in enumerate(results):
        hints = " ".join([question, *(res["planned"].get("predicados") or []), res["planned"].get("palabras") or ""])
        asked = stems(hints)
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
                groups[key] = {"st": st, "all": [st], "level": st["level"], "query": n, "order": len(groups)}
        present = sorted({g["level"] for g in groups.values()})
        res["own_level"] = present[0] if present else None
        # A query that found nothing until it became "everything about these entities" did not
        # find its subject: what is read then is only the nearest rows, to say what there is.
        if present and present[0] > 0 and present[0] == len(res["levels"]) - 1:
            share = min(share, FALLBACK_ROWS)
        chosen: list[dict] = []
        for level in present:
            room = share - len(chosen)
            if level != present[0]:                    # context: little, and the nearest
                room = min(room, CONTEXT_ROWS - sum(1 for g in chosen if g["level"] != present[0]))
            if room <= 0:
                break
            pool = [g for g in groups.values() if g["level"] == level]
            if len(pool) > room:
                def score(g):
                    words = stems(g["st"]["predicate"] + " " + g["st"]["sentence"])
                    return (len(asked & words), math.log(len(g["all"])), -g["order"])
                pool = sorted(pool, key=score, reverse=True)[:room]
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


# --- 5. write --------------------------------------------------------------------------------------

def row_line(graph, g: dict) -> str:
    names = explorer.names(graph)["entities"]
    titles = list(dict.fromkeys(st["title"] for st in g["all"]))
    src = " · ".join(f"«{t}»" for t in titles[:3]) + (" …" if len(titles) > 3 else "")
    times = f" ×{len(g['all'])}" if len(g["all"]) > 1 else ""
    return f"[{g['n']}] {notation(g['st'], names)}{times} — {src}"


def context(graph, question: str, read: dict, results: list[dict], rows: list[dict]) -> str:
    """What the writer reads: per query, what the database counts and the rows, numbered."""
    out = [f"Pregunta: «{question}»", ""]
    for n, res in enumerate(results):
        if res["own_level"] is None:
            out += [f"Consulta {n + 1}: {res['levels'][0]['title']}. Ninguna afirmación, ni al ampliarla.", ""]
            continue
        own = res["levels"][res["own_level"]]
        first = [g for g in rows if g["query"] == n and g["own"]]
        rest = [g for g in rows if g["query"] == n and not g["own"]]
        years = f", entre {own['years'][0]} y {own['years'][1]}" if own.get("years") else ""
        fallback = res["own_level"] > 0 and res["own_level"] == len(res["levels"]) - 1
        counted = not fallback and (read.get("tipo") in ("lista", "cuenta", "periodo") or len(first) < res["own_rows"])
        res["counted"] = counted
        if fallback:
            out.append(f"Consulta {n + 1} ({res['levels'][0]['title']}): ninguna afirmación la cumple. Como referencia, "
                       f"lo más cercano a la pregunta entre todo lo que el grafo dice de estas entidades:")
        elif res["own_level"] > 0:
            out.append(f"Consulta {n + 1}, tal como se planteó ({res['levels'][0]['title']}): ninguna afirmación. Se amplió:")
        if counted:
            out.append(f"[C{n + 1}] Consulta {n + 1}: {own['title']}. La base de datos cuenta {own['total']} afirmaciones "
                       f"de {own['minisites']} minisitios{years}.")
        elif not fallback:
            out.append(f"Consulta {n + 1}: {own['title']}.")
        if counted and own.get("distinct"):
            kinds = ", ".join(f"{k} {TYPE_PLURAL.get(t, 'otras')}" for t, k in own["distinct"].items())
            top = ", ".join(f"{e['name']} ({e['n']})" for e in own["top_entities"])
            out.append(f"En ellas participan, en cualquier rol y además de lo consultado, estas entidades distintas: {kinds} "
                       f"(no todas son lo que se pregunta). Las más frecuentes, con su número de afirmaciones: {top}.")
        if len(first) < res["own_rows"]:
            out.append(f"Se muestran {len(first)} de {res['own_rows']} filas, las más cercanas a la pregunta:")
        out += [row_line(graph, g) for g in first]
        if rest:
            out.append(f"Otras afirmaciones de las mismas entidades, como contexto ({len(rest)} de {res['levels'][-1]['total']}):")
            out += [row_line(graph, g) for g in rest]
        out.append("")
    return "\n".join(out).strip()


# --- 6. check --------------------------------------------------------------------------------------

CITE = re.compile(r"\[(C?\d+(?:\s*[,;y]\s*C?\d+)*)\]")
OWN_WORDS = {"grafo", "minisitio", "minisitios", "afirmacion", "afirmaciones"}
COMMON = {"chile", "grafo", "memoria", "chilena", "segun", "estado", "gobierno", "republica"}
_vocabulary: dict[str, set] = {}


def vocabulary(graph) -> set[str]:
    """Every word the stored texts use: the dictionary a written answer is checked against."""
    root = str(graph.text_root)
    if root not in _vocabulary:
        words: set[str] = set()
        for file in Path(root).glob("*.txt"):
            words.update(explorer.words(file.read_text(encoding="utf-8")))
        _vocabulary[root] = words
    return _vocabulary[root]


def check(answer: str, rows: list[dict], results: list[dict], graph, question: str = "") -> dict:
    """What the application can compute about an answer. A citation of a row that was not read
    is taken out of the text. Then, per sentence: whether it cites; whether its years and names
    are in the rows it cites; whether the numbers it gives for a query are the database's.
    And for the whole answer: the words that neither the stored texts nor what the model read
    contain, which is how this model's misspellings show."""
    names = explorer.names(graph)["entities"]
    by_n = {g["n"]: g for g in rows}
    support = {n: explorer.fold(" ".join(notation(st, names) + " " + (st["time"]["value"] or "") + " " + st["title"]
                                         for st in g["all"])) for n, g in by_n.items()}
    counts: dict[str, set] = {}
    for i, res in enumerate(results):
        if res.get("own_level") is not None and res.get("counted"):
            own = res["levels"][res["own_level"]]
            counts[f"C{i + 1}"] = {str(own["total"]), str(own["minisites"]), str(res["read"]), str(res["own_rows"]),
                                   *(str(v) for v in own["distinct"].values()), str(sum(own["distinct"].values())),
                                   *(str(y) for y in own["years"] or [])}
    dropped: list[str] = []
    asked = set(explorer.words(question))

    def clean(m: re.Match) -> str:
        marks = re.findall(r"C?\d+", m[1])
        ok = [x for x in marks if (x in counts if x.startswith("C") else int(x) in by_n)]
        dropped.extend(x for x in marks if x not in ok)
        return "".join(f"[{x}]" for x in ok)

    text = re.sub(r" +([.,;])", r"\1", CITE.sub(clean, answer)).strip()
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
        # A sentence without a citation is a fault when it states something of its own: a
        # number, or a name the question did not give.
        if not cites and not qcites and (any(y not in everywhere for y in years)
                                         or any(explorer.fold(w) not in asked and explorer.fold(w)[:5] not in everywhere for w in proper)):
            flags.append("sin cita")
        if cites:
            sup = " ".join(support[n] for n in cites) + " " + " ".join(" ".join(counts[c]) for c in qcites)
            flags += [f"año {y}" for y in sorted(years) if y not in sup]
            flags += [f"nombre {w}" for w in proper if explorer.fold(w)[:5] not in sup]
        elif qcites:
            given = set().union(*(counts[c] for c in qcites))
            flags += [f"número {x}" for x in re.findall(r"\b\d+\b", plain) if x not in given]
        sentences.append({"text": s, "cites": cites, "queries": qcites, "flags": list(dict.fromkeys(flags))})
    known = vocabulary(graph) | OWN_WORDS | set(explorer.words(question)) | set(explorer.words(" ".join(support.values())))
    unknown = [w for w in dict.fromkeys(explorer.words(re.sub(r"\[C?\d+\]", " ", text)))
               if len(w) > 3 and not w.isdigit() and w not in known]
    return {"text": text, "sentences": sentences, "cited": list(dict.fromkeys(cited_all)),
            "queries_cited": list(dict.fromkeys(queries_cited)), "dropped": sorted(set(dropped)),
            "unsupported": sum(1 for s in sentences if s["flags"]), "unknown_words": unknown}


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
    """Whether an answer looks misspelt, which this model does now and then from some point of
    an answer on: several words that no stored text has, or one that is a letter away from a
    word the model was given, or a name that is not in the rows it cites."""
    unknown = checked["unknown_words"]
    if len(unknown) >= 2 or any(f.startswith("nombre ") for s in checked["sentences"] for f in s["flags"]):
        return True
    given = {w for w in explorer.words(read_text) if len(w) > 4}
    return any(near(u, w) for u in unknown for w in given if abs(len(u) - len(w)) <= 1)


# --- the whole of it ---------------------------------------------------------------------------------

class ModelFailure(RuntimeError):
    """A step whose model answered twice with something that is not the JSON asked for."""


OUT_OF_SCOPE = ("Esta vista responde preguntas sobre lo que el grafo contiene: personas, instituciones, obras, lugares, "
                "hechos y períodos de la historia y la cultura de Chile.")


NOT_WRITTEN = "No se pudo redactar la respuesta. Estas son las afirmaciones que el grafo tiene sobre la pregunta."


def nothing_found(graph, run: dict, results: list[dict]) -> str:
    """The answer when no query found a statement: what was looked for, said by the application."""
    names = explorer.names(graph)["entities"]
    tried = [r for r in results if r["entities"]]
    if tried:
        res = tried[0]
        who = [names[k][0] for k in res["entities"]]
        if len(who) > 1 and not res["planned"].get("modo") == "cualquiera":
            text = (f"El grafo no tiene ninguna afirmación en que participen a la vez {', '.join(who[:-1])} y {who[-1]}.")
            bridges = res["levels"][-1].get("bridges") or []
            if bridges:
                text += " Las conectan otras entidades: " + ", ".join(b["name"] for b in bridges[:5]) + "."
            return text
        return f"El grafo no tiene afirmaciones de {who[0]} que respondan esta pregunta."
    if run.get("missing") and not run.get("linked"):
        return "El grafo no tiene ninguna entidad con el nombre " + " ni ".join(f"«{m}»" for m in run["missing"]) + "."
    return "El grafo no contiene afirmaciones con las que responder esta pregunta."


def ask(question: str, graph_name: str = "corpus-final", model: str = llm.MODEL, writer: str | None = llm.WRITER) -> dict:
    graph = config.all_graphs()[graph_name]
    t0 = time.monotonic()
    run: dict = {"question": question, "graph": graph_name, "model": model, "writer": writer or model, "calls": [], "steps": []}

    def call(name: str, system: str, user: str, schema: dict, max_tokens: int, using: str | None = None) -> dict:
        """One model call that answers in JSON. An answer that is cut or is not JSON is asked
        for once more; a second failure is the question's (ModelFailure)."""
        for attempt in (1, 2):
            res = llm.chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                           schema=schema, model=using or model, max_tokens=max_tokens, tag=name)
            run["calls"].append({"step": name, "model": using or model, "prompt_tokens": res["usage"].get("prompt_tokens"),
                                 "completion_tokens": res["usage"].get("completion_tokens"),
                                 "cached": (res["usage"].get("prompt_tokens_details") or {}).get("cached_tokens"),
                                 "cost": res["cost"], "seconds": res["seconds"], "finish": res["finish"],
                                 "user": user, "raw": res["content"]})
            try:
                return json.loads(res["content"])
            except json.JSONDecodeError:
                if attempt == 2:
                    raise ModelFailure(f"{name}: {res['finish']}") from None
        raise AssertionError

    def done(answer: str, in_graph: bool, rows: list[dict] | None = None, checked: dict | None = None) -> dict:
        run["answer"] = checked["text"] if checked else answer
        run["in_graph"] = in_graph
        run["check"] = checked
        run["rows"] = [{"n": g["n"], "query": g["query"], "level": g["level"], "own": g["own"], "ids": [st["id"] for st in g["all"]],
                        "notation": notation(g["st"], explorer.names(graph)["entities"]),
                        "sources": list(dict.fromkeys(st["title"] for st in g["all"])),
                        "sentences": [st["sentence"] for st in g["all"]], "statement": g["st"]} for g in rows or []]
        run["seconds"] = round(time.monotonic() - t0, 2)
        run["cost"] = sum(c["cost"] or 0 for c in run["calls"])
        return run

    # 1. read
    read = call("leer", prompts.READ, question, prompts.READ_SCHEMA, 300)
    run["read"] = read
    if read["ambito"] == "fuera":
        return done(OUT_OF_SCOPE, False)

    # 2. link
    handles: dict[str, str] = {}
    blocks, missing, linked = [], [], []
    for mention in read["menciones"]:
        found, how = link(graph, mention)
        if not found:
            missing.append(mention)
            continue
        lines = [f"Entidades del grafo para «{mention}»" + (" (por un nombre parecido)" if how == "parecido" else "") + ":"]
        item = {"mention": mention, "how": how, "candidates": []}
        for i, e in enumerate(found):
            handle = next((h for h, k in handles.items() if k == e["key"]), None) or f"E{len(handles) + 1}"
            handles[handle] = e["key"]
            lines.append(entity_line(handle, e))
            if i < PROFILED:
                lines.append(profile_text(graph, profile(graph, e["key"])))
            item["candidates"].append({"handle": handle, **{k: e[k] for k in ("key", "name", "type", "statements", "minisites", "years", "description")}})
        blocks.append("\n".join(lines))
        linked.append(item)
    run["linked"], run["missing"] = linked, missing

    # 3. plan, 4. retrieve (again when the plan asks to see a result first)
    period = "no dice" if read["desde"] is None and read["hasta"] is None else f"{read['desde'] or '…'}–{read['hasta'] or '…'}"
    base = (f"Pregunta: «{question}»\nLeído de la pregunta: tipo «{read['tipo']}»; período: {period}.\n\n"
            + ("\n\n".join(blocks) if blocks else "La pregunta no menciona ninguna entidad que el grafo tenga.")
            + (("\n\nSin entidad en el grafo: " + ", ".join(f"«{m}»" for m in missing) + ".") if missing else ""))
    results: list[dict] = []
    seen_note = ""
    for round_ in range(MAX_ROUNDS):
        plan = call("consultar", prompts.PLAN, base + seen_note, prompts.PLAN_SCHEMA, 700)
        got = [r for r in (run_query(graph, c, handles) for c in plan["consultas"]) if r]
        results += got
        run["steps"].append({"round": round_ + 1, "plan": plan,
                             "queries": [{"levels": r["levels"], "unresolved": r["unresolved"], "found": len(r["statements"])} for r in got]})
        if not plan.get("ver_antes") or not got or round_ == MAX_ROUNDS - 1:
            break
        # What the queries found, with a handle for every entity in it, to plan the next step.
        names = explorer.names(graph)["entities"]
        lines = ["\n\nResultado de tus consultas anteriores (puedes usar estas entidades en las siguientes):"]
        for r in got:
            lines.append(f"- {r['levels'][0]['title']}: {r['levels'][0]['total']} afirmaciones.")
            shown = [s for s in r["statements"] if s["level"] == min(x["level"] for x in r["statements"])][:25]
            for st in shown:
                for a in st["args"]:
                    if "entity" in a and a["entity"] not in handles.values():
                        handles[f"E{len(handles) + 1}"] = a["entity"]
                back = {k: h for h, k in handles.items()}
                args = ", ".join(f"{a['role']}: " + (f"{names[a['entity']][0]} [{back[a['entity']]}]" if "entity" in a else f"«{a['literal']}»") for a in st["args"])
                lines.append(f"  {st['predicate']} {{{args}}}" + (f", {fmt_time(st['time']['value'])}" if st["time"]["value"] else ""))
        seen_note += "\n".join(lines) + "\nAhora devuelve solo las consultas que faltan, con \"ver_antes\": false si ya no necesitas ver más."
    run["handles"] = handles

    # 5. write
    rows = select(question, results)
    run["read_rows"] = len(rows)
    run["queries"] = [{"label": f"C{i + 1}", "own_level": r["own_level"], "levels": r["levels"], "read": r["read"],
                       "own_rows": r["own_rows"], "entities": r["entities"]} for i, r in enumerate(results)]
    if not rows:
        return done(nothing_found(graph, run, results), False)
    user = context(graph, question, read, results, rows)
    run["context"] = user
    try:
        written = call("responder", prompts.WRITE, user, prompts.WRITE_SCHEMA, 1200, using=writer)
    except ModelFailure:
        # What was found is still an answer of a kind: the rows are shown without a text.
        run["failed"] = "responder"
        return done(NOT_WRITTEN, True, rows)
    # 6. check; an answer with words no text has is asked for once more, and the better one kept
    checked = check(written["respuesta"], rows, results, graph, question)
    if miscopied(checked, user + " " + question):
        again = call("responder", prompts.WRITE, user, prompts.WRITE_SCHEMA, 1200, using=writer)
        second = check(again["respuesta"], rows, results, graph, question)
        run["rewritten"] = {"first": checked["text"], "unknown_first": checked["unknown_words"], "unknown_second": second["unknown_words"]}
        if len(second["unknown_words"]) < len(checked["unknown_words"]):
            written, checked = again, second
    return done(written["respuesta"], bool(written["en_grafo"]), rows, checked)


def report(run: dict) -> str:
    out = [f"PREGUNTA  {run['question']}", f"  leer:   {json.dumps(run.get('read'), ensure_ascii=False)}"]
    for item in run.get("linked", []):
        cands = "; ".join(f"[{c['handle']}] {c['name']} ({c['type']}, {c['statements']})" for c in item["candidates"])
        out.append(f"  «{item['mention']}» ({item['how']}): {cands}")
    if run.get("missing"):
        out.append(f"  sin entidad: {run['missing']}")
    for step in run.get("steps", []):
        for c, qr in zip(step["plan"]["consultas"], step["queries"] + [None] * 9):
            out.append(f"  consulta r{step['round']}: {json.dumps(c, ensure_ascii=False)}")
            if qr:
                out.append("     " + " | ".join(f"{lv['name']}: {lv['title']} → {lv['total']}" for lv in qr["levels"])
                           + (f"  (sin predicado en el grafo: {qr['unresolved']})" if qr["unresolved"] else ""))
        if step["plan"].get("ver_antes"):
            out.append("     ver_antes")
    out.append(f"  leídas: {run.get('read_rows', 0)} filas")
    out.append(f"RESPUESTA ({'en el grafo' if run['in_graph'] else 'NO en el grafo'})  {run['answer']}")
    if run.get("check"):
        ck = run["check"]
        by_n = {r["n"]: r for r in run["rows"]}
        for n in ck["cited"]:
            out.append(f"    [{n}]{'' if by_n[n]['own'] else ' (contexto)'} {by_n[n]['notation']} — {'; '.join(by_n[n]['sources'][:2])}")
        flags = [(s["flags"], s["text"][:70]) for s in ck["sentences"] if s["flags"]]
        if flags or ck["dropped"] or ck["unknown_words"]:
            out.append(f"  AVISOS: citas quitadas {ck['dropped']}; palabras desconocidas {ck['unknown_words']}; {flags}")
    if run.get("rewritten"):
        out.append(f"  REESCRITA: {run['rewritten']}")
    calls = ", ".join(f"{c['step']} {c['prompt_tokens']}+{c['completion_tokens']} ({c['cached'] or 0} en caché) {c['seconds']} s" for c in run["calls"])
    out.append(f"  {calls} · USD {run['cost']:.5f} · {run['seconds']} s")
    return "\n".join(out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    result = ask(" ".join(sys.argv[1:]))
    print(report(result))
    print(f"\n(gastado hasta ahora: USD {llm.spent():.4f})")
