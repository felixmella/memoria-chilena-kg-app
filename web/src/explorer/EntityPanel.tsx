// The card of an entity: what it is, how the texts name it, how much the graph says of it, the
// roles it plays and with whom; the entities that share its name; and, for whoever asks, the
// minisites that mention it with the decision that aligned each mention (the name as written,
// the route, the similarity, the judge's reason).

import { useEffect, useState } from 'react'
import { api, fmt } from '../api'
import { GLink } from '../graphs'
import { TypeIcon } from './icons'
import { MAX_ENTITIES, type Query } from './query'
import { TYPE_NAME, type EntityCard, type Explored } from './types'

type Props = {
  graph: string
  entity: string
  query: Query
  /** The names of the query's entities, and how many of the drawn statements name this one. */
  named: Explored['query'] | null
  inView: number | null
  onExplore: (key: string) => void
  onAdd: (key: string) => void
  onPair: (a: string, b: string) => void
  onSelect: (key: string) => void
  onClose: () => void
}

const span = (years: [number, number] | null) => (years ? (years[0] === years[1] ? String(years[0]) : `${years[0]}–${years[1]}`) : '')

// How a mention was aligned, in the report's words (docs/DATA.md, "Routes").
const ROUTE: Record<string, string> = {
  'judge:match': 'el juez la unió a esta entidad',
  'judge:new': 'el juez la dejó como entidad nueva',
  'judge:error': 'el juez no respondió: entidad nueva',
  'new:below-threshold': 'ningún candidato sobre el umbral: entidad nueva',
  'new:no-candidates': 'sin candidatos: entidad nueva',
  'new:empty-graph': 'primera entidad del grafo',
  'veto:number': 'una regla descartó a los candidatos (número)',
  'veto:type': 'una regla descartó a los candidatos (tipo)',
  'veto:complement': 'una regla descartó a los candidatos (complemento)',
  exact: 'nombre idéntico',
}

export default function EntityPanel({ graph, entity, query, named, inView, onExplore, onAdd, onPair, onSelect, onClose }: Props) {
  const [got, setGot] = useState<{ key: string; card?: EntityCard; error?: string } | null>(null)
  useEffect(() => {
    const abort = new AbortController()
    api.entity(graph, entity, abort.signal)
      .then((card) => setGot({ key: entity, card }))
      .catch((e: Error) => { if (!abort.signal.aborted) setGot({ key: entity, error: e.message }) })
    return () => abort.abort()
  }, [graph, entity])
  const fresh = got?.key === entity ? got : null
  const card = fresh?.card
  const asked = query.entities.some((x) => x.key === entity)
  const others = (named?.entities ?? []).filter((e) => e.key !== entity)

  if (!card) {
    return (
      <aside className="ex-detail" aria-label="Ficha de la entidad">
        <div className="ex-kind"><span>Entidad</span><button type="button" aria-label="Cerrar" onClick={onClose}>×</button></div>
        {fresh?.error ? <div className="banner error">{fresh.error}</div> : <p className="muted">Cargando…</p>}
      </aside>
    )
  }
  return (
    <aside className="ex-detail" aria-label="Ficha de la entidad">
      <div className="ex-kind">
        <span><TypeIcon type={card.type} /> {TYPE_NAME[card.type]}</span>
        <button type="button" aria-label="Cerrar" onClick={onClose}>×</button>
      </div>
      <h2>{card.name}</h2>
      {card.aliases.length > 0 && (
        <p className="ex-alias">También: {card.aliases.slice(0, 8).map((a) => `«${a}»`).join(', ')}{card.aliases.length > 8 ? '…' : ''}</p>
      )}
      <p className="ex-hint">
        {fmt(card.statements)} {card.statements === 1 ? 'afirmación' : 'afirmaciones'} en {fmt(card.minisites)}{' '}
        {card.minisites === 1 ? 'minisitio' : 'minisitios'}
        {card.years ? ` · ${span(card.years)}` : ''}
        {!asked && inView !== null ? ` · ${fmt(inView)} en esta vista` : ''}
      </p>
      <div className="ex-actions">
        {!asked && <button type="button" className="btn small primary" onClick={() => onExplore(card.key)}>Explorar esta entidad</button>}
        {!asked && others.length > 0 && query.entities.length < MAX_ENTITIES && (
          <button type="button" className="btn small" onClick={() => onAdd(card.key)}>Ver junto a {others.map((e) => e.name).join(' y ')}</button>
        )}
      </div>

      {card.description && (
        <>
          <h3>Descripción en el inventario de un minisitio</h3>
          <p className="ex-described">{card.description}</p>
          <p className="ex-hint">La escribió el modelo al leer un texto: sirve para reconocer a la entidad y no es una afirmación del grafo.</p>
        </>
      )}

      {card.same_name.length > 0 && (
        <>
          <h3>Otras entidades con este nombre</h3>
          <ul className="ex-list">
            {card.same_name.map((o) => (
              <li key={o.key}>
                <button type="button" className="ex-link" onClick={() => onSelect(o.key)}>
                  {o.name} <span className="muted">· {TYPE_NAME[o.type]}{o.years ? ` · ${span(o.years)}` : ''}</span>
                  {o.description && <span className="what">{o.description}</span>}
                </button>
                <span className="n">{fmt(o.statements)}</span>
              </li>
            ))}
          </ul>
        </>
      )}

      <h3>Roles que cumple</h3>
      <ul className="ex-list">
        {card.roles.slice(0, 6).map((r) => <li key={r.role}><code>{r.role}</code><span className="n">{fmt(r.n)}</span></li>)}
      </ul>

      {card.with.length > 0 && (
        <>
          <h3>Con quién o con qué aparece</h3>
          <ul className="ex-list">
            {card.with.map((o) => (
              <li key={o.key}>
                <button type="button" className="ex-link" title={`Lo que el grafo dice de ${card.name} y ${o.name}`} onClick={() => onPair(card.key, o.key)}>
                  <TypeIcon type={o.type} /> {o.name}
                </button>
                <span className="n">{fmt(o.n)}</span>
              </li>
            ))}
          </ul>
        </>
      )}

      <details className="ex-details">
        <summary>Los {fmt(card.minisites)} minisitios que la mencionan, y cómo se alineó cada mención</summary>
        <ul className="ex-mentions">
          {card.mentions.map((m, k) => (
            <li key={k}>
              <GLink to={`/fuentes/${encodeURIComponent(m.stem)}`}>{m.title}</GLink>
              <span className="written">
                como «{m.name}»{m.forms.filter((f) => f !== m.name).length > 0 ? `; en el texto: ${m.forms.filter((f) => f !== m.name).slice(0, 6).map((f) => `«${f}»`).join(', ')}` : ''}
                {m.known_as ? `; conocida como «${m.known_as}»` : ''}
              </span>
              <span className="route">
                {ROUTE[m.route ?? ''] ?? m.route ?? ''}
                {m.candidate && m.route !== 'judge:match' ? ` (candidato más cercano: «${m.candidate}»)` : ''}
                {m.score !== null ? ` · similitud ${m.score.toFixed(2).replace('.', ',')}` : ''}
              </span>
              {m.reason && <span className="reason">{m.reason}</span>}
            </li>
          ))}
        </ul>
      </details>
    </aside>
  )
}
