// What the questions' API returns (kgapp/ask.py, kgapp/main.py).

import type { Bridge, EntityRef, EntityType, Statement } from '../explorer/types'

/** A sentence of an answer: its citations of rows ([3]) and of queries ([C1]), and what the
    application's check found in it that its citations do not hold. */
export type Sentence = { text: string; cites: number[]; queries: string[]; flags: string[] }

/** A row the model read: the statements folded into it, its number, whether its query found it
    as planned (`own`) or only as context, and whether the answer cites it. */
export type AnswerRow = { n: number; own: boolean; query: number; cited: boolean; statements: Statement[] }

/** A query the model planned, as the explorer ran it: as planned first, then wider. `url` is
    the query's page in the explorer; `ownLevel` is the first level that found a statement. */
export type AskedQuery = {
  label: string
  ownLevel: number | null
  read: number
  ownRows: number
  levels: { name: string; title: string; url: string; total: number; minisites: number }[]
}

export type Candidate = {
  key: string
  name: string
  type: EntityType
  statements: number
  minisites: number
  years: [number, number] | null
  description: string
  chosen?: boolean
}

export type Call = { step: string; model: string; prompt_tokens: number; completion_tokens: number; seconds: number; cost: number }

/** An answer. `kind`: written by the model, said by the application alone (nothing found, or no
    question for the graph), the rows without a text (the model failed to write), an error, or the
    provider refusing the key (the log keeps it; the page shows a notice instead, `pausa` below). */
export type Answer = {
  id: string
  graph: string
  question: string
  asked_at: string
  kind: 'modelo' | 'aplicacion' | 'fuera' | 'sin_texto' | 'error' | 'pausa'
  inGraph: boolean
  text: string
  sentences: Sentence[]
  rows: AnswerRow[]
  entities: Record<string, EntityRef>
  focal: string[]
  queries: AskedQuery[]
  bridges: Bridge[]
  linked: { mention: string; how: string; candidates: Candidate[] }[]
  missing: string[]
  stats: { seconds: number; cost: number; readRows: number; cited: number; dropped: number; flagged: number; calls: Call[] }
  /** Given again from the log, or one of the repository's examples: no model was called now. */
  kept?: boolean
  example?: boolean
}

/** What the server sends while it answers, one per line: each step as it finishes. */
export type AskEvent =
  | { step: 'leer'; mentions: string[]; from: number | null; to: number | null; scope: string }
  | { step: 'enlazar'; linked: Answer['linked']; missing: string[] }
  | { step: 'consultar'; queries: { title: string; total: number }[] }
  | { step: 'redactar'; rows: number }
  | { step: 'respuesta'; answer: Answer }
  | { step: 'error'; message: string }
  /** The provider refused the key: the questions are paused (not a fault), and this is why. */
  | { step: 'pausa'; message: string }

/** `pause`: while the questions are paused (the provider refused the key), the notice to show. */
export type AskStatus = { available: boolean; pause: string | null; question_chars: number; models: Record<string, string> }
export type AskExample = { id: string; question: string; inGraph: boolean }
