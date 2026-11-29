// Time as the texts give it. A statement's `time.value` is what the extraction normalized:
// '1924', '1973-09-11', '1973-09', '1938/1941', '1920/..', '../1900', 'XIX', 'XVI/XIX'.

import type { Time } from './types'

const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']

function part(p: string, short = false): string {
  let m: RegExpExecArray | null
  if (!p || p === '..') return ''
  if ((m = /^(-?\d+)-(\d\d)-(\d\d)$/.exec(p))) {
    return short ? `${+m[3]} ${MONTHS[+m[2] - 1]}` : `${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}`
  }
  if ((m = /^(-?\d+)-(\d\d)$/.exec(p))) return short ? MONTHS[+m[2] - 1] : `${MONTHS[+m[2] - 1]} ${m[1]}`
  if ((m = /^-(\d+)$/.exec(p))) return `${m[1]} a. C.`
  if (/^[IVXLC]+$/.test(p)) return `s. ${p}`
  return p
}

/** A time in words: '11 sep 1973', '1938–1941', 'desde 1920', 'hasta 1900', 's. XIX'. */
export function fmtTime(value: string | null): string {
  if (!value) return ''
  const [a, b] = value.split('/')
  if (b === undefined) return part(a)
  if (a === '..' || a === '') return `hasta ${part(b)}`
  if (b === '..' || b === '') return `desde ${part(a)}`
  return `${part(a)}–${part(b)}`
}

/** What a row adds to the year in its margin: the day, the month, or the whole span. */
export function fmtInRow(time: Time): string {
  const v = time.value
  if (!v) return ''
  if (v.includes('/')) return fmtTime(v)
  if (/^-?\d+$/.test(v) || /^[IVXLC]+$/.test(v)) return ''
  return part(v, true)
}

/** Where a statement sits in time: the start of its time, or its end when only the end is known. */
export const sitsAt = (time: Time): string | null => time.start ?? time.end

export const yearOf = (iso: string): number => parseInt(iso, 10)

/** The label of the year a statement sits in: '1924', or 's. XIX' for a century. */
export function yearLabel(time: Time): string | null {
  const at = sitsAt(time)
  if (!at) return null
  if (time.kind === 'century' && /^[IVXLC]+/.test(time.value ?? '')) return `s. ${(time.value ?? '').split('/')[0]}`
  return String(yearOf(at))
}

export const TIME_KIND: Record<string, string> = {
  date: 'fecha', year: 'año', period: 'período', century: 'siglo',
  unknown: 'ocurrió, pero el texto no dice cuándo', atemporal: 'sin ubicación temporal',
}
