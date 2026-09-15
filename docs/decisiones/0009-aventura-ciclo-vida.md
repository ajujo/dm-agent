# ADR-0009 — La aventura como metadato versionado con ciclo cerrado

- **Estado:** Aceptada (R1.2, 2026-09-14)
- **Decisión abierta original:** R1-02 (`BACKLOG.md`, R1 — Campaña, aventura y checkpoints)
- **Implementación:** `esquemas/aventura.py`, `estado/gestor.py`, `estado/transicion.py`
- **Spec:** [`../specs/2026-09-14-r1-02-aventura-ciclo-vida.md`](../../doc/specs/2026-09-14-r1-02-aventura-ciclo-vida.md)

## Contexto

`ARQUITECTURA.md` §5 define la aventura como el episodio versionado con ciclo, y
`PLAN_FASES.md` R1.2 pide sus metadatos: borrador, generada, activa, pausada,
completada, archivada.

Lo que había en el árbol era esto: **nada**. No existía tipo `Aventura`, ni enum de
estados, ni tabla de aristas, ni escritor, ni lector; ni siquiera `aventuras/` en
disco (listing real de `storage/campañas/`: ninguna de las cuatro campañas tiene
`aventuras/`). Consecuencias:

1. **Sin ciclo, cualquier secuencia de estados es válida por omisión.** Nada impediría
   pasar de archivada a activa, ni dos aventuras activas a la vez, ni nacer en estado
   completado. La pregunta «¿es legal este cambio de estado?» no era formulable.
2. **Sin escritor propio, no había nada que auditar.** Una tool que escribiera
   `aventuras/<aid>/meta.json` con `Path.write_text` produciría cero marcas en las
   nueve reglas de la auditoría: R4 solo casa `ast.Name` de los primitivos atómicos, y
   una llamada por atributo (`gestor.escribir_…`) no casa. Lo que contiene la escritura
   lateral es tener un escritor **nombrado** en el vocabulario con G-L encima; el
   escritor nombrado era un requisito del ticket, no una preferencia.
3. **El riesgo propio era la segunda fuente de verdad de «cuál está activa».** El repo
   ya tiene dos para el combate (`combates/activo.json` y `CombateNarrativo.estado`,
   límite R-7). Añadir una tercera sin cerrarla con un ciclo sería el defecto que
   ADR-0008 D-1 generalizó.

## Decisión

- **D-1 — `Aventura` con seis campos, versionada, con el gate en el modelo**
  (`id`, `campaña_id`, `nombre`, `estado`, `creado_en`, `version_schema`),
  `extra="forbid"`. Es la réplica de ADR-0008 D-1/D-3: el `model_validator` rechaza
  `version_schema != 1` en las dos direcciones, así que lo aplican a la vez quien lee
  (`cargar_aventura`, que traduce a `ErrorEstadoInvalido` nombrando «migración») y
  quien escribe (el round-trip de `_validar` sobre el texto). Cada campo omitido tiene
  ya dueño o no existe todavía; la justificación campo por campo vive en
  [`../esquemas/aventura.md`](../esquemas/aventura.md).

- **D-2 — El ciclo es una tabla cerrada de 11 aristas legales de 36 pares, con
  `ARCHIVADA` terminal.** `TRANSICIONES_DE_AVENTURA` (`esquemas/aventura.py`) es la
  única fuente; el único mutador del `estado` es
  `GestorTransiciones.cambiar_estado_aventura`, que no admite un `Aventura` del
  llamador —solo `(campaña_id, aventura_id, estado_nuevo, eventos)`— y rechaza todo
  par no arista con cero escrituras (A-3). Las cuatro decisiones de grafo son
  **decisiones de ticket** —`ARQUITECTURA.md:131` es un ASCII de una línea y no las
  fija— y se declaran aquí para que un humano pueda rechazarlas sin reabrir el código:

  | decisión | motivo |
  |---|---|
  | `ACTIVA → COMPLETADA` directa: **sí** | Exigir pasar por `pausada` obligaría a emitir dos eventos describiendo una transición que no ocurrió; dos eventos falsos son peor registro que una arista |
  | `GENERADA → PAUSADA`: **no** | `pausada` significa «estuvo activa y se interrumpió»; sin `activa` previa la palabra no significa nada. Para salir de `generada` sin jugarla existe `archivada` |
  | `COMPLETADA → ACTIVA`: **no** | Reabrir una aventura terminada es un cambio de esquema (hay que decidir qué pasa con el progreso ya aplicado), no una arista |
  | `ARCHIVADA` terminal, alcanzable desde cualquier estado no archivado | Archivar es «retirar del juego», con sentido desde cualquier estado. Y esta arista es la que hace que el bloqueo de D-4 no sea perpetuo: `archivada` es el único estado desde el que una meta ya no puede afirmar `activa` |

  El ticket se aplica a sí mismo el patrón que le exige a G-L: aserto de cordura
  `len(aristas_legales) == 11` (`tests/test_aventura_esquema.py`).

- **D-3 — `Campaña` no gana un puntero a la aventura activa.** «¿Qué aventura está
  activa?» se **deriva** del `estado` en cada `aventuras/<aid>/meta.json` (A-6/A-7):
  con el dato en cada meta y un glob, la pregunta se responde sin segunda fuente; el
  puntero **añade** una. Materializarlo exigiría reabrir un invariante de R1-01 —la
  prohibición de reescribir `meta.json` (`transicion.py:574-578`)— con su guarda y su
  negro propios, y crear la primera migración sin nada que migrar. Tres tests de R1-01
  ya fixan que el campo no existe (añadirlo → 3 rojos), así que la decisión no es una
  preferencia: es lo que la suite ya afirma. El bump de `VERSION_ESQUEMA_CAMPAÑA` pasa
  a apuntar a **R1-03** (el ticket del selector, cuyo escritor sería
  `aventura.seleccionar`); el valor sigue en 1 y el comentario no menciona el nombre
  del campo para que el grep de C-8 siga significando algo.

- **D-4 — El bloqueo por meta ilegible es proporcional, con exención única:
  `archivada`.** Al activar una aventura, el paso 2b examina las metas ilegibles de la
  campaña y bloquea si alguna **aún puede afirmar `activa`**. El criterio decidible es
  un peek pre-esquema **del mismo fichero** (`estado_en_crudo_aventura`): no es una
  segunda fuente de verdad porque no escribe ni cachea nada, solo vuelve a leer lo que
  el fichero alcanza a decir.

  | peek de la meta ilegible | ¿bloquea? | por qué |
  |---|---|---|
  | `archivada` | **no** (y se reporta en `aventuras_ilegibles`) | `archivada` es terminal: esa aventura no puede volver a estar activa; bloquear por ella sería un falso positivo que castiga a toda la campaña por una meta muerta |
  | cualquier otro valor de estado | **sí** | su estado pretendido aún puede afirmar `activa`, y «no sé si hay una activa» no puede responder «no hay ninguna» |
  | vacío (json roto, bytes no decodificables, campo ausente) | **sí** (default seguro) | el fichero no alcanza a decir qué pretendía: es exactamente el caso que la tolerancia convertiría en un «no hay» silencioso |

  La exención es **una** y vive en un solo sitio. Conservador por construcción, y se
  dice: `completada` tampoco puede alcanzar `activa` según D-2, así que eximirla sería
  igualmente correcta y más corto de bloqueo; se excluye **solo** `archivada` porque es
  la terminal del ciclo y cada exención extra es una decisión de ticket sobre un estado
  que el fichero ilegible afirma por sí mismo.

  La forma del paso 2b tiene dos mitades. La primera, con dientes: el bloqueo se mide
  sobre `sospechosas`, y suprimirlo (`if sospechosas:` → `if False:`) pone **7 tests**
  rojos en `tests/test_aventura_transicion.py` (medido). La segunda, el **exclusor de la
  propia aventura** —comparar por `Path`, `r != propia`, porque con `str` la comparación
  sería siempre `True` y el exclusor un no-op silencioso (defecto medido F2-1/F3-8)—, es
  un **riesgo residual declarado**, no una garantía probada: suprimirlo por completo
  (`if r != propia]` → `if True]`) no pone **ningún** test rojo. La razón es estructural:
  cuando la propia meta es ilegible, el paso 1 del mutador —`cargar_aventura` del previo—
  lee la **misma ruta** y aborta con `ErrorEstadoInvalido` antes de que el paso 2b
  decida; y cuando es legible, no está en el universo de ilegibles. Los dos brazos del
  predicado dan hoy el mismo resultado observable. La línea existe por las razones de
  esta D-4, y el rojo que la haría decidir aparecería solo si la ilegibilidad se observa
  de forma **asimétrica** entre el paso 1 y el glob de `aventuras_ilegibles`. Está
  asertado en `test_el_universo_sospechoso_del_paso_2b_excluye_la_propia_por_ruta`.

- **D-5 — R-9: la salida del bloqueo no existe en este ticket.** Si el paso 2b corta
  una activación, `aventuras_ilegibles` **reporta** la ruta, pero no hay ninguna
  primitiva que repare ni retire la meta podrida. La salida de hoy es `rm` manual
  (condicionada a backup previo por `AGENTS.md §16`). El ticket declara esto, no lo
  resuelve: la operación va a **R1-03** como operación de biblioteca (archivar/limpiar
  una meta ilegible) o a **R1-05** con el checkpoint. La exención de D-4 reduce el
  bloqueo a los casos en los que realmente puede haber una `activa` escondida, pero no
  lo elimina.

- **D-6 — Un solo escritor nombrado, y su universo se deriva.**
  `GestorEstado.escribir_meta_aventura_por_texto` es el único punto de escritura de
  `aventuras/<aid>/meta.json` (atómico + fsync, sin evento, sin validación: la
  validación va delante, en `_validar` del conmutador). Termina en el primitivo
  atómico **a propósito**: es lo que lo mete en el universo que deriva G-E1. Lo que lo
  contiene es `PERMITIDOS_GL` (dos módulos) más la derivación del dueño por AST; las
  tablas `_ESCRITORES_SIN_EVENTO` y `ESCRITORES_ESTADO_DE_CAMPAÑA` no son la fuente de
  verdad, son el inventario humano que G-E1 y G-L obligan por `==` a casar con el
  árbol. El token informativo `ESCRITOR_AVENTURA = "aventuras"` vive **fuera** de las
  dos tablas del conmutador (A-9): una rama en la tabla de rutas sería la vía de
  creación con cero eventos que R1-01 prohíbe.

- **D-7 — La lectura tiene dos salidas, como el resto del repo.**
  `cargar_aventura` devuelve `Aventura | None`: ausencia silenciosa (`None`) frente a
  ilegibilidad (`ErrorEstadoInvalido`). No hay un tipo de retorno de tres salidas: los
  tres lectores tolerantes del repo tienen dos y su predicado universal es
  `x is None ⇒ sin dato`; el tercero habría sido la única excepción, y un llamador
  futuro habría leído «no hay activa» donde había «no lo sé». El universo es el
  sistema de ficheros (A-7): `listar_aventuras` es un glob ordenado que descarta las
  ilegibles, y `aventuras_ilegibles` es la denuncia que esa tolerancia necesita. No
  existe `aventuras/indice.json` ni `aventuras/activo.json`.

- **D-8 — El `mkdir` lateral sigue siendo un residuo declarado, no una guarda.**
  `crear_campaña_si_no_existe` no escribe `aventuras/`, y retirar ese `mkdir` sigue
  siendo una propuesta sin ticket aceptado (R-6). Lo que este ticket **sí** entrega es
  la consecuencia observable: un `aventuras/<aid>/` vacío aparece como **ausente**, no
  como ilegible (`test_g6_un_directorio_vacio_es_ausente_y_no_ilegible`), porque no hay
  fichero que entender. Lo que **no** entrega, y se dice en vez de afirmarse: ninguna
  prueba que cace un `mkdir` lateral nuevo. Medido: sembrar una aventura cuya meta no
  casa con su directorio y desactivar el contraste deja la suite entera en verde, así
  que una afirmación del tipo «el contenedor no crea el directorio de aventuras» no
  tendría rojo posible y por C-17 no puede declararse. El hueco queda como límite, con
  el mismo tratamiento que R-8.

## Consecuencias

- `aventuras/<aid>/meta.json` tiene un solo escritor y un solo serializador: lo que se
  valida, lo que se huella y lo que queda en disco son los mismos bytes
  (`texto_aventura_persistido`), o `reparar` descartaría transiciones sanas.
- Una transición ilegal deja el fichero con los **mismos bytes**, cero eventos y cero
  pendiente: la guarda de ciclo no es decorativa porque su negro mide bytes.
- Cero dobles aventuras activas en una campaña **incluso cuando la otra activa se
  esconde tras un fichero ilegible** (peek ≠ `archivada` bloquea), y ninguna meta
  ilegible que el propio fichero declara `archivada` congela el ciclo: la garantía se
  enuncia en términos de lo que el **fichero alcanza a decir**, no de lo que «era».
- El estado es crítico (A-5): toda mutación exige ≥ 1 evento, y la tabla de escalones
  sin log no gana entrada nueva —no hay escalón en el gestor que escriba aventuras.
- `Campaña` no cambia: ni campos, ni bytes, ni `VERSION_ESQUEMA_CAMPAÑA`, ni la
  prohibición de reescribir su `meta.json`. Lo único tocado es el comentario del bump
  (D-3).
- **Ninguna tool `aventura.*` existe en este ticket** (C-15). Las primitivas
  (`guardar_aventura`, `listar_aventuras`, `cambiar_estado_aventura`) son materia para
  las cinco tools de R1-03, que deben auditar y envolverlas, no duplicarlas.

## Lo que el ticket encontró al implementarlo

Un defecto que la spec no podía ver desde fuera: el argumento `estado_nuevo` entra por
una frontera JSON, y en Python `StrEnum` hace que la cadena `'activa'` sea `==` a su
miembro pero **no** `is`. Las decisiones del mutador se toman por `is`, así que con la
cadena el paso 2b no corría y el disco podía llegar a tener dos metas `activa`. La
normalización del argumento en la entrada (`AventuraEstado(estado_nuevo)`) es lo que
hace que la comparación por `is` sea una decisión y no una suerte; un valor que no es
un estado es `TransicionInterrumpida` con cero escrituras.

## Coste

Un glob del universo de aventuras en cada activación (O(n) con lectura de cada meta),
y una relectura por meta ilegible en el paso 2b, dentro de una operación que ya es
O(n). Sin bloqueo de concurrencia (un proceso por campaña, R-4): dos procesos podrían
activar dos aventuras. Irrelevante a escala del modelo de ejecución actual; se nombra,
no se resuelve.
