# memoria-chilena-kg-app

The application for exploring and querying the knowledge graphs of the Memoria de Título
"Desarrollo de un Knowledge Graph sobre la Historia Chilena usando IA" (FCFM, Universidad de
Chile).

The graphs are built from Memoria Chilena by the pipeline in
[memoria-chilena-kg](https://github.com/felixmella/memoria-chilena-kg), which is finished. This
repository receives its graph snapshots as files (`data/snapshots/`, catalogued in
`data/graphs.json`) and never changes them; `docs/DATA.md` describes their format.

Built so far: the app's layout (Spanish), Neo4j's own interface framed and read-only with
example queries (view 1), the reader of the stored source texts, the explanations (Acerca)
and the data for download. The explorer (view 2) and the questions in natural language
(view 3) are next, each designed before it is built: `docs/PLAN.md`.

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
| `kgapp/` | the app server (FastAPI), the importer, the example queries (`queries/ejemplos.cypher`), the downloads |
| `web/` | the frontend (React, TypeScript, Vite) |
| `config/app.json` | which graphs are served, on which ports, under which names |
| `docker-compose.yml` | one read-only Neo4j per graph, and the app |
| `tests/` | offline tests; read-only checks on each graph's database that is up; browser checks of the running app |
| `docs/` | the plan, the brief, the data contract, the project context; `reference/` holds read-only copies of the pipeline's documents, code, queries and figures |
| `data/` | the graph snapshots and their catalogue (`graphs.json`), the corpus texts and the editors' links; the snapshots with vectors and the raw extraction runs stay local (the pipeline's repository and its release `corpus-final` have them) |

The texts are from Memoria Chilena, Biblioteca Nacional de Chile, under CC BY-SA 3.0; the
graphs derived from them are shared under the same licence.
