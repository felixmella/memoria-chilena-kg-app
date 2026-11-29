// The app server's API (kgapp/main.py). Every call is a read.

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
  bolt_port: number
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
  description: string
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

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path)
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
