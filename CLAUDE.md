# Memoria de título: the application, and the report

This folder is the second project of the thesis "Desarrollo de un Knowledge Graph sobre la
Historia Chilena usando IA" (Félix Mella, FCFM, Universidad de Chile; supervisor Claudio
Gutiérrez). The first project, `../memoria_titulo` (on GitHub as
`felixmella/memoria-chilena-kg`, finished), extracts knowledge graphs from Memoria Chilena
and builds them in Neo4j. This one (on GitHub as `felixmella/memoria-chilena-kg-app`) holds:

- **the application**: one web app to explore and query those graphs, with every statement
  traced to its exact sentence in a stored copy of the source text. It is also the
  instrument of the evaluation (labelling, competency questions). Nothing is implemented
  yet: `docs/BRIEF.md` says what to build;
- **the report** (`informe/`, LaTeX, Spanish): chapter 6 (`consultas.tex`) is written from
  this application, chapters 4 and 5 describe the frozen pipeline, chapter 7 evaluates.

Read before starting a session: `docs/CONTEXT.md` (the project in one place), then
`docs/BRIEF.md` (what to build) and `docs/DATA.md` (the data contract). `docs/reference/`
holds copies of the pipeline's documents and code, for reading only: the process as frozen
on 2026-11-25 (git tag `process-final` there), and the documents as they stood after the
final runs on 2026-11-27 (git tag `corpus-final`), with the evaluation and its outcome.

## The pipeline repository is read-only from here

- `../memoria_titulo` is the source of truth for every graph. Never modify it, its data, its
  containers or its git state from a session of this project.
- The graphs arrive here as snapshot files (`data/snapshots/`, catalogued in
  `data/graphs.json`). They are inputs: never edit or overwrite one. A new graph from the
  pipeline is copied in and gets a catalogue entry. Every graph the pipeline built is here
  since 2026-11-27, the final ones included: `corpus-final` and `corpus-final-triples`, and
  the three graphs of the evaluation sample eval-100. The pipeline plans no further graph.
- Do not connect to the pipeline's Neo4j ports: 7684 to 7700 (its local source of truth on
  7687, its test database on 7688, and the containers of its builds). This project's
  databases use their own containers and ports (7701 and up is free).

## Never spend tokens unasked

The project is budget-constrained. No paid model call (DeepInfra: chat, embeddings) without
the user's explicit go-ahead for that use. Development and tests run offline, with a fake
model client. Models are open-weight only, served by DeepInfra (`DEEPINFRA_API_KEY`) through
the OpenAI-compatible HTTP protocol; OpenAI itself is not used, and its models and
`OPENAI_*` variables must not appear. `deepseek-ai/DeepSeek-V4.1-Flash-1017` (USD 0.098
per million uncached input tokens, 0.0029 cached, 0.294 output) judges the alignment of every
graph, extracted every graph before the evaluation, and is the model of this application's
brief. The final graphs and the evaluation's were extracted by `zai-org/GLM-5.3-Flash`,
chosen in the evaluation. The embeddings are `BAAI/bge-m3` (1024 dimensions). Keys live in a
gitignored `.env`; `.env.example` lists the names.

## Conventions

- The user interface is in Spanish (its readers are Chilean historians and the thesis
  committee); code, comments, commits and these documents are in English; the report is
  Spanish.
- Every statement shown carries its source: minisite, URL, the sentence highlighted in the
  stored text, and the CC BY-SA 3.0 attribution to Memoria Chilena / Biblioteca Nacional de
  Chile. The graph and the texts are shared under the same licence.
- Provenance is computed, never generated: a statement's excerpt is a lookup by its offsets
  (`docs/DATA.md`), and an answer to a question cites statements by number and is checked.
- The Cypher console runs read transactions only, with a timeout and a row limit.
- Commit or push only when the user asks; one small reviewed change per commit. The branch is
  `main`, pushed to `origin` (https://github.com/felixmella/memoria-chilena-kg-app, private
  for now).
- Verify offline first: tests on the pilot snapshot (`data/snapshots/pilot-v3-01.json.gz`,
  213 statements) and the 60-minisite graphs before the corpus graphs (53,331 statements in
  corpus-final, 75,266 in its triples).

## The report (`informe/`)

- Compile from `informe/` with `latexmk -pdf main.tex` (MiKTeX is installed).
- Chapters 1 to 3 are the author's and hold; only what chapter 1 and the abstract
  (`main.tex`) say about the process, the evaluation and the document's structure was
  brought up to date (2026-11-26).
- Chapters 4 and 5 describe the frozen process (rewritten on 2026-11-24 and 2026-11-25). On
  2026-11-26 they were cut to the process as it stands, and how it got there (the pilot, the
  first corpus build, the revision) moved to annexes B and C.
- Chapter 6 (`consultas.tex`) is for this application: a stub until the app exists.
- Chapter 7 (`evaluacion.tex`) is the evaluation and chapter 8 (`conclu.tex`) the
  conclusion, drafted on 2026-11-26 from the runs on eval-100 and completed on 2026-11-27
  with the two corpus graphs. Their numbers come from the pipeline's
  `../memoria_titulo/DEMO/data/output/EXPERIMENTS.md`.
- Annexes: A the instructions to the models, B the development of the extraction, C that of
  the construction, D the evaluation's complete results and how to reproduce them.
- From the introduction to the conclusion the report may not pass 60 pages; the annexes have
  no limit. On 2026-11-27 it was at 55, with chapter 6 a stub, which leaves chapter 6 about
  five pages. Detail that does not fit goes to an annex.
- `\pendiente{...}` (red in the PDF) marks what is missing: the application (chapter 6), the
  labelling, the competency questions, the classification of discrepancies, and the reading
  of the names held by several entities. `\falta` (a red question mark) is a table cell still
  to fill; none is left since 2026-11-27. `%% DRAFT` and `%% NOTE`
  comments are notes to the author. The final version leaves none of either macro, and
  redefines `\pendiente` to nothing as a safeguard.
- The informal check of the chosen extraction model (section 7.2, annex D) was read by the
  coding assistant, an LLM, and the text says so: it is not the labelling of section 7.7.
- In `../memoria_titulo`, `Título_de_la_Memoria_Tesis_v1` is the author's earlier draft,
  which settled on the document graph before the freeze, and `informe` is a copy of this
  folder as of commit `ec3f8fa`. Both are untracked there and for reading only; this folder
  is the one to edit.
