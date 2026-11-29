// View 3, still to be designed: what it will do, so the navigation is complete.

import { GLink } from '../graphs'

export function Ask() {
  return (
    <div className="page narrow prose">
      <header className="page-head">
        <span className="state">En desarrollo</span>
        <h1>Preguntar</h1>
        <p className="lead">Preguntas en castellano, respondidas solo con lo que el grafo contiene.</p>
      </header>
      <ul>
        <li>El sistema busca en el grafo las entidades y afirmaciones que la pregunta menciona.</li>
        <li>
          Un modelo de lenguaje redacta la respuesta citando esas afirmaciones por número; la aplicación verifica cada
          cita y muestra las afirmaciones citadas, cada una con su oración y su minisitio.
        </li>
        <li>Si el grafo no contiene la respuesta, lo dice: «no está en el grafo».</li>
      </ul>
    </div>
  )
}

export function NotFound() {
  return (
    <div className="page narrow">
      <h1>Página no encontrada</h1>
      <p>
        <GLink to="/">Volver al inicio</GLink>
      </p>
    </div>
  )
}
