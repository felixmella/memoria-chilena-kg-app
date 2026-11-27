# memoria-chilena-kg-app

The application for exploring and querying the knowledge graphs of the Memoria de Título
"Desarrollo de un Knowledge Graph sobre la Historia Chilena usando IA" (FCFM, Universidad de
Chile), and the thesis report itself (`informe/`).

The graphs are built from Memoria Chilena by the pipeline in
[memoria-chilena-kg](https://github.com/felixmella/memoria-chilena-kg), which is finished. This
repository receives its graph snapshots as files (`data/snapshots/`, catalogued in
`data/graphs.json`) and never changes them; `docs/DATA.md` describes their format.

Nothing of the application is implemented yet. Start with `CLAUDE.md`, then
`docs/CONTEXT.md`, `docs/BRIEF.md` and `docs/DATA.md`.

| Path | What it holds |
|---|---|
| `docs/` | the brief, the data contract, the project context; `reference/` holds read-only copies of the pipeline's documents, code, queries and figures |
| `data/` | the graph snapshots and their catalogue (`graphs.json`), the corpus texts and the editors' links; the snapshots with vectors and the raw extraction runs stay local (the pipeline's repository and its release `corpus-final` have them) |
| `informe/` | the report, LaTeX (`latexmk -pdf main.tex`) |

The texts are from Memoria Chilena, Biblioteca Nacional de Chile, under CC BY-SA 3.0; the
graphs derived from them are shared under the same licence.
