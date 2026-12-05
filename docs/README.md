# The project's record

These are the documents the application was built with, kept as its record. The repository
[README](../README.md) is the overview and says how to run it. Read these for why the
application is the way it is: what it had to do, what was checked and measured, the designs of
its two views without a query language, the alternatives set aside, and the author's decisions.

They were written for the working sessions as the work went on, between 24 and 30 November
2026 (with notes of 1 December), so each
speaks in the present tense of its day; where one plans something, `PLAN.md`
says what came of it. The dates in them name the day something was written, measured or
decided. The report some of them mention is the thesis report, written alongside them:
it is not part of this repository, and its numbering has changed since.

| Document | What it holds | Written |
|---|---|---|
| [`BRIEF.md`](BRIEF.md) | What the application had to be: its users, its principles, the three views as first outlined, the recommended architecture, the order of work and what "done" means. Notes say how the built views answered it. | 2026-11-24, kept up to date to 2026-11-30 |
| [`PLAN.md`](PLAN.md) | What was checked before building (that the three views are feasible, and how Neo4j's own interface was made to work inside the app, read-only), what was built, the author's decisions, what a public deployment needs, and what remains. | 2026-11-27 to 30, noted on 2026-12-01 |
| [`EXPLORER.md`](EXPLORER.md) | View 2, the explorer: the design (a chronology that is a graph), what the graph said that shaped it, the filters, the interaction, what was tried and set aside, the author's decisions, how it is built and tested. | 2026-11-29, its start page noted on 2026-12-01 |
| [`QUESTIONS.md`](QUESTIONS.md) | View 3, the questions in natural language: the design (a model operates the explorer), the six steps, what a prototype measured, the comparison of open models for each step, the limits, the author's decisions, how it is built and tested. | 2026-11-29, its start page noted on 2026-12-01 |
| [`CONTEXT.md`](CONTEXT.md) | The project in one place: the thesis, the pipeline that built the graphs, the graph model, the graphs, what their builds showed, the evaluation, the report, and a glossary of the report's terms. | 2026-11-24 to 30 |
| [`DATA.md`](DATA.md) | The data contract: what the application reads, exactly as the pipeline writes it (snapshots, texts and offsets, the manifest, the editors' links, the extraction outputs). | 2026-11-24 to 27 |

The folders hold what those documents refer to:

| Folder | What it holds |
|---|---|
| [`explorer/`](explorer/) | The explorer's screenshots (`sketches/`), and `shoot.py`, which takes them and print-size figures from the running app; the prototype the design was worked out on (`prototype/`: `build.py` writes it as a single page that holds the whole graph, about 10 MB and not committed; the app imports none of it). |
| [`questions/`](questions/) | The 45 development questions (`questions.json`); the runs of the built view on them (`runs/built/`, made by `pass.py`); the comparison of models (`models/`: `compare.py`, every call it made and its ledger); the screenshots (`sketches/`, by `shoot.py`, from the example answers only); the design session's prototype (`prototype/`, with its final runs and ledger; the app imports none of it). |
| [`reference/`](reference/) | Copies, for reading, of the pipeline's documents (`pipeline/`), some of its code (`pipeline-code/`), its showcase queries, its static explorer and two figures, as they stood at its git tags `process-final` (2026-11-25) and `corpus-final` (2026-11-27): the material the application was built against. The originals are in [memoria-kg](https://github.com/felixmella/memoria-kg). |

`pass.py`, `models/compare.py` and the prototype's `run_all.py` call paid models (a DeepInfra
key in `.env`); what they spent is in their ledgers, about USD 0.24 in all. The screenshot
scripts open only the answers kept in the repository and call no model.

The order in which they matter: `BRIEF.md` (what was asked), `PLAN.md` (what was built and
decided), then `EXPLORER.md` and `QUESTIONS.md`, one for each view designed in its own session;
`CONTEXT.md` and `DATA.md` for the graphs they read.
