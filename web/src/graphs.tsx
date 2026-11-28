// The selected graph, shared by every view. It lives in the URL (?grafo=...) so that any
// link names the graph it shows, and is remembered in this browser for the next visit.

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { Link, NavLink, useSearchParams, type NavLinkProps } from 'react-router'
import { api, type GraphInfo, type GraphStatus } from './api'

const STORAGE_KEY = 'kgapp.grafo'

type GraphContextValue = {
  graphs: GraphInfo[]
  defaultName: string
  graph: GraphInfo | null
  status: GraphStatus | null
  select: (name: string) => void
  error: string | null
}

const GraphContext = createContext<GraphContextValue | null>(null)

function remembered(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY)
  } catch {
    return null
  }
}

export function GraphProvider({ children }: { children: ReactNode }) {
  const [catalogue, setCatalogue] = useState<{ default: string; graphs: GraphInfo[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState<GraphStatus | null>(null)
  const [params, setParams] = useSearchParams()

  useEffect(() => {
    api.graphs().then(setCatalogue).catch((e: Error) => setError(e.message))
  }, [])

  const graphs = useMemo(() => catalogue?.graphs ?? [], [catalogue])
  const defaultName = catalogue?.default ?? ''
  const wanted = params.get('grafo') ?? remembered() ?? defaultName
  const graph = graphs.find((g) => g.name === wanted) ?? graphs.find((g) => g.name === defaultName) ?? null
  const graphName = graph?.name

  // The status of the selected graph's database; a status for another graph counts as none yet.
  useEffect(() => {
    if (!graphName) return
    let live = true
    api
      .status(graphName)
      .then((s) => live && setStatus(s))
      .catch(() => live && setStatus({ name: graphName, online: false, error: 'sin respuesta' }))
    return () => {
      live = false
    }
  }, [graphName])
  const currentStatus = status?.name === graphName ? status : null

  const value = useMemo<GraphContextValue>(
    () => ({
      graphs,
      defaultName,
      graph,
      status: currentStatus,
      error,
      select: (name: string) => {
        try {
          localStorage.setItem(STORAGE_KEY, name)
        } catch {
          /* storage unavailable: the URL still carries it */
        }
        const next = new URLSearchParams(params)
        if (name === defaultName) next.delete('grafo')
        else next.set('grafo', name)
        setParams(next, { replace: true })
      },
    }),
    [graphs, defaultName, graph, currentStatus, error, params, setParams],
  )

  return <GraphContext.Provider value={value}>{children}</GraphContext.Provider>
}

export function useGraph(): GraphContextValue {
  const ctx = useContext(GraphContext)
  if (!ctx) throw new Error('useGraph outside GraphProvider')
  return ctx
}

/** A path with the selected graph carried along, unless it is the default one. */
export function useGraphPath() {
  const { graph, defaultName } = useGraph()
  return (path: string) => {
    if (!graph || graph.name === defaultName) return path
    const sep = path.includes('?') ? '&' : '?'
    return `${path}${sep}grafo=${encodeURIComponent(graph.name)}`
  }
}

export function GLink({ to, ...rest }: { to: string } & Omit<React.ComponentProps<typeof Link>, 'to'>) {
  const withGraph = useGraphPath()
  return <Link to={withGraph(to)} {...rest} />
}

export function GNavLink({ to, ...rest }: { to: string } & Omit<NavLinkProps, 'to'>) {
  const withGraph = useGraphPath()
  return <NavLink to={withGraph(to)} {...rest} />
}
