import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'
import Layout from './components/Layout'
import { GraphProvider } from './graphs'
import About from './pages/About'
import Cypher from './pages/Cypher'
import Home from './pages/Home'
import Ask from './pages/Ask'
import Explore, { StatementLink } from './pages/Explore'
import { NotFound } from './pages/NotFound'
import Source from './pages/Source'
import Sources from './pages/Sources'
import '@fontsource/roboto/latin-400.css'
import '@fontsource/roboto/latin-400-italic.css'
import '@fontsource/roboto/latin-500.css'
import '@fontsource/roboto/latin-500-italic.css'
import '@fontsource/roboto/latin-700.css'
import '@fontsource/source-serif-4/latin-400.css'
import '@fontsource/source-serif-4/latin-400-italic.css'
import '@fontsource/source-serif-4/latin-600.css'
import './styles.css'

const router = createBrowserRouter([
  {
    element: (
      <GraphProvider>
        <Layout />
      </GraphProvider>
    ),
    children: [
      { path: '/', element: <Home /> },
      { path: '/explorar', element: <Explore /> },
      { path: '/afirmacion/:id', element: <StatementLink /> },
      { path: '/preguntar', element: <Ask /> },
      { path: '/preguntar/:id', element: <Ask /> },
      { path: '/cypher', element: <Cypher /> },
      { path: '/fuentes', element: <Sources /> },
      { path: '/fuentes/:stem', element: <Source /> },
      { path: '/acerca', element: <About /> },
      { path: '*', element: <NotFound /> },
    ],
  },
])

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>,
)
