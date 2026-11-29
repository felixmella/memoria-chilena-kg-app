// A minisite as stored: its presentation and chronology, with one span highlighted when the
// URL names it (?parte=presentacion|cronologia&desde=<char_start>&hasta=<char_end>). The
// offsets are a statement's, so the highlighted text is exactly the sentence it came from.

import { useEffect, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router'
import { api, type SourceDoc, type SourcePart } from '../api'
import { GLink } from '../graphs'

const PART_TITLE = { presentacion: 'Presentación', cronologia: 'Cronología' } as const

function PartText({ part, span }: { part: SourcePart; span: [number, number] | null }) {
  const mark = useRef<HTMLElement>(null)
  const start = span?.[0]
  const end = span?.[1]
  // After the web fonts load: they reflow the text, and would move the mark from under the scroll.
  useEffect(() => {
    let live = true
    const go = () => live && mark.current?.scrollIntoView({ block: 'center', behavior: 'smooth' })
    if (document.fonts) document.fonts.ready.then(go)
    else go()
    return () => {
      live = false
    }
  }, [start, end])
  const valid = span && span[0] >= 0 && span[1] <= part.text.length && span[0] < span[1]
  if (!valid) return <div className="source-text">{part.text}</div>
  const [a, b] = span
  return (
    <div className="source-text">
      {part.text.slice(0, a)}
      <mark ref={mark} id="resaltada" className="sentence-mark">{part.text.slice(a, b)}</mark>
      {part.text.slice(b)}
    </div>
  )
}

export default function Source() {
  const { stem = '' } = useParams()
  const [params] = useSearchParams()
  // The loaded minisite, or why it failed, tagged with its stem: a result for another stem
  // (the previous page) counts as still loading.
  const [loaded, setLoaded] = useState<{ stem: string; doc?: SourceDoc; error?: string } | null>(null)

  useEffect(() => {
    let live = true
    api
      .source(stem)
      .then((doc) => live && setLoaded({ stem, doc }))
      .catch((e: Error) => live && setLoaded({ stem, error: e.message }))
    return () => {
      live = false
    }
  }, [stem])
  const current = loaded?.stem === stem ? loaded : null
  const doc = current?.doc ?? null
  const error = current?.error ?? null

  const part = params.get('parte')
  const from = Number(params.get('desde'))
  const to = Number(params.get('hasta'))
  const span: [number, number] | null = part && Number.isInteger(from) && Number.isInteger(to) && params.has('desde') ? [from, to] : null

  if (error) return <div className="page"><div className="banner error">{error}</div></div>
  if (!doc) return <div className="page"><p className="muted">Cargando…</p></div>

  const saved = new Date(doc.collected_at).toLocaleDateString('es-CL', { day: 'numeric', month: 'long', year: 'numeric' })

  return (
    <div className="page narrow reader">
      <nav className="crumbs"><GLink to="/fuentes">Fuentes</GLink> / {doc.title}</nav>
      <header className="page-head">
        <h1>{doc.title}</h1>
        <p className="source-meta">
          <span>Minisitio de Memoria Chilena, copia guardada el {saved}</span>
          <a href={doc.url} target="_blank" rel="noreferrer">Ver el original ↗</a>
          <GLink to={`/explorar?fuente=${encodeURIComponent(doc.stem)}`}>Ver su grafo</GLink>
        </p>
        {span && (
          <p className="mark-note">
            <span>
              Resaltada, la {part === 'cronologia' ? 'entrada de la cronología' : 'oración'} de la que proviene la
              afirmación (caracteres {span[0]} a {span[1]}).
            </span>
            <a href="#resaltada">Ir a ella</a>
          </p>
        )}
      </header>
      {doc.epigraph && <blockquote className="epigraph">{doc.epigraph}</blockquote>}
      {doc.parts.map((p) => (
        <section key={p.part} className="source-part">
          <h2>{PART_TITLE[p.part]}</h2>
          <PartText part={p} span={span && part === p.part ? span : null} />
        </section>
      ))}
      {doc.site_notes && (
        <section className="source-part">
          <h2>Notas del sitio</h2>
          <div className="source-text muted">{doc.site_notes}</div>
        </section>
      )}
      <p className="license-note">
        Texto de <a href={doc.url} target="_blank" rel="noreferrer">{doc.title}</a>, {doc.attribution.author}, bajo licencia{' '}
        <a href={doc.attribution.license_url} target="_blank" rel="noreferrer">{doc.attribution.license}</a>. Copia sin
        modificaciones, guardada el {saved}.
      </p>
    </div>
  )
}
