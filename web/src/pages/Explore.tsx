// View 2, the explorer (docs/EXPLORER.md): the statements that a set of filters selects, drawn
// as a chronology that is a graph. The query is the page's URL; the server answers it with
// read-only Cypher (kgapp/explorer.py); the drawing is laid out and drawn here (explorer/).

import { useEffect, useMemo, useRef, useState } from 'react'
import { Navigate, useParams, useSearchParams } from 'react-router'
import { api, fmt } from '../api'
import Examples from '../components/Examples'
import GraphSwitch from '../components/GraphSwitch'
import EntityPanel from '../explorer/EntityPanel'
import EntitySearch from '../explorer/EntitySearch'
import Filters from '../explorer/Filters'
import { foldSame } from '../explorer/fold'
import Graph, { type Selection } from '../explorer/Graph'
import Histogram from '../explorer/Histogram'
import HowToRead from '../explorer/HowToRead'
import { layout } from '../explorer/layout'
import { fontsReady } from '../explorer/measure'
import { apiQuery, blank, isEmpty, MAX_ENTITIES, periodText, readQuery, timed, titleOf, writeQuery, type Query } from '../explorer/query'
import StatementPanel from '../explorer/StatementPanel'
import { sitsAt, yearOf } from '../explorer/time'
import type { EntityRef, Explored, Statement } from '../explorer/types'
import { GLink, useGraph, useGraphPath } from '../graphs'

// Examples that show the kinds of question. Entities and predicates are named by their keys,
// which the two corpus graphs share.
const PAC = 'e_e76a6a4ae998'
const EXAMPLES: [string, string, Partial<Query>][] = [
  ['Pedro Aguirre Cerda', 'una vida armada desde decenas de minisitios', { entities: [{ key: PAC, role: null }] }],
  ['Gabriela Mistral y Pedro Aguirre Cerda', 'lo que el corpus dice de ambos', { entities: [{ key: 'e_0aaf67b5ace7', role: null }, { key: PAC, role: null }] }],
  ['Quién nombró a quién, 1920–1940', 'un predicado y un período', { predicates: ['p_aba1c00c537a'], from: 1920, to: 1940 }],
  ['Quiénes estudiaron en el Instituto Nacional', 'una entidad en un rol', { entities: [{ key: 'e_e49fbc1d0dc7', role: 'en' }], predicates: ['p_1d4d6c819a82'] }],
  ['1891', 'un año, en todos los minisitios', { from: 1891, to: 1891 }],
  ['El minisitio de Pedro Aguirre Cerda', 'el grafo de un texto', { sources: ['Pedro Aguirre Cerda (1879-1941)'] }],
  ['Neruda en la década de 1920', 'una entidad y un período', { entities: [{ key: 'e_c6f79bb3d074', role: null }], from: 1920, to: 1929 }],
  ['Hechos con tres o más participantes sobre el Frente Popular', 'lo que una tripleta no puede contener', { entities: [{ key: 'e_fefa0102d749', role: null }], nary: true }],
]

/** A result: what one query gave on one graph, as far as it has been asked for. */
type Result = {
  key: string
  head: Explored                          // the first part: the totals, the lists, what the query names
  statements: Statement[]
  entities: Record<string, EntityRef>
  next: number | null
}

function useFontsReady() {
  const [ready, setReady] = useState(false)
  useEffect(() => {
    let live = true
    fontsReady().then(() => live && setReady(true))
    return () => { live = false }
  }, [])
  return ready
}

export default function Explore() {
  const { graph, status } = useGraph()
  const [params, setParams] = useSearchParams()
  const query = useMemo(() => readQuery(params), [params])
  const qs = apiQuery(query)
  const empty = isEmpty(query)
  const sel = params.get('sel')
  const selection: Selection = sel?.startsWith('s_') ? { statement: sel } : sel?.startsWith('e_') ? { entity: sel } : null

  const [result, setResult] = useState<Result | null>(null)
  const [failure, setFailure] = useState<{ key: string; message: string } | null>(null)
  const [adding, setAdding] = useState(false)
  const [help, setHelp] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const ready = useFontsReady()
  const key = graph ? `${graph.name}?${qs}` : null

  // The statement a link names may be far down a long result: the first answer goes on asking
  // for parts until it is there (within reason). The selection is read when the query is asked.
  const wanted = selection && 'statement' in selection ? selection.statement : null
  const wantedAtFetch = useRef(wanted)
  const clean = useRef<(gone: Explored['missing']) => void>(() => {})
  const escape = useRef<() => void>(() => {})
  useEffect(() => {
    if (!graph || key === null) return
    const abort = new AbortController()
    const ask = async () => {
      const head = await api.explore(graph.name, qs, 0, abort.signal)
      let { statements, entities, next } = head
      const want = wantedAtFetch.current
      while (want && next !== null && next < 720 && !statements.some((st) => st.id === want)) {
        const part = await api.explore(graph.name, qs, next, abort.signal)
        statements = [...statements, ...part.statements]
        entities = { ...entities, ...part.entities }
        next = part.next
      }
      setResult({ key, head, statements, entities, next })
      setFailure(null)
      // What the query names and this graph does not have (an entity of the other graph, say)
      // is taken out of the URL, and said.
      const gone = head.missing
      const n = gone.entities.length + gone.predicates.length + gone.sources.length
      if (n > 0) {
        const what = [
          gone.entities.length && (gone.entities.length > 1 ? 'entidades' : 'una entidad'),
          gone.predicates.length && (gone.predicates.length > 1 ? 'predicados' : 'un predicado'),
          gone.sources.length && (gone.sources.length > 1 ? 'minisitios' : 'un minisitio'),
        ].filter(Boolean).join(' y ')
        setNotice(`Este grafo no tiene ${what} de la consulta: se ${n > 1 ? 'quitaron' : 'quitó'}.`)
        clean.current(gone)
      }
    }
    ask().catch((e: Error) => { if (!abort.signal.aborted) setFailure({ key, message: e.message }) })
    return () => abort.abort()
  }, [graph, key, qs])
  const fresh = result?.key === key ? result : null
  const failed = failure?.key === key ? failure.message : null

  // --- moving: every change is a new URL ------------------------------------------------------
  const go = (next: Query, selected: string | null = null) => {
    const out = writeQuery(next, params)
    out.delete('sel')
    if (selected) out.set('sel', selected)
    setHelp(false)
    setParams(out)
  }
  const change = (patch: Partial<Query>) => go({ ...query, ...patch })
  const select = (s: Selection) => {
    const out = new URLSearchParams(params)
    if (s) out.set('sel', 'statement' in s ? s.statement : s.entity)
    else out.delete('sel')
    setHelp(false)
    setParams(out, { replace: true })
  }
  const explore = (entity: string) => go({ ...blank(), entities: [{ key: entity, role: null }] })
  const add = (entity: string) => {
    if (query.entities.some((x) => x.key === entity) || query.entities.length >= MAX_ENTITIES) select({ entity })
    else go({ ...query, entities: [...query.entities, { key: entity, role: null }], any: false })
  }

  // Kept current for the answer of a query, which may arrive after the page has moved on.
  useEffect(() => {
    wantedAtFetch.current = wanted
    clean.current = (gone) => {
      const next: Query = {
        ...query, entities: query.entities.filter((x) => !gone.entities.includes(x.key)),
        predicates: query.predicates.filter((k) => !gone.predicates.includes(k)),
        sources: query.sources.filter((s) => !gone.sources.includes(s)),
      }
      setParams(writeQuery(next, params), { replace: true })
    }
    escape.current = () => { setHelp(false); if (selection) select(null) }
  })
  // Escape closes the detail, the card or the legend (a field keeps the key for itself).
  useEffect(() => {
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape' && !(ev.target as Element | null)?.closest?.('input, select, textarea')) escape.current()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  // --- the rest of a long result --------------------------------------------------------------
  const more = () => {
    if (!graph || !fresh || fresh.next === null || adding) return
    setAdding(true)
    api.explore(graph.name, qs, fresh.next)
      .then((part) => setResult((r) => (r && r.key === fresh.key
        ? { ...r, statements: [...r.statements, ...part.statements], entities: { ...r.entities, ...part.entities }, next: part.next }
        : r)))
      .catch((e: Error) => setFailure({ key: fresh.key, message: e.message }))
      .finally(() => setAdding(false))
  }

  // --- the drawing ----------------------------------------------------------------------------
  // The pane of the drawing, measured whenever it appears or changes size: the layout fits it.
  const [pane, setPane] = useState<HTMLDivElement | null>(null)
  const [wide, setWide] = useState(0)
  const panel = !empty && (selection !== null || help)
  useEffect(() => {
    if (!pane) return
    const watch = new ResizeObserver(() => setWide(pane.clientWidth))
    watch.observe(pane)
    return () => watch.disconnect()
  }, [pane])
  const shown = empty ? null : result            // the previous result stays, dimmed, while the next comes
  const groups = useMemo(() => (shown ? foldSame(shown.statements) : []), [shown])
  const focal = useMemo(() => (shown ? shown.head.query.entities.map((e) => e.key) : []), [shown])
  const lay = useMemo(
    () => (shown && ready && wide > 0 && groups.length ? layout(groups, shown.entities, focal, Math.max(560, wide - 24)) : null),
    [shown, ready, wide, groups, focal],
  )
  const withGraph = useGraphPath()

  if (!graph) return <div className="page"><p className="muted">Cargando…</p></div>
  const offline = status !== null && !status.online

  // --- the start page -------------------------------------------------------------------------
  if (empty) {
    const all = fresh?.head
    return (
      <div className="page ex-start">
        <header className="page-head">
          <h1>Explorar el grafo</h1>
          <p className="lead">
            Busque una persona, una institución, una obra o un lugar y vea sus afirmaciones en orden cronológico, con sus
            fuentes.
          </p>
        </header>
        {(offline || failed) && (
          <div className="banner error">La base de datos de «{graph.label}» no responde{failed ? `: ${failed}` : '.'}</div>
        )}
        <EntitySearch
          big autoFocus graph={graph.name} placeholder="Buscar una persona, institución, obra, lugar…"
          onPick={(e) => explore(e.key)} onText={(text) => go({ ...blank(), text })}
        />
        <div className="ex-start-graph">
          <span className="panel-label" id="graph-label">Grafo</span>
          <GraphSwitch />
        </div>
        <Examples name="explorar">
          <ul className="ex-examples">
            {EXAMPLES.map(([title, note, patch]) => (
              <li key={title}>
                <GLink to={`/explorar?${writeQuery({ ...blank(), ...patch })}`}>{title}<span>{note}</span></GLink>
              </li>
            ))}
          </ul>
        </Examples>
        {all?.histogram && all.histogram.length > 0 && (
          <>
            <h2>O elija un período</h2>
            <Histogram data={all.histogram} from={null} to={null} onPeriod={(from, to) => change({ from, to })} />
            <p className="muted small">
              Las {fmt((all.total ?? 0) - (all.undated ?? 0))} afirmaciones con fecha del grafo, en el tiempo. Arrastre sobre el
              gráfico para elegir un período.
            </p>
          </>
        )}
      </div>
    )
  }

  // --- a result -------------------------------------------------------------------------------
  const head = shown?.head ?? null
  const total = head?.total ?? 0
  const statementGroup = wanted && lay ? lay.rows.find((r) => r.all.some((st) => st.id === wanted))?.all ?? null : null
  const entityKey = selection && 'entity' in selection ? selection.entity : null
  const lastDated = [...(shown?.statements ?? [])].reverse().find((st) => st.tier === 'periodo')
  const drawn = shown?.statements.length ?? 0
  return (
    <div className={`ex${panel ? ' with-detail' : ''}${fresh ? '' : ' loading'}`}>
      <Filters graph={graph.name} query={query} data={head} onChange={change} onReset={() => go(blank())} onEntity={(k) => select({ entity: k })} />
      <section className="ex-stage">
        <header className="ex-summary">
          <h1>{titleOf(query, head?.query ?? null)}</h1>
          <p className="ex-sub">
            {head && (
              <span>
                {total === 0 ? 'Ninguna afirmación' : `${fmt(total)} ${total === 1 ? 'afirmación' : 'afirmaciones'} de ${fmt(head.minisites ?? 0)} ${head.minisites === 1 ? 'minisitio' : 'minisitios'}`}
                {total > 0 && timed(query) && (head.wider ?? 0) > 0 && ` · ${fmt(head.in_period ?? 0)} de ${periodText(query)} y ${fmt(head.wider ?? 0)} de períodos más amplios`}
                {total > 0 && !timed(query) && head.years && ` · ${head.years[0] === head.years[1] ? head.years[0] : `${head.years[0]}–${head.years[1]}`}`}
                {total > 0 && !timed(query) && (head.undated ?? 0) > 0 && ` · ${fmt(head.undated ?? 0)} sin fecha`}
              </span>
            )}
            {timed(query) && <button type="button" className="ex-link" onClick={() => change({ from: null, to: null })}>Ver todo el período</button>}
            {total > 0 && <button type="button" className="ex-link" onClick={() => { setHelp(!help || selection !== null); if (selection) select(null) }}>¿Cómo se lee?</button>}
          </p>
          {head?.histogram && <Histogram data={head.histogram} from={query.from} to={query.to} onPeriod={(from, to) => change({ from, to })} />}
        </header>
        {(offline || failed) && (
          <div className="banner error ex-banner">{failed ?? `La base de datos de «${graph.label}» no responde.`}</div>
        )}
        {notice && (
          <div className="banner ex-banner ex-notice">
            {notice} <button type="button" className="ex-link" onClick={() => setNotice(null)}>Entendido</button>
          </div>
        )}
        <div className="ex-pane" ref={setPane}>
          {lay && shown ? (
            <Graph lay={lay} entities={shown.entities} selected={selection} onSelect={select} onExplore={explore}>
              <p className="ex-pager">
                {fresh && fresh.next !== null ? (
                  <>
                    Hasta aquí, las primeras {fmt(drawn)} de {fmt(total)} afirmaciones
                    {lastDated && sitsAt(lastDated.time) ? ` (hasta ${yearOf(sitsAt(lastDated.time)!)})` : ''}.{' '}
                    <button type="button" className="btn small" disabled={adding} onClick={more}>{adding ? 'Cargando…' : 'Mostrar las siguientes'}</button>
                  </>
                ) : (
                  `${fmt(total)} ${total === 1 ? 'afirmación' : 'afirmaciones'}`
                )}
              </p>
            </Graph>
          ) : head && total === 0 ? (
            <div className="ex-nothing">
              <p>Ninguna afirmación cumple todos los filtros. Quite alguno para ampliar la búsqueda.</p>
              {head.bridges && head.bridges.length > 0 && head.query.entities.length === 2 && (
                <>
                  <h2>
                    {head.query.entities[0].name} y {head.query.entities[1].name} no comparten ninguna afirmación. Las conectan:
                  </h2>
                  <ul className="ex-examples">
                    {head.bridges.map((b) => (
                      <li key={b.key}>
                        <GLink to={`/explorar?${writeQuery({ ...blank(), entities: [...query.entities.map((x) => ({ key: x.key, role: null })), { key: b.key, role: null }] })}`}>
                          {b.name}
                          <span>{fmt(b.a)} con {head.query.entities[0].name} · {fmt(b.b)} con {head.query.entities[1].name}</span>
                        </GLink>
                      </li>
                    ))}
                  </ul>
                  <p className="muted small">
                    O vea las afirmaciones de{' '}
                    <a href={withGraph(`/explorar?${writeQuery({ ...blank(), entities: query.entities, any: true })}`)}>cualquiera de las dos</a>.
                  </p>
                </>
              )}
            </div>
          ) : (
            !failed && <p className="ex-waiting muted">Cargando…</p>
          )}
        </div>
      </section>
      {panel && (
        wanted ? (
          <StatementPanel
            graph={graph.name} id={wanted} group={statementGroup} entities={shown?.entities ?? {}}
            onEntity={(k) => select({ entity: k })} onPredicate={(k) => change({ predicates: [k] })}
            onSource={(stem) => go({ ...blank(), sources: [stem] }, wanted)} onClose={() => select(null)}
          />
        ) : entityKey ? (
          <EntityPanel
            graph={graph.name} entity={entityKey} query={query} named={head?.query ?? null}
            inView={shown ? shown.statements.filter((st) => st.args.some((a) => 'entity' in a && a.entity === entityKey)).length : null}
            onExplore={explore} onAdd={add} onSelect={(k) => select({ entity: k })} onClose={() => select(null)}
            onPair={(a, b) => go({ ...blank(), entities: [{ key: a, role: null }, { key: b, role: null }] })}
          />
        ) : (
          <HowToRead onClose={() => setHelp(false)} />
        )
      )}
    </div>
  )
}

/** /afirmacion/<id>: the permanent link of a statement opens it selected in the graph of its
    minisite, where it stands among what the same text says. */
export function StatementLink() {
  const { id = '' } = useParams()
  const { graph } = useGraph()
  const withGraph = useGraphPath()
  const [found, setFound] = useState<{ id: string; stem?: string; error?: string } | null>(null)
  const name = graph?.name
  useEffect(() => {
    if (!name) return
    let live = true
    api.statement(name, id)
      .then((st) => live && setFound({ id, stem: st.source.stem }))
      .catch((e: Error) => live && setFound({ id, error: e.message }))
    return () => { live = false }
  }, [name, id])
  const here = found?.id === id ? found : null
  if (here?.stem) return <Navigate replace to={withGraph(`/explorar?fuente=${encodeURIComponent(here.stem)}&sel=${encodeURIComponent(id)}`)} />
  return (
    <div className="page narrow">
      {here?.error ? <div className="banner error">{here.error}</div> : <p className="muted">Cargando…</p>}
    </div>
  )
}
