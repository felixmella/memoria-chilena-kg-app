# The explorer (view 2): design, and how it is built

Designed on 2026-11-29, in the session the author set aside for it, from the brief given that
day; the author read the design that day, changed three things in it, and asked for it to be
built in the application. It is built: `http://localhost:8080/explorar`. This document says
what the view is and why, what was measured and tried on the way, what the author decided, and
where each part lives in the code.

## See it

The app, running (README.md): **Explorar**, or any of these.

| Screenshot (`docs/explorer/sketches/`) | What it shows | In the app |
|---|---|---|
| `01-inicio.png` | the start page: a search, the examples (opened), the whole graph over time | `/explorar` |
| `02-una-entidad.png` | one entity in a period: Pedro Aguirre Cerda, 1938 to 1941 | `/explorar?e=e_e76a6a4ae998&desde=1938&hasta=1941` |
| `03-afirmacion.png` | a statement selected: its sentence, its source, its roles | `…&desde=1918&hasta=1930&sel=s_f5f78d8c7897` |
| `04-dos-entidades.png` | two entities: what the corpus says of Gabriela Mistral and Aguirre Cerda | `/explorar?e=e_0aaf67b5ace7&e=e_e76a6a4ae998` |
| `05-predicado-y-periodo.png` | a predicate over a period: who appointed whom, 1920 to 1940 | `/explorar?p=p_aba1c00c537a&desde=1920&hasta=1940` |
| `06-entidad-en-un-rol.png` | an entity in one role: who studied *en* the Instituto Nacional | `/explorar?e=e_e49fbc1d0dc7~en&p=p_1d4d6c819a82` |
| `07-minisitio.png` | the graph of one minisite | `/explorar?fuente=Pedro Aguirre Cerda (1879-1941)` |
| `08-entidad.png` | an entity selected: its card | `…&sel=e_0aaf67b5ace7` |
| `09-grafo-final.png`, `10-grafo-de-tripletas.png` | one query on the two graphs | `…&grafo=corpus-final-triples` |
| `11-oracion-al-apuntar.png` | pointing at a row that two sentences state shows both | |
| `12-periodo-y-mas-amplios.png` | a period: its own statements, then the wider spans | `/explorar?e=e_e76a6a4ae998&desde=1938&hasta=1938` |

`.venv/Scripts/python docs/explorer/shoot.py` takes them again from the running app. The same
script takes the figures of the report's chapter 6 and annex E, at sizes that stay legible on
a printed page (`--set informe --out informe/imagenes --scale 2`): among them the same
statements as Neo4j's Browser draws them, and the two entries of 1924 in each graph.

`docs/explorer/prototype/` is the page the design was worked out on: one HTML file that holds
the whole graph (`build.py` writes it, about 10 MB, not committed). It is kept as the record of
the design as first proposed, and the app imports none of it. It differs from the app in what
the author changed (below): its period keeps only what starts in it, a statement's text stops
at two lines, and pointing at a folded row shows one sentence.

## The brief, and the gap to close

The author's brief: a view for whoever does not write Cypher. A fixed set of filters takes the
visitor's input; the answer is the part of the graph they select, drawn so that an average
reader grasps it at once: historical statements, the relations between entities, anchored in
time; and from the drawing, by interacting with it, the provenance of each statement and what
else its properties hold. It is designed for the final graph (statements with any number of
participants, each with its role); the triple graph must then need little or nothing.

Neo4j's own drawing shows the database, not the history. What that means, and what this view
does instead:

| In Neo4j's Browser | In the explorer |
|---|---|
| Position means nothing: a force layout, different on each run. | Position is the reading: down is later, left is who acts, right is whom, what, where. The same query always gives the same drawing. |
| A statement is one more circle, like an entity. | A statement is a row: a grey box between its participants, read as a sentence. |
| Edges run as stored, from the statement to everything. | Edges run as the sentence does: subject, statement, the others. |
| Time, literals and the sentence are inside the node's property list. | The year is in the margin, the literals in the statement, the sentence under the pointer. |
| Names are cut to fit a circle. | Text is measured, and boxes are as wide as their names while the pane has room. |
| Expanding a node brings all its neighbours. | The drawing is exactly what the filters select, and the filters are in the URL. |

## The design

**The part of the graph that the filters select is drawn as a chronology that is a graph**: one
row per statement, in time order, each with all its participants.

![One entity in a period](explorer/sketches/02-una-entidad.png)

### How a row reads

```
 year │ [who carries out the fact] ──▸ ⟦ predicate  role «literal»   date ⟧ ── role ──▸ [participant]
                                                                           ── role ──▸ [participant]
```

| Mark | What it is | In the data |
|---|---|---|
| Grey box | a statement: its predicate in italics, then each literal with its role, in the serif of the stored texts and «between marks»; at its right end, what the row adds to the year (`6 feb`, `1938–1941`, `desde 1920`) and `×2` when two sentences say the same | `predicate`, the literal arguments, `time_value` |
| Rounded box | an entity, with a pictogram for its type and the name its mentions use most | `Entity`, `MENTIONED_IN.name` |
| Left of the statement | whoever carries out the fact: the arguments with role `sujeto`. The column is the role, so it is written once, in the header | `ARG {role: 'sujeto'}` |
| Right of the statement | every other participant, each on an edge that carries its role: `objeto`, `atributo`, or the marker the text uses (`en`, `de`, `por`, `como`…) | the other `ARG` edges |
| Coloured line | an entity of the query: it runs the whole drawing, with a dot where it takes part in a statement, on the left when it acts and on the right otherwise | the query |
| Margin | the year, written where it changes; a dot per row, solid when the time is written in the sentence and hollow when it was inferred from context | `time_start`, `time_explicit` |
| Header | the three columns (sujeto, afirmación, otros participantes), the names of the lanes, and, once the label has scrolled away, the year at the top of the pane | |

A statement with three or more participants shows as a fan, which is the thesis's point made
visible: `Arturo Alessandri Palma ▸ nombrar ▸ objeto: Pedro Aguirre Cerda, atributo: Ministro
del Interior` is one row, and in the triple graph it is two (`09`, `10`).

### Time: the order of the rows, and what a period keeps

The author's rule (2026-11-29): a period is generous in what it includes, and orders it from
the specific to the wide; the statements with no time come last.

- **Where a statement sits.** At the start of its time, or at its end when the text only gives
  an end ("hasta 1900").
- **Order.** By the year a statement sits in. Within a year, by when its time ends, so a day
  comes before the month that contains it, the month before the year, and the year before a
  period that starts in it and runs on (`9 mar`, `25 oct`, `oct`, `25 dic`, then the
  statements that only say 1938, then `1938–1941`, then `desde 1938`). Of two times that end
  together the narrower comes first. Then by minisite and unit.
- **A period** (`desde`, `hasta`) keeps the statements that sit in it, in that order, and
  after them, under "Períodos más amplios", those that began before it and were still running
  (their time ends in the period or later, or has no end): from the narrowest span to the
  widest, so "1936–1938" comes before "1930–1939" and the centuries come last. "Incluir
  períodos más amplios" (ticked unless the URL says `amplios=no`) leaves them out. For the
  year 1891 the final graph gives 2,122 statements: 407 that sit in 1891 and 1,715 of wider
  periods; the heading of the result says both numbers.
- **Without a period**, every dated statement in order (a century sits at its first year,
  marked `s. XIX`), then "Sin fecha", unless "Incluir afirmaciones sin fecha" is unticked
  (`sinfecha=no`).
- **The histogram** counts each statement in the year it sits in. Its axis is the bulk of the
  statements, on round years: from the year by which 1% of them have passed to the year by
  which 99% have, widened to the first or the last year when what lies beyond is within a
  quarter of its span, and to the chosen period; it starts on the year of a label, so that
  results that spread alike share it (both corpus graphs open on 1500). A longer tail
  (centuries with a few statements each, most dated by their century) is a bar of its own past
  a break in the axis, "antes" or "después", and selecting it sets an open period ("hasta
  1499"). Since 2026-12-01: until then the axis began where each graph's statements thicken
  (1530 on one, 1525 on the other), and its first and last bars also counted the years beyond
  it, which they did not show.

![A period and its wider spans](explorer/sketches/12-periodo-y-mas-amplios.png)

### The rules of the drawing

- **One row per statement, except identical ones.** Statements with the same canonical and
  normalized predicate, the same arguments and the same time value, from different sentences,
  fold into one row marked `×n`; pointing at it shows every sentence, and so does its detail.
  In the final graph 5,276 statements fold into 2,414 rows. Anything less than identical stays
  apart: the detail of a statement lists the others of the same fact (below), and flags a
  different date.
- **One box per run.** An entity is one box for the rows that name it one after another with
  nothing between them on that side; otherwise the box repeats. So no edge ever crosses
  another, and a row is read without following a line across the page. The order of the
  participants inside a row is adjusted so that neighbours can share. Pointing at an entity
  lights all its boxes and their statements, which is how its recurrence is seen.
- **Lanes for what was asked.** Up to three entities, each with its colour (blue `#1f5fae`,
  orange `#d9480f`, green `#00875a`), which is also the colour of its chip in the filters: the
  chips are the legend.
- **Colour is not spent on entity types.** In a drawing where any two boxes can be neighbours,
  seven hues cannot be told apart safely: whichever hue is dropped from a validated palette of
  eight, a pair stays under the floors, at best ΔE 12.4 for full colour vision and 4.4 under
  deuteranopia, against 15 and 8 (the three lane colours pass, at 20.4 and 9.4). Types are
  pictograms, with a legend and a filter. Yellow is the sentence, as in the source reader: the
  selected statement and its quote.
- **Text is not lost.** A statement's text flows inside its box, up to 340 px wide and five
  lines (two lines hold 98.0% of the statements, four hold 99.9%); the rare one that still
  does not fit ends in `…`, and pointing at it shows it whole, above its sentence. A role on
  an edge is written whole up to 128 px (twenty letters: 99.9% of the roles; nine letters
  hold 97.5%), and a name in a box up to 300 px (at 190 px one box in six ended in `…`). In a
  pane too narrow for that, the names give way first (to 190 px), then the roles (to 60 px),
  then the statements (to 190 px, their text taking more lines), then the names again (to
  130 px); what is cut is read whole on pointing at it, in the detail and in the accessible
  name.
- **Many participants.** Past eight on one side, the row says "y N más" and the detail lists
  them all (a statement of the graph has up to 27).

The layout is computed, not simulated (`web/src/explorer/layout.ts`: a few milliseconds for a
few hundred rows), from measured text. Its parameters are `L` there: rows 26 px high, or 16 px
per line of text, and 7 apart; 24 px per participant; 11 px more where the year changes; lanes
15 px apart; a shared box for at most 8 consecutive rows or 200 px.

## A query: filters that select statements

A query is a set of conditions on statements, all of which must hold. The drawing shows the
statements that meet them, whole. Every filter is one of these:

| Filter | Condition on a statement | Notes |
|---|---|---|
| **Entidades** (up to three) | it names the entity; with several, *entre ellas*: at least two of them (with two, both), or *de cualquiera*: any of them | found by any of their names, without accents; each can be limited to one role ("como `en`") |
| **Período** | it sits between two years, or its time includes them (above) | typed, or dragged over the histogram |
| **Predicado** | its canonical predicate is one of the chosen | the list shows the predicates of the current result |
| **Con quién o con qué** | (adds an entity to the query) | the entities that take part with the query's, most frequent first |
| **Tipo de participante** | it has a participant of that type besides the query's entities | personas, organizaciones, lugares, acontecimientos, obras, cargos, otros |
| **Minisitio** | it comes from that minisite | also reached from a statement ("Ver el grafo de este minisitio") and from the reader ("Ver su grafo") |
| *Más filtros:* **Texto de la oración** | its sentence has every word | the search box offers it for whatever is typed |
| *Más filtros:* **Parte** | presentation or chronology | |
| *Más filtros:* **Tres o más participantes** | it has at least three arguments | what a triple cannot hold |

- **Each list counts.** Predicates, co-participants, types and minisites are listed with the
  number of statements each would leave, computed on the result without that filter's own
  condition, so the alternatives stay in sight. The counts answer the aggregate questions
  (how many, with whom most).
- **The histogram is the timeline.** Above the drawing, the result over time without the
  period condition, the chosen period darker. Dragging over it sets the period.
- **The query is the URL**: `/explorar?e=<key>~<rol>&e=…&modo=cualquiera&desde=1938&hasta=1941
  &amplios=no&sinfecha=no&p=<predicate key>&tipo=PERSON&fuente=<stem>&parte=cronologia
  &participantes=3&texto=…&sel=<statement or entity>` (and `grafo=`, as elsewhere). Any view
  can be linked, cited in the report and reached again with the back button.
- **`/afirmacion/<id>?grafo=<graph>`** is the permanent link of a statement (in its detail,
  under "Más detalles"): it opens the statement selected in the graph of its minisite. A
  statement is of one graph, so its link names it, the default graph included.

These cover the six kinds of competency question of the report's chapter 7: an entity's
timeline (an entity), statements by role (a predicate, a role, a type), the relation between
two entities (two entities), from a statement to its source (point, click), disagreements
between sources (the versions in a statement's detail) and aggregates (the counts).

## Interaction

- **Point at a statement**: its edges and participants darken, and the sentences it comes from
  appear beside it, in the serif of the texts, each with its minisite and part: every sentence
  of a folded row (up to five; the detail has them all), and first the statement's whole text
  when its box had to cut it. Provenance costs no click.
- **Click a statement**: the row turns yellow and the detail opens.
- **Point at an entity**: all its boxes and statements stay, the rest fades.
- **Click an entity**: its card. **Double click**: explore it (a new query about it). The card
  waits a quarter of a second for the second click, because opening it moves the drawing.
- **Lists, chips, histogram**: each changes one condition, and the drawing follows at once.
- **"Mostrar las siguientes"**: a result longer than 120 statements is drawn in parts, in
  order, so a long life is read like a chronology, further down.
- **Keyboard**: statements and entities take focus in reading order; Enter selects, Escape
  closes the detail. Each has an accessible name (the statement in the report's notation).
- **"¿Cómo se lee?"**: the legend of the marks, shown to whoever asks.

### The detail of a statement (`03`)

1. The statement in the report's notation.
2. **The sentence**, computed from the stored text by the statement's offsets, with the text
   around it; the minisite and its part, the original's URL, the licence; "Ver en el texto"
   (the reader, with the sentence highlighted) and "Ver el grafo de este minisitio". A folded
   row shows each of its sentences.
3. **Participantes**: each role with its entity (the name as that text writes it, its type)
   or its literal. An entity is a link to its card.
4. **Predicado y tiempo**: as written, normalized, canonical with its definition and size (a
   click filters by it); the time, its kind, and whether it is written or inferred.
5. **El mismo hecho en otras oraciones**: the statements with the same canonical predicate and
   the same entities in the same roles, each with its date and minisite, marked "otra fecha"
   when the intervals do not overlap. This is where sources are seen to agree or disagree.
6. **Más detalles** (on request): confidence, the model's note, anomalies, the extraction
   model, the identifier and the permanent link.

### The card of an entity (`08`)

Type, display name, its other names; how many statements in how many minisites, between which
years, and how many in this view; **Explorar esta entidad** and **Ver junto a** (the query's
entities). Then: the description; other entities of the same name, each with its type, years
and description; the roles it plays, with counts; with whom or what it appears; and, on
request, **the minisites that mention it and how each mention was aligned** (the name as
written, its forms, the route, the similarity, the candidate, the judge's reason). The
description is the one an inventory gave it: it is labelled as written by the model while
reading one text, a hint for telling entities apart and not a statement of the graph.

## The start page, and the other states

- **Start** (`01`): a search box; eight example queries that show the kinds of question,
  behind "Ver ejemplos" (since 2026-12-01, the author's decision: listed at once, they steered
  a first visit); and the whole graph over time, to drag a period on. One screen. What each
  graph is sits behind the ⓘ beside the graph's choice, here and in the filters.
- **Search**: by any name, without accents or case, the last word as typed so far. The entity
  the graph says most about comes first: the rank is the logarithm of its statements, plus an
  advantage to the name that is what was typed (worth twelve times the statements) or begins
  with it (twice), and less for an entity found by another of its names (a fifth). So "neruda"
  is Pablo Neruda before the five books named after him, and "balmaceda" the president before
  a conference and a village of that name. A name with an apostrophe is found without it
  ("ohiggins"). Suggestions show type, statements, years and the description, so that the
  eight "Junta de Gobierno" are told apart; the last suggestion searches the sentences. Enter
  pressed before the suggestions arrive takes the first of them when they do.
- **Nothing found**: says so, and names the filter to drop. For two entities that never share
  a statement, it lists the entities both share statements with ("Las conectan: …", each with
  its counts); choosing one adds it to the query, which then shows how the three are joined.
- **Something the graph does not have** (an entity of the other graph in a link): it is taken
  out of the query, and a notice says so.
- **Loading**: the previous drawing stays, dimmed, until the new one is ready.
- **Database not answering**: the banner of the Cypher view.
- **Width**: three columns from 1,500 px (filters, drawing, detail). Below that the detail
  takes the place of the filters while it is open, so the drawing keeps its width; below
  1,000 px the page is one column. The drawing fits its pane down to 560 px.

## What the graph said

Measured on corpus-final (2026-11-29), these shaped the design:

| Fact | Consequence |
|---|---|
| 37% of the statements name one entity, 47% two, 16% three or more; 40% carry a literal | a drawing of entity-to-entity edges would lose a third of the graph: the statement is the unit, and literals belong inside it |
| 74% have an entity as `sujeto`, 6% only a literal subject, 19% none (passives without an agent) | the left column is often empty, and that is information |
| 412 roles, nine of which make 95% of the arguments (sujeto, objeto, en, de, a, atributo, con, por, como); of the roles on the edges, 97.5% have nine letters or fewer and 99.9% twenty or fewer | roles are short words: they fit on an edge, whole |
| The names in the boxes: 84% have 25 letters or fewer, 95.8% have 42 or fewer | a box 190 px wide cuts one name in six; 300 px, one in twenty |
| A statement's text (predicate and literals) fits two lines of 340 px for 98.0% of the statements, four lines for 99.9% | the box shows it all, on up to five lines |
| 88% of the statements are placed in time; 62% have their time written in the unit | time can order nearly everything; the rest gets a section, and the margin says which dates were inferred |
| An entity takes part in 2 statements at the median, 96 entities in a hundred or more (Chile 2,053, Santiago 1,409, Pablo Neruda 610); a minisite has 49 at the median | most results are tens to a few hundred rows: drawn in parts of 120 |
| Of the 82 entities that share statements with Pedro Aguirre Cerda, 59 do so once | a node per entity with long edges buys little: most boxes have one edge anyway |
| 5,749 canonical predicates, 3,587 used once | predicates are offered as a list of those in the result, never as a menu of all |
| 23 entities have a name with "neruda", 321 with "universidad", 7,728 with "de"; a word's beginning has no score in the index | a search asks for all of them with their number of statements, and ranks them itself |
| An answer, on the app as served (the counts and the first 120 statements): 25 to 100 ms with an entity, a minisite or a predicate, 50 to 170 ms with words of the sentence; 250 to 370 ms with none of them (a year, a type, a part), 300 to 530 ms on the triple graph; 3 ms for an answer already given. A search: 10 to 55 ms | the server can answer every change of filter directly |

## Tried and set aside

- **A force-directed network.** The picture people expect of a graph, and the one that fails
  here: no reading order, no time, different on every run, a hairball past forty statements.
  The Cypher view keeps it for whoever wants it.
- **Time across the page.** Text is horizontal, so a horizontal axis fits ten statements in the
  width where a vertical one fits any number, each on its line; and Memoria Chilena's own
  chronologies read downwards. A figure in the report is also a portrait page.
- **One node per entity, wherever it appears.** A row then ends in a line that leaves the
  screen, and reading it means following the line. Sharing only between neighbours keeps the
  local hubs and the reading; the first version shared within 96 px and crossed edges.
- **A lane for every recurring entity** (as PAOHvis draws hypergraphs over time). Most
  co-participants appear once, so most lanes would hold one dot.
- **The queried entity always on the left.** Then "X estudió en el Instituto Nacional" reads
  backwards from the Instituto. With the subject on the left always, the lane's side shows at
  a glance when the entity acts and when it is acted upon.
- **"sujeto" written on every left edge.** The same word on every row; the column says it once.
- **Statements all the same width.** A table. Boxes as wide as their text, with the role right
  after them, read as sentences.
- **Colour by entity type**: measured, above.
- **A period that keeps only what starts in it, the longer span first** (the design as first
  proposed, and the prototype). It answered "what happened in 1891" with 407 statements and
  left out what was true of 1891 without starting in it; plain overlap, tried before, mixed
  the 1,715 wider spans among them. The author's rule does both: the period's own statements
  first, the wider ones after, each ordered from the specific to the wide.
- **A statement's text cut at two lines, and names at 190 px.** What is cut is lost to
  whoever does not point at it; the author asked for the literals not to be lost, and the same
  holds for roles and names.
- **Search results by how well the name fits, then by statements.** "neruda" listed five
  books before the poet, and the index's first eighty matches of a word's beginning are
  arbitrary.
- **Merging "the same fact" beyond identical statements.** `publicar {sujeto: Neruda}` in 1921
  and in 1930 are two facts with the same predicate and participants; only time tells them
  from two versions of one. So only identical statements fold, and versions are listed.

## The triple graph

The view runs on it unchanged, as the same schema promises: a triple is a row with at most one
participant on the right, whose role is always `objeto`, and the preposition is back in the
predicate (`autoexiliarse en`, `autoexiliarse durante`). The same query on both graphs is the
thesis's comparison without a word of explanation (`09`, `10`). Entities keep their key across
the two corpus graphs (18,654 of 19,531), so the graph switch keeps the query; what the other
graph does not have (an entity, or a predicate: 1,054 keep their key) is dropped with a
notice, and a selected statement stays behind, since a statement is of one graph. The names
are each graph's own (the name its mentions use most).

Not built: in a statement's detail, "la misma oración en el otro grafo" (the statements of the
same unit there).

## How it is built

The architecture is the app's: the server answers from the read-only databases, the frontend
draws. No new dependency: the drawing is SVG made by the app's own code, because the layout is
its own (a graph library would only receive positions), SVG sets type as the report's figures
do, and it scales and prints.

### Server (`kgapp/explorer.py`, routes in `kgapp/main.py`)

Every answer is parameterized, read-only Cypher with the timeout of `db.read`. A query starts
from its most selective condition (the full-text index of sentences, an entity's statements, a
minisite's `doc_id`, a predicate's statements, else every statement) and applies the rest in
one `WHERE` whose text never changes; what a visitor types reaches the database only as
parameters, and a full-text query is built from the letters and digits of the words alone.

```cypher
WITH DISTINCT st, coalesce(st.time_start, st.time_end) AS a
WHERE size([f IN $focal WHERE EXISTS { (st)-[r:ARG]->(:Entity {key: f.key})
                                        WHERE f.role IS NULL OR r.role = f.role }]) >= $atLeast
  AND (size($preds) = 0 OR EXISTS { (st)-[:HAS_PREDICATE]->(p:Predicate) WHERE p.key IN $preds })
  AND (size($docs) = 0 OR st.doc_id IN $docs)
  AND ($part IS NULL OR st.doc_part = $part)
  AND (NOT $nary OR st.n_args >= 3)
  AND (size($types) = 0 OR EXISTS { (st)-[:ARG]->(x:Entity) WHERE x.type IN $types AND NOT x.key IN $focalKeys })
  AND CASE WHEN $timed
        THEN (a IS NOT NULL AND ($lo IS NULL OR a >= $lo) AND ($hi IS NULL OR a <= $hi))
             OR ($wider AND $lo IS NOT NULL AND st.time_start < $lo AND (st.time_end IS NULL OR st.time_end >= $lo))
        ELSE $undated OR a IS NOT NULL END
WITH st, a, CASE WHEN a IS NULL THEN 2 WHEN $timed AND $lo IS NOT NULL AND a < $lo THEN 1 ELSE 0 END AS tier
ORDER BY tier,
  CASE tier WHEN 0 THEN a.year
            WHEN 1 THEN duration.inDays(st.time_start, coalesce(st.time_end, $hi, date('9999-12-31'))).days
            ELSE 0 END,
  CASE tier WHEN 0 THEN coalesce(st.time_end, date('9999-12-31')) ELSE date('9999-12-31') END,
  st.time_start IS NULL, st.time_start DESC, st.doc_id, st.sentence_index, st.id
```

`tier` is 0 for a statement that sits in the period (or when there is none), 1 for a wider
span, 2 for no time: the page receives it as `periodo`, `amplio` or `sinfecha`. After this
come the tails: the statements of one part (`SKIP`, `LIMIT`), the totals, the histogram, and
the list of each filter, computed without that filter's own condition. They are asked at once,
on a pool of threads, so an answer takes as long as its slowest query.

| Route (under `/api/graphs/{graph}`) | Returns |
|---|---|
| `GET /entities?q=&limit=` | suggestions: key, display name, type, other names, the name that matched when the one shown does not, statements, minisites, years, one description |
| `GET /explore?…` (the URL's parameters; `fila=` continues, `filas=` sizes a part) | what the query names, and what of it this graph does not have; the totals (statements, in the period, of wider periods, undated, minisites, years); the histogram; the lists with counts (predicates, co-participants, types, minisites, the roles of each queried entity); one part of the statements in order, each with its tier, arguments, time, unit and its sentence looked up in the stored text; the names and types of the entities they name; for two entities that share nothing, the entities that join them |
| `GET /statements/{id}` | the detail above: every property, the predicate's definition, the sentence with the text around it, the source, the versions of the fact |
| `GET /entities/{key}` | the card above: names, counts, roles, co-participants, mentions with their alignment decisions, entities of the same name |

Display names (the name most mentions use), types, predicate labels and minisite titles are
read once per graph, at start-up, and so are the stored texts (through a container's mount a
file costs milliseconds, and a part quotes a hundred of them). Answers are kept by query,
which is safe because a graph never changes after its import, and so is each part of an
answer, by the query it was counted on: the list of a filter is counted without that filter's
own condition, so every query of one minisite shares the list of all minisites, which reads
every statement (it is read at start-up, with the lists of all predicates and all types). A
choice that does not apply to a query (the wider spans without a period, the undated with
one) is set to its default first, so that equal queries share their answers. A search is two
queries: the entities whose names hold the words, with how often statements name each, ranked
in the server; then the figures of the ten it shows.

### Frontend (`web/src/explorer/`, page `web/src/pages/Explore.tsx`)

| Module | What it holds |
|---|---|
| `query.ts` | the query: its type, URL to query and back, its title in words |
| `time.ts`, `fold.ts` | the time as the texts give it; folding identical statements |
| `measure.ts`, `layout.ts` | text widths (canvas, once the fonts are ready); rows, boxes, lanes and their positions, the flow of a statement's text, the widths a pane allows: pure functions |
| `Graph.tsx`, `Histogram.tsx` | the SVG drawing with its header, hover, selection and sentence card (pointing and selecting change classes on the drawn elements, so the drawing is rendered once per layout); the histogram and its drag |
| `Filters.tsx`, `EntitySearch.tsx` | the panel: search, chips, period, lists, more filters |
| `StatementPanel.tsx`, `EntityPanel.tsx`, `HowToRead.tsx`, `icons.tsx` | the detail, the card, the legend, the seven pictograms |
| `types.ts` | the API's answers, and the Spanish names of types and parts |

The page (`Explore.tsx`) holds no state of its own beyond what was fetched: the URL is the
query and the selection. The explorer's styles are in `styles.css` under their own heading
(`ex-` for the page, `g-` for the drawing), with the lane colours and the drawing's inks as
variables. `graphs.tsx` (the graph selected, app-wide) learned two things for this view: a
link that names a graph selects it, so the pages after a permanent link stay in its graph;
and changing graph leaves a selected statement behind.

### Tests

- **Offline** (`tests/test_explorer.py`, 22): a request becomes a query, with its limits and
  its errors; the words of a search, and that nothing else of what is typed reaches a
  full-text query; where a query starts; the rank of a search; the shaping of an answer.
- **On the pilot's database** (`tests/test_explorer_db.py`, 40, integration): for 29 filter
  combinations, the statements the explorer returns are, id for id, tier for tier and in
  order, those that a reference written in plain Python computes from the pilot's snapshot
  file; every sentence is its span in the stored text; the counts of each list add up; the
  start page, the parts, the bridges, the search and its order, the detail, the card, the API.
- **In the browser** (`tests/test_ui.py`, 10 of its 21, on the running app): a search without
  accents, without an apostrophe, and entered at once; the drawing in time order, fitting its
  pane; from a statement to its sentence highlighted in the reader, and back; a filter is the
  URL and the back button undoes it; a period, its wider spans after it, and without them; a
  row of several sentences shows them all; the other graph keeps the query and drops the
  statement; the permanent link, in a browser that remembers the other graph; an entity's
  card, and two entities as lanes; no script error, no failed request, no outside request.

## The author's decisions (2026-11-29)

The design listed seven choices for the author to overrule. The answers:

1. **A period.** Not "what starts in it": include generously, ordered from the specific to
   the wide; the undated last. Built as "Time" above.
2. **Identical statements fold into one row.** Kept; pointing at the row must show every
   source at once, not one. Built.
3. **The left column stands for `sujeto`.** Kept. The literals under the predicate must not
   be lost when long. Built as "Text is not lost" above.
4. **Up to three entities; "entre ellas" means at least two.** Kept.
5. **Types as pictograms, colour for what was asked.** Kept.
6. **The inventory's description is shown**, labelled as a hint written by the model. Kept.
7. **SVG by the app's own code**, not Cytoscape.js. Kept.

Choices made while building, the author's to change:

- Within a year a month comes after its own days, not after every day of the year (the order
  is by when a time ends).
- Roles and names get the same care as the literals (whole while the pane has room).
- The search puts first the entity the graph says most about.
- A link that names a graph selects it (it changes `graphs.tsx`, which view 1 shares).

## Later, if wanted

"La misma oración en el otro grafo" in a statement's detail; a table of the same result, with
its sentences, to copy or download (the drawing's accessible twin, and handy for the
evaluation); "ver la consulta", the Cypher behind a view, with a link into the Cypher view;
filters for auditing (confidence, anomalies, written or inferred time); the reader marking
every unit with its statements; paths of several steps between two entities (the Cypher
view's example 7 does it); a time index as the start of a period's query, should a graph grow
tenfold (a query with no entity, text, minisite or predicate reads every statement).
