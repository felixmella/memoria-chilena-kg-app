import { useEffect, useMemo, useState } from 'react'
import { api, downloadUrl, fmt, fold, type SourceList, type SourceSummary } from '../api'
import { GLink } from '../graphs'

const collected = (iso: string) =>
  new Date(iso).toLocaleDateString('es-CL', { day: 'numeric', month: 'long', year: 'numeric' })

// Titles are listed by their first letter, accents and opening marks («, ¿, ") aside.
const sortKey = (title: string) => fold(title).replace(/^[^a-z0-9]+/, '')
const initial = (title: string) => {
  const ch = sortKey(title)[0] ?? '#'
  return /[a-z]/.test(ch) ? ch.toUpperCase() : '#'
}

export default function Sources() {
  const [data, setData] = useState<SourceList | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState('')

  useEffect(() => {
    api.sources().then(setData).catch((e: Error) => setError(e.message))
  }, [])

  const groups = useMemo(() => {
    if (!data) return []
    const q = fold(filter.trim())
    const shown = (q ? data.minisites.filter((m) => fold(m.title).includes(q)) : data.minisites)
      .map((m) => ({ m, key: sortKey(m.title) }))
      .sort((a, b) => a.key.localeCompare(b.key, 'es'))
      .map(({ m }) => m)
    const out: { letter: string; items: SourceSummary[] }[] = []
    for (const m of shown) {
      const letter = initial(m.title)
      const last = out[out.length - 1]
      if (last && last.letter === letter) last.items.push(m)
      else out.push({ letter, items: [m] })
    }
    return out
  }, [data, filter])
  const count = groups.reduce((n, g) => n + g.items.length, 0)

  return (
    <div className="page">
      <header className="page-head">
        <h1>Fuentes</h1>
        <p className="lead">Los textos de Memoria Chilena de los que nace el grafo.</p>
        <details className="aside">
          <summary>¿Por qué una copia?</summary>
          <p>
            Los textos se guardaron{data ? ` el ${collected(data.collected_at)}` : ''}, sin modificaciones, porque el
            sitio los edita. Cada afirmación del grafo señala la oración de la que proviene por su posición exacta en
            estas copias, de modo que su procedencia no depende de lo que el sitio publique hoy. Cada texto enlaza
            también a su original en Memoria Chilena.
          </p>
        </details>
      </header>
      {error && <div className="banner error">No se pudieron leer las fuentes: {error}</div>}
      {data && (
        <>
          <div className="toolbar">
            <input
              type="search"
              className="input"
              placeholder="Buscar por título"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              aria-label="Buscar minisitios por título"
            />
            <span className="muted small">
              {count === data.minisites.length ? `${fmt(count)} minisitios` : `${fmt(count)} de ${fmt(data.minisites.length)}`}
            </span>
            <a className="toolbar-end small" href={downloadUrl('textos-memoria-chilena.zip')} download>
              Descargar todos los textos
            </a>
          </div>
          {groups.map((g) => (
            <section key={g.letter} className="source-group">
              <h2>{g.letter}</h2>
              <ul className="source-list">
                {g.items.map((m) => (
                  <li key={m.stem}>
                    <GLink to={`/fuentes/${encodeURIComponent(m.stem)}`}>{m.title}</GLink>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </>
      )}
    </div>
  )
}
