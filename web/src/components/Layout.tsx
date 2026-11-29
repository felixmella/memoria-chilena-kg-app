import { Outlet, useLocation } from 'react-router'
import { hasExplorerQuery } from '../explorer/query'
import { GLink, GNavLink, useGraph } from '../graphs'

const NAV = [
  { to: '/explorar', label: 'Explorar' },
  { to: '/preguntar', label: 'Preguntar' },
  { to: '/cypher', label: 'Cypher' },
  { to: '/fuentes', label: 'Fuentes' },
  { to: '/acerca', label: 'Acerca' },
]

export function Attribution() {
  return (
    <p className="attribution">
      Textos de{' '}
      <a href="https://www.memoriachilena.gob.cl" target="_blank" rel="noreferrer">
        Memoria Chilena
      </a>
      , Biblioteca Nacional de Chile, bajo licencia{' '}
      <a href="https://creativecommons.org/licenses/by-sa/3.0/deed.es" target="_blank" rel="noreferrer">
        CC BY-SA 3.0
      </a>
      . El grafo derivado de ellos se comparte bajo la misma licencia.
    </p>
  )
}

export default function Layout() {
  const { pathname, search } = useLocation()
  const { error } = useGraph()
  // The views that fill the window and scroll inside it: the Cypher console, the explorer once
  // it has something to draw (its start page is an ordinary page), and an answer to a question.
  const fullHeight = pathname.startsWith('/cypher') || (pathname.startsWith('/explorar') && hasExplorerQuery(new URLSearchParams(search)))
    || /^\/preguntar\/./.test(pathname)
  return (
    <div className={fullHeight ? 'app full-height' : 'app'}>
      <div className="masthead">
        <div className="colorbar" aria-hidden="true">
          <span /><span /><span /><span />
        </div>
        <header className="header">
          <GLink to="/" className="brand">
            <span className="brand-name">Grafo de la Historia Chilena</span>
            <span className="brand-unit">
              Departamento de Ciencias de la Computación
              <br />
              Universidad de Chile
            </span>
          </GLink>
          <nav className="nav" aria-label="Secciones">
            {NAV.map((n) => (
              <GNavLink key={n.to} to={n.to} className={({ isActive }) => (isActive ? 'active' : '')}>
                {n.label}
              </GNavLink>
            ))}
          </nav>
        </header>
      </div>
      {error && <div className="banner error">No se pudo leer la lista de grafos: {error}</div>}
      <main className="main">
        <Outlet />
      </main>
      {!fullHeight && (
        <footer className="footer">
          <div className="footer-inner">
            <p>
              Memoria de Título «Desarrollo de un Knowledge Graph sobre la Historia Chilena usando IA», Félix Mella.
              Profesor guía: Claudio Gutiérrez. Departamento de Ciencias de la Computación, FCFM, Universidad de Chile.
            </p>
            <p>
              Textos de{' '}
              <a href="https://www.memoriachilena.gob.cl" target="_blank" rel="noreferrer">Memoria Chilena</a>,
              Biblioteca Nacional de Chile, bajo licencia{' '}
              <a href="https://creativecommons.org/licenses/by-sa/3.0/deed.es" target="_blank" rel="noreferrer">CC BY-SA 3.0</a>;
              el grafo se comparte bajo la misma licencia. Proyecto académico independiente: no es un sitio de Memoria
              Chilena ni de la Biblioteca Nacional.
            </p>
          </div>
        </footer>
      )}
    </div>
  )
}
