// Finding an entity by any of its names, without accents or case. Each suggestion says what it
// is, how much the graph says of it and between which years, and how an inventory described it:
// that is what tells apart the entities that share a name.

import { useEffect, useRef, useState } from 'react'
import { api, fmt } from '../api'
import { TypeIcon } from './icons'
import { TYPE_NAME, type Suggestion } from './types'

type Props = {
  graph: string
  placeholder: string
  disabled?: boolean
  big?: boolean
  autoFocus?: boolean
  onPick: (entity: Suggestion) => void
  /** Searching the sentences for what was typed, instead of an entity. */
  onText: (text: string) => void
}

export default function EntitySearch({ graph, placeholder, disabled, big, autoFocus, onPick, onText }: Props) {
  const [text, setText] = useState('')
  const [found, setFound] = useState<{ text: string; items: Suggestion[] } | null>(null)
  const [open, setOpen] = useState(false)
  const [cursor, setCursor] = useState(0)
  const box = useRef<HTMLDivElement>(null)
  // Enter may come before the suggestions for what was typed (a name typed fast): the first of
  // them is taken when they arrive, by whatever the page then wants done with it.
  const awaited = useRef<string | null>(null)
  const act = useRef({ onPick, onText })
  useEffect(() => { act.current = { onPick, onText } })
  const typed = text.trim()
  const done = () => { setText(''); setFound(null); setOpen(false) }

  useEffect(() => {
    if (typed.length < 2) return
    const abort = new AbortController()
    const wait = window.setTimeout(() => {
      api.searchEntities(graph, typed, abort.signal)
        .then((items) => {
          if (awaited.current !== typed) { setFound({ text: typed, items }); setCursor(0); return }
          awaited.current = null
          if (items.length) act.current.onPick(items[0])
          else act.current.onText(typed)
          done()
        })
        .catch(() => { /* a newer search is on its way, or the database is down: the page says so */ })
    }, 140)
    return () => { window.clearTimeout(wait); abort.abort() }
  }, [graph, typed])

  useEffect(() => {
    const close = (ev: MouseEvent) => { if (!box.current?.contains(ev.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const items = typed.length >= 2 && found ? found.items : []
  const options = items.length + (typed.length >= 2 ? 1 : 0)          // the entities, then "search the sentences"
  const choose = (k: number) => {
    if (k < items.length) onPick(items[k])
    else if (typed) onText(typed)
    done()
  }

  return (
    <div className={big ? 'ex-search big' : 'ex-search'} ref={box}>
      <input
        className="input" type="search" autoComplete="off" spellCheck={false}
        placeholder={placeholder} disabled={disabled} autoFocus={autoFocus} value={text}
        role="combobox" aria-expanded={open && options > 0} aria-controls="ex-suggest" aria-autocomplete="list"
        aria-label="Buscar una entidad por cualquiera de sus nombres"
        onChange={(ev) => { awaited.current = null; setText(ev.target.value); setOpen(true) }}
        onFocus={() => setOpen(true)}
        onKeyDown={(ev) => {
          if (ev.key === 'ArrowDown') { ev.preventDefault(); setOpen(true); setCursor((c) => Math.min(options - 1, c + 1)) }
          else if (ev.key === 'ArrowUp') { ev.preventDefault(); setCursor((c) => Math.max(0, c - 1)) }
          else if (ev.key === 'Enter' && typed.length >= 2 && found?.text !== typed) { ev.preventDefault(); awaited.current = typed }
          else if (ev.key === 'Enter' && options > 0) { ev.preventDefault(); choose(cursor) }
          else if (ev.key === 'Escape') setOpen(false)
        }}
      />
      {open && options > 0 && (
        <ul className="ex-suggest" id="ex-suggest" role="listbox">
          {items.map((e, k) => (
            <li key={e.key} role="option" aria-selected={k === cursor}>
              <button type="button" className={k === cursor ? 'cur' : ''} onMouseEnter={() => setCursor(k)} onClick={() => choose(k)}>
                <TypeIcon type={e.type} />
                <span className="name">
                  {e.name}
                  {e.matched && <span className="muted"> («{e.matched}»)</span>}
                </span>
                <span className="n">
                  {fmt(e.statements)} afirm.{e.years ? ` · ${e.years[0] === e.years[1] ? e.years[0] : `${e.years[0]}–${e.years[1]}`}` : ''}
                </span>
                <span className="what">{TYPE_NAME[e.type]}{e.description ? ` · ${e.description}` : ''}</span>
              </button>
            </li>
          ))}
          <li role="option" aria-selected={cursor === items.length}>
            <button type="button" className={cursor === items.length ? 'cur text' : 'text'} onMouseEnter={() => setCursor(items.length)} onClick={() => choose(items.length)}>
              Buscar «{typed}» en el texto de las oraciones
            </button>
          </li>
        </ul>
      )}
    </div>
  )
}
