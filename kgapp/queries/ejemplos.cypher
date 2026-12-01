// Consultas de ejemplo de la consola Cypher (kgapp/examples.py las lee de aquí).
//
// Adaptadas de docs/reference/showcase.cypher, la colección del pipeline, y comprobadas el
// 2026-11-27 sobre corpus-final y corpus-final-triples: todas corren en menos de un
// segundo. Las cifras de los comentarios son las de corpus-final (el grafo de
// afirmaciones). Donde una consulta da otra cosa en corpus-final-triples, una línea que
// empieza con «Tripletas:» empieza su descripción en ese grafo, con sus cifras (medidas el
// 2026-12-01), y la vista muestra la del grafo elegido. #15 y #25 a #27 usan APOC, solo
// para nodos y relaciones virtuales: no escriben nada.
//
// Formato: '// ## Sección', luego por consulta '// === N. Título  [grafo|tabla; APOC]',
// su descripción en comentarios, y la consulta. 'destacada' entre los corchetes la muestra
// primero en la vista: las que mejor dibujan el grafo (elegidas el 2026-12-01).


// ## Recorrido: de una oración al corpus completo, y de vuelta

// === 1. De qué está hecho el grafo  [grafo]
// El esquema: afirmaciones (Statement), entidades (Entity), predicados canónicos
// (Predicate) y minisitios (Source), y cómo se relacionan.
CALL db.schema.visualization()

// === 2. Cuánto contiene  [tabla]
MATCH (n)
RETURN labels(n)[0] AS etiqueta, count(*) AS nodos
ORDER BY nodos DESC

// === 3. Un hecho es un nodo, con cuantos participantes tenga  [grafo; destacada]
// «El Presidente Salvador Allende nombra al general Augusto Pinochet como comandante en
// jefe del Ejército»: dos minisitios lo afirman, y cada oración es un nodo Statement con
// quién nombra, a quién, para qué cargo y, en una de ellas, en reemplazo de quién. Haga
// clic en una afirmación para leer su oración. Pinochet se busca por un alias, porque los
// textos lo nombran de distintas maneras.
// Tripletas: En este grafo no. Las dos oraciones que lo afirman quedaron repartidas en
// tripletas de dos participantes: «nombrar» (Allende, Pinochet), «ser nombrado» (Pinochet,
// el cargo) y, en una, «reemplazar a» (Pinochet, Carlos Prats). La consulta encuentra solo
// las de Allende y Pinochet: ninguna une el cargo con quien nombra. Haga clic en una
// afirmación para leer su oración.
MATCH (pinochet:Entity {type: 'PERSON'}) WHERE 'Augusto Pinochet' IN pinochet.aliases
MATCH (:Entity {canonical_name: 'Salvador Allende Gossens'})<-[:ARG {role: 'sujeto'}]-(st:Statement)
      -[:ARG {role: 'objeto'}]->(pinochet)
MATCH p = (st)-[:ARG|HAS_PREDICATE|FROM]->()
RETURN p

// === 4. Una vida armada desde decenas de minisitios  [tabla]
// 125 afirmaciones sobre Pedro Aguirre Cerda, leídas en 43 minisitios distintos (el suyo,
// el de Gabriela Mistral, el del Frente Popular…), con el rol que cumple en cada una.
// Tripletas: 154 tripletas sobre Pedro Aguirre Cerda, leídas en 45 minisitios distintos,
// con el rol que cumple en cada una: sujeto u objeto, los dos únicos de este grafo.
MATCH (e:Entity {canonical_name: 'Pedro Aguirre Cerda'})<-[a:ARG]-(st:Statement)-[:FROM]->(s:Source)
RETURN st.time_value AS fecha, a.role AS rol, st.compact AS `afirmación`, s.title AS minisitio
ORDER BY st.time_start

// === 5. La misma vida, como grafo  [grafo; destacada]
// Sus primeras 40 afirmaciones con fecha, cada una con todos sus participantes.
// Tripletas: Sus primeras 40 tripletas con fecha, cada una con dos participantes a lo más:
// un hecho que en el grafo final reúne a varios aquí queda repartido en varias tripletas.
MATCH (:Entity {canonical_name: 'Pedro Aguirre Cerda'})<-[:ARG]-(st:Statement)
WHERE st.time_start IS NOT NULL
WITH st ORDER BY st.time_start LIMIT 40
MATCH p = (st)-[:ARG]->(:Entity)
RETURN p

// === 6. Dos personas: todo lo que el corpus dice de ambas  [grafo; destacada]
// Ocho afirmaciones: él la nombra profesora y directora del Liceo de Punta Arenas (1918);
// Luis Orrego Luco la nombra directora en Los Andes, a pedido de él (1919: cuatro
// participantes en un solo hecho); ella le escribe (1926); él promueve su Premio Nobel y la
// designa enviada extraordinaria ante América Central (1939).
// Tripletas: Seis tripletas: él la nombra (1918) y la designa (1939), sin decir para qué
// cargo; ella le escribe (1926); él muestra interés en respaldar su candidatura (1930/1939)
// y promueve que se le otorgue un premio (1939: el Premio Nobel quedó dentro del predicado,
// escrito «e20»); y una amistad, sin fecha. El nombramiento de 1919, de Luis Orrego Luco a
// pedido de él, no aparece: quedó en dos tripletas, y ninguna los reúne a ambos.
MATCH (:Entity {canonical_name: 'Gabriela Mistral', type: 'PERSON'})<-[:ARG]-(st:Statement)
      -[:ARG]->(:Entity {canonical_name: 'Pedro Aguirre Cerda'})
MATCH p = (st)-[:ARG|FROM]->()
RETURN p

// === 6b. … y como tabla, con sus oraciones  [tabla]
MATCH (:Entity {canonical_name: 'Gabriela Mistral', type: 'PERSON'})<-[:ARG]-(st:Statement)
      -[:ARG]->(:Entity {canonical_name: 'Pedro Aguirre Cerda'})
MATCH (st)-[:FROM]->(s:Source)
RETURN st.time_value AS fecha, st.compact AS `afirmación`, st.sentence AS `oración`, s.title AS minisitio
ORDER BY st.time_start

// === 7. De Diego Portales a Víctor Jara, solo por personas  [grafo; destacada]
// Cada salto es una afirmación; el camino cruza minisitios que ningún editor enlazó. Otros
// pares: "Bernardo O'Higgins" y "Violeta Parra", "Pedro de Valdivia" y "Gabriela Mistral".
// Tripletas: Cada salto es una tripleta; el camino es otro que en el grafo final, y también
// cruza minisitios que ningún editor enlazó. Otros pares: "O'Higgins" (así se llama aquí) y
// "Violeta Parra", "Pedro de Valdivia" y "Gabriela Mistral".
MATCH (a:Entity {canonical_name: 'Diego Portales', type: 'PERSON'}),
      (b:Entity {canonical_name: 'Víctor Jara', type: 'PERSON'})
MATCH p = shortestPath((a)-[:ARG*..12]-(b))
WHERE all(n IN nodes(p) WHERE n:Statement OR n.type = 'PERSON')
RETURN p

// === 8. Preguntar por roles: quién nombró a quién, y para qué cargo  [tabla]
// De 625 nombramientos de una persona, 153 dicen quién la nombró (los de esta tabla), y
// 138 de ellos también para qué cargo. En el grafo de tripletas ninguno puede decir las
// tres cosas a la vez: pruébelo cambiando de grafo arriba.
// Tripletas: En este grafo una tripleta no puede decir las tres cosas: la consulta
// encuentra 71 nombramientos con quién nombra, todos del predicado «designar», y ninguno
// con el cargo, que queda en otra tripleta («ser nombrado»: la persona y el cargo), sin
// quien nombra.
MATCH (st:Statement)-[:HAS_PREDICATE]->(p:Predicate) WHERE p.label IN ['nombrar', 'designar']
MATCH (st)-[:ARG {role: 'objeto'}]->(nombrado:Entity {type: 'PERSON'})
MATCH (st)-[:ARG {role: 'sujeto'}]->(quien:Entity)
OPTIONAL MATCH (st)-[r:ARG]->(cargo:Entity) WHERE r.role IN ['atributo', 'como']
WITH st, quien, nombrado, cargo, coalesce(st.literal_roles, []) AS lr, coalesce(st.literal_values, []) AS lv
RETURN st.time_value AS fecha, quien.canonical_name AS `nombró`, nombrado.canonical_name AS nombrado,
       coalesce(cargo.canonical_name,
                head([i IN range(0, size(lr) - 1) WHERE lr[i] IN ['atributo', 'como'] | lv[i]])) AS cargo
ORDER BY st.time_start

// === 9. Preguntar por una preposición: quiénes estudiaron en el Instituto Nacional  [tabla]
// El lugar de estudio es el argumento «en» (o «de») de la afirmación, no un predicado
// "estudió_en". En el grafo de tripletas no hay roles de preposición y la consulta no
// devuelve nada.
// Tripletas: En este grafo no hay roles de preposición, y la consulta no devuelve nada: el
// Instituto Nacional es el objeto de predicados que llevan la preposición, como «estudiar
// en», «ingresar a», «egresar de» o «ser alumno de». Con el rol 'objeto' y esos predicados
// aparecen 59 personas.
MATCH (st:Statement)-[r:ARG]->(:Entity {canonical_name: 'Instituto Nacional'})
WHERE r.role IN ['en', 'de']
MATCH (st)-[:HAS_PREDICATE]->(p:Predicate)
WHERE p.label IN ['estudiar', 'cursar', 'ingresar', 'educarse', 'egresar', 'formarse']
MATCH (st)-[:ARG {role: 'sujeto'}]->(quien:Entity {type: 'PERSON'})
MATCH (st)-[:FROM]->(s:Source)
RETURN quien.canonical_name AS persona, st.predicate AS predicado, st.time_value AS fecha, s.title AS minisitio
ORDER BY st.time_start

// === 10. Los presidentes de Chile, leídos del corpus  [tabla]
// Ningún minisitio los enumera: la lista se arma con afirmaciones de distintos textos, y la
// columna textos dice de cuántos sale cada fila. Domingo Faustino Sarmiento (1868) lo fue
// de Argentina: «presidente de la República» no dice de cuál.
MATCH (st:Statement)
WHERE st.predicate IN ['asumir', 'asumir como', 'ser elegido', 'elegir', 'convertirse en']
MATCH (st)-[:ARG {role: CASE WHEN st.predicate = 'elegir' THEN 'objeto' ELSE 'sujeto' END}]->(quien:Entity {type: 'PERSON'})
OPTIONAL MATCH (st)-[r:ARG]->(cargo:Entity)
  WHERE r.role IN ['objeto', 'atributo', 'como', 'en', 'a']
    AND cargo.canonical_name =~ '(?i).*presiden.*rep[uú]blica.*'
WITH st, quien, cargo, coalesce(st.literal_roles, []) AS lr, coalesce(st.literal_values, []) AS lv
WHERE cargo IS NOT NULL
   OR any(i IN range(0, size(lr) - 1)
          WHERE lr[i] IN ['objeto', 'atributo', 'como', 'en', 'a']
            AND lv[i] =~ '(?i).*presiden.*rep[uú]blica.*')
RETURN st.time_start.year AS `año`, quien.canonical_name AS presidente,
       count(DISTINCT st.doc_id) AS textos
ORDER BY `año`

// === 11. Donde las fuentes no coinciden  [tabla]
// Hechos únicos (nacer, morir, fundar) fechados distinto en distintos textos. Algunos son
// desacuerdos reales del sitio (Pedro Lemebel nace en 1952 según su minisitio y en 1955
// según «Cronistas del siglo XX»), otros homónimos unidos por el nombre, unos pocos errores
// de extracción. Cada fila lleva de vuelta a sus oraciones (#12).
// Tripletas: En este grafo el nacimiento y la mayoría de las muertes llevan la preposición
// en el predicado («nacer en», «morir en»), y la consulta, que busca «nacer», «morir» y
// «fundar», solo encuentra 18 hechos, muertes y fundaciones. Con 'nacer en' y 'morir en' en
// la lista aparecen 31, entre ellos el nacimiento de Pedro Lemebel: 1952 según su minisitio,
// 1955 según «Cronistas del siglo XX». Cada fila lleva de vuelta a sus oraciones (#12).
MATCH (st:Statement)-[:HAS_PREDICATE]->(p:Predicate)
WHERE p.label IN ['nacer', 'morir', 'fundar'] AND st.time_precision IN ['year', 'month', 'day']
MATCH (st)-[:ARG {role: CASE p.label WHEN 'fundar' THEN 'objeto' ELSE 'sujeto' END}]->(e:Entity)
WITH p.label AS hecho, e, collect(DISTINCT st.time_start.year) AS `años`,
     collect(DISTINCT st.doc_id) AS textos
WHERE size(`años`) > 1 AND size(textos) > 1
RETURN hecho, e.canonical_name AS entidad, e.type AS tipo, `años`, size(textos) AS textos
ORDER BY textos DESC

// === 12. … de vuelta a las oraciones: el nacimiento de Pedro Lemebel  [tabla]
// Tripletas: En este grafo el predicado canónico es «nacer en», y la consulta, que busca
// «nacer», no devuelve nada: con 'nacer en' encuentra las mismas tres oraciones.
MATCH (:Predicate {label: 'nacer'})<-[:HAS_PREDICATE]-(st:Statement)
      -[:ARG {role: 'sujeto'}]->(:Entity {canonical_name: 'Pedro Lemebel'})
MATCH (st)-[:FROM]->(s:Source)
RETURN st.time_value AS fecha, st.doc_part AS parte, s.title AS minisitio, s.url AS url,
       st.sentence AS `oración`

// === 13. ¿Por qué es la misma persona? Cada decisión queda registrada  [tabla]
// Los nombres como los escribe cada minisitio, la entidad a la que se unieron y la razón
// del juez.
MATCH (e:Entity)-[m:MENTIONED_IN {route: 'judge:match'}]->(s:Source)
WHERE m.name <> e.canonical_name AND e.type = 'PERSON'
RETURN m.name AS escrito, e.canonical_name AS entidad, round(m.score, 2) AS similitud,
       m.reason AS `razón`, s.title AS minisitio
LIMIT 50

// === 14. … y la similitud sola nunca une  [tabla]
// Candidatos casi idénticos que el juez mantuvo aparte: «Manuel José Balmaceda»
// (similitud 0,97) es el padre del presidente José Manuel Balmaceda, no el presidente.
MATCH (e:Entity)-[m:MENTIONED_IN {route: 'judge:new'}]->(s:Source)
WHERE m.score > 0.95
RETURN m.name AS escrito, m.candidate AS candidato_rechazado, round(m.score, 3) AS similitud,
       m.reason AS `razón`, s.title AS minisitio
ORDER BY similitud DESC
LIMIT 30

// === 15. Las tripletas son una proyección de las afirmaciones  [grafo; APOC]
// Cada afirmación dibujada como sujeto -[PREDICADO_ROL]-> otro participante, con
// relaciones virtuales (no se escribe nada). Solo 84 de las 125 afirmaciones sobre Aguirre
// Cerda sobreviven: las demás no tienen una entidad como sujeto o tienen un solo
// participante. Un grafo de tripletas las perdería; este las conserva y aun así puede
// dibujar la vista simple.
// Tripletas: En este grafo las afirmaciones ya son tripletas, y la consulta dibuja como
// relación las 110 de las 154 sobre Aguirre Cerda que unen dos entidades; las otras 44
// tienen un literal, o nada, como objeto, o no tienen una entidad como sujeto.
MATCH (:Entity {canonical_name: 'Pedro Aguirre Cerda'})<-[:ARG]-(st:Statement)
MATCH (st)-[:ARG {role: 'sujeto'}]->(sujeto:Entity)
MATCH (st)-[o:ARG]->(otro:Entity) WHERE o.role <> 'sujeto'
RETURN sujeto, otro,
       apoc.create.vRelationship(sujeto,
         toUpper(replace(st.predicate, ' ', '_'))
           + CASE o.role WHEN 'objeto' THEN '' ELSE '_' + toUpper(replace(o.role, ' ', '_')) END,
         {sentence: st.sentence, time: st.time_value}, otro) AS rel


// ## Más consultas

// === 16. Buscar una entidad por cualquiera de sus nombres  [tabla]
MATCH (e:Entity)
WHERE any(a IN e.aliases WHERE toLower(a) CONTAINS toLower('aguirre cerda'))
RETURN e.canonical_name AS entidad, e.type AS tipo, e.aliases AS alias,
       COUNT { (e)<-[:ARG]-() } AS afirmaciones
ORDER BY afirmaciones DESC

// === 16b. … o con el índice de texto, sin importar tildes  [tabla]
// El índice 'entity_names' cubre el nombre y los alias de cada entidad, sin tildes ni
// mayúsculas: 'ibanez del campo' encuentra a Carlos Ibáñez del Campo.
CALL db.index.fulltext.queryNodes('entity_names', 'ibanez del campo') YIELD node, score
RETURN node.canonical_name AS entidad, node.type AS tipo, round(score, 2) AS puntaje
LIMIT 10

// === 17. Un predicado canónico y sus formulaciones  [tabla]
// «nombrar» reúne 449 afirmaciones escritas de 30 maneras.
// Tripletas: En este grafo no hay un predicado canónico «nombrar», y la consulta no
// devuelve nada: las afirmaciones escritas «nombrar» quedaron en «ser nombrado», que reúne
// 573 escritas de 43 maneras, con quien nombra como sujeto en unas y el nombrado en otras.
// Cambie 'nombrar' por 'ser nombrado' para verlas.
MATCH (:Predicate {label: 'nombrar'})<-[:HAS_PREDICATE]-(st:Statement)
RETURN st.predicate AS predicado_normalizado, count(*) AS afirmaciones
ORDER BY afirmaciones DESC

// === 18. Un año: Balmaceda en 1891  [tabla]
MATCH (st:Statement)-[:ARG]->(:Entity {canonical_name: 'José Manuel Balmaceda'})
WHERE st.time_start >= date('1891-01-01') AND st.time_end <= date('1891-12-31')
MATCH (st)-[:FROM]->(s:Source)
RETURN st.time_value AS fecha, st.compact AS `afirmación`, s.title AS minisitio
ORDER BY st.time_start

// === 19. Los libros de Neruda por año de publicación  [tabla]
MATCH (:Entity {canonical_name: 'Pablo Neruda', type: 'PERSON'})<-[:ARG {role: 'sujeto'}]-(st:Statement)
      -[:HAS_PREDICATE]->(:Predicate {label: 'publicar'})
MATCH (st)-[:ARG {role: 'objeto'}]->(obra:Entity {type: 'WORK'})
RETURN st.time_start.year AS `año`, collect(DISTINCT obra.canonical_name) AS obras
ORDER BY `año`

// === 20. Las entidades que atan el corpus  [tabla]
MATCH (e:Entity)-[:MENTIONED_IN]->(s:Source)
WITH e, count(DISTINCT s) AS minisitios
RETURN e.canonical_name AS entidad, e.type AS tipo, minisitios
ORDER BY minisitios DESC
LIMIT 30

// === 21. Las personas de las que más se afirma  [tabla]
MATCH (e:Entity {type: 'PERSON'})<-[:ARG]-(st:Statement)
RETURN e.canonical_name AS persona, count(DISTINCT st) AS afirmaciones,
       count(DISTINCT st.doc_id) AS textos
ORDER BY afirmaciones DESC
LIMIT 30

// === 22. Minisitios que hablan de las mismas personas  [tabla]
MATCH (s1:Source)<-[:MENTIONED_IN]-(e:Entity {type: 'PERSON'})-[:MENTIONED_IN]->(s2:Source)
WHERE s1.article_id < s2.article_id
WITH s1, s2, count(DISTINCT e) AS compartidas, collect(DISTINCT e.canonical_name)[..6] AS algunas
RETURN s1.title AS minisitio, s2.title AS otro, compartidas, algunas
ORDER BY compartidas DESC
LIMIT 20

// === 23. Hechos afirmados más de una vez  [tabla]
// Afirmaciones con el mismo predicado canónico y las mismas entidades: 4.933 hechos se
// afirman más de una vez, 4.196 en dos o más textos, y en 568 de ellos los tiempos no
// coinciden (dos intervalos de textos distintos no se solapan; comparar intervalos y no
// años evita que un período «trabajó allí 1920-1925» discrepe con un año dentro de él).
// Tripletas: Tripletas con el mismo predicado canónico y las mismas entidades: 8.594
// hechos se afirman más de una vez, 6.459 en dos o más textos, y en 989 de ellos los
// tiempos no coinciden, comparados como intervalos (en el grafo final, 4.933, 4.196 y 568).
MATCH (st:Statement)-[:HAS_PREDICATE]->(p:Predicate)
MATCH (st)-[:ARG]->(e:Entity)
WITH st, p, e ORDER BY e.key
WITH st, p, collect(DISTINCT e.key) AS ents
WITH p.key + '|' + reduce(s = '', k IN ents | s + k + ',') AS hecho, collect(st) AS sts
WHERE size(sts) > 1
WITH sts,
     size(reduce(acc = [], s IN sts | CASE WHEN s.doc_id IN acc THEN acc ELSE acc + s.doc_id END)) AS textos,
     [s IN sts WHERE s.time_start IS NOT NULL] AS fechadas
RETURN count(*) AS afirmados_mas_de_una_vez,
       sum(CASE WHEN textos > 1 THEN 1 ELSE 0 END) AS en_dos_o_mas_textos,
       sum(CASE WHEN textos > 1 AND any(a IN fechadas WHERE any(b IN fechadas WHERE
                 a.doc_id <> b.doc_id AND coalesce(a.time_end, a.time_start) < b.time_start))
           THEN 1 ELSE 0 END) AS tiempos_no_coinciden

// === 24. Afirmaciones por siglo  [tabla]
MATCH (st:Statement) WHERE st.time_start IS NOT NULL
RETURN st.time_start.year / 100 + 1 AS siglo, count(*) AS afirmaciones
ORDER BY siglo


// ## El grafo completo, resumido (APOC)

// === 25. Todo en una imagen  [grafo; APOC]
// Un nodo virtual por etiqueta (y por tipo de entidad) con cuántos nodos representa, y una
// relación virtual por tipo entre ellos con cuántas representa. Rotule los nodos por
// 'count_*'.
CALL apoc.nodes.group(['*'], ['type'])
YIELD nodes, relationships
RETURN nodes, relationships

// === 26. El mapa de los minisitios  [grafo; APOC; destacada]
// Cada minisitio es un nodo; dos se unen si comparten al menos 6 entidades (sin lugares:
// Santiago solo uniría medio corpus). 599 minisitios y 1.455 uniones; aparecen grupos por
// período y tema. Baje el 6 para un mapa más denso.
// Tripletas: Cada minisitio es un nodo; dos se unen si comparten al menos 6 entidades (sin
// lugares: Santiago solo uniría medio corpus). 607 minisitios y 1.473 uniones; aparecen
// grupos por período y tema. Baje el 6 para un mapa más denso.
MATCH (s1:Source)<-[:MENTIONED_IN]-(e:Entity)-[:MENTIONED_IN]->(s2:Source)
WHERE s1.article_id < s2.article_id AND e.type <> 'PLACE'
WITH s1, s2, count(DISTINCT e) AS compartidas
WHERE compartidas >= 6
RETURN s1, s2, apoc.create.vRelationship(s1, 'COMPARTE', {entidades: compartidas}, s2) AS rel

// === 27. Hechos afirmados en varios textos cuyos años no coinciden  [grafo; APOC]
// #23 como imagen: un nodo virtual Hecho por grupo de afirmaciones con el mismo predicado
// canónico y las mismas entidades, unido a esas entidades; lleva el predicado, cuántas
// afirmaciones y textos lo afirman, los años que dan y sus oraciones (haga clic en él).
// 725 hechos. Rotule Hecho por 'predicado'.
// Tripletas: #23 como imagen: un nodo virtual Hecho por grupo de tripletas con el mismo
// predicado canónico y las mismas entidades, unido a esas entidades; lleva el predicado,
// cuántas tripletas y textos lo afirman, los años que dan y sus oraciones (haga clic en
// él). 1.301 hechos. Rotule Hecho por 'predicado'.
MATCH (st:Statement)-[:HAS_PREDICATE]->(p:Predicate)
MATCH (st)-[:ARG]->(e:Entity)
WITH st, p, e ORDER BY e.key
WITH st, p, collect(DISTINCT e) AS ents
WITH p, ents, collect(st) AS sts
WHERE size(sts) > 1
WITH p, ents, sts,
     size(reduce(acc = [], s IN sts | CASE WHEN s.doc_id IN acc THEN acc ELSE acc + s.doc_id END)) AS textos,
     reduce(acc = [], s IN sts | CASE WHEN s.time_start IS NULL OR s.time_start.year IN acc
                                      THEN acc ELSE acc + s.time_start.year END) AS `años`
WHERE textos > 1 AND size(`años`) > 1
WITH ents, apoc.create.vNode(['Hecho'], {predicado: p.label, afirmaciones: size(sts), textos: textos,
                                         `años`: `años`, oraciones: [s IN sts | s.sentence]}) AS hecho
UNWIND ents AS e
RETURN hecho, e, apoc.create.vRelationship(hecho, 'SOBRE', {}, e) AS sobre
