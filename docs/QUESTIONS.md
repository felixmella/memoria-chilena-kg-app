# Questions in natural language (view 3): design, and how it is built

Designed on 2026-11-29, in the session the author set aside for it, from the brief given that
day; the author read the design, answered its ten choices and asked for it to be built, and it
was built that evening: `http://localhost:8080/preguntar`. This document says what the view is
and why, what was measured on the way (a prototype, then a comparison of models, then the built
view), what was tried and set aside, the author's decisions, and where each part lives in the
code.

## See it

The app, running (README.md): **Preguntar**. Its start page offers, under "Ver ejemplos",
questions whose answers are kept in the repository (`config/ask_examples/`), so they open
without a model and without a key.

| Screenshot (`docs/questions/sketches/`) | What it shows |
|---|---|
| `00-inicio.png` | the start page: a box, the graph, the kept examples (opened) |
| `01-un-hecho-con-roles.png` | «¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?» on the final graph: one statement holds who, whom and to what |
| `02-el-mismo-en-tripletas.png` | the same question on the triple graph: «…no indica quién lo nombró en ese cargo» |
| `03-dos-entidades.png` | what the graph says of Gabriela Mistral and Pedro Aguirre Cerda together |
| `04-dos-versiones.png` | two sources date one birth differently: the answer gives both |
| `05-una-lista.png` | a list over a period: who received a prize in the 1950s |
| `06-un-periodo.png` | a year with no entity: 1891, from 407 statements |
| `07-dos-pasos-y-como-se-respondio.png` | a question that needs an intermediate answer, with "¿Cómo se respondió?" open |
| `08-una-cita-seleccionada.png` | a citation selected: the statement's detail, its sentence in the stored text |
| `09-no-esta-en-el-grafo.png` | a false premise: what the application says when nothing is found |
| `10-lo-que-leyo.png` | every statement the model read, the cited ones numbered in blue |
| `11-al-apuntar-a-una-cita.png` | pointing at a citation lights its row; pointing at the row shows the sentence |
| `12-quien-fue.png` | «¿Quién fue Salvador Allende?»: a life in a paragraph, each fact a row of the drawing |

`.venv/Scripts/python docs/questions/shoot.py` takes them again from the running app (kept
answers only: no model call); `--out informe/imagenes --scale 2` takes them for the report. To
ask from the command line (a paid call, about USD 0.0004):

```
.venv/Scripts/python -m kgapp.ask "¿Dónde murió Balmaceda?"
```

## The brief, and the gap to close

The author's brief: questions in natural language, answered in natural language, by something
that makes real use of the graph's structure and shows how the graph went into the answer; not
one model call with a prompt. Designed for the final graph, with its statements of any number
of participants, each with a role; the triple graph must then need little or nothing.

The two usual ways of putting a model in front of a graph, both in the report's state of the
art, each fail this graph in their own way:

| Usual way | Why not here |
|---|---|
| **Text to Cypher**: the model writes the query. | The graph has an open vocabulary: 5,749 canonical predicates (3,587 used once) and 412 roles. A model cannot know that the laureates of a prize are the `sujeto` of «recibir» (88 statements), the `a` of «otorgar» (25) and the `objeto` of «galardonar» (20), or which of eight «Junta de Gobierno» is meant. A query that is slightly wrong returns nothing, and "nothing" reads as "the graph does not say". |
| **Retrieval of text** (RAG): the nearest passages go to the model. | The graph becomes an index to the texts, and the answer comes from prose. The thesis built the graph to be queried itself; and nearness of text does not use roles, time or the alignment of entities. |

What this design does instead: **the model operates the explorer**. It turns the question into
the explorer's own filters, choosing only among what the graph offers (its entities, their
roles, their predicates); the server runs them; a model writes the answer from the statements
they select, in the report's notation, citing each by number; and the application checks what
it wrote. Everything shown is something view 2 can open: a query is a URL of the explorer, a
citation is a row of its drawing, a row leads to its sentence in the stored text.

## How a question is answered

Six steps, three of them a model call. The example is the first sketch, as the prototype ran it.

```
question ─► 1 leer ─► 2 enlazar ─► 3 consultar ─► 4 recuperar ─► 5 redactar ─► 6 comprobar ─► answer
            model      graph        model  ▲         graph          model         code
                                           └── again, when a step needs the result of another (at most 3 rounds)
```

**1. Leer** (model). What the question names, its period, its kind; nothing else. The model is
told not to answer, and not to replace a description by the name it believes is meant («el
autor de *Martín Rivas*» gives «Martín Rivas», not an author): the graph resolves that, in
step 3. It also says when the text is no question about facts (a greeting, an instruction).

```json
{"ambito": "grafo", "menciones": ["Pedro Aguirre Cerda", "ministro del Interior"],
 "desde": null, "hasta": null, "tipo": "hecho"}
```

**2. Enlazar** (graph, no model). Each mention becomes up to four candidate entities, by the
explorer's own search (`explorer.search`: any name, without accents, the entity the graph says
most about first), then by a form some minisite writes («la Mistral»: the index on
`MENTIONED_IN.forms`), then by a name spelt almost like it. The first two candidates come with
their **profile**: in which roles the entity takes part, in which predicates, with whom.

```
[E1] Pedro Aguirre Cerda · persona · 125 afirmaciones en 43 minisitios · 1879–1950 · «Parlamentario chileno que pidió nombrar a Gabriela Mistral directora en Los Andes; luego presidente de Chile.»
     perfil: sujeto (80): asumir 5, morir 5, desempeñarse 4, encabezar 3, nombrar 3, ser candidato 3, …; objeto (…): elegir 5, apoyar 5, nombrar 3, …
     aparece con: Frente Popular 16, Gabriela Mistral 8, Chile 6, Carlos Ibáñez del Campo 5, …
[E4] Ministro del Interior · cargo · 29 afirmaciones en 18 minisitios · 1826–1988 · «Cargo ministerial chileno ocupado por…»
     perfil: atributo (24): nombrar 15, designar 3, ser 2, asumir, desempeñarse, encabezar, …; objeto (2): desempeñar, ocupar; …
     aparece con: José Manuel Balmaceda 4, Arturo Alessandri Palma 3, Emiliano Figueroa 3, …
```

**3. Consultar** (model). The question as one to three queries of the explorer, written with
what step 2 offered: entities by their handle, each in any role or one; predicates as the
profile names them; a period; one or two words of the sentence, for what is usually a literal
(a post, a trade); the type of a participant. This is where a name is told from its namesakes
(by type, years and description), and where the pattern of the question is fixed:

```json
{"consultas": [{"entidades": [{"id": "E1", "rol": "objeto"}, {"id": "E4", "rol": "atributo"}],
                "modo": "todas", "predicados": ["nombrar", "designar"], "desde": null, "hasta": null,
                "palabras": "", "tipo_participante": null}], "ver_antes": false}
```

Read in the report's notation, that is the question as a statement with a hole:
`nombrar {sujeto: ¿?, objeto: Pedro Aguirre Cerda, atributo: Ministro del Interior}`. With
`ver_antes` the model asks to see a result before going on: «¿qué otras obras escribió el autor
de *Martín Rivas*?» first asks who wrote it, sees `escribir {sujeto: Alberto Blest Gana, objeto:
Martín Rivas}`, and then asks for what Blest Gana published (sketch `07`).

**4. Recuperar** (graph, no model). Each query is run by `kgapp/explorer.py`, as planned and
then **wider**, because a model that fixes a role or a predicate can be wrong and a passive
sentence has no subject:

| Level | What it drops | In the example |
|---|---|---|
| como se planteó | nothing | 1 statement |
| sin fijar los roles | the roles | 1 |
| sin exigir las palabras | the words of the sentence | (none were asked) |
| todo lo de estas entidades | predicates, words, type: only the entities and the period | 2 |

A verb becomes canonical predicates through their label («nombrar» also finds «nombrar
director») or through a member that carries weight in them (five statements, or one in twenty:
«obtener» is in «recibir», but «recibir estudios», used once, does not bring «estudiar»). The
first level that finds anything is the query's **own**; wider levels add at most 30 rows of
context. Identical statements fold into one row, as in the explorer. The writer reads at most
120 rows; where a level does not fit, the rows nearest to the question's words and the ones
most sources repeat stay. A query with no predicate and no words, which is what «quién fue
Allende» or «qué pasó en 1973» become, takes its rows across time instead, the best of each
decade in turn, so that a life is read from its beginning to its end and not only where the
texts say most. A query that found nothing until it became "everything about these entities"
reads only the 40 nearest rows, to say what there is.

**5. Redactar** (model). The writer receives the question and the numbered rows, in the
report's notation with the time and the minisite, and nothing else: no sentence of the source,
no description, no memory of its own. Counts go with them only where a question can need them
(a list, a quantity, a period, a result that did not fit), labelled as the query's:

```
Consulta 1: Pedro Aguirre Cerda (objeto) y Ministro del Interior (atributo) · «nombrar» o «designar» o «nombrar director».
[1] nombrar {sujeto: Arturo Alessandri Palma, objeto: Pedro Aguirre Cerda, atributo: Ministro del Interior}, 1924 — «Pedro Aguirre Cerda (1879-1941)»
Otras afirmaciones de las mismas entidades, como contexto (1 de 2):
[2] desempeñarse como ministro del Interior en el gobierno {sujeto: Pedro Aguirre Cerda, atributo: Ministro del Interior, en: Arturo Alessandri Palma}, 1920 — «Pedro Aguirre Cerda (1879-1941)»
```

Its rules: only what the rows say; a citation after every fact; two versions of one fact are
both given, each with its source; a premise the rows do not hold is said; a count is the
database's and cites its query (`[C1]`); if the rows do not answer, one sentence saying so.

> Arturo Alessandri Palma nombró a Pedro Aguirre Cerda ministro del Interior en 1924 [1]. Otra
> fuente señala que Aguirre Cerda se desempeñó como ministro del Interior en el gobierno de
> Alessandri en 1920 [2].

**6. Comprobar** (code). What the application can compute about the text, without a model:

| Check | What happens |
|---|---|
| Every `[n]` is a row that was read, every `[C1]` a query that was counted | any other is taken out of the text, and counted |
| Every sentence that states something of its own cites (a year, or a name that neither the question nor the cited rows give) | the sentence is marked |
| The years and names of a sentence are in the rows it cites; the numbers it gives for a query are the database's | the sentence is marked, with what was not found |
| No word that the stored texts do not use is one letter away from a word the model was given | an answer that looks miscopied («ministro del Interio») is written once more, and the better one kept |

The sentence of each cited statement is then a lookup by its offsets, as everywhere in the app:
provenance is computed, never generated.

When no query finds a statement, **no model writes**: the application says what it looked for
(«El grafo no tiene ninguna afirmación en que participen a la vez Vicente Huidobro y Premio
Nobel de Literatura») and, for two entities, the entities that join them, as the explorer does.

## The page

![A citation selected](questions/sketches/08-una-cita-seleccionada.png)

The page is the explorer's, with the answer where the explorer has its filters: the model set
the filters, and wrote what they found.

- **Left: the question and its answer.** The question; the answer, with each citation as a
  small number, and the page's headline: a blue rule beside it, larger text, the page's
  heading, and the focus when it arrives (2026-12-02: shown to an audience, the drawing beside
  it drew the eye first); one line on what the answer is (written by a language model from so many
  statements; its citations checked); then **"Lo que se consultó en el grafo"**, always in
  sight: each query in the explorer's words, how many statements it selects, and "Ver en el
  explorador", which opens exactly that query. This is how the graph's part in the answer
  shows without being asked. A query that had to be widened says so.
- **Centre: the cited statements, drawn** as view 2 draws them: a chronology that is a graph,
  whoever acts on the left, every other participant on its edge with its role, the entities of
  the question as coloured lanes, the number of each citation beside its row. "Ver las N que
  leyó" draws every row the model read, the cited ones marked (`10`). It stays faded, behind
  the answer, until it or a citation is pointed at or something in it is selected: the drawing
  is the explorer's, which has it as its own subject.
- **Right: the detail** of a statement, the explorer's own panel: the sentence in its stored
  text, the minisite, the licence, the roles, the other sentences that state the same fact.
- **Pointing** at a citation lights its row; pointing at a row shows its sentences (`11`);
  selecting either opens the detail (`08`). An entity opens its card.
- **"¿Cómo se respondió?"**, for whoever asks (`07`): what the question names and which
  namesakes were set aside; the queries and their widening; how many statements were read and
  cited and what the check found; each model call with its model, tokens and time; the cost.
- **A marked sentence** (a fact that is not in what it cites) is underlined in the answer, and
  the line under the answer says how many there are.
- **While it works**, the steps appear as they finish (the entities after a second, the
  queries after two, the answer after three or four), so the wait is the explanation.
- **Each answer is kept, with a permanent link** (`/preguntar/<id>`): it opens the answer as it
  was given, without a model call; it can be cited in the report. The same question on the same
  graph (its words, whatever their case, accents and punctuation) gives the kept answer, with
  "Preguntar de nuevo" for whoever wants another.
- **The start** (`/preguntar`): a box, the graph, and example questions whose answers are kept
  in the repository, so that a visitor sees real answers at once, a deployment without a key
  still shows the view, and the browser tests need no model. `/preguntar?q=…` asks a question.
  Since 2026-12-01 (the author's decision) the examples are behind "Ver ejemplos" and the box's
  placeholder names no question: shown at once, they steered a first visit towards their kind.
  The note under them says only that the questions are kept, with the link to how one is
  answered (Acerca), and the lead is one sentence.
- **The other graph**: "Preguntar lo mismo al grafo de tripletas", under the answer. `01` and
  `02` are the thesis's comparison, made by a question.
- **Width**: three columns from 1,500 px (460, the drawing, 372); narrower ones below, all
  three kept, since an answer is read against the sentence of what it cites; one column below
  1,000 px.

## What the prototype measured (2026-11-29)

`docs/questions/prototype/` is the pipeline as the design session wrote it, before the app had
any of it: `ask.py`, `prompts.py`, `llm.py` (the calls, with a ledger), `questions.json`,
`run_all.py`, `experiments.py`, `runs/` (every run of every pass, with each call's input and
output), `trace.py`. It is kept as the record of that session; the app imports none of it, and
`kgapp/ask.py` is what it became.

**The questions.** 35 development questions, written in this session to cover the kinds of
question and the ways they go wrong: by role (4), a fact (7, among them lower case without
accents, «la Mistral», a misspelt name), a life or a timeline (4), two entities (3), a
discrepancy (1), aggregates (2), a period or a class without any entity (2), two steps (2),
ambiguous names (2), causes and consequences (2), what the graph does not have or a false
premise (3), and what is no question for the graph (3). They were used to tune the prompts and
the retrieval over four passes, so what they give is not a measure of the view: **the report's
competency questions, which the author writes before looking at the graph, remain its fair test.**

**The final pass** (`runs/final/`, 2026-11-29, corpus-final):

| | |
|---|---|
| Answers written by the model / by the application alone | 29 / 6 |
| Model calls per question | 2.8 on average: three as a rule, four with an intermediate step |
| Time per question | 3.2 s on average (median 3.0, longest 6.3), nearly all of it the model calls |
| Cost per question | USD 0.00035 on average (highest 0.0008): about 2,900 questions per dollar |
| Leer: tokens in + out, time | 688 (640 cached) + 42, 0.7 s |
| Consultar | 1,998 (1,935 cached) + 90, 1.0 s |
| Redactar | 3,279 + 187, 1.5 s |
| Rows the writer read / cited | 42 on average (at most 120) / 10.7 (at most 27) |
| Citations of a row that was not read / sentences marked / answers written again | 0 / 0 / 0 |
| Queries answered by a wider level / questions with a second round of queries | 1 of 34 / 2 |

Read one by one, all 35 got the kind of answer intended (a cited answer, both versions of a
discrepancy, or a plain "the graph does not have it"); in the first pass about 28 did. Beyond the
computed checks, the facts of each answer were not verified against the sentences: that is what
the competency questions are for. What the passes between them fixed, each now a rule above: a query narrowed by words of the sentence to nothing
(«¿qué cargos diplomáticos tuvo Pablo Neruda?» answered "no está", with 23 statements about
his consulates in the graph); a verb that brought an unrelated predicate through a member used
once; a question with no entity widened into noise; counts with no source; counts recited
where nobody asked; "the graph does not mention X" said of a graph of which the model read 40
rows; an answer cut at the token limit.

**Is the planning step worth its call?** Measured without a call (`experiments.py naive`): a
retrieval that skips step 3 (the likeliest entity of each mention, its statements, the 120
nearest to the question's words) would have read 74% of the 276 rows the answers of the third
pass cite, and missed at least one cited row in 11 of 29 answers: the wrong «Junta de
Gobierno», a class with no entity («revistas»), both questions in two steps, Neruda's 610
statements. And it reads up to 120 rows where the plan reads 39 on average.

**The model that writes.** `deepseek-ai/DeepSeek-V4.1-Flash-1017`, the brief's model, misspells
now and then from some point of an answer on, as the pipeline found (`EXPERIMENTS.md`):
«ministro del Interio», «Lastrria», «afirmasiones», in 3 of some 80 answers it wrote in that
session. In a mention that is harmless (the search forgives it); in an answer shown to a reader
it is not. The same 29 contexts written by `zai-org/GLM-5.3-Flash`, the model the evaluation
chose for extraction, had none. The comparison below took this further.

**The triple graph** (`runs/triples/`), with nothing changed:

| «¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?» | |
|---|---|
| Final graph | «Arturo Alessandri Palma nombró a Pedro Aguirre Cerda ministro del Interior en 1924 [1].» from `nombrar {sujeto: Arturo Alessandri Palma, objeto: Pedro Aguirre Cerda, atributo: Ministro del Interior}, 1924` |
| Triple graph | «El grafo no contiene quién nombró a Pedro Aguirre Cerda ministro del Interior; solo registra que fue designado en ese cargo en 1924 [1]…» from `ser designado {sujeto: Pedro Aguirre Cerda, objeto: Ministro del Interior}, 1924`. The triple `designar {sujeto: Arturo Alessandri Palma, objeto: Pedro Aguirre Cerda}, 1924` was among the rows read, and nothing says it is the same fact |

«¿A quiénes nombró Pedro Aguirre Cerda en algún cargo?» gives the six appointments with their
posts on the final graph, and on the triple graph the people, with «las afirmaciones no indican
los cargos». The roles the plan asks for do not exist there, and the widening absorbs it.

That session spent USD 0.060 on 408 calls (`prototype/ledger.jsonl`).

## Which model for which step (2026-11-29)

The author's doubt: a design made with one model fits that model, and DeepSeek V4.1 Flash is not
the best there is. So each step was given to several open models of DeepInfra, the other two
steps held fixed, on the app's own pipeline (`docs/questions/models/compare.py`, runs and ledger
beside it), over 45 development questions: the 35 of the design session and ten general ones of
the kind a visitor types first («quien fue allende», «pablo neruda», «háblame de la Guerra del
Pacífico»), added at the author's request (`docs/questions/questions.json`).

**Reading** does not tell the models apart: of 45 questions, DeepSeek V4.1 Flash, DeepSeek V4
Flash and Gemma 4 31B read 45 as the reference does, Mistral Small 3.2 and Qwen 3.8 Flash 44,
GLM-5.3-Flash 43, and every miss is the same harmless one (taking «¿quién ganó el Mundial de
2010?» for no question of the graph's). They take 0.6 to 1.7 s.

**Planning** does. The reading held fixed, each model plans; the measure is how many of the
statements that the reference answers cite its queries make the writer read:

| Planner (thinking off) | Cited rows read | Rows read | Time | Cost of 43 questions |
|---|---|---|---|---|
| DeepSeek V4.1 Flash | 98% | 56 | 0.9 s | USD 0.005 |
| DeepSeek V4 Flash | 96% | 57 | 2.0 s | 0.007 |
| Qwen 3.8 Flash | 95% | 54 | 2.3 s | 0.009 |
| GLM-5.3-Flash | 92% | 52 | 1.0 s | 0.007 |
| Gemma 4 31B (turbo) | 91% | 54 | 2.7 s | 0.008 |
| Mistral Small 3.2 | 79% | 52 | 4.1 s | 0.007 |

The reference answers were written from DeepSeek V4.1 Flash's own plans, which favours it; the
gaps of the last two are real all the same (neither takes the second step of a question in two
steps). **Thinking** does not help: DeepSeek V4.1 Flash with `reasoning_effort: low`, on the
twelve hardest questions, made the writer read the same 137 of 141 cited rows, in 7.0 s
instead of 1.1 and with ten times the output.

**Writing**: reading and plan held fixed, each model writes the same 27 contexts.

| Writer | Answers with a sentence the check marks | Words | Time | Cost of 27 answers |
|---|---|---|---|---|
| GLM-5.3-Flash | 1 | 122 | 1.9 s | USD 0.013 |
| DeepSeek V4.1 Flash | 0 | 111 | 1.8 s | 0.011 |
| DeepSeek V4 Flash | 0 | 88 | 2.5 s | 0.012 |
| Gemma 4 31B (turbo) | 0 | 117 | 4.7 s | 0.013 |
| Qwen 3.8 Flash | 3 | 93 | 3.6 s | 0.015 |

No model cited a row it had not read, none failed, and none misspelt in this round. What the
table cannot show was read: GLM-5.3-Flash and DeepSeek V4.1 Flash are the exact ones (the
Congress that *elected* Allende on 24 October and *ratified* him on the 26th; each version of a
discrepancy with its minisite); DeepSeek V4 Flash and Qwen 3.8 Flash blur such things («lo
ratificó el 24 de octubre… y fue ratificado nuevamente el 26»), and Qwen adds what its rows do
not say («ejerció como diplomático en Asia y Europa»), which the check marks. A thinking writer
(GLM-5.3-Flash, `low`) hardly thinks and writes the same. A mid-priced one (`zai-org/GLM-5.2`,
eight contexts) took 6.6 s and USD 0.003 an answer, eight times as much, wrote no better and
ignored the limit of length.

**So**: DeepSeek V4.1 Flash reads and plans (the best planner, the fastest and the cheapest),
GLM-5.3-Flash writes (as exact, and with no misspelling in some 130 answers so far), thinking
off in all three. It is `config/app.json`, section `ask`: another model for a step is one line.
The comparison cost USD 0.154.

**The built view on the 45 questions** (`docs/questions/runs/built/`, `pass.py`): all 45 got
the kind of answer expected of them (39 written by the model, 6 said by the application), in
3.2 s on average (longest 5.0) and USD 0.00033 a question (highest 0.0009, a life read from 120
rows); no citation of a row that was not read, and two answers with a marked sentence. The
general questions read well: «pablo neruda» is a life in a paragraph with its twenty-odd rows,
and «¿quién fue el primer presidente de Chile?», which names no entity, finds
`elegir {objeto: Manuel Blanco Encalada, atributo: Presidente de la República}, 1826` by the
words of its sentence. As before, this is tuning, not evaluation.

In all, the two sessions spent about USD 0.24: 0.06 the design, 0.15 the comparison of models,
0.03 the built view's passes and its example answers.

## What the graph said

Measured on corpus-final (2026-11-29), these shaped the design:

| Fact | Consequence |
|---|---|
| A statement in the report's notation is 90 characters on average (90% under 134); its sentence, 184 | a hundred statements are some 3,000 tokens, USD 0.0005 to read: the notation is the context |
| About 18,700 of the 19,531 entities take part in 20 statements or fewer; 34 in more than 150; 5 in more than 400 (Chile 2,053, Santiago 1,409, Pablo Neruda 610) | for nearly every entity, everything fits and the query only says what matters most; narrowing is for the few that people ask about most |
| One relation is spread over predicates and roles: the laureates of the Premio Nacional de Literatura are `sujeto` of «recibir» (88), `a` of «otorgar» (25), `objeto` of «galardonar» (20), `objeto` of «reconocer» (8) | a pattern too exact loses most of an answer: the model chooses several predicates from the entity's profile, roles are fixed only when the question fixes them, and the server widens |
| The canonical predicates gather what a question's verb means: «recibir» holds recibir (691), obtener (344), ganar (33); «morir» holds morir (667), fallecer (273), suicidarse (24) | "¿dónde murió Balmaceda?" finds «suicidarse» without anyone asking for it: the pipeline's canonicalization is the retrieval's recall |
| A profile is short: 84 pairs of role and predicate for Pedro Aguirre Cerda's 125 statements, 284 for Pablo Neruda's 610 | the model can be shown what an entity does before it asks, in a few hundred tokens |
| Posts are often literals (169 of 398 «nombrar» with an `atributo`), and the standard analyzer does not stem Spanish | words of the sentence are a filter of their own, few and optional, dropped first when a query finds nothing |
| The forms minisites write name entities by how often: «Allende» is Salvador Allende in 7 mentions, three others in 5; «la revista» is 49 entities | a surname finds its likeliest bearer, the model sees the others with their years, and common nouns are not mentions |
| 255 names are held by several entities of one type (8 «Junta de Gobierno», 3 «Martín Rivas») | candidates go to the model with type, years and description; what it set aside is shown |
| The explorer answers a query in 25 to 170 ms | widening is three more queries, asked at once: it costs nothing a visitor feels |

## Tried and set aside

- **The model writes Cypher.** Above: an open vocabulary, and an empty result that cannot be
  told from an absent fact. Here the model never writes a query: it fills the explorer's
  filters with values the graph gave it, the server checks every one, and what a visitor types
  reaches the database only as parameters, as in view 2.
- **One call: the entity's statements and the question.** It is the brief's first outline and
  it answers most questions about a small entity. It fails on what makes the graph worth
  asking: a namesake, a class with no entity, a question in two steps, an entity with six
  hundred statements (the measure above).
- **An agent that calls tools until it is done.** The same steps, with the model deciding how
  many. A fixed sequence costs a known amount (three calls, at most five), can be tested step
  by step with a fake client, and explains itself in one line of the report. The one freedom
  kept is `ver_antes`, bounded to three rounds.
- **The source's sentences in the writer's context.** They would answer more (a sentence says
  more than its statement) and the citations would still hold. But the answer would then come
  from the texts with the graph as their index, which is what the report says of GraphRAG, and
  an extraction error would hide behind good prose. The writer reads statements; the reader
  sees each sentence beside its statement, and can tell.
- **Vectors.** Not needed so far: names are found by the full-text index, verbs by the
  canonical predicates, and nothing of the development questions was missed for lack of them. The first
  thing they would buy is the nearest statements of a hub entity for a question no predicate
  names; embedding the 53,331 statements would cost about USD 0.02 once and one call per
  question. Kept for when the competency questions show a miss.
- **The model resolving a description from memory** («el autor de *Martín Rivas*» → a name).
  A wrong guess would be answered with valid citations about the wrong person. The graph
  resolves it, in a second round.
- **A second model as judge of the answer.** It doubles the cost to produce another opinion.
  The checks here are computed and say exactly what they checked; they do not catch a sentence
  that joins two rows wrongly, and the page puts the rows beside the answer for that.
- **The answer streamed word by word.** The answer is checked whole before it is shown; what
  is shown while waiting is the steps.
- **Counting by the model.** "¿Cuántas personas recibieron el premio?" has no exact answer in
  a graph where one prize is told by several sentences and a statement also names jurors. The
  database counts what it can (149 statements of 67 minisites, 62 different people taking part
  in them), the writer says what that number is and is not, and the explorer lists them.

## Limits

- **It answers what statements say.** A question whose answer is in a sentence but not in its
  statement gets "el grafo no registra…" with the nearest statements, and the sentence is one
  click away. That is the graph's coverage, shown as it is.
- **The checks are lexical.** A year or a name that is not in the cited rows is caught; a wrong
  pairing of two cited rows is not.
- **Two steps, not five.** Three rounds of queries at most, three queries each.
- **An entity that was never merged** («Presidente de la República» is two entities) answers
  by halves unless the model takes both, which it can (up to three, "cualquiera").
- **The same question can get another answer**: the models are not repeatable even at
  temperature 0 (the plan for «¿quién nombró…?» came out as one query in one pass and two in
  another). Hence the kept answer and its link.
- **It depends on a provider**: models, prices and their quirks change. The models are
  configuration, the prompts are files, and a pass over the development questions costs two
  cents.

## How it is built

The architecture is the app's: the server answers from the read-only databases, the frontend
draws with the explorer's components. One new dependency of neither: the model is called with
httpx, which the server already had.

### Server

| Module | What it holds |
|---|---|
| `kgapp/llm.py` | the model client: chat completions over HTTP to DeepInfra (`DEEPINFRA_API_KEY`) or to `LLM_BASE_URL`; each model's parameters from `config/app.json`; an answer by JSON schema, asked for once more when it is cut or is not JSON; the cost as DeepInfra reports it; `Fake`, a client that answers from a function, for the tests |
| `kgapp/ask_prompts.py` | the three prompts and the schemas of their answers; `VERSION` |
| `kgapp/ask.py` | the six steps: `link`, `profile`, `clean_reading` and `clean_plan` (a model's answer reduced to what it may hold), `resolve_predicates`, `run_query` (the levels), `select`, `context`, `check`, `nothing_found`; `answer`, which yields each step as it finishes and last the answer; `python -m kgapp.ask` |
| `kgapp/explorer.py` | two additions: `selection` (what a query selects, for a reader of statements: totals, who takes part most, how many different entities of each type, the statements, the entities that join two that share nothing) and `as_url` (a query as its page of the explorer) |
| `kgapp/asklog.py` | the log (SQLite, `var/ask.sqlite` or under `KG_VAR`, gitignored): every answer with its trace (the plan of each round, every call with what was sent and what came back); the answer of a question already asked; the examples of the repository; the limits; `python -m kgapp.asklog [--export FILE]` |
| `kgapp/texts.py` | `vocabulary`: the words of the stored texts, read once at start-up |

| Route | Returns |
|---|---|
| `GET /api/ask` | whether a model is configured, the length a question may have, the models |
| `GET /api/graphs/{graph}/ask/examples` | the questions whose answers are kept in the repository |
| `POST /api/graphs/{graph}/ask` `{question, again}` | one JSON object per line: each step as it finishes, and last the answer. The kept answer, at once, when there is one and `again` is not set |
| `GET /api/answers/{id}` | a kept answer |

These are the only routes that write, and they write to the log, never to a graph. An answer is
kept for its question, its graph, the models and the prompts' version, so changing any of them
asks again.

**What a visitor can spend.** There is no budget in the app: the author's decision is that a
demonstration runs on a key whose own limit is the budget. The limits keep one visitor or one
script from emptying it (`config/app.json`, `ask.limits`): a question of at most 300
characters; per visitor, 4 questions a minute and 30 an hour; for everyone together, 20 a
minute; 4 answered at once. A question answered from what is kept counts for nothing. One
question is at most five model calls of bounded size (USD 0.002 at the very most; 0.0003 as a
rule). When the provider refuses the key (401, 402, 403: not active, or out of balance), the
questions pause (since 2026-12-02, the author's request: the limit running out is the plan, not
a fault, and should not read as one). The page says so as a notice, in the app's blue and not
as an error or an answer, with no permanent link: the access to the service of language
models ended or ran out and is to be renewed, and the kept answers and the rest of the site
are there. For ten minutes nothing is asked of the provider and the button is off; then the
next question tries again, so a balance renewed on the same key takes over by itself; a new
key goes into `.env`, and the app, started again, takes it at once. The server's log says what
to renew, and the question log keeps the attempt (kind `pausa`).

**What a question can do.** It reaches a model only as the text of a user message. What the
first model returns is cut to a reading (up to six names of 80 characters, two years, one of
six kinds); what the second returns, to queries whose entities must be among those the graph
offered, whose predicates must be the graph's, and whose words pass through the same filter as
the explorer's search; every value reaches the database as a parameter of the explorer's fixed
Cypher. What the third returns is shown as text, its citations checked. No model has a tool,
and none sees anything that is not public.

### Frontend

`web/src/pages/Ask.tsx` (the start, a question on its way, an answer), `web/src/ask/`
(`AnswerPanel.tsx`: the text with its citations, what was asked of the graph, how it was
answered; `types.ts`), and the styles under their own heading in `styles.css` (`ask-`). The
drawing, the detail of a statement and the card of an entity are the explorer's, which learned
two things: `layout` leaves a margin for a label per row and `Graph` draws it and lights the
row of a statement pointed at from outside (`labels`, `pointed`); and the name of a lane is
written towards the side it has room on.

### Tests

- **Offline** (`tests/test_ask.py`, 39): the client against a made-up endpoint (parameters,
  JSON, a second try, whose a refusal is); a reading and a plan reduced to what they may hold;
  verbs to predicates; the choice of rows (folding, own before context, the budget, a life
  across its decades); every rule of the check; the log, the examples and the limits; the
  API's refusals, and a kept answer given without a model.
- **On the pilot's database** (`tests/test_ask_db.py`, 10), with a model that answers from a
  script: linking by name, by a name almost like it, not at all; a planned query against the
  explorer's own answer, and its widening; the whole of it (a citation of a row not read taken
  out, a year with no citation marked, the writer sent statements and no sentence, every
  sentence its span in the stored text); two steps; nothing found, so no model writes; a model
  that fails; the API streaming, keeping and giving again, and the visitor's limit.
- **In the browser** (`tests/test_ui.py`, 6 of its 27), on the kept examples only: the start
  page; from a citation to its row, to its detail, to its sentence in the reader; a query
  opened in the explorer, which finds as many statements as the answer said; every row the
  model read; what the application says when the graph has no answer; the same question on the
  other graph.

No test makes a paid call. `docs/questions/pass.py` does, on purpose: the development questions
through the built pipeline, about USD 0.02.

### Not built

- **A mirror of the log to Langfuse.** `prototype/trace.py` sent one run as OpenTelemetry over
  HTTP with the keys of `.env`, and Langfuse accepted it (its older ingestion endpoint answers
  410; how the fields show there was not looked at). The app's log is its own file.
  `.env.example` names Langfuse's address `LANGFUSE_BASE_URL`.
- **The evaluation**: the competency questions asked through this view on each graph, which
  the log's export records; it is part of the thesis's evaluation. The view's section of the
  report's chapter 6 was written that evening at the author's request, briefly, and annex E's
  part on it on 2026-11-30 (the steps, the page, the choice of models, what was measured, the
  limits).
- The runs of the design session's intermediate passes (`prototype/runs/pass*`) are not in the
  repository: its final pass and the triples' are.

## The author's decisions (2026-11-29)

The design listed ten choices. The answers:

1. **The writer reads statements, not sentences, and nothing from memory.** Kept: the graph's
   structure is the whole project.
2. **Which models.** Not settled by the design: the author asked for the open models to be
   tried, thinking included. Done above; DeepSeek V4.1 Flash reads and plans, GLM-5.3-Flash
   writes.
3. **The layout**: left to the design. The answer in the place of the filters, the cited
   statements drawn in the centre.
4. **What was asked of the graph is always in sight.** Kept.
5. **One question at a time, no conversation.** Kept.
6. **A count is the database's.** Kept, and not to be dwelt on: nobody knows yet which "how
   many" will be asked.
7. **When nothing is found the application speaks.** Kept.
8. **Example answers kept in the repository.** Kept.
9. **No daily budget**: a deployment gets a key that stops at a dollar. What the app does is
   keep a visitor or a script from spending it (above).
10. **The questions are kept.** Kept; the start page says so.

The author also found the design simple, and that it may be what works best here: the view is
there to show the graph, and whoever wants a full account of a life will look elsewhere.

Choices made while building, the author's to change:

- A question with no predicate reads its rows across time, a few of each decade.
- A sentence that states a year without citing is marked, even if the year is in rows cited
  elsewhere in the answer.
- On a laptop screen the three columns narrow and all stay, where the explorer hides its
  filters.
- The other graph is a link under the answer, not the graph switch: an answer is of one graph.
- The example answers are eight on the final graph and three on the triple graph.

## Later, if wanted

A follow-up question that keeps the entities of the answer before it; vectors over the
statements, if the competency questions show a miss; a mirror of the log to Langfuse; the pattern of a query written in the
report's notation with its hole (`nombrar {sujeto: ¿?, objeto: …}`) beside the explorer's
words; the participant that answers highlighted in each row; a question asked from the
explorer about the view in sight ("resumir esta vista"); the answer on the two graphs side by
side on one screen; the log as a table for the evaluation.
