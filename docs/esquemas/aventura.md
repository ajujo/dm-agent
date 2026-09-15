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

## Qué NO cubre todavía

- **R1-03 — Biblioteca.** No hay toolset `aventura.*` invocable por el LLM: las cinco
  operaciones (crear, listar, seleccionar, pausar, archivar) existen como **primitivas**
  (`guardar_aventura`, `listar_aventuras`, `cambiar_estado_aventura`), y R1-03 las
  envuelve en tools sin duplicar la lógica. Ningún mutador tiene llamador productivo
  todavía (R-1, como `guardar_campaña` en R1-01).
- **R1-04 — Selector.** No decide qué campaña se juega: `campaña_activa` sigue en
  config.
- **R1-05 — Checkpoint/autosave.** No hay `checkpoint.json`; y la operación de
  reparación/retiro de una meta ilegible (R-9 de la spec) va a R1-03 o a R1-05, no a
  este ticket.
- **R1-06 — Campañas heredadas.** Las campañas reales de `storage/` siguen sin
  `meta.json` y sin `aventuras/`; registrarlas es R1-06 con backup previo.
- **R2 — El guión.** `Aventura` no contiene el guión, los capítulos ni la timeline:
  gate humano H1 sin cerrar.
