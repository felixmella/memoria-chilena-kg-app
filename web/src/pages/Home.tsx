// The welcome page: what the app offers, in a few words, on one screen. Everything else (what
// a statement is, how the graph was built, the two graphs) is one click away, in Acerca.

import { GLink } from '../graphs'

const OFFER = [
  { to: '/explorar', name: 'Explorar', text: 'Buscar a una persona, una obra o un lugar y ver lo que los textos dicen de ella.', soon: false },
  { to: '/preguntar', name: 'Preguntar', text: 'Hacer una pregunta en castellano y recibir una respuesta con sus fuentes.', soon: false },
  { to: '/cypher', name: 'Cypher', text: 'Consultar el grafo directamente, para quien conoce este lenguaje de consultas.', soon: false },
  { to: '/fuentes', name: 'Fuentes', text: 'Leer los 991 textos de Memoria Chilena de los que nace el grafo.', soon: false },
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
              <span className="offer-name">{o.name}</span>
              <span className="offer-text">{o.text}</span>
              {o.soon && <span className="offer-soon">Próximamente</span>}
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
