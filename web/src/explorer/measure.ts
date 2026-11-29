// The width of text, before it is drawn: the layout is computed, so every label is measured
// first. The faces are those of the drawing (styles.css, "the explorer's drawing"): they must
// stay the same in both places.

export const FACES = {
  pred: 'italic 500 13px Roboto',
  lit: '12.5px "Source Serif 4"',
  role: '10.5px "Cascadia Mono", Consolas, ui-monospace, monospace',
  ent: '12.5px Roboto',
  date: '11px Roboto',
  year: '500 12.5px Roboto',
} as const
export type Face = keyof typeof FACES

let ctx: CanvasRenderingContext2D | null = null
const cache = new Map<string, number>()

export function width(text: string, face: Face): number {
  const key = face + '|' + text
  let w = cache.get(key)
  if (w === undefined) {
    ctx ??= document.createElement('canvas').getContext('2d')
    if (!ctx) return text.length * 7
    ctx.font = FACES[face]
    w = ctx.measureText(text).width
    cache.set(key, w)
  }
  return w
}

/** The text, or as much of it as fits in `max` pixels, ending in an ellipsis. */
export function clip(text: string, face: Face, max: number): string {
  if (width(text, face) <= max) return text
  let lo = 0
  let hi = text.length
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1
    if (width(text.slice(0, mid).trimEnd() + '…', face) <= max) lo = mid
    else hi = mid - 1
  }
  return text.slice(0, lo).trimEnd() + '…'
}

/** Resolves once the drawing's fonts are loaded: widths measured before would be another font's. */
export function fontsReady(): Promise<void> {
  if (!document.fonts) return Promise.resolve()
  const faces = ['13px Roboto', '500 13px Roboto', 'italic 500 13px Roboto', '12.5px "Source Serif 4"']
  return Promise.all(faces.map((f) => document.fonts.load(f)))
    .then(() => document.fonts.ready)
    .then(() => { cache.clear() }, () => { cache.clear() })
}
