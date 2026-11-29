// Statements that say the same of the same participants at the same time, from different
// sentences, are drawn once: one row, which knows every sentence behind it. Anything less than
// identical stays apart (the detail of a statement lists the other versions of its fact).

import { fold } from '../api'
import type { Statement } from './types'

const sameKey = (st: Statement) =>
  [
    st.tier, st.canonical ?? '', st.predicate, st.time.value ?? '',
    st.args.map((a) => a.role + ':' + ('entity' in a ? a.entity : '«' + fold(a.literal))).sort().join(','),
  ].join('|')

/** The statements in rows, in the order they come: each row holds the identical ones. */
export function foldSame(statements: Statement[]): Statement[][] {
  const groups = new Map<string, Statement[]>()
  for (const st of statements) {
    const key = sameKey(st)
    const group = groups.get(key)
    if (group) group.push(st)
    else groups.set(key, [st])
  }
  return [...groups.values()]
}

/** A statement in the report's notation: nombrar {sujeto: X, objeto: Y, atributo: «ministro»}, 1924 */
export function compact(st: Statement, nameOf: (key: string) => string, time: string): string {
  const args = st.args.map((a) => `${a.role}: ${'entity' in a ? nameOf(a.entity) : '«' + a.literal + '»'}`).join(', ')
  return `${st.predicate} {${args}}${time ? ', ' + time : ''}`
}
