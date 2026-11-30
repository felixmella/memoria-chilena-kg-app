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

Needs Docker and Python 3.13; Node 24 only to work on the frontend (the app's image builds it).
On Windows:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt     # .venv/bin/python elsewhere
.venv/Scripts/python -m kgapp.importer --all     # load both corpus graphs (~1 min each)
docker compose up -d                             # the app: http://localhost:8080
```

The importer loads each graph's snapshot into its own Neo4j container, checks every
statement's offsets against the stored text, and leaves the container serving it read-only.
The imported data stays in Docker volumes: later, with Docker running, `docker compose up -d`
starts the app and `docker compose stop` stops it. `docker compose down -v` deletes the
imported graphs (`-v` removes the volumes), and the importer must run again. After a change to
the code: `docker compose build app`, then `docker compose up -d --no-deps app`.

The questions call open-weight models on DeepInfra: copy `.env.example` to `.env` and put the
key there (the compose file gives it to the app). Without a key the view still shows the
example answers kept in `config/ask_examples/`. A question costs about USD 0.0003.

### On a Mac

The same, with the Mac's paths. Checked on 2026-11-30 for Apple Silicon: every image it uses
has an arm64 build, and the app's image builds and runs as arm64 (built under emulation on
Windows; Neo4j itself was not run on a Mac). The browser checks run in Edge, so Chrome or Edge
is the safer browser; Safari has not been tried.

1. Install Docker Desktop and start it. In Settings → Resources, give it at least 4 GB of
   memory: each graph's Neo4j takes about 1.1 GB.
2. Install Python 3.13 (python.org, or `brew install python@3.13`): the system's `python3` is
   too old.
3. The repository is private for now: sign in to GitHub first (`brew install gh`, then
   `gh auth login`).

```bash
gh repo clone felixmella/memoria-chilena-kg-app
cd memoria-chilena-kg-app
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt   # requirements-dev.txt to run the tests
docker pull neo4j:5.26.30-community      # ~1 GB; the importer would otherwise pull it silently
.venv/bin/python -m kgapp.importer --all  # both graphs, about a minute each
docker compose up -d                     # builds the app the first time (a few minutes)
open http://localhost:8080
```

The first run downloads 1 to 2 GB and takes 3 to 4 GB of disk; after it, only the questions
need the network. For the questions, `cp .env.example .env`, put the key in it, and run
`docker compose up -d` again.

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
