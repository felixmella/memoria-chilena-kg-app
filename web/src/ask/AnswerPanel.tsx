// An answer, beside the drawing of what it cites (docs/QUESTIONS.md): its text with each
// citation as a number that lights its row; what it is (who wrote it, what was checked); what
// was asked of the graph, each query a link into the explorer; and, for whoever asks, how it
// was answered. The text is the page's headline, and takes the focus when it arrives.

import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import { fmt } from '../api'
import { TypeIcon } from '../explorer/icons'
import { TYPE_NAME } from '../explorer/types'
import type { Answer } from './types'

const STEP: Record<string, string> = { leer: 'Leer la pregunta', consultar: 'Plantear las consultas', responder: 'Redactar la respuesta' }
const some = (n: number, one: string, many: string) => `${fmt(n)} ${n === 1 ? one : many}`
const years = (y: [number, number] | null) => (y ? ` (${y[0] === y[1] ? y[0] : `${y[0]}–${y[1]}`})` : '')

type Props = {
  answer: Answer
  /** The page of a query in the explorer, on the answer's graph. */
  explorer: (url: string) => string
  onPoint: (row: number | null) => void
  onCite: (row: number) => void
  /** Ask the model again, where that is possible. */
  onAgain: (() => void) | null
}

export default function AnswerPanel({ answer, explorer, onPoint, onCite, onAgain }: Props) {
  const { stats } = answer
  const written = answer.kind === 'modelo'
  const when = new Date(answer.asked_at).toLocaleDateString('es-CL', { day: 'numeric', month: 'long', year: 'numeric' })
  const result = useRef<HTMLElement>(null)
  useEffect(() => { result.current?.focus({ preventScroll: true }) }, [answer.id])
  return (
    <>
      <section className="ask-result" ref={result} tabIndex={-1} aria-labelledby="ask-result-h">
        <h1 className="ask-result-h" id="ask-result-h">Respuesta</h1>
        <p className={answer.kind === 'error' ? 'ask-answer failed' : 'ask-answer'}>
          {answer.sentences.map((s, k) => (
            <span key={k} className={s.flags.length ? 'ask-flagged' : undefined} title={s.flags.length ? `No está en lo que cita: ${s.flags.join(', ')}` : undefined}>
              {s.text.split(/(\[C?\d+\])/).map((piece, i, pieces) => {
                const m = /^\[(C?)(\d+)\]$/.exec(piece)
                if (!m) return i + 1 < pieces.length ? piece.trimEnd() : piece
                if (m[1]) {
                  const q = answer.queries[Number(m[2]) - 1]
                  const lv = q?.levels[q.ownLevel ?? 0]
                  return lv ? <Link key={i} className="ask-count" to={explorer(lv.url)} title="Conteo de la base de datos: ver estas afirmaciones en el explorador">ver</Link> : null
                }
                const n = Number(m[2])
                return (
                  <button
                    key={i} type="button" className="ask-cite" aria-label={`Afirmación ${n}`}
                    onMouseEnter={() => onPoint(n)} onMouseLeave={() => onPoint(null)} onFocus={() => onPoint(n)} onBlur={() => onPoint(null)}
                    onClick={() => onCite(n)}
                  >
                    {n}
                  </button>
                )
              })}{' '}
            </span>
          ))}
        </p>
        {answer.bridges.length > 0 && (
          <p className="ask-answer">
            Las conectan otras entidades:{' '}
            {answer.bridges.slice(0, 6).map((b, k) => (
              <span key={b.key}>
                {k > 0 && ', '}
                <Link to={explorer([...answer.focal, b.key].map((e) => `e=${e}`).join('&'))}>{b.name}</Link>
              </span>
            ))}.
          </p>
        )}
      </section>
      <p className="ask-check">
        {written
          ? <>
              Redactada por un modelo de lenguaje, que leyó {some(stats.readRows, 'afirmación', 'afirmaciones')} del grafo.{' '}
              {stats.cited === 0 ? 'No cita ninguna.'
                : stats.flagged === 0
                  ? `Sus ${some(stats.cited, 'cita', 'citas')} ${stats.cited === 1 ? 'está comprobada' : 'están comprobadas'}: cada una es una afirmación del grafo, con su oración.`
                  : `${some(stats.flagged, 'frase tiene', 'frases tienen')} un dato que no está en lo que cita (${stats.flagged === 1 ? 'subrayada' : 'subrayadas'}).`}
            </>
          : answer.kind === 'sin_texto' ? 'El modelo de lenguaje no entregó un texto: se muestran las afirmaciones que encontró.'
          : answer.kind === 'error' ? 'No hubo respuesta.'
          : 'Respuesta de la aplicación: ningún modelo la redactó.'}
        {(answer.kept || answer.example) && <> Respondida el {when}.{onAgain && <> <button type="button" className="ex-link" onClick={onAgain}>Preguntar de nuevo</button></>}</>}
      </p>

      {answer.queries.length > 0 && (
        <>
          <h2 className="ask-h">Lo que se consultó en el grafo</h2>
          <ul className="ask-queries">
            {answer.queries.map((q) => {
              const lv = q.levels[q.ownLevel ?? 0]
              return (
                <li key={q.label}>
                  <span className="ask-query">{lv.title}</span>
                  <span className="ask-found">
                    {lv.total === 0 ? 'Ninguna afirmación' : `${some(lv.total, 'afirmación', 'afirmaciones')} de ${some(lv.minisites, 'minisitio', 'minisitios')}`}
                    {lv.total > 0 && <> · <Link to={explorer(lv.url)}>Ver en el explorador</Link></>}
                  </span>
                  {q.ownLevel !== null && q.ownLevel > 0 && (
                    <span className="ask-widened">Como se planteó ({q.levels[0].title}) no había ninguna: se amplió.</span>
                  )}
                </li>
              )
            })}
          </ul>
        </>
      )}

      {answer.kind !== 'error' && (
        <details className="ask-how">
          <summary>¿Cómo se respondió?</summary>
          <ol>
            <li>
              <b>Un modelo leyó la pregunta.</b>{' '}
              {answer.kind === 'fuera' ? 'No la tomó por una pregunta sobre lo que el grafo contiene.'
                : answer.linked.length === 0 && answer.missing.length === 0 ? 'No nombra ninguna entidad.' : 'Nombra:'}
              {answer.linked.map((item) => {
                const e = item.candidates.find((c) => c.chosen) ?? item.candidates[0]
                const others = item.candidates.filter((c) => c !== e && !c.chosen)
                return (
                  <span key={item.mention} className="ask-entity">
                    <TypeIcon type={e.type} /> {e.name}
                    <small>
                      {' '}{TYPE_NAME[e.type].toLowerCase()}, {some(e.statements, 'afirmación', 'afirmaciones')}
                      {item.how === 'parecido' && ` · encontrada por un nombre parecido a «${item.mention}»`}
                      {others.length > 0 && ` · otras con ese nombre: ${others.map((o) => `${o.name}${years(o.years)}`).join('; ')}`}
                    </small>
                  </span>
                )
              })}
              {answer.missing.map((m) => <span key={m} className="ask-entity">«{m}» <small>no es una entidad del grafo</small></span>)}
            </li>
            {answer.kind !== 'fuera' && (
              <>
                <li>
                  <b>El modelo planteó {some(answer.queries.length, 'consulta', 'consultas')}</b> con los filtros del explorador, eligiendo entre las
                  entidades, los roles y los predicados que el grafo tiene. La aplicación las ejecutó
                  {answer.queries.some((q) => (q.ownLevel ?? 0) > 0) && ' y amplió las que no encontraron nada'}.
                </li>
                <li>
                  {written
                    ? <><b>Un modelo redactó la respuesta</b> leyendo solo {some(stats.readRows, 'afirmación', 'afirmaciones')}, sin las oraciones ni otra fuente, y citó {fmt(stats.cited)}.</>
                    : <><b>Ningún modelo redactó la respuesta</b>: {answer.kind === 'sin_texto' ? 'el modelo falló al escribirla' : 'no había afirmaciones que leer'}.</>}
                </li>
                {written && (
                  <li>
                    <b>La aplicación comprobó el texto</b>: que cada cita sea una afirmación leída
                    {stats.dropped > 0 && ` (quitó ${some(stats.dropped, 'cita que no lo era', 'citas que no lo eran')})`}, y que los años y los nombres de cada frase
                    estén en lo que cita{stats.flagged > 0 ? ` (${some(stats.flagged, 'frase no lo cumple', 'frases no lo cumplen')})` : ''}.
                  </li>
                )}
              </>
            )}
          </ol>
          {stats.calls.length > 0 && (
            <>
              <table className="ask-calls">
                <tbody>
                  {stats.calls.map((c, k) => (
                    <tr key={k}>
                      <td>{STEP[c.step] ?? c.step}</td>
                      <td>{c.model.split('/').pop()}</td>
                      <td className="num">{fmt(c.prompt_tokens)} + {fmt(c.completion_tokens)} tokens</td>
                      <td className="num">{c.seconds.toLocaleString('es-CL')} s</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="ask-check">
                En total {stats.seconds.toLocaleString('es-CL')} s{stats.cost > 0 && ` y USD ${stats.cost.toFixed(5)}`}.
              </p>
            </>
          )}
        </details>
      )}
    </>
  )
}
