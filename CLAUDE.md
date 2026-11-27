# memoria-chilena-kg-app — notes for a coding session

This project builds the web application of the Memoria de Título "Desarrollo de un Knowledge
Graph sobre la Historia Chilena usando IA" (Félix Mella, FCFM, Universidad de Chile;
supervisor Claudio Gutiérrez): one app to explore and query the knowledge graphs built from
Memoria Chilena, with every statement traced to its exact sentence in a stored copy of the
source text. Nothing is implemented yet: `docs/BRIEF.md` says what to build. This project is
the application and nothing else.

The graphs come from the pipeline, `../memoria_titulo` (on GitHub as
`felixmella/memoria-chilena-kg`), which is finished. The evaluation of the graphs (the
labelling, the competency questions, the discrepancies) is done there, with its own tools.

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
  committee); code, comments, commits and these documents are in English.
- Every statement shown carries its source: minisite, URL, the sentence highlighted in the
  stored text, and the CC BY-SA 3.0 attribution to Memoria Chilena / Biblioteca Nacional de
  Chile. The graph and the texts are shared under the same licence.
- Provenance is computed, never generated: a statement's excerpt is a lookup by its offsets
  (`docs/DATA.md`), and an answer to a question cites statements by number and is checked.
- The app never writes to a graph: whatever runs Cypher, Neo4j's own interface included,
  runs read-only, with a timeout.
- Commit or push only when the user asks; one small reviewed change per commit. The branch is
  `main`, pushed to `origin` (https://github.com/felixmella/memoria-chilena-kg-app, private
  for now).
- Verify offline first: tests on the pilot snapshot (`data/snapshots/pilot-v3-01.json.gz`,
  213 statements) and the 60-minisite graphs before the corpus graphs (53,331 statements in
  corpus-final, 75,266 in its triples).

## The report (`informe/`), for context

- `informe/` holds the thesis report (LaTeX, Spanish) as it stood on 2026-11-27. It is here
  so that a session knows what the final submission is and where the application fits in it.
  It is not part of this repository (gitignored), and it is not this project's work: edit it
  only when asked.
- Chapter 6 (`consultas.tex`, a stub) is to describe this application. From the introduction
  to the conclusion the report may not pass 60 pages; it is at 55, which leaves chapter 6
  about five.
- Compile from `informe/` with `latexmk -pdf main.tex` (MiKTeX is installed). `\pendiente{...}`
  (red in the PDF) marks what is still missing; the final version leaves none.
