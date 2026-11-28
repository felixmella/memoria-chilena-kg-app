// The choice of graph, shown where it changes what a view shows (the Cypher view now; the
// explorer and the questions later). The choice itself is app-wide (graphs.tsx).

import { fmt } from '../api'
import { useGraph } from '../graphs'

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
      <span className={`status-dot ${dot}`} title={dotTitle} aria-label={dotTitle} />
    </div>
  )
}
