// The choice of graph, shown where it changes what a view shows (the Cypher view, the explorer
// and the questions). The choice itself is app-wide (graphs.tsx). What each graph is stays out
// of the way: the ⓘ beside the choice shows it, on pointing at it or on a click (2026-12-01).

import { useEffect, useId, useRef, useState } from 'react'
import { fmt } from '../api'
import { GLink, useGraph } from '../graphs'

/** What each graph is, for whoever asks: on pointing at the ⓘ, or kept open by a click on it
    until a click elsewhere or Escape. */
function GraphInfo() {
  const { graphs } = useGraph()
  const [pinned, setPinned] = useState(false)
  const [pointed, setPointed] = useState(false)
  const timer = useRef<number | undefined>(undefined)
  const box = useRef<HTMLSpanElement>(null)
  const id = useId()
  const open = pinned || pointed

  // Pointing opens after a moment and closes a moment after leaving, so that passing over the
  // ⓘ does not flash it and the pointer can cross into it (to follow its link).
  const point = (on: boolean) => {
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setPointed(on), on ? 120 : 220)
  }
  useEffect(() => () => window.clearTimeout(timer.current), [])
  useEffect(() => {
    if (!open) return
    const away = (ev: PointerEvent) => {
      if (!box.current?.contains(ev.target as Node)) setPinned(false)
    }
    const escape = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') { window.clearTimeout(timer.current); setPinned(false); setPointed(false) }
    }
    document.addEventListener('pointerdown', away)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('pointerdown', away)
      document.removeEventListener('keydown', escape)
    }
  }, [open])

  return (
    <span className="graph-info" ref={box} onPointerEnter={() => point(true)} onPointerLeave={() => point(false)}>
      <button
        type="button" className={open ? 'info-btn on' : 'info-btn'} aria-label="¿Qué es cada grafo?"
        aria-expanded={open} aria-controls={id} onClick={() => setPinned(!pinned)}
      >
        <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true">
          <circle cx="10" cy="10" r="8.6" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <circle cx="10" cy="6.1" r="1.15" fill="currentColor" />
          <path d="M10 9.1v5.6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      </button>
      {open && (
        <div className="graph-info-pop" id={id} role="note">
          {graphs.map((g) => (
            <p key={g.name}>
              <b>{g.label}.</b> {g.summary}
              <span className="graph-info-n">{fmt(g.counts.Statement)} afirmaciones, {fmt(g.counts.Entity)} entidades</span>
            </p>
          ))}
          <GLink to="/acerca#tripletas">Cómo se comparan</GLink>
        </div>
      )}
    </span>
  )
}

export default function GraphSwitch() {
  const { graphs, graph, select, status } = useGraph()
  if (!graph) return null
  const dot = status === null ? 'pending' : status.online ? 'online' : 'offline'
  const dotTitle =
    status === null ? 'Consultando la base de datos…'
    : status.online ? `Base de datos en línea: ${fmt(status.counts.Statement)} afirmaciones`
    : 'La base de datos de este grafo no responde (¿está iniciada e importada?)'
  return (
    <div className="graph-switch">
      <div className="segmented" role="group" aria-labelledby="graph-label">
        {graphs.map((g) => (
          <button
            key={g.name}
            type="button"
            className={g.name === graph.name ? 'active' : ''}
            aria-pressed={g.name === graph.name}
            title={`${fmt(g.counts.Statement)} afirmaciones, ${fmt(g.counts.Entity)} entidades`}
            onClick={() => select(g.name)}
          >
            {g.label}
          </button>
        ))}
      </div>
      <GraphInfo />
      <span className={`status-dot ${dot}`} title={dotTitle} aria-label={dotTitle} />
    </div>
  )
}
