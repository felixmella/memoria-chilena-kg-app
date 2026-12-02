// The app server's API (kgapp/main.py). Every call is a read, except a question (view 3), which
// the server answers with a model and keeps in its own log.

import type { Answer, AskEvent, AskExample, AskStatus } from './ask/types'
import type { EntityCard, Explored, StatementDetail, Suggestion } from './explorer/types'

export type Counts = {
  Source: number
  Entity: number
  Predicate: number
  Statement: number
  relationships: number
}

export type GraphInfo = {
  name: string
  label: string
  summary: string
  dev: boolean
  minisites: number
  counts: Counts
  extraction_method: string
  extraction_model: string
  judge_model: string
  embeddings_model: string
  doc_parts: { presentacion: number; cronologia: number }
  exported_at: string
  description: string
}

export type GraphStatus =
  | { name: string; online: true; counts: Counts; matches_catalogue: boolean }
  | { name: string; online: false; error: string }

export type Example = {
  number: string
  title: string
  section: string
  kind: 'grafo' | 'tabla'
  apoc: boolean
  /** Shown first in the Cypher view: the examples that draw the graph best. */
  featured: boolean
  /** On the grafo final, whose figures the examples give. */
  description: string
  /** On the grafo de tripletas, where the query gives something else there ('' where it does not). */
  triples: string
  query: string
}

export type Attribution = { author: string; license: string; license_url: string }

export type SourceSummary = {
  stem: string
  title: string
  url: string
  narrative_chars: number
  chronology_chars: number
  chronology_entries: number
  links: number
}

export type SourceList = {
  source: string
  license: string
  listing: string
  collected_at: string
  attribution: Attribution
  minisites: SourceSummary[]
}

export type SourcePart = { part: 'presentacion' | 'cronologia'; doc_id: string; text: string }

export type SourceDoc = SourceSummary & {
  epigraph: string | null
  site_notes: string | null
  collected_at: string
  attribution: Attribution
  parts: SourcePart[]
}

export type Download = {
  file: string
  kind: 'graph' | 'texts'
  label: string
  bytes: number
  graph?: string
  triples?: boolean
  counts?: Counts
  minisites?: number
}

async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(path, { signal })
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      if (body?.detail) detail = body.detail
    } catch {
      /* not JSON */
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  graphs: () => get<{ default: string; graphs: GraphInfo[] }>('/api/graphs'),
  status: (name: string) => get<GraphStatus>(`/api/graphs/${encodeURIComponent(name)}/status`),
  examples: () => get<Example[]>('/api/examples'),
  sources: () => get<SourceList>('/api/sources'),
  source: (stem: string) => get<SourceDoc>(`/api/sources/${encodeURIComponent(stem)}`),
  downloads: () => get<Download[]>('/api/downloads'),
  // The explorer (kgapp/explorer.py). `query` is the page's own URL parameters; `from` continues
  // a result from that statement on.
  explore: (graph: string, query: string, from = 0, signal?: AbortSignal) =>
    get<Explored>(`${graphPath(graph)}/explore?${query}${from ? `&fila=${from}` : ''}`, signal),
  searchEntities: (graph: string, text: string, signal?: AbortSignal) =>
    get<Suggestion[]>(`${graphPath(graph)}/entities?q=${encodeURIComponent(text)}`, signal),
  entity: (graph: string, key: string, signal?: AbortSignal) =>
    get<EntityCard>(`${graphPath(graph)}/entities/${encodeURIComponent(key)}`, signal),
  statement: (graph: string, id: string, signal?: AbortSignal) =>
    get<StatementDetail>(`${graphPath(graph)}/statements/${encodeURIComponent(id)}`, signal),
}

const graphPath = (graph: string) => `/api/graphs/${encodeURIComponent(graph)}`

/** The questions are paused: the provider refused the key. Not a fault; `message` says why. */
export class Paused extends Error {}

/** The questions (kgapp/ask.py). */
export const ask = {
  status: () => get<AskStatus>('/api/ask'),
  examples: (graph: string) => get<AskExample[]>(`${graphPath(graph)}/ask/examples`),
  answer: (id: string, signal?: AbortSignal) => get<Answer>(`/api/answers/${encodeURIComponent(id)}`, signal),
  /** Ask a question. The server answers one JSON object per line: each step as it finishes
      (`onEvent`), and last the answer, which this returns. `again`: ask the model even if an
      answer to this question is kept. */
  question: async (graph: string, question: string, again: boolean, onEvent: (e: AskEvent) => void, signal?: AbortSignal): Promise<Answer> => {
    const res = await fetch(`${graphPath(graph)}/ask`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question, again }), signal,
    })
    if (!res.ok || !res.body) {
      let detail = `${res.status} ${res.statusText}`
      try {
        const body = await res.json()
        if (typeof body?.detail === 'string') detail = body.detail
      } catch {
        /* not JSON */
      }
      throw new Error(detail)
    }
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let pending = ''
    let answer: Answer | null = null
    const take = (line: string) => {
      if (!line.trim()) return
      const event = JSON.parse(line) as AskEvent
      if (event.step === 'error') throw new Error(event.message)
      if (event.step === 'pausa') throw new Paused(event.message)
      if (event.step === 'respuesta') answer = event.answer
      onEvent(event)
    }
    for (;;) {
      const { done, value } = await reader.read()
      pending += decoder.decode(value ?? new Uint8Array(), { stream: !done })
      const lines = pending.split(/\r?\n/)
      pending = lines.pop() ?? ''
      lines.forEach(take)
      if (done) break
    }
    take(pending)
    if (!answer) throw new Error('La pregunta no se pudo responder.')
    return answer
  },
}

export const fmt = (n: number | undefined) =>
  n === undefined ? '—' : n.toLocaleString('es-CL')

/** A file size in megabytes: '21 MB', '3,4 MB'. */
export const megabytes = (bytes: number) => {
  const mb = bytes / 1e6
  return `${mb.toLocaleString('es-CL', { maximumFractionDigits: mb < 10 ? 1 : 0 })} MB`
}

/** Where a download is served. */
export const downloadUrl = (file: string) => `/api/downloads/${encodeURIComponent(file)}`

/** Lower case without accents, for accent-insensitive filtering. */
export const fold = (s: string) =>
  s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
