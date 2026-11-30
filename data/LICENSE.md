# Licence of the data

The data in this folder is derived from [Memoria Chilena](https://www.memoriachilena.gob.cl/),
the site of the Biblioteca Nacional de Chile, whose texts are published under the Creative
Commons Attribution-ShareAlike 3.0 Unported licence (CC BY-SA 3.0). It is shared under the
same licence: <https://creativecommons.org/licenses/by-sa/3.0/>.

It covers:

- `corpus/` and `input/`: the texts of the minisites, as collected, with their manifest and
  the editors' links;
- `snapshots/`: the knowledge graphs, whose statements keep their source sentences;
- `graphs.json`: the catalogue of the graphs.

Outside this folder, the same licence covers what quotes these texts and graphs: the example
answers in `config/ask_examples/`, the recorded questions, answers and model calls under
`docs/questions/`, and the screenshots under `docs/explorer/sketches/` and
`docs/questions/sketches/`. The data downloaded from the application (`/api/downloads/`) is
this same data, under this licence.

**Attribution.** Source texts: Memoria Chilena, Biblioteca Nacional de Chile, CC BY-SA 3.0.
The graphs are an adaptation by Félix Mella (2026), built by the pipeline in
[memoria-chilena-kg](https://github.com/felixmella/memoria-chilena-kg). Every statement in the
graphs keeps the URL of its minisite, and the application shows it with the attribution.

This is an independent academic project: it is not a site of Memoria Chilena or of the
Biblioteca Nacional de Chile.

The code of this repository is under the MIT licence (`../LICENSE`).
