// "¿Cómo se lee?": the legend of the drawing, for whoever asks (the app keeps its explanations
// one click away). Each mark is drawn as the drawing draws it.

import { TypeIcon } from './icons'
import { TYPES } from './query'
import { TYPE_NAME } from './types'

export default function HowToRead({ onClose }: { onClose: () => void }) {
  return (
    <aside className="ex-detail ex-how" aria-label="Cómo se lee">
      <div className="ex-kind">
        <span>Cómo se lee</span>
        <button type="button" aria-label="Cerrar" onClick={onClose}>×</button>
      </div>
      <dl className="ex-marks">
        <dt>
          <svg width="112" height="26" viewBox="0 0 112 26" aria-hidden="true">
            <g className="g-pill"><rect x=".5" y=".5" width="111" height="25" rx="3" /><text className="g-pred" x="9" y="17.5">nombrar</text><text className="g-date" x="103" y="17" textAnchor="end">×2</text></g>
          </svg>
        </dt>
        <dd>una afirmación; <b>×2</b> cuando dos oraciones afirman lo mismo</dd>
        <dt>
          <svg width="112" height="24" viewBox="0 0 112 24" aria-hidden="true">
            <g className="g-ent"><rect x=".5" y="1" width="111" height="22" rx="11" /><TypeIcon type="PERSON" x={8} y={5.5} /><text x="26" y="16.3">una persona</text></g>
          </svg>
        </dt>
        <dd>una entidad; el icono dice su tipo</dd>
        <dt>
          <svg width="112" height="18" viewBox="0 0 112 18" aria-hidden="true">
            <defs>
              <marker id="ex-arrow-how" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6.5" markerHeight="6.5" orient="auto"><path d="M0 .8 7.4 4 0 7.2z" className="g-arrow" /></marker>
            </defs>
            <path className="g-edge" d="M2 9H14" /><text className="g-role" x="18" y="12.5">atributo</text><path className="g-edge" markerEnd="url(#ex-arrow-how)" d="M74 9H110" />
          </svg>
        </dt>
        <dd>un participante, con su rol</dd>
        <dt>
          <svg width="112" height="26" viewBox="0 0 112 26" aria-hidden="true">
            <line className="g-lane k0" x1="56" x2="56" y1="2" y2="24" /><circle className="g-lanedot k0" cx="56" cy="13" r="4.2" />
          </svg>
        </dt>
        <dd>una entidad que usted buscó</dd>
      </dl>
      <p>
        Cada fila es una <b>afirmación</b> del grafo: lo que una oración de Memoria Chilena dice. Las filas van en orden
        cronológico, con el año en el margen. Dentro de un año van primero las que tienen fecha exacta, después las que
        solo dicen el año y después los períodos que empiezan en él.
      </p>
      <dl className="ex-sides">
        <dt>A la izquierda</dt><dd>el sujeto: quien realiza el hecho.</dd>
        <dt>Al centro</dt><dd>la afirmación: su predicado en cursiva y, si los tiene, sus literales, que son fragmentos del texto «entre comillas».</dd>
        <dt>A la derecha</dt><dd>los demás participantes. Cada arista lleva su rol: <i>objeto</i>, <i>atributo</i> o la preposición con que el texto lo introduce (<i>en</i>, <i>de</i>, <i>por</i>…).</dd>
      </dl>
      <p>
        Las entidades que usted buscó son <b>líneas de color</b> que recorren el dibujo, con un punto en cada afirmación en
        que participan: a la izquierda cuando realizan el hecho, a la derecha cuando participan de otro modo.
      </p>
      <p>
        Al elegir un período, el resultado incluye también, al final, las afirmaciones de <b>períodos más amplios</b> que lo
        abarcan, de la más acotada a la más amplia.
      </p>
      <p>
        Apunte a una afirmación para leer las oraciones de las que proviene; haga clic para ver el detalle. Un clic en una
        entidad muestra su ficha, y dos, la explora.
      </p>
      <h3>Tipos de entidad</h3>
      <div className="ex-legend">
        {TYPES.map((t) => <span key={t}><TypeIcon type={t} /> {TYPE_NAME[t]}</span>)}
      </div>
      <h3>En el margen</h3>
      <p>
        <svg width="12" height="10" aria-hidden="true"><circle className="g-dot" cx="5" cy="5" r="3.2" /></svg> fecha escrita en la oración{' '}
        &nbsp;<svg width="12" height="10" aria-hidden="true"><circle className="g-dot inferred" cx="5" cy="5" r="3.2" /></svg> fecha inferida del contexto
      </p>
    </aside>
  )
}
