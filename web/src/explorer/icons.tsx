// A pictogram per entity type. Type is not given a colour: in a drawing where any two boxes can
// be neighbours, seven hues cannot be told apart safely (docs/EXPLORER.md).

import type { ReactNode } from 'react'
import type { EntityType } from './types'

const SHAPES: Record<EntityType, ReactNode> = {
  PERSON: <><circle cx="6" cy="3.5" r="2.4" /><path d="M1.4 11.2c0-2.7 2-4.3 4.6-4.3s4.6 1.6 4.6 4.3z" /></>,
  ORG: <path d="M6 .9 11.2 3.7V5H.8V3.7zM2 5.9h1.7v3.6H2zM5.15 5.9h1.7v3.6h-1.7zM8.3 5.9H10v3.6H8.3zM.8 10.1h10.4v1.3H.8z" />,
  PLACE: <path fillRule="evenodd" d="M6 .7a3.7 3.7 0 0 0-3.7 3.7C2.3 7.2 6 11.5 6 11.5s3.7-4.3 3.7-7.1A3.7 3.7 0 0 0 6 .7zm0 5.2a1.6 1.6 0 1 1 0-3.2 1.6 1.6 0 0 1 0 3.2z" />,
  EVENT: <><path fillRule="evenodd" d="M1.9 2h8.2a1 1 0 0 1 1 1v7.2a1 1 0 0 1-1 1H1.9a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1zm.2 3v5h7.8V5z" /><rect x="2.9" y=".6" width="1.4" height="2.4" rx=".5" /><rect x="7.7" y=".6" width="1.4" height="2.4" rx=".5" /></>,
  WORK: <path d="M.8 2.1c1.7-.7 3.2-.5 4.7.5v8.3c-1.5-1-3-1.2-4.7-.5zM11.2 2.1c-1.7-.7-3.2-.5-4.7.5v8.3c1.5-1 3-1.2 4.7-.5z" />,
  ROLE: <><circle cx="6" cy="4" r="3.3" /><path d="M3.9 6.9 3 11.5l3-1.7 3 1.7-.9-4.6z" /></>,
  OTHER: <path d="M6 1 11 6 6 11 1 6z" />,
}

/** The pictogram of a type: inside a drawing with `x` and `y`, or in text without them. */
export function TypeIcon({ type, x, y }: { type: EntityType; x?: number; y?: number }) {
  return (
    <svg className="ex-ico" x={x} y={y} width="13" height="13" viewBox="0 0 12 12" aria-hidden="true">
      {SHAPES[type] ?? SHAPES.OTHER}
    </svg>
  )
}
