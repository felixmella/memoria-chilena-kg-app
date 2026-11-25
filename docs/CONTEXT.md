# The project in one place

Written 2026-11-24; brought up to date on 2026-11-25, when the pipeline was frozen for its
final runs (git tag `process-final`) after a last review. For the details behind any line
here, `docs/reference/pipeline/` holds the pipeline's own documents: `EXPERIMENTS.md` (every
run and its numbers), `REVISION_PLAN.md` (the revision and the review before the freeze: gaps,
decisions, validation), `ROADMAP.md` (what follows the freeze), `IMPLEMENTATION_PLAN.md` (the
design of record).

## The thesis

"Desarrollo de un Knowledge Graph sobre la Historia Chilena usando IA", memoria de Ingeniero
Civil en Computación, Departamento de Ciencias de la Computación, FCFM, Universidad de Chile.
Author Félix Mella, supervisor Claudio Gutiérrez.

**The problem.** Memoria Chilena (memoriachilena.gob.cl), the site of the Biblioteca
Nacional de Chile, publishes 991 "minisitios": researched texts on people, institutions,
events, works and processes of Chilean history and culture. Each has a narrative
presentation and, usually, a chronology. The relations between what they mention live in
prose: to know which offices someone held, who took part in one government, or whether two
minisites date one fact differently, one reads them one by one.

**The solution.** A pipeline that builds a knowledge graph from those texts with language
models, where every statement keeps its participants with their roles, its time, its
provenance down to the sentence, and the record of the decisions that integrated it; and a
way to query and visualize it without knowing a query language. That second part is this
project.

## The pipeline (`../memoria_titulo/DEMO`, Python)

1. **Corpus.** `corpus.py` collected the 991 minisites (2026-11-18): 5,617,803 characters
   (3.60 million of presentations, 2.02 million of chronologies), 17,533 chronology entries,
   16,081 links written by the site's editors. Stored as text because the site edits its
   texts (Carlos Ibáñez del Campo's chronology lost an entry since the pilot).
2. **Segmentation** in Python: presentations into sentences, chronologies into entries
   (blank-line blocks), each with its exact character offsets. The model sees numbered units
   and answers by number, so a statement's sentence is always an exact copy of the source.
3. **Extraction**, one call sequence per minisite (method `document-graph`, the final prompt):
   - step 1, the **inventory**: every entity the document names, declared once, with an id,
     name, type (PERSON, ORG, PLACE, EVENT, WORK, ROLE, OTHER), its forms in the text, a
     short description, and optionally `known_as` (the fuller name the text refers to);
   - step 2, the **statements**, by ranges of ~2,000 characters: each cites its unit, has a
     predicate as written and normalized (infinitive, active voice), any number of
     arguments, and a time. An argument has a role (`sujeto`, `objeto`, `atributo`, or the
     preposition the text introduces it with, such as `en`, `de`, `por`, `como`) and a value
     that is an inventory entity or a literal copied from the unit;
   - Python checks everything against the text and records violations as anomalies; some
     answers are asked again (miscopied text, a thin inventory, a predicate that is not a
     verb, an entity left inside a literal).
4. **Alignment** into Neo4j, one document at a time: each inventory entry is matched to an
   existing entity or becomes a new one. Candidates come from bge-m3 embeddings, an entity
   scored by the nearest of all its names (similarity floor 0.50), and from names (identical
   names, `known_as`, the entry's forms, fuller forms, phrases of its own name, surnames);
   deterministic vetoes; then an LLM judge (the same DeepSeek model) decides. Nothing merges
   without the judge, which takes one name and one type for one entity unless something
   concrete tells them apart. Predicates are grouped into canonical predicates the same way
   (floor 0.60), with a judgment that binds only its document, and a form has at most one
   canonical predicate of its own. Every decision is recorded as it is taken, with its
   route, similarity and the judge's reason, and each Source records how it was loaded.
5. **Snapshots**: each graph is exported to a gzipped JSON file, the form in which it reaches
   this project.

**The triple method** (`document-triples`) is the comparison baseline: the same
inventories, step 2 restricted to subject, predicate and object (or null), written into the
same graph schema. The thesis's central claim is that the n-ary statement keeps what
triples split or lose.

## The graph model (Neo4j property graph)

```
(Statement)-[:ARG {role, order}]->(Entity)     one edge per entity that takes part
(Statement)-[:HAS_PREDICATE]->(Predicate)      its canonical predicate
(Statement)-[:FROM]->(Source)                  its minisite
(Entity)-[:MENTIONED_IN {name, forms, description, route, score, reason, ...}]->(Source)
```

A statement is a node (the n-ary relation pattern), so it can hold any number of
participants with roles, its literals, its time interval and its provenance. Literals stay
on the statement; they never become nodes. `docs/DATA.md` lists every property.

## The graphs (`data/graphs.json`)

| Graph | What it is | Statements | Entities |
|---|---|---|---|
| `corpus-v3-01` | the whole corpus, first full run (prompt v3, aligner v3), kept as built | 47,199 | 18,216 |
| `corpus-v3-01-60` | its first 60 minisites, the validation baseline | 3,051 | 1,264 |
| `realign-v4-60` | the same 60 extractions with the revision's aligner | 3,051 | 1,249 |
| `validation-v4-60` | the revised process on the 60: the final extraction prompt, the revision's aligner | 3,373 | 1,315 |
| `validation-triples-60` | the triple method on the 60, same inventories, same aligner | 4,593 | 1,330 |
| `validation-final-60` | the final process on the 60: validation-v4-60's extractions, the final aligner | 3,373 | 1,286 |
| `pilot-v3-01` | the 4-minisite pilot (test fixture) | 213 | 106 |

Pending in the pipeline (its `ROADMAP.md`, section 8): the final process on one new sample of
60 to 100 minisites, DeepSeek in both structures and other extraction models; then
`corpus-final`, the whole corpus with the chosen model (about USD 11 with DeepSeek); a triple
graph of the whole corpus only if the budget allows. The app must take them as new packages
without code changes.

The 60 minisites are one region of the site: Chilean political history from the 1830s to
the 2000s (presidents, parties, Congress, labour movements, the Central Bank, CORFO, the
agrarian reform). The whole corpus adds literature, the arts, education, the colonial period
and the regions.

## What the builds showed (for the views that matter)

- **n-ary facts are common**: 30% of the corpus's statements have three or more
  participants (`nombrar {sujeto: Arturo Alessandri Palma, objeto: Pedro Aguirre Cerda,
  atributo: "ministro del Interior"}, 1924`). Showing roles is the point; Neo4j's own
  browser hides them.
- **Lives assembled from many minisites**: Pedro Aguirre Cerda appears in 43 minisites;
  4,369 of the 18,216 entities appear in more than one.
- **Sources disagree**, and the graph keeps both versions with their sentences: Pedro Lemebel
  is born in 1952 in his minisite and in 1955 in "Cronistas del siglo XX". Of 30 one-time
  events with non-overlapping dates, about 13 are real disagreements between sources, 4
  genuine ambiguities and 13 pipeline limits (homonyms joined by name, a date borrowed from a
  chronology entry). The report classifies discrepancies into those three kinds.
- **Alignment decisions are explainable**: the judge's reasons are on `MENTIONED_IN`
  («Carlos Ibáñez del Canpo» joined as a typo; «Manuel José Balmaceda», similarity 0.97,
  kept apart from the president as his father).
- **Known limits**: statements without any entity are not loaded (19% in corpus-v3-01);
  corpus-v3-01 joined identical names without the judge, so it holds homonyms as one node
  («Junta Militar» of 1924 and 1973, «Aurora de Chile» of 1812 and 1938); the revision fixes
  this for the final runs.
- **Editors' links** are a free reference: two mentions linked to the same page name the same
  thing. In corpus-v3-01, 77% of the pages linked from several minisites have all their
  mentions on one entity; 85% of the pairs.

## The evaluation the app serves (ROADMAP section 4)

The author decided: no LLM-judge evaluation, and no curated manual audit as the main
instrument. What the evaluation uses:

1. structural metrics per graph (computed in the pipeline, `metrics.py`);
2. alignment against the editors' links (`eval_links.py`);
3. **competency questions**: 20–30 questions written before looking at the answers
   (timelines, by role, two entities, from a statement to its source, discrepancies,
   aggregates), answered through the app on each graph and scored answerable / correct /
   complete against the text;
4. **faithfulness by labelling in the app**: random statements next to their highlighted
   sentence, marked faithful / roles / complete / time. 100 statements per final graph, or a
   paired design (the same 50 units across graphs, every statement each graph extracted from
   them), with Wilson 95% intervals;
5. discrepancies classified into the three kinds (30–50 cases), comparing time intervals,
   not start years;
6. the comparisons: corpus-v3-01 against corpus-final, and, on the new sample, the document
   graph against triples and the extraction models against each other; and the entity
   judge measured on 506 pairs of one name (the pipeline's `judge_bench.py`).

Items 3 to 5 need the app. The supervisor's suggestion was exactly this: the app as the way
to try examples, and possibly deployed online for people to try.

## The report

`informe/` (umemoria class, FCFM). Chapters: 1 introducción, 2 estado del arte, 3 diseño
(the author's, they hold), 4 extracción, 5 construcción (rewritten for the frozen process,
with its last review; final-run numbers pending), 6 consultas y visualización (this app: to write), 7 evaluación
(to write), 8 conclusión (to write). The calendar the author proposed: evaluation and
chapters 6–7 from 2 to 8 December 2026, revision and conclusion from 9 to 15 December.

## Glossary (the report's terms)

- **minisitio**: Memoria Chilena's unit of content; **documento**: what extraction reads
  as a whole (a minisite's presentation and chronology together); **unidad**: one sentence
  of a presentation or one chronology entry.
- **hecho**: something that happened or holds according to the text; **afirmación**
  (statement): what one sentence says about a fact, the thing extracted; **evento**: a fact
  with its own identity, named by texts (an EVENT entity).
- **predicado**: the expression as written ("es nombrado"); **predicado normalizado**: its
  core in infinitive and active voice ("nombrar"); **predicado canónico**: a group of
  normalized predicates the graph treats as one relation, named after its most used member,
  with a definition.
- **rol**: `sujeto`, `objeto`, `atributo` (reserved), or the **marcador** (preposition or
  particle) that introduces the argument in the text; **literal**: a fragment of the text
  that takes part without being an entity.
- **inventario**: the entities of one document; **alineación**: deciding which graph entity
  an inventory entry is; **ruta**: how a decision was taken (`judge:match`, `judge:new`,
  `new:below-threshold`, `veto:type`, ...); **juez**: the LLM that decides.
