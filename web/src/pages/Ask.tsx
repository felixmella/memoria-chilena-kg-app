// View 3, the questions (docs/QUESTIONS.md): a question in Spanish, answered from the graph. A
// model turns it into queries of the explorer, another writes the answer from the statements
// they select, and the application checks it (kgapp/ask.py). The page is the explorer's, with
// the answer where the explorer has its filters: the cited statements drawn in the centre, the
// detail of one on the right. The answer is what the page leads with: the drawing stays in the
// background until it, or a citation, is pointed at, or something in it is selected.
//
//   /preguntar           the box and, on request, the kept examples; with ?q= it asks that question
//   /preguntar/<id>      an answer, as it was given (its permanent link)

import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { ask, fmt, Paused } from '../api'
import AnswerPanel from '../ask/AnswerPanel'
import type { Answer, AskEvent, AskExample, AskStatus } from '../ask/types'
import Examples from '../components/Examples'
import GraphSwitch from '../components/GraphSwitch'
import EntityPanel from '../explorer/EntityPanel'
import Graph, { type Labels, type Selection } from '../explorer/Graph'
import { layout } from '../explorer/layout'
import { fontsReady } from '../explorer/measure'
import { blank } from '../explorer/query'
import StatementPanel from '../explorer/StatementPanel'
import { TYPE_NAME, type Statement } from '../explorer/types'
import { GLink, useGraph } from '../graphs'

// Questions to try where no answer is kept yet.
const TRY = [
  '¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?',
  '¿Quién fue Elena Caffarena?',
  '¿Qué relación hubo entre Gabriela Mistral y Pedro Aguirre Cerda?',
  '¿En qué año nació Pedro Lemebel?',
  '¿Qué pasó en 1891?',
]

// The answers this page has received, so that going from a question to its answer asks nothing twice.
const received = new Map<string, Answer>()
const at = (st: Statement) => st.time.start ?? st.time.end ?? '9999'
/** The explorer's order (docs/EXPLORER.md): by the year a statement sits in; within a year, by
    when its time ends, so that a day comes before its year and a year before a period that
    starts in it; the narrower first; the statements with no time last. */
const inTime = (a: Statement, b: Statement) => {
  const years = parseInt(at(a), 10) - parseInt(at(b), 10)
  if (years !== 0) return years
  const ends = (a.time.end ?? '9999-12-31').localeCompare(b.time.end ?? '9999-12-31')
  return ends !== 0 ? ends : (b.time.start ?? '').localeCompare(a.time.start ?? '')
}
const some = (n: number, one: string, many: string) => `${fmt(n)} ${n === 1 ? one : many}`

/** What the server has done so far for a question, in words. */
function Steps({ events }: { events: AskEvent[] }) {
  const read = events.find((e) => e.step === 'leer')
  const linked = events.find((e) => e.step === 'enlazar')
  const asked = [...events].reverse().find((e) => e.step === 'consultar')
  const writing = events.find((e) => e.step === 'redactar')
  const period = read && (read.from ?? read.to) !== null ? ` · ${read.from === read.to ? read.from : `${read.from ?? '…'}–${read.to ?? '…'}`}` : ''
  return (
    <ol className="ask-steps" aria-live="polite">
      <li className={read ? '' : 'now'}>
        {!read ? 'Leyendo la pregunta…'
          : read.scope === 'fuera' ? 'No es una pregunta sobre lo que el grafo contiene.'
          : read.mentions.length ? `La pregunta nombra: ${read.mentions.join(', ')}${period}` : `La pregunta no nombra ninguna entidad${period}`}
      </li>
      {read && read.scope !== 'fuera' && (
        <li className={linked ? '' : 'now'}>
          {!linked ? 'Buscando esos nombres en el grafo…'
            : linked.linked.length === 0 ? 'El grafo no tiene entidades con esos nombres.'
            : <>En el grafo: {linked.linked.map((item) => `${item.candidates[0].name} (${TYPE_NAME[item.candidates[0].type].toLowerCase()}, ${some(item.candidates[0].statements, 'afirmación', 'afirmaciones')})`).join('; ')}</>}
        </li>
      )}
      {linked && (
        <li className={asked ? '' : 'now'}>
          {!asked ? 'Planteando las consultas…' : asked.queries.length === 0 ? 'No hubo qué consultar.' : (
            <>Consultas al grafo:{asked.queries.map((q, k) => <span key={k} className="ask-step-query">{q.title} → {some(q.total, 'afirmación', 'afirmaciones')}</span>)}</>
          )}
        </li>
      )}
      {writing && <li className="now">Redactando la respuesta con {some(writing.rows, 'afirmación', 'afirmaciones')}…</li>}
    </ol>
  )
}

export default function Ask() {
  const { id } = useParams()
  const { graph, graphs, defaultName, select } = useGraph()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const [status, setStatus] = useState<AskStatus | null>(null)
  const [examples, setExamples] = useState<{ graph: string; list: AskExample[] } | null>(null)
  const [asking, setAsking] = useState<{ question: string; events: AskEvent[] } | null>(null)
  const [failure, setFailure] = useState<string | null>(null)
  const [got, setGot] = useState<{ id: string; answer?: Answer; error?: string } | null>(null)
  const [pointed, setPointed] = useState<number | null>(null)
  const [ready, setReady] = useState(false)
  const [pane, setPane] = useState<HTMLDivElement | null>(null)
  const [wide, setWide] = useState(0)
  const started = useRef<string | null>(null)

  const pathFor = (g: string, path: string) => (g === defaultName ? path : `${path}${path.includes('?') ? '&' : '?'}grafo=${encodeURIComponent(g)}`)

  useEffect(() => {
    let live = true
    ask.status().then((s) => live && setStatus(s)).catch(() => live && setStatus({ available: false, pause: null, question_chars: 300, models: {} }))
    fontsReady().then(() => live && setReady(true))
    return () => { live = false }
  }, [])
  const graphName = graph?.name
  useEffect(() => {
    if (!graphName) return
    let live = true
    ask.examples(graphName).then((list) => live && setExamples({ graph: graphName, list })).catch(() => live && setExamples({ graph: graphName, list: [] }))
    return () => { live = false }
  }, [graphName])

  // --- asking --------------------------------------------------------------------------------
  const q = id ? null : params.get('q')
  const again = params.get('nuevo') === '1'
  useEffect(() => {
    if (!q || !graphName || started.current === `${graphName}|${q}|${again}`) return
    started.current = `${graphName}|${q}|${again}`
    const abort = new AbortController()
    setFailure(null)
    setAsking({ question: q, events: [] })
    ask.question(graphName, q, again, (e) => setAsking((a) => (a ? { ...a, events: [...a.events, e] } : a)), abort.signal)
      .then((found) => {
        received.set(found.id, found)
        setAsking(null)
        // The question's own URL gives way to the answer's, so that going back does not ask again.
        navigate(pathFor(found.graph, `/preguntar/${found.id}`), { replace: true })
      })
      .catch((e: Error) => {
        if (abort.signal.aborted) return
        setAsking(null)
        // The provider refused the key: the questions are paused, which the page says as a
        // notice, not as a failure (kgapp/main.py, PAUSE).
        if (e instanceof Paused) setStatus((s) => ({ question_chars: 300, models: {}, ...s, available: false, pause: e.message }))
        else setFailure(e.message)
      })
    return () => { abort.abort(); started.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, graphName, again])
  const put = (question: string, anew = false) => {
    const text = question.trim().replace(/\s+/g, ' ')
    if (!text || !graph) return
    started.current = null
    navigate(`/preguntar?q=${encodeURIComponent(text)}&grafo=${encodeURIComponent(graph.name)}${anew ? '&nuevo=1' : ''}`)
  }
  const submit = (ev: FormEvent<HTMLFormElement>) => {
    ev.preventDefault()
    put(String(new FormData(ev.currentTarget).get('q') ?? ''))
  }

  // --- an answer -----------------------------------------------------------------------------
  useEffect(() => {
    if (!id || received.has(id)) return
    const abort = new AbortController()
    ask.answer(id, abort.signal)
      .then((answer) => { received.set(id, answer); setGot({ id, answer }) })
      .catch((e: Error) => { if (!abort.signal.aborted) setGot({ id, error: e.message }) })
    return () => abort.abort()
  }, [id])
  const answer = id ? received.get(id) ?? (got?.id === id ? got.answer ?? null : null) : null
  // An answer is of one graph: opening it selects that graph, for the links that leave from it.
  const answerGraph = answer?.graph
  useEffect(() => {
    if (answerGraph && graphName && answerGraph !== graphName && graphs.some((g) => g.name === answerGraph)) select(answerGraph)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [answerGraph, graphName])
  useEffect(() => {
    if (!pane) return
    const watch = new ResizeObserver(() => setWide(pane.clientWidth))
    watch.observe(pane)
    return () => watch.disconnect()
  }, [pane])

  const sel = params.get('sel')
  const every = params.get('ver') === 'leidas'
  const shown = useMemo(
    () => (answer ? answer.rows.filter((r) => every || r.cited).sort((a, b) => inTime(a.statements[0], b.statements[0]) || a.n - b.n) : []),
    [answer, every],
  )
  const labels = useMemo<Labels>(
    () => new Map(shown.flatMap((r) => r.statements.map((st) => [st.id, { text: String(r.n), strong: r.cited }] as const))),
    [shown],
  )
  const margin = shown.length ? 14 + String(Math.max(...shown.map((r) => r.n))).length * 7 : 0
  const lay = useMemo(
    () => (answer && ready && wide > 0 && shown.length ? layout(shown.map((r) => r.statements), answer.entities, answer.focal, Math.max(560, wide - 24), margin) : null),
    [answer, ready, wide, shown, margin],
  )

  if (!graph) return <div className="page"><p className="muted">Cargando…</p></div>

  // --- the start, and a question on its way ---------------------------------------------------
  if (!id) {
    const listed = examples?.graph === graph.name ? examples.list : null
    const cannot = status !== null && !status.available
    return (
      <div className="page ex-start ask-start">
        <header className="page-head">
          <h1>Preguntar al grafo</h1>
          <p className="lead">
            Pregunte sobre la historia y la cultura de Chile: la respuesta usa solo afirmaciones del grafo, con sus fuentes.
          </p>
        </header>
        <form className="ask-form big" onSubmit={submit}>
          <label className="panel-label" htmlFor="ask-q">Pregunta</label>
          <textarea
            id="ask-q" name="q" rows={2} maxLength={status?.question_chars ?? 300} defaultValue={q ?? ''} key={q ?? ''} autoFocus
            placeholder="Pregunte por una persona, una institución, una obra, un lugar…" disabled={asking !== null}
            onKeyDown={(ev) => { if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); ev.currentTarget.form?.requestSubmit() } }}
          />
          <button type="submit" className="btn primary" disabled={asking !== null || cannot}>Preguntar</button>
        </form>
        <div className="ex-start-graph">
          <span className="panel-label" id="graph-label">Grafo</span>
          <GraphSwitch />
        </div>
        {failure && <div className="banner error">{failure}</div>}
        {cannot && !asking && (
          <div className="banner ex-notice">
            {status?.pause ?? 'Esta instalación no tiene un modelo de lenguaje configurado: muestra solo las respuestas guardadas.'}
          </div>
        )}
        {asking ? <Steps events={asking.events} /> : (
          <>
            {listed && listed.length > 0 ? (
              <Examples name="preguntar">
                <ul className="ex-examples">
                  {listed.map((e) => (
                    <li key={e.id}><GLink to={`/preguntar/${e.id}`}>{e.question}<span>{e.inGraph ? 'respuesta guardada' : 'el grafo no lo tiene'}</span></GLink></li>
                  ))}
                </ul>
              </Examples>
            ) : listed && !cannot && (
              <Examples name="preguntar">
                <ul className="ex-examples">
                  {TRY.map((text) => <li key={text}><button type="button" className="ex-link" onClick={() => put(text)}>{text}</button></li>)}
                </ul>
              </Examples>
            )}
            <p className="muted small ask-note">
              Las preguntas y sus respuestas se guardan. <GLink to="/acerca#preguntas">¿Cómo se responde una pregunta?</GLink>
            </p>
          </>
        )}
      </div>
    )
  }

  // --- an answer ------------------------------------------------------------------------------
  if (!answer) {
    return (
      <div className="page narrow">
        {got?.id === id && got.error ? <><div className="banner error">{got.error}</div><p><GLink to="/preguntar">Hacer una pregunta</GLink></p></> : <p className="muted">Cargando…</p>}
      </div>
    )
  }
  const set = (key: string, value: string | null) => {
    const out = new URLSearchParams(params)
    if (value === null) out.delete(key)
    else out.set(key, value)
    setParams(out, { replace: true })
  }
  const selectIt = (s: Selection) => set('sel', s ? ('statement' in s ? s.statement : s.entity) : null)
  const selection: Selection = sel?.startsWith('s_') ? { statement: sel } : sel?.startsWith('e_') ? { entity: sel } : null
  const explorer = (url: string) => pathFor(answer.graph, `/explorar?${url}`)
  const rowOf = (n: number) => answer.rows.find((r) => r.n === n) ?? null
  const cited = answer.rows.filter((r) => r.cited)
  const minisites = new Set(cited.flatMap((r) => r.statements.map((st) => st.stem))).size
  const group = selection && 'statement' in selection ? shown.find((r) => r.statements.some((st) => st.id === selection.statement))?.statements ?? null : null
  const others = graphs.filter((g) => g.name !== answer.graph)
  const pointedId = pointed === null ? null : rowOf(pointed)?.statements[0].id ?? null
  return (
    <div className={`ex ask${selection ? ' with-detail' : ''}${pointed !== null ? ' pointing' : ''}`}>
      <section className="ask-side">
        <form className="ask-form" onSubmit={submit}>
          <label className="panel-label" htmlFor="ask-q">Pregunta al {graphs.find((g) => g.name === answer.graph)?.label.toLowerCase() ?? 'grafo'}</label>
          <textarea
            id="ask-q" name="q" rows={2} maxLength={status?.question_chars ?? 300} defaultValue={answer.question} key={answer.id}
            onKeyDown={(ev) => { if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); ev.currentTarget.form?.requestSubmit() } }}
          />
          <button type="submit" className="btn primary" disabled={status !== null && !status.available}>Preguntar</button>
        </form>
        {status?.pause && <div className="banner ex-notice ask-pause">{status.pause}</div>}
        <AnswerPanel
          answer={answer} explorer={explorer} onPoint={setPointed}
          onCite={(n) => { const st = rowOf(n)?.statements[0]; if (st) selectIt({ statement: st.id }) }}
          onAgain={status?.available ? () => put(answer.question, true) : null}
        />
        {others.length > 0 && answer.kind !== 'fuera' && (
          <p className="ask-other">
            {others.map((g) => (
              <Link key={g.name} to={`/preguntar?q=${encodeURIComponent(answer.question)}&grafo=${encodeURIComponent(g.name)}`}>
                Preguntar lo mismo al {g.label.toLowerCase()}
              </Link>
            ))}
          </p>
        )}
      </section>

      <section className="ex-stage">
        <header className="ex-summary ask-summary">
          <h2>
            {shown.length === 0 ? 'Ninguna afirmación'
              : every ? `Las ${fmt(shown.length)} afirmaciones que el modelo leyó`
              : cited.length === 1 ? 'La afirmación citada' : `Las ${fmt(cited.length)} afirmaciones citadas`}
          </h2>
          <p className="ex-sub">
            {shown.length > 0 && <span>{every ? 'las citadas, con su número en azul' : `de ${some(minisites, 'minisitio', 'minisitios')}`} · en orden cronológico</span>}
            {answer.rows.length > cited.length && (
              <button type="button" className="ex-link" onClick={() => set('ver', every ? null : 'leidas')}>
                {every ? 'Ver solo las citadas' : `Ver las ${fmt(answer.rows.length)} que leyó`}
              </button>
            )}
          </p>
        </header>
        <div className="ex-pane" ref={setPane}>
          {lay ? (
            <Graph
              lay={lay} entities={answer.entities} selected={selection} onSelect={selectIt} labels={labels} pointed={pointedId}
              onExplore={(entity) => navigate(explorer(`e=${entity}`))}
            >
              <p className="ex-pager">Apunte a una afirmación para leer la oración de la que proviene, o selecciónela para verla en su texto.</p>
            </Graph>
          ) : shown.length === 0 ? (
            <div className="ex-nothing">
              <p>{answer.kind === 'error' ? 'No hay afirmaciones que mostrar.' : 'Ninguna afirmación del grafo responde esta pregunta.'}</p>
              {answer.focal.length > 0 && (
                <p className="muted small">
                  El grafo sí tiene a{' '}
                  {answer.focal.map((k, i) => (
                    <span key={k}>{i > 0 && ' y a '}<Link to={explorer(`e=${k}`)}>{answer.entities[k]?.name ?? k}</Link></span>
                  ))}: puede ver lo que dice de {answer.focal.length > 1 ? 'cada una' : 'ella'} en el explorador.
                </p>
              )}
            </div>
          ) : (
            <p className="ex-waiting muted">Cargando…</p>
          )}
        </div>
      </section>

      {selection && ('statement' in selection ? (
        <StatementPanel
          graph={answer.graph} id={selection.statement} group={group} entities={answer.entities}
          onEntity={(k) => selectIt({ entity: k })} onPredicate={(k) => navigate(explorer(`p=${k}`))}
          onSource={(stem) => navigate(explorer(`fuente=${encodeURIComponent(stem)}&sel=${selection.statement}`))} onClose={() => selectIt(null)}
        />
      ) : (
        <EntityPanel
          graph={answer.graph} entity={selection.entity} query={blank()} named={null}
          inView={shown.filter((r) => r.statements[0].args.some((a) => 'entity' in a && a.entity === selection.entity)).length}
          onExplore={(k) => navigate(explorer(`e=${k}`))} onAdd={(k) => navigate(explorer(`e=${k}`))}
          onPair={(a, b) => navigate(explorer(`e=${a}&e=${b}`))} onSelect={(k) => selectIt({ entity: k })} onClose={() => selectIt(null)}
        />
      ))}
    </div>
  )
}
