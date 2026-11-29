// Everything the welcome page leaves out, for whoever wants it, in the report's words: its
// structure (informe/diseno.tex, "Estructura de la extracción" and "Modelo del grafo") and its
// comparison of the two corpus graphs (informe/evaluacion.tex, "El corpus completo").

import { useEffect, useState } from 'react'
import { useLocation } from 'react-router'
import { api, downloadUrl, fmt, megabytes, type Download } from '../api'
import { EXAMPLE, ModelFigure, StatementFigure, TriplesFigure } from '../components/Figures'
import { Attribution } from '../components/Layout'
import { GLink, useGraph } from '../graphs'

const SECTIONS = [
  ['que-es', 'Qué es'],
  ['afirmacion', 'Cómo se lee una afirmación'],
  ['construccion', 'Cómo se construyó'],
  ['tripletas', 'Grafo final y grafo de tripletas'],
  ['preguntas', 'Cómo se responde una pregunta'],
  ['datos', 'Descargar los datos'],
  ['creditos', 'Créditos y licencia'],
] as const

// The report's table of the corpus graphs (tab:corpus-final), for what the graphs themselves do
// not record: what the extraction wrote, before loading, and the editors' links.
const EXTRACTION = {
  final: { extracted: 55571, threePlus: '32 %', preposition: '0 %', normalized: 9868, canonicalOnce: 3587, linked: '91 %' },
  triples: { extracted: 76318, threePlus: '0', preposition: '57 %', normalized: 17165, canonicalOnce: 5003, linked: '91 %' },
}

function Downloads() {
  const [items, setItems] = useState<Download[] | null>(null)
  useEffect(() => {
    api.downloads().then(setItems).catch(() => setItems([]))
  }, [])
  if (items === null) return <p className="muted small">Cargando…</p>
  if (items.length === 0) return <p className="muted small">No se pudo leer la lista de archivos.</p>
  return (
    <ul className="downloads">
      {items.map((d) => (
        <li key={d.file}>
          <a href={downloadUrl(d.file)} download>{d.kind === 'graph' ? d.label : 'Textos de los minisitios'}</a>
          <span className="muted">
            {d.kind === 'graph' && d.counts
              ? `${fmt(d.counts.Statement)} ${d.triples ? 'tripletas' : 'afirmaciones'} y ${fmt(d.counts.Entity)} entidades, cada una con su procedencia. JSON comprimido, ${megabytes(d.bytes)}.`
              : `Los ${fmt(d.minisites)} minisitios tal como se guardaron, con un índice de títulos y URL. ZIP, ${megabytes(d.bytes)}.`}
          </span>
        </li>
      ))}
    </ul>
  )
}

export default function About() {
  const { graphs } = useGraph()
  const { hash } = useLocation()
  const final = graphs.find((g) => g.name === 'corpus-final')
  const triples = graphs.find((g) => g.name === 'corpus-final-triples')

  // A link to a section (/acerca#tripletas) lands on it once the page is drawn.
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView()
  }, [hash, graphs.length])

  return (
    <div className="page narrow prose about">
      <header className="page-head">
        <h1>Acerca del proyecto</h1>
        <p className="lead">
          Esta aplicación es parte de la Memoria de Título «Desarrollo de un Knowledge Graph sobre la Historia Chilena
          usando IA», de Félix Mella, Departamento de Ciencias de la Computación, Universidad de Chile.
        </p>
        <nav className="toc" aria-label="En esta página">
          {SECTIONS.map(([id, title]) => (
            <a key={id} href={`#${id}`}>{title}</a>
          ))}
        </nav>
      </header>

      <h2 id="que-es">Qué es</h2>
      <p>
        <a href="https://www.memoriachilena.gob.cl" target="_blank" rel="noreferrer">Memoria Chilena</a>, el sitio de
        la Biblioteca Nacional de Chile, reúne 991 minisitios con investigaciones sobre la historia y la cultura del
        país. Están escritos como prosa, de modo que las relaciones entre las personas, instituciones y acontecimientos
        que mencionan quedan en el texto y no se pueden consultar.
      </p>
      <p>
        Un grafo de conocimiento las hace consultables: las entidades (personas, organizaciones, lugares, eventos,
        obras, cargos…) son nodos, y lo que los textos afirman de ellas los conecta. Este grafo se construyó a partir
        de esos 991 minisitios con modelos de lenguaje de pesos abiertos.
      </p>
      <p>
        El grafo no evalúa la veracidad histórica de los hechos: registra lo que la fuente afirma, y cada afirmación
        queda ligada a la oración que la sustenta. Cuando dos textos se contradicen, el grafo conserva ambas
        afirmaciones, cada una con su procedencia.
      </p>

      <h2 id="afirmacion">Cómo se lee una afirmación</h2>
      <p>
        Al leer un minisitio, el modelo de extracción entrega un grafo del documento: un inventario de las entidades
        que el texto nombra y las afirmaciones que hace sobre ellas. Cada afirmación cita la unidad que la sustenta,
        una oración o una entrada de la cronología, y tiene:
      </p>
      <dl className="parts">
        <dt>Un predicado</dt>
        <dd>
          La expresión con que el texto enuncia la relación, copiada tal como aparece («Es nombrado»), y su forma
          normalizada, en infinitivo y voz activa («nombrar»). Los predicados equivalentes se agrupan en un predicado
          canónico, con una etiqueta y una definición.
        </dd>
        <dt>Participantes, cada uno con su rol</dt>
        <dd>
          Tres roles están reservados: <em>sujeto</em>, <em>objeto</em> y <em>atributo</em>. Todo otro participante
          lleva como rol la preposición con que el texto lo introduce («en», «de», «por») o una partícula que cumple esa
          función («como»). El sujeto y el objeto se leen en voz activa: una pasiva se escribe como su activa.
        </dd>
        <dt>Entidades o literales</dt>
        <dd>
          Cada participante es una entidad del inventario o un literal: un fragmento del texto que participa en el
          hecho sin ser una entidad, como una cantidad o el contenido de lo que alguien propuso. El literal queda como
          dato de la afirmación y nunca se convierte en nodo.
        </dd>
        <dt>Tiempo</dt>
        <dd>
          Un valor normalizado (una fecha, un año, un siglo o un período) y el intervalo de fechas con que se
          consulta, con la marca de si está escrito en la unidad o se infirió del contexto.
        </dd>
        <dt>Procedencia</dt>
        <dd>
          La unidad, con su posición exacta en el texto, el minisitio con su URL, y el modelo y la traza de la llamada
          que la produjo.
        </dd>
      </dl>

      <p>Por ejemplo, esta entrada de la cronología de Pedro Aguirre Cerda:</p>
      <blockquote className="quote">
        {EXAMPLE.sentence}
        <span className="quote-source">
          Cronología de <GLink to={EXAMPLE.href}>{EXAMPLE.source}</GLink>
        </span>
      </blockquote>
      <p>queda en el grafo final como una sola afirmación:</p>
      <p className="compact">
        <em>nombrar</em> {'{'}sujeto: Arturo Alessandri Palma, objeto: Pedro Aguirre Cerda, atributo: ministro del
        Interior{'}'}, 1924
      </p>
      <figure className="figure-box">
        <StatementFigure />
        <figcaption>
          La oración está en voz pasiva; leída en activa, quien nombra es el sujeto. Cada participante es la entidad
          del grafo con que se alineó su mención: «Arturo Alessandri Palma» es la entidad Arturo Alessandri, que reúne
          sus menciones en todos los minisitios.
        </figcaption>
      </figure>

      <h3>En la base de datos</h3>
      <p>
        El grafo se guarda en Neo4j. Cada afirmación (<code>Statement</code>) es un nodo del que sale una arista{' '}
        <code>ARG</code> por cada entidad que participa en ella, con su rol; sus literales, su tiempo y su procedencia
        son propiedades del nodo. Se conecta además con su predicado canónico (<code>Predicate</code>) y con su
        minisitio de origen (<code>Source</code>). La arista <code>MENTIONED_IN</code> registra con qué nombre aparece
        cada entidad en cada minisitio y cómo se decidió su alineación.
      </p>
      <figure className="figure-box wide">
        <ModelFigure />
        <figcaption>Modelo del grafo.</figcaption>
      </figure>

      <h2 id="construccion">Cómo se construyó</h2>
      <ol>
        <li>
          <strong>Segmentación.</strong> El texto de cada minisitio, su presentación y su cronología, se divide en
          unidades: oraciones, o entradas en el caso de las cronologías, con la posición exacta de cada una en la fuente.
        </li>
        <li>
          <strong>Extracción.</strong> Un modelo de lenguaje lee cada minisitio y entrega su grafo del documento. La
          posición de la oración de cada afirmación se calcula y no se genera, de modo que su procedencia es
          verificable.
        </li>
        <li>
          <strong>Integración.</strong> Cada grafo del documento se integra al grafo, un documento a la vez, después de
          alinear sus entidades con las que el grafo ya contiene y canonicalizar sus predicados, con{' '}
          <em>embeddings</em> y un modelo de lenguaje que actúa como juez. Cada decisión queda registrada con su razón.
        </li>
        <li>
          <strong>Consultas y visualización.</strong> El grafo se almacena en Neo4j, una base de datos de grafos, y esta
          aplicación lo consulta sin modificarlo.
        </li>
      </ol>

      <h2 id="tripletas">Grafo final y grafo de tripletas</h2>
      <p>
        La primera versión del proceso extraía tripletas sujeto–predicado–objeto. Su análisis mostró que esa
        estructura divide, deforma o pierde los hechos con más de dos participantes, convierte descripciones en nodos
        y deja para la construcción del grafo decisiones de identidad que corresponden a la lectura del texto. El
        grafo final usa por eso afirmaciones con un número variable de participantes.
      </p>
      <p>
        Para comparar las dos estructuras a escala completa, el corpus se construyó también con un método de
        tripletas, a partir de los mismos inventarios de entidades y con el mismo modelo, el mismo juez y el mismo
        alineador. Los dos grafos difieren solo en lo que la extracción puede escribir. Así queda en cada uno la
        oración anterior:
      </p>
      <div className="side-by-side">
        <figure>
          <figcaption className="fig-title">Grafo final</figcaption>
          <StatementFigure />
        </figure>
        <figure>
          <figcaption className="fig-title">Grafo de tripletas</figcaption>
          <TriplesFigure />
        </figure>
      </div>
      <p className="fig-note">
        En el grafo de tripletas, la oración queda en dos afirmaciones de dos participantes. Las une Pedro Aguirre
        Cerda, pero ya no consta que fue Alessandri quien lo nombró ministro del Interior.
      </p>

      <h3>En todo el corpus</h3>
      {final && triples && (
        <table className="table compare-table">
          <thead>
            <tr><th></th><th className="num">Grafo final</th><th className="num">Grafo de tripletas</th></tr>
          </thead>
          <tbody>
            <tr><td>Elementos extraídos</td><td className="num">{fmt(EXTRACTION.final.extracted)} afirmaciones</td><td className="num">{fmt(EXTRACTION.triples.extracted)} tripletas</td></tr>
            <tr className="sub"><td>con tres o más participantes</td><td className="num">{EXTRACTION.final.threePlus}</td><td className="num">{EXTRACTION.triples.threePlus}</td></tr>
            <tr className="sub"><td>cuyo predicado termina en preposición</td><td className="num">{EXTRACTION.final.preposition}</td><td className="num">{EXTRACTION.triples.preposition}</td></tr>
            <tr><td>Predicados normalizados distintos</td><td className="num">{fmt(EXTRACTION.final.normalized)}</td><td className="num">{fmt(EXTRACTION.triples.normalized)}</td></tr>
            <tr><td>Elementos en el grafo</td><td className="num">{fmt(final.counts.Statement)}</td><td className="num">{fmt(triples.counts.Statement)}</td></tr>
            <tr><td>Entidades</td><td className="num">{fmt(final.counts.Entity)}</td><td className="num">{fmt(triples.counts.Entity)}</td></tr>
            <tr><td>Predicados canónicos (usados una sola vez)</td><td className="num">{fmt(final.counts.Predicate)} ({fmt(EXTRACTION.final.canonicalOnce)})</td><td className="num">{fmt(triples.counts.Predicate)} ({fmt(EXTRACTION.triples.canonicalOnce)})</td></tr>
            <tr><td>Pares de menciones enlazadas por los editores que llegan a una sola entidad</td><td className="num">{EXTRACTION.final.linked}</td><td className="num">{EXTRACTION.triples.linked}</td></tr>
          </tbody>
        </table>
      )}
      <p className="small muted">
        Cifras de la memoria. Ambos grafos se extrajeron con GLM-5.3-Flash y se integraron con DeepSeek V4.1 Flash como
        juez. Los elementos extraídos sin ninguna entidad no se cargan al grafo.
      </p>
      <dl className="parts">
        <dt>Lo que la tripleta no puede contener, lo divide</dt>
        <dd>
          Un tercio de las afirmaciones tiene tres o más participantes. Como tripletas, cada una se convierte en varias
          sin el vínculo entre los participantes que no son el sujeto. La conversión es posible en un solo sentido: las
          afirmaciones se pueden proyectar a tripletas, pero las tripletas no se pueden volver a reunir en sus hechos.
        </dd>
        <dt>El vocabulario de predicados crece</dt>
        <dd>
          La preposición vuelve al predicado en el 57 % de las tripletas: hay un 74 % más de predicados normalizados
          distintos y un 56 % más de predicados canónicos.
        </dd>
        <dt>La identidad de las entidades es la misma</dt>
        <dd>
          Ambos grafos tienen unas 19.600 entidades, y en ambos el 91 % de los pares de menciones que los editores del
          sitio enlazan a una misma página llega a una sola entidad.
        </dd>
      </dl>
      <p>
        Los dos grafos se pueden consultar en las vistas <GLink to="/explorar">Explorar</GLink>,{' '}
        <GLink to="/preguntar">Preguntar</GLink> y <GLink to="/cypher">Cypher</GLink>, que permiten elegir uno u otro.
      </p>

      <h2 id="preguntas">Cómo se responde una pregunta</h2>
      <p>
        En <GLink to="/preguntar">Preguntar</GLink>, una pregunta en castellano se responde con lo que el grafo contiene, y
        nada más. Ningún modelo de lenguaje responde de memoria ni escribe consultas por su cuenta: usa los mismos filtros del
        explorador.
      </p>
      <ol>
        <li>
          Un modelo lee la pregunta y anota lo que nombra («Pedro Aguirre Cerda», «ministro del Interior») y el período del
          que trata, si lo dice.
        </li>
        <li>
          La aplicación busca esos nombres en el grafo. De cada entidad que encuentra reúne en qué roles participa, en qué
          predicados y con quiénes.
        </li>
        <li>
          Con eso a la vista, el modelo plantea la pregunta como consultas del explorador: qué entidades, en qué rol, con qué
          predicados y en qué período. La pregunta «¿Quién nombró a Pedro Aguirre Cerda ministro del Interior?» queda como
          una afirmación a la que le falta una parte: <code>nombrar {'{'}sujeto: ¿?, objeto: Pedro Aguirre Cerda, atributo: Ministro
          del Interior{'}'}</code>.
        </li>
        <li>
          La aplicación ejecuta las consultas. Si una no encuentra nada, la amplía: primero sin fijar los roles, luego con
          todo lo que el grafo dice de esas entidades.
        </li>
        <li>
          Otro modelo redacta la respuesta leyendo solo las afirmaciones encontradas, numeradas, sin las oraciones ni otra
          fuente, y cita cada dato con el número de su afirmación.
        </li>
        <li>
          La aplicación comprueba el texto: que cada cita sea una afirmación que el modelo leyó, y que los años y los
          nombres de cada frase estén en lo que cita. Lo que no lo cumple se quita o queda subrayado.
        </li>
      </ol>
      <p>
        La respuesta se muestra junto a las afirmaciones que cita, dibujadas como en el explorador, y cada una lleva a su
        oración en el texto conservado. Las consultas que se hicieron quedan a la vista y se pueden abrir en el explorador.
        Si ninguna consulta encuentra afirmaciones, ningún modelo redacta: la aplicación dice qué buscó. Como la respuesta
        proviene del grafo y no de los textos, hereda lo que el grafo tiene y lo que le falta, incluidos sus errores; por
        eso cada afirmación va junto a su oración. Los modelos son de pesos abiertos, y las preguntas y sus respuestas se
        guardan.
      </p>

      <h2 id="datos">Descargar los datos</h2>
      <p>
        Los grafos y los textos se comparten bajo la misma licencia que los textos de Memoria Chilena, CC BY-SA 3.0:
        se pueden usar, adaptar y redistribuir citando la fuente y compartiendo lo derivado bajo la misma licencia.
      </p>
      <Downloads />
      <details className="aside">
        <summary>Formato de los archivos</summary>
        <p>
          Cada grafo es un archivo JSON comprimido con gzip. <code>nodes</code> agrupa los nodos por etiqueta (
          <code>Source</code>, <code>Entity</code>, <code>Predicate</code>, <code>Statement</code>) y{' '}
          <code>relationships</code> lista las aristas (<code>ARG</code>, <code>FROM</code>,{' '}
          <code>HAS_PREDICATE</code>, <code>MENTIONED_IN</code>), todos con sus propiedades. Cada afirmación señala su
          oración en los textos: <code>doc_id</code> es el nombre del archivo, y <code>char_start</code> y{' '}
          <code>char_end</code>, la posición de la oración en él.
        </p>
      </details>

      <h2 id="creditos">Créditos y licencia</h2>
      <p>
        Memoria de Título para optar al título de Ingeniero Civil en Computación, de Félix Mella. Profesor guía: Claudio
        Gutiérrez. Departamento de Ciencias de la Computación, Facultad de Ciencias Físicas y Matemáticas, Universidad de
        Chile.
      </p>
      <Attribution />
      <p className="muted small">
        Proyecto académico independiente: no es un sitio de Memoria Chilena ni de la Biblioteca Nacional de Chile.
      </p>
    </div>
  )
}
