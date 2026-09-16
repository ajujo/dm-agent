# Esquema: `Aventura`

> Módulo: `dm_agent.esquemas.aventura` · Fase: R1.2 · `version_schema = 1`

## Propósito

La Aventura es el **episodio** de la partida (`ARQUITECTURA.md` §5): «episodio
versionado con ciclo» que «contiene metadatos, guión, timeline y referencias». Este
esquema cierra el hueco que dejaba R1-01: hasta R1-02 no existía tipo, ni estados, ni
transiciones legalmente definidas, ni fichero donde vivir. `ARQUITECTURA.md:356-359`
ya fijaba el layout objetivo `campañas/<cid>/aventuras/<aid>/{meta.json, …}`; R1-02
entrega **solo** el `meta.json` y su ciclo.

Aquí viven **los metadatos y su ciclo**, no el guión: el guión es R2 con el gate
humano H1 sin cerrar (`docs/DECISIONES_ABIERTAS.md`), y un campo de guión hoy sería
la creación parcial que `AGENTS.md §15` prohíbe.

Es el **segundo** esquema del repo que valida su `version_schema` (el primero es
`Campaña`, ADR-0008 D-3): el gate vive en el modelo, no en el lector. Lo que **no**
hay aquí es un puntero a la aventura activa: §5 de la spec lo rechaza y la pregunta
«¿cuál está activa?» se deriva del `estado` en cada `aventuras/<id>/meta.json`
(A-6/A-7).

## Campos

| Campo | Tipo | Validación |
|---|---|---|
| `id` | str | no vacío (`CadenaNoVacia`) + `_validar_id`: **nombre simple** de directorio (sin separadores, distinto de `.`/`..`); replica el criterio de `esquemas/campaña.py:47-77` |
| `campaña_id` | str | no vacío + `_validar_campaña_id`: mismo criterio de nombre simple; ata la meta a la campaña que la contiene y permite a la lectura denunciar una meta fuera de su campaña (T-15) |
| `nombre` | str | no vacío (`CadenaNoVacia`) |
| `estado` | `AventuraEstado` | enum de seis estados; por defecto `borrador`; se persiste como su cadena y un valor desconocido es `ValidationError` |
| `creado_en` | str ISO-8601 UTC | por defecto `_ahora_utc()`; `_validar_fecha` exige zona horaria **también para el valor traído de disco** (réplica del validador de campaña) |
| `version_schema` | int | **`== 1`**; cualquier otro valor aborta nombrando «migración» |

Se prohíben campos extra (`extra="forbid"`).

### Por qué **solo seis campos**

Cada campo omitido tiene ya dueño, o no existe todavía:

| dato | por qué no va en `Aventura` |
|---|---|
| `actualizado_en` | sin lector: la historia de cambios **ya** es `eventos.jsonl` (`docs/esquemas/evento.md`, `AGENTS.md §17`). Sería una segunda copia del mismo hecho |
| puntero a la aventura activa | A-6 / §5 de la spec: se deriva del `estado` en cada meta; el puntero **añade** una fuente (ADR-0009 D-2) |
| `guion`, `sinopsis`, `capítulos`, `timeline`, `npcs`, `tesoro`, `finales` | su escritor es R5 y su esquema es R2 con el gate H1 sin cerrar; hoy serían creación parcial (`AGENTS.md §15`) |
| `tono` / `mundo` / `nivel de juego` | los tres ya rechazados en [`campaña.md`](campaña.md) con «hoy sería un campo muerto»; viven en `config/proyecto.json`; moverlos es R1-04/R9 |

## El ciclo: 11 aristas legales de 36 pares

```
borrador   → {generada, archivada}
generada   → {activa, archivada}
activa     → {pausada, completada, archivada}
pausada    → {activa, completada, archivada}
completada → {archivada}
archivada  → {}                       # terminal
```

| desde | salidas legales |
|---|---|
| `borrador` | 2 (`generada`, `archivada`) |
| `generada` | 2 (`activa`, `archivada`) |
| `activa` | 3 (`pausada`, `completada`, `archivada`) |
| `pausada` | 3 (`activa`, `completada`, `archivada`) |
| `completada` | 1 (`archivada`) |
| `archivada` | 0 (terminal) |
| **total** | **11 legales**, 36 pares ordenados, **25 ilegales** |

La tabla vive en `TRANSICIONES_DE_AVENTURA` y la consulta pura es
`es_transicion_legal(desde, hasta)` (`src/dm_agent/esquemas/aventura.py`). El único
mutador del `estado` es `GestorTransiciones.cambiar_estado_aventura`, que no admite un
`Aventura` del llamador —solo `(campaña_id, aventura_id, estado_nuevo, eventos)`— y
rechaza cualquier par que no sea arista con **cero escrituras** (A-3).

El argumento `estado_nuevo` entra por una frontera JSON, y en Python `StrEnum` hace
que `'activa' == AventuraEstado.ACTIVA` pero **no** `is`. Las decisiones del mutador se
toman por `is`, así que el método normaliza la entrada (`AventuraEstado(estado_nuevo)`):
sin ella, con la cadena, la guarda de unicidad no corría y el disco podía llegar a tener
dos metas `activa`. Un valor que no es un estado es `TransicionInterrumpida` con **cero
escrituras** (ADR-0009).

Las cuatro decisiones de grafo (`ACTIVA → COMPLETADA` sí; `GENERADA → PAUSADA` no;
`COMPLETADA → ACTIVA` no; `ARCHIVADA` terminal y alcanzable desde todo estado) son
**decisiones de ticket**, no hechos documentados: `ARQUITECTURA.md:131` es un ASCII
de una línea y no las fija. Viven declaradas en el ADR-0009 (D-2) para que un humano
pueda rechazarlas sin reabrir el código.

## Versionado: el gate vive en el modelo, no en el lector

`Aventura` valida su `version_schema` **en el modelo** (`_validar_version`, réplica
de ADR-0008 D-3), y por eso lo aplican a la vez quien lee y quien escribe:

- **Escritura**: `GestorTransiciones._validar` hace round-trip del **texto**, así que
  el conmutador no puede escribir una versión de esquema que no sabe leer. El gate es
  ruidoso aquí: aborta.
- **Lectura**: `_texto_aventura_validado` (`estado/gestor.py:125`) traduce el
  `ValidationError` a `ErrorEstadoInvalido` nombrando «migración», exactamente como
  el lector de campaña. No añade una política de versión propia: si el gestor
  comparara `version_schema` por su cuenta habría dos políticas para el mismo fichero,
  y la del modelo seguiría siendo la que nadie consulta.

El validator rechaza **cualquier** valor ≠ 1, no solo `> 1`: no sabemos interpretar un
2, así que un 2 en disco es una anomalía que debe abortar, no material para
reinterpretar. Un `0` o un negativo denuncian un escritor roto: no hay formato previo
del que migrar, R1-02 introduce el formato.

```text
`meta.json` de la aventura declara version_schema=2 y este programa solo entiende
la 1; se requiere una migración antes de leer la aventura 'av-1'
```

«Ausente» sigue siendo una salida distinta y silenciosa: `cargar_aventura` devuelve
`None` sin fichero, mientras que lo ilegible es `ErrorEstadoInvalido`.

## Lectura con dos salidas

| estado en disco | resultado de `cargar_aventura` |
|---|---|
| sin fichero de meta | `None` (silencioso: una aventura puede legítimamente no existir) |
| json ilegible, bytes no decodificables, esquema inválido, identificador disonante o versión no entendida | **`ErrorEstadoInvalido`** nombrando la causa (y «migración» si es la versión) |
| fichero válido | el modelo de `Aventura` |

No hay un tipo de retorno de tres salidas a propósito: los tres lectores tolerantes
del repo tienen dos salidas y su predicado universal es `x is None ⇒ sin dato`. La
denuncia que la tolerancia del glob necesita vive aparte, en
`aventuras_ilegibles(campaña_id) -> list[Path]`, y el único sitio que recorre el
universo es el glob ordenado `_rutas_meta_aventura` (A-7: no existe índice).

## Quién lo escribe y quién lo lee

| operación | símbolo | nota |
|---|---|---|
| serializar | `estado.gestor.texto_aventura_persistido(aventura)` | **único** serializador; vive junto al dueño del fichero (`gestor.py:112`) |
| ruta | `GestorEstado.ruta_meta_aventura(campaña_id, aventura_id)` | `campañas/<cid>/aventuras/<aid>/meta.json` |
| escribir (escenario) | `GestorEstado.escribir_meta_aventura_por_texto(cid, aid, texto)` | atómico + fsync; **sin** evento y **sin** validación (la validación va delante, en `_validar` del conmutador); sin snapshot: el ciclo no reescribe metadatos (A-3) |
| leer | `GestorEstado.cargar_aventura(campaña_id, aventura_id)` | dos salidas; contraste `id`/`campaña_id` contra la ruta |
| listar / denunciar | `listar_aventuras` · `aventuras_ilegibles` | glob ordenado; las ilegibles se descartan del listado y se reportan por ruta |
| peek pre-esquema | `estado_en_crudo_aventura(ruta)` | el `estado` que el fichero **alcanza a decir**; no escribe ni cachea nada (no es una segunda fuente) |
| **crear (producción)** | `GestorTransiciones.guardar_aventura(aventura, eventos)` | exige ≥ 1 evento; cero sobrescritura; no se nace ya jugado (`estado` inicial forzosamente `borrador`) |
| **mutar el estado (producción)** | `GestorTransiciones.cambiar_estado_aventura(cid, aid, estado_nuevo, eventos)` | único mutador del `estado`; orden pendiente → meta → evento → retirada; unicidad de `activa` y bloqueo proporcional por meta ilegible **antes** de cualquier escritura |

El token `ESCRITOR_AVENTURA = "aventuras"` (`transicion.py:146`) es **informativo**
y vive fuera de las dos tablas del conmutador (A-9): una rama en la tabla de rutas
sería la vía de creación con cero eventos que R1-01 prohíbe. El escalón sin evento
(`escribir_meta_aventura_por_texto`) no escribe la aventura en el sentido de juego:
es lo que usa el conmutador en su paso de escritura y lo que un test usa para montar
escenario, espejo de `escribir_meta_por_texto`.

## La capa tool: la familia `aventura.*` (R1-03)

La biblioteca de aventuras es el toolset `aventura.*` de
`src/dm_agent/herramientas/aventura.py`: cinco tools, una por verbo, que envuelven las
primitivas de R1-02 **sin duplicar lógica** (I-A-2: cada tool parsea argumentos, monta su
lote de eventos con los constructores puros de `esquemas/aventura.py` y delega en
`MutadorAventura`).

| tool | `modifica` | destino | primitiva subyacente |
|---|---|---|---|
| `aventura.crear` (`:132`) | `["aventura"]` | — (creación) | `GestorTransiciones.guardar_aventura` vía `MutadorAventura.crear` |
| `aventura.listar` (`:206`) | *(vacía, lectura)* | — | `GestorEstado.listar_aventuras` + `aventuras_ilegibles` |
| `aventura.seleccionar` (`:320`) | `["aventura"]` | `ACTIVA` | `cambiar_estado_aventura` vía `MutadorAventura.aventura` |
| `aventura.pausar` (`:330`) | `["aventura"]` | `PAUSADA` | idem |
| `aventura.archivar` (`:339`) | `["aventura"]` | `ARCHIVADA` | idem |

Las tres de transición son **la misma clase** `_ToolAventuraTransicion` (`:244`) con un
atributo `_estado` distinto (`:326`, `:335`, `:344`): misma delegación, mismo lote,
mismo resultado. Si hubiera tres cuerpos distintos, estarían reimplementando el ciclo.
La familia se expone por turno vía `crear_tools_aventura` (`:347`) y el router la alcanza
por `TOOLS_AVENTURA` (`nucleo/seleccion_tools.py:189-197`).

### La vía única de mutación: el conmutador, sin camino directo

La aventura es la única familia del repo **sin camino directo**. Las otras tres familias
(`ficha`, combate, entidad) caen en un `_directo_*` cuando no hay conmutador
(`nucleo/mutaciones.py:402, 414, …`); `AdaptadorTransicion` **no** define
`_directo_aventura` (lo aserta T-A-4). El motivo está en la clase:
`MutadorAventura` (`nucleo/mutaciones.py:605`) dice que el único escritor de
`aventuras/<aid>/meta.json` es `GestorEstado.escribir_meta_aventura_por_texto`, y llamarlo
desde `nucleo/` no está en `AUTORIZADOS_A_ESCRIBIR`. Así que sin conmutador cableado,
cualquier mutación de aventura lanza `SinConmutadorDeTransicion`
(`nucleo/mutaciones.py:111, 634`) **antes** de tocar disco, y la capa tool lo traduce a
`ok=False` con el mismo mensaje (`herramientas/aventura.py:50-66`). La comprobación es
explícita en las cuatro tools de escritura — `self._mutar.transiciones is None`
(`:167` en `aventura.crear`, `:286` en las tres de transición) — **antes** de cualquier
lectura o escritura (T-A-1a): una `cargar_aventura`
delante devolvería `None` y respondería «aventura no registrada», tapando el gate.

Construir las tools sin conmutador funciona; mutar falla. El conmutador lo cablea
`nucleo/bucle.py` vía `transiciones_de_bucle` (`nucleo/mutaciones.py:693`), que devuelve el
**mismo objeto** que resuelven los cinco adaptadores (uno por tool, construido en
`_ToolAventuraBase.__init__`, `herramientas/aventura.py:111`).

### «Seleccionar» no es un estado: es la arista `→ ACTIVA`

No existe un campo, puntero ni caché de «seleccionada» (ADR-0009 D-3, A-6/A-7). Seleccionar
es **exactamente** la arista del ciclo `→ ACTIVA` y nada más: unicidad por FS, paso 2b
proporcional, guarda de arista, ≥1 evento y candidato por `model_copy` los decide
`GestorTransiciones.cambiar_estado_aventura` (`estado/transicion.py:705`), no la tool. La pregunta «¿cuál está activa?» se deriva en el
momento: `aventura.listar` filtra por `a.estado is AventuraEstado.ACTIVA`
(`herramientas/aventura.py:226-230`) sobre el glob de `listar_aventuras`. Con una activa es
su id; sin activas, `None`; con varias (anomalía) la primera, sin inventar más.

### La convención del evento

El vocabulario es **cerrado** en dos tipos (`esquemas/aventura.py:131-132`), y los dos
constructores puros son los únicos sitios del repo que construyen un evento de aventura:

| tipo | `datos` (exacto) | quién lo emite |
|---|---|---|
| `aventura_creada` (`:141`) | `{"nombre", "estado"}` — valores `str`, nunca enum | `aventura.crear` vía `evento_aventura_creada` (`herramientas/aventura.py:181-186`) |
| `aventura_estado_cambiado` (`:176`) | `{"desde", "hacia"}` — las aristas son datos, no tipos nuevos | las tres de transición vía `evento_aventura_estado_cambiado` (`herramientas/aventura.py:299-304`) |

`datos` está **cerrado**: el constructor no añade claves (p. ej. `aventura_id`), porque los
eventos que R1-02 ya escribió en `eventos.jsonl` tienen esa forma y los nuevos casan byte a
byte; el id de la aventura vive solo en `objetivo`. `actor="dm"` es fijo y no
parametrizable. Cada mutación exige ≥ 1 evento (I-2), así que ninguna tool escribe estado
de juego sin dejar registro auditable. Las líneas citadas son las del árbol actual
(`817e959`); la convención vive en los docstrings de `esquemas/aventura.py:141-174`, que
son los que T-A-11 aserta por derivación.

Las **metas ilegibles** no van a `datos`: se denuncian en el campo **`avisos`** de la
`ResultadoHerramienta` (`herramientas/base.py:25`). `aventura.listar` las recorre con
`gestor.aventuras_ilegibles(campaña_id)` y añade una línea por ruta —
`"meta ilegible no lista: <ruta>"` (`herramientas/aventura.py:231-234`) — mientras que
datos guarda solo el listado limpio y la activa derivada. `datos` es el resultado de la
operación; `avisos` es la denuncia de lo que la tolerancia del glob tuvo que descartar.

## Qué NO cubre todavía

- **R1-03 — Biblioteca (entregado).** Las cinco tools `aventura.*` existen y están
  cableadas por turno (capa documentada arriba); la operación de reparación/retiro de una
  meta ilegible (R-9) **no** es parte: salir del bloqueo sigue siendo `rm` manual con
  backup, cerrada a R1-05 en ADR-0009 D-5.
- **R1-04 — Selector.** No decide qué campaña se juega: `campaña_activa` sigue en
  config.
- **R1-05 — Checkpoint/autosave.** No hay `checkpoint.json`; y la operación de
  reparación/retiro de una meta ilegible (R-9 de la spec) va a R1-05 con el checkpoint,
  no a este ticket (cerrado en ADR-0009 D-5).
- **R1-06 — Campañas heredadas.** Las campañas reales de `storage/` siguen sin
  `meta.json` y sin `aventuras/`; registrarlas es R1-06 con backup previo.
- **R2 — El guión.** `Aventura` no contiene el guión, los capítulos ni la timeline:
  gate humano H1 sin cerrar.
