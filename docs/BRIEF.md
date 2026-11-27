# What to build

One web application, run locally first, that explores and queries the thesis's knowledge
graphs, shows the source sentence of everything it shows, and serves as the evaluation's
instrument. All views live in one app with one navigation; whether and where it is deployed
is undecided, so it must run whole on one machine and not depend on any hosted service
except the model API for questions.

Written 2026-11-24 from the pipeline's `ROADMAP.md` (section 5) and the author's decisions
of that day; brought up to date on 2026-11-25 with the freeze (`ROADMAP.md`, section 8.5)
and on 2026-11-27 with the final graphs. Nothing is implemented yet. Architecture choices
below are recommendations; the requirements are not.

## Who uses it, for what

- **The author**, to evaluate the graphs (label statements, answer the competency
  questions, classify discrepancies, compare graphs) and to write chapter 6 of the report
  from it, with screenshots.
- **The supervisor and the committee**, to try examples on the graphs.
- **Possibly the public** (historians, students), if it is deployed: Spanish interface, no
  query language needed.

## Principles

- **Provenance computed, not generated.** Every statement shown links to its minisite and
  opens its sentence highlighted in the stored text (`docs/DATA.md`, "Texts and offsets"),
  with the URL on memoriachilena.gob.cl and the CC BY-SA 3.0 attribution. A model's answer
  cites statements by number; the app checks the citations and shows the cited statements,
  never a model's paraphrase as a source.
- **Roles visible.** A statement is an n-ary fact: draw it as a small node with an edge per
  participant labelled by role (`sujeto`, `objeto`, `atributo`, `en`, `por`, ...), and its
  literals on the node. This is the thesis's structure and what Neo4j's browser hides.
- **Decisions visible.** An entity shows how each mention was aligned: the name as written,
  the route, the similarity, the judge's reason.
- **Any graph.** Every graph in `data/graphs.json` works in every view (document graphs and
  triples share the schema). The final graphs (`corpus-final`, `corpus-final-triples`) and
  the evaluation's (`eval100-*`) are catalogued; a graph added later must need an import, not
  code.
- **Spanish UI**, accent-insensitive search, dates as the texts give them.

## Views

### 1. Explorer (the core; build first)

- **Graph selector**, always visible, with each graph's description and counts.
- **Search** by any name or alias of an entity (canonical name, aliases, forms on
  `MENTIONED_IN`), accent- and case-insensitive, with type shown; also search statements by
  predicate (canonical or as written) and by text of the sentence.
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
- **Filters** on every list: time range, entity type, canonical predicate, predicate as
  written, role, minisite, document part (presentation or chronology), alignment route,
  anomalies.
- **Predicate page:** label, definition, members with counts, signature with counts, inverse,
  example statements.
- **Overview:** per graph, the counts and the indicators recorded in `graphs.json`, the load
  record its Sources hold (extracted, loaded, left out; the judge, embeddings and floors;
  graphs aligned by the final aligner), and the figures in `docs/reference/figures/`.

The prototype `docs/reference/explorer-prototype/` (a static page with a snapshot embedded)
already does search, timeline with roles, sentence and minisite, date filter, neighbourhood
and versions of a fact on the whole corpus. It is a reference for behaviour, not code to
extend.

### 2. Evaluation tools

- **Labelling.** Draw a reproducible sample (seed recorded) of statements from a graph,
  stratified by minisite; or the paired design: the same N units across two or more graphs,
  every statement each graph extracted from them (from `data/runs`, including those not
  loaded), shown together. For each statement, beside its highlighted sentence: `faithful`,
  `roles`, `complete` (sí / no), `time` (sí / no / vago), and a note. Save as you go (local
  store), resume, export CSV and JSON; a summary with the share of "sí" per column and its
  Wilson 95% interval (`docs/reference/pipeline-code/audit_statements.py` computes the same).
  Without showing which graph a statement comes from while labelling, when the design is
  paired.
- **Competency questions.** A list of 20–30 questions the author writes before looking at
  the answers (stored as a file in the repo, versioned). For each question and graph: the
  query or the path through the app that answers it (saved), and the scores answerable /
  correct / complete against the text, with a note. Export for chapter 7.
- **Discrepancies.** A list of facts stated in two or more minisites whose time intervals do
  not overlap (one-time events first: birth, death, founding), each to be classified as
  "the sources disagree", "genuine ambiguity" or "pipeline limit", with a note. Export.
- **Compare graphs.** The same minisite or unit in two graphs side by side (corpus-final
  against corpus-final-triples, the document graph against the triples on the same texts;
  corpus-v3-01 against corpus-final; one extraction model against another).

### 3. Questions in natural language

- The user asks in Spanish. The server retrieves from the selected graph: entity linking by
  names and aliases (full-text index), the entities' statements and neighbourhood, time
  filters read from the question; optionally vector search over the entities' bge-m3
  embeddings (`data/snapshots/full/`), which needs one embedding call per question.
- The model (`deepseek-ai/DeepSeek-V4.1-Flash-1017` on DeepInfra, configurable) receives the
  retrieved statements numbered, in compact notation with their minisite, and must answer
  citing them by number, or say that the graph does not contain the answer.
- The app checks every citation (it exists, it was in the retrieved set), drops or flags the
  rest, and shows the answer with each cited statement as a card with its sentence. It says
  "no está en el grafo" when nothing supports an answer.
- Every question is logged: question, retrieved set, prompt, answer, citations, tokens,
  cost. A daily budget and a rate limit; the key stays on the server.
- Tests use a fake model client. No paid call without the user's go-ahead (`CLAUDE.md`).
- Evaluated on the competency questions, like the explorer.

### 4. Cypher console (read-only)

- Read transactions only (Neo4j rejects writes in them), a timeout and a row limit; results
  as a table and, when they hold nodes and relationships, as a graph with the same drawing
  of statements as the explorer.
- The 27 tested queries of `docs/reference/showcase.cypher` as examples (#15 and #25–#27
  need APOC: include the plugin or adapt them).
- One database per graph.

## Architecture (recommended, to be confirmed in the first session)

- **Neo4j 5** (Docker, `neo4j:5-community`), one container per graph, ports from 7701 up
  (never the pipeline's: 7684 to 7700). The console needs it, and it serves the
  explorer's and the questions' queries. Neo4j Community holds one user database per
  instance.
- **A Python API server** (FastAPI, or similar): queries, the source texts, labelling and
  question storage, the model client. The pipeline is Python, and the author reads Python.
- **A frontend** in TypeScript with a small component framework, and a graph library that
  can draw statements as nodes with labelled edges (Cytoscape.js is a good fit).
- **An importer** that loads a snapshot, its texts and its catalogue entry into a graph's
  database, with the indexes the app needs (full-text on names and aliases, the time
  interval, `doc_id`), and checks the offsets on import. It loads the vector-free snapshots
  (`data/snapshots/*.json.gz`). Measured on corpus-final (2026-11-27), the vectors make
  results that return whole entities or predicates, as the Neo4j interface does, 14 to 100
  times slower (0.8 to 3.3 s against 32 to 54 ms, with 12 to 17 MB of vectors per result).
  Queries that return only the properties they need take tens of milliseconds either way
  (the pipeline's `DEMO/README.md`, "Copy the graph").
- **Local store** for labels, competency answers, discrepancy classes and question logs:
  SQLite, exported to files that are committed.
- `docker compose up` starts it all; a `make`-style command imports a graph.
- Deployment options to weigh later: a small VPS with the same compose file; a static export
  of the explorer (as the prototype) with questions behind a serverless function; Aura Free
  holds one graph.

## Order of work

1. Repository skeleton, compose file, the importer, and tests on `pilot-v3-01` (213
   statements, texts in `data/input`).
2. The explorer on the 60-minisite graphs, then on the corpus graphs (corpus-final: 53,331
   statements; corpus-final-triples: 75,266): search, entity page, statement card with the
   highlighted sentence, source reader, filters, graph drawing with roles.
3. Labelling and competency questions (needed by the evaluation, which the author planned
   for 2–8 December 2026), then discrepancies and the graph comparison.
4. Questions in natural language.
5. The Cypher console.
6. Chapter 6 of the report (`informe/consultas.tex`), written from the app as built.

## Done means

- Every graph in `graphs.json` imports and opens in every view; the import checks every
  statement's offsets against its text.
- From any statement, one click shows its sentence highlighted in its stored text and the
  minisite's URL.
- Roles are visible on every statement, in cards and in drawings.
- Labels, competency answers and discrepancy classes survive a restart and export to files.
- An answer to a question cites only statements from the graph, each shown with its
  sentence; unsupported questions get "no está en el grafo".
- The console cannot write.
- Tests run offline; the whole app starts with one command on this machine.

## Open questions for the author

- Deployment: whether, where, and whether with questions (cost per question, abuse).
- Which graphs the final app offers by default (probably corpus-final and
  corpus-final-triples, with corpus-v3-01 as the first full run, and the sample's graphs for
  the models).
- The competency questions themselves.
