// The filters of a query, and what each would leave: every list shows its values with the
// number of statements, counted on the result without that list's own condition, so that the
// alternatives stay in sight. The counts are also the answer to "how many" and "with whom most".

import { useState, type ReactNode } from 'react'
import { fmt } from '../api'
import GraphSwitch from '../components/GraphSwitch'
import EntitySearch from './EntitySearch'
import { TypeIcon } from './icons'
import { MAX_ENTITIES, timed, type Query } from './query'
import { TYPE_PLURAL, type EntityType, type Explored, type Part } from './types'

type Props = {
  graph: string
  query: Query
  /** The result these filters gave (the previous one, while the next is on its way). */
  data: Explored | null
  onChange: (patch: Partial<Query>) => void
  onReset: () => void
  /** Show an entity's card (a query holds three entities at most). */
  onEntity: (key: string) => void
}

type Row = { key: string; label: ReactNode; n: number | null; on: boolean }

function Facet({ rows, total, onPick, shown = 7 }: { rows: Row[]; total: number; onPick: (key: string) => void; shown?: number }) {
  const [all, setAll] = useState(false)
  if (!rows.length) return <p className="ex-none">Ninguno con estos filtros.</p>
  const top = Math.max(1, ...rows.map((r) => r.n ?? 0))
  return (
    <>
      <ul className="ex-facet">
        {(all ? rows : rows.slice(0, shown)).map((r) => (
          <li key={r.key} className={r.on ? 'on' : ''}>
            <button type="button" aria-pressed={r.on} onClick={() => onPick(r.key)}>{r.label}</button>
            <span className="n">{r.n === null ? '' : fmt(r.n)}</span>
            <span className="bar"><i style={{ width: `${Math.max(2, ((r.n ?? 0) / top) * 100)}%` }} /></span>
          </li>
        ))}
      </ul>
      {rows.length > shown && (
        <button type="button" className="ex-link" onClick={() => setAll(!all)}>
          {all ? 'Ver menos' : `Ver más (${fmt(total)})`}
        </button>
      )}
    </>
  )
}

/** A year, typed: it becomes part of the query when the visitor is done with it. (Keyed by its
    value where it is used: when the query changes it, the field starts over from the new one.) */
function Year({ value, label, placeholder, onCommit }: { value: number | null; label: string; placeholder: string; onCommit: (year: number | null) => void }) {
  const [text, setText] = useState(value === null ? '' : String(value))
  const commit = () => {
    const year = /^\d{1,4}$/.test(text.trim()) && Number(text) >= 1 ? Number(text) : null
    if (year !== value) onCommit(year)
    setText(year === null ? '' : String(year))
  }
  return (
    <input
      className="input" inputMode="numeric" placeholder={placeholder} aria-label={label} value={text}
      onChange={(ev) => setText(ev.target.value)} onBlur={commit}
      onKeyDown={(ev) => { if (ev.key === 'Enter') commit() }}
    />
  )
}

/** Words to look for in the sentences, typed. */
function Words({ value, onCommit }: { value: string; onCommit: (text: string) => void }) {
  const [text, setText] = useState(value)
  const commit = () => { if (text.trim() !== value) onCommit(text.trim()) }
  return (
    <input
      className="input" type="search" placeholder="palabras de la oración" value={text} aria-label="Palabras de la oración"
      onChange={(ev) => setText(ev.target.value)} onBlur={commit}
      onKeyDown={(ev) => { if (ev.key === 'Enter') commit() }}
    />
  )
}

function Block({ label, clear, children }: { label: string; clear?: () => void; children: ReactNode }) {
  return (
    <div className="ex-block">
      <div className="ex-label">
        <span>{label}</span>
        {clear && <button type="button" className="ex-link" onClick={clear}>Quitar</button>}
      </div>
      {children}
    </div>
  )
}

const toggle = <T,>(list: T[], item: T) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item])

export default function Filters({ graph, query, data, onChange, onReset, onEntity }: Props) {
  const [more, setMore] = useState(Boolean(query.part || query.nary || query.text))
  const f = data?.facets
  const full = query.entities.length >= MAX_ENTITIES
  const named = (key: string) => data?.query.entities.find((e) => e.key === key)

  // What is chosen stays in its list even when it is not among the most frequent.
  const withChosen = (rows: Row[], chosen: string[], label: (key: string) => ReactNode) => [
    ...rows, ...chosen.filter((k) => !rows.some((r) => r.key === k)).map((k) => ({ key: k, label: label(k), n: null, on: true })),
  ]
  const predicates = withChosen(
    (f?.predicates.top ?? []).map((p) => ({ key: p.key, label: <i>{p.label}</i>, n: p.n, on: query.predicates.includes(p.key) })),
    query.predicates, (k) => <i>{data?.query.predicates.find((p) => p.key === k)?.label ?? '…'}</i>)
  const sources = withChosen(
    (f?.sources.top ?? []).map((s) => ({ key: s.stem, label: s.title, n: s.n, on: query.sources.includes(s.stem) })),
    query.sources, (k) => data?.query.sources.find((s) => s.stem === k)?.title ?? k)
  const others: Row[] = (f?.entities.top ?? []).map((e) => ({
    key: e.key, n: e.n, on: false, label: <><TypeIcon type={e.type} /><span>{e.name}</span></>,
  }))
  const types: Row[] = (f?.types ?? []).map((t) => ({
    key: t.type, n: t.n, on: query.types.includes(t.type), label: <><TypeIcon type={t.type} /><span>{TYPE_PLURAL[t.type]}</span></>,
  }))

  return (
    <aside className="ex-filters" aria-label="Filtros">
      <div className="ex-block">
        <div className="ex-label"><span id="graph-label">Grafo</span></div>
        <GraphSwitch />
      </div>

      <div className="ex-block">
        <div className="ex-label">
          <span>Entidades</span>
          <button type="button" className="ex-link" onClick={onReset}>Limpiar todo</button>
        </div>
        <EntitySearch
          graph={graph} disabled={full}
          placeholder={full ? 'Hasta tres entidades' : query.entities.length ? 'Añadir otra entidad…' : 'Buscar una persona, obra, lugar…'}
          onPick={(e) => { if (!query.entities.some((x) => x.key === e.key)) onChange({ entities: [...query.entities, { key: e.key, role: null }] }) }}
          onText={(t) => onChange({ text: t })}
        />
        {query.entities.length > 0 && (
          <ul className="ex-chips">
            {query.entities.map((x, k) => {
              const e = named(x.key)
              const roles = f?.roles[x.key] ?? []
              return (
                <li key={x.key} className={`ex-chip k${k}`}>
                  {e && <TypeIcon type={e.type} />}
                  <b title={e?.name}>{e?.name ?? '…'}</b>
                  <button type="button" aria-label={`Quitar ${e?.name ?? 'la entidad'}`} onClick={() => onChange({ entities: query.entities.filter((y) => y.key !== x.key) })}>×</button>
                  <select
                    aria-label={`Rol de ${e?.name ?? 'la entidad'}`} value={x.role ?? ''}
                    onChange={(ev) => onChange({ entities: query.entities.map((y) => (y.key === x.key ? { ...y, role: ev.target.value || null } : y)) })}
                  >
                    <option value="">en cualquier rol</option>
                    {x.role && !roles.some((r) => r.role === x.role) && <option value={x.role}>como {x.role}</option>}
                    {roles.map((r) => <option key={r.role} value={r.role}>como {r.role} ({fmt(r.n)})</option>)}
                  </select>
                </li>
              )
            })}
          </ul>
        )}
        {query.entities.length > 1 && (
          <div className="segmented ex-mode" role="group" aria-label="Cómo se combinan las entidades">
            <button type="button" className={query.any ? '' : 'active'} aria-pressed={!query.any} title="Las afirmaciones que reúnen al menos a dos de ellas" onClick={() => onChange({ any: false })}>entre ellas</button>
            <button type="button" className={query.any ? 'active' : ''} aria-pressed={query.any} title="Las afirmaciones en que participa cualquiera de ellas" onClick={() => onChange({ any: true })}>de cualquiera</button>
          </div>
        )}
      </div>

      <Block label="Período" clear={timed(query) ? () => onChange({ from: null, to: null }) : undefined}>
        <div className="ex-years">
          <Year key={`desde ${query.from}`} value={query.from} label="Desde el año" placeholder="desde" onCommit={(y) => onChange({ from: y })} />
          <span>–</span>
          <Year key={`hasta ${query.to}`} value={query.to} label="Hasta el año" placeholder="hasta" onCommit={(y) => onChange({ to: y })} />
        </div>
        {timed(query) ? (
          <label className="ex-check" title="Las afirmaciones que empezaron antes y abarcan estos años, de la más acotada a la más amplia">
            <input type="checkbox" checked={query.wider} onChange={(ev) => onChange({ wider: ev.target.checked })} /> Incluir períodos más amplios
          </label>
        ) : (
          <label className="ex-check">
            <input type="checkbox" checked={query.undated} onChange={(ev) => onChange({ undated: ev.target.checked })} /> Incluir afirmaciones sin fecha
          </label>
        )}
      </Block>

      <Block label="Predicado" clear={query.predicates.length ? () => onChange({ predicates: [] }) : undefined}>
        <Facet rows={predicates} total={f?.predicates.total ?? 0} onPick={(k) => onChange({ predicates: toggle(query.predicates, k) })} />
      </Block>
      <Block label={query.entities.length ? 'Con quién o con qué' : 'Entidades que participan'}>
        <Facet
          rows={others} total={f?.entities.total ?? 0}
          onPick={(k) => (full ? onEntity(k) : onChange({ entities: [...query.entities, { key: k, role: null }], any: false }))}
        />
      </Block>
      <Block label="Tipo de participante" clear={query.types.length ? () => onChange({ types: [] }) : undefined}>
        <Facet rows={types} total={types.length} onPick={(k) => onChange({ types: toggle(query.types, k as EntityType) })} />
      </Block>
      <Block label="Minisitio" clear={query.sources.length ? () => onChange({ sources: [] }) : undefined}>
        <Facet rows={sources} total={f?.sources.total ?? 0} shown={6} onPick={(k) => onChange({ sources: toggle(query.sources, k) })} />
      </Block>

      <details className="ex-more" open={more} onToggle={(ev) => setMore(ev.currentTarget.open)}>
        <summary>Más filtros</summary>
        <Block label="Texto de la oración" clear={query.text ? () => onChange({ text: '' }) : undefined}>
          <Words key={query.text} value={query.text} onCommit={(t) => onChange({ text: t })} />
        </Block>
        <Block label="Parte del minisitio">
          <div className="segmented" role="group" aria-label="Parte del minisitio">
            {([[null, 'ambas'], ['presentacion', 'presentación'], ['cronologia', 'cronología']] as [Part | null, string][]).map(([part, name]) => (
              <button key={name} type="button" className={query.part === part ? 'active' : ''} aria-pressed={query.part === part} onClick={() => onChange({ part })}>{name}</button>
            ))}
          </div>
        </Block>
        <div className="ex-block">
          <label className="ex-check">
            <input type="checkbox" checked={query.nary} onChange={(ev) => onChange({ nary: ev.target.checked })} /> Solo con tres o más participantes
          </label>
        </div>
      </details>
    </aside>
  )
}
