// The welcome page: what the app offers, in a few words, on one screen. Everything else (what
// a statement is, how the graph was built, the two graphs) is one click away, in Acerca. Each
// section is a pictogram and a few words (2026-12-01: the author found the boxes of text heavy).

import type { ReactNode } from 'react'
import { GLink } from '../graphs'

// Line pictograms on a 24-unit grid, drawn in the accent colour.
const ICONS: Record<string, ReactNode> = {
  explorar: <><circle cx="10.5" cy="10.5" r="6.25" /><path d="m15.2 15.2 5.3 5.3" /></>,
  preguntar: (
    <>
      <path d="M6.5 3.5h11a3 3 0 0 1 3 3v6.5a3 3 0 0 1-3 3h-6.25L7 19.75V16H6.5a3 3 0 0 1-3-3V6.5a3 3 0 0 1 3-3z" />
      <path d="M10 8.3a2.05 2.05 0 1 1 2.85 1.9c-.5.22-.85.66-.85 1.2v.35" />
      <circle cx="12" cy="13.55" r=".35" />
    </>
  ),
  cypher: <><rect x="3" y="4.5" width="18" height="15" rx="2.5" /><path d="m7 9.25 3 2.75-3 2.75M12.5 15h4.5" /></>,
  fuentes: <path d="M12 6.6C10.2 5.2 7.4 4.6 3.5 5v13.4c3.9-.4 6.7.2 8.5 1.6 1.8-1.4 4.6-2 8.5-1.6V5c-3.9-.4-6.7.2-8.5 1.6zM12 6.6V20" />,
}

const OFFER = [
  { to: '/explorar', icon: 'explorar', name: 'Explorar', text: 'Personas, obras y lugares en el tiempo' },
  { to: '/preguntar', icon: 'preguntar', name: 'Preguntar', text: 'Respuestas en castellano, con sus fuentes' },
  { to: '/cypher', icon: 'cypher', name: 'Cypher', text: 'Consultas directas al grafo' },
  { to: '/fuentes', icon: 'fuentes', name: 'Fuentes', text: 'Los 991 textos de Memoria Chilena' },
]

export default function Home() {
  return (
    <div className="home">
      <section className="welcome">
        <h1>La historia de Chile en un grafo de conocimiento</h1>
        <p>
          Personas, instituciones, obras, lugares y acontecimientos de los textos de{' '}
          <a href="https://www.memoriachilena.gob.cl" target="_blank" rel="noreferrer">Memoria Chilena</a>, conectados
          entre sí. Cada afirmación lleva a la oración de la que proviene.
        </p>
      </section>

      <ul className="offer">
        {OFFER.map((o) => (
          <li key={o.to}>
            <GLink to={o.to} className="offer-item">
              <svg className="offer-icon" viewBox="0 0 24 24" aria-hidden="true">{ICONS[o.icon]}</svg>
              <span className="offer-name">{o.name}</span>
              <span className="offer-text">{o.text}</span>
            </GLink>
          </li>
        ))}
      </ul>

      <p className="more">
        <GLink to="/acerca">¿Qué es un grafo de conocimiento y cómo se construyó este?</GLink>
      </p>
    </div>
  )
}
