# Grafo de la Historia Chilena: exploring and questioning a knowledge graph of Chilean history

**Memoria de Título** (final research project for the professional degree in Computer Engineering)
"Desarrollo de un Knowledge Graph sobre la Historia Chilena usando IA", Departamento de Ciencias
de la Computación, Facultad de Ciencias Físicas y Matemáticas, Universidad de Chile.

Author: Félix Mella · Supervisor: Prof. Claudio Gutiérrez

> This README summarizes the application in English; its interface is in Spanish, for the
> historians and the thesis committee it was made for. The thesis report, in Spanish, presents
> it in its chapter 6 and describes it in full in its annex E. To run it on your machine, see
> "Running it": it needs Docker and Python, and no model key.

![The explorer: what the corpus says of Pedro Aguirre Cerda between 1938 and 1941](docs/explorer/sketches/02-una-entidad.png)

## What this is

The web application of the thesis: one place to explore and query the knowledge graphs that
[memoria-kg](https://github.com/felixmella/memoria-kg) built from
[Memoria Chilena](https://www.memoriachilena.gob.cl/), the Biblioteca Nacional de Chile's site
on the country's history and culture. In those graphs a statement is not a triple: it has a
predicate and any number of participants, each with its role, its time, and the sentence it
was read from. The application shows exactly that, and every statement it shows leads to its
sentence, highlighted in a stored copy of the source text, with the minisite's URL and the
attribution.

It serves the two final graphs over the whole corpus of 991 minisites: the **grafo final**
(`corpus-final`, 53,331 statements about 19,531 entities) and the **grafo de tripletas**
(`corpus-final-triples`, the same texts extracted as subject–predicate–object triples, 75,266
of them), the thesis's baseline. The same query or question on both is the thesis's central
comparison.

## What it offers

- **Explorar**, for whoever does not write a query language. A fixed set of filters (up to
  three entities, each in any role or one; a period; predicates; the type of a participant;
  minisites; words of the sentence) selects statements, drawn as a chronology that is also a
  graph: one row per statement in time order, whoever carries out the fact on its left, every
  other participant on its right with its role on the edge, the entities asked about as
  coloured lanes. Pointing at a row shows its sentences; a click opens its detail and the way to
  the source. Every view is a URL, and every statement has a permanent link.
- **Preguntar**: a question in Spanish, answered only from the graph. A model turns the
  question into queries of the explorer, choosing among the entities, roles and predicates the
  graph offers; another writes the answer from the numbered statements those queries select,
  citing them; the application checks every citation, year, name and count, and shows the
  answer beside the cited statements, drawn as in the explorer.
- **Cypher**: Neo4j's own interface, inside the application, read-only and reduced to its
  editor, the database overview and the history, with 29 example queries (the five that draw
  the graph best first), each described for the graph shown.
- **Fuentes**: the 991 stored minisites, and a reader that highlights any statement's sentence.
- **Acerca**: what the graph is and how it was built, in the report's words and figures, and
  the data for download: both graphs and the texts, under the texts' licence.

![A question answered from the graph, with the two statements it cites](docs/questions/sketches/01-un-hecho-con-roles.png)

«¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?» is answered by one statement of the
grafo final, `nombrar {sujeto: Arturo Alessandri Palma, objeto: Pedro Aguirre Cerda, atributo:
Ministro del Interior}, 1924`. On the grafo de tripletas, who appointed him and to what are two
unrelated triples, and the answer is that the graph does not say who appointed him
([screenshot](docs/questions/sketches/02-el-mismo-en-tripletas.png)).

## How it works

```
browser ──► app server (Python, FastAPI: kgapp/) ──► one Neo4j per graph, read-only,
              /api/...     explorer, sources,           reached only from its machine:
                           questions, downloads         corpus-final           (Bolt 7701)
              /neo4j/<g>/  Neo4j Browser's files,       corpus-final-triples   (Bolt 7702)
                           and its queries, under       pilot-v3-01, for tests (Bolt 7709)
                           the console's rules
              /            the frontend (web/: React, TypeScript, its own SVG drawing)
                    ├────► open-weight models on DeepInfra (the questions only)
                    └────► var/ask.sqlite: the log of the questions, the only thing it writes
```

- **Provenance is computed, never generated.** A statement's sentence is read from the stored
  text by the offsets the pipeline recorded; the importer checks every one before loading
  (all 53,331 and 75,266 match).
- **Nothing can write to a graph.** Each database is read-only (Neo4j Community has no
  read-only users), with memory ceilings on every transaction; `LOAD CSV` reaches neither files
  nor the network, and APOC keeps only what the example queries draw. A write is refused even
  when a visitor switches Neo4j's Browser to write mode. The tests check all of it.
- **The Cypher console is open, and bounded.** Neo4j's Browser reaches the databases only
  through the app (`kgapp/console.py`), over HTTP on the app's own address, so under HTTPS it
  needs nothing of its own. Whatever a visitor's program sends, a query reads, has 10 s, can
  neither see nor stop anyone else's, and waits its turn (two per visitor, four per graph); a
  query that escapes its time (a loop inside one expression can) gets its database restarted
  by a health check after 20 s. A stress test on 2026-12-02 found what this answers
  (`docs/PLAN.md`, "For a public deployment").
- **The explorer's query is one fixed text**: what a visitor types reaches the database only as
  parameters.
- **A model never writes a query and never answers from memory.** It fills the explorer's
  filters with what the graph offered; whatever it returns is reduced to what it may hold
  before it is used; the writer reads numbered statements and nothing else. Models are
  open-weight, served by [DeepInfra](https://deepinfra.com): `deepseek-ai/DeepSeek-V4.1-Flash-1017`
  reads the question and plans the queries, `zai-org/GLM-5.3-Flash` writes the answer, both
  chosen by a comparison of six open models (`docs/QUESTIONS.md`).

**What was measured** on the application as served: an explorer answer takes 25 to 100 ms
with an entity, a minisite or a predicate, and up to 530 ms for a query over the whole graph; a
search, 10 to 55 ms. A question takes about 3 s and costs about USD 0.0003: on the 45
development questions, every one got the kind of answer intended (39 written by the model, 6
said by the application, when the graph had nothing or the question was not about it), and no
answer cited a statement it had not read. Those questions were used to tune the view, so they
do not measure its quality: an evaluation with questions written apart is left for future work.

## Running it

It needs Docker and Python 3.13 (Node 24 only to work on the frontend: the app's image builds
it). The first run downloads 1 to 2 GB and takes 3 to 4 GB of disk; each graph's database
uses about 1.1 GB of memory.

**Windows:**

```bash
git clone https://github.com/felixmella/memoria-kg-app.git
cd memoria-kg-app
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m kgapp.importer --all     # load both graphs, about a minute each
docker compose up -d                             # the app: http://localhost:8080
```

**macOS and Linux:** the same with `.venv/bin/python`. On a Mac, install
[Docker Desktop](https://www.docker.com/products/docker-desktop/) and give it at least 4 GB of
memory (Settings → Resources), and Python 3.13 from python.org or Homebrew (the system's
`python3` is too old). Checked for Apple Silicon: every image has an arm64 build, and the app's
image builds and runs as arm64.

```bash
git clone https://github.com/felixmella/memoria-kg-app.git
cd memoria-kg-app
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
docker pull neo4j:5.26.30-community       # ~1 GB; the importer would otherwise pull it silently
.venv/bin/python -m kgapp.importer --all   # load both graphs, about a minute each
docker compose up -d                      # builds the app the first time (a few minutes)
open http://localhost:8080                # macOS
```

The importer loads each graph's snapshot into its own Neo4j container, checks every
statement's offsets against the stored text, and leaves the container serving it read-only. The
graphs stay in Docker volumes: later, with Docker running, `docker compose up -d` starts the
application and `docker compose stop` stops it. `docker compose down -v` deletes the imported
graphs (`-v` removes the volumes), and the importer must run again. After a change to the
code: `docker compose build app`, then `docker compose up -d --no-deps app`. The browser checks
run in Edge (Chromium); Safari has not been tried.

**The questions** call open-weight models, which is the one paid part: copy `.env.example` to
`.env`, put a [DeepInfra](https://deepinfra.com) key in it, and run `docker compose up -d`
again. A question costs about USD 0.0003; a key with a spending limit of its own is the
budget, and the application keeps one visitor from spending it (`config/app.json`, `ask`).
Without a key, Preguntar shows the eleven example answers kept in `config/ask_examples/`, and
everything else works offline. When the key's limit is reached (or the key ends), Preguntar
says that the questions are paused until the access is renewed, as a notice and not as an
error, and keeps the kept answers. It tries the provider again every ten minutes, so a balance
renewed on the same key takes over by itself; a new key goes into `.env`, and `docker compose
up -d` starts the app again with it.

**On a server**, the steps above on Linux with Docker Compose v2 and Python 3.13 (the importer
runs on the host). 4 GB of memory and 2 CPUs are enough: the app uses about 2.5 GB at rest.
Then:

- **HTTPS in front of the app.** The app serves plain HTTP on `127.0.0.1:8080` (`KG_APP_PORT`),
  for a reverse proxy on the same machine (nginx, Caddy, Apache, or the institution's own) to
  serve the site with its certificate. Nothing else needs to be reachable: Neo4j's ports stay
  bound to `127.0.0.1`, and the Cypher view reaches the databases through the app. A proxy on
  another machine needs the app's port bound to an address it reaches (`ports` of `app` in
  `docker-compose.yml`). The questions show their steps as they come: a proxy that buffers
  answers (nginx's `proxy_buffering`) shows them all at the end.
- **The visitor's address.** Set `FORWARDED_ALLOW_IPS=*` in `.env` when the proxy is on the
  same machine (the app's port is bound to `127.0.0.1`, so nothing else reaches it), or the
  limits per visitor, of the questions and of the Cypher console, count every visitor as one.
  A proxy elsewhere is named by the address the app's container sees it come from.
- **The questions' key**, in `.env`, with a spending limit of its own.
- **CPUs**: each Neo4j container may use 2 (`KG_NEO4J_CPUS` in `.env`); Docker refuses more
  than the machine has.

The containers start again with Docker (`restart: unless-stopped`), and the log of the
questions is kept in a volume (`kgapp_app-var`).

**Developing it:**

```bash
.venv/Scripts/python -m pip install -r requirements-dev.txt     # tests, browser checks
.venv/Scripts/python -m kgapp.importer pilot-v3-01              # the 4-minisite pilot, for the tests
KG_DEV=1 .venv/Scripts/python -m uvicorn kgapp.main:app --port 8000   # API and Browser proxy
cd web && npm install && npm run dev                            # the frontend: http://localhost:5173
.venv/Scripts/python -m pytest -m "not integration"             # offline, no containers, no key
.venv/Scripts/python -m pytest                                  # also the databases and the app at :8080
```

The 234 tests make no paid call: the questions are tested with a scripted model, and the
browser checks open only the kept example answers. The integration tests check each graph's
database that is up (writes, administration commands, `LOAD CSV` and APOC refused; on the
pilot, a query nothing stops gets its database restarted), send the Cypher console what a
visitor's own program could (`tests/test_console.py`), compare the explorer's answers on the
pilot with a reference computed in plain Python from its snapshot file, and drive the running
app in Edge through Playwright.

## Repository layout

```
kgapp/             the app server (FastAPI)
  main.py          the routes; serves the frontend
  explorer.py      the explorer's read-only, parameterized Cypher
  ask.py           the questions: read, link, plan, retrieve, write, check
  llm.py           the model client (OpenAI-compatible HTTP; a fake for the tests)
  ask_prompts.py   the three prompts and the schemas of their answers
  asklog.py        the log of the questions (SQLite), the kept answers, the visitors' limits
  importer.py      loads a snapshot into its graph's container, then restarts it read-only
  browser_proxy.py Neo4j Browser inside the app; queries/ejemplos.cypher, its example queries
  sources.py, texts.py, downloads.py, snapshot.py, config.py, db.py, examples.py
web/               the frontend (React, TypeScript, Vite)
  src/pages/       Inicio, Explorar, Preguntar, Cypher, Fuentes, Acerca
  src/explorer/    the explorer's layout and SVG drawing, filters, panels
  src/ask/         the answer to a question
config/            app.json (graphs served, ports, names; models and limits of the questions),
                   ask_examples/ (the example answers)
data/              the graphs and texts, as the pipeline wrote them (docs/DATA.md; LICENSE.md)
  snapshots/       the final graphs, the evaluation's, the validation's, the first full run and
                   the pilot, as gzipped JSON without vectors
  corpus/          the 991 minisites as text, their manifest and the editors' links
  input/           the pilot's texts
  graphs.json      the catalogue of the graphs
tests/             offline tests, read-only checks on each database, browser checks
docs/              the project's record: the brief, the plan, the data contract, the design
                   of the explorer and of the questions (docs/README.md is the index)
docker-compose.yml one read-only Neo4j per graph, and the app
CLAUDE.md          notes for an AI coding assistant (Claude Code) working in this repository
LICENSE            MIT, for the code
```

Any graph of `data/graphs.json` can be served without code: an entry in `config/app.json`, a
service in `docker-compose.yml` and `python -m kgapp.importer <graph>`. The application offers
the two corpus graphs; the others (the first full run `corpus-v3-01`, the evaluation's sample
and the validation graphs) are catalogued.

## The record

[`docs/`](docs/README.md) holds the documents the application was built with: the brief, the
plan with what was checked, built and decided, the data contract, and the design of the
explorer and of the questions, each with its measurements, the alternatives set aside, the
author's decisions and its screenshots. They were written as the work went on (24 to 30
November 2026), and each speaks in the present tense of its day.

## Status

The application is finished: the three views, the source reader, the explanations and the
downloads, as the brief asked (`docs/BRIEF.md`). It runs on one machine, and is being deployed
by the university (December 2026): it needs HTTPS in front of the app, uvicorn told to trust
that proxy's forwarded addresses (`FORWARDED_ALLOW_IPS`), and a key for the questions with a
small spending limit; nothing else is exposed (`docs/PLAN.md`, "For a public deployment"). The
Neo4j containers may use 2 CPUs each (`KG_NEO4J_CPUS` changes it; it may not exceed the
machine's) and 2 GB of memory. The questions view was tuned on development questions, and its
evaluation is left for future work. Extensions considered and left for later are listed at the
end of `docs/EXPLORER.md` and `docs/QUESTIONS.md`. The version the thesis report describes is
tagged `app-final`.

## Licence

- **The code** is under the MIT licence ([`LICENSE`](LICENSE)).
- **The data**, in `data/`, is derived from Memoria Chilena / Biblioteca Nacional de Chile,
  whose texts are published under Creative Commons Attribution-ShareAlike 3.0 Unported. It is
  shared under the same licence ([`data/LICENSE.md`](data/LICENSE.md)), and so is what quotes
  it here: the example answers, the recorded runs and the screenshots. The application shows
  every statement with its minisite's URL and the attribution.

This is an independent academic project: it is not a site of Memoria Chilena or of the
Biblioteca Nacional de Chile.
