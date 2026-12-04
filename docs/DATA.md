# The data contract

What the application reads, exactly as the pipeline writes it. Everything in `data/` was
copied from the pipeline's repository
([memoria-kg](https://github.com/felixmella/memoria-kg), `DEMO/data/`) on
2026-11-24 (`validation-final-60` on 2026-11-25; the evaluation's graphs and the two final
graphs on 2026-11-27) and checked byte for byte. It is input: the app never edits it. The
pipeline's own reader and writer of the snapshot format is `DEMO/snapshot.py` there, and the
extraction contract is `DEMO/extraction/docgraph.py`; `docs/reference/pipeline-code/` holds
copies of both. The data is under CC BY-SA 3.0, as its source (`data/LICENSE.md`).

## Layout

```
data/
  graphs.json            catalogue of the graphs: name, file, text root, versions, counts, costs
  snapshots/*.json.gz    the graphs without vectors
  corpus/text/           the 991 minisites as text: <stem>.txt and <stem>_Chronology.txt
  corpus/manifest.json   per minisite: id, title, URL, files, sizes, epigraph, site notes
  corpus/links.json      the editors' links, with their spans in the texts
  input/                 the hand-collected pilot and development texts (pilot-v3-01 reads these)
  LICENSE.md             the data's licence (CC BY-SA 3.0)
```

Two kinds of the pipeline's files are not in this repository, and the application does not
need them: the snapshots with their vectors (attached to the pipeline's release
`corpus-final`, the two final ones since 2026-11-27 and every other graph's since 2026-12-04; a
local copy goes in `data/snapshots/full/`, ignored by git), and the
extraction outputs behind the graphs, one file per minisite (`DEMO/data/output/` there; a local
copy goes in `data/runs/`). Both are described below.

## Graph snapshots (`format: 1`)

A gzipped JSON object:

```json
{"format": 1, "exported_at": "...", "source": "local", "embeddings": false,
 "keys": {"Source": "article_id", "Entity": "key", "Predicate": "key", "Statement": "id"},
 "counts": {"Source": 60, "Entity": 1315, "Predicate": 645, "Statement": 3373, "relationships": 14259},
 "nodes": {"Source": [...], "Entity": [...], "Predicate": [...], "Statement": [...]},
 "relationships": [{"type": "ARG", "start": ["Statement", "s_dd77a593f78f"],
                    "end": ["Entity", "e_8a18ede3cd3b"], "props": {"role": "objeto", "order": 0}}, ...]}
```

Nodes are flat property maps; relationships name their ends by label and key (`keys` says
which property is the key of each label). Dates are written `{"$date": "YYYY-MM-DD"}`. Every
graph listed in `graphs.json` uses this model, triples included (they are statements with
roles `sujeto` and `objeto` only).

### `Source`: a minisite

| Property | Meaning |
|---|---|
| `article_id` | the minisite's stem, e.g. `Arturo Alessandri Palma (1868-1950)` (the key) |
| `title`, `url` | as published; the URL is the minisite's page on memoriachilena.gob.cl |
| `author`, `license` | `Memoria Chilena, Biblioteca Nacional de Chile`, `CC BY-SA 3.0` |
| `extraction_method`, `extraction_model`, `extraction_prompt`, `extracted_at`, `extraction_trace_id` | the extraction it was loaded from |
| `inventory_from_run` | for a triple run, the name of the run whose inventory it used |
| `n_units`, `n_statements_extracted`, `n_statements_loaded`, `n_statements_without_entity` | the minisite's units, its statements, those in the graph and those left out for naming no entity |
| `n_entries`, `n_entries_cited` | its inventory entries, and those a loaded statement cites (only those are aligned) |
| `judge_model`, `embed_model`, `entity_floor`, `predicate_floor`, `align_prompt_version` | what it was aligned with |
| `load_trace_id`, `loaded_at` | its load (Langfuse trace) |

The rows after `license` are the load record, written by the final aligner
(`validation-final-60` and the graphs after it); older graphs lack them. A Source also holds
`pending_predicates` while its document is being loaded, never in a finished graph.

### `Entity`

| Property | Meaning |
|---|---|
| `key` (= `id`) | `e_` plus 12 hex characters |
| `canonical_name`, `type` | name and type of the entry that created it; types PERSON, ORG, PLACE, EVENT, WORK, ROLE, OTHER |
| `aliases` | every name it was mentioned by across documents |
| `typed_aliases` | the same as `TYPE\|name` |
| `created_at` | when the load created it |
| `embedding` | full snapshots only: bge-m3 vector of its name (1024 floats) |
| `alias_embeddings` | full snapshots only, final aligner: the vectors of the names merged into it after the first, one after another (1024 floats each) |

### `Predicate`: a canonical predicate

| Property | Meaning |
|---|---|
| `key` (= `id`) | `p_` plus 12 hex characters |
| `label` | its name: the most used member (the revision's and the final aligner) or a generated label (corpus-v3-01). Two canonical predicates can share a label (3 in validation-final-60) |
| `definition`, `defined_members` | one-line definition written by a model (by the final aligner, from up to six of its statements), and how many members it covered (only on predicates with several members) |
| `members`, `member_counts` | the normalized predicates it groups, and how many statements use each |
| `n_statements`, `n_objeto` | its statements, and how many of them have an `objeto` |
| `signature`, `signature_counts` | `role→TYPE` items seen in its statements (`LITERAL` for a literal), with counts, most frequent first |
| `inverse_of` | the key of the predicate it is the converse of, when the judge said so |
| `embedding`, `member_embeddings` | full snapshots only |

Older graphs (corpus-v3-01, pilot) lack the count properties some of these list; read them
as optional.

### `Statement`

| Property | Meaning |
|---|---|
| `id` | `s_` plus 12 hex; computed from the statement as extracted and its position, so stable |
| `doc_id` | the text file it comes from: the minisite stem for the presentation, `<stem>_Chronology` for the chronology |
| `doc_part`, `unit_kind` | `presentacion` / `sentence`, or `cronologia` / `block` |
| `sentence_index` | the unit's number within its part |
| `char_start`, `char_end` | the unit's span in its text file (see "Texts and offsets") |
| `sentence` | the unit's text, an exact copy of that span |
| `predicate_text` | the predicate as written in the unit (may be absent) |
| `predicate` | the normalized predicate (infinitive, active voice) |
| `predicate_canonical`, `predicate_route`, `predicate_score` | the canonical predicate's label at load, how it was matched and the similarity |
| `n_args`, `args_json` | the arguments in order, as JSON: `{"role", "entity", "name", "type"}` for an entity (its graph key and the name as the document gave it) or `{"role", "literal"}` |
| `literal_roles`, `literal_values` | the literal arguments, as parallel lists |
| `compact` | the statement in the report's notation: `nombrar {sujeto: X, objeto: Y, atributo: "ministro"}, 1924` |
| `time_value` | the time as the model normalized it: `1924`, `1973-09-11`, `1880/1893`, `XX` (century), ... |
| `time_kind` | `date`, `year`, `period`, `century`, `unknown` (happened at some time the text does not give), `atemporal` |
| `time_precision` | `day`, `month`, `year`, `range`, `century` |
| `time_start`, `time_end` | the queryable interval (dates); absent when unknown or atemporal |
| `time_explicit` | whether the time is written in the unit itself or was inferred from context |
| `confidence`, `notes` | the model's confidence and its note on what it resolved from context |
| `anomalies` | contract violations found by the checks, as `name: detail` (kept, never dropped) |
| `extraction_method` | `document-graph` or `document-triples` |
| `extraction_model`, `extraction_trace_id`, `extracted_at` | provenance of the extraction call (Langfuse trace) |
| `load_trace_id`, `schema_version`, `pass_index` | provenance of the load; contract version 3 |

The statement's sentence is the citation. Its minisite is the `Source` it points to
(`FROM`).

### Relationships

| Type | From → to | Properties |
|---|---|---|
| `ARG` | Statement → Entity | `role`, `order` (position among the arguments); one edge per entity argument, so an entity can take part twice with different roles |
| `HAS_PREDICATE` | Statement → Predicate | none |
| `FROM` | Statement → Source | none |
| `MENTIONED_IN` | Entity → Source | the alignment decision for one inventory entry, below |

`MENTIONED_IN` holds the inventory entry as its document declared it and how it was
resolved: `name`, `type`, `forms` (how the text writes it), `description`, `known_as`,
`entry_id` (`e1`, ...), `doc_id` (the Source), `route`, `score` (similarity of the candidate
in `candidate`; with the final aligner, of its nearest name), `candidate` (the chosen or
nearest candidate's name), `reason` (the judge's reason, Spanish), `via` (how that candidate
was found: `embedding`, `name`, `known_as`, `forms`, `fuller`, `contained`, `tokens`), `anomalies`, `alignment_anomalies`, `load_trace_id`.

### Routes

- Entities: `judge:match` (the judge joined it), `judge:new` (the judge kept it apart),
  `new:below-threshold` (no candidate above the floor), `new:no-candidates`,
  `new:empty-graph`, `veto:number`, `veto:type`, `veto:complement` (a deterministic rule
  ruled out every candidate), `judge:error` (the judge failed twice: a new node). Graphs
  aligned before the revision (corpus-v3-01, pilot) also have `exact` (joined by identical
  name without the judge).
- Predicates: `exact` (the form already belongs to the cluster; with the final aligner also a
  use that goes to the form's own canonical predicate when no other is near), `judge:match`,
  `judge:new`, `judge:own` (final aligner: the judge took the use for none of the other
  candidates, and it stays in the canonical predicate its form founded), `judge:inverse`,
  `new:below-threshold`, `veto:diathesis`, `judge:error`, `new:empty-graph`.

### Anomaly names

Statements: `literal_not_in_unit`, `marker_not_in_unit`, `marker_not_normalized`,
`predicate_text_not_in_unit`, `predicate_ends_with_marker`, `predicate_not_infinitive`,
`unknown_entity_id`, `no_entity_argument`, `same_entity_twice`, `argument_shape`, `time`,
`no_anchor_in_unit`, `entity_not_in_document`, `triple_shape`. Inventory entries:
`name_not_in_document`, `form_not_in_document`, `duplicate_entity`, `duplicate_id`,
`entity_unused`, `time`. Their meaning is in `docgraph.py` (`check_statement` for
statements, `Inventory._store` for entries).

## Texts and offsets

- A statement's text file is `<text_root>/<doc_id>.txt`, where `text_root` comes from
  `graphs.json`: `data/corpus/text` for every corpus graph, `data/input` for `pilot-v3-01`.
- `char_start` and `char_end` are Python string indices (Unicode code points) into the file
  read as UTF-8 **with universal newlines**: the hand-collected files in `data/input` have
  CRLF line ends, and the offsets count them as one `\n`. Normalize `\r\n` to `\n` before
  indexing. The corpus files are LF already.
- No text has a character outside the Basic Multilingual Plane, so code points and
  JavaScript's UTF-16 indices coincide.
- Checked on 2026-11-24: `text[char_start:char_end] == sentence` for all 47,199 statements
  of corpus-v3-01, all of the 60-minisite graphs (validation-final-60 on 2026-11-25), and the
  213 of pilot-v3-01 against `data/input`. Checked on 2026-11-27 for every statement of the
  final graphs and of the evaluation's: 53,331 in corpus-final, 75,266 in
  corpus-final-triples, and 5,188, 5,188 and 7,320 in the three graphs of eval-100.

## `corpus/manifest.json`

`{"source", "license", "listing", "parsed_at", "minisites": [...]}`, one entry per minisite:
`article_id` (the site's numeric id), `title`, `listed_title`, `stem` (= the Source's
`article_id`), `url`, `files` (`narrative`, `chronology`), `narrative_chars`,
`chronology_chars`, `chronology_entries`, `links`, `epigraph` and `site_notes` (text left
out of the narrative), `sha1`.

## `corpus/links.json`

`{"<numeric article_id>": {"narrative": [...], "chronology": [...]}}`. Each link:
`start`, `end` (offsets in that part's text file), `text`, `kind`, `target`. Kinds: `ut` a
mention linked to the minisite about it (target = that minisite's numeric id), `ui` an
article inside a minisite, `od` a digitized object. Two mentions linked to the same target
name the same thing, which makes the links a free reference for alignment.

## `runs/<run>/*.json`: the extraction outputs

One file per minisite, contract version 3 (`docgraph.py`), with what the graph leaves out:

- `source`: `doc_id`, `article_id`, `title`, `author`, `url`, `license`, `parts` (each part's
  `doc_id`, `text_sha1`);
- `units`: every numbered unit (`unit_index`, `unit_kind`, `char_start`, `char_end`,
  `text`, `part`), including those with no statement;
- `inventory`: every entry (`id`, `name`, `type`, `forms`, `known_as`, `description`, `time`,
  `origin`, `anomalies`), including those no statement cites (not loaded);
- `statements`: every statement (`predicate_text`, `predicate`, `args` with `entity` ids or
  `literal`s, `time`, `confidence`, `notes`, `anomalies`, provenance), including those
  without any entity (not loaded);
- `coverage` (with `corrected`, the units a correction retry rewrote; absent in older files,
  read as none), and `run` (method, model, params with `prompt_version`, trace id, failures,
  calls with tokens and cost). `prompt_version` is `v3` (corpus-v3-01, the pilot), `v4` (the
  validation runs, whose text is the final one), `final` (runs after the freeze), and
  `triples-v4` or `triples-final` for the triple method.

The graph's statements are the subset with at least one entity. Showing a minisite with every
sentence, the ones nothing was extracted from included, needs these files.

## Volumes

| Graph | Statements | Entities | Predicates | Relationships | File |
|---|---|---|---|---|---|
| corpus-final | 53,331 | 19,531 | 5,749 | 247,902 | 20 MB (full: 311 MB) |
| corpus-final-triples | 75,266 | 19,729 | 8,986 | 312,926 | 21 MB (full: 390 MB) |
| corpus-v3-01 | 47,199 | 18,216 | 2,406 | 212,649 | 14 MB (full: 204 MB) |
| a graph of eval-100 | 5,188–7,320 | ~3,200 | 1,177–1,680 | 24,000–31,000 | 1.9–2.1 MB (full: 47–58 MB) |
| a 60-minisite graph | 3,000–4,600 | ~1,300 | 585–1,035 | 13,000–18,000 | 1.1–1.3 MB |
| pilot-v3-01 | 213 | 106 | 96 | 919 | 2 MB (with vectors) |

Aura Free holds 200,000 nodes and 400,000 relationships. corpus-final has 79,602 nodes and
247,902 relationships, corpus-final-triples 104,972 and 312,926, and corpus-v3-01 68,811
and 212,649, so each fits on its own.
