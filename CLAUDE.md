# Memoria de título: the application, and the report

This folder is the second project of the thesis "Desarrollo de un Knowledge Graph sobre la
Historia Chilena usando IA" (Félix Mella, FCFM, Universidad de Chile; supervisor Claudio
Gutiérrez). The first project, `../memoria_titulo`, extracts knowledge graphs from Memoria
Chilena and builds them in Neo4j. This one holds:

- **the application**: one web app to explore and query those graphs, with every statement
  traced to its exact sentence in a stored copy of the source text. It is also the
  instrument of the evaluation (labelling, competency questions). Nothing is implemented
  yet: `docs/BRIEF.md` says what to build;
- **the report** (`informe/`, LaTeX, Spanish): chapter 6 (`consultas.tex`) is written from
  this application, chapters 4 and 5 describe the frozen pipeline, chapter 7 evaluates.

Read before starting a session: `docs/CONTEXT.md` (the project in one place), then
`docs/BRIEF.md` (what to build) and `docs/DATA.md` (the data contract). `docs/reference/`
holds copies of the pipeline's documents and code as frozen on 2026-11-25 (git tag
`process-final` there), for reading only.

## The pipeline repository is read-only from here

- `../memoria_titulo` is the source of truth for every graph. Never modify it, its data, its
  containers or its git state from a session of this project.
- The graphs arrive here as snapshot files (`data/snapshots/`, catalogued in
  `data/graphs.json`). They are inputs: never edit or overwrite one. A new graph from the
  pipeline (the runs on a new sample and `corpus-final` are pending) is copied in and gets a
  catalogue entry.
- Do not connect to the pipeline's Neo4j ports: 7687 (its local source of truth), 7688 (its
  test database), 7694 to 7698 (the corpus and validation builds). This project's databases
  use their own containers and ports (7701 and up is free).

## Never spend tokens unasked

The project is budget-constrained. No paid model call (DeepInfra: chat, embeddings) without
the user's explicit go-ahead for that use. Development and tests run offline, with a fake
model client. Models are open-weight only, served by DeepInfra (`DEEPINFRA_API_KEY`) through
the OpenAI-compatible HTTP protocol; OpenAI itself is not used, and its models and
`OPENAI_*` variables must not appear. The model of the pipeline is
`deepseek-ai/DeepSeek-V4.1-Flash-1017` (USD 0.098 per million uncached input tokens, 0.0029
cached, 0.294 output) and its embeddings are `BAAI/bge-m3` (1024 dimensions). Keys live in a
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
- Commit or push only when the user asks; one small reviewed change per commit. The repository
  has no remote yet.
- Verify offline first: tests on the pilot snapshot (`data/snapshots/pilot-v3-01.json.gz`,
  213 statements) and the 60-minisite graphs before the 47,199-statement corpus.

## The report (`informe/`)

- Compile from `informe/` with `latexmk -pdf main.tex` (MiKTeX is installed).
- Chapters 1 to 3 are the author's and hold. Chapters 4 and 5 were rewritten on 2026-11-24
  for the frozen process, and brought up to date with its last review on 2026-11-25; the numbers of the final runs are marked `\pendiente{...}` (red in
  the PDF) and filled in when those runs exist. Chapter 6 is for this application, 7 for the
  evaluation, 8 for the conclusion.
- `\pendiente{}` marks what is missing; the final version redefines it to nothing.
- The original folder, `../memoria_titulo/Título_de_la_Memoria_Tesis`, is the copy as it
  stood before the rewrite; this one is the one to edit.
