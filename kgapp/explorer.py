"""The explorer (view 2): what a set of filters selects from a graph, as read-only Cypher.

A query is a set of conditions on statements, all of which must hold (docs/EXPLORER.md). Every
condition is a parameter of one WHERE whose text never changes: what a visitor types reaches
the database only as parameters, and the full-text queries are built from its words alone.

Time. A statement sits at the start of its time, or at its end when the text only gives an end.
Statements go by the year they sit in; within a year, by when they end, so that a day comes
before the month, the year or the period that contains it. A period keeps the statements that
sit in it and, after them, those that began earlier and were still running: the wider spans,
from the narrowest to the widest. Statements with no time come last, and only without a period.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import re
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from functools import lru_cache

from . import config, db, texts

TYPES = ("PERSON", "ORG", "PLACE", "EVENT", "WORK", "ROLE", "OTHER")
PARTS = ("presentacion", "cronologia")
ENTITY_KEY = re.compile(r"e_[0-9a-f]{12}")
PREDICATE_KEY = re.compile(r"p_[0-9a-f]{12}")
STATEMENT_ID = re.compile(r"s_[0-9a-f]{12}")
MAX_ENTITIES = 3
PAGE, MAX_PAGE = 120, 300
LISTED = 40          # values a list of the filters shows at most
CHRONOLOGY = "_Chronology"

# The index analyzer (standard-folding) drops these; a query made only of them finds nothing.
STOP_WORDS = frozenset("a an and are as at be but by for if in into is it no not of on or such that the their "
                       "then there these they this to was will with".split())


class BadQuery(ValueError):
    """A parameter of the request that cannot be a filter; its message is for the visitor."""


@dataclass(frozen=True)
class Query:
    entities: tuple[tuple[str, str | None], ...] = ()    # (entity key, role or None for any)
    any: bool = False             # several entities: any of them, instead of at least two
    year_from: int | None = None
    year_to: int | None = None
    undated: bool = True          # without a period: also the statements with no time
    wider: bool = True            # with a period: also the wider spans that include it
    predicates: tuple[str, ...] = ()
    types: tuple[str, ...] = ()
    sources: tuple[str, ...] = ()
    part: str | None = None
    nary: bool = False
    text: str = ""

    @property
    def timed(self) -> bool:
        return self.year_from is not None or self.year_to is not None

    @property
    def empty(self) -> bool:
        return not (self.entities or self.timed or self.predicates or self.types or self.sources
                    or self.part or self.nary or self.text)


def parse(e=(), modo=None, desde=None, hasta=None, sinfecha=None, amplios=None, p=(), tipo=(), fuente=(),
          parte=None, participantes=None, texto="") -> Query:
    """The request's parameters (the page's own URL) as a query, or BadQuery."""
    entities = []
    for item in e:
        key, _, role = item.partition("~")
        if not ENTITY_KEY.fullmatch(key):
            raise BadQuery(f"«{item[:40]}» no es una entidad.")
        role = role.strip()[:80] or None
        if key not in [k for k, _ in entities]:
            entities.append((key, role))
    if len(entities) > MAX_ENTITIES:
        raise BadQuery(f"Una consulta admite hasta {MAX_ENTITIES} entidades.")
    for name, year in (("desde", desde), ("hasta", hasta)):
        if year is not None and not 1 <= year <= 9999:
            raise BadQuery(f"«{name}» debe ser un año entre 1 y 9999.")
    if desde is not None and hasta is not None and desde > hasta:
        desde, hasta = hasta, desde
    if any(not PREDICATE_KEY.fullmatch(k) for k in p):
        raise BadQuery("Un predicado de la consulta no es válido.")
    if any(t not in TYPES for t in tipo):
        raise BadQuery(f"Los tipos de entidad son {', '.join(TYPES)}.")
    if parte is not None and parte not in PARTS:
        raise BadQuery("La parte es «presentacion» o «cronologia».")
    if len(p) > 20 or len(fuente) > 20 or any(len(s) > 300 for s in fuente) or len(texto) > 200:
        raise BadQuery("La consulta es demasiado larga.")
    return Query(
        entities=tuple(entities), any=modo == "cualquiera" and len(entities) > 1,
        year_from=desde, year_to=hasta, undated=sinfecha != "no", wider=amplios != "no",
        predicates=tuple(dict.fromkeys(p)), types=tuple(dict.fromkeys(tipo)),
        sources=tuple(dict.fromkeys(fuente)), part=parte, nary=participantes is not None and participantes >= 3,
        text=" ".join(texto.split()))


# --- words -----------------------------------------------------------------------------------

def fold(text: str) -> str:
    """Lower case without accents, as the full-text indexes fold their terms."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def words(text: str) -> list[str]:
    """The words of what a visitor typed: letters and digits only, folded."""
    return re.findall(r"[^\W_]+", fold(text))


def lucene_all(text: str) -> str | None:
    """A full-text query that asks for every word (None when no word can be searched)."""
    terms = [w for w in words(text) if w not in STOP_WORDS]
    return " ".join("+" + w for w in terms) or None


def lucene_prefix(text: str) -> str | None:
    """As lucene_all, but the last word may be the beginning of one (search as you type)."""
    ws = words(text)
    if not ws:
        return None
    terms = ["+" + w for w in ws[:-1] if w not in STOP_WORDS] + [f"+{ws[-1]}*"]
    return " ".join(terms)


# --- the query as Cypher ---------------------------------------------------------------------

def match(q: Query) -> str:
    """Where a query starts: its most selective condition. Every other one is in WHERE."""
    if q.text:
        return "CALL db.index.fulltext.queryNodes('statement_text', $lucene) YIELD node AS st"
    if q.entities:
        if not q.any and len(q.entities) <= 2:        # all of them are needed: start from one
            return "MATCH (:Entity {key: $anchor})<-[:ARG]-(st:Statement)"
        return "MATCH (e0:Entity) WHERE e0.key IN $focalKeys MATCH (e0)<-[:ARG]-(st:Statement)"
    if q.sources:
        return "MATCH (st:Statement) WHERE st.doc_id IN $docs"
    if q.predicates:
        return "MATCH (p0:Predicate) WHERE p0.key IN $preds MATCH (p0)<-[:HAS_PREDICATE]-(st:Statement)"
    return "MATCH (st:Statement)"


# `a` is where the statement sits in time; `tier` is 0 in the period (or when there is none),
# 1 for a wider span that includes the period, 2 for no time.
WHERE = """
WITH DISTINCT st, coalesce(st.time_start, st.time_end) AS a
WHERE size([f IN $focal WHERE EXISTS { (st)-[r:ARG]->(:Entity {key: f.key})
                                        WHERE f.role IS NULL OR r.role = f.role }]) >= $atLeast
  AND (size($preds) = 0 OR EXISTS { (st)-[:HAS_PREDICATE]->(p:Predicate) WHERE p.key IN $preds })
  AND (size($docs) = 0 OR st.doc_id IN $docs)
  AND ($part IS NULL OR st.doc_part = $part)
  AND (NOT $nary OR st.n_args >= 3)
  AND (size($types) = 0 OR EXISTS { (st)-[:ARG]->(x:Entity) WHERE x.type IN $types AND NOT x.key IN $focalKeys })
  AND CASE WHEN $timed
        THEN (a IS NOT NULL AND ($lo IS NULL OR a >= $lo) AND ($hi IS NULL OR a <= $hi))
             OR ($wider AND $lo IS NOT NULL AND st.time_start < $lo AND (st.time_end IS NULL OR st.time_end >= $lo))
        ELSE $undated OR a IS NOT NULL END
WITH st, a, CASE WHEN a IS NULL THEN 2 WHEN $timed AND $lo IS NOT NULL AND a < $lo THEN 1 ELSE 0 END AS tier
"""

ORDER = """
ORDER BY tier,
  CASE tier WHEN 0 THEN a.year
            WHEN 1 THEN duration.inDays(st.time_start, coalesce(st.time_end, $hi, date('9999-12-31'))).days
            ELSE 0 END,
  CASE tier WHEN 0 THEN coalesce(st.time_end, date('9999-12-31')) ELSE date('9999-12-31') END,
  st.time_start IS NULL, st.time_start DESC, st.doc_id, st.sentence_index, st.id
"""

STEM = f"CASE WHEN st.doc_id ENDS WITH '{CHRONOLOGY}' THEN left(st.doc_id, size(st.doc_id) - {len(CHRONOLOGY)}) ELSE st.doc_id END"

ROWS = ORDER + """
SKIP $skip LIMIT $limit
WITH collect([st, tier]) AS page
UNWIND range(0, size(page) - 1) AS i
WITH i, page[i][0] AS st, page[i][1] AS tier
OPTIONAL MATCH (st)-[:HAS_PREDICATE]->(p:Predicate)
RETURN i, tier, st.id AS id, st.predicate AS predicate, st.predicate_text AS predicate_text, p.key AS canonical,
       st.args_json AS args, st.time_value AS tv, st.time_kind AS tk, st.time_start AS ts, st.time_end AS te,
       st.time_explicit AS tx, st.doc_id AS doc, st.doc_part AS part, st.sentence_index AS unit,
       st.char_start AS c0, st.char_end AS c1
ORDER BY i
"""

TOTALS = f"""
RETURN count(st) AS total, sum(CASE tier WHEN 0 THEN 1 ELSE 0 END) AS sits, sum(CASE tier WHEN 1 THEN 1 ELSE 0 END) AS wider,
       sum(CASE tier WHEN 2 THEN 1 ELSE 0 END) AS undated, count(DISTINCT {STEM}) AS minisites,
       min(CASE WHEN tier = 0 AND st.time_kind <> 'century' THEN a.year END) AS first,
       max(CASE WHEN tier = 0 AND st.time_kind <> 'century' THEN a.year END) AS last
"""
HISTOGRAM = "WITH a WHERE a IS NOT NULL RETURN a.year AS year, count(*) AS n ORDER BY year"
BY_PREDICATE = f"""
MATCH (st)-[:HAS_PREDICATE]->(p:Predicate)
WITH p.key AS key, count(*) AS n ORDER BY n DESC, key
WITH collect([key, n]) AS found RETURN found[..{LISTED}] AS top, size(found) AS total
"""
BY_ENTITY = f"""
MATCH (st)-[:ARG]->(x:Entity) WHERE NOT x.key IN $focalKeys
WITH x.key AS key, count(DISTINCT st) AS n ORDER BY n DESC, key
WITH collect([key, n]) AS found RETURN found[..{LISTED}] AS top, size(found) AS total
"""
BY_TYPE = """
MATCH (st)-[:ARG]->(x:Entity) WHERE NOT x.key IN $focalKeys
RETURN x.type AS type, count(DISTINCT st) AS n ORDER BY n DESC, type
"""
BY_SOURCE = f"""
WITH {STEM} AS stem, count(*) AS n ORDER BY n DESC, stem
WITH collect([stem, n]) AS found RETURN found[..{LISTED}] AS top, size(found) AS total
"""
# How many different entities of each type take part, besides the queried ones.
BY_KIND = """
MATCH (st)-[:ARG]->(x:Entity) WHERE NOT x.key IN $focalKeys
RETURN x.type AS type, count(DISTINCT x) AS n ORDER BY n DESC, type
"""
BY_ROLE = """
MATCH (st)-[r:ARG]->(:Entity {key: $of})
RETURN r.role AS role, count(DISTINCT st) AS n ORDER BY n DESC, role
"""
# For two entities that share no statement: the entities each shares statements with.
BRIDGES = """
MATCH (:Entity {key: $a})<-[:ARG]-(s1:Statement)-[:ARG]->(x:Entity) WHERE NOT x.key IN [$a, $b]
WITH x, count(DISTINCT s1) AS na
MATCH (x)<-[:ARG]-(s2:Statement)-[:ARG]->(:Entity {key: $b})
WITH x, na, count(DISTINCT s2) AS nb
RETURN x.key AS key, na, nb
ORDER BY CASE WHEN na < nb THEN na ELSE nb END DESC, na + nb DESC, key LIMIT 12
"""


def params(q: Query) -> dict:
    keys = [k for k, _ in q.entities]
    return {
        "lucene": lucene_all(q.text) if q.text else None,
        "anchor": keys[0] if keys else None,
        "focal": [{"key": k, "role": r} for k, r in q.entities], "focalKeys": keys,
        "atLeast": 0 if not keys else 1 if q.any or len(keys) == 1 else 2,
        "preds": list(q.predicates),
        "docs": [doc for stem in q.sources for doc in (stem, stem + CHRONOLOGY)],
        "part": q.part, "nary": q.nary, "types": list(q.types),
        "timed": q.timed, "wider": q.wider, "undated": q.undated,
        "lo": dt.date(q.year_from, 1, 1) if q.year_from is not None else None,
        "hi": dt.date(q.year_to, 12, 31) if q.year_to is not None else None,
    }


def cypher(q: Query, tail: str) -> str:
    return match(q) + WHERE + tail


def _run(graph: config.Graph, q: Query, tail: str, **more) -> list[dict]:
    if q.text and lucene_all(q.text) is None:       # nothing to search for: nothing found
        return []
    return db.read(graph, cypher(q, tail), {**params(q), **more})


# --- what a graph names, read once -------------------------------------------------------------

_lock = threading.Lock()
_names: dict[str, dict] = {}


def display_name(canonical: str, counts: dict[str, int]) -> str:
    """The name most mentions use (docs/BRIEF.md); the canonical name wins a tie."""
    if not counts:
        return canonical
    best = max(counts.values())
    if counts.get(canonical, 0) == best:
        return canonical
    return sorted(name for name, n in counts.items() if n == best)[0]


def names(graph: config.Graph) -> dict:
    """Per graph: every entity's display name and type (and the name as a search reads it),
    every canonical predicate's label, every minisite's title. A graph never changes after its
    import, so they are read once."""
    with _lock:
        if graph.name not in _names:
            ents = db.read(graph, """
                MATCH (e:Entity) OPTIONAL MATCH (e)-[m:MENTIONED_IN]->()
                WITH e, m.name AS name, count(m) AS n
                RETURN e.key AS key, e.canonical_name AS canonical, e.type AS type, collect([name, n]) AS names
                """, timeout=60)
            preds = db.read(graph, "MATCH (p:Predicate) RETURN p.key AS key, p.label AS label", timeout=30)
            srcs = db.read(graph, "MATCH (s:Source) RETURN s.article_id AS stem, s.title AS title, s.url AS url", timeout=30)
            entities = {r["key"]: (display_name(r["canonical"], {n: c for n, c in r["names"] if n}),
                                   r["type"] if r["type"] in TYPES else "OTHER") for r in ents}
            _names[graph.name] = {
                "entities": entities,
                "folded": {key: " ".join(words(name)) for key, (name, _) in entities.items()},
                "predicates": {r["key"]: r["label"] or "" for r in preds},
                "sources": {r["stem"]: (r["title"] or r["stem"], r["url"] or "") for r in srcs},
            }
        return _names[graph.name]


def warm(graph: config.Graph) -> None:
    """Read a graph's names, the start page's figures and the lists of the whole graph (what a
    query of one minisite, one predicate or one type shows beside its own) ahead of the first
    request; a database that is down is left for the request to report."""
    try:
        names(graph)
        _summary(graph.name, Query())
        for part in ("predicates", "types", "sources"):
            _part(graph.name, Query(), part, None)      # as an answer asks for it: the same entry
    except Exception:  # noqa: BLE001 (best effort, at start-up)
        pass


def forget() -> None:
    """Drop what was read from the graphs (tests, or after an import)."""
    with _lock:
        _names.clear()
    _summary.cache_clear()
    _page.cache_clear()
    _part.cache_clear()
    _search.cache_clear()


# --- answers -----------------------------------------------------------------------------------

_pool = ThreadPoolExecutor(max_workers=10, thread_name_prefix="explorer")


def iso(value) -> str | None:
    if value is None:
        return None
    return value.iso_format() if hasattr(value, "iso_format") else value.isoformat()


def stem_of(doc_id: str) -> str:
    return doc_id[:-len(CHRONOLOGY)] if doc_id.endswith(CHRONOLOGY) else doc_id


def arguments(args_json: str | None, entities: dict) -> list[dict]:
    """A statement's arguments in order: an entity of the graph with the name its text gives it,
    or a literal."""
    out = []
    for arg in json.loads(args_json or "[]"):
        if arg.get("entity") in entities:
            out.append({"role": arg["role"], "entity": arg["entity"], "as": arg.get("name") or ""})
        else:
            out.append({"role": arg["role"], "literal": arg.get("literal") or arg.get("name") or ""})
    return out


def statement_row(graph: config.Graph, r: dict, known: dict) -> dict:
    stem = stem_of(r["doc"])
    text = texts.read_text(graph.text_root, r["doc"])
    return {
        "id": r["id"], "tier": ("periodo", "amplio", "sinfecha")[r["tier"]],
        "predicate": r["predicate"] or "", "predicate_text": r["predicate_text"] or "", "canonical": r["canonical"],
        "args": arguments(r["args"], known["entities"]),
        "time": {"value": r["tv"], "kind": r["tk"], "start": iso(r["ts"]), "end": iso(r["te"]), "explicit": bool(r["tx"])},
        "stem": stem, "title": known["sources"].get(stem, (stem, ""))[0], "part": r["part"], "unit": r["unit"],
        "char_start": r["c0"], "char_end": r["c1"],
        # Provenance is this lookup in the stored text, never a copy.
        "sentence": text[r["c0"]:r["c1"]],
    }


@lru_cache(maxsize=512)
def _page(graph_name: str, q: Query, skip: int, limit: int) -> dict:
    graph = config.all_graphs()[graph_name]
    known = names(graph)
    rows = _run(graph, q, ROWS, skip=skip, limit=limit + 1)
    statements = [statement_row(graph, r, known) for r in rows[:limit]]
    used = {a["entity"] for st in statements for a in st["args"] if "entity" in a}
    return {
        "statements": statements,
        "entities": {k: {"name": known["entities"][k][0], "type": known["entities"][k][1]} for k in sorted(used)},
        "predicates": {st["canonical"]: known["predicates"].get(st["canonical"], "") for st in statements if st["canonical"]},
        "next": skip + limit if len(rows) > limit else None,
    }


TAILS = {"totals": TOTALS, "histogram": HISTOGRAM, "predicates": BY_PREDICATE, "entities": BY_ENTITY,
         "types": BY_TYPE, "sources": BY_SOURCE, "roles": BY_ROLE, "kinds": BY_KIND}


def settled(q: Query) -> Query:
    """A query with the choice that does not apply to it at its default: the wider spans are of
    a period, the statements with no time of a query without one. Equal queries share answers."""
    return replace(q, undated=True) if q.timed else replace(q, wider=True)


@lru_cache(maxsize=4096)
def _part(graph_name: str, q: Query, part: str, of: str | None = None) -> tuple[dict, ...]:
    """One part of an answer: the totals, the histogram or a list, as rows (to read, not to
    change). The list of a filter is counted without that filter's own condition, so many
    answers share it: every query that is only a minisite shows the list of all minisites,
    which reads every statement once."""
    graph = config.all_graphs()[graph_name]
    return tuple(_run(graph, q, TAILS[part], **({"of": of} if of else {})))


@lru_cache(maxsize=512)
def _summary(graph_name: str, q: Query) -> dict:
    graph = config.all_graphs()[graph_name]
    known = names(graph)

    def ask(part: str, on: Query, of: str | None = None):
        return _pool.submit(_part, graph_name, settled(on), part, of)

    jobs = {
        "totals": ask("totals", q),
        "histogram": ask("histogram", replace(q, year_from=None, year_to=None, undated=False)),
    }
    if not q.empty:
        jobs |= {
            "predicates": ask("predicates", replace(q, predicates=())),
            "entities": ask("entities", q),
            "types": ask("types", replace(q, types=())),
            "sources": ask("sources", replace(q, sources=())),
        }
        for i, (key, _) in enumerate(q.entities):
            anyrole = q.entities[:i] + ((key, None),) + q.entities[i + 1:]
            jobs[f"role:{key}"] = ask("roles", replace(q, entities=anyrole), key)
    got = {name: job.result() for name, job in jobs.items()}

    totals = got["totals"][0] if got["totals"] else {}
    out = {
        "total": totals.get("total", 0), "in_period": totals.get("sits", 0), "wider": totals.get("wider", 0),
        "undated": totals.get("undated", 0), "minisites": totals.get("minisites", 0),
        "years": [totals["first"], totals["last"]] if totals.get("first") is not None else None,
        "histogram": [[r["year"], r["n"]] for r in got["histogram"]],
    }
    if q.empty:
        return out

    def listed(rows, item):
        row = rows[0] if rows else {"top": [], "total": 0}
        return {"total": row["total"], "top": [item(k, n) for k, n in row["top"]]}

    ents, preds, srcs = known["entities"], known["predicates"], known["sources"]
    out["facets"] = {
        "predicates": listed(got["predicates"], lambda k, n: {"key": k, "label": preds.get(k, ""), "n": n}),
        "entities": listed(got["entities"], lambda k, n: {"key": k, "name": ents[k][0], "type": ents[k][1], "n": n}),
        "types": [{"type": r["type"] if r["type"] in TYPES else "OTHER", "n": r["n"]} for r in got["types"]],
        "sources": listed(got["sources"], lambda k, n: {"stem": k, "title": srcs.get(k, (k, ""))[0], "n": n}),
        "roles": {key: [{"role": r["role"], "n": r["n"]} for r in got[f"role:{key}"]] for key, _ in q.entities},
    }
    if out["total"] == 0 and len(q.entities) == 2 and not q.any:
        (a, _), (b, _) = q.entities
        out["bridges"] = [{"key": r["key"], "name": ents[r["key"]][0], "type": ents[r["key"]][1], "a": r["na"], "b": r["nb"]}
                          for r in db.read(graph, BRIDGES, {"a": a, "b": b})]
    return out


def explore(graph: config.Graph, q: Query, skip: int = 0, limit: int = PAGE) -> dict:
    """What the page draws: the totals, the histogram and the lists with their counts (asked
    with the first part only), and one part of the statements, in order."""
    known = names(graph)
    limit = max(1, min(limit, MAX_PAGE))
    # What the query names and this graph does not have is left out, and said.
    missing = {"entities": [k for k, _ in q.entities if k not in known["entities"]],
               "predicates": [k for k in q.predicates if k not in known["predicates"]],
               "sources": [s for s in q.sources if s not in known["sources"]]}
    q = replace(q, entities=tuple(e for e in q.entities if e[0] in known["entities"]),
                predicates=tuple(k for k in q.predicates if k in known["predicates"]),
                sources=tuple(s for s in q.sources if s in known["sources"]))
    q = settled(replace(q, any=q.any and len(q.entities) > 1))
    out = {"graph": graph.name, "missing": missing, "query": {
        "entities": [{"key": k, "role": r, "name": known["entities"][k][0], "type": known["entities"][k][1]}
                     for k, r in q.entities],
        "predicates": [{"key": k, "label": known["predicates"][k]} for k in q.predicates],
        "sources": [{"stem": s, "title": known["sources"][s][0]} for s in q.sources],
    }}
    # The statements are asked for while the counts are: the answer takes as long as its slowest
    # query, not their sum.
    page = None if q.empty else _pool.submit(_page, graph.name, q, skip, limit)
    if skip == 0:
        out |= _summary(graph.name, q)
    out |= page.result() if page else {"statements": [], "entities": {}, "predicates": {}, "next": None}
    return out


def selection(graph: config.Graph, q: Query, cap: int = 1500) -> dict:
    """What a query selects, for the questions (kgapp/ask.py), which read its statements
    instead of drawing them: how many there are, of how many minisites and between which
    years; who takes part in them most, and how many different entities of each type; its
    statements in the explorer's order (the first `cap`); and, for two entities that share
    no statement, the entities that join them."""
    known = names(graph)
    q = settled(replace(q, any=q.any and len(q.entities) > 1))
    parts = {part: _pool.submit(_part, graph.name, q, part, None) for part in ("totals", "entities", "kinds")}
    page = _pool.submit(_page, graph.name, q, 0, cap)
    totals = (parts["totals"].result() or ({},))[0]
    top = (parts["entities"].result() or ({"top": []},))[0]["top"]
    ents = known["entities"]
    out = {
        "total": totals.get("total", 0), "minisites": totals.get("minisites", 0),
        "years": [totals["first"], totals["last"]] if totals.get("first") is not None else None,
        "top": [{"key": k, "name": ents[k][0], "type": ents[k][1], "n": n} for k, n in top[:15] if k in ents],
        "kinds": {(r["type"] if r["type"] in TYPES else "OTHER"): r["n"] for r in parts["kinds"].result()},
        "statements": page.result()["statements"], "bridges": [],
    }
    if out["total"] == 0 and len(q.entities) == 2 and not q.any:
        (a, _), (b, _) = q.entities
        out["bridges"] = [{"key": r["key"], "name": ents[r["key"]][0], "type": ents[r["key"]][1], "a": r["na"], "b": r["nb"]}
                          for r in db.read(graph, BRIDGES, {"a": a, "b": b}) if r["key"] in ents]
    return out


def as_url(q: Query) -> str:
    """A query as the parameters of its page in the explorer (web/src/explorer/query.ts)."""
    from urllib.parse import urlencode
    pairs: list[tuple[str, object]] = [("e", f"{k}~{r}" if r else k) for k, r in q.entities]
    if q.any and len(q.entities) > 1:
        pairs.append(("modo", "cualquiera"))
    if q.year_from is not None:
        pairs.append(("desde", q.year_from))
    if q.year_to is not None:
        pairs.append(("hasta", q.year_to))
    if q.timed and not q.wider:
        pairs.append(("amplios", "no"))
    pairs += [("p", p) for p in q.predicates] + [("tipo", t) for t in q.types] + [("fuente", s) for s in q.sources]
    if q.part:
        pairs.append(("parte", q.part))
    if q.nary:
        pairs.append(("participantes", 3))
    if q.text:
        pairs.append(("texto", q.text))
    return urlencode(pairs)


# --- search --------------------------------------------------------------------------------------

# What an entity's statements add up to: how many, and between which years (a century is not a
# year: "siglo XIX" counts only when the entity has nothing more exact).
SPAN = """
  MATCH (e)<-[:ARG]-(st:Statement)
  WITH DISTINCT st, coalesce(st.time_start, st.time_end) AS a
  RETURN count(st) AS statements, min(a) AS first_any, max(a) AS last_any,
         min(CASE WHEN st.time_kind <> 'century' THEN a END) AS first,
         max(CASE WHEN st.time_kind <> 'century' THEN a END) AS last
"""


def years(row: dict) -> list[int] | None:
    first, last = (row["first"], row["last"]) if row["first"] is not None else (row["first_any"], row["last_any"])
    return [first.year, last.year] if first is not None else None


# The entities one of whose names holds the words typed, with how often statements name each
# (its degree: no statement is read). The index gives a word's beginning no score, so they are
# all asked for, and the ones the graph says most about are kept.
CANDIDATES = """
CALL db.index.fulltext.queryNodes('entity_names', $lucene, {limit: 20000}) YIELD node AS e
WITH e, COUNT { (e)<-[:ARG]-() } AS uses ORDER BY uses DESC LIMIT 500
RETURN e.key AS key, uses
"""

FOUND = """
UNWIND $keys AS key
MATCH (e:Entity {key: key})
CALL (e) {""" + SPAN + """}
RETURN e.key AS key, e.canonical_name AS canonical, e.aliases AS aliases, statements, first, last, first_any, last_any,
       COUNT { (e)-[:MENTIONED_IN]->() } AS minisites,
       [(e)-[m:MENTIONED_IN]->() WHERE m.description IS NOT NULL | m.description] AS descriptions
"""

# What the fit of a name to what was typed adds to the logarithm of the entity's statements: a
# name that is the query counts as twelve times the statements, and one that begins with it as
# twice; an entity found by another of its names than the one shown, as a fifth of them.
FIT = {"exact": 2.5, "begins": 0.7, "holds": 0.0, "alias": -1.5}


def fit(name: str, typed: str) -> str:
    """How a name (folded) answers what was typed (folded)."""
    return "exact" if name == typed else "begins" if name.startswith(typed) else "holds" if typed in name else "alias"


def description(candidates: list[str]) -> str:
    """One of the descriptions the inventories gave an entity: the fullest."""
    return max(candidates, key=len, default="")


def search(graph: config.Graph, text: str, limit: int = 10) -> list[dict]:
    """Entities by any of their names, without accents or case, the last word as typed so far.
    The entity the graph says most about comes first ("neruda" is Pablo Neruda before the books
    named after him), with an advantage to the name that is, or begins with, what was typed."""
    typed = words(text)
    if not typed:
        return []
    limit = max(1, min(limit, 30))
    found = _search(graph.name, lucene_prefix(text), " ".join(typed), limit)
    if not found and len(typed[-1]) > 3:
        # A name with an apostrophe typed without it ("ohiggins", "dhalmar"): the index holds
        # its two parts as two words.
        apart = " ".join([*typed[:-1], typed[-1][0], typed[-1][1:]])
        found = _search(graph.name, lucene_prefix(apart), apart, limit)
    return found


@lru_cache(maxsize=2048)
def _search(graph_name: str, query: str, typed: str, limit: int) -> list[dict]:
    graph = config.all_graphs()[graph_name]
    known, folded = names(graph)["entities"], names(graph)["folded"]
    ranked = sorted((-(math.log1p(r["uses"]) + FIT[fit(folded[r["key"]], typed)]), known[r["key"]][0], r["key"])
                    for r in db.read(graph, CANDIDATES, {"lucene": query}) if r["key"] in known)
    keys = [key for *_, key in ranked[:limit]]
    rows = {r["key"]: r for r in db.read(graph, FOUND, {"keys": keys})}
    found = []
    for key in keys:
        if key not in rows:
            continue
        r, (name, kind) = rows[key], known[key]
        others = [a for a in dict.fromkeys([r["canonical"], *(r["aliases"] or [])]) if a and a != name]
        found.append({
            "key": key, "name": name, "type": kind, "aliases": others,
            # When the name shown does not hold what was typed, the name that does.
            "matched": (next((a for a in others if typed in " ".join(words(a))), None)
                        if fit(folded[key], typed) == "alias" else None),
            "statements": r["statements"], "minisites": r["minisites"],
            "years": years(r), "description": description(r["descriptions"]),
        })
    return found


# --- one statement, one entity -----------------------------------------------------------------

def excerpt(text: str, start: int, end: int, around: int = 170) -> dict:
    """A unit in its stored text, with what is written before and after it (cut at a word)."""
    before, after = text[max(0, start - around):start], text[end:end + around]
    if start > around and " " in before:
        before = "…" + before[before.index(" "):]
    if end + around < len(text) and " " in after:
        after = after[:after.rindex(" ")] + " …"
    return {"before": before, "sentence": text[start:end], "after": after}


VERSIONS = """
MATCH (st:Statement {id: $id})-[:HAS_PREDICATE]->(p:Predicate)
MATCH (st)-[r:ARG]->(e:Entity)
WITH st, p, collect(r.role + '|' + e.key) AS mine, collect(e)[0] AS first
MATCH (first)<-[:ARG]-(o:Statement)-[:HAS_PREDICATE]->(p)
WHERE o <> st AND NOT (o.doc_id = st.doc_id AND o.sentence_index = st.sentence_index)
WITH DISTINCT st, o, mine, [(o)-[b:ARG]->(x:Entity) | b.role + '|' + x.key] AS theirs
WHERE size(mine) = size(theirs) AND all(m IN mine WHERE m IN theirs)
RETURN o.id AS id, o.time_value AS tv, o.time_start AS ts, o.time_end AS te, o.doc_id AS doc, o.doc_part AS part,
       o.char_start AS c0, o.char_end AS c1, st.time_start AS ts0, st.time_end AS te0
ORDER BY coalesce(o.time_start, o.time_end), o.doc_id, o.sentence_index LIMIT 40
"""


def apart(a_start, a_end, b_start, b_end) -> bool:
    """Whether two times, each known, do not overlap: the sources date the fact differently."""
    if (a_start is None and a_end is None) or (b_start is None and b_end is None):
        return False
    a0, a1 = a_start or a_end, a_end or a_start
    b0, b1 = b_start or b_end, b_end or b_start
    return a1 < b0 or b1 < a0


def statement(graph: config.Graph, sid: str) -> dict | None:
    rows = db.read(graph, """
        MATCH (st:Statement {id: $id})
        OPTIONAL MATCH (st)-[:HAS_PREDICATE]->(p:Predicate)
        RETURN st {.*} AS st, p.key AS pkey, p.label AS label, p.definition AS definition,
               p.n_statements AS uses, size(coalesce(p.members, [])) AS members
        """, {"id": sid})
    if not rows:
        return None
    known = names(graph)
    st, row = rows[0]["st"], rows[0]
    stem = stem_of(st["doc_id"])
    title, url = known["sources"].get(stem, (stem, ""))
    text = texts.read_text(graph.text_root, st["doc_id"])
    versions = []
    for v in db.read(graph, VERSIONS, {"id": sid}):
        vstem = stem_of(v["doc"])
        versions.append({
            "id": v["id"], "time": v["tv"], "stem": vstem, "title": known["sources"].get(vstem, (vstem, ""))[0],
            "part": v["part"], "char_start": v["c0"], "char_end": v["c1"],
            "sentence": texts.read_text(graph.text_root, v["doc"])[v["c0"]:v["c1"]],
            "other_date": apart(v["ts0"], v["te0"], v["ts"], v["te"]),
        })
    args = arguments(st.get("args_json"), known["entities"])
    for a in args:
        if "entity" in a:
            a["name"], a["type"] = known["entities"][a["entity"]]
    return {
        "id": st["id"], "graph": graph.name, "compact": st.get("compact") or "",
        "predicate": {"text": st.get("predicate_text") or "", "normalized": st.get("predicate") or "",
                      "canonical": {"key": row["pkey"], "label": row["label"] or "", "definition": row["definition"] or "",
                                    "statements": row["uses"], "members": row["members"]} if row["pkey"] else None},
        "args": args,
        "time": {"value": st.get("time_value"), "kind": st.get("time_kind"), "precision": st.get("time_precision"),
                 "start": iso(st.get("time_start")), "end": iso(st.get("time_end")), "explicit": bool(st.get("time_explicit"))},
        "source": {"stem": stem, "title": title, "url": url, "part": st.get("doc_part"), "unit": st.get("sentence_index"),
                   "char_start": st["char_start"], "char_end": st["char_end"]},
        "excerpt": excerpt(text, st["char_start"], st["char_end"]),
        "versions": versions,
        "more": {"confidence": st.get("confidence"), "notes": st.get("notes") or "", "anomalies": st.get("anomalies") or [],
                 "extraction_model": st.get("extraction_model") or "", "extraction_method": st.get("extraction_method") or "",
                 "extraction_trace_id": st.get("extraction_trace_id") or ""},
    }


def entity(graph: config.Graph, key: str) -> dict | None:
    known = names(graph)
    if key not in known["entities"]:
        return None
    name, kind = known["entities"][key]
    jobs = {
        "base": _pool.submit(db.read, graph, """
            MATCH (e:Entity {key: $key})
            CALL (e) {""" + SPAN + """}
            RETURN e.canonical_name AS canonical, e.aliases AS aliases, statements, first, last, first_any, last_any
            """, {"key": key}),
        "roles": _pool.submit(db.read, graph, """
            MATCH (:Entity {key: $key})<-[r:ARG]-(st:Statement)
            RETURN r.role AS role, count(DISTINCT st) AS n ORDER BY n DESC, role LIMIT 12
            """, {"key": key}),
        "with": _pool.submit(db.read, graph, """
            MATCH (e:Entity {key: $key})<-[:ARG]-(st:Statement)-[:ARG]->(x:Entity) WHERE x <> e
            RETURN x.key AS key, count(DISTINCT st) AS n ORDER BY n DESC, key LIMIT 12
            """, {"key": key}),
        "mentions": _pool.submit(db.read, graph, """
            MATCH (:Entity {key: $key})-[m:MENTIONED_IN]->(s:Source)
            RETURN s.article_id AS stem, s.title AS title, m.name AS name, m.type AS type, m.forms AS forms,
                   m.description AS description, m.known_as AS known_as, m.route AS route, m.score AS score,
                   m.candidate AS candidate, m.reason AS reason, m.via AS via
            ORDER BY title, name
            """, {"key": key}),
    }
    got = {k: job.result() for k, job in jobs.items()}
    base = got["base"][0]
    others = [a for a in dict.fromkeys([base["canonical"], *(base["aliases"] or [])]) if a and a != name]
    same = db.read(graph, """
        MATCH (e:Entity) WHERE e.canonical_name IN $names AND e.key <> $key
        CALL (e) {""" + SPAN + """}
        RETURN e.key AS key, statements, first, last, first_any, last_any,
               [(e)-[m:MENTIONED_IN]->() WHERE m.description IS NOT NULL | m.description] AS descriptions
        ORDER BY statements DESC, key LIMIT 20
        """, {"names": list(dict.fromkeys([name, base["canonical"]])), "key": key})
    ents = known["entities"]
    return {
        "key": key, "graph": graph.name, "name": name, "canonical_name": base["canonical"], "type": kind, "aliases": others,
        "statements": base["statements"], "minisites": len({m["stem"] for m in got["mentions"]}),
        "years": years(base),
        "description": description([m["description"] for m in got["mentions"] if m["description"]]),
        "roles": [{"role": r["role"], "n": r["n"]} for r in got["roles"]],
        "with": [{"key": r["key"], "name": ents[r["key"]][0], "type": ents[r["key"]][1], "n": r["n"]} for r in got["with"]],
        "mentions": [{**m, "forms": m["forms"] or []} for m in got["mentions"]],
        "same_name": [{"key": o["key"], "name": ents[o["key"]][0], "type": ents[o["key"]][1], "statements": o["statements"],
                       "years": years(o), "description": description(o["descriptions"])} for o in same],
    }
