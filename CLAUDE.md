# memoria-kg-app — notes for a coding session

This repository is the web application of the Memoria de Título "Desarrollo de un Knowledge
Graph sobre la Historia Chilena usando IA" (Félix Mella, FCFM, Universidad de Chile;
supervisor Claudio Gutiérrez): one app to explore and query the knowledge graphs built from
Memoria Chilena, with every statement traced to its exact sentence in a stored copy of the
source text. The application is finished, and the version the thesis report describes is
tagged `app-final`. This project is the application and nothing else.

Read first:
- `README.md`: the overview for outside readers, and how to run the app on Windows, macOS or
  Linux;
- `docs/README.md`: the index of the record, what each document holds and when it was written;
- `docs/CONTEXT.md` (the project in one place), `docs/PLAN.md` (what was checked, built and
  decided, and what remains) and `docs/DATA.md` (the data contract);
- to work on a view, `docs/EXPLORER.md` (view 2) or `docs/QUESTIONS.md` (view 3).

## Where things stand

- **Built**: Inicio, view 1 (Cypher: Neo4j's Browser framed in the app, read-only, reduced to
  the editor, the database overview and the history, with 29 example queries), view 2 (the
  explorer), view 3 (questions in natural language), the source reader (Fuentes), Acerca and
  the downloads. `docs/EXPLORER.md` and `docs/QUESTIONS.md` are the designs of views 2 and 3,
  the author's decisions on them and how they are built (`kgapp/explorer.py`,
  `web/src/explorer/`, `web/src/pages/Explore.tsx`; `kgapp/ask.py`, `kgapp/llm.py`,
  `kgapp/asklog.py`, `web/src/pages/Ask.tsx`, `web/src/ask/`). `docs/explorer/` and
  `docs/questions/` hold their screenshots (`shoot.py` takes them from the running app), the
  runs and the design sessions' prototypes (the app imports none of them).
- **Tested**: 234 tests, 107 of them offline; the app's image builds and runs as arm64 for
  Apple Silicon; each graph's Neo4j uses about 1.1 GB of memory.
- **For a public deployment** (`docs/PLAN.md`): HTTPS in front of the app,
  `FORWARDED_ALLOW_IPS` for that proxy, and a key for the questions with a small spending
  limit. A key the provider refuses (401, 402, 403) pauses the questions for ten minutes with a
  notice, not an error (`ask.PAUSED`, `main.PAUSE`); to see it without spending, point
  `LLM_BASE_URL` at a local stand-in that answers 402.
- **Licences**: the code is MIT (`LICENSE`); the data is CC BY-SA 3.0, as its source
  (`data/LICENSE.md`, which also covers the example answers, the recorded runs and the
  screenshots).
- **The repository is for outside readers**: the README and `docs/` are written for them,
  these notes for a coding session. A change brings the README and the documents it touches up
  to date, and the record's dates name the day something happened.

The graphs come from the pipeline, [memoria-kg](https://github.com/felixmella/memoria-kg),
which is finished. `docs/reference/` holds copies of the pipeline's documents and code, for
reading only: the process as frozen on 2026-11-25 (git tag `process-final` there), and the
documents as they stood after the final runs on 2026-11-27 (git tag `corpus-final`).

## The pipeline's graphs are inputs

- The pipeline's repository is the source of truth for every graph: a session of this project
  never modifies it, its data or its databases.
- The graphs arrive here as snapshot files (`data/snapshots/`, catalogued in
  `data/graphs.json`). They are inputs: never edit or overwrite one. A new graph from the
  pipeline is copied in and gets a catalogue entry. The final graphs (`corpus-final` and
  `corpus-final-triples`), the three graphs of the evaluation sample eval-100, the validation
  graphs, the first full run and the pilot are here. The pipeline plans no further graph.
- This project's databases use their own containers and ports: Bolt 7701 (corpus-final), 7702
  (corpus-final-triples), 7709 (the pilot); their HTTP on 7711, 7712, 7719 (`config/app.json`).
  The pipeline's own databases use 7684 to 7700: never connect to them. The app: 8080 in
  compose, 8000 for the development server, 5173 for Vite.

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
parameters are `config/app.json`, section `ask`. The embeddings are `BAAI/bge-m3` (1024
dimensions). Keys live in a gitignored `.env`; `.env.example` lists the names.

## Conventions

- The user interface is in Spanish (its readers are Chilean historians and the thesis
  committee); code, comments, commits and these documents are in English.
- The look is plain and institutional, after the Universidad de Chile's sites
  (`web/src/styles.css`, `docs/PLAN.md`): white pages, one blue accent, Roboto, a serif only
  for the stored texts. No cards, badges, uppercase labels or warm beige. Pages are simple and
  welcoming: the home page fits one screen, and explanations are shown only to whoever asks
  (Acerca, a "¿…?" disclosure, what each graph is behind an ⓘ beside the graph's choice, the
  start pages' examples behind "Ver ejemplos"). Terms follow the report: "Grafo de la Historia
  Chilena", "grafo final", "grafo de tripletas", afirmación, minisitio, unidad, procedencia.
- Every statement shown carries its source: minisite, URL, the sentence highlighted in the
  stored text, and the CC BY-SA 3.0 attribution to Memoria Chilena / Biblioteca Nacional de
  Chile. The graph and the texts are shared under the same licence.
- Provenance is computed, never generated: a statement's excerpt is a lookup by its offsets
  (`docs/DATA.md`), and an answer to a question cites statements by number and is checked.
  The offsets index the stored texts exactly, so `.gitattributes` keeps git from converting
  their line ends.
- In the explorer nothing shown is cut without a way to read it whole: a statement's text
  flows over lines, roles and names are whole while the pane has room, and what is cut shows
  on pointing at it. A period includes generously and orders from the specific to the wide
  (`docs/EXPLORER.md`, "Time").
- The app never writes to a graph: whatever runs Cypher, Neo4j's own interface included,
  runs read-only. The databases' own time is 10 s; a Bolt client may name another, longer or
  none, so the app's queries name theirs (`kgapp/db.py`), the importer names its own, and
  visitors never get Bolt: the console drops the time a request names. Keep every Neo4j port
  bound to 127.0.0.1 (`tests/test_console.py` checks it): the console's rules hold only if it
  is the one way in. The one thing the app writes is the log of the questions
  (`var/ask.sqlite`, a volume in compose).
- A model never writes a query and never answers from memory: it fills the explorer's filters
  with what the graph offered, and the writer reads numbered statements and nothing else. What
  a model returns is reduced to what it may hold before it is used (`kgapp/ask.py`).
- Commit or push only when the user asks; one small reviewed change per commit. The branch is
  `main`, pushed to `origin` (https://github.com/felixmella/memoria-kg-app).
- Verify offline first: tests on the pilot snapshot (`data/snapshots/pilot-v3-01.json.gz`,
  213 statements) and the 60-minisite graphs before the corpus graphs (53,331 statements in
  corpus-final, 75,266 in its triples).

## Running it (README.md has the commands)

- The questions need `DEEPINFRA_API_KEY` in `.env`; without it the view shows the kept answers.
  `python -m kgapp.ask "…"` asks from the command line (`--example` keeps the answer in
  `config/ask_examples/`, which the server reads at start-up); `python -m kgapp.asklog` lists
  what was asked, `--export FILE` writes it out. `ask_prompts.VERSION` is part of the key under
  which an answer is kept: changing it makes a question asked before call a model again.
- `python -m kgapp.importer <graph>` is the only thing that writes to a database: it starts the
  graph's container writable, loads the snapshot, and restarts it read-only. Everything else
  connects to read-only databases.
- Docker: the containers are `kgapp-app`, `kgapp-neo4j-corpus-final`,
  `kgapp-neo4j-corpus-final-triples` and `kgapp-neo4j-pilot` (the pilot with `--profile dev`);
  the imported graphs live in their volumes, and the log of the questions in `kgapp_app-var`.
  `data/snapshots/full/` (the snapshots with vectors) and `data/runs/` (the extraction outputs
  behind the graphs) are gitignored copies from the pipeline; the app does not need them.
- The Cypher view presets the connection and captions of the Browser bundled with
  `neo4j:5.26.30-community`, through its storage keys (`web/src/pages/Cypher.tsx`), and the
  proxy serves it reduced (`kgapp/browser_proxy.py`: two of its build switches off in its entry
  script, its connection bar and four side panels hidden by a style in its page; the bar's own
  switch would stop it reconnecting by itself). The image is pinned for that reason: a new
  version needs those checked again, and so do the console's facts about it: its Query API
  applies a transaction's `maxExecutionTime` in seconds when it begins (the Browser sends
  milliseconds), and the system database statements the Browser makes (`console.SYSTEM_READS`).
  The browser tests know the Browser has connected by its database overview's node count, not
  by the hidden bar; they take a console's 4xx as Neo4j's answer to a query, not a failure.
- The health check of the Neo4j containers (docker-compose.yml) kills the JVM when a query has
  run for 20 s, and stands down while a container is writable (the importer). Anything of the
  app's own that runs longer than 20 s on a database would restart it: the longest, the
  explorer's names at start-up, takes under a second.
- Tests: `pytest` runs everything; `pytest -m "not integration"` only what needs nothing
  running. The integration tests probe each graph's database that is up (writes,
  administration commands, LOAD CSV, APOC: all refused; on the pilot only, a loop that nothing
  stops, which restarts it), the console through the app (`tests/test_console.py`, about 40 s
  of queries that run out their time) and, in `tests/test_ui.py`, the app at :8080
  (`KG_APP_URL`; on Windows use `http://127.0.0.1:8080`, since `localhost` waits on IPv6 first)
  in Edge: every page, the explorer from a search to a sentence in the reader, the questions on
  the kept answers, and a write through Neo4j's Browser refused. Rebuild the app's image and
  restart only the app (`docker compose build app`, `docker compose up -d --no-deps app`) before
  running them on a changed frontend or server. `tests/test_explorer_db.py` compares the
  explorer's answers on the pilot's database with a reference in plain Python: a change to the
  explorer's rules changes both.
- The explorer keeps its answers (a graph never changes after its import): restart the server
  after importing a graph again. Its `WHERE` is one fixed text, and what a visitor types
  reaches the database only as parameters; keep it so.
- On Windows, `uvicorn --reload` can hang on reload while the Browser proxy holds a streaming
  connection; restart the server instead. Screenshots for checks: Playwright with the
  installed Edge (`channel="msedge"`), no browser download needed. In Git Bash, prefix a
  `docker exec` that names a path inside a container with `MSYS_NO_PATHCONV=1`.
- The report's figures of the application are taken from the running app by
  `docs/explorer/shoot.py` and `docs/questions/shoot.py` (their docstrings give the commands).
