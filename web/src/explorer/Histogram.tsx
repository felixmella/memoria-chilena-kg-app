// The timeline of a result: how its statements spread over time, without the period condition,
// with the chosen period darker. Dragging over it sets the period.

import { useMemo, useRef, useState } from 'react'
import { fmt } from '../api'

type Props = {
  /** [year, statements] for every year that has any. */
  data: [number, number][]
  from: number | null
  to: number | null
  onPeriod: (from: number, to: number) => void
}

const W = 1000
const H = 74
const TOP = 6
const BASE = 54

/** The years in bins: a handful of statements centuries away would flatten the scale, so the
    axis runs from the 1st to the 99th centile (and the period, if any), the rest clamped in. */
function bins(data: [number, number][], from: number | null, to: number | null) {
  const total = data.reduce((n, [, c]) => n + c, 0)
  let seen = 0
  let lo = data[0][0]
  let hi = data[data.length - 1][0]
  let low = false
  for (const [y, c] of data) {
    seen += c
    if (!low && seen >= total * 0.01) { lo = y; low = true }
    if (seen >= total * 0.99) { hi = y; break }
  }
  if (from !== null) lo = Math.min(lo, from)
  if (to !== null) hi = Math.max(hi, to)
  const span = Math.max(1, hi - lo + 1)
  const step = [1, 2, 5, 10, 20, 25, 50, 100].find((s) => span / s <= 130) ?? 100
  lo = Math.floor(lo / step) * step
  hi = Math.ceil((hi + 1) / step) * step
  const n = Math.max(1, Math.round((hi - lo) / step))
  const counts = new Array<number>(n).fill(0)
  for (const [y, c] of data) counts[Math.max(0, Math.min(n - 1, Math.floor((y - lo) / step)))] += c
  const tick = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500].find((s) => (hi - lo) / s <= 12) ?? 500
  const ticks: number[] = []
  for (let y = Math.ceil(lo / tick) * tick; y <= hi; y += tick) ticks.push(y)
  return { lo, hi, step, n, counts, ticks, max: Math.max(...counts) }
}

export default function Histogram({ data, from, to, onPeriod }: Props) {
  const svg = useRef<SVGSVGElement>(null)
  const [hover, setHover] = useState<{ bin: number; x: number; y: number } | null>(null)
  const [drag, setDrag] = useState<{ a: number; b: number } | null>(null)
  const b = useMemo(() => (data.length ? bins(data, from, to) : null), [data, from, to])
  if (!b) return null

  const binAt = (clientX: number) => {
    const r = svg.current!.getBoundingClientRect()
    const at = Math.max(0, Math.min(0.9999, (clientX - r.left) / r.width))
    return Math.floor(at * b.n)
  }
  const yearOfBin = (bin: number) => b.lo + bin * b.step
  const timed = from !== null || to !== null
  const inPeriod = (bin: number) => {
    const y0 = yearOfBin(bin)
    return !timed || ((to === null || y0 <= to) && (from === null || y0 + b.step - 1 >= from))
  }
  const bw = W / b.n
  const tw = Math.min(24, Math.max(1.5, bw - Math.min(2, bw * 0.25)))
  const x = (year: number) => ((year - b.lo) / (b.hi - b.lo)) * W
  const dragged = drag && [Math.min(drag.a, drag.b), Math.max(drag.a, drag.b)]
  const tipText = dragged
    ? `${yearOfBin(dragged[0])}–${yearOfBin(dragged[1]) + b.step - 1}`
    : hover && `${b.step === 1 ? yearOfBin(hover.bin) : `${yearOfBin(hover.bin)}–${yearOfBin(hover.bin) + b.step - 1}`} · ${fmt(b.counts[hover.bin])} ${b.counts[hover.bin] === 1 ? 'afirmación' : 'afirmaciones'}`

  return (
    <div className="ex-hist">
      <svg
        ref={svg} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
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
          onPeriod(yearOfBin(dragged[0]), yearOfBin(dragged[1]) + b.step - 1)
        }}
        onPointerLeave={() => { if (!drag) setHover(null) }}
      >
        {b.counts.map((c, k) => {
          if (!c) return null
          const h = Math.max(2, (c / b.max) * (BASE - TOP))
          return <rect key={k} className={inPeriod(k) ? 'bar in' : 'bar'} x={k * bw + (bw - tw) / 2} y={BASE - h} width={tw} height={h} />
        })}
        <line className="axis" x1={0} x2={W} y1={BASE + 0.5} y2={BASE + 0.5} vectorEffect="non-scaling-stroke" />
        {timed && !dragged && (
          <rect
            className="period" vectorEffect="non-scaling-stroke" y={TOP - 4} height={BASE - TOP + 5}
            x={x(Math.max(b.lo, from ?? b.lo))} width={Math.max(2, x(Math.min(b.hi, (to ?? b.hi - 1) + 1)) - x(Math.max(b.lo, from ?? b.lo)))}
          />
        )}
        {dragged ? (
          <rect className="period" vectorEffect="non-scaling-stroke" y={TOP - 4} height={BASE - TOP + 5} x={dragged[0] * bw} width={(dragged[1] - dragged[0] + 1) * bw} />
        ) : hover && (
          <rect className="hover" y={2} height={BASE - 1} x={hover.bin * bw} width={bw} />
        )}
      </svg>
      <div className="ex-hist-ticks" aria-hidden="true">
        {b.ticks.map((y) => <span key={y} style={{ left: `${((y - b.lo) / (b.hi - b.lo)) * 100}%` }}>{y}</span>)}
      </div>
      {tipText && hover && (
        <div className="ex-tip" style={{ left: Math.min(window.innerWidth - 220, hover.x + 12), top: hover.y + 14 }}>{tipText}</div>
      )}
    </div>
  )
}
