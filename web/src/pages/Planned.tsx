// Views 2 and 3, still to be designed: what each will do, so the navigation is complete.

import { GLink } from '../graphs'

export function Explore() {
  return (
    <div className="page narrow prose">
      <header className="page-head">
        <span className="state">En desarrollo</span>
        <h1>Explorar</h1>
        <p className="lead">El grafo sin escribir consultas: buscar, filtrar y recorrer, con cada afirmación a un clic de su oración.</p>
      </header>
      <ul>
        <li>Buscar una entidad por cualquiera de sus nombres, sin importar tildes ni mayúsculas.</li>
        <li>Filtrar por período, tipo de entidad, predicado, rol, minisitio, presentación o cronología.</li>
        <li>
          La ficha de una entidad: sus afirmaciones en una línea de tiempo, con el rol que cumple en cada una; las
          entidades con que se relaciona; los minisitios que la mencionan.
        </li>
        <li>Cada afirmación dibujada con sus participantes y sus roles, y su oración resaltada en el texto guardado.</li>
        <li>Las versiones de un mismo hecho en distintas fuentes, lado a lado.</li>
      </ul>
      <p className="muted">
        Mientras tanto, la vista <GLink to="/cypher">Cypher</GLink> permite todo esto a quien escribe consultas.
      </p>
    </div>
  )
}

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
