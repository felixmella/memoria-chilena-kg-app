# memoria-chilena-kg-app — notes for a coding session

This project builds the web application of the Memoria de Título "Desarrollo de un Knowledge
Graph sobre la Historia Chilena usando IA" (Félix Mella, FCFM, Universidad de Chile;
supervisor Claudio Gutiérrez): one app to explore and query the knowledge graphs built from
Memoria Chilena, with every statement traced to its exact sentence in a stored copy of the
source text. `docs/BRIEF.md` says what to build; `docs/PLAN.md` what was checked, what is built
(2026-11-27 to 29: the layout, view 1, the source reader, Acerca and the downloads) and what
comes next. Views 2 (the explorer) and 3 (questions in natural language) are each designed in
a dedicated session, from the author's brief, before any of it is built. This project is the
application and nothing else.

The graphs come from the pipeline, `../memoria_titulo` (on GitHub as
`felixmella/memoria-chilena-kg`), which is finished. The evaluation of the graphs (the
labelling, the competency questions, the discrepancies) is done there, with its own tools.

Read before starting a session: `docs/CONTEXT.md` (the project in one place), then
`docs/PLAN.md` (the state and the next steps), `docs/BRIEF.md` (the requirements) and
`docs/DATA.md` (the data contract). `docs/reference/`
holds copies of the pipeline's documents and code, for reading only: the process as frozen
on 2026-11-25 (git tag `process-final` there), and the documents as they stood after the
final runs on 2026-11-27 (git tag `corpus-final`), with the evaluation and its outcome.

## The pipeline repository is read-only from here

- `../memoria_titulo` is the source of truth for every graph. Never modify it, its data, its
  containers or its git state from a session of this project.
- The graphs arrive here as snapshot files (`data/snapshots/`, catalogued in
  `data/graphs.json`). They are inputs: never edit or overwrite one. A new graph from the
  pipeline is copied in and gets a catalogue entry. Every graph the pipeline built is here
  since 2026-11-27, the final ones included: `corpus-final` and `corpus-final-triples`, and
  the three graphs of the evaluation sample eval-100. The pipeline plans no further graph.
- Do not connect to the pipeline's Neo4j ports: 7684 to 7700 (its local source of truth on
  7687, its test database on 7688, and the containers of its builds). This project's
  databases use their own containers and ports: Bolt 7701 (corpus-final), 7702
  (corpus-final-triples), 7709 (the pilot); their HTTP on 7711, 7712, 7719 (`config/app.json`).
  The app: 8080 in compose, 8000 for the development server, 5173 for Vite.

## Never spend tokens unasked

The project is budget-constrained. No paid model call (DeepInfra: chat, embeddings) without
the user's explicit go-ahead for that use. Development and tests run offline, with a fake
model client. Models are open-weight only, served by DeepInfra (`DEEPINFRA_API_KEY`) through
the OpenAI-compatible HTTP protocol; OpenAI itself is not used, and its models and
`OPENAI_*` variables must not appear. `deepseek-ai/DeepSeek-V4.1-Flash-1017` (USD 0.098
per million uncached input tokens, 0.0029 cached, 0.294 output) judges the alignment of every
graph, extracted every graph before the evaluation, and is the model of this application's
brief. The final graphs and the evaluation's were extracted by `zai-org/GLM-5.3-Flash`,
chosen in the evaluation. The embeddings are `BAAI/bge-m3` (1024 dimensions). Keys live in a
gitignored `.env`; `.env.example` lists the names.

## Conventions

- The user interface is in Spanish (its readers are Chilean historians and the thesis
  committee); code, comments, commits and these documents are in English.
- The look is plain and institutional, after the Universidad de Chile's sites
  (`web/src/styles.css`, `docs/PLAN.md`): white pages, one blue accent, Roboto, a serif only
  for the stored texts. No cards, badges, uppercase labels or warm beige; the author found the
  first, more ornate version wrong for the project. Pages are simple and welcoming: the home
  page fits one screen, and explanations are shown only to whoever asks (Acerca, a
  "¿…?" disclosure). Terms follow the report: "Grafo de la Historia Chilena", "grafo final",
  "grafo de tripletas", afirmación, minisitio, unidad, procedencia.
- Every statement shown carries its source: minisite, URL, the sentence highlighted in the
  stored text, and the CC BY-SA 3.0 attribution to Memoria Chilena / Biblioteca Nacional de
  Chile. The graph and the texts are shared under the same licence.
- Provenance is computed, never generated: a statement's excerpt is a lookup by its offsets
  (`docs/DATA.md`), and an answer to a question cites statements by number and is checked.
- The app never writes to a graph: whatever runs Cypher, Neo4j's own interface included,
  runs read-only, with a timeout.
- Commit or push only when the user asks; one small reviewed change per commit. The branch is
  `main`, pushed to `origin` (https://github.com/felixmella/memoria-chilena-kg-app, private
  for now).
- Verify offline first: tests on the pilot snapshot (`data/snapshots/pilot-v3-01.json.gz`,
  213 statements) and the 60-minisite graphs before the corpus graphs (53,331 statements in
  corpus-final, 75,266 in its triples).

## Running it (README.md has the commands)

- `python -m kgapp.importer <graph>` is the only thing that writes to a database: it starts the
  graph's container writable, loads the snapshot, and restarts it read-only. Everything else
  connects to read-only databases.
- The Cypher view presets the connection and captions of the Browser bundled with
  `neo4j:5.26.30-community`, through its storage keys (`web/src/pages/Cypher.tsx`). The image
  is pinned for that reason: a new version needs those checked again.
- Tests: `pytest` runs everything; `pytest -m "not integration"` only what needs nothing
  running. The integration tests probe each graph's database that is up (writes,
  administration commands, LOAD CSV, APOC: all refused) and, in `tests/test_ui.py`, the app
  at :8080 (`KG_APP_URL`) in Edge: every page, and a write through Neo4j's Browser refused by
  the database. Rebuild the app's image (`docker compose build app`) before running them on a
  changed frontend.
- On Windows, `uvicorn --reload` can hang on reload while the Browser proxy holds a streaming
  connection; restart the server instead. Screenshots for checks: Playwright with the
  installed Edge (`channel="msedge"`), no browser download needed.

## The report (`informe/`), for context

- `informe/` holds the thesis report (LaTeX, Spanish) as it stood on 2026-11-27. It is here
  so that a session knows what the final submission is and where the application fits in it.
  It is not part of this repository (gitignored), and it is not this project's work: edit it
  only when asked. The author allows correcting what earlier sessions wrote there where it
  disagrees with the graphs or the app: on 2026-11-29, one sentence in `extraccion.tex` (in
  the final graph the posts of the 1918 and 1924 examples are entities, not literals).
- Chapter 6 (`consultas.tex`, a stub) is to describe this application. From the introduction
  to the conclusion the report may not pass 60 pages; it is at 55, which leaves chapter 6
  about five.
- Compile from `informe/` with `latexmk -pdf main.tex` (MiKTeX is installed). `\pendiente{...}`
  (red in the PDF) marks what is still missing; the final version leaves none.
