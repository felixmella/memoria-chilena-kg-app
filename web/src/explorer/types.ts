// What the explorer's API returns (kgapp/explorer.py).

export type EntityType = 'PERSON' | 'ORG' | 'PLACE' | 'EVENT' | 'WORK' | 'ROLE' | 'OTHER'
export type Part = 'presentacion' | 'cronologia'

/** An argument of a statement: an entity of the graph (`as`: the name its text gives it) or a literal. */
export type Arg = { role: string; entity: string; as: string } | { role: string; literal: string }

/** Where a statement falls in a result: in the period (or when there is none), in a wider span
    that includes the period, or with no time. */
export type Tier = 'periodo' | 'amplio' | 'sinfecha'

export type Time = { value: string | null; kind: string | null; start: string | null; end: string | null; explicit: boolean }

export type Statement = {
  id: string
  tier: Tier
  predicate: string
  predicate_text: string
  canonical: string | null
  args: Arg[]
  time: Time
  stem: string
  title: string
  part: Part
  unit: number
  char_start: number
  char_end: number
  sentence: string
}

export type EntityRef = { name: string; type: EntityType }
export type Listed<T> = { total: number; top: T[] }

export type Facets = {
  predicates: Listed<{ key: string; label: string; n: number }>
  entities: Listed<{ key: string; name: string; type: EntityType; n: number }>
  types: { type: EntityType; n: number }[]
  sources: Listed<{ stem: string; title: string; n: number }>
  roles: Record<string, { role: string; n: number }[]>
}

export type Bridge = { key: string; name: string; type: EntityType; a: number; b: number }

/** The totals and the lists come with the first part of a result only. */
export type Summary = {
  total: number
  in_period: number
  wider: number
  undated: number
  minisites: number
  years: [number, number] | null
  histogram: [number, number][]
  facets?: Facets
  bridges?: Bridge[]
}

export type Explored = Partial<Summary> & {
  graph: string
  missing: { entities: string[]; predicates: string[]; sources: string[] }
  query: {
    entities: { key: string; role: string | null; name: string; type: EntityType }[]
    predicates: { key: string; label: string }[]
    sources: { stem: string; title: string }[]
  }
  statements: Statement[]
  entities: Record<string, EntityRef>
  predicates: Record<string, string>
  next: number | null
}

export type Suggestion = {
  key: string
  name: string
  type: EntityType
  aliases: string[]
  matched: string | null
  statements: number
  minisites: number
  years: [number, number] | null
  description: string
}

export type StatementDetail = {
  id: string
  graph: string
  compact: string
  predicate: {
    text: string
    normalized: string
    canonical: { key: string; label: string; definition: string; statements: number | null; members: number } | null
  }
  args: (({ role: string; entity: string; as: string; name: string; type: EntityType }) | { role: string; literal: string })[]
  time: Time & { precision: string | null }
  source: { stem: string; title: string; url: string; part: Part; unit: number; char_start: number; char_end: number }
  excerpt: { before: string; sentence: string; after: string }
  versions: {
    id: string
    time: string | null
    stem: string
    title: string
    part: Part
    char_start: number
    char_end: number
    sentence: string
    other_date: boolean
  }[]
  more: {
    confidence: number | null
    notes: string
    anomalies: string[]
    extraction_model: string
    extraction_method: string
    extraction_trace_id: string
  }
}

export type Mention = {
  stem: string
  title: string
  name: string
  type: string | null
  forms: string[]
  description: string | null
  known_as: string | null
  route: string | null
  score: number | null
  candidate: string | null
  reason: string | null
  via: string | null
}

export type EntityCard = {
  key: string
  graph: string
  name: string
  canonical_name: string
  type: EntityType
  aliases: string[]
  statements: number
  minisites: number
  years: [number, number] | null
  description: string
  roles: { role: string; n: number }[]
  with: { key: string; name: string; type: EntityType; n: number }[]
  mentions: Mention[]
  same_name: { key: string; name: string; type: EntityType; statements: number; years: [number, number] | null; description: string }[]
}

export const TYPE_NAME: Record<EntityType, string> = {
  PERSON: 'Persona', ORG: 'Organización', PLACE: 'Lugar', EVENT: 'Acontecimiento', WORK: 'Obra', ROLE: 'Cargo', OTHER: 'Otro',
}
export const TYPE_PLURAL: Record<EntityType, string> = {
  PERSON: 'Personas', ORG: 'Organizaciones', PLACE: 'Lugares', EVENT: 'Acontecimientos', WORK: 'Obras', ROLE: 'Cargos', OTHER: 'Otros',
}
export const PART_NAME: Record<Part, string> = { presentacion: 'Presentación', cronologia: 'Cronología' }
