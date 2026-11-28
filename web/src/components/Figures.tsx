// Drawings in the style of the report's figures (informe/diseno.tex, extraccion.tex): a
// statement is a grey box with its predicate and time, entities are rounded boxes, and each
// edge carries the participant's role. The example is one sentence of Pedro Aguirre Cerda's
// chronology as the graphs hold it: corpus-final s_f5f78d8c7897; corpus-final-triples
// s_ace656a7950b and s_fd91ce55c316. Entities show their names in the graph.

export const EXAMPLE = {
  sentence: '1924\nEs nombrado ministro del Interior por el Presidente Arturo Alessandri Palma.',
  source: 'Pedro Aguirre Cerda (1879-1941)',
  href: '/fuentes/Pedro%20Aguirre%20Cerda%20(1879-1941)?parte=cronologia&desde=380&hasta=461',
}

function Arrowhead({ id }: { id: string }) {
  return (
    <defs>
      <marker id={id} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0,0 L10,5 L0,10 z" className="fg-arrowhead" />
      </marker>
    </defs>
  )
}

function Statement({ x, y, w, predicate, time }: { x: number; y: number; w: number; predicate: string; time: string }) {
  return (
    <g transform={`translate(${x - w / 2}, ${y})`}>
      <rect width={w} height={46} rx={2} className="fg-statement" />
      <text x={w / 2} y={20} textAnchor="middle" className="fg-pred">{predicate}</text>
      <text x={w / 2} y={37} textAnchor="middle" className="fg-time">{time}</text>
    </g>
  )
}

function Entity({ x, y, w, name, type }: { x: number; y: number; w: number; name: string; type: string }) {
  return (
    <g transform={`translate(${x - w / 2}, ${y})`}>
      <rect width={w} height={42} rx={14} className="fg-entity" />
      <text x={w / 2} y={19} textAnchor="middle" className="fg-name">{name}</text>
      <text x={w / 2} y={33} textAnchor="middle" className="fg-type">{type}</text>
    </g>
  )
}

function Edge({ id, from, to, role, at = 0.5 }: { id: string; from: [number, number]; to: [number, number]; role: string; at?: number }) {
  const [x1, y1] = from
  const [x2, y2] = to
  return (
    <g>
      <line x1={x1} y1={y1} x2={x2} y2={y2} className="fg-edge" markerEnd={`url(#${id})`} />
      <text x={x1 + (x2 - x1) * at} y={y1 + (y2 - y1) * at + 4} textAnchor="middle" className="fg-role">{role}</text>
    </g>
  )
}

// The three participants sit in the same places in both drawings, so they compare at a glance.
const ALESSANDRI = { x: 90, w: 150, name: 'Arturo Alessandri', type: 'persona' }
const AGUIRRE = { x: 260, w: 150, name: 'Pedro Aguirre Cerda', type: 'persona' }
const MINISTRO = { x: 432, w: 160, name: 'Ministro del Interior', type: 'cargo' }
const ROW = 150

export function StatementFigure() {
  const a = 'arrow-statement'
  return (
    <svg viewBox="0 0 520 200" className="figure" role="img" aria-label="Grafo final: una afirmación, nombrar en 1924, con tres participantes: Arturo Alessandri como sujeto, Pedro Aguirre Cerda como objeto y Ministro del Interior como atributo">
      <Arrowhead id={a} />
      <Edge id={a} from={[225, 60]} to={[ALESSANDRI.x, ROW]} role="sujeto" />
      <Edge id={a} from={[260, 60]} to={[AGUIRRE.x, ROW]} role="objeto" />
      <Edge id={a} from={[295, 60]} to={[MINISTRO.x, ROW]} role="atributo" />
      <Statement x={260} y={14} w={150} predicate="nombrar" time="1924" />
      {[ALESSANDRI, AGUIRRE, MINISTRO].map((e) => <Entity key={e.name} y={ROW} {...e} />)}
    </svg>
  )
}

export function TriplesFigure() {
  const a = 'arrow-triples'
  return (
    <svg viewBox="0 0 520 200" className="figure" role="img" aria-label="Grafo de tripletas: dos afirmaciones de dos participantes; designar, con Arturo Alessandri como sujeto y Pedro Aguirre Cerda como objeto; y ser designado, con Pedro Aguirre Cerda como sujeto y Ministro del Interior como objeto">
      <Arrowhead id={a} />
      <Edge id={a} from={[150, 60]} to={[ALESSANDRI.x, ROW]} role="sujeto" />
      <Edge id={a} from={[200, 60]} to={[240, ROW]} role="objeto" at={0.45} />
      <Edge id={a} from={[325, 60]} to={[282, ROW]} role="sujeto" at={0.45} />
      <Edge id={a} from={[385, 60]} to={[MINISTRO.x, ROW]} role="objeto" />
      <Statement x={170} y={14} w={130} predicate="designar" time="1924" />
      <Statement x={352} y={14} w={150} predicate="ser designado" time="1924" />
      {[ALESSANDRI, AGUIRRE, MINISTRO].map((e) => <Entity key={e.name} y={ROW} {...e} />)}
    </svg>
  )
}

function Box({ x, y, w, h, title, lines, grey = false }: { x: number; y: number; w: number; h: number; title: string; lines: string[]; grey?: boolean }) {
  return (
    <g transform={`translate(${x}, ${y})`}>
      <rect width={w} height={h} rx={6} className={grey ? 'fg-statement' : 'fg-entity'} />
      <text x={w / 2} y={20} textAnchor="middle" className="fg-code">{title}</text>
      {lines.map((l, i) => (
        <text key={l} x={w / 2} y={37 + i * 14} textAnchor="middle" className="fg-type">{l}</text>
      ))}
    </g>
  )
}

// The report's figure "Modelo del grafo".
export function ModelFigure() {
  const a = 'arrow-model'
  return (
    <svg viewBox="0 0 620 230" className="figure" role="img" aria-label="Modelo del grafo: Statement se conecta con Entity por ARG con su rol, con Predicate por HAS_PREDICATE y con Source por FROM; Entity se conecta con Source por MENTIONED_IN">
      <Arrowhead id={a} />
      <line x1={240} y1={50} x2={152} y2={50} className="fg-edge" markerEnd={`url(#${a})`} />
      <text x={196} y={42} textAnchor="middle" className="fg-label">ARG (rol)</text>
      <line x1={380} y1={50} x2={468} y2={50} className="fg-edge" markerEnd={`url(#${a})`} />
      <text x={424} y={42} textAnchor="middle" className="fg-label">HAS_PREDICATE</text>
      <line x1={310} y1={84} x2={310} y2={158} className="fg-edge" markerEnd={`url(#${a})`} />
      <text x={318} y={126} className="fg-label">FROM</text>
      <polyline points="80,84 80,184 238,184" fill="none" className="fg-edge" markerEnd={`url(#${a})`} />
      <text x={160} y={176} textAnchor="middle" className="fg-label">MENTIONED_IN</text>
      <Box x={10} y={16} w={140} h={68} title="Entity" lines={['nombre, tipo, formas']} />
      <Box x={240} y={16} w={140} h={68} title="Statement" lines={['predicado, literales,', 'tiempo, procedencia']} grey />
      <Box x={470} y={16} w={140} h={68} title="Predicate" lines={['etiqueta, definición,', 'miembros, firma']} />
      <Box x={240} y={160} w={140} h={52} title="Source" lines={['documento, URL']} />
    </svg>
  )
}
