// The explorer's drawing: a layout (layout.ts) as SVG, in the style of the report's figures
// (a statement is a grey box, entities are rounded boxes, each edge carries a role).
//
// Pointing at a statement darkens its edges and shows the sentences it comes from; pointing at
// an entity keeps its boxes and statements and fades the rest. Both are done on the drawn
// elements directly (classes by data attributes), so the drawing itself is rendered once per
// layout however much the pointer moves.

import { memo, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { compact } from './fold'
import { TypeIcon } from './icons'
import { L, type Layout, type Row } from './layout'
import { clip, width } from './measure'
import { fmtTime, sitsAt } from './time'
import { PART_NAME, TYPE_NAME, type EntityRef } from './types'

export type Selection = { statement: string } | { entity: string } | null

const f = (n: number) => Math.round(n * 10) / 10
const bend = (x1: number, y1: number, x2: number, y2: number) => {
  const m = (x1 + x2) / 2
  return y1 === y2 ? `H${f(x2)}` : `C${f(m)} ${f(y1)} ${f(m)} ${f(y2)} ${f(x2)} ${f(y2)}`
}
const curve = (x1: number, y1: number, x2: number, y2: number) => `M${f(x1)} ${f(y1)}${bend(x1, y1, x2, y2)}`
const ARROW = 'url(#ex-arrow)'

type Names = Record<string, EntityRef>

function RowDrawn({ r, lay, entities }: { r: Row; lay: Layout; entities: Names }) {
  const { X } = lay
  const st = r.st
  const cy = r.cy
  const xr = X.pill + r.pw                       // the right edge of this statement's box
  const xl = X.pill - L.fan - L.roleL            // where the subjects' edges gather
  const py = cy - r.ph / 2
  const one = r.text.lines.length === 1
  const said = compact(st, (k) => entities[k]?.name ?? k, fmtTime(st.time.value))
  return (
    <g className="g-row" data-row={r.i}>
      {sitsAt(st.time) && (
        <circle className={st.time.explicit ? 'g-dot' : 'g-dot inferred'} cx={X.axis} cy={f(cy)} r={3.2}>
          <title>{`${st.time.explicit ? 'Fecha escrita en la oración' : 'Fecha inferida del contexto'}: ${fmtTime(st.time.value)}`}</title>
        </circle>
      )}
      {/* left: whoever carries out the fact */}
      {r.left.map((p, k) => (
        <g key={k}>
          <path className="g-edge" data-row={r.i} data-e={p.e} markerEnd={ARROW} d={curve(xl, p.y, X.pill - 1, cy)} />
          {p.lane !== null ? (
            <>
              <line className="g-edge" data-row={r.i} data-e={p.e} x1={p.lane} x2={xl} y1={f(p.y)} y2={f(p.y)} />
              <circle className={`g-lanedot k${p.k}`} data-e={p.e} cx={p.lane} cy={f(p.y)} r={4.2} />
            </>
          ) : p.box && (
            <path className="g-edge" data-row={r.i} data-e={p.e} data-b={p.box.id} d={curve(p.box.x + p.box.w, p.box.y, xl, p.y)} />
          )}
        </g>
      ))}
      {r.moreL > 0 && (
        <text className="g-more" x={xl - 3} y={f(cy + (r.left.length / 2) * L.portH + 4)} textAnchor="end">y {r.moreL} más</text>
      )}
      {/* right: the other participants, each with its role */}
      {r.right.map((p, k) => {
        const xf = xr + L.fan
        const role = clip(p.role, 'role', lay.role)
        const x1 = xf + 3 + width(role, 'role') + 4
        // Straight to the column of the boxes, bending only in the channel before it.
        const xb = Math.max(x1, X.boxR - L.channel + 8)
        return (
          <g key={k}>
            <path className="g-edge" data-row={r.i} data-e={p.e} d={curve(xr, cy, xf, p.y)} />
            <text className="g-role" x={xf + 3} y={f(p.y + 3.5)}>
              {role}
              {role !== p.role && <title>{p.role}</title>}
            </text>
            {p.lane !== null ? (
              <>
                <line className="g-edge" data-row={r.i} data-e={p.e} x1={f(x1)} x2={p.lane - 5} y1={f(p.y)} y2={f(p.y)} markerEnd={ARROW} />
                <circle className={`g-lanedot k${p.k}`} data-e={p.e} cx={p.lane} cy={f(p.y)} r={4.2} />
              </>
            ) : p.box && (
              <path
                className="g-edge" data-row={r.i} data-e={p.e} data-b={p.box.id} markerEnd={ARROW}
                d={`M${f(x1)} ${f(p.y)}${xb > x1 ? `H${f(xb)}` : ''}${bend(xb, p.y, p.box.x - 1, p.box.y)}`}
              />
            )}
          </g>
        )
      })}
      {r.moreR > 0 && <text className="g-more" x={xr + L.fan + 3} y={f(cy + (r.right.length / 2) * L.portH + 4)}>y {r.moreR} más</text>}
      {/* the statement */}
      <g
        className="g-pill" data-row={r.i} tabIndex={0} role="button"
        aria-label={r.all.length > 1 ? `${said}. Lo afirman ${r.all.length} oraciones.` : said}
      >
        {r.all.length > 1 && <rect className="g-stack" x={X.pill + 3} y={f(py + 3)} width={r.pw} height={r.ph} rx={3} />}
        <rect x={X.pill} y={f(py)} width={r.pw} height={r.ph} rx={3} />
        {r.text.lines.map((line, k) =>
          line.map((tok, n) => (
            <text key={`${k}-${n}`} className={`g-${tok.c}`} x={f(X.pill + 10 + tok.x)} y={f(one ? cy + 4.5 : py + 17 + k * L.lineH)}>
              {tok.t}
            </text>
          )),
        )}
        {r.text.date && (
          <text className="g-date" x={xr - 9} y={f(one ? cy + 4 : py + 16.5 + r.text.dateLine * L.lineH)} textAnchor="end">
            {r.text.date}
          </text>
        )}
      </g>
    </g>
  )
}

/** A label per statement, beside its row: the number of its citation, in the questions.
    `strong`: whether it stands out (the answer cites it) or is only there (the model read it). */
export type Labels = Map<string, { text: string; strong: boolean }>

/** The drawing, rendered once per layout. */
const Drawing = memo(function Drawing({ lay, entities, labels }: { lay: Layout; entities: Names; labels?: Labels }) {
  const { rows, boxes, lanes, marks, axis, X } = lay
  return (
    <svg
      className="ex-graph" width={lay.width} height={lay.height} viewBox={`0 0 ${lay.width} ${lay.height}`} role="group"
      aria-label="Afirmaciones en orden cronológico, cada una con sus participantes y el rol de cada uno"
    >
      <defs>
        <marker id="ex-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M0 .8 7.4 4 0 7.2z" className="g-arrow" />
        </marker>
      </defs>
      {axis.map(([y1, y2], k) => <line key={k} className="g-axis" x1={X.axis} x2={X.axis} y1={f(y1 - 13)} y2={f(y2 + 13)} />)}
      {/* the lanes of the query's entities, under everything */}
      {lanes.map((ln) => (
        <g key={ln.side + ln.e}>
          <line className={`g-lane k${ln.k}`} x1={ln.x} x2={ln.x} y1={f(ln.y1)} y2={f(ln.y2)} />
          <line className="g-lanehit" data-e={ln.e} x1={ln.x} x2={ln.x} y1={f(ln.y1)} y2={f(ln.y2)}>
            <title>{entities[ln.e]?.name ?? ln.e}</title>
          </line>
        </g>
      ))}
      {marks.map((m, k) =>
        m.kind === 'year' ? (
          <text key={k} className={m.century ? 'g-year small' : 'g-year'} x={X.axis - 9} y={f(m.y + 4.5)} textAnchor="end">{m.label}</text>
        ) : (
          <g key={k}>
            <rect className="g-band" x={0} y={f(m.y - 6)} width={lay.width} height={L.sectionH} />
            <text className="g-section" x={4} y={f(m.y + 13)}>
              {m.label}
              <tspan className="g-note" dx={10}>{m.note}</tspan>
            </text>
            <line className="g-rule" x1={0} x2={lay.width} y1={f(m.y + 21)} y2={f(m.y + 21)} />
          </g>
        ),
      )}
      {rows.map((r) => <RowDrawn key={r.st.id} r={r} lay={lay} entities={entities} />)}
      {labels && rows.map((r) => {
        const label = labels.get(r.st.id)
        return label && (
          <g key={r.st.id} className={label.strong ? 'g-label strong' : 'g-label'} data-row={r.i}>
            <rect x={3} y={f(r.cy - 9)} width={Math.max(18, 8 + label.text.length * 6.5)} height={18} rx={2} />
            <text x={3 + Math.max(18, 8 + label.text.length * 6.5) / 2} y={f(r.cy + 4)} textAnchor="middle">{label.text}</text>
          </g>
        )
      })}
      {/* entity boxes on top */}
      {boxes.map((b) => {
        const e = entities[b.e] ?? { name: b.e, type: 'OTHER' as const }
        return (
          <g key={b.id} className="g-ent" data-e={b.e} data-b={b.id} tabIndex={0} role="button" aria-label={`${e.name}, ${TYPE_NAME[e.type]}`}>
            <rect x={f(b.x)} y={f(b.y - b.h / 2)} width={b.w} height={b.h} rx={11} />
            <TypeIcon type={e.type} x={f(b.x + 8)} y={f(b.y - 6.5)} />
            <text x={f(b.x + 26)} y={f(b.y + 4.3)}>{clip(e.name, 'ent', b.w - 35)}</text>
            <title>{`${e.name} · ${TYPE_NAME[e.type]}${b.n > 1 ? ` · en ${b.n} afirmaciones de esta vista` : ''}`}</title>
          </g>
        )
      })}
    </svg>
  )
})

/** The header that stays in sight: the three columns, the names of the lanes, the year at the top. */
const Head = memo(function Head({ lay, entities, year }: { lay: Layout; entities: Names; year: React.Ref<SVGTextElement> }) {
  const { X, lanes } = lay
  const H = lanes.length ? 42 : 24
  const base = H - 8
  return (
    <svg className="ex-head" width={lay.width} height={H} viewBox={`0 0 ${lay.width} ${H}`} aria-hidden="true">
      {lay.boxes.some((b) => b.side === 'L') && <text className="g-head" x={X.boxL} y={base} textAnchor="end">sujeto</text>}
      <text className="g-head" x={X.pill + 10} y={base}>afirmación</text>
      <text className="g-year" ref={year} x={X.axis - 9} y={base} textAnchor="end" />
      {lay.boxes.some((b) => b.side === 'R') && <text className="g-head" x={X.boxR + 8} y={base}>otros participantes</text>}
      {(['L', 'R'] as const).flatMap((side) => {
        const list = lanes.filter((ln) => ln.side === side)
        return list.map((ln, k) => {
          // The lane nearest the statements is named towards them when it is not alone.
          const outwards = list.length === 1 || k > 0
          const name = clip(entities[ln.e]?.name ?? ln.e, 'year', 230)
          // Towards the side it has room on: a lane at the edge of the drawing is named inwards.
          const wants = (side === 'L') === outwards
          const before = wants ? ln.x - 7 - width(name, 'year') >= 2 : ln.x + 7 + width(name, 'year') > lay.width - 2
          return (
            <g key={side + ln.e}>
              <text className={`g-headlane k${ln.k}`} data-e={ln.e} x={before ? ln.x - 7 : ln.x + 7} y={13} textAnchor={before ? 'end' : 'start'}>
                {name}
              </text>
              <line className={`g-lane k${ln.k}`} x1={ln.x} x2={ln.x} y1={6} y2={H} />
            </g>
          )
        })
      })}
    </svg>
  )
})

const short = (text: string, max: number) => (text.length > max ? text.slice(0, max).trimEnd() + '…' : text)

/** What a row comes from, beside it: its whole text when the box had to cut it, and every
    sentence that states it, each with its minisite. */
function Quote({ row, rect }: { row: Row; rect: DOMRect }) {
  const el = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const box = el.current
    if (!box) return
    const size = box.getBoundingClientRect()
    const below = rect.bottom + 8 + size.height < window.innerHeight
    box.style.left = `${Math.max(8, Math.min(window.innerWidth - size.width - 8, rect.left))}px`
    box.style.top = `${below ? rect.bottom + 8 : Math.max(8, rect.top - size.height - 8)}px`
    box.style.visibility = 'visible'
  }, [row, rect])
  const shown = row.all.slice(0, 5)
  return (
    <div className="ex-quote" ref={el} role="tooltip">
      {row.text.cut && (
        <p className="ex-quote-full">
          <i>{row.st.predicate}</i>
          {row.st.args.map((a, k) => 'literal' in a && <span key={k}> <code>{a.role}</code> <span className="lit">«{a.literal}»</span></span>)}
        </p>
      )}
      {shown.map((st) => (
        <div key={st.id} className="ex-quote-item">
          <q>{short(st.sentence, row.all.length > 1 ? 300 : 460)}</q>
          <span>{PART_NAME[st.part]} de {st.title}</span>
        </div>
      ))}
      {row.all.length > shown.length && (
        <span className="ex-quote-more">y {row.all.length - shown.length} oraciones más, en el detalle</span>
      )}
    </div>
  )
}

type Props = {
  lay: Layout
  entities: Names
  selected: Selection
  onSelect: (selection: Selection) => void
  onExplore: (entity: string) => void
  /** A label per statement, drawn beside its row (the layout must have left a margin for it). */
  labels?: Labels
  /** A statement pointed at from outside the drawing (a citation in an answer): its row lights. */
  pointed?: string | null
  /** What follows the drawing in the pane (how much of the result is drawn, and the rest). */
  children?: ReactNode
}

export default function Graph({ lay, entities, selected, onSelect, onExplore, labels, pointed, children }: Props) {
  const canvas = useRef<HTMLDivElement>(null)
  const year = useRef<SVGTextElement>(null)
  const timer = useRef<number | undefined>(undefined)
  const clicked = useRef<{ entity: string; timer: number } | null>(null)
  const [quoted, setQuote] = useState<{ lay: Layout; row: Row; rect: DOMRect } | null>(null)
  const quote = quoted?.lay === lay ? quoted : null          // a card belongs to the drawing it was opened on
  const rowOf = useMemo(() => new Map(lay.rows.flatMap((r) => r.all.map((st) => [st.id, r] as const))), [lay])
  const svg = () => canvas.current?.querySelector<SVGSVGElement>('svg.ex-graph') ?? null

  // --- pointing ---------------------------------------------------------------------------
  const point = (target: { row: number } | { entity: string } | null) => {
    const root = svg()
    if (!root) return
    root.querySelectorAll('.hl').forEach((n) => n.classList.remove('hl'))
    root.querySelectorAll('.keep').forEach((n) => n.classList.remove('keep'))
    root.classList.remove('dim')
    if (!target) return
    if ('row' in target) {
      root.querySelectorAll(`.g-pill[data-row="${target.row}"]`).forEach((n) => n.classList.add('hl'))
      root.querySelectorAll<SVGElement>(`.g-edge[data-row="${target.row}"]`).forEach((n) => {
        n.classList.add('hl')
        if (n.dataset.b) root.querySelector(`.g-ent[data-b="${n.dataset.b}"]`)?.classList.add('hl')
      })
    } else {
      root.classList.add('dim')
      root.querySelectorAll(`.g-ent[data-e="${target.entity}"]`).forEach((n) => n.classList.add('hl'))
      root.querySelectorAll<SVGElement>(`.g-edge[data-e="${target.entity}"]`).forEach((n) => {
        n.classList.add('hl')
        root.querySelector(`.g-row[data-row="${n.dataset.row}"]`)?.classList.add('keep')
      })
    }
  }
  useEffect(() => {
    if (pointed === undefined) return
    const row = pointed ? rowOf.get(pointed) : undefined
    point(row ? { row: row.i } : null)
    svg()?.querySelectorAll('.g-label.on').forEach((n) => n.classList.remove('on'))
    if (row) svg()?.querySelector(`.g-label[data-row="${row.i}"]`)?.classList.add('on')
  })
  const hideQuote = () => {
    window.clearTimeout(timer.current)
    timer.current = undefined
    setQuote((q) => (q ? null : q))
  }
  const showQuote = (pill: Element) => {
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => {
      timer.current = undefined
      const row = lay.rows[Number((pill as SVGElement).dataset.row)]
      if (row && pill.isConnected) setQuote({ lay, row, rect: pill.getBoundingClientRect() })
    }, 180)
  }
  const pillAt = (t: EventTarget) => (t as Element).closest?.('.g-pill') ?? null
  const entityAt = (t: EventTarget) => (t as Element).closest?.<SVGElement>('.g-ent, .g-lanehit, .g-lanedot, .g-headlane') ?? null

  // --- the selection, and the year at the top of the pane ------------------------------------
  const selectedKey = selected ? ('statement' in selected ? selected.statement : selected.entity) : null
  useEffect(() => {
    const root = canvas.current
    if (!root) return
    root.querySelectorAll('.sel').forEach((n) => n.classList.remove('sel'))
    if (!selected) return
    if ('statement' in selected) {
      const row = rowOf.get(selected.statement)
      if (row) root.querySelectorAll(`.g-pill[data-row="${row.i}"], .g-edge[data-row="${row.i}"]`).forEach((n) => n.classList.add('sel'))
    } else {
      root.querySelectorAll(`.g-ent[data-e="${selected.entity}"], .g-edge[data-e="${selected.entity}"]`).forEach((n) => n.classList.add('sel'))
    }
  }, [selected, rowOf])
  useEffect(() => {
    // What was selected comes into sight (a link to a statement opens far down its drawing).
    const root = canvas.current
    const sel = root?.querySelector('.g-pill.sel, .g-ent.sel')
    if (!root || !sel) return
    const r = sel.getBoundingClientRect()
    const c = root.getBoundingClientRect()
    if (r.top < c.top + 60 || r.bottom > c.bottom - 20) root.scrollTop += r.top - c.top - c.height / 3
  }, [selectedKey, rowOf])
  const headYear = () => {
    const root = canvas.current
    if (!root || !year.current) return
    let label = ''
    for (const m of lay.marks) {
      if (m.y - 12 > root.scrollTop) break
      label = m.kind === 'year' ? m.label : ''
    }
    year.current.textContent = label
  }
  useEffect(headYear)
  useEffect(() => () => { window.clearTimeout(timer.current); window.clearTimeout(clicked.current?.timer) }, [])

  return (
    <div
      className="ex-canvas" ref={canvas}
      onScroll={() => { headYear(); hideQuote() }}
      onMouseOver={(ev) => {
        const pill = pillAt(ev.target)
        const ent = entityAt(ev.target)
        point(pill ? { row: Number((pill as SVGElement).dataset.row) } : ent?.dataset.e ? { entity: ent.dataset.e } : null)
        if (pill) showQuote(pill)
        else hideQuote()
      }}
      onMouseMove={(ev) => {
        const pill = pillAt(ev.target)
        if (pill && !quote && timer.current === undefined) showQuote(pill)
      }}
      onMouseLeave={() => { point(null); hideQuote() }}
      onFocus={(ev) => { const pill = pillAt(ev.target); if (pill) showQuote(pill) }}
      onBlur={hideQuote}
      onClick={(ev) => {
        const pill = pillAt(ev.target)
        const entity = entityAt(ev.target)?.dataset.e
        const before = clicked.current
        if (before) { window.clearTimeout(before.timer); clicked.current = null }
        if (pill) onSelect({ statement: lay.rows[Number((pill as SVGElement).dataset.row)].st.id })
        else if (entity && before?.entity === entity) onExplore(entity)             // the second click
        else if (entity) clicked.current = { entity, timer: window.setTimeout(() => { clicked.current = null; onSelect({ entity }) }, 240) }
        else if (selected && (ev.target as Element).closest('svg.ex-graph')) onSelect(null)
      }}
      onKeyDown={(ev) => {
        if (ev.key !== 'Enter' && ev.key !== ' ') return
        const pill = pillAt(ev.target)
        const ent = entityAt(ev.target)
        if (!pill && !ent?.dataset.e) return
        ev.preventDefault()
        if (pill) onSelect({ statement: lay.rows[Number((pill as SVGElement).dataset.row)].st.id })
        else if (ent?.dataset.e) onSelect({ entity: ent.dataset.e })
      }}
    >
      <div className="ex-colhead"><Head lay={lay} entities={entities} year={year} /></div>
      <Drawing lay={lay} entities={entities} labels={labels} />
      {children}
      {quote && <Quote row={quote.row} rect={quote.rect} />}
    </div>
  )
}
