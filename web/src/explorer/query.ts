// A query of the explorer: a set of conditions on statements, all of which must hold. It lives
// in the page's URL (/explorar?e=…&desde=…), so that any view can be linked and reached again
// with the back button, and it goes to the API with the same parameters (kgapp/explorer.py).

import type { EntityType, Explored, Part } from './types'

export type Query = {
  /** Up to three entities, each in any role or in one. */
  entities: { key: string; role: string | null }[]
  /** With several entities: the statements of any of them, instead of those that join at least two. */
  any: boolean
  from: number | null
  to: number | null
  /** Without a period: also the statements with no time. */
  undated: boolean
  /** With a period: also the wider spans that include it. */
  wider: boolean
  predicates: string[]
  types: EntityType[]
  sources: string[]
  part: Part | null
  /** Only statements with three or more participants. */
  nary: boolean
  text: string
}

export const MAX_ENTITIES = 3
export const TYPES: EntityType[] = ['PERSON', 'ORG', 'PLACE', 'EVENT', 'WORK', 'ROLE', 'OTHER']
const KEYS = ['e', 'modo', 'desde', 'hasta', 'sinfecha', 'amplios', 'p', 'tipo', 'fuente', 'parte', 'participantes', 'texto']

export const blank = (): Query => ({
  entities: [], any: false, from: null, to: null, undated: true, wider: true,
  predicates: [], types: [], sources: [], part: null, nary: false, text: '',
})

const year = (v: string | null): number | null => {
  if (v === null || !/^\d{1,4}$/.test(v.trim())) return null
  const n = Number(v)
  return n >= 1 ? n : null
}

export function readQuery(params: URLSearchParams): Query {
  const q = blank()
  for (const item of params.getAll('e')) {
    const at = item.indexOf('~')
    const key = at < 0 ? item : item.slice(0, at)
    const role = at < 0 ? null : item.slice(at + 1).trim() || null
    if (/^e_[0-9a-f]{12}$/.test(key) && !q.entities.some((x) => x.key === key) && q.entities.length < MAX_ENTITIES) {
      q.entities.push({ key, role })
    }
  }
  q.any = params.get('modo') === 'cualquiera' && q.entities.length > 1
  q.from = year(params.get('desde'))
  q.to = year(params.get('hasta'))
  if (q.from !== null && q.to !== null && q.from > q.to) [q.from, q.to] = [q.to, q.from]
  q.undated = params.get('sinfecha') !== 'no'
  q.wider = params.get('amplios') !== 'no'
  q.predicates = [...new Set(params.getAll('p').filter((k) => /^p_[0-9a-f]{12}$/.test(k)))]
  q.types = [...new Set(params.getAll('tipo'))].filter((t): t is EntityType => (TYPES as string[]).includes(t))
  q.sources = [...new Set(params.getAll('fuente').filter(Boolean))]
  const part = params.get('parte')
  q.part = part === 'presentacion' || part === 'cronologia' ? part : null
  q.nary = Number(params.get('participantes')) >= 3
  q.text = (params.get('texto') ?? '').trim().replace(/\s+/g, ' ').slice(0, 200)
  return q
}

/** The query as URL parameters, on top of whatever else the URL carries (the graph). */
export function writeQuery(q: Query, base: URLSearchParams = new URLSearchParams()): URLSearchParams {
  const out = new URLSearchParams(base)
  for (const k of KEYS) out.delete(k)
  for (const x of q.entities) out.append('e', x.role ? `${x.key}~${x.role}` : x.key)
  if (q.any && q.entities.length > 1) out.set('modo', 'cualquiera')
  if (q.from !== null) out.set('desde', String(q.from))
  if (q.to !== null) out.set('hasta', String(q.to))
  // Each of these two applies in one case only, and does not outlive it.
  if (!q.undated && q.from === null && q.to === null) out.set('sinfecha', 'no')
  if (!q.wider && (q.from !== null || q.to !== null)) out.set('amplios', 'no')
  for (const p of q.predicates) out.append('p', p)
  for (const t of q.types) out.append('tipo', t)
  for (const s of q.sources) out.append('fuente', s)
  if (q.part) out.set('parte', q.part)
  if (q.nary) out.set('participantes', '3')
  if (q.text) out.set('texto', q.text)
  return out
}

export const timed = (q: Query) => q.from !== null || q.to !== null

export const isEmpty = (q: Query) =>
  !(q.entities.length || timed(q) || q.predicates.length || q.types.length || q.sources.length || q.part || q.nary || q.text)

/** Whether a URL of the explorer asks for something (the start page asks for nothing). */
export const hasExplorerQuery = (params: URLSearchParams) => !isEmpty(readQuery(params))

/** The same query for the API, which reads the page's own parameters. */
export const apiQuery = (q: Query) => writeQuery(q).toString()

export const periodText = (q: Query) =>
  q.from !== null && q.to !== null ? (q.from === q.to ? String(q.from) : `${q.from}–${q.to}`)
  : q.from !== null ? `desde ${q.from}` : q.to !== null ? `hasta ${q.to}` : ''

/** The query in words, with the names the graph gives to what it mentions. */
export function titleOf(q: Query, named: Explored['query'] | null): string {
  const parts: string[] = []
  if (q.entities.length) {
    const names = q.entities.map((x) => {
      const name = named?.entities.find((e) => e.key === x.key)?.name ?? '…'
      return x.role ? `${name} (${x.role})` : name
    })
    const glue = q.any ? ' o ' : names.length > 2 ? ' · ' : ' y '
    parts.push(names.join(glue) + (names.length > 2 && !q.any ? ' (entre ellas)' : ''))
  }
  if (q.predicates.length) {
    parts.push(q.predicates.map((k) => `«${named?.predicates.find((p) => p.key === k)?.label ?? '…'}»`).join(' o '))
  }
  if (q.sources.length) {
    const titles = q.sources.map((s) => `«${named?.sources.find((x) => x.stem === s)?.title ?? s}»`)
    parts.push((titles.length > 1 ? 'Minisitios ' : 'Minisitio ') + titles.join(' o '))
  }
  if (q.text) parts.push(`oraciones con «${q.text}»`)
  if (timed(q)) parts.push(periodText(q))
  return parts.join(' · ') || 'Afirmaciones'
}
