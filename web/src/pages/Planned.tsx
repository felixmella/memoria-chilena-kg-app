// A path that is no page of the app.

import { GLink } from '../graphs'

export function NotFound() {
  return (
    <div className="page narrow">
      <h1>Página no encontrada</h1>
      <p>
        <GLink to="/">Volver al inicio</GLink>
      </p>
    </div>
  )
}
