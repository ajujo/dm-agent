# ADR-0008 — La campaña como contenedor versionado dentro del conmutador

- **Estado:** Aceptada (R1.1, 2026-09-12)
- **Decisión abierta original:** R1-01 (`BACKLOG.md`, R1 — Campaña, aventura y checkpoints)
- **Implementación:** `esquemas/campaña.py`, `estado/gestor.py`, `estado/transicion.py`
- **Spec:** [`../specs/2026-09-12-r1-01-campana-contenedor-versionado.md`](../specs/2026-09-12-r1-01-campana-contenedor-versionado.md)

## Contexto

`ARQUITECTURA.md` §5 y `GLOSARIO.md` definen la Campaña como el contenedor de toda
la partida, y `PLAN_FASES.md` R1.1 pide un esquema versionado con personaje, mundo,
aventura activa, entidades, frentes y progreso.

Lo que había en el árbol era esto: la campaña era **solo un prefijo de ruta**. Una
campaña nacía cuando `GestorEstado.crear_campaña_si_no_existe` hacía `mkdir` como
efecto colateral de guardar una ficha, y no existía ningún dato que dijera qué era
esa carpeta, cuándo empezó, ni qué versión de formato la escribía. `existe_campaña`
respondía a "¿existe el directorio?" y por lo tanto siempre respondía `True` para
cualquier carpeta, registrada o no.

Tres cosas dolían:

1. **No había formato que versionar.** Los cinco esquemas del repo
   (`Ficha`, `EstadoPartida`, `Combate`, entidades, `Evento`) aceptan cualquier
   entero en `version_schema`. Un fichero escrito por una versión futura se
   reinterpretaba como v1 y se corrompía en silencio, sin ningún punto donde
   negarse.
2. **La creación parcial estaba institucionalizada.** El `mkdir` lateral creaba
   campañas sin dueño, sin nombre y sin fecha, que es exactamente lo que
   `AGENTS.md §15` prohíbe ("crear archivos vacíos decorativos / cada archivo
   cumple un propósito identificable").
3. **El conmutador no conocía el contenedor.** R0-03 (`ADR-0006`) centralizó la
   mutación validada para fichas, estado, combates y entidades, pero no había
   escritor de `meta.json` porque no había `meta.json`.

## Decisión

- **D-1 — `Campaña` con cuatro campos** (`id`, `nombre`, `creado_en`,
  `version_schema`), `extra="forbid"`. Es **desviación declarada** de la línea
  R1.1 de `PLAN_FASES.md`, que lista más. Cada dato omitido tiene dueño (`fichas/`,
  `entidades/`, `combates/`, `estado_partida.json`, `narrativa/`) o no existe
  todavía (`Aventura` es R1-02, checkpoint es R1-05, selector es R1-04). Un campo
  sin escritor y sin lector sería la creación parcial que el ticket combate, escrita
  desde dentro del contenedor. La justificación campo por campo vive en
  [`../esquemas/campaña.md`](../esquemas/campaña.md).
- **D-2 — El contenedor entra dentro del perímetro del conmutador**, no como un
  registro de metadatos al margen. `GestorTransiciones.guardar_campaña(campaña,
  eventos)` es la **única vía productiva** y exige ≥ 1 evento: registrar una
  campaña es un hecho del juego (`campaña_creada`). El escalón sin eventos
  (`escribir_meta_por_texto`) existe para montar escenario, espejo de
  `escribir_ficha_por_texto`, y está declarado en la tabla de escritores sin
  evento (`_ESCRITORES_SIN_EVENTO → "meta.json"`).
- **D-3 — El gate de versión vive en el modelo, no en el lector.** El
  `model_validator` rechaza `version_schema != 1` en las dos direcciones. Puesto
  aquí, lo aplican a la vez quien lee y quien escribe (el round-trip de `_validar`
  sobre el texto), y un fichero ilegible no puede escribirse.
- **D-4 — "migración" en R1-01 = gate + política documentada, no script.** No hay
  formato previo del que migrar. Las campañas sin `meta.json` quedan como
  **campañas heredadas**: `existe_campaña() → True` (la puerta de escritura no se
  cierra, I-5) y `cargar_campaña()` falla nombrando "migración" — nunca
  "corrupta", porque no están corruptas, están sin registrar. Registrarlas es
  R1-06 y es una obligación que este ticket **propone** al backlog, no que da por
  aceptada.
- **D-5 — El contenedor no es un escritor del conmutador.**
  `GestorTransiciones.guardar_estado` es el escalón que **no** abre pendiente ni admite
  `eventos`, así que registrar una campaña por ahí es imposible. No lo impide un
  guardián que haya que recordar llamar: lo impide el token. `meta` no está en
  `ESCRITORES_ESTADO` (`transicion.py`), que es la tabla de rutas del par
  `_ruta_del_escritor`/`_escribir_por_texto`, así que el par **no sabe** resolver
  `meta.json` y `guardar_estado` lo rechaza con su error de escritor desconocido. El
  token del contenedor se llama `ESCRITOR_CAMPAÑA` y lo atiende un solo escalón,
  `guardar_campaña`, que resuelve el destino contra el dueño (`gestor.ruta_meta`) y
  escribe con el escritor del dueño (`gestor.escribir_meta_por_texto`), paso 5 de §7.

  Es el tercer intento del ticket y el único que resiste el review. Los dos
  anteriores están consignados porque los dos estaban verdes:

  1. Rechazo delegado en `_ruta_del_escritor` (`if escritor == _ESCRITORES_META:
     raise`). Rojo en cuanto G-C1 obliga a que las dos mitades del par comparen las
     mismas constantes: el `raise` en una mitad pone la guarda roja, el `raise` en
     las dos deja al conmutador sin ruta para el contenedor que sí sabe escribir.
  2. El rechazo en un método propio (`rechazar_escritor_sin_evento`) llamado al
     principio de `guardar_estado`, y una segunda tupla (`ESCRITORES_DE_ESCALON`) con
     lo que el escalón admitía. Ejecutado sobre aquel árbol, con `pytest` verde y las
     seis guardas en `∅`: `guardar_estado(cid, "meta", "meta.json", Campaña(...))`
     escribía un `meta.json` **válido, legible por `cargar_campaña`, con cero eventos y
     sin pendiente**. El par tenía permiso; el guardián era un añadido, y cualquier
     camino que no pasara por él escribía el contenedor.
  3. El token fuera de la tabla de rutas. No hay rama que pueda volver a aparecer.

  La lección, que es la que vale para las próximas subfases: **un permiso que se
  quita llamando a un guardián es un permiso que vuelve a existir en cuanto alguien
  no llama**. Y una guarda de coherencia entre dos listas declaradas a mano a la vez
  (G-C2) no cubre el agujero: lo que estaba mal no era la falta de una guarda, era
  tener dos fuentes de verdad para el mismo permiso.

  Límite de esta decisión, declarado con su negro ejecutado: R1-01 deja de ser
  "ineludible" y pasa a ser "contenido". El primitivo `escribir_meta_por_texto` es
  público y sigue escribiendo `meta.json` sin evento desde `estado/gestor.py` (así lo
  exige §7 para montar escenario); lo que no puede hacer es hacerlo desde otro módulo,
  y eso es G-L con `AUTORIZADOS_A_ESCRIBIR`. La contención es una lista de dos módulos
  más G-L2, no una imposibilidad estructural.

- **D-6 — La superficie del mutador es solo la del conmutador.**
  `GestorEstado.guardar_campaña` no existe: no tiene llamador en R1-01, así que
  sería producto-muerto y test-muerto. La asimetría queda declarada (§18 R-14 de la
  spec), no escondida.
- **D-7 — El módulo se llama `esquemas/campaña.py`** (con ñ), consistente con
  `AGENTS.md §19`, ADR-0001 y `tests/test_campaña_integrada_f4.py`.

## Consecuencias

- `meta.json` es un fichero **con un solo escritor y un solo serializador**. La
  huella del pendiente, lo que valida `_validar` y lo que queda en disco son los
  mismos bytes porque los tres salen de `texto_meta_persistido`.
- Un `SIGKILL` entre escribir `meta.json` y appendar `campaña_creada` deja
  exactamente un evento tras `reparar`, ni cero ni dos — el mismo resultado que
  ADR-0006 obtuvo para fichas, y verificado con un conmutador **nuevo**, que es lo
  que ocurre tras un crash real.
- Crear dos veces la misma campaña es rojo a la segunda y deja `meta.json` y
  `eventos.jsonl` byte a byte idénticos: no existe la re-registración silenciosa.
- Las cuatro campañas reales de `storage/` siguen exactamente como estaban. El
  ticket **no** les escribe `meta.json`, y el análogo reproducible de una campaña
  heredada queda fijado por un test (C-13) porque `storage/` está gitignorado y no
  puede ser fixture.
- **Se añaden seis guardas a la auditoría** (G-B, G-C, G-E, G-L, G-L2, G-X) y
  **cero** extensiones de vocabulario R1/R2. Lo que la auditoría no ve queda
  enunciado con su negro ejecutado (§18 R-8, R-13, R-14), no tapado.

## Lo que el ticket encontró al escribir las guardas

Tres hallazgos que no estaban en la spec y que solo salieron al ejecutar las
fórmulas sobre el árbol, no al escribirlas:

1. **G-B1 era roja sobre el árbol entregado con el predicado literal de la spec.**
   El predicado («públicos cuyo cuerpo llama una primitiva de escritura cruda»)
   cuenta también a los escritores (`escribir_*_por_texto`), y el vocabulario con
   el que §6 B pulsa la resta —`ESCRITORES_ESTADO`, declarado intocable— no los
   lleva. Una guarda cuya única salida al rojo es ampliar el permiso que vigila no
   vigila nada: se decidió el **universal** (cuenta quien **pide** la mutación, no
   quien la termina) y el vocabulario quedó intacto. La cobertura del escritor la
   dan G-E1 y G-L, no esta resta.
2. **El nombre `guardar_por_texto` del vocabulario de G-L sí existe**, definido una
   sola vez en `estado/combate.py`. La pasada 3 de la auditoría lo había registrado
   al revés —"el escritor de combate se llama `guardar`"— buscando con `\b` de
   palabra completa, que no casa con `guardar_por_texto`. Lección de proceso: una
   lista de nombres verificada a `grep` y no por derivación AST produce negros que
   se crean refutados y no lo están.
3. **`escribir_lista_en` se llama sin receptor** (`transicion.py`), así que no tiene
   hoja y el dueño del fichero no puede deducirse de la expresión de la llamada. La
   regla G-L autoriza a esos llamadores por **módulo**, y esa es la razón mecánica
   por la que `AUTORIZADOS_A_ESCRIBIR` es una lista de módulos y no una resolución
   por hoja.

## Coste

Dos escrituras extra por registro de campaña (el pendiente y su `unlink`), del
mismo orden que ADR-0006 ya paga por cada mutación. Irrelevable a escala de una
sesión de mesa, y es el precio de que "existe la campaña" y "existe el hecho de
que existe" dejen de poder divergir.

## Nota de enmienda (E2) — el criterio §19.10 de la spec

Trazabilidad, sin cambiar nada de esta decisión. El criterio §19.10 de
`doc/specs/2026-09-12-r1-01-campana-contenedor-versionado.md` pedía que las seis guardas
estuvieran «en verde sobre el árbol **antes** de que exista `escribir_meta_por_texto`».

El árbol que la cláusula nombraba sí existe y sí la cumple: el entregado, que está verde. El
defecto es de **orden**, no de satisfaciibilidad: `escribir_meta_por_texto` lo crea el paso 6 de
§14, y las guardas de los pasos 1 y 3 lo derivan del árbol, así que en el instante del plan en
que el criterio pide verde el símbolo todavía no puede existir. La cláusula era, por tanto,
**cumplible solo desordenando el plan** —producto primero, guardas después—, que es exactamente
lo que §14 prohíbe. No era infalsable; era un criterio cuyo único camino de cumplimiento
contradice el proceso que pretende regular. (Estas dos frases son las que la primera versión de
esta nota escribía al revés, y la spec las corregía en §23 punto 1 antes de que nadie las leyera
aquí.)

Se enmendó el criterio —marca **E2**, en la propia spec, en el microticket de deuda documental
abierto al cerrar R1-01— por la lectura con la que el ticket se ejecutó y que §23 punto 1 ya había
declarado: las guardas se escriben y ejecutan antes que el código que las satisface, y el
resultado del paso intermedio se consigna con el comando que lo reproduce. La medición, con su
montaje y sus límites, está en **§23 punto 6**, que dice también lo que esa medición **no**
puede probar.

Lo que esta nota **no** toca: ninguna de las decisiones D-1 a D-7, ninguno de sus motivos,
ningún comportamiento. Lo que estaba mal escrito no era la decisión ni cómo se cumple: era cómo
se iba a verificar que se cumplió. Y lo que esta nota **no** afirma: que el orden sea auditable
desde `main`. La entrada es un squash; la cadena real es `74824c4` → `1eb3929` → `60efb41` →
`e260830`. Esos tres primeros commits no los alcanza **ninguna ref ni el reflog** —la rama
murió con su squash y el reflog del worktree se fue con ella—, así que son alcanzables solo por
su SHA mientras el almacén no los pode. Lo único que survive al podado son las abreviaturas con
las que esta nota y la spec los nombran; y esa es una razón más para que el criterio no dependa
del historial.
