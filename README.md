# memoria_app

The application for exploring and querying the knowledge graphs of the thesis "Desarrollo de
un Knowledge Graph sobre la Historia Chilena usando IA" (FCFM, Universidad de Chile), built
from Memoria Chilena by the pipeline in `../memoria_titulo`; and the thesis report itself
(`informe/`).

Nothing of the application is implemented yet. Start with `CLAUDE.md`, then
`docs/CONTEXT.md`, `docs/BRIEF.md` and `docs/DATA.md`.

| Path | What it holds |
|---|---|
| `docs/` | the brief, the data contract, the project context; `reference/` holds read-only copies of the pipeline's documents, code, queries and figures |
| `data/` | the graph snapshots and their catalogue (`graphs.json`), the corpus texts, the editors' links, the extraction runs |
| `informe/` | the report, LaTeX (`latexmk -pdf main.tex`) |

The texts are from Memoria Chilena, Biblioteca Nacional de Chile, under CC BY-SA 3.0; the
graphs derived from them are shared under the same licence.
