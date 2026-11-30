# What to build

One web application, run locally first, that explores and queries the thesis's knowledge
graphs and shows the source sentence of everything it shows. All views live in one app with
one navigation; whether and where it is deployed is undecided, so it must run whole on one
machine and not depend on any hosted service except the model API for questions.

Written 2026-11-24 from the pipeline's `ROADMAP.md` (section 5) and the author's decisions
of that day; brought up to date on 2026-11-25 with the freeze and on 2026-11-27 with the
final graphs. On 2026-11-27 it was also narrowed to the application alone, with the author's
three views: the evaluation's labelling, competency questions and discrepancies are done in
the pipeline's repository, not here. Architecture choices below were recommendations; the
requirements are not. What was built from 2026-11-27, how it settled the architecture and
the open questions, and the author's decisions since (names, graphs offered, look, a design
session for each of views 2 and 3 before it is built) are in `docs/PLAN.md`.

## Who uses it, for what

- **The author**, to explore the graphs and to write chapter 6 of the report from the app,
  with screenshots.
- **The supervisor and the committee**, to try examples on the graphs.
- **Possibly the public** (historians, students), if it is deployed: Spanish interface, no
  query language needed outside the first view.

## Principles

- **Provenance computed, not generated.** Every statement shown links to its minisite and
  opens its sentence highlighted in the stored text (`docs/DATA.md`, "Texts and offsets"),
  with the URL on memoriachilena.gob.cl and the CC BY-SA 3.0 attribution. A model's answer
  cites statements by number; the app checks the citations and shows the cited statements,
  never a model's paraphrase as a source.
- **Roles visible.** A statement is an n-ary fact: draw it as a small node with an edge per
  participant labelled by role (`sujeto`, `objeto`, `atributo`, `en`, `por`, ...), and its
  literals on the node. This is the thesis's structure, and Neo4j's interface hides it unless
  its captions are set by hand.
- **Decisions visible.** An entity shows how each mention was aligned: the name as written,
  the route, the similarity, the judge's reason.
- **Any graph.** Every graph in `data/graphs.json` works in every view (document graphs and
  triples share the schema). The final graphs (`corpus-final`, `corpus-final-triples`) and
  the evaluation's (`eval100-*`) are catalogued; a graph added later must need an import, not
  code. The app offers the two corpus graphs for now (the author's decision, 2026-11-28); any
  other is an entry in `config/app.json`, a service in the compose file and an import.
- **Read-only.** Nothing in the app writes to a graph.
- **Spanish UI**, accent-insensitive search, dates as the texts give them.

## Views

### 1. Neo4j's own interface, integrated

- The selected graph's database opened in Neo4j's own interface, inside the app's
  navigation, for whoever writes Cypher.
- It cannot write: the database it connects to is read-only, with a timeout.
- Captions that show the structure, set by default if the interface allows it: `Entity` by
  `canonical_name`, `Statement` by `predicate`, `Predicate` by `label`, `Source` by `title`,
  `ARG` by `role`. With `ARG` captioned by role, a statement reads as its sentence's
  structure.
- The 27 tested queries of `docs/reference/showcase.cypher` as examples. #15 and #25–#27
  need APOC: include the plugin or adapt them.
- One database per graph.

### 2. Explorer: preset filters and a better display of results

The view for anyone who does not write Cypher. Designed and built on 2026-11-29 from the
author's brief of that day (`docs/EXPLORER.md`): that document says how the view answers the
list below (the entity page became a card beside the drawing, the statement card its detail,
the comparison the same query on the other graph), and what it leaves for later. Of the list,
not built: the filters by predicate as written, alignment route and anomalies; the predicate
page; the reader marking every unit with its statements; the two graphs side by side on one
screen; the overview.

- **Graph selector**, always visible, with each graph's description and counts.
- **Search** by any name or alias of an entity (canonical name, aliases, forms on
  `MENTIONED_IN`), accent- and case-insensitive, with type shown; also search statements by
  predicate (canonical or as written) and by text of the sentence.
- **Filters**, preset and combinable on every list: time range, entity type, canonical
  predicate, predicate as written, role, minisite, document part (presentation or
  chronology), alignment route, anomalies.
- **Entity page:**
  - names, type, aliases. Its display name is the name its mentions use most
    (`MENTIONED_IN.name`): `canonical_name` is the first entry's name, which can be a short
    form. Entities that share a name are shown with what tells them apart: type, the years
    of their statements, a description;
  - every minisite that mentions it, with the entry as declared (name, forms, description,
    `known_as`) and the alignment decision (route, score, candidate, judge's reason, via);
  - its statements on a timeline, each with the role the entity plays in it;
  - its neighbourhood (entities it shares statements with, by predicate), drawn as a graph
    with statements as nodes;
  - versions of one fact: statements with the same canonical predicate and the same
    participants from different sentences, side by side, with discrepancies flagged by
    non-overlapping time intervals.
- **Statement card:** the compact notation, each argument with its role (entity linked,
  literal quoted), the time (value, kind, interval, explicit or inferred), the predicate as
  written, normalized and canonical (label, definition, members), confidence and notes,
  anomalies, the extraction model and trace id; the sentence highlighted in its text, one
  click away.
- **Source reader:** a minisite's presentation and chronology as stored, every unit with its
  statements marked (and the units with none visible as such, from `data/runs`), inventory
  mentions underlined, the editors' links shown; the epigraph and site notes from the
  manifest.
- **Predicate page:** label, definition, members with counts, signature with counts, inverse,
  example statements.
- **Compare graphs:** the same minisite or unit in two graphs side by side (corpus-final
  against corpus-final-triples shows what the triple cannot hold; corpus-v3-01 against
  corpus-final, what the revision changed).
- **Overview:** per graph, the counts and the indicators recorded in `graphs.json`, the load
  record its Sources hold (extracted, loaded, left out; the judge, embeddings and floors;
  graphs aligned by the final aligner), and the figures in `docs/reference/figures/`.

The prototype `docs/reference/explorer-prototype/` (a static page with a snapshot embedded)
already does search, timeline with roles, sentence and minisite, date filter, neighbourhood
and versions of a fact on the whole corpus. It is a reference for behaviour, not code to
extend.

### 3. Questions in natural language

Designed on 2026-11-29 and built on 2026-11-30 (`docs/QUESTIONS.md`): that document says how the
view answers the outline below, which was written before it. What changed: the model does more
than name what the question refers to (a second call writes the question as queries of the
explorer, from the roles and predicates the graph shows it); a description is resolved by the
graph, not by the model («el autor de *Martín Rivas*» is a first query); one model reads and
plans and another writes, both chosen by a comparison; there is no daily budget, only limits
per visitor (the author's decision: a demonstration key carries its own limit).

- The user asks in Spanish. The model first turns the question into the names and terms it
  refers to («el autor de *Martín Rivas*» → Alberto Blest Gana). The server then retrieves
  from the selected graph: entity linking by names and aliases (a full-text index,
  accent-insensitive and tolerant of typos), the entities' statements and neighbourhood, time
  filters read from the question.
- No vectors at first: the app loads the vector-free snapshots. Vector search over the
  entities' bge-m3 embeddings (from the full snapshots, loaded apart from Neo4j) only if
  names get missed; it needs one embedding call per question.
- The model (`deepseek-ai/DeepSeek-V4.1-Flash-1017` on DeepInfra, configurable) receives the
  retrieved statements numbered, in compact notation with their minisite, and must answer
  citing them by number, or say that the graph does not contain the answer.
- The app checks every citation (it exists, it was in the retrieved set), drops or flags the
  rest, and shows the answer with each cited statement as a card with its sentence. It says
  "no está en el grafo" when nothing supports an answer.
- Every question is logged: question, retrieved set, prompt, answer, citations, tokens,
  cost. A daily budget and a rate limit; the key stays on the server.
- Tests use a fake model client. No paid call without the user's go-ahead (`CLAUDE.md`).

## Architecture (recommended on 2026-11-24; confirmed as built, `docs/PLAN.md`)

- **Neo4j 5** (Docker, `neo4j:5.26.30-community`, pinned for view 1), one container per graph, ports from 7701 up
  (never the pipeline's: 7684 to 7700). The first view is its interface, and it serves the
  explorer's and the questions' queries. Neo4j Community holds one user database per
  instance.
- **A Python API server** (FastAPI, or similar): queries, the source texts, the question log,
  the model client. The pipeline is Python, and the author reads Python.
- **A frontend** in TypeScript with a small component framework, and a graph library that
  can draw statements as nodes with labelled edges (Cytoscape.js is a good fit).
- **An importer** that loads a snapshot, its texts and its catalogue entry into a graph's
  database, with the indexes the app needs (full-text on names and aliases, the time
  interval, `doc_id`), and checks the offsets on import. It loads the vector-free snapshots
  (`data/snapshots/*.json.gz`). Measured on corpus-final (2026-11-27), the vectors make
  results that return whole entities or predicates, as the Neo4j interface does, 14 to 100
  times slower (0.8 to 3.3 s against 32 to 54 ms, with 11 to 16 MB of vectors per result).
  Queries that return only the properties they need take tens of milliseconds either way
  (the pipeline's `DEMO/README.md`, "Copy the graph").
- **The question log** in SQLite, exportable to files.
- `docker compose up` starts it all; a `make`-style command imports a graph.
- Deployment options to weigh later: a small VPS with the same compose file; a static export
  of the explorer (as the prototype) with questions behind a serverless function; Aura Free
  holds one graph.

## Order of work

1. Repository skeleton, compose file, the importer, and tests on `pilot-v3-01` (213
   statements, texts in `data/input`). Done.
2. Neo4j's interface, integrated and read-only, on the imported graphs. Done.
3. The explorer, designed first in its own session from the author's brief, on the corpus
   graphs (corpus-final: 53,331 statements; corpus-final-triples: 75,266): search, filters,
   the entity's card, the statement's detail with the highlighted sentence, the graph drawing
   with roles, the comparison. Done (2026-11-29, `docs/EXPLORER.md`).
4. Questions in natural language, likewise designed first in its own session. Done
   (2026-11-30, `docs/QUESTIONS.md`).
5. Chapter 6 of the report (`informe/consultas.tex`), written from the app as built. Drafted
   on 2026-11-29 at the author's request, with annex E for the detail; its section on the
   questions was added on 2026-11-30, from view 3 as built, and annex E's part on them the
   same day.

## Done means

- Every graph in `graphs.json` imports and opens in every view; the import checks every
  statement's offsets against its text.
- From any statement, one click shows its sentence highlighted in its stored text and the
  minisite's URL.
- Roles are visible on every statement, in cards and in drawings.
- An answer to a question cites only statements from the graph, each shown with its
  sentence; unsupported questions get "no está en el grafo".
- Nothing in the app can write to a graph, Neo4j's interface included.
- Tests run offline; the whole app starts with one command on this machine.

## Questions for the author, and their answers

- How Neo4j's interface is integrated: framed in the app's page, same origin (built).
- Which graphs the app offers: the two corpus graphs, "grafo final" and "grafo de tripletas"
  (2026-11-28).
- Deployment: whether and where is still open; the Cypher view stays openly accessible
  unless deployment shows it cannot be; if the questions are public, they run on a key limited
  to a small amount, and the app only keeps a visitor from spending it (2026-11-30).
