# memoria-chilena-kg-app

The application for exploring and querying the knowledge graphs of the Memoria de Título
"Desarrollo de un Knowledge Graph sobre la Historia Chilena usando IA" (FCFM, Universidad de
Chile).

The graphs are built from Memoria Chilena by the pipeline in
[memoria-chilena-kg](https://github.com/felixmella/memoria-chilena-kg), which is finished. This
repository receives its graph snapshots as files (`data/snapshots/`, catalogued in
`data/graphs.json`) and never changes them; `docs/DATA.md` describes their format.

Built so far: the app's layout (Spanish), Neo4j's own interface framed and read-only with
example queries (view 1), the explorer (view 2: preset filters, and the statements they select
drawn as a chronology that is a graph, each with its sentence; `docs/EXPLORER.md`), the reader
of the stored source texts, the explanations (Acerca) and the data for download. And the
questions in natural language (view 3): a question in Spanish, answered only from the graph's
statements, each citation a click from its sentence (`docs/QUESTIONS.md`).

## Run it

Needs Docker, Python 3.13 and Node 24.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt     # .venv/bin/python elsewhere
.venv/Scripts/python -m kgapp.importer --all     # load both corpus graphs (~1 min each)
docker compose up -d                             # the app: http://localhost:8080
```

The importer loads each graph's snapshot into its own Neo4j container, checks every
statement's offsets against the stored text, and leaves the container serving it read-only.
The imported data stays in Docker volumes: later, `docker compose up -d` is enough.

The questions call open-weight models on DeepInfra: copy `.env.example` to `.env` and put the
key there (the compose file gives it to the app). Without a key the view still shows the
example answers kept in `config/ask_examples/`. A question costs about USD 0.0003.

## Develop

```bash
python -m kgapp.importer pilot-v3-01            # the 4-minisite pilot, for tests
KG_DEV=1 .venv/Scripts/python -m uvicorn kgapp.main:app --port 8000   # API, Browser proxy
cd web && npm install && npm run dev            # the frontend: http://localhost:5173
.venv/Scripts/python -m pytest                  # read-only checks need the pilot's container;
                                                 # browser checks, the app at :8080 (KG_APP_URL)
```

| Path | What it holds |
|---|---|
| `kgapp/` | the app server (FastAPI), the importer, the example queries (`queries/ejemplos.cypher`), the explorer's queries (`explorer.py`), the questions (`ask.py`, the model client `llm.py`, the log `asklog.py`), the downloads |
| `web/` | the frontend (React, TypeScript, Vite); `src/explorer/` is the explorer's layout and drawing, `src/ask/` the answer to a question |
| `config/app.json` | which graphs are served, on which ports, under which names; which model does each step of a question, and the limits on asking |
| `config/ask_examples/` | the example answers of the questions' start page (`python -m kgapp.ask --example "…"` keeps one) |
| `docker-compose.yml` | one read-only Neo4j per graph, and the app |
| `tests/` | offline tests (the questions with a fake model: no test makes a paid call); read-only checks on each graph's database that is up; the explorer against a reference on the pilot, and the questions on it with a scripted model; browser checks of the running app |
| `docs/` | the plan, the brief, the data contract, the project context, the explorer's design and how it is built (`EXPLORER.md`; `explorer/` has its screenshots, the script that takes them and the prototype of the design), the questions' (`QUESTIONS.md`; `questions/` has the development questions, the comparison of models, the runs, the screenshots and the design session's prototype); `reference/` holds read-only copies of the pipeline's documents, code, queries and figures |
| `data/` | the graph snapshots and their catalogue (`graphs.json`), the corpus texts and the editors' links; the snapshots with vectors and the raw extraction runs stay local (the pipeline's repository and its release `corpus-final` have them) |

The texts are from Memoria Chilena, Biblioteca Nacional de Chile, under CC BY-SA 3.0; the
graphs derived from them are shared under the same licence.
