# memoria-chilena-kg-app — notes for a coding session

This project builds the web application of the Memoria de Título "Desarrollo de un Knowledge
Graph sobre la Historia Chilena usando IA" (Félix Mella, FCFM, Universidad de Chile;
supervisor Claudio Gutiérrez): one app to explore and query the knowledge graphs built from
Memoria Chilena, with every statement traced to its exact sentence in a stored copy of the
source text. `docs/BRIEF.md` says what to build; `docs/PLAN.md` what was checked, what is built
(2026-11-27 to 29: the layout, view 1, view 2, the source reader, Acerca and the downloads)
and what comes next. Views 2 (the explorer) and 3 (questions in natural language) are each
designed in a dedicated session, from the author's brief, before any of it is built. View 2
was designed and built on 2026-11-29: `docs/EXPLORER.md` is its design, the author's decisions
on it and how it is built (`kgapp/explorer.py`, `web/src/explorer/`, `web/src/pages/Explore.tsx`);
`docs/explorer/` holds its screenshots (`shoot.py` takes them from the running app) and the
prototype the design was worked out on (the design as first proposed; the app imports none of
it). View 3 was designed on 2026-11-29 and built on 2026-11-30: `docs/QUESTIONS.md` is its
design, what was measured (a prototype, a comparison of open models, the built view), the
author's decisions and how it is built (`kgapp/ask.py`, `kgapp/llm.py`, `kgapp/asklog.py`,
`web/src/pages/Ask.tsx`, `web/src/ask/`); `docs/questions/` holds its development questions,
the runs, the screenshots (`shoot.py`) and the design session's prototype (the app imports none
of it). This project is the application and nothing else.

The graphs come from the pipeline, `../memoria_titulo` (on GitHub as
`felixmella/memoria-chilena-kg`), which is finished. The evaluation of the graphs (the
labelling, the competency questions, the discrepancies) is done there, with its own tools.

Read before starting a session: `docs/CONTEXT.md` (the project in one place), then
`docs/PLAN.md` (the state and the next steps), `docs/BRIEF.md` (the requirements) and
`docs/DATA.md` (the data contract); to work on view 2, `docs/EXPLORER.md`. `docs/reference/`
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
model client (`kgapp.llm.Fake`); the browser tests open only the answers kept in
`config/ask_examples/`. What does call a model, and so needs that go-ahead: asking a question in
the running app when `.env` has a key (the compose file gives it to the app), `python -m
kgapp.ask`, and the scripts of `docs/questions/` (`pass.py`, `models/compare.py`, the
prototype). Models are open-weight only, served by DeepInfra (`DEEPINFRA_API_KEY`) through
the OpenAI-compatible HTTP protocol; OpenAI itself is not used, and its models and
`OPENAI_*` variables must not appear. `deepseek-ai/DeepSeek-V4.1-Flash-1017` (USD 0.098
per million uncached input tokens, 0.0029 cached, 0.294 output) judges the alignment of every
graph, extracted every graph before the evaluation, and in this application reads a question
and plans its queries. The final graphs and the evaluation's were extracted by
`zai-org/GLM-5.3-Flash`, chosen in the evaluation; here it writes the answer. Both were chosen
for these steps by a comparison of open models (`docs/QUESTIONS.md`); the models and their
parameters are `config/app.json`, section `ask`. The embeddings are `BAAI/bge-m3` (1024 dimensions). Keys live in a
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
- In the explorer nothing shown is cut without a way to read it whole (the author's rule,
  2026-11-29): a statement's text flows over lines, roles and names are whole while the pane
  has room, and what is cut shows on pointing at it. A period includes generously and orders
  from the specific to the wide (`docs/EXPLORER.md`, "Time").
- The app never writes to a graph: whatever runs Cypher, Neo4j's own interface included,
  runs read-only, with a timeout. The one thing the app writes is the log of the questions
  (`var/ask.sqlite`, a volume in compose).
- A model never writes a query and never answers from memory: it fills the explorer's filters
  with what the graph offered, and the writer reads numbered statements and nothing else. What
  a model returns is reduced to what it may hold before it is used (`kgapp/ask.py`).
- Commit or push only when the user asks; one small reviewed change per commit. The branch is
  `main`, pushed to `origin` (https://github.com/felixmella/memoria-chilena-kg-app, private
  for now).
- Verify offline first: tests on the pilot snapshot (`data/snapshots/pilot-v3-01.json.gz`,
  213 statements) and the 60-minisite graphs before the corpus graphs (53,331 statements in
  corpus-final, 75,266 in its triples).

## Running it (README.md has the commands)

- The questions need `DEEPINFRA_API_KEY` in `.env`; without it the view shows the kept answers.
  `python -m kgapp.ask "…"` asks from the command line (`--example` keeps the answer in
  `config/ask_examples/`, which the server reads at start-up); `python -m kgapp.asklog` lists
  what was asked, `--export FILE` writes it out.
- `python -m kgapp.importer <graph>` is the only thing that writes to a database: it starts the
  graph's container writable, loads the snapshot, and restarts it read-only. Everything else
  connects to read-only databases.
- The Cypher view presets the connection and captions of the Browser bundled with
  `neo4j:5.26.30-community`, through its storage keys (`web/src/pages/Cypher.tsx`). The image
  is pinned for that reason: a new version needs those checked again.
- Tests: `pytest` runs everything; `pytest -m "not integration"` only what needs nothing
  running. The integration tests probe each graph's database that is up (writes,
  administration commands, LOAD CSV, APOC: all refused) and, in `tests/test_ui.py`, the app
  at :8080 (`KG_APP_URL`) in Edge: every page, the explorer from a search to a sentence in the
  reader, and a write through Neo4j's Browser refused by the database. Rebuild the app's image
  and restart only the app (`docker compose build app`, `docker compose up -d --no-deps app`)
  before running them on a changed frontend or server. `tests/test_explorer_db.py` compares
  the explorer's answers on the pilot's database with a reference in plain Python: a change
  to the explorer's rules changes both.
- The explorer keeps its answers (a graph never changes after its import): restart the server
  after importing a graph again. Its `WHERE` is one fixed text, and what a visitor types
  reaches the database only as parameters; keep it so.
- On Windows, `uvicorn --reload` can hang on reload while the Browser proxy holds a streaming
  connection; restart the server instead. Screenshots for checks: Playwright with the
  installed Edge (`channel="msedge"`), no browser download needed.

## The report (`informe/`), for context

- `informe/` holds the thesis report (LaTeX, Spanish): the working copy, kept under no version
  control (it is gitignored here, and the pipeline's roadmap points to this folder). It is
  here so that a session knows what the final submission is and where the application fits in
  it. It is not this project's work: edit it only when asked, and keep the previous files
  when you do (`informe/respaldo-2026-11-29/` holds those of that day's edit). The author
  allows correcting what earlier sessions wrote there where it disagrees with the graphs or
  the app.
- Chapter 6 (`consultas.tex`) presents this application, and annex E (`anexoE.tex`) describes
  it in detail: both drafted on 2026-11-29, at the author's request, from the app as built.
  The chapter was held to four pages on purpose, with the detail in the annex. On 2026-11-30,
  at the author's request, its section on the questions in natural language was written from
  view 3 as built, briefly (the chapter is five pages now), with one figure, `app-pregunta.png`,
  taken by `docs/questions/shoot.py 01-un-hecho-con-roles --scale 2 --width 1500 --height
  560`; the introduction's draft note and the conclusion's future work were brought in line,
  and the files touched are backed up in `informe/respaldo-2026-11-30/`. Later, at the
  author's request, annex E got its section on the questions (the steps, the page, the choice
  of models, what was measured, the limits), with two figures, `app-pregunta-como.png` and
  `app-pregunta-tripletas.png` (`docs/questions/shoot.py 07-dos-pasos-y-como-se-respondio
  02-el-mismo-en-tripletas --scale 2 --width 1500 --height 800`); its architecture, tests
  (191) and reproduction were brought up to date, and chapter 6 refers to it. Those files
  before the edit are in `informe/respaldo-2026-11-30b/`. The app's public address is still
  `\pendiente`. On
  2026-11-29
  also: a sentence on the app in the abstract, the introduction and the conclusion, and in
  the evaluation chapter the labelling no longer said to happen in the app (it is done with
  sheets in the pipeline's repository). Its figures are `informe/imagenes/app-*.png`, taken
  from the running app by `docs/explorer/shoot.py --set informe --out informe/imagenes
  --scale 2`.
- From the introduction to the conclusion the report may not pass 60 pages. The conclusion
  ends on page 57 (checked on 2026-11-30; earlier notes said 59), and the bibliography takes
  58 to 60. That leaves three pages for the evaluation's pending results if the bibliography
  is outside the limit, as the rule reads; whether it is, is worth confirming. Read the last
  page of the conclusion off the PDF, by the number printed at its foot (the PDF's own page
  index is offset by the front matter): the table of contents lists the bibliography by its
  last page.
- Compile from `informe/` with `latexmk -pdf main.tex` (MiKTeX is installed; `pdftoppm` and
  `pdftotext` are there to look at pages). `\pendiente{...}` (red in the PDF) marks what is
  still missing; the final version leaves none.
