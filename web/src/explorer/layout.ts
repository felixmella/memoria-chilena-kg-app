// The layout of the explorer's drawing: a chronology drawn as a graph (docs/EXPLORER.md).
//
//   year │ [subject] ──▸ ⟦ predicate  role «literal»   date ⟧ ── role ──▸ [participant]
//
// One row per statement, in the order the server gives them. Whoever carries out the fact
// (role `sujeto`) is on the left, every other participant on the right, each on an edge that
// carries its role. An entity is one box for the rows that name it one after another with
// nothing between them on that side, so no edge ever crosses another; the entities of the
// query are lanes that run the whole drawing. Everything here is computed from measured text:
// the same statements in the same width always give the same drawing.

import { clip, width } from './measure'
import { fmtInRow, sitsAt, yearLabel } from './time'
import type { EntityRef, Statement } from './types'

export const L = {
  gutter: 62,          // the margin of the years
  boxWide: 300, boxMax: 190, boxLeast: 130, boxH: 22,   // a name's box: with room to spare, usual, in a narrow pane
  portH: 24,           // a participant's share of a row's height
  pillMax: 340, pillLeast: 190, pillMin: 56, pillH: 26, lineH: 16, maxLines: 5,
  fan: 14, roleL: 8, roleR: 60, roleMax: 128, channel: 46, laneGap: 15,
  rowGap: 7, yearGap: 11, sectionGap: 22, sectionH: 34,
  runMax: 8, runSpan: 200,   // a shared box serves at most this many rows, this far apart
  maxPorts: 8, top: 12,
}

export type Tok = { c: 'pred' | 'role' | 'lit'; t: string; x: number }
/** The text of a statement's box: its predicate, then each literal with its role. */
export type PillText = { lines: Tok[][]; date: string; dateLine: number; used: number; cut: boolean }

export type Port = { e: string; role: string; y: number; lane: number | null; k: number; box: Box | null }
export type Box = { id: number; e: string; side: 'L' | 'R'; ports: Port[]; x: number; y: number; w: number; h: number; n: number }
export type Lane = { e: string; k: number; side: 'L' | 'R'; x: number; y1: number; y2: number }
export type Row = {
  i: number
  st: Statement          // stands for the row
  all: Statement[]       // every statement folded into it (identical ones, from different sentences)
  left: Port[]
  right: Port[]
  moreL: number
  moreR: number
  text: PillText
  pw: number
  ph: number
  top: number
  h: number
  cy: number
}
export type Mark =
  | { kind: 'year'; y: number; label: string; century: boolean }
  | { kind: 'section'; y: number; label: string; note: string }
export type Columns = { axis: number; boxL: number; laneL0: number; pill: number; pillR: number; laneR0: number; boxR: number }
export type Layout = {
  rows: Row[]
  boxes: Box[]
  lanes: Lane[]
  marks: Mark[]
  /** The stretches of the time axis: one per run of dated rows. */
  axis: [number, number][]
  X: Columns
  /** The room of a role on an edge: a longer one is cut, and read whole on pointing at it. */
  role: number
  /** How wide the two columns of boxes are: the subjects', the other participants'. */
  columns: [number, number]
  width: number
  height: number
}

type Word = { c: Tok['c']; t: string; gap: number }

/** A statement's text flowed into its box, word by word, over at most `maxLines` lines. What
    does not fit ends in an ellipsis (`cut`), and is read in full on pointing at the row. */
export function pillText(st: Statement, inner: number, times = 1, maxLines = L.maxLines): PillText {
  const space = { pred: width(' ', 'pred'), lit: width(' ', 'lit'), role: width(' ', 'role') }
  const words: Word[] = []
  st.predicate.split(/\s+/).filter(Boolean).forEach((w) => words.push({ c: 'pred', t: w, gap: space.pred }))
  for (const a of st.args) {
    if (!('literal' in a)) continue
    words.push({ c: 'role', t: a.role, gap: 9 })
    const lit = `«${a.literal.trim()}»`.split(/\s+/)
    lit.forEach((w, k) => words.push({ c: 'lit', t: w, gap: k === 0 ? 4 : space.lit }))
  }
  // At the right end: what the row adds to the year in the margin, and how many sentences say it.
  const date = [fmtInRow(st.time), times > 1 ? `×${times}` : ''].filter(Boolean).join('  ')
  const dw = date ? width(date, 'date') + 12 : 0
  const dateLine = dw && inner - dw < 96 ? 1 : 0     // a long date beside a narrow statement goes on the second line
  const room = (line: number) => inner - (line === dateLine ? dw : 0)

  const lines: Tok[][] = [[]]
  const wide = [0]
  let x = 0
  let cut = false
  for (let i = 0; i < words.length; i++) {
    const w = words[i]
    const ww = width(w.t, w.c)
    let line = lines.length - 1
    let gap = x === 0 ? 0 : w.gap
    // A role stays with the beginning of its literal: it does not end a line alone.
    const next = w.c === 'role' ? words[i + 1] : undefined
    const need = ww + (next ? next.gap + Math.min(width(next.t, next.c), 48) : 0)
    if (x > 0 && x + gap + need > room(line)) {
      if (lines.length >= maxLines) { cut = true; break }
      lines.push([]); wide.push(0)
      line++; x = 0; gap = 0
    }
    const fits = room(line) - x - gap
    const t = ww <= fits ? w.t : clip(w.t, w.c, Math.max(20, fits))    // a word wider than a whole line
    if (t !== w.t) cut = true
    lines[line].push({ c: w.c, t, x: x + gap })
    x += gap + width(t, w.c)
    wide[line] = x
  }
  if (cut) {
    // Mark where the text stops, if the last word shown does not say so already.
    const line = lines.length - 1
    const last = lines[line][lines[line].length - 1]
    if (last && !last.t.endsWith('…')) {
      const fits = room(line) - last.x
      last.t = width(last.t + '…', last.c) <= fits ? last.t + '…' : clip(last.t, last.c, Math.max(14, fits))
      wide[line] = last.x + width(last.t, last.c)
    }
  }
  if (dateLine === 1 && lines.length === 1) { lines.push([]); wide.push(0) }
  const used = Math.max(...wide.map((w, line) => w + (line === dateLine ? dw : 0)))
  // Words of one kind that follow each other on a line are one run of text.
  const joined = lines.map((line) => line.reduce<Tok[]>((runs, tok) => {
    const prev = runs[runs.length - 1]
    if (prev && prev.c === tok.c && tok.c !== 'role') prev.t += ' ' + tok.t
    else runs.push({ ...tok })
    return runs
  }, []))
  return { lines: joined, date, dateLine, used, cut }
}

/** Positions that keep their order and their distance, as close as possible to the wanted ones
    (isotonic regression, pooling adjacent violators). */
function spread(items: { want: number; h: number }[]): number[] {
  const n = items.length
  if (!n) return []
  const off = new Array<number>(n).fill(0)
  for (let i = 1; i < n; i++) off[i] = off[i - 1] + (items[i - 1].h + items[i].h) / 2 + 2
  const blocks: { sum: number; n: number }[] = []
  for (let i = 0; i < n; i++) {
    blocks.push({ sum: items[i].want - off[i], n: 1 })
    while (blocks.length > 1) {
      const a = blocks[blocks.length - 2]
      const b = blocks[blocks.length - 1]
      if (a.sum / a.n <= b.sum / b.n) break
      blocks.pop()
      a.sum += b.sum
      a.n += b.n
    }
  }
  const out: number[] = []
  let i = 0
  for (const b of blocks) for (let k = 0; k < b.n; k++, i++) out.push(b.sum / b.n + off[i])
  return out
}

/** The drawing of some statements in a pane `avail` pixels wide. `groups`: one per row, the
    statements folded into it; `focal`: the entities of the query, in its order; `margin`: room
    left of the years for a label per row (the number of a citation, in the questions). */
export function layout(groups: Statement[][], entities: Record<string, EntityRef>, focal: string[], avail: number, margin = 0): Layout {
  // Everything gets the width it asks for while the pane has it. In a narrower pane the long
  // names give way first, then the long roles, then the statements (their text takes more
  // lines), then the names again.
  let pill = L.pillMax
  let box = L.boxWide
  let role = L.roleMax
  const draw = () => layoutWith(groups, entities, focal, pill, box, role, margin)
  let lay = draw()
  // The widest boxes with which the drawing fits: one column may be at the limit, or both.
  const boxesThatFit = (least: number) => {
    const [lo, hi] = [Math.min(...lay.columns), Math.max(...lay.columns)]
    const room = avail - (lay.width - lo - hi)
    return Math.max(least, Math.min(box, Math.floor(room >= 2 * lo ? room - lo : room / 2)))
  }
  if (lay.width > avail) { box = boxesThatFit(L.boxMax); lay = draw() }
  if (lay.width > avail && lay.role > L.roleR) { role = Math.max(L.roleR, Math.floor(lay.role - (lay.width - avail))); lay = draw() }
  if (lay.width > avail) { pill = Math.max(L.pillLeast, Math.floor(lay.X.pillR - lay.X.pill - (lay.width - avail))); lay = draw() }
  if (lay.width > avail) { box = boxesThatFit(L.boxLeast); lay = draw() }
  return lay
}

const SECTION = {
  amplio: ['Períodos más amplios', 'empezaron antes y abarcan estos años; del más acotado al más amplio'],
  sinfecha: ['Sin fecha', 'el texto no dice cuándo'],
} as const

function layoutWith(
  groups: Statement[][], entities: Record<string, EntityRef>, focalList: string[], pillMax: number, boxMax: number, roleMax: number,
  margin: number,
): Layout {
  const gutter = L.gutter + margin
  const focal = new Map(focalList.map((e, i) => [e, i]))
  const port = (e: string, role: string): Port => ({ e, role, y: 0, lane: null, k: 0, box: null })

  // 1. What each row holds: subjects on the left, every other entity on the right.
  const rows: Row[] = groups.map((all, i) => {
    const st = all[0]
    let left: Port[] = []
    let right: Port[] = []
    for (const a of st.args) {
      if (!('entity' in a)) continue
      if (a.role === 'sujeto') { if (!left.some((p) => p.e === a.entity)) left.push(port(a.entity, a.role)) }
      else right.push(port(a.entity, a.role))
    }
    const moreL = Math.max(0, left.length - L.maxPorts)
    const moreR = Math.max(0, right.length - L.maxPorts)
    left = left.slice(0, L.maxPorts)
    right = right.slice(0, L.maxPorts)
    const text = pillText(st, pillMax - 20, all.length)
    const ph = text.lines.length === 1 ? L.pillH : 10 + L.lineH * text.lines.length
    return { i, st, all, left, right, moreL, moreR, text, pw: Math.max(L.pillMin, Math.ceil(text.used + 20)), ph, top: 0, h: 0, cy: 0 }
  })

  // Within a row the order of the participants is free. The entity that closes the row above
  // goes first, and one that the row below also names goes last: then the two rows share its
  // box. The entities of the query (lanes) stay on top.
  for (const side of ['left', 'right'] as const) {
    let above: string | null = null
    for (let k = 0; k < rows.length; k++) {
      const ports = rows[k][side]
      const lanes = ports.filter((p) => focal.has(p.e))
      const rest = ports.filter((p) => !focal.has(p.e))
      if (!rest.length) { rows[k][side] = lanes; continue }
      let below: Set<string> | null = null
      for (let j = k + 1; j < rows.length && !below; j++) {
        const nx = rows[j][side].filter((p) => !focal.has(p.e))
        if (nx.length) below = new Set(nx.map((p) => p.e))
      }
      const first = rest.find((p) => p.e === above)
      const others = rest.filter((p) => p !== first)
      const last = below ? [...others].reverse().find((p) => below.has(p.e)) : undefined
      const ordered = [...(first ? [first] : []), ...others.filter((p) => p !== last), ...(last ? [last] : [])]
      rows[k][side] = [...lanes, ...ordered]
      above = ordered[ordered.length - 1].e
    }
  }

  // 2. Columns.
  const sides = { L: new Map<string, Port[]>(), R: new Map<string, Port[]>() }
  for (const r of rows) {
    for (const [side, ports] of [['L', r.left], ['R', r.right]] as const) {
      for (const p of ports) {
        if (!sides[side].has(p.e)) sides[side].set(p.e, [])
        sides[side].get(p.e)!.push(p)
      }
    }
  }
  const lanesOf = (side: 'L' | 'R') =>
    [...sides[side].keys()].filter((e) => focal.has(e)).sort((a, b) => sides[side].get(b)!.length - sides[side].get(a)!.length)
  const laneL = lanesOf('L')
  const laneR = lanesOf('R')
  const boxW = (e: string) => Math.min(boxMax, Math.ceil(width(entities[e]?.name ?? e, 'ent')) + 35)
  const maxBox = (side: 'L' | 'R') => Math.max(0, ...[...sides[side].keys()].filter((e) => !focal.has(e)).map(boxW))
  const lw = maxBox('L')
  const rw = maxBox('R')
  const pillW = Math.max(L.pillMin, ...rows.map((r) => r.pw))
  const roleW = Math.min(roleMax, Math.ceil(Math.max(0, ...rows.flatMap((r) => r.right.map((p) => width(p.role, 'role'))))))
  const boxL = gutter + 6 + lw                                                // right edge of the left boxes
  const laneL0 = boxL + (lw ? L.channel : 0) + (laneL.length ? 8 : 0)          // leftmost left lane
  const pill = laneL0 + (laneL.length ? (laneL.length - 1) * L.laneGap + 6 : 0) + L.fan + L.roleL
  const pillR = pill + pillW                                                   // right edge of the widest statement
  const laneR0 = pillR + L.fan + roleW + 22                                    // first right lane
  const boxR = laneR.length ? laneR0 + (laneR.length - 1) * L.laneGap + 26 : pillR + L.fan + roleW + L.channel
  const X: Columns = { axis: gutter - 10, boxL, laneL0, pill, pillR, laneR0, boxR }
  const total = Math.ceil((rw ? boxR + rw : laneR.length ? laneR0 + (laneR.length - 1) * L.laneGap + 8 : pillR + 8) + 14)
  const laneX = (side: 'L' | 'R', e: string) =>
    side === 'L' ? laneL0 + (laneL.length - 1 - laneL.indexOf(e)) * L.laneGap : laneR0 + laneR.indexOf(e) * L.laneGap

  // 3. Rows: vertical positions. The year is marked where it changes; the wider periods and
  // the statements with no time each open a section.
  let y = L.top
  let prevLabel: string | null = null
  let prevTier: Statement['tier'] | null = null
  const marks: Mark[] = []
  const axis: [number, number][] = []
  for (const r of rows) {
    const tier = r.st.tier
    let yearMark: Extract<Mark, { kind: 'year' }> | null = null
    if (tier !== 'periodo' && tier !== prevTier) {
      if (r !== rows[0]) y += L.sectionGap
      marks.push({ kind: 'section', y, label: SECTION[tier][0], note: SECTION[tier][1] })
      y += L.sectionH
      prevLabel = null
    } else if (tier === 'periodo') {
      const label = yearLabel(r.st.time)
      if (label !== null && label !== prevLabel) {
        if (prevLabel !== null) y += L.yearGap
        yearMark = { kind: 'year', y, label, century: r.st.time.kind === 'century' }
        marks.push(yearMark)
      }
      prevLabel = label
    }
    const nL = r.left.length + (r.moreL ? 1 : 0)
    const nR = r.right.length + (r.moreR ? 1 : 0)
    r.h = Math.max(r.ph, nL * L.portH - 2, nR * L.portH - 2)
    r.top = y
    r.cy = y + r.h / 2
    r.left.forEach((p, k) => { p.y = r.cy + (k - (nL - 1) / 2) * L.portH })
    r.right.forEach((p, k) => { p.y = r.cy + (k - (nR - 1) / 2) * L.portH })
    if (yearMark) yearMark.y = r.cy                 // the year is written beside the first of its rows
    if (sitsAt(r.st.time)) {
      if (tier === prevTier && axis.length) axis[axis.length - 1][1] = r.cy
      else axis.push([r.cy, r.cy])
    }
    prevTier = tier
    y += r.h + L.rowGap
  }
  const height = y + 10

  // 4. Boxes: an entity is one box for the participants that follow one another with nothing
  // between them on that side, a lane's included: then no edge passes over another connection.
  const boxes: Box[] = []
  const count = new Map<string, number>()
  for (const side of ['L', 'R'] as const) {
    const column: Box[] = []
    let cur: Box | null = null
    for (const r of rows) {
      for (const p of side === 'L' ? r.left : r.right) {
        if (focal.has(p.e)) { p.lane = laneX(side, p.e); p.k = focal.get(p.e)!; cur = null; continue }
        count.set(p.e, (count.get(p.e) ?? 0) + 1)
        if (!cur || cur.e !== p.e || cur.ports.length >= L.runMax || p.y - cur.ports[0].y > L.runSpan) {
          cur = { id: 0, e: p.e, side, ports: [], x: 0, y: 0, w: boxW(p.e), h: L.boxH, n: 0 }
          column.push(cur)
        }
        cur.ports.push(p)
        p.box = cur
      }
    }
    const ys = spread(column.map((b) => ({ want: (b.ports[0].y + b.ports[b.ports.length - 1].y) / 2, h: b.h })))
    column.forEach((b, k) => {
      b.y = ys[k]
      b.x = side === 'L' ? boxL - b.w : boxR
      boxes.push(b)
    })
  }
  boxes.forEach((b, k) => { b.id = k; b.n = count.get(b.e) ?? 1 })

  const lanes: Lane[] = []
  if (rows.length) {
    const y1 = rows[0].top + 4
    const y2 = rows[rows.length - 1].top + rows[rows.length - 1].h - 4
    for (const [side, list] of [['L', laneL], ['R', laneR]] as const) {
      for (const e of list) lanes.push({ e, k: focal.get(e)!, side, x: laneX(side, e), y1, y2 })
    }
  }
  return { rows, boxes, lanes, marks, axis, X, role: roleW, columns: [lw, rw], width: total, height }
}
