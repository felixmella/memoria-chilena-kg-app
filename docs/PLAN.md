# Plan of the application

Written 2026-11-27, after checking that the author's three views are feasible and building
the first one with the app's layout; brought up to date on 2026-11-29. `docs/BRIEF.md` stays
the statement of requirements; this document records what was found, what is built, the
author's decisions, and what comes next.

## What was checked

**The three views are feasible.** View 1 is built; views 2 and 3 have what they need in the
graphs and the indexes (below), and are to be designed before they are built.

**View 1, Neo4j's own interface, works as asked, with five obstacles solved:**

| Obstacle | Solution |
|---|---|
| Neo4j forbids framing its Browser (`X-Frame-Options: DENY`, `frame-ancestors 'none'`). | The app server serves the Browser's files at `/neo4j/<graph>/browser/`, with framing allowed for its own origin only (`kgapp/browser_proxy.py`). Only the Browser's files and its discovery document are proxied, not Neo4j's HTTP query endpoints. |
| Community Edition has no read-only users (roles are Enterprise). | The database itself is read-only (`server.databases.default_to_read_only`). Neo4j cannot create a database read-only, so the importer loads it writable and restarts it read-only, then checks that a write is refused. |
| A visitor could still run expensive or outward-reaching queries. | 30 s transaction timeout and memory ceilings; `LOAD CSV` reaches neither files nor the network; APOC limited to the virtual nodes and relationships the examples draw (no `apoc.load`, `apoc.cypher.run`, exports or jobs); no authentication, so no account to take over. Community supports no database administration (`ALTER`, `CREATE`, `DROP`, `STOP DATABASE`: "Unsupported administration command") and has no `dbms.setConfigValue`, so the read-only setting and the limits cannot be changed from a query. Telemetry is off, and the Browser makes no outside request (checked: none). |
| The Browser asks for credentials. | The Cypher view presets the Browser's saved connection (same origin, so it shares the storage), and it connects by itself, named after the graph. |
| Its default captions hide the structure. | The Cypher view presets them once per browser: Entity by `canonical_name`, Statement by `predicate`, Predicate by `label`, Source by `title`, `ARG` by `role`. "Restablecer rótulos" puts them back. |

The bundled Browser (`neo4j-browser-2026.08.24`, inside `neo4j:5.26.30-community`) is the
same "Query" interface as Aura's. The preset connection, captions and "Llevar al editor"
rely on its internals (storage keys and a `seteditorvalue` event); the image is pinned for
that reason. If a later Browser ignores them, nothing breaks: it asks to connect (user
`neo4j`, no password), shows its own captions, and the examples can be copied.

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
graphs in under a second each. The full-text index on entity names folds accents and case
(`ibanez del campo` finds Carlos Ibáñez del Campo), which view 2's search and view 3's
entity linking need.

## What is built

```
browser ──► app server (FastAPI, kgapp/) ──► neo4j-corpus-final          bolt 7701 (read-only)
  │          /api/*      graphs, sources,      neo4j-corpus-final-triples  bolt 7702 (read-only)
  │                      examples              neo4j-pilot (dev, tests)    bolt 7709 (read-only)
  │          /neo4j/<g>/ Browser files ◄──── each container's HTTP port (771x)
  │          /           the frontend (web/, React + TypeScript, built)
  └──────── Bolt over WebSocket, straight to the graph's port (Neo4j's Browser only)
```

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
  sections in a few words each, and a link to Acerca for the rest.
- **Names** (the author's decision, 2026-11-28, in the report's language): the app is "Grafo
  de la Historia Chilena", after the report's title, always crediting Memoria Chilena; the
  graphs are "Grafo final" (corpus-final, the definitive structure) and "Grafo de tripletas"
  (corpus-final-triples, constrained by the triples), as the report calls them.
- **Cypher** (view 1): the Browser framed, with a panel beside it: the graph selector
  (Grafo final / Grafo de tripletas, in the URL as `?grafo=`; it is shown only in the views
  where the graph matters) and the example queries.
- **Fuentes**: the 991 stored minisites, filterable, and a reader that highlights a span given
  by offsets (`/fuentes/<stem>?parte=cronologia&desde=380&hasta=461`). This is where every
  provenance link of views 2 and 3 will land.
- **Explorar** and **Preguntar**: what each will do, marked "en desarrollo".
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
  each graph's database that is up; browser checks of every page, and of a write refused
  through the Browser, against the running app, `tests/test_ui.py`), and `docker compose up -d`
  for the whole app on port 8080.

## Beyond the outline

The author approved these on 2026-11-28. Item 4 is built (2026-11-29); items 2 and 3 come with
view 2.

1. **The source reader as a section of its own** (built, basic): it shows the corpus as stored,
   which is also the archive the author wanted, and every statement will point into it.
2. **A permanent link per statement** (`/afirmacion/<id>?grafo=...`): the card, its sentence
   highlighted, its minisite. Citable from the report and shareable.
3. **The two graphs side by side** for any sentence or minisite: the thesis's central
   comparison, made explorable. The home page shows one example; view 2 can do it for all.
4. **The data for download** (built): the two snapshots and the texts, under the same licence
   (the share-alike clause makes offering them natural, and a historian may want the graph itself).
5. **For a public deployment**: Bolt must be reachable from the visitor's browser
   (WebSocket, and `bolt+s`/`wss` under HTTPS, so Neo4j needs a certificate or a TLS proxy);
   a public Cypher console is the part most exposed to abuse. The author wants Cypher easily
   accessible, so it stays open as it is; whether a public deployment needs more (a password,
   tighter limits) is an open question for when deployment is decided. Questions need a daily
   budget. The downloads (21 and 22 MB for the graphs, 3 MB for the texts) cost bandwidth,
   not computation: the server streams the snapshots from disk and builds the zip once, in
   memory. On a small server a reverse proxy in front (Caddy or nginx, which HTTPS needs
   anyway) can cache and rate-limit them; or the files can be published on Zenodo, which
   gives them a DOI the report can cite, with the app linking there.

## Next

Views 2 and 3 are each designed in a dedicated session, from the author's brief, before any
of it is built (the author's decision, 2026-11-29). What follows is what those designs must
at least answer.

1. **Explorer (view 2): design first.** A short design document with sketches: what a search
   returns, the entity page, how a statement is drawn (statement as a small node, an edge per
   participant labelled by role, literals on the node), how the neighbourhood grows on click,
   how filters combine, and how each statement reaches its sentence. Then the API (search,
   entity, statement, neighbourhood, source markings) and the drawing (Cytoscape.js is the
   likely choice). Built on the 60-minisite and pilot graphs first, then the corpus.
2. **Questions (view 3): design first.** Retrieval from the graph (entity linking through
   the full-text index, the entities' statements and neighbourhood, time filters), the
   prompt with numbered statements, the citation check, the log, the budget; tests with a
   fake client. A paid call only with the author's go-ahead. The answer's cited statements
   are drawn with view 2's components.
3. **Deployment**, if decided: where, and which views are public.
4. **Chapter 6** of the report, from the app as built, if the author asks for it.

## Decided, and still open

- **Graphs offered**: the two corpus graphs only, for now (2026-11-28). The pilot is offered
  only in development (`KG_DEV=1`).
- **Names**: settled (above).
- **Look**: plain and institutional, a one-screen welcome, explanations on request (above).
- **Views 2 and 3**: each designed in its own session from the author's brief, then built
  (2026-11-29).
- **Open: deployment**: whether and where; the Cypher console stays open unless deployment
  shows it cannot be; whether the questions are public, and with what budget.
