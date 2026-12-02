// View 1: Neo4j's own Browser on the selected graph, read-only, framed in the app.
//
// The Browser is served by the app server at /neo4j/<graph>/browser/ (same origin as this
// page). Being same-origin, this page can:
// - hand it its connection before it loads (it keeps the live one in sessionStorage, which a
//   same-origin frame shares with this page), so it connects without asking for a password;
// - preset the captions that make the graph's structure readable (stored in localStorage);
// - put an example query into its editor, through the `seteditorvalue` event it listens to.
// These rely on the Browser bundled with neo4j:5.26.30 (docker-compose.yml pins it). If a
// later Browser ignores them, it still works: it asks to connect (user neo4j, no password),
// shows its default captions, and the examples can be copied.

import { useEffect, useMemo, useRef, useState } from 'react'
import { api, type Example, type GraphInfo } from '../api'
import GraphSwitch from '../components/GraphSwitch'
import { useGraph } from '../graphs'

const STYLE_VERSION = '2'
const STYLE_MARK = 'kgapp.browserStyle'

// Entity by name, Statement by its predicate, ARG by role: a statement then reads as the
// structure of its sentence.
const GRAPH_STYLING = {
  nodeStyles: {
    Entity: { captions: [{ type: 'property', captionKey: 'canonical_name' }], color: '#4C8EDA', size: 40 },
    Statement: { captions: [{ type: 'property', captionKey: 'predicate' }], color: '#F2C14E', size: 36 },
    Predicate: { captions: [{ type: 'property', captionKey: 'label' }], color: '#C990C0', size: 32 },
    Source: { captions: [{ type: 'property', captionKey: 'title' }], color: '#8DCC93', size: 44 },
  },
  relStyles: {
    ARG: { captions: [{ type: 'property', captionKey: 'role' }] },
    FROM: {},
    HAS_PREDICATE: {},
    MENTIONED_IN: { captions: [{ type: 'property', captionKey: 'route' }] },
  },
  stylingPriorityOrder: ['Statement', 'Entity', 'Predicate', 'Source'],
}

function seedStyling(force = false) {
  try {
    if (!force && localStorage.getItem(STYLE_MARK) === STYLE_VERSION) return
    // The Browser persists each part of its state JSON-encoded (redux-persist).
    localStorage.setItem(
      'nx.v1.nx.graphStyling',
      JSON.stringify({
        nodeStyles: JSON.stringify(GRAPH_STYLING.nodeStyles),
        relStyles: JSON.stringify(GRAPH_STYLING.relStyles),
        stylingPriorityOrder: JSON.stringify(GRAPH_STYLING.stylingPriorityOrder),
        _persist: JSON.stringify({ version: 1, rehydrated: true }),
      }),
    )
    localStorage.setItem(STYLE_MARK, STYLE_VERSION)
  } catch {
    /* storage unavailable: the Browser keeps its default captions */
  }
}

// On start the Browser reconnects by itself when its active saved connection (localStorage)
// is a user/password one and this tab's session holds a token for that user. The databases
// have no authentication, so the token is user neo4j with an empty password. The connection
// is this app's own address over HTTP (https:// when the page is), where kgapp/console.py
// passes the Browser's queries on to Neo4j's Query API under its rules: visitors never reach
// a database's own ports.
type SavedConnections = { ids: string[]; entities: Record<string, Record<string, unknown>> }

function seedConnection(graph: GraphInfo) {
  const url = `${window.location.origin}/neo4j/${encodeURIComponent(graph.name)}`
  const id = `kgapp:${graph.name}`
  try {
    const key = 'nx.v1.nx.connections'
    let state: Record<string, string> = {}
    let saved: SavedConnections = { ids: [], entities: {} }
    try {
      state = JSON.parse(localStorage.getItem(key) ?? '{}') ?? {}
      if (state.connections) saved = JSON.parse(state.connections)
    } catch {
      /* start over */
    }
    if (!saved.ids.includes(id)) saved.ids.push(id)
    saved.entities[id] = {
      ...saved.entities[id],
      credentials: { type: 'basic', username: 'neo4j' },
      lastUsedAt: Math.floor(Date.now() / 1000),
      name: `${graph.label} (${graph.name})`,
      source: { type: 'user' },
      isTransient: false,
      url,
      isAuraDatabase: false,
    }
    localStorage.setItem(
      key,
      JSON.stringify({
        ...state,
        connections: JSON.stringify(saved),
        activeConnectionId: JSON.stringify(id),
        _persist: state._persist ?? JSON.stringify({ version: 4, rehydrated: true }),
      }),
    )
    sessionStorage.setItem(
      'nx.v1.nx.currentConnection',
      JSON.stringify({ url, authToken: { scheme: 'basic', principal: 'neo4j', credentials: '' } }),
    )
    sessionStorage.setItem('nx.v1.nx.activeDatabase', 'neo4j')
  } catch {
    /* the Browser will ask to connect: user neo4j, no password */
  }
}

// The examples' figures are the grafo final's, and the grafo de tripletas has its own
// description of each query that gives something else there (kgapp/queries/ejemplos.cypher).
const FINAL = 'corpus-final'
const TRIPLES = 'corpus-final-triples'

function ExampleItem({
  ex,
  description,
  open,
  onToggle,
  onUse,
}: {
  ex: Example
  description: string
  open: boolean
  onToggle: () => void
  onUse: (q: string) => void
}) {
  const [copied, setCopied] = useState(false)
  return (
    <li className={open ? 'example open' : 'example'}>
      <button type="button" className="example-head" onClick={onToggle} aria-expanded={open}>
        <span className="example-num">{ex.number}</span>
        <span className="example-title">{ex.title}</span>
      </button>
      {open && (
        <div className="example-body">
          {description && <p>{description}</p>}
          <pre className="cypher">{ex.query}</pre>
          <div className="example-actions">
            <button type="button" className="btn primary" onClick={() => onUse(ex.query)}>
              Llevar al editor
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => {
                navigator.clipboard?.writeText(ex.query).then(() => {
                  setCopied(true)
                  setTimeout(() => setCopied(false), 1500)
                })
              }}
            >
              {copied ? 'Copiada' : 'Copiar'}
            </button>
          </div>
        </div>
      )}
    </li>
  )
}

export default function Cypher() {
  const { graph, status } = useGraph()
  const [examples, setExamples] = useState<Example[]>([])
  const [all, setAll] = useState(false)
  const [openNum, setOpenNum] = useState<string | null>(null)
  const [panel, setPanel] = useState(true)
  const [reloads, setReloads] = useState(0)
  const [notice, setNotice] = useState<string | null>(null)
  const frame = useRef<HTMLIFrameElement>(null)

  useEffect(() => {
    api.examples().then(setExamples).catch(() => setExamples([]))
  }, [])

  // Before the frame loads (it is keyed on the graph, so it reloads when the graph changes).
  if (graph) {
    seedStyling()
    seedConnection(graph)
  }

  // The featured examples first (the ones that draw the graph best); all of them, in their
  // sections, on request.
  const featured = useMemo(() => examples.filter((e) => e.featured), [examples])
  const sections = useMemo(() => {
    const out: { name: string; items: Example[] }[] = []
    for (const e of examples) {
      const last = out[out.length - 1]
      if (last && last.name === e.section) last.items.push(e)
      else out.push({ name: e.section, items: [e] })
    }
    return out
  }, [examples])
  const whole = all || featured.length === 0

  const sendToEditor = (query: string) => {
    const win = frame.current?.contentWindow as (Window & typeof globalThis) | null
    const doc = frame.current?.contentDocument
    if (!win || !doc) return
    doc.dispatchEvent(new win.CustomEvent('seteditorvalue', { detail: query }))
    setNotice('Consulta en el editor: ejecútela con ▶ o Ctrl+Enter.')
    setTimeout(() => setNotice(null), 3500)
  }
  const triples = graph?.name === TRIPLES
  const item = (ex: Example) => (
    <ExampleItem
      key={ex.number}
      ex={ex}
      description={triples && ex.triples ? ex.triples : ex.description}
      open={openNum === ex.number}
      onToggle={() => setOpenNum(openNum === ex.number ? null : ex.number)}
      onUse={sendToEditor}
    />
  )

  if (!graph) return <div className="page"><p className="muted">Cargando…</p></div>

  const src = `/neo4j/${encodeURIComponent(graph.name)}/browser/`
  const offline = status !== null && !status.online

  return (
    <div className={panel ? 'cypher-view' : 'cypher-view panel-closed'}>
      <aside className="cypher-panel" aria-label="Grafo y consultas de ejemplo">
        <div className="panel-block">
          <span className="panel-label" id="graph-label">Grafo</span>
          <GraphSwitch />
          <details className="schema">
            <summary>Modelo del grafo</summary>
            <pre className="cypher">{`(:Statement)-[:ARG {role, order}]->(:Entity)
(:Statement)-[:HAS_PREDICATE]->(:Predicate)
(:Statement)-[:FROM]->(:Source)
(:Entity)-[:MENTIONED_IN {name, route,
          score, reason, …}]->(:Source)`}</pre>
            {triples ? (
              <p>
                Una afirmación (<code>Statement</code>) es un nodo con una arista <code>ARG</code> por cada
                entidad que participa en ella; en este grafo <code>role</code> es <code>sujeto</code> u{' '}
                <code>objeto</code>, dos a lo más, y la preposición con que el texto introduce a un participante
                queda en el predicado (<code>estudiar en</code>). Su tiempo (<code>time_start</code>,{' '}
                <code>time_end</code>) y su oración (<code>sentence</code>) son propiedades del nodo.
              </p>
            ) : (
              <p>
                Una afirmación (<code>Statement</code>) es un nodo con una arista <code>ARG</code> por cada
                entidad que participa en ella; <code>role</code> es <code>sujeto</code>, <code>objeto</code>,{' '}
                <code>atributo</code> o la preposición con que el texto la introduce (<code>en</code>,{' '}
                <code>de</code>, <code>por</code>…). Su tiempo (<code>time_start</code>, <code>time_end</code>) y
                su oración (<code>sentence</code>) son propiedades del nodo.
              </p>
            )}
            <p>La consola es de solo lectura, y cada consulta dura a lo más 30 segundos.</p>
          </details>
        </div>
        <div className="cypher-panel-list">
          <span className="panel-label">Consultas de ejemplo</span>
          {graph.name !== FINAL && !triples && (
            <p className="panel-note">
              Las cifras de las descripciones son las del grafo final; las consultas corren igual sobre el{' '}
              {graph.label.toLowerCase()}, y sus resultados muestran en qué difiere.
            </p>
          )}
          {whole ? (
            sections.map((s) => (
              <section key={s.name}>
                <h2>{s.name}</h2>
                <ul>{s.items.map(item)}</ul>
              </section>
            ))
          ) : (
            <ul>{featured.map(item)}</ul>
          )}
          {featured.length > 0 && featured.length < examples.length && (
            <button type="button" className="ex-link examples-all" aria-expanded={all} onClick={() => setAll(!all)}>
              {all ? 'Ver menos' : `Ver los ${examples.length} ejemplos`}
            </button>
          )}
        </div>
        <div className="cypher-panel-foot">
          <button
            type="button"
            className="btn small"
            title="Vuelve a los rótulos con que la consola muestra la estructura: entidades por nombre, afirmaciones por predicado, ARG por rol"
            onClick={() => {
              seedStyling(true)
              setReloads((r) => r + 1)
            }}
          >
            Restablecer rótulos
          </button>
          <a className="btn small" href={src} target="_blank" rel="noreferrer">
            Abrir en otra pestaña
          </a>
        </div>
      </aside>
      <button
        type="button"
        className="panel-toggle"
        onClick={() => setPanel(!panel)}
        title={panel ? 'Ocultar el panel' : 'Mostrar el panel'}
        aria-label={panel ? 'Ocultar el panel' : 'Mostrar el panel'}
      >
        {panel ? '‹' : '›'}
      </button>
      <div className="cypher-frame">
        {offline && (
          <div className="banner error">
            La base de datos de «{graph.label}» no responde. Inicie los contenedores (<code>docker compose up -d</code>) e
            importe el grafo (<code>python -m kgapp.importer {graph.name}</code>).
          </div>
        )}
        {notice && <div className="toast">{notice}</div>}
        <iframe key={`${graph.name}-${reloads}`} ref={frame} src={src} title={`Neo4j Browser: ${graph.label}`} />
      </div>
    </div>
  )
}
