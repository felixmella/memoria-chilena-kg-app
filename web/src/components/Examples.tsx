// The examples of a start page (the explorer's, the questions'), shown only to whoever asks for
// them: listed at once, they steered a first visit towards their kind of question (the author's
// decision, 2026-12-01). Once opened they stay open while the visitor moves about the app, so
// that coming back from one example finds the others.

import { useState, type ReactNode } from 'react'

const opened = new Set<string>()

export default function Examples({ name, children }: { name: string; children: ReactNode }) {
  const [open, setOpen] = useState(opened.has(name))
  return (
    <details
      className="examples" open={open}
      onToggle={(ev) => {
        const now = ev.currentTarget.open
        setOpen(now)
        if (now) opened.add(name)
        else opened.delete(name)
      }}
    >
      <summary>Ver ejemplos</summary>
      {children}
    </details>
  )
}
