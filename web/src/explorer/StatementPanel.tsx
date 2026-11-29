// The detail of a statement: the sentence it comes from, in its stored text, with its minisite
// and the licence; its participants with their roles; its predicate as written, normalized and
// canonical; its time; the other statements of the same fact; and what the extraction recorded.
// A row that folds several identical statements shows every sentence behind it.

import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { api, fmt } from '../api'
import { GLink } from '../graphs'
import { compact } from './fold'
import { fmtTime, TIME_KIND } from './time'
import { PART_NAME, TYPE_NAME, type EntityRef, type Part, type Statement, type StatementDetail } from './types'

type Props = {
  graph: string
  id: string
  /** The row the statement is drawn in (the statements identical to it), when it is drawn. */
  group: Statement[] | null
  entities: Record<string, EntityRef>
  onEntity: (key: string) => void
  onPredicate: (key: string) => void
  onSource: (stem: string) => void
  onClose: () => void
}

const readerPath = (stem: string, part: Part, start: number, end: number) =>
  `/fuentes/${encodeURIComponent(stem)}?parte=${part}&desde=${start}&hasta=${end}`

type Cited = { sentence: string; before?: string; after?: string; stem: string; title: string; url?: string; part: Part; start: number; end: number }

function Sentence({ s, onSource }: { s: Cited; onSource: (stem: string) => void }) {
  return (
    <div className="ex-cited">
      <blockquote className="ex-sentence">
        {s.before && <span className="around">{s.before}</span>}
        <mark>{s.sentence}</mark>
        {s.after && <span className="around">{s.after}</span>}
      </blockquote>
      <p className="ex-source">
        {PART_NAME[s.part]} de{' '}
        {s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a> : s.title}, Memoria Chilena, Biblioteca Nacional de
        Chile. CC BY-SA 3.0.{' '}
        <GLink to={readerPath(s.stem, s.part, s.start, s.end)}>Ver en el texto</GLink>
        {' · '}
        <button type="button" className="ex-link" onClick={() => onSource(s.stem)}>Ver el grafo de este minisitio</button>
      </p>
    </div>
  )
}

export default function StatementPanel({ graph, id, group, entities, onEntity, onPredicate, onSource, onClose }: Props) {
  const [got, setGot] = useState<{ id: string; detail?: StatementDetail; error?: string } | null>(null)
  useEffect(() => {
    const abort = new AbortController()
    api.statement(graph, id, abort.signal)
      .then((detail) => setGot({ id, detail }))
      .catch((e: Error) => { if (!abort.signal.aborted) setGot({ id, error: e.message }) })
    return () => abort.abort()
  }, [graph, id])
  const detail = got?.id === id ? got.detail : undefined
  const drawn = group?.find((st) => st.id === id) ?? group?.[0]

  // The sentences behind the row: the selected one with the text around it, then its identical ones.
  const cited: Cited[] = []
  if (detail) {
    cited.push({
      sentence: detail.excerpt.sentence, before: group && group.length > 1 ? undefined : detail.excerpt.before,
      after: group && group.length > 1 ? undefined : detail.excerpt.after,
      stem: detail.source.stem, title: detail.source.title, url: detail.source.url, part: detail.source.part,
      start: detail.source.char_start, end: detail.source.char_end,
    })
  } else if (drawn) {
    cited.push({ sentence: drawn.sentence, stem: drawn.stem, title: drawn.title, part: drawn.part, start: drawn.char_start, end: drawn.char_end })
  }
  for (const st of group ?? []) {
    if (st.id === (detail?.id ?? drawn?.id)) continue
    cited.push({ sentence: st.sentence, stem: st.stem, title: st.title, part: st.part, start: st.char_start, end: st.char_end })
  }
  const folded = new Set((group ?? []).map((st) => st.id))
  const versions = (detail?.versions ?? []).filter((v) => !folded.has(v.id))
  const notation = detail?.compact || (drawn ? compact(drawn, (k) => entities[k]?.name ?? k, fmtTime(drawn.time.value)) : '')
  const args = detail?.args ?? drawn?.args.map((a) => ('entity' in a ? { ...a, ...(entities[a.entity] ?? { name: a.entity, type: 'OTHER' as const }) } : a)) ?? []
  const time = detail?.time ?? drawn?.time
  const canonical = detail?.predicate.canonical

  return (
    <aside className="ex-detail" aria-label="Detalle de la afirmación">
      <div className="ex-kind">
        <span>Afirmación</span>
        <button type="button" aria-label="Cerrar" onClick={onClose}>×</button>
      </div>
      {got?.id === id && got.error && <div className="banner error">{got.error}</div>}
      {notation && <p className="ex-notation">{notation}</p>}

      <h3>{cited.length > 1 ? `Las ${cited.length} oraciones que lo afirman` : 'La oración de la que proviene'}</h3>
      {cited.map((s, k) => <Sentence key={k} s={s} onSource={onSource} />)}

      <h3>Participantes</h3>
      <table className="ex-args">
        <tbody>
          {args.map((a, k) => (
            <tr key={k}>
              <td>{a.role}</td>
              {'entity' in a ? (
                <td>
                  <button type="button" className="ex-link" onClick={() => onEntity(a.entity)}>{a.name}</button>
                  <span className="as">{TYPE_NAME[a.type]}{a.as && a.as !== a.name ? ` · en este texto, «${a.as}»` : ''}</span>
                </td>
              ) : (
                <td>
                  <span className="lit">«{a.literal}»</span>
                  <span className="as">literal: un fragmento del texto</span>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Predicado y tiempo</h3>
      <dl className="ex-meta">
        {(detail?.predicate.text || drawn?.predicate_text) && <><dt>En el texto</dt><dd>«{detail?.predicate.text || drawn?.predicate_text}»</dd></>}
        <dt>Normalizado</dt><dd><i>{detail?.predicate.normalized ?? drawn?.predicate}</i></dd>
        {canonical && (
          <>
            <dt>Canónico</dt>
            <dd>
              <button type="button" className="ex-link" title="Filtrar por este predicado" onClick={() => onPredicate(canonical.key)}><i>{canonical.label}</i></button>
              {canonical.statements !== null && <span className="muted"> ({fmt(canonical.statements)} afirmaciones)</span>}
              {canonical.definition && <span className="def">{canonical.definition}</span>}
            </dd>
          </>
        )}
        {time && (
          <>
            <dt>Tiempo</dt>
            <dd>
              {time.value ? fmtTime(time.value) : '—'}{' '}
              <span className="muted">
                ({TIME_KIND[time.kind ?? ''] ?? time.kind ?? 'sin fecha'}
                {time.start || time.end ? (time.explicit ? '; escrito en la oración' : '; inferido del contexto') : ''})
              </span>
            </dd>
          </>
        )}
      </dl>

      {versions.length > 0 && (
        <>
          <h3>El mismo hecho en otras oraciones</h3>
          <p className="ex-hint">Afirmaciones con el mismo predicado canónico y los mismos participantes en los mismos roles.</p>
          {versions.map((v) => (
            <div key={v.id} className="ex-version">
              <p className="when">
                {v.time ? fmtTime(v.time) : 'sin fecha'}
                {v.other_date && <span className="other"> · otra fecha</span>}
              </p>
              <Sentence s={{ sentence: v.sentence, stem: v.stem, title: v.title, part: v.part, start: v.char_start, end: v.char_end }} onSource={onSource} />
            </div>
          ))}
        </>
      )}

      {detail && (
        <details className="ex-details">
          <summary>Más detalles</summary>
          <dl className="ex-meta">
            <dt>Confianza</dt><dd>{detail.more.confidence !== null ? String(detail.more.confidence).replace('.', ',') : '—'}</dd>
            {detail.more.notes && <><dt>Nota del modelo</dt><dd>{detail.more.notes}</dd></>}
            {detail.more.anomalies.length > 0 && <><dt>Anomalías</dt><dd>{detail.more.anomalies.map((a) => <div key={a}>{a}</div>)}</dd></>}
            {detail.more.extraction_model && <><dt>Extraída por</dt><dd>{detail.more.extraction_model}</dd></>}
            <dt>Identificador</dt><dd><code>{detail.id}</code></dd>
            {/* A statement is of one graph: its link names it, the default graph included. */}
            <dt>Enlace</dt><dd><Link to={`/afirmacion/${detail.id}?grafo=${encodeURIComponent(graph)}`}>Enlace permanente a esta afirmación</Link></dd>
          </dl>
        </details>
      )}
    </aside>
  )
}
