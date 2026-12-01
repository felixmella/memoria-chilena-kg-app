// The timeline of a result: how its statements spread over time, without the period condition,
// with the chosen period darker. Dragging over it sets the period.
//
// Its axis is the bulk of the statements, on round years (2026-12-01): from the year by which 1%
// of them have passed to the year by which 99% have, widened to the first or the last year when
// what lies beyond is short beside it (within a quarter of its span: the present after 2009 on
// the whole graph, the years after a death), and to the chosen period. It
// starts on the year of a label, so that results that spread alike share it: both corpus graphs
// open on 1500. A long tail beyond it (centuries with a few statements each, most dated by their
// century) is not added into the first or last bar, which would then count years they do not show:
// it is a bar of its own, past a break in the axis, "antes" or "después", and selecting it sets an
// open period ("hasta 1499").

import { useEffect, useMemo, useState } from 'react'
import { fmt } from '../api'

type Props = {
  /** [year, statements] for every year that has any. */
  data: [number, number][]
  from: number | null
  to: number | null
  onPeriod: (from: number | null, to: number | null) => void
}

const W = 1000
const H = 74
const TOP = 6
const BASE = 54
const TAIL = 16 // px: the place of the bar of what lies beyond the axis
const BREAK = 22 // px: the break between it and the axis

function bins(data: [number, number][], from: number | null, to: number | null) {
  const total = data.reduce((n, [, c]) => n + c, 0)
  const first = data[0][0]
  const last = data[data.length - 1][0]
  let seen = 0
  let lo = first
  let hi = last
  let low = false
  for (const [y, c] of data) {
    seen += c
    if (!low && seen >= total * 0.01) { lo = y; low = true }
    if (seen >= total * 0.99) { hi = y; break }
  }
  const bulk = Math.max(1, hi - lo + 1)
  if (lo - first <= bulk / 4) lo = first
  if (last - hi <= bulk / 4) hi = last
  if (from !== null) lo = Math.min(lo, from)
  if (to !== null) hi = Math.max(hi, to)
  const span = Math.max(1, hi - lo + 1)
  const step = [1, 2, 5, 10, 20, 25, 50, 100].find((s) => span / s <= 130) ?? 100
  const tick = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500].find((s) => span / s <= 12) ?? 500
  lo = Math.floor(lo / tick) * tick
  const n = Math.max(1, Math.ceil((hi + 1 - lo) / step))
  hi = lo + n * step // the first year after the axis
  const counts = new Array<number>(n).fill(0)
  let before = 0
  let after = 0
  for (const [y, c] of data) {
    if (y < lo) before += c
    else if (y >= hi) after += c
    else counts[Math.floor((y - lo) / step)] += c
  }
  const ticks: number[] = []
  for (let y = lo; y <= hi; y += tick) ticks.push(y)
  return { lo, hi, step, n, counts, before, after, first, last, ticks, max: Math.max(...counts, before, after) }
}

/** A period as the result's heading says it; open at either end, or at both (every year). */
const yearsText = (from: number | null, to: number | null) =>
  from === null && to === null ? 'todos los años'
  : from === null ? `hasta ${to}` : to === null ? `desde ${from}` : from === to ? String(from) : `${from}–${to}`

export default function Histogram({ data, from, to, onPeriod }: Props) {
  const [svg, setSvg] = useState<SVGSVGElement | null>(null)
  const [width, setWidth] = useState(0)
  const [hover, setHover] = useState<{ bin: number; x: number; y: number } | null>(null)
  const [drag, setDrag] = useState<{ a: number; b: number } | null>(null)
  const b = useMemo(() => (data.length ? bins(data, from, to) : null), [data, from, to])
  useEffect(() => {
    if (!svg) return
    const watch = new ResizeObserver(() => setWidth(svg.clientWidth))
    watch.observe(svg)
    return () => watch.disconnect()
  }, [svg])
  if (!b) return null

  // Bars: -1 is what lies before the axis, 0 to n - 1 the axis's own, n what lies after it.
  const px = W / (width || 680)
  const L = b.before ? (TAIL + BREAK) * px : 0
  const R = W - (b.after ? (TAIL + BREAK) * px : 0)
  const bw = (R - L) / b.n
  const x = (year: number) => L + ((year - b.lo) / (b.hi - b.lo)) * (R - L)
  const left = (bin: number) => (bin === -1 ? 0 : bin === b.n ? R + BREAK * px : L + bin * bw)
  const wide = (bin: number) => (bin === -1 || bin === b.n ? TAIL * px : bw)
  const count = (bin: number) => (bin === -1 ? b.before : bin === b.n ? b.after : b.counts[bin] ?? 0)
  const startOf = (bin: number) => (bin === -1 ? null : bin === b.n ? b.hi : b.lo + bin * b.step)
  const endOf = (bin: number) => (bin === b.n ? null : bin === -1 ? b.lo - 1 : b.lo + bin * b.step + b.step - 1)
  const binAt = (clientX: number) => {
    const r = svg!.getBoundingClientRect()
    const at = ((clientX - r.left) / r.width) * W
    if (b.before && at < L) return -1
    if (b.after && at > R) return b.n
    return Math.max(0, Math.min(b.n - 1, Math.floor((at - L) / bw)))
  }
  const timed = from !== null || to !== null
  const inPeriod = (bin: number) => {
    if (!timed) return true
    const y0 = startOf(bin) ?? b.first
    const y1 = endOf(bin) ?? b.last
    return (to === null || y0 <= to) && (from === null || y1 >= from)
  }
  const tw = Math.min(24, Math.max(1.5, bw - Math.min(2, bw * 0.25)))
  const height = (c: number) => Math.max(2, (c / b.max) * (BASE - TOP))
  const dragged = drag && [Math.min(drag.a, drag.b), Math.max(drag.a, drag.b)]
  const some = (c: number) => `${fmt(c)} ${c === 1 ? 'afirmación' : 'afirmaciones'}`
  const tipText = dragged
    ? yearsText(startOf(dragged[0]), endOf(dragged[1]))
    : hover && `${hover.bin === -1 ? `antes de ${b.lo}` : hover.bin === b.n ? `desde ${b.hi}` : b.step === 1 ? startOf(hover.bin) : `${startOf(hover.bin)}–${endOf(hover.bin)}`} · ${some(count(hover.bin))}`
  const bars = [...(b.before ? [-1] : []), ...b.counts.map((_, k) => k), ...(b.after ? [b.n] : [])]
  // A break in the axis between it and a bar of what lies beyond: two short strokes across it.
  const breakAt = (gx: number) => `M${gx - 5 * px},${BASE + 5} L${gx - 1 * px},${BASE - 5} M${gx + 1 * px},${BASE + 5} L${gx + 5 * px},${BASE - 5}`

  return (
    <div className="ex-hist">
      <svg
        ref={setSvg} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
        aria-label="Afirmaciones por año. Arrastre para elegir un período."
        onPointerDown={(ev) => {
          const bin = binAt(ev.clientX)
          setDrag({ a: bin, b: bin })
          ev.currentTarget.setPointerCapture(ev.pointerId)
        }}
        onPointerMove={(ev) => {
          const bin = binAt(ev.clientX)
          setHover({ bin, x: ev.clientX, y: ev.clientY })
          if (drag) setDrag({ a: drag.a, b: bin })
        }}
        onPointerUp={() => {
          if (!dragged) return
          setDrag(null)
          onPeriod(startOf(dragged[0]), endOf(dragged[1]))
        }}
        onPointerLeave={() => { if (!drag) setHover(null) }}
      >
        {bars.map((k) => {
          const c = count(k)
          if (!c) return null
          const w = k === -1 || k === b.n ? Math.min(tw, TAIL * px) : tw
          return <rect key={k} className={inPeriod(k) ? 'bar in' : 'bar'} x={left(k) + (wide(k) - w) / 2} y={BASE - height(c)} width={w} height={height(c)} />
        })}
        <line className="axis" x1={L} x2={R} y1={BASE + 0.5} y2={BASE + 0.5} vectorEffect="non-scaling-stroke" />
        {b.before > 0 && (
          <>
            <line className="axis" x1={0} x2={TAIL * px} y1={BASE + 0.5} y2={BASE + 0.5} vectorEffect="non-scaling-stroke" />
            <path className="axis" d={breakAt((TAIL + BREAK / 2) * px)} vectorEffect="non-scaling-stroke" />
          </>
        )}
        {b.after > 0 && (
          <>
            <line className="axis" x1={W - TAIL * px} x2={W} y1={BASE + 0.5} y2={BASE + 0.5} vectorEffect="non-scaling-stroke" />
            <path className="axis" d={breakAt(R + (BREAK / 2) * px)} vectorEffect="non-scaling-stroke" />
          </>
        )}
        {timed && !dragged && (
          <rect
            className="period" vectorEffect="non-scaling-stroke" y={TOP - 4} height={BASE - TOP + 5}
            x={from === null ? 0 : x(from)} width={Math.max(2, (to === null ? W : x(to + 1)) - (from === null ? 0 : x(from)))}
          />
        )}
        {dragged ? (
          <rect
            className="period" vectorEffect="non-scaling-stroke" y={TOP - 4} height={BASE - TOP + 5}
            x={left(dragged[0])} width={left(dragged[1]) + wide(dragged[1]) - left(dragged[0])}
          />
        ) : hover && (
          <rect className="hover" y={2} height={BASE - 1} x={left(hover.bin)} width={wide(hover.bin)} />
        )}
      </svg>
      <div className="ex-hist-ticks" aria-hidden="true">
        {b.before > 0 && <span className="start" style={{ left: 0 }}>antes</span>}
        {b.ticks.map((y, i) => (
          <span key={y} className={i === 0 ? 'start' : R - x(y) < 20 ? 'end' : undefined} style={{ left: `${(x(y) / W) * 100}%` }}>{y}</span>
        ))}
        {b.after > 0 && <span className="end" style={{ left: '100%' }}>después</span>}
      </div>
      {tipText && hover && (
        <div className="ex-tip" style={{ left: Math.min(window.innerWidth - 220, hover.x + 12), top: hover.y + 14 }}>{tipText}</div>
      )}
    </div>
  )
}
