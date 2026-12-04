# Plan of the application

Written 2026-11-27, after checking that the author's three views are feasible and building
the first one with the app's layout; brought up to date on 2026-11-29, when views 2 and 3 were
designed and built, on 2026-11-30, when the application was finished and its repository
laid out for outside readers, and on 2026-12-01, when the author, preparing a presentation,
asked for less at first sight ("Look", below). `docs/BRIEF.md` stays the statement of requirements; this
document records what was found, what was built, the author's decisions, and what remains.

## What was checked

**The three views are feasible**, and the three are built (views 2 and 3 on 2026-11-29).

**View 1, Neo4j's own interface, works as asked, with five obstacles solved:**

| Obstacle | Solution |
|---|---|
| Neo4j forbids framing its Browser (`X-Frame-Options: DENY`, `frame-ancestors 'none'`). | The app server serves the Browser's files at `/neo4j/<graph>/browser/`, with framing allowed for its own origin only (`kgapp/browser_proxy.py`). Only the Browser's files and its discovery document are proxied, not Neo4j's HTTP query endpoints. |
| Community Edition has no read-only users (roles are Enterprise). | The database itself is read-only (`server.databases.default_to_read_only`). Neo4j cannot create a database read-only, so the importer loads it writable and restarts it read-only, then checks that a write is refused. |
| A visitor could still run expensive or outward-reaching queries. | (2026-12-02: a client could ask for more than these 30 s, run a loop that ignores them, write the system database's users and stop others' queries; the console now goes through the app, item 5 of "Beyond the outline".) 30 s transaction timeout and memory ceilings; `LOAD CSV` reaches neither files nor the network; APOC limited to the virtual nodes and relationships the examples draw (no `apoc.load`, `apoc.cypher.run`, exports or jobs); no authentication, so no account to take over. Community supports no database administration (`ALTER`, `CREATE`, `DROP`, `STOP DATABASE`: "Unsupported administration command") and has no `dbms.setConfigValue`, so the read-only setting and the limits cannot be changed from a query. Telemetry is off, and the Browser makes no outside request (checked: none). |
| The Browser asks for credentials. | The Cypher view presets the Browser's saved connection (same origin, so it shares the storage), and it connects by itself, named after the graph. |
| Its default captions hide the structure. | The Cypher view presets them once per browser: Entity by `canonical_name`, Statement by `predicate`, Predicate by `label`, Source by `title`, `ARG` by `role`. "Restablecer rótulos" puts them back. |

The bundled Browser (`neo4j-browser-2026.08.24`, inside `neo4j:5.26.30-community`) is the
same "Query" interface as Aura's. The preset connection, captions and "Llevar al editor"
rely on its internals (storage keys and a `seteditorvalue` event); the image is pinned for
that reason. If a later Browser ignores them, nothing breaks: it asks to connect (user
`neo4j`, no password), shows its own captions, and the examples can be copied. Since
2026-12-01 (the author's request) the proxy also serves it reduced to what the view needs, the
editor and its results with the database overview and the history beside them
(`kgapp/browser_proxy.py`): two of the switches it is built with for where it runs are off
(the welcome frame it opened with, and the links to Neo4j's cloud service), and a style in its
page hides its connection bar and the side panel's saved queries, Cypher reference,
parameters and settings. The bar has a switch too, but it is what reconnects the Browser by
itself, so it is hidden instead. A later Browser without those switches and labels shows all
of itself.

**Read-only, checked end to end (2026-11-29)** on both corpus databases and the pilot:
writes are refused even in write access mode (`CREATE`, `MERGE`, `SET`, `DELETE`, indexes,
`db.createLabel`), and so are the administration commands, `LOAD CSV` outside and APOC
beyond the virtual graphs. Through the app, Neo4j's Browser connects in read access mode and
refuses a write itself; a visitor who types `:access-mode write` meets the database's
refusal ("No write operations are allowed on this database. The database is in read-only
mode"), and the node counts stay the catalogue's. The tests repeat all of it on every run:
`tests/test_readonly_db.py` against each graph's database that is up, `tests/test_ui.py`
through the Browser in the app.

Residual risks, relevant only if view 1 is ever public: a visitor can run `CREATE USER` on the
system database (inert with authentication off) and can terminate other visitors'
transactions; and any read query can still use CPU for up to 30 s.

**The data.** Both corpus graphs import in about 30 s each, and the importer checks every
statement's span in its stored text before loading (53,331 and 75,266, all match). The 29
example queries (the pipeline's showcase, in Spanish, adapted to corpus-final) run on both
graphs in under a second each. Run again on both on 2026-12-01, fourteen give something else
on corpus-final-triples (three give nothing there: it has no prepositional roles, its
births are "nacer en", and "nombrar" went into "ser nombrado"), and each of those now has its
description on that graph, with its figures; the same run corrected two of the final graph's
(a pair of names that matched no entity, and a claim the presidents' table did not bear). The
full-text index on entity names folds accents and case
(`ibanez del campo` finds Carlos Ibáñez del Campo), which view 2's search uses and view 3's
entity linking needs.

## What is built

```
browser ──► app server (FastAPI, kgapp/) ──► neo4j-corpus-final          bolt 7701 (read-only)
             /api/*      graphs, sources,      neo4j-corpus-final-triples  bolt 7702 (read-only)
                         examples, explorer    neo4j-pilot (dev, tests)    bolt 7709 (read-only)
             /neo4j/<g>/ Browser files, and its queries (kgapp/console.py) ◄──► each
                         container's HTTP port (771x): files, Query API
             /           the frontend (web/, React + TypeScript, built)
```

Until 2026-12-02 the Browser reached its graph's Bolt port straight from the visitor's page
(Bolt over WebSocket); since then it reaches the databases only through the app, whose ports
are all bound to 127.0.0.1 (item 5 of "Beyond the outline").

- **Layout** (Spanish): a plain header with the sections; footer with the thesis, the
  CC BY-SA 3.0 attribution and a note that this is an independent academic project. The look
  follows the Universidad de Chile's sites (redone on 2026-11-27 at the author's request, the
  first version being too ornate): white pages, the university's blue (`#004b93`) as the one
  accent, its four-colour bar on top, Roboto for the interface (as the FCFM's site; the FCFM's
  manual prescribes Helvetica Neue) and Source Serif 4 only for the stored texts; fonts are
  bundled, so the page makes no outside request. No escudo or logo: using them is the
  university's to allow.
- **Inicio**: a welcome that fits one screen (the author's rule, 2026-11-28: simple and
  welcoming, explanations only for whoever asks): one line on what the graph is, the four
  sections, each a pictogram and a few words (since 2026-12-01; a box of text each before),
  and a link to Acerca for the rest.
- **Names** (the author's decision, 2026-11-28, in the report's language): the app is "Grafo
  de la Historia Chilena", after the report's title, always crediting Memoria Chilena; the
  graphs are "Grafo final" (corpus-final, the definitive structure) and "Grafo de tripletas"
  (corpus-final-triples, constrained by the triples), as the report calls them.
- **Cypher** (view 1): the Browser framed, with a panel beside it: the graph selector
  (Grafo final / Grafo de tripletas, in the URL as `?grafo=`; it is shown only in the views
  where the graph matters) and the example queries, the five that draw the graph best first
  (tagged `destacada` in `kgapp/queries/ejemplos.cypher`) and all 29 on request, each described
  for the graph shown. Wherever the selector is, an ⓘ beside it says what each graph is, on
  pointing at it or on a click.
- **Fuentes**: the 991 stored minisites, filterable, and a reader that highlights a span given
  by offsets (`/fuentes/<stem>?parte=cronologia&desde=380&hasta=461`). This is where every
  provenance link lands: the explorer's "Ver en el texto", and through it every citation of an
  answer to a question. A
  minisite's page links to its graph in the explorer ("Ver su grafo").
- **Explorar** (view 2, built 2026-11-29; `docs/EXPLORER.md` is its design and the account of
  how it is built): the statements that a set of filters selects (up to three entities, each
  in any role or one; a period; predicates; the type of a participant; minisites; words of the
  sentence; the part; three or more participants), drawn as a chronology that is a graph: one
  row per statement in time order, whoever carries out the fact on its left, every other
  participant on its right with its role on the edge, the queried entities as coloured lanes.
  A period keeps its own statements and then the wider spans that include it, each from the
  specific to the wide (the author's rule). Pointing at a statement shows the sentences it
  comes from; a click, its detail (the sentence in its text, the source and licence, the
  roles, the predicate as written and canonical, the other sentences that state the same
  fact) and the way into the reader; an entity has a card with its roles, its company and how
  each of its mentions was aligned. Every list shows what each choice would leave; the
  histogram is the timeline and sets the period; the query is the URL; `/afirmacion/<id>` is
  a statement's permanent link. It runs on both graphs, and the graph switch keeps the query.
  The server side is `kgapp/explorer.py` (read-only Cypher with one fixed `WHERE`), the
  drawing is the app's own SVG (`web/src/explorer/`): no graph library.
- **Preguntar** (view 3, built 2026-11-29; `docs/QUESTIONS.md` is its design and the account of
  how it is built): a question in Spanish, answered from the graph. A model reads what the
  question names; the server links the names to entities and shows a second call how each
  takes part (roles, predicates, company); that call writes the question as queries of the
  explorer; the server runs them, widening one that finds nothing; another model writes the
  answer from the numbered statements, in the report's notation, citing them; and the server
  checks every citation, year, name and count. The page is the explorer's with the answer in
  the place of the filters: the cited statements drawn in the centre, each with the number of
  its citation, the detail of one on the right; each query the model made is in sight and
  opens in the explorer. When nothing is found no model writes. Each answer is kept, with a
  permanent link (`/preguntar/<id>`); eleven example answers are in the repository, so the
  view works without a key. Limits per visitor and for everyone protect a demonstration key;
  there is no budget in the app. The server side is `kgapp/ask.py`, `kgapp/llm.py` and
  `kgapp/asklog.py`; the page, `web/src/pages/Ask.tsx` and `web/src/ask/`.
- **Acerca**: where the explanations live, with an index, in the report's words and in the
  style of its figures (a statement as a grey box, entities as rounded boxes, roles on the
  edges): what the graph is and is not (it records what the source says); how a statement
  reads (the report's structure, one sentence in compact notation and drawn as corpus-final
  holds it, and the report's model of the graph); how it was built (the report's stages); the
  final graph against the triples (the same sentence in both graphs side by side, and the
  report's table of the two corpus graphs, its in-graph counts read from the catalogue);
  credits and licence. The drawings show what the graphs hold: in corpus-final the post is an
  entity (`ROLE`), where the report's figure of the second version has it as a literal (the
  report now says so, in the extraction chapter).
- **Downloads** (Acerca, and a link on Fuentes): each served graph's snapshot unchanged
  (`grafo-final.json.gz`, `grafo-de-tripletas.json.gz`) and the stored texts as a zip with the
  manifest and a LEEME.txt (attribution, licence, how offsets point into the texts), at
  `/api/downloads/<file>` (`kgapp/downloads.py`).
- **Importer** (`python -m kgapp.importer`), **tests** (offline ones; read-only checks on
  each graph's database that is up; the explorer's answers against a reference computed from
  the pilot's snapshot file; browser checks of every page, of the explorer from a search to a
  sentence highlighted in the reader, and of a write refused through the Browser, against the
  running app, `tests/test_ui.py`), and `docker compose up -d` for the whole app on port 8080.

## Beyond the outline

The author approved these on 2026-11-28. Items 2, 3 and 4 are built (2026-11-29), items 2 and
3 as part of view 2 (`docs/EXPLORER.md`).

1. **The source reader as a section of its own** (built, basic): it shows the corpus as stored,
   which is also the archive the author wanted, and every statement points into it.
2. **A permanent link per statement** (built: `/afirmacion/<id>?grafo=...`): it opens the
   statement selected in the graph of its minisite, with its sentence, its source and its
   roles. Citable from the report and shareable; it names its graph, since a statement is of
   one graph.
3. **The two graphs side by side** for any minisite, entity or period: the thesis's central
   comparison, made explorable. Built as the explorer's graph switch, which keeps the query:
   the same view, one click apart (two windows put them side by side). Not built: the same
   sentence in the other graph, from a statement's detail.
4. **The data for download** (built): the two snapshots and the texts, under the same licence
   (the share-alike clause makes offering them natural, and a historian may want the graph itself).
5. **For a public deployment**: a public Cypher console is the part most exposed to abuse. The
   author wants Cypher easily accessible, and on 2026-12-02, before the university deploys
   the app, asked for it to be stress-tested. Reached directly, as Neo4j's Browser then reached
   it (Bolt over WebSocket, from the visitor's page to the graph's port), a database refused
   every write to the graph, in every form tried, APOC's included, and `LOAD CSV` reached
   neither files, nor the network, nor the app, nor a cloud's metadata address; no
   administration command changed a database or a setting. But a client could:
   - ask for a longer transaction time than the server's 30 s, or for none: the 30 s were only
     a default;
   - run a loop inside one expression (`RETURN size([x IN range(1, 50000000000) WHERE x < 0])`,
     typed in the Browser itself), which ignores both its time limit and termination, and
     holds a CPU until Neo4j is restarted by hand; the container stayed "healthy";
   - write the system database's users (`CREATE USER`, `ALTER USER neo4j SET PASSWORD`):
     harmless without authentication, but kept. Were authentication ever turned on, `SHOW
     USERS` first;
   - see and stop other people's queries, the app's own included (`TERMINATE TRANSACTIONS`,
     `dbms.killConnections`).

   Memory attacks failed within two seconds, and the server recovered by itself. The author
   wanted no password in front of the console (it would be public in the report, and would
   mark the console as something to abuse) and no second set of databases for it (twice the
   memory), so, with nothing visible changed:
   - the Browser connects over HTTP to the app's own address, and `kgapp/console.py` passes its
     queries on to Neo4j's Query API under its rules: read access; no time of the client's own
     (Neo4j 5.26 applies a transaction's `maxExecutionTime` when it begins, in seconds, which
     the Browser sends as milliseconds); nothing that sees or stops other people's work; on the
     system database, only the reads the Browser makes; two requests at a time per visitor and
     four per graph, the others waiting their turn. Neo4j's ports stay bound to 127.0.0.1, so
     under HTTPS the console is HTTPS like the rest of the app, with no port, certificate or
     firewall opening of its own (checked: served over HTTPS, the page contacts only its own
     origin). The Browser works the same over HTTP: the 29 examples give the same rows;
   - the databases' own time is 10 s (the slowest example takes 0.7 s); the app's queries and
     the importer's name their own;
   - a health check stops Neo4j once a query has run for 20 s, which only such a loop can, and
     Docker starts it again. On corpus-final, a loop sent through the console held a CPU for
     23 s, and then the explorer was unanswered for about 8 s;
   - each Neo4j container has a ceiling of 2 CPUs (`KG_NEO4J_CPUS`, which may not exceed the
     machine's) and of 2 GB of memory.

   What remains: whoever keeps sending such loops keeps their graph restarting, the explorer
   and the questions with it, for as long as they keep at it. A separate set of databases for
   the console would confine that to the console.

   The questions run on
   a key with a small limit of its own (the author's decision, 2026-11-29), and the app keeps
   one visitor from spending it. The downloads (21 and 22 MB for the graphs, 3 MB for the
   texts) cost bandwidth, not computation: the server streams the snapshots from disk and
   builds the zip once, in memory. On a small server a reverse proxy in front (Caddy or nginx,
   which HTTPS needs anyway) can cache and rate-limit them; or the files can be published on
   Zenodo, which gives them a DOI the report can cite, with the app linking there. Behind a
   proxy, the server must be told to trust the visitor's address the proxy forwards (uvicorn's
   `FORWARDED_ALLOW_IPS`; it trusts only its own machine by default), or the limits per visitor
   (the questions', the console's) count every visitor as one. The app needs about 2.5 GB of
   memory at rest (each graph's Neo4j
   about 1.1 GB, mostly the server's own reserved memory rather than the data).

## What remains

The application is finished. Views 2 and 3 were each designed in a dedicated session, from the
author's brief, and built once the author had read the design (both on 2026-11-29). What remains
is outside it, or optional:

1. **The competency questions**, asked through view 3 on each graph, are part of the thesis's
   evaluation, done in the pipeline's repository when the author has written them;
   `python -m kgapp.asklog --export` gives the record of what was asked. The report presents
   the application in its chapter 6 (drafted on 2026-11-29, its section on the questions
   written that evening) and describes the three views in its annex E (its part on the
   questions written on 2026-11-30). **Dropped on 2026-12-04:** the thesis's evaluation became
   a review by hand of the graphs' faithfulness to the text, and the evaluation of view 3 is
   left for future work.
2. **Deployment**, by the university (being arranged on 2026-12-02): the app is ready for it
   (item 5 above); it needs HTTPS in front of the app, `FORWARDED_ALLOW_IPS` set for that
   proxy, and a key for the questions with a small limit.
3. **Extensions, if wanted** (the "Later" sections of `docs/EXPLORER.md` and
   `docs/QUESTIONS.md`): the same sentence in the other graph; a result as a table to copy or
   download; the Cypher behind a view; a follow-up question.

## Decided, and still open

- **Graphs offered**: the two corpus graphs (2026-11-28); any other graph of the catalogue is an
  entry in `config/app.json`, a service in the compose file and an import. The pilot is
  offered only in development (`KG_DEV=1`).
- **Names**: settled (above).
- **Look**: plain and institutional, a one-screen welcome, explanations on request (above).
  On 2026-12-01 the author, preparing a presentation, asked for less at first sight, and for
  nothing that steers a first visit: what each graph is went behind the ⓘ (the Cypher view
  alone said it, under the selector), the examples of the explorer and of the questions
  behind "Ver ejemplos", the questions' box lost its example question for a placeholder like
  the explorer's, the Cypher view lost the search of its examples and shows the five most
  visual first, and the welcome's boxes of text became a pictogram and a few words each.
  Having seen it, the author asked for more the same day: Neo4j's Browser reduced to the
  editor, the database overview and the history (above); the leads of the explorer and of the
  questions in one sentence; under the questions' examples, only that the questions are kept,
  with the link to how one is answered; and each example query described for the graph shown,
  instead of a note that its figures were the final graph's. Last, the explorer's timeline got
  one axis for results that spread alike (both graphs open on 1500), with what lies far
  beyond it as a bar of its own instead of inside its first or last bar (`docs/EXPLORER.md`).
  On 2026-12-02, having shown the app, the author found that an answer's drawing drew the eye
  away from the answer, which the explorer already shows as its own: the answer now leads the
  page (a blue rule, larger text, the page's heading, the focus), and the drawing stays faded
  until it, or a citation, is pointed at, or something in it is selected
  (`docs/QUESTIONS.md`, "The page").
- **Views 2 and 3**: each designed in its own session from the author's brief, then built
  (2026-11-29).
- **View 2** (2026-11-29, `docs/EXPLORER.md`): the author read the design, found the
  chronology that is a graph better than the network first imagined, and changed three of its
  seven choices: a period includes generously and orders from the specific to the wide (its
  own statements by date, a day before its month and year; then the wider spans up to the
  centuries; the undated last); pointing at a row that several sentences state shows them
  all; the literals in a statement's box are not cut. The other four stand (the left column
  for `sujeto`, up to three entities, types as pictograms and colour for what was asked, the
  inventory's description as a hint, the app's own SVG). Choices made while building, the
  author's to change, are listed at the end of that document: the order inside a year, roles
  and names shown whole, the search's ranking, and a link that names a graph selecting it.
- **View 3** (2026-11-29, `docs/QUESTIONS.md`): the author read the design, found it simple and
  perhaps what works best here, and answered its ten choices: statements and not sentences
  for the writer; the models to be chosen by trying the open ones (done: DeepSeek V4.1 Flash
  reads and plans, GLM-5.3-Flash writes, thinking off); the layout left to the design; one
  question at a time; counts from the database; the application speaks when nothing is found;
  example answers kept; no daily budget (a deployment gets a key limited to a dollar), only
  limits against one visitor or a script spending it; the questions are kept.
- **Deployment**: by the university, being arranged on 2026-12-02. The Cypher console stays
  open, with no password and no second set of databases (the author's decisions that day): it
  reaches the databases only through the app, under its rules, and a health check restarts a
  database that a query has held for 20 s (item 5 of "Beyond the outline"). The questions run
  on a key of their own with a small limit.
