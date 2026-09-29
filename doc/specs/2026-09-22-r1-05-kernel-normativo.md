# KERNEL NORMATIVO R1-05 — Checkpoint y autosave coherente (C2-LITE)

> **STATUS: APPROVED / CANONICAL.**
> Este documento es la **especificación normativa canónica de R1-05** y su **ÚNICA autoridad
> normativa**. Fue promovido a canónico tras el cierre de la fase SPEC (micro-closure E y
> revisión de Sol de cierre: 0 Critical / 0 Moderate / 1 Minor documental no bloqueante).
> **Arquitectura C2-LITE congelada** (D14 + D15 + D16 + D17 + D18 + D19 + D20).
>
> - El documento `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md` (SPEC v9) es
>   **HISTORICAL / NON-NORMATIVE**: rationale, evolución, decisiones intermedias y trazabilidad
>   histórica. **NO** es autoridad normativa.
> - Un PLAN o una implementación **NO** debe consultar la SPEC v9 para resolver una decisión
>   semántica ausente. Si falta algo, se corrige **este** kernel; no se completa desde la v9.
> - En caso de discrepancia entre ambos documentos, **manda este kernel**.
> - **Autocontenido:** un implementador que lea **sólo** este kernel + el árbol real + `AGENTS.md`
>   y los documentos de producto puede implementar R1-05 sin consultar la SPEC v9 para **ninguna**
>   decisión semántica.

- **Ticket:** R1-05. **Depende de:** R1-01 ✅ R1-02 ✅ R1-03 ✅ R1-04 ✅ R0-03 ✅ R0-04 ✅.
- **Estado:** **APROBADO / CANÓNICO** — única autoridad normativa de R1-05. La SPEC v9
  (`doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md`) queda **degradada a rationale
  no normativo** (ver banner de ese documento).
- **Arquitectura:** **C2-LITE congelada** (D14 + D15 + D16 + D17 + D18 + D19 + D20). Este kernel no
  la reabre, no la amplía y no la reinterpreta.
- **Naturaleza:** documento **normativo** de protocolo. No hay PLAN, no hay implementación, no hay
  commit. La forma exacta de las APIs y de los modelos pydantic la fija el PLAN; la **semántica** de
  cada cláusula es obligatoria.
- **Trazabilidad histórica** (decisiones, findings de rondas, texto revocado, alternativas
  descartadas): **fuera** de este kernel, en `.scratch/r1-05-recon/` y en la SPEC v9. Aquí no hay
  historia: sólo lo que hay que construir.

---

## NK0 — Alcance y fronteras

**R1-05-K0.1 (objetivo).** R1-05 introduce el **manifest/checkpoint** (`M`) y el **coordinador de
unidad** (`U`) que hacen que, tras un corte del proceso, exista una respuesta **determinista** —sin
reloj, sin `mtime`, sin heurística— a dos preguntas: *¿cuál es el último punto jugable confirmado?* y
*¿qué efectos de la unidad abierta se aplicaron?*

**R1-05-K0.2 (pertenece a R1-05).** `EstadoPartida` v2 con puerta de versión estricta; `U` v1 y su
módulo dueño; el protocolo de unidad `BEGIN → … → COMMIT`; las cinco clases de unidad; la evidencia
de recuperación por clase de efecto; el escritor normativo `turno.confirmar` como tool `INTERNAL`; el
preflight semántico en dos niveles; la FASE 0 read-only de los puntos de entrada externos; el
bootstrap del primer manifest con predicado de storage nuevo; el validador de argumentos de FASE 0;
el migrador v1→v2; el endurecimiento de `fsync`; el guard contra el camino directo; la primitiva de
reconciliación de **evidencia propia** de R1-05.

**R1-05-K0.3 (NO pertenece a R1-05).**

| queda fuera | de quién es |
|---|---|
| migración de `storage/` real, política y UX de reanudación, bootstrap de storage **legado**, retirada del fallback histórico `Sesion.ultima`, recuperación de **producto** tras cierre abrupto real | **R1-06** |
| modelo estructurado de **capítulo** y su materialización en `M` (`version_schema = 3`) | **R2** |
| UX interactiva de selección / reanudación en caliente | **R9** |
| concurrencia multi-proceso | sin ticket; el modelo de fallo es **S1** (monoproceso) y `fronteras_iniciales` lo **detecta** |

**R1-05-K0.4 (no hay `checkpoint.json`).** `M` (`storage/campañas/<c>/estado_partida.json`) es el
**único** manifest. Dos artefactos de checkpoint serían dos verdades del mismo hecho. El listado
aspiracional de `docs/ARQUITECTURA.md` que menciona `checkpoint.json` queda **revocado** por R1-05 y
su retirada del documento es del cierre de fase.

**R1-05-K0.5 (las tres capas de estado, disjuntas).**

| capa | artefacto | qué representa | quién lo escribe |
|---|---|---|---|
| **manifest / checkpoint** | `M` = `estado_partida.json` | el **último punto jugable confirmado**: punteros, fronteras e identidades. **No** modela el mundo (sin HP, XP, inventario, ficha, combate, entidades) | sólo el COMMIT, vía `turno.confirmar` → conmutador |
| **coordinador de unidad** | `U` = `turno_pendiente.json` | la **unidad de atomicidad y de autosave** abierta: identidad, prueba del predecesor, operaciones, suboperaciones, fronteras, y (en `CLASE-B`) el bloque de preparación. Cardinalidad máxima **1** por campaña | el coordinador, por las primitivas atómicas de `estado/io.py` |
| **pendiente de dominio (R0-03)** | `P` = `transicion_pendiente.json` | una **mutación de dominio de bajo nivel** (una transición del conmutador) a medio cerrar | `GestorTransiciones` (R0-03, sin cambios de protocolo) |

`U` **no** es `P`, **no** es un after-state, **no** es un event store (`E` lo es) y **no** es un
checkpoint (`M` lo es). Cada transición de dominio sigue abriendo su propio `P` con su huella y su
`unlink`; `U` **no** participa de `_abrir`/`_commit`/`_cerrar`.

**R1-05-K0.6 (C2-LITE congelada).** La unidad de atomicidad es la **unidad lógica** `U`; R0-03 se
reutiliza **byte a byte** para cada transición individual. No se añade un segundo diario, ni una
segunda fuente de verdad, ni un sexto `tipo_unidad`, ni un evento propio de recuperación.

---

## NK1 — Esquemas durables (definición única)

Esta sección es la **única** definición de la representación durable de R1-05. Ninguna otra sección
de este kernel redefine estos objetos: sólo los referencia.

Convenciones de la tabla de cada campo: **tipo**; **req** (obligatorio / condicional); **ausente vs
`null`**; **dueño** (quién lo produce); **fase legal**; **mutable/inmutable**; **propósito**.

### NK1.1 — `M` — `EstadoPartida` v2

`M` es el manifest. Contrato negativo: **no modela el mundo**; guarda punteros, fronteras e
identidades del último punto confirmado. `extra="forbid"`.

| campo | tipo | req | ausente/`null` | dueño | mutable | propósito |
|---|---|---|---|---|---|---|
| `id` | `CadenaNoVacia` | sí | — | primer COMMIT | inmutable | identidad del manifest |
| `campaña_id` | `CadenaNoVacia` | sí | — | COMMIT | inmutable | pertenencia; == directorio |
| `personaje_activo_id` | `CadenaNoVacia \| None` | no (default `None`) | `null` = sin personaje activo | COMMIT (sink derivado, NK9.6) | por COMMIT | eje vivo |
| `fase_actual` | `FaseActual` | no (default `EXPLORACION`) | — | COMMIT | por COMMIT | estado para el **siguiente** input, no historia |
| `escena_actual` | `str` | no (default `""`) | — | COMMIT | por COMMIT | destino de la última suboperación `APPLIED` de escena por ordinal (NK9.5) |
| `turno` | `int ≥ 0` | no (default `0`) | — | COMMIT de `NORMAL` | por COMMIT | nº de turnos **conversacionales** confirmados |
| `sesion_id` | `str \| None` | **sí** | `null` = «sin sesión autoritativa todavía»; **sólo** alcanzable en `M` migrado de v1 o bootstrap abortado antes de crear la sesión | COMMIT | por COMMIT | **autoridad de sesión** |
| `sesion_bytes_confirmados` | `int ≥ 0 \| None` | **sí** | `null` = **UNKNOWN** | COMMIT | por COMMIT | frontera confirmada de `S` (offset) |
| `sesion_prefix_sha256` | `str \| None` | **sí** | `null` ⇔ `sesion_bytes_confirmados` es `null` (UNKNOWN); **nunca** `null` con offset entero | COMMIT | por COMMIT | **huella del prefijo confirmado de `S`**: `sha256(bytes[0:sesion_bytes_confirmados])` (NK1.3) |
| `evento_confirmado_id` | `str \| None` | **sí** | `null` = sin eventos confirmados | COMMIT | por COMMIT | `id` del **evento de commit canónico inmediatamente posterior** al prefijo confirmado de `E` (identidad lógica **de la cola confirmada**, NK1.3 regla 1-bis) |
| `eventos_byte_offset` | `int ≥ 0 \| None` | **sí** | `null` = **UNKNOWN** | COMMIT | por COMMIT | **offset de INICIO del evento de commit confirmado actual**: `bytes(E)[0:eventos_byte_offset]` son todos los bytes confirmados **anteriores** a ese evento (NK1.3 regla 1-bis) |
| `eventos_prefix_sha256` | `str \| None` | **sí** | `null` ⇔ `eventos_byte_offset` es `null` (UNKNOWN); **nunca** `null` con offset entero | COMMIT | por COMMIT | **huella del prefijo confirmado PRE-COMMIT de `E`**: `sha256(bytes[0:eventos_byte_offset])` (NK1.3). **NO** incluye el evento de commit (no autorreferencia) |
| `narrativa_bytes_confirmados` | `int ≥ 0 \| None` | **sí** | `null` = **UNKNOWN** | COMMIT | por COMMIT | frontera confirmada de `N` |
| `narrativa_prefix_sha256` | `str \| None` | **sí** | `null` ⇔ `narrativa_bytes_confirmados` es `null` (UNKNOWN); **nunca** `null` con offset entero | COMMIT | por COMMIT | **huella del prefijo confirmado de `N`**: `sha256(bytes[0:narrativa_bytes_confirmados])` (NK1.3) |
| `version_schema` | `int` | no (default `2`) | — | constante del protocolo | inmutable | puerta estricta (NK1.9) |

**Reglas duras.**

1. **`null` ≠ `0`.** `null` = **DESCONOCIDO**; `0` = **vacío confirmado**. Ninguno de los dos es un
   default admitido en el camino productivo: el COMMIT escribe **siempre** un entero **medido** (`0`
   sólo si el artefacto está vacío demostrado, NK1.8). `null` **sólo** lo produce el migrador v1→v2.
2. **Un COMMIT nunca escribe `sesion_id == null`.** La combinación `sesion_id == null` con una
   frontera de sesión entera **no tiene productor** y la admisión la rechaza.
3. **Toda frontera confirmada lleva su huella.** `sesion_bytes_confirmados`/`narrativa_bytes_confirmados`/`eventos_byte_offset`
   con valor entero **exigen** su `*_prefix_sha256` correspondiente (`sha256` de `bytes[0:offset]`,
   NK1.3). `null` de offset ⇔ `null` de huella. Un offset entero con huella `null`, o una huella
   presente con offset `null`, ⇒ `INVALID` (dos verdades del mismo hecho, N10/N13).
4. **`E` confirmado se representa por DOS piezas CONTIGUAS, no por una ni por tres.** El estado
   confirmado del log de eventos es `ConfirmedEventAnchor(M, E)` (NK1.3 regla 1-bis):
   (i) el **prefijo pre-commit** `bytes(E)[0:eventos_byte_offset]`, cuya integridad física demuestran
   `eventos_byte_offset`+`eventos_prefix_sha256`;
   (ii) **exactamente un** registro de evento que **comienza** en el byte `eventos_byte_offset` y
   **termina** en el separador JSONL: el **evento de commit canónico** `C` con
   `C.id == evento_confirmado_id` (identidad lógica de la cola confirmada).
   **No** se sustituye una pieza por otra ni se elimina ninguna: el manifest confirmado debe poder
   demostrar **a la vez** hasta qué bytes se confirmó el prefijo, dónde empieza el evento de commit y
   que ese evento confirma exactamente a `M` (N30/N37).
4-bis. **`eventos_byte_offset` es el OFFSET DE INICIO del evento de commit, NO el EOF posterior a
   él.** `eventos_prefix_sha256 = sha256(bytes(E)[0:eventos_byte_offset])` cubre **solo** bytes que ya
   existen **antes** de que `C` se construya y se appenda. **Prohibido** interpretar
   `eventos_byte_offset` como `len(E)` tras el append del commit, y **prohibido** hacer que
   `eventos_prefix_sha256` incluya el evento de commit: el `commit_event.datos` contiene el `TARGET`
   (= `M`), de modo que un hash que cubriese `C` se incluiría a sí mismo (huella autorreferencial
   imposible). La única representación válida de la cola confirmada es la de la regla 4 (prefijo
   pre-commit por huella **+** el evento de commit por identidad/carga canónica).
5. **Sin bandera sucia.** «Hay una unidad abierta» se **deriva** de la existencia de `U`.
6. `M` **no** gana campos en R1-05 **salvo** los de huella/offset de prefijo de esta cláusula
   (`sesion_prefix_sha256`, `narrativa_prefix_sha256`, `eventos_byte_offset`, `eventos_prefix_sha256`),
   que son la representación de la integridad del prefijo confirmado exigida por NK1.3.

### NK1.2 — `PruebaManifest` — prueba del predecesor

`U` persiste, **en el BEGIN y antes de cualquier efecto**, una representación **canónica** del `M`
vigente (o la marca explícita de que `M` no existía), suficiente para decidir `M == predecesor
esperado` **sin memoria de proceso** y sin reconstruir `M` con reglas dispersas.

```
prueba_manifest := {
  existia:        bool,          # false ⇔ M ausente en el BEGIN (sólo CONTROL_BOOTSTRAP)
  sha256:         str,           # sha256 del texto canónico persistible de M (o del vacío si no existía)
  representacion: {              # null ⇔ existia == false
      id, campaña_id, turno, sesion_id, escena_actual, fase_actual, personaje_activo_id,
      sesion_bytes_confirmados, sesion_prefix_sha256, narrativa_bytes_confirmados,
      narrativa_prefix_sha256, evento_confirmado_id, eventos_byte_offset, eventos_prefix_sha256,
      version_schema   # el predecesor copia el par completo (offset pre-commit + huella + id del
                       # evento de commit confirmado del predecesor), no un ancla parcial
  } | null,
}
```

| aspecto | regla |
|---|---|
| canonicidad | el `sha256` se calcula sobre el **texto canónico persistible** de `M` con el **mismo** serializador del conmutador (`model_dump_json(indent=2)`); **nunca** sobre `st_mtime`, `st_size` ni el contenido crudo |
| juez | se compara por `sha256` **y** por igualdad de campos: la huella es el atajo, la igualdad es el juez |
| `M` ausente | `existia: false` y `representacion: null`; **sólo** válido para `CONTROL_BOOTSTRAP` |
| `M` presente | `existia: true` **y** `representacion` completa; `existia: true` con `representacion: null` ⇒ `U` corrupta ⇒ `RECOVERY_REQUIRED` |
| lector único | `comprobar_predecesor(c, U)`. **Ningún** otro punto re-deriva el predecesor |
| qué **no** es | **no** duplica estado de dominio: copia los **punteros y fronteras** de `M`, no el mundo |

`fronteras_iniciales` **no** es fuente del predecesor: es la **medida física** de `E`/`S`/`N` al
abrir. Puede coincidir con `prueba_manifest`, pero **no se supone**: una discrepancia entre ambas ⇒
`RECOVERY_REQUIRED` (nunca una elección silenciosa).

### NK1.3 — `SessionFrontier` / `ConfirmedPrefix` (una sola representación de frontera appendable)

```
SessionFrontier := {
  session_id:     str,           # identidad del stream al que pertenece
  ruta_relativa:  str,           # canónica, relativa a la raíz del storage
  byte_offset:    int ≥ 0,       # la frontera medida, en BYTES
  prefix_sha256:  str,           # OBLIGATORIO: sha256 EXACTO de los bytes [0:byte_offset]
  sha256_cabecera: str | null,   # huella de la cabecera si el stream es de sesión
  identidad:      str,           # binding de identidad/header exigido por el esquema del stream
  rol:            "sesion_predecesora" | "sesion_objetivo" | "narrativa" | "eventos",
}
```

Una frontera **nunca** es un entero suelto: siempre nombra su stream. **Una frontera sólo se aplica
al stream al que pertenece.** La unidad física es el **byte**, nunca el índice de lista ni el número
de línea.

**R1-05-K1.3 (integridad del prefijo confirmado).** Una frontera de un artefacto **appendable**
(`E`, `N`, `S`) **nunca** puede reducirse a un `byte_offset` desnudo: un desplazamiento demuestra
**cuánto** se confirmó, **no** **qué**. Se define la **representación conceptual única**
`ConfirmedPrefix` (`ArtifactFrontier`), que es exactamente el `SessionFrontier` de arriba para todo
stream appendable:

```
ConfirmedPrefix := {
  artifact identity:  session_id | "eventos" | ruta canónica,   # el stream nombrado
  byte_offset:        int ≥ 0,                                  # F
  prefix_sha256:      str,        # SHA-256 EXACTO de los bytes [0:byte_offset]
  identidad/header binding:  sha256_cabecera + identidad exigidos por el esquema del stream,
}
```

`prefix_sha256` es, **por definición**, `sha256(bytes[0:byte_offset])` del stream nombrado.

**Antes de adjudicar cualquier tail (`F:P`) sobre un artefacto con frontera confirmada**, el orden es
**obligatorio y único**:

```
validar_y_leer_prefijo_confirmado(artefacto, frontier):
 1. validar la ESTRUCTURA FÍSICA COMPLETA a EOF (NK11.4-bis A)   # sin mirar la frontera
 2. releer los bytes confirmados [0:F] del disco AHORA
 3. verificar  sha256(bytes[0:F]) == frontier.prefix_sha256     # y el header binding
       · coincide  -> el prefijo está INTACTO: sólo entonces se analiza la cola F:EOF
       · NO coincide -> FAIL CLOSED (RECOVERY_REQUIRED, cero escrituras), aunque la longitud sea la
                         misma: un mismo tamaño con el prefijo cambiado NO es el mismo contexto
 4. sólo tras (3) se pasa a la ADJUDICACIÓN de la cola (NK11.4-bis B / B de esta corrección)
```

**Reglas duras.**

1. **Mismo tamaño, prefijo distinto ⇒ FAIL CLOSED.** Una sustitución de igual longitud dentro del
   prefijo confirmado de un stream appendable **nunca** se acepta como contexto confirmado: la huella
   del prefijo es el juez, no el `byte_offset`.
1-bis. **`E` se representa por `ConfirmedEventAnchor` (C-1, corrección del ancla de commit).** El
   estado confirmado de `E` **no** es un prefijo único: son **dos piezas contiguas** que se verifican
   por separado.

```
ConfirmedEventAnchor(M, E) :=  (O, H, CID, C)  donde
  O   := M.eventos_byte_offset            # OFFSET DE INICIO del evento de commit confirmado
  H   := M.eventos_prefix_sha256          # == sha256(bytes(E)[0:O])
  CID := M.evento_confirmado_id           # == C.id
  C   := el registro de evento que EMPIEZA EXACTAMENTE en el byte O y termina en el separador JSONL
```

   `O` es el **offset de inicio del evento de commit confirmado actual**, **no** el EOF posterior a
   él: `bytes(E)[0:O]` son **todos** los bytes confirmados **anteriores** al evento de commit `C`
   (prefijo **pre-commit**), y `H = sha256(bytes(E)[0:O])` es su huella. `CID` es la identidad lógica
   de la **cola confirmada**: el `id` de `C`, el **único** evento de commit canónico que sigue
   inmediatamente al prefijo.

   **`eventos_prefix_sha256` NO incluye el commit event.** El `commit_event.datos` contiene el `TARGET`
   canónico (= `M`), así que un hash de prefijo que cubriese `C` se incluiría a sí mismo: una huella
   autorreferencial **imposible**. Por eso el ancla se **parte** en (i) huella del prefijo pre-commit
   **y** (ii) identidad/carga canónica del evento de commit. **Prohibido** exigir que
   `eventos_byte_offset == len(E)` tras el append del commit, y **prohibido** cualquier esquema en el
   que `eventos_prefix_sha256` dependa de bytes que contienen `eventos_prefix_sha256`.

   **Bindings canónicos suficientes SIN `U` (prueba de no-autorreferencia del commit event, Q2/Q3).**
   Tras `unlink U`, el propio `M` durable **ancla** al evento de commit sin necesidad de ninguna huella
   nueva en `M` y sin ciclo alguno:

   ```
   verificar_commit_event_confirmado(M, E) -> OK | ROTO        # sin U; tras cleanup
     1. sha256(bytes(E)[0:O]) == H                              # Q1: prefijo intacto (falla cerrado)
     2. existe un boundary de registro EXACTAMENTE en O, decodifica a un Evento C válido y termina en
        el separador JSONL (framing exacto)                      # el commit empieza en O
     3. C.id == CID == M.evento_confirmado_id                   # identidad lógica de la cola
     4. C.tool == "turno.confirmar"                             # carga canónica de su clase
     5. C.tipo ∈ {turno_confirmado, sesion_activada, estado_inicializado}   # tabla NK1.10
     6. C.id == uuid5(NAMESPACE_R1_05, f"{C.datos.campaña_id}:{C.datos.turno_tx_id}:commit").hex
        ∧ C.datos.campaña_id == M.campaña_id                    # liga el id al `datos` del propio C
     7. C.datos contiene un `EstadoPartida` v2 canónico IGUAL CAMPO A CAMPO a `M` (mismo serializador
        del conmutador; el juez es la igualdad de campos, N37)   # Q2/Q3: `datos` load-bearing
     => OK sólo si 1-7 se cumplen; cualquier fallo => ROTO => FAIL CLOSED (cero escrituras)
   ```

   **Por qué `M` basta y por qué NO se añade una huella de `C` a `M`.** Las piezas 3-7 ligan `C` a `M`
   **por igualdad de contenido** (el `EstadoPartida` dentro de `C.datos` **es** `M`), no por huella:
   `M` no hashea `C`, y `C` embebe `M`, así que la relación es acíclica. **Prohibido** añadir a `M`
   cualquier `commit_event_sha256` o huella de la representación canónica de `C`: `C` contiene a `M`,
   de modo que tal huella se incluiría a sí misma (autorreferencia) sea cual sea la proyección elegida.

   **Campos del commit event que son LOAD-BEARING (verificados tras el cleanup):** `id`, `tool`,
   `tipo`, `datos` (y dentro de él `campaña_id`, `turno_tx_id` y el `EstadoPartida` v2 == `M`).
   **Campos INFORMATIVOS (no verificables contra `M` tras el cleanup y por tanto declarados NO
   load-bearing):** `timestamp`, `actor`, `objetivo`, `motivo`. Una sustitución de igual longitud de la
   línea de commit que altere **cualquier** campo load-bearing se detecta (piezas 3-7); una que altere
   **solo** un campo informativo **no** se detecta, y eso es conforme: esos campos no portan la
   confirmación. Mientras `U` existe, el binding es **más fuerte**: `E[commit_event.id] ===
   U.commit_event` (byte a byte, NK9.4).

   **Adjudicación de la cola posterior.** Los bytes que siguen a `C` (`> O + len(bytes_canónicos(C))`)
   **no** son parte del commit anterior: pertenecen a una `U` **posterior** y se adjudican por el
   mecanismo normal (`atribuir_tail`, NK11.4-bis B). **Prohibido** declarar corrupción por la mera
   presencia de bytes legítimos de una unidad posterior, y **prohibido** exigir `len(E) ==
   O + len(C)` de forma universal: la igualdad **exacta** sólo se exige cuando no existe una `U`
   posterior con efectos sobre `E`.

   `U.fronteras_iniciales.evento_tail` mide el último `id` físico de `E` en el BEGIN (NK1.3-bis). El
   dueño serializado del **prefijo pre-commit** de `E` es el par offset+huella del manifest (y, dentro
   de la unidad, el efecto `APPEND_BACKED` de `E` cuando exista); el dueño del **evento de commit** es
   el propio `commit_event` canónico (en `U` mientras existe; en `E` tras el append).
2. **No se acepta contexto confirmado si la huella del prefijo no coincide.** El contexto
   (`contexto_de_unidad`, NK7.2) se compone **sólo** de prefijos cuya `prefix_sha256` se ha verificado.
3. **Actualización coherente de la frontera.** Cuando una frontera avanza (efecto `APPLIED`), el
   `byte_offset` **nuevo** y su `prefix_sha256` **nuevo** (SHA-256 de los bytes `[0:byte_offset_nuevo]`)
   se publican **coherentemente**, en la **misma** snapshot durable, cuando corresponde a una misma
   escritura (NK7.3): nunca se publica un `byte_offset` nuevo con la huella del prefijo viejo.
4. **Sin cadena de hashes adicional.** Un único SHA-256 del prefijo es **suficiente** para la
   semántica exigida (demostrar que el contexto confirmado es exactamente el mismo). **Prohibido**
   añadir un `hash-chain` (un hash por bloque, encadenado) como requisito de esta cláusula: no aporta
   nada que el SHA-256 del prefijo no demuestre ya. El PLAN **puede** optimizar la implementación
   (p. ej. calcular el prefijo incrementalmente), pero **no omitir** la comprobación.
5. **El prefijo confirmado es autoridad de lectura, no de escritura.** Verificar el prefijo **no**
   autoriza a escribir en `[0:F]`: la parte confirmada es **intocable** (NK11.4-bis regla 4).

### NK1.4 — `U` — `TurnoPendiente` v1

`U` existe **sólo** mientras una unidad está abierta. Vive en el mismo directorio que `M` y `P`.

| campo | tipo | req | ausente/`null` | dueño | fase legal | mutable | propósito |
|---|---|---|---|---|---|---|---|
| `version_schema` | `int` (`2`) | sí | — | BEGIN | siempre | inmutable | gate: `≠ 2` ⇒ `RECOVERY_REQUIRED`, nunca «lo ignoro» (F-08: era `1`; el campo `tool_batches` es append-only) |
| `turno_tx_id` | `str` (uuid4 hex) | sí | — | BEGIN | siempre | inmutable | **identidad de la unidad**; no es un timestamp |
| `tipo_unidad` | `"NORMAL" \| "TOOL" \| "CONTROL_NUEVA" \| "CONTROL_CIERRE" \| "CONTROL_BOOTSTRAP"` | sí | — | BEGIN | siempre | inmutable | decide el incremento de `turno` y el protocolo de recuperación |
| `campaña_id` | `str` | sí | — | BEGIN | siempre | inmutable | **autoridad** de campaña del contexto |
| `sesion_predecesora_id` | `str \| None` | sí | `null` ⇔ `M` no declaraba sesión o no existía | BEGIN (desde `M`) | siempre | **inmutable** | sesión autoritativa del predecesor; prueba `PREDECESSOR` |
| `sesion_objetivo_id` | `str \| None` | sí | `null` **sólo** si `sesion_predecesora_id` también lo es y la clase es bootstrap… en la práctica: presente salvo bootstrap sin predecesor | BEGIN (id **planificado** en `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`; igual al predecesor en el resto) | siempre | inmutable | sesión que la unidad deja activa al cerrar (`TARGET.sesion_id`) |
| `turno_base` | `int ≥ 0` | sí | — | BEGIN (desde `M`) | siempre | inmutable | `M.turno` en el BEGIN (el predecesor) |
| `prueba_manifest` | `PruebaManifest` | sí | — | BEGIN | siempre | inmutable | prueba del predecesor |
| `fronteras_iniciales` | `FronterasIniciales` = `{evento_tail: str \| None, sesion_predecesora: SessionFrontier \| None, narrativa_bytes: int \| None}` (R1-05-K1.3-bis) | sí | `evento_tail` puede ser `null` (log vacío); `narrativa_bytes` puede ser `null` = UNKNOWN (`N` no medible) | BEGIN | siempre | inmutable | fotografía al abrir; detecta escritor ajeno. **No** es el dueño serializado de ninguna frontera |
| `sesion_predecesora_frontier` | `SessionFrontier \| None` | sí (nullable) | `null` ⇔ `sesion_predecesora_id == null` | BEGIN | siempre | inmutable | dueño serializado de la frontera del stream **predecesor** |
| `sesion_objetivo_frontier` | `SessionFrontier \| None` | sí (nullable) | ver NK7 (depende de la familia) | BEGIN / **avance explícito** (NK7.3) | siempre | **mutable** (avanza) | dueño serializado de la frontera del stream **objetivo**; su valor legal en cada instante es `frontier_objetivo_esperado(U)` (NK7.4) |
| `fase_ejecucion` | `FaseEjecucion` (enum CERRADO, variantes por tipo, NK3-ter) | **sí** | — | BEGIN (fase inicial) y **cada productor que avanza el trabajo de la unidad** | siempre | **mutable**, sólo hacia delante por la transición normativa de su tipo | **progreso durable de la unidad**: dice en qué punto del trabajo lógico está. `COMPLETA` es la fase terminal. La completitud **se deriva**: `ejecucion_completa(U) := U.fase_ejecucion == COMPLETA` (NK3-bis) |
| `clasificacion_storage` | `TestigoStorage` | **sí** para `TOOL`, `CONTROL_CIERRE`, `CONTROL_BOOTSTRAP`; **no** para `NORMAL`, `CONTROL_NUEVA` | — | BEGIN | siempre | inmutable | testigo de storage del BEGIN (**esquema y algoritmo en NK8.5**). Obligatorio para toda unidad **elegible para aborto limpio** (`TOOL`, `CONTROL_CIERRE`, NK13) y para el bootstrap; su ausencia en esas clases ⇒ `INVALID` |
| `operaciones` | `list[Operacion]` | sí (puede ser `[]`) | — | productores NK4 | siempre | **append-only** (sólo `estado` mutable) | efectos de nivel de operación |
| `suboperaciones` | `list[Suboperacion]` | sí (puede ser `[]`) | — | productores NK4 | siempre | **append-only** (sólo `estado` mutable) | efectos de nivel de suboperación |
| `effects_enrolled` | `int ≥ 0` | sí | — | cada productor NK4, en la **misma** escritura atómica que inscribe el efecto | siempre | **mutable**, estrictamente creciente | nº TOTAL de `EfectoPersistido` ya inscritos en `U` (operaciones **más** suboperaciones). Es la fuente del `effect_seq` (NK1.5-bis-2): `effect_seq = effects_enrolled` **antes** de publicar el efecto nuevo |
| `commit_event_orden` | `int` | condicional | **ausente** en `CLASE-A` | PREPARE | `CLASE-B` | inmutable | `len(suboperaciones) - 1` si hay subops, `0` si no |
| `commit_event` | `dict` (envolvente completa de `Evento`) | condicional | **ausente** en `CLASE-A` | PREPARE | `CLASE-B` | **inmutable** desde su publicación | evento canónico de commit, persistido **antes** del despacho |
| `commit_target_sha256` | `str` | condicional | **ausente** en `CLASE-A` | PREPARE | `CLASE-B` | inmutable | huella del `TARGET` serializado |
| `tool_batches` | `list[LLMToolBatch]` | **sí** (puede ser `[]`) | `[]` ⇔ la unidad no ha recibido ninguna respuesta del LLM con `tool_calls` | al recibir una respuesta del LLM con `tool_calls`, ANTES de la primera tool call | cualquiera (`NORMAL`, `TOOL`, …) | **append-only**; cada batch **inmutable** desde su publicación | **recetas durables de las respuestas del LLM con `tool_calls`**, en orden de round (posición en la lista). Un `NORMAL` abarca todo el turno conversacional hasta `S.assistant` y puede contener 0..N respuestas con `tool_calls` (F-08): cada respuesta aporta **un** `LLMToolBatch` (`batch_id`, identidad de respuesta, invocaciones ordenadas con ordinal **local** base 0, `invocation_id`/`model_tool_call_id`/`tool_name`/args canónicos). **NO** existe un campo singular `tool_batch`. **NO** está restringido al `tipo_unidad` `TOOL` |
| `tool_plans` | `list[ToolInvocationPlan]` | **sí** (puede ser `[]`) | `[]` ⇔ no hay planes de invocación pendientes | cada productor, ANTES del primer efecto físico de **esa** invocación | cualquiera | **append-only** (sólo `estado`/progreso mutable) | **un plan por invocación** (NK4.7-bis): `invocation_id`, ordinal, tool, args canónicos, efectos de dominio previstos y su `effect_seq`, `S.tool_result` pre-sellado y su effect, bindings. **No** es un único plan por unidad, y **no** es exclusivo de `TOOL` |
| `estado` | `"abierta"` | sí | — | BEGIN | siempre | inmutable | valor único en v1; punto de transición de esquema futuro |

**R1-05-K1.1 (contrato negativo de `U`).** `U` **no** es: (1) duplicación de estado de dominio —no
contiene HP, XP, inventario, condiciones, ficha, combate ni entidades—; (2) sustituto de `P`;
(3) un after-state —no guarda el contenido de ningún fichero—; (4) un event store; (5) un
checkpoint.

**R1-05-K1.2 (dos roles de sesión, disjuntos).** Una unidad que **rota** la sesión
(`CONTROL_NUEVA`, `CONTROL_BOOTSTRAP`) tiene **dos** sesiones legítimamente distintas a la vez:
**predecesora** (la que `M` declaraba) y **objetivo** (la que la unidad creará y dejará activa).

- `sesion_predecesora_id != sesion_objetivo_id` **no** es contradicción: es el estado **normal** de
  una rotación. Ni la FASE 0 ni el binding de campaña rechazan la unidad por que difieran.
- **Sí** se rechaza por **inconsistencia**: si el predecesor no casa con `M.sesion_id`/
  `fronteras_iniciales`, si el objetivo no casa con la `CREATE_BACKED` aplicada ni con `TARGET`, o si
  `campaña_id` difiere ⇒ `INVALID` / `RECHAZO_IDENTIDAD`.
- **Cada rol tiene su campo** (`sesion_predecesora_frontier`, `sesion_objetivo_frontier`) y **nunca**
  se aplica a un stream el `byte_offset` de otro.
- **Prohibido** un único campo `sesion_id` con dos significados según el momento.

**R1-05-K1.3-quater (un solo progreso durable).** `U` tiene **un único** observable de progreso: `fase_ejecucion`. **Prohibido** persistir un segundo booleano independiente de completitud (`ejecucion_completa`, `completa`, `cerrado`, `hito`, o cualquier equivalente): la completitud **se deriva** de la fase (NK3-bis). Dos campos que puedan divergir son dos verdades del mismo hecho (N10/N19).

**R1-05-K1.3 (partición discriminada de `U`: `CLASE-A` / `CLASE-B`).** Exactamente **dos** formas
serializadas, discriminadas por la **presencia** de la clave `commit_event`:

| forma | claves `commit_event` / `commit_event_orden` / `commit_target_sha256` | cuándo |
|---|---|---|
| **`CLASE-A`** (`OPEN`) | **OMITIDAS las tres**. La clave **no existe** en el JSON | del BEGIN a `PREPARE` (exclusive) |
| **`CLASE-B`** (`PREPARED`) | **PRESENTES las tres**, completas y coherentes | de `PREPARE` (inclusive) al `unlink` |

Reglas duras:

1. **`null` nunca significa «ausente».** Una clave presente con valor `null` es **presencia** ⇒
   `INVALID`. El BEGIN **no** escribe `commit_event: null`: **omite** la clave.
2. **`CLASE-B` es todo-o-nada.** Las tres claves son **inseparables**: una o dos presentes ⇒
   `INVALID`.
3. **El discriminante es la presencia, no el valor**: `commit_event: {}` es *presente* (y luego
   inválido por no validar como `Evento`), **no** `CLASE-A`.
4. **Una sola transición `CLASE-A → CLASE-B`**, en **una** escritura atómica (NK9.3). **No existe**
   forma intermedia publicable ni transición inversa.
5. **`exclude_none` recursivo PROHIBIDO** como mecanismo de serialización de `U`: en la versión de
   pydantic del repo es recursivo y eliminaría **todo** campo con valor `None`, destruyendo el
   round-trip de los nullable legítimos. La omisión es **selectiva y explícita**: o un *dump*
   completo seguido de la eliminación de la **tupla exacta** de claves de preparación, o dos modelos
   discriminados. **Un `null` legítimo nunca se omite.** Test obligatorio: round-trip
   `modelo → JSON → modelo` de un `CLASE-A` con todos sus nullable legítimos a `null` ⇒ valida e
   **iguala** el original.

**R1-05-K1.3-bis (`fronteras_iniciales`: una sola forma serializada).** `U.fronteras_iniciales` es un
**objeto único** —`FronterasIniciales`— con **exactamente tres** claves, nunca una lista de
`SessionFrontier` ni una mezcla lista/objeto:

```
FronterasIniciales := {
  evento_tail:          str | None,               # último `id` FÍSICO de E en el BEGIN; null = log vacío
  sesion_predecesora:   SessionFrontier | None,   # == U.sesion_predecesora_frontier (MISMO objeto, rol
                                                  #    "sesion_predecesora"); null ⇔ sesion_predecesora_id == null
  narrativa_bytes:      int ≥ 0 | None,           # frontera medida de N en el BEGIN; null = UNKNOWN
}
```

Reglas duras:

1. **Una sola forma para JSON**: objeto con esas tres claves. **Prohibido** declararlo
   simultáneamente como `list[SessionFrontier]` y como objeto: `validar_U` rechaza cualquier forma
   que no sea la de arriba (una lista, una cuarta clave, o la clave
   `sesion_predecesora` portando un entero/`id` desnudo ⇒ `INVALID`).
2. **`sesion_predecesora` es el MISMO objeto que `U.sesion_predecesora_frontier`** (no una copia con
   otro `byte_offset`): discrepancia ⇒ `INVALID`. `fronteras_iniciales` **no** es el dueño
   serializado de ninguna frontera; el dueño es el campo propio (NK7.1).
3. **`narrativa_bytes` es la ÚNICA fuente de la frontera de `N`** en toda la unidad (NK7.2,
   NK7.4, NK9.2): ningún consumidor usa una variante `narrativa_bytes_iniciales` ni un campo paralelo.
4. **La clave que `E` mide es `evento_tail`**, y **no** existe una clave `sesion_objetivo` ni
   `eventos_bytes` dentro de `fronteras_iniciales`. La frontera de `E` no se mide en bytes aquí: su
   autoridad es `id` físico de evento (NK7.2).
5. **`N` no medible** (`longitud_fisica` fail-closed) ⇒ `narrativa_bytes: null` ⇒ el BEGIN **no**
   publica una unidad: `ERROR` con cero escrituras (una unidad sin frontera inicial de `N` no puede
   demostrar cobertura contigua, N16).
6. El dueño del objeto es el **BEGIN**; es **inmutable** toda la unidad. Su derivación está en
   NK8.2 paso 6.

**R1-05-K1.3-ter (`clasificacion_storage`: el testigo de storage).** El `TestigoStorage` se captura en
el BEGIN **para TODO tipo de unidad elegible para clean-abort** — set CERRADO `{TOOL,
CONTROL_CIERRE, CONTROL_BOOTSTRAP}` (NK13/NK1.4/NK8.5) — y **no** sólo para `CONTROL_BOOTSTRAP`.
Cuando existe, `U.clasificacion_storage` es un `TestigoStorage` **con el esquema y el algoritmo de
NK8.5**, no un «objeto» de forma libre. Su productor es el BEGIN y su lector es `verificar_testigo`
(NK8.5); **ningún** otro consumidor lo interpreta y **ninguna** otra sección redefine sus campos.
Para tipos **no** abortables (`NORMAL`, `CONTROL_NUEVA`), la ausencia es **legal** según el schema.

**R1-05-K1.4 (cardinalidad y orden de inscripciones).** `operaciones` y `suboperaciones` son listas
**append-only**: cada inscripción **añade** un elemento y nunca reescribe uno anterior salvo para
**cambiar su `estado`**. `op_id`, `operation_seq`, `subop_id`, `subop_seq`, `op_padre`, `nombre`,
`prueba`, `replay_envelope`, `artefactos`, `escena_origen` y `escena_destino_normalizada` son
**inmutables** desde su inscripción. Un `op_id`/`subop_id` duplicado ⇒ `INVALID`.

**R1-05-K1.5 (ordinales: una sola representación, derivada).**

```
al inscribir un elemento del dominio D (D ∈ {operaciones, suboperaciones}):
    seq := len(U.D)                       # próximo ordinal LIBRE = nº de inscripciones actuales
    crear el INTENT del elemento con ese `seq`
    añadir el elemento a U.D              # append — el ordinal queda ocupado
    publicar TODO U en UNA sola escritura atómica durable (+ fsync)
al reintentar un elemento ya inscrito:
    REUTILIZAR su `seq` persistido; nunca asignar otro ordinal
```

| propiedad | regla |
|---|---|
| tipo | `int ≥ 0` |
| base | **`0`**: el primer ordinal de cada dominio es `0` |
| derivación | `próximo ordinal libre := len(lista del dominio)` — **no** un contador persistido, **no** el mayor `APPLIED`, **no** `n-1` |
| unicidad | sin duplicados dentro de su dominio |
| monotonía | estrictamente creciente en el orden de inscripción |
| contigüidad | sin huecos: los ordinales son exactamente `0,1,…,n-1` |
| persistencia | el ordinal se publica **con su elemento**, en la misma escritura atómica, antes del efecto |
| derivado | `subop_id == f"{turno_tx_id}:{subop_seq}"` |
| **no derivado** | **ningún** estado durable se deriva del ordinal libre; en particular la **escena** se deriva de las suboperaciones `APPLIED` (NK9.5) |

**Prohibido:** persistir un contador de ordinales (`operation_next_seq`, `subop_next_seq`); un campo
`*_seq_max` con tres significados; asignar con `seq_max + 1`; publicar el ordinal en escritura
distinta de la del elemento; derivar «último ordinal inscrito» de `max(subop_seq de las APPLIED)`.

**R1-05-K1.6 (grafo de suboperaciones).** Todo `Suboperacion.op_padre` referencia una `Operacion`
**presente** en `U`. La relación es **sólo de pertenencia y orden** y **no** implica herencia de
prueba. Cualquier violación ⇒ `INVALID` ⇒ `RECOVERY_REQUIRED`.

**R1-05-K1.7 (tres claves de preparación con lector).** `commit_event` es el evento que se despacha;
`commit_target_sha256` es la comprobación rápida de que el `TARGET` recomputado es el mismo y detecta
un escritor ajeno entre intento y reintento; `commit_event_orden` fija contra **qué** evidencia se
compuso ese `TARGET`. En `CLASE-B`, el COMMIT **exige** `commit_event_orden == len(suboperaciones) - 1`
si hay suboperaciones, y `== 0` si no las hay (valor neutro). Es un valor **derivado del nº de
inscripciones**, **no** de `max(subop_seq de las APPLIED)`. Incoherencia ⇒ `INVALID`.

**R1-05-K1.8 (`longitud_fisica`: la única primitiva de medida).**

```
longitud_fisica(path) -> int | ERROR
    si not path.exists():
        si artefacto_definido_como_stream_vacio(path):     # SÓLO E y N
            return 0
        return ERROR(fail-closed: ausencia inesperada)
    si not path.is_file(): return ERROR(no es fichero regular)
    return path.stat().st_size
```

| artefacto | ¿ausencia ⇒ 0? | por qué |
|---|---|---|
| `E`, `N` (jsonl append-only) | **sí** | su contrato define «ausencia == stream vacío»; un `.jsonl` de 0 bytes es el estado inicial real |
| `S` (sesión autoritativa) | **no** | la sesión o existe con cabecera, o no se puede declarar ⇒ fail-closed |
| fichero por-id, `M`, entidades | **no** | su ausencia significa otra cosa; se trata por su propio predicado |
| error de `stat` (permisos, E/S, no regular) | **fail-closed** | nunca se sustituye por `0` |

**Prohibido** generalizar «ausente = 0» fuera de las dos filas que lo declaran.

**R1-05-K1.9 (puerta de versión de `M`).** `EstadoPartida` gana un validador que rechaza **cualquier**
`version_schema != 2` con un mensaje que **contiene** «migración», espejo del gate de `Campaña`. **No**
se rechaza sólo `> 2`: un `2` que no sabemos interpretar, un `0` y un negativo denuncian igualmente
una anomalía y abortan (fail-closed). El comportamiento observable exigido: un payload con
`version_schema` incorrecto produce el **mensaje de migración**, compatible o no con otro error
simultáneo.

### NK1.5 — `EfectoPersistido` — la única representación serializada de un efecto durable

```
EfectoPersistido := {
  clase:    "EVENT_BACKED" | "APPEND_BACKED" | "CREATE_BACKED",   # DISCRIMINANTE
  estado:   "INTENT" | "APPLIED" | "NOT_APPLIED" | "UNDECIDABLE",  # enum PRODUCTIVO y CERRADO:
                                                                   # NO existe un estado "APPEND"
  prueba:   PruebaEvento | PruebaAppend | PruebaCreate,            # unión DISCRIMINADA por `clase`,
                                                                   # SIEMPRE presente (nunca se omite)
  replay_envelope: replay_envelope,   # OBLIGATORIO (nunca ausente, nunca null).
                                      # Su `modo_replay` decide si el efecto es re-despachable.
  artefactos: list[str],              # rutas RELATIVAS tocadas (diagnóstico / verificación cruzada)
  escena_origen: str | None,               # sólo `escena.transicionar`
  escena_destino_normalizada: str | None,  # sólo `escena.transicionar` (autoridad del destino, NK9.5)
}
```

| `clase` | prueba **exacta** que le corresponde (y **sólo** ésa) |
|---|---|
| `EVENT_BACKED` | `PruebaEvento` = `{eventos: [envolvente COMPLETA de cada Evento esperado]}` (lista **no vacía**, `id`s únicos: NK1.5-bis) |
| `APPEND_BACKED` | `PruebaAppend` (NK1.6) |
| `CREATE_BACKED` | `PruebaCreate` = `{ruta, id_esperado, contenido_sha256, cabecera_bytes_hex}` |

**Reglas duras.**

1. **`clase` ⇔ tipo de `prueba`.** `EVENT_BACKED` con `PruebaAppend`, `APPEND_BACKED` con
   `PruebaCreate` y `CREATE_BACKED` con `PruebaEvento` son `INVALID`.
2. **Una prueba, no cero y no dos.** `prueba` está **siempre** presente. Dos pruebas para el mismo
   efecto (padre e hijo) ⇒ `INVALID`.
3. **El enum de `estado` es productivo y cerrado.** `APPEND_BACKED` es una **CLASE**, no un estado.
   Una subop `APPEND_BACKED` se inscribe con `estado = "INTENT"` y su prueba **desde el primer
   instante**. Un `estado` fuera del enum —el literal legado `"APPEND"` incluido— ⇒ **`INVALID`
   siempre**. No hay ningún instante serializado en que `prueba` se omita.
4. **`replay_envelope` vive en el mismo sitio que la prueba de su efecto**, exactamente una vez, y
   **nunca** falta: `replay_envelope == null` ⇒ **`INVALID` siempre**. El discriminante de
   replayabilidad es su campo `modo_replay`, **no** la presencia/ausencia del sobre ni la de
   `payload_destino`.
5. **El binding es completo antes de escribir:** `campaña_id == U.campaña_id`, `turno_tx_id`,
   `target_logico`, `target_fisico` canónico **relativo** (sin ruta absoluta ni `..`), `dueño_escritor`
   e identidad.
6. **`CREATE_BACKED` tiene forma REAL, también en suboperación:** la creación de la sesión es efecto
   de operación y una suboperación `CREATE_BACKED` es representable con `PruebaCreate` exactamente
   igual. **Ninguna** clase queda declarada sin representación serializada.

### NK1.5-bis — `PruebaEvento` con VARIOS eventos: una sola clasificación agregada

Esta sección es la **única** definición de la clasificación multi-evento. La **lista** es necesaria
(el árbol real admite transiciones que narran **dos** hechos en **una** transición:
`nucleo/mutaciones.py:145-162` + `herramientas/hp_xp.py`) y el sobre sella **un** `evento_id`. Ambas
cosas conviven bajo estas reglas, sin una segunda semántica:

```
PruebaEvento := {
  eventos: list[envolvente COMPLETA de Evento],   # |eventos| ≥ 1 ; ids ÚNICOS y no vacíos
}
```

**Reglas duras.**

1. **Lista no vacía y sin duplicados.** `eventos == []`, un `id` repetido dentro de la lista, o un
   `id` vacío ⇒ **`INVALID`** (fail-closed: una prueba sin objetos no puede demostrar ausencia).
2. **El sobre sella el PRIMER evento, y la relación es exacta:**

   ```
   replay_envelope.evento_id == prueba.eventos[0].id
   ```

   El replay re-despacha **el lote entero en el orden de la lista** (un solo despacho del conmutador
   con esa lista; NK6.1 paso 2a), y el `evento_id` del sobre identifica al **primero** —el que el
   preflight `contiene_id` consulta y el que el pendiente `P` referencia. **Prohibido** un
   `evento_id` que no sea el de algún elemento de la lista.
3. **El `commit_event` NO está en `prueba.eventos`.** Pertenece a `U` (N8, NK9.3) y no es un efecto
   de operación/suboperación. Un `evento_id` de prueba igual al `id` del commit ⇒ `INVALID`.
4. **Una sola clasificación agregada por efecto.** El efecto tiene **un** `estado` durable
   (`INTENT`/`APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`): **no** existe estado por evento. La agregación
   es total y determinista:

   ```
   clasificar_prueba_evento(prueba, E) -> APPLIED | NOT_APPLIED | UNDECIDABLE | INTEGRITY_ERROR
     para cada ev in prueba.eventos (en el orden de la lista):
         obs := buscar_por_id(c, ev.id)            # SÓLO sobre un log ya validado en ESTRICTO (NK11.4)
         ausente                        -> AUSENTE
         presente y semánticamente igual -> PRESENTE
         presente y semánticamente distinta -> INTEGRITY_ERROR  (fail-stop, no se agrega)
     · todos PRESENTE                  -> APPLIED
     · todos AUSENTE  (log ESTRICTO)   -> NOT_APPLIED
     · presencia PARCIAL (1..n-1)      -> UNDECIDABLE       # fail-closed: por defecto NO se completa
   ```

5. **Presencia parcial: NO hay replay parcial en R1-05 (SK-6, F-10; decisión FINAL).** El caso
   (a)∧(b)∧(c) **no** se resuelve implementándolo: R1-05 **no** re-despacha un subconjunto de un lote.
   El resultado de un subconjunto propio es **`UNDECIDABLE`**, siempre, sin excepción y sin
   delegación al PLAN.

   * **(a) todos** los eventos esperados presentes e iguales ⇒ `APPLIED`.
   * **(b) ninguno** presente, sobre un log `E` **estructuralmente válido** ⇒ `NOT_APPLIED`.
   * **(c) subconjunto propio** (1..n-1) ⇒ **`UNDECIDABLE`** ⇒ `RECOVERY_REQUIRED`, cero escrituras.

   Si en el futuro se quisiera replay individual, la vía — **fuera de R1-05** — es **modelar cada
   evento como un efecto separado** (una prueba por efecto), que es lo que hace total el problema.
   **Prohibido** en R1-05: «si el PLAN demuestra (a)∧(b)∧(c) se añade una rama aquí», «el
   implementador puede elegir», o cualquier frase que convierta (c) en una acción **elegible**.
6. **Igualdad semántica** es la de NK5.1 (los nueve campos, con `timestamp` comparado **sólo** contra
   la representación persistida en `U` y **sólo** después de que el `id` coincida).
7. **Consecuencias de recuperación:** `APPLIED ⇒` no re-ejecutar; `NOT_APPLIED` (todos ausentes) ⇒
   fila `REPLAYABLE` de NK6 (re-adjudicar, replay del lote exacto, re-adjudicar); `UNDECIDABLE` ⇒
   `RECOVERY_REQUIRED`, cero escrituras (NK6, N10). **Ninguna** de las tres se decide por evento.

### NK1.5-bis-2 — Orden TOTAL de efectos: `effect_seq` (SK-2, F-05)

**El problema que esta sección cierra.** `operation_seq` y `subop_seq` son dominios **independientes**,
base `0` cada uno. Ordenar efectos por `(operation_seq | subop_seq)` produce **empate** entre una
operación `seq = 0` y una suboperación legal `seq = 0` que tocan el **mismo** stream ⇒ dos fronteras
distintas según el desempate ⇒ el fold no es total.

**La corrección: un solo ordinal global de enrolamiento.** Todo `EfectoPersistido` inscrito en `U`
queda ordenado por un único entero, sin empates:

```
effect_seq(e) := nº TOTAL de efectos YA inscritos en U (operaciones + suboperaciones)
                 en el instante ANTERIOR a la publicación del efecto `e`
```

| propiedad | regla |
|---|---|
| tipo | `int ≥ 0` |
| base | **`0`**: el primer efecto inscrito de la unidad tiene `effect_seq = 0` |
| derivación | `effect_seq = U.effects_enrolled` **en el instante anterior** a la escritura que inscribe `e`; tras publicarla, `effects_enrolled += 1` |
| unicidad | **sin duplicados** en toda la unidad (operaciones y suboperaciones comparten el dominio) |
| contigüidad | sin huecos: `0, 1, …, effects_enrolled - 1` |
| orden físico | los `effect_seq` quedan en el **orden físico de enrolamiento**, no en el orden del protocolo de la tool |
| persistencia | `effect_seq` se publica **con** su efecto, en la misma escritura atómica |
| **orden TOTAL** | `effect_seq` es el **único** orden que compara dos efectos entre sí |

**Reglas duras.**

1. **Todo fold, cobertura contigua, adjudicación, reconstrucción de contexto y comparación de
   frontera usa `effect_seq`.** Prohibido ordenar efectos entre sí por `operation_seq`, por
   `subop_seq`, por la posición en la lista, por `timestamp` o por la ruta del artefacto.
2. **`operation_seq`/`subop_seq` siguen existiendo** como estructura e identidad de su dominio
   (contiguos desde `0`, `subop_id == f"{turno_tx_id}:{subop_seq}"`), pero **no** se usan para ordenar
   efectos físicos entre sí. Sólo ordenan **dentro** de su dominio (p. ej. cuál es la última subop de
   escena `APPLIED` de la unidad, NK9.5).
3. **Sin empates: `effect_seq` es único y total.** `validar_U` rechaza (`INVALID`) un `U` con
   `effect_seq` duplicado, con huecos, o que no case con `effects_enrolled` (NK12.2 f-bis.3).
4. **El productor lo garantiza; `validar_U` sólo lo comprueba.** Ningún camino de recuperación
   renumera: el ordinal durable se reutiliza tal cual (NK4.2/NK4.3).
5. **Reintento de un efecto ya inscrito ⇒ se REUTILIZA su `effect_seq` persistido**: nunca se asigna
   otro ordinal (misma regla que NK1.5).
6. **`effects_enrolled` no se deriva de otra clave** (`len(operaciones)` no basta: sólo cuenta efectos
   de nivel de operación) y **no se sustituye** por `max(effect_seq de los APPLIED)`.

**Caso testigo (repetición del contraejemplo real).** `U.operaciones = [op_0]` con `efecto != null`
y `U.suboperaciones = [sub_0]` con `efecto APPEND_BACKED` sobre el **mismo** stream objetivo: con el
orden antiguo ambas tienen ordinal `0` (empate). Con `effect_seq` la operación (inscrita primero) vale
`0` y la subop vale `1`: el fold es total y da un valor **único** (NK7.4).

### NK1.5-ter — Binding prueba ↔ sobre ↔ target (N1, N12)

Un efecto está **correctamente probado** sólo si su prueba se refiere **exactamente** al mismo
target físico y al mismo contenido que su `replay_envelope`. Esta cláusula es la **única**
definición de esas igualdades; `validar_U` (NK12.2 f.7) **sólo las comprueba**.

```
binding_prueba_sobre(e) -> OK | INVALID
  # invariantes comunes a TODAS las clases
  B0. replay_envelope.identidad == dueño.id            # N18; ya exigido por f.4-bis
  B1. replay_envelope.clase == e.clase
  B2. replay_envelope.target_fisico == <target canónico REALMENTE descrito por la prueba>
  B3. replay_envelope.dueño_escritor == <DueñoEscritor de la writer family REALMENTE descrita por
      la prueba>  # identidad TIPADA (NK1.7), no `str` libre: debe resolver a exactamente una familia (NK1.7-bis)
  B4. kind / identidad lógica / campaña del `ArtifactRef` de la prueba == los del sobre
```

**`ArtifactRef` — el target físico resuelto por LAYOUT REAL (SK-3, SK-12, D6).** Toda ruta que
aparezca en una prueba o en un sobre es un `ArtifactRef`, no una cadena suelta: nombrar el mismo
efecto por dos layouts distintos (p. ej. `storage/campañas/<c>/sesiones/<sid>.jsonl` frente a
`storage/sesiones/<sid>.jsonl`) es `INVALID`.

```
ArtifactRef := {
  kind:          "eventos" | "sesion" | "narrativa" | "fichero_por_id" | "agregado" | "directorio",
  id_logico:     str,          # el id del sujeto descrito (p. ej. el `sid`, o "eventos")
  ruta_relativa: str,          # ruta canónica RELATIVA a la raíz del storage, según el layout REAL
  campaña_id:    str | None,   # binding de campaña cuando el layout lo sitúa dentro de la campaña;
                               #   None para artefactos GLOBALES por layout (sesiones)
  identidad_efecto: str,       # `op_id` o `subop_id` del dueño (== sobre.identidad)
}
```

**Rutas REALES del producto (verificadas en el árbol; el kernel NO impone un layout que el árbol no
tenga).**

| `kind` | dueño real | ruta canónica relativa REAL | campaña |
|---|---|---|---|
| `eventos` | `RegistroEventosEstado` | `campañas/<c>/eventos.jsonl` | **sí** (`campaña_id == U.campaña_id`) |
| `narrativa` | `GestorMemoriaNarrativa` | `campañas/<c>/narrativa/entradas.jsonl` | **sí** |
| `sesion` | `Sesion` | **`sesiones/<sid>.jsonl`** — directorio **GLOBAL**, hermano de `campañas/` (`nucleo/bucle.py:181-182`: `_dir_sesiones = _raiz_storage(...) / "sesiones"`; `persistencia/sesion.py:222`: `ruta = dir_sesiones / f"{sid}.jsonl"`) | **`None`** (el layout **no** anida la sesión en la campaña) |
| `fichero_por_id` | varios | `campañas/<c>/<dir>/<id>.json` | **sí** |
| `agregado` | varios | `campañas/<c>/entidades/<nombre>.json` | **sí** |

**Reglas duras del `ArtifactRef`.**

1. **La ruta canónica es la del layout REAL.** No se exige `storage/campañas/<U.campaña_id>/…` a un
   artefacto que el árbol guarda fuera de ese directorio. En particular, una sesión **nunca** se
   describe como `campañas/<c>/sesiones/<sid>.jsonl`: la ruta real es `sesiones/<sid>.jsonl` con
   `campaña_id: None` en el `ArtifactRef`.
2. **La pertenencia de una sesión a una campaña se prueba por la RELACIÓN DURABLE, no por el
   directorio.** El vínculo sesión↔campaña **ya existe** en el producto: el `campaña_id` del registro
   de apertura de la propia sesión (`persistencia/sesion.py:50-57` —`_es_nombre_simple_de_campaña`— y
   `:244-274` —`campaña_de_apertura()`—, D-13). Por tanto:

   ```
   sesion_ligada_a(U, sid) -> OK | RECHAZO_IDENTIDAD
     · resolver `sid` a `sesiones/<sid>.jsonl` (ruta GLOBAL, sin campaña)
     · `Sesion(sesiones/<sid>.jsonl).campaña_de_apertura() == U.campaña_id`  -> OK
     · distinto, `None` con frontera > 0 (sesión histórica sin cabecera), o `ErrorSesionInvalida`
       -> RECHAZO_IDENTIDAD  (cero escrituras, cero adjudicación)
   ```

   La comprobación es **previa al efecto** y **previa a la adjudicación**; **nunca** se resuelve por
   `glob` de directorios ni por pertenencia de carpeta.
3. **Sin `Event v2`.** El binding de campaña de un `EVENT_BACKED` sigue siendo el de la regla 5 de
   abajo (sobre + log de `U` + `turno_tx_id`): `Evento` **no** gana `campaña_id`
   (`esquemas/evento.py:29-40`).
4. **Forma y ruta son una sola cosa.** Un `ArtifactRef` cuyo `kind`/`id_logico` no correspondan a la
   `ruta_relativa` (p. ej. `kind == "sesion"` con una ruta bajo `campañas/`) ⇒ `INVALID`.

| clase | `target_fisico` obligatorio (B2) | igualdades extra (B4) |
|---|---|---|
| `APPEND_BACKED` `REPLAYABLE` | `== prueba.artefacto` (= `ArtifactRef.ruta_relativa`) | `replay_envelope.payload_destino == prueba.bytes_canonicos_hex` ∧ `prueba.offset_final_esperado == prueba.offset_inicial + prueba.bytes_len` ∧ `prueba.bytes_len == len(bytes(prueba.bytes_canonicos_hex))` ∧ `prueba.payload_sha256 == sha256(bytes(prueba.bytes_canonicos_hex))` |
| `APPEND_BACKED` `RESIDUO…` (FORMA B) | `== prueba.artefacto` (ruta canónica relativa) | ninguna: la FORMA B **no tiene** bytes ni payload (NK1.6). `payload_destino`/`after_state_esperado`/`evento_id` son `null` |
| `CREATE_BACKED` | `== prueba.ruta` (ruta canónica relativa) | `replay_envelope.payload_destino == prueba.cabecera_bytes_hex`; `prueba.id_esperado == ArtifactRef.id_logico == U.sesion_objetivo_id` y `ArtifactRef.id_logico == stem(prueba.ruta)` (D15) |
| `EVENT_BACKED` | **puede ser `null`** (los eventos se apuntan por `id`, no por ruta) | `replay_envelope.evento_id == prueba.eventos[0].id` (NK1.5-bis regla 2) |

**Reglas duras.**

1. **Un desajuste de binding es `INVALID`** (corrupción), **nunca** un motivo para re-adjudicar contra
   otro target: la adjudicación **lee** `prueba.artefacto`/`prueba.ruta` y el replay **escribe**
   `replay_envelope.target_fisico`, y si no son la misma ruta el efecto no puede clasificarse
   (N1/N12).
2. **Un solo autor para cada magnitud.** `offset_final_esperado`, `bytes_len`, `payload_sha256` y
   `bytes_canonicos_hex` **no** son magnitudes independientes: se derivan unas de otras (NK1.6,
   «igualdades por construcción») y `validar_U` comprueba la derivación. **Prohibido** persistir dos
   descripciones del mismo payload capaces de divergir.
3. **La campaña del target es la de la unidad, según el layout REAL.** Para los artefactos
   **intra-campaña** (`eventos`, `narrativa`, `fichero_por_id`, `agregado`), la ruta canónica relativa
   es **relativa a `campañas/<U.campaña_id>/`** (NK11.6): un `target_fisico`/`artefacto`/`ruta` que
   resuelva **fuera** de `campañas/<U.campaña_id>/` ⇒ `INVALID` / `RECHAZO_IDENTIDAD`. Para un
   artefacto **global por layout** (`sesion`, `sesiones/<sid>.jsonl`) **no rige la contención de
   directorio**: la pertenencia se demuestra por `sesion_ligada_a(U, sid)` (regla 2 de arriba) ⇒
   `campaña_de_apertura() == U.campaña_id`. Una sesión de **otra** campaña ⇒ `INVALID` /
   `RECHAZO_IDENTIDAD`; una sesión **sin** vínculo demostrable (`None` con frontera > 0) ⇒
   `INVALID`; únicamente una sesión **recién creada por la propia unidad** puede estar aún sin
   comprobar mientras su `CREATE_BACKED` no esté `APPLIED` (su cabecera se escribe y se `fsync`ea en
   el mismo acto, NK8.4).
4. **El binding se comprueba ANTES de adjudicar y antes de cualquier replay** (NK11.2 paso 2 y
   NK12.2 f.7): un `U` con binding roto nunca llega a la tabla de NK6.
5. **Binding de eventos a campaña sin cambiar `Evento`** (SK-12): `Evento` **no** gana
   `campaña_id` (verificado: `esquemas/evento.py:29-40`). La pertenencia de un `PruebaEvento` a `U`
   se demuestra por: (a) `replay_envelope.campaña_id == U.campaña_id`; (b) el **log** contra el que
   se busca es `storage/campañas/<U.campaña_id>/eventos.jsonl` —un log por campaña— resuelto desde
   `U.campaña_id`, nunca desde una ruta del llamador; (c) `turno_tx_id`/`identidad` del sobre unen el
   efecto a la unidad. Un `replay_envelope.campaña_id != U.campaña_id` ⇒ `INVALID` y la búsqueda se
   bloquea **antes** de tocar `E`: **la misma prueba de evento no es reutilizable contra otra
   campaña** porque su sobre nombra otra campaña y porque el log buscado es el de `U`.

### NK1.5-quater — La prueba describe EXACTAMENTE el efecto del sobre

`after_state_esperado` es el oráculo de **estado** del sobre; `prueba` es el oráculo de **existencia**.
Ambos describen el **mismo** efecto, así que deben concordar:

1. Si `after_state_esperado` **nombra una ruta** (clave `ruta`/`artefacto`/`target_fisico`), ésa
   **es** la ruta de la prueba (`PruebaCreate.ruta`, `PruebaAppend*.artefacto`) ⇒ desajuste ⇒
   `INVALID`.
2. Si `after_state_esperado` **declara longitudes o hashes** de contenido
   (`contenido_sha256`/`cabecera_bytes_hex`/`bytes_len`/`payload_sha256`), deben ser los mismos
   valores que la prueba ⇒ desajuste ⇒ `INVALID`.
3. Si `after_state_esperado` es un estado de **dominio** (ficha/entidad, `EVENT_BACKED`), no hay
   ruta que comparar: se le aplica el punto 1-bis de f.3-bis de NK12.2 (no puede describir artefactos
   de OTRA ruta bajo `storage/campañas/<U.campaña_id>/`) ⇒ desajuste ⇒ `INVALID`.

### NK1.6 — `PruebaAppend`: dos variantes coherentes (SG-2)

`PruebaAppend` **no** es una sola forma: el residuo de R1-05-104 (NK1.11) es **incompatible** con la
forma replayable. Se representan **dos variantes**, discriminadas por `replay_envelope.modo_replay`,
sin permitir combinaciones contradictorias.

**FORMA A — `PruebaAppendReplayable`** (`modo_replay == "REPLAYABLE"`). Requiere **exactamente** los
campos necesarios para **probar** y **repetir**:

```
PruebaAppendReplayable := {
  artefacto:                str,   # ruta canónica relativa ("sesiones/<sid>.jsonl" | "…/narrativa/entradas.jsonl")
  offset_inicial:           int,   # frontera medida ANTES del efecto
  bytes_len:                int,   # == len(bytes_canonicos)
  payload_sha256:           str,   # == sha256(bytes_canonicos)
  offset_final_esperado:    int,   # == offset_inicial + bytes_len
  bytes_canonicos_hex:      str,   # los BYTES EXACTOS a escribir  <-- LA PRUEBA DE REPLAY
}
```

**FORMA B — `PruebaAppendResiduo104`** (`modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"`).
**Sólo** para `clase == APPEND_BACKED`. Conserva **toda** la evidencia durable que **puede** conocerse
y **no** pretende tener los bytes ni el payload que R1-05-104 declara imposibles de sellar:

```
PruebaAppendResiduo104 := {
  artefacto:       str,   # ruta canónica relativa
  offset_inicial:  int,   # frontera medida antes del efecto
  # AUSENTES por diseño: bytes_len, payload_sha256, offset_final_esperado, bytes_canonicos_hex
}
```

**Reglas duras (SG-2).**

1. **El discriminante es `replay_envelope.modo_replay`**, no la forma de la prueba por sí sola.
2. **FORMA A ⇔ `REPLAYABLE`.** Un sobre `REPLAYABLE` al que le falta **cualquier** campo obligatorio
   de su clase ⇒ **`INVALID`** (fail-closed), **nunca** degradado a residuo.
3. **FORMA B ⇔ `RESIDUO_NO_REPLAYABLE_R1_05_104`** ∧ `clase == "APPEND_BACKED"` ∧ binding completo
   ∧ `evento_id == payload_destino == after_state_esperado == null`. Un residuo con
   `bytes_canonicos_hex` presente ⇒ **`INVALID`** (se contradice: si se pudo sellar, no es residuo).
4. **`EVENT_BACKED`/`CREATE_BACKED` con `modo_replay == RESIDUO…`** ⇒ **`INVALID`**.
5. **Una forma DISTINTA de las dos** (campos parciales, mezcla, unión incoherente) ⇒ **`INVALID`**
   (corrupción), **nunca** residuo y **nunca** clean-abort.
6. **La FORMA B es parseable y validable como forma deliberada**, no como error de parseo: un `U` que
   la contiene **valida** (es `VÁLIDO`), y su resolución es la de NK6.3.
7. **No se amplía R1-05-104:** la FORMA B es legal **únicamente** bajo sus condiciones.

**Igualdades por construcción (FORMA A):** `payload_sha256 := sha256(bytes_canonicos)`,
`bytes_len := len(bytes_canonicos)`, `offset_final_esperado := offset_inicial + bytes_len`. Físico
**UTF-8**; offsets en **bytes**.

**Renderizador canónico (un renderer por stream, puro, y el mismo para probar y para escribir).** No
existe una receta global de serialización: los escritores reales **difieren** y la prueba tiene que
ser **byte-idéntica** a lo que el dueño escribe.

| stream | dueño real | forma real (medida en el árbol) |
|---|---|---|
| `S` | `Sesion` | `json.dumps(registro, ensure_ascii=False) + "\n"` — **espaciado** por defecto |
| `N` | `GestorMemoriaNarrativa` | `entrada.model_dump_json() + "\n"` — **compacto** |

Todo dato no determinista (`timestamp` del registro de sesión, `id`/`timestamp` de la entrada
narrativa) se sella **aquí** y se reutiliza tal cual: **prohibido** regenerarlo al replay. El replay
**escribe los bytes persistidos**, no vuelve a llamar al constructor.

### NK1.7 — `replay_envelope` — sobre autocontenido y serializado

```
replay_envelope := {
  modo_replay:  "REPLAYABLE" | "RESIDUO_NO_REPLAYABLE_R1_05_104",   # DISCRIMINANTE
  dueño_escritor: DueñoEscritor,  # IDENTIDAD de writer family (unión discriminada tipada, NO `str`)
  effect_kind:  "operacion" | "transicion_de_dominio" | "transicion_de_escena",
  transition_kind: str,         # el nombre del hecho (p. ej. "escena.transicionar")
  clase:        "EVENT_BACKED" | "APPEND_BACKED" | "CREATE_BACKED",
  campaña_id:   str,            # == U.campaña_id
  turno_tx_id:  str,            # == U.turno_tx_id
  identidad:    str,            # op_id o subop_id (el dueño)
  target_logico: str,           # "pj:thalindra", "escena:B", "campaña:A"
  target_fisico: str | null,    # ArtifactRef.ruta_relativa según el LAYOUT REAL (NK1.5-ter), o null
  argumentos_normalizados: object,   # determinista, no el texto crudo del LLM
  evento_id:    str | null,     # id preasignado del Evento esperado (EVENT_BACKED)
  payload_destino: bytes_hex | null, # SUFICIENTE para reconstruir el contenido escrito
  after_state_esperado: ExpectedAfterState | null,  # ESTADO tipado, no `object` libre. Oráculo.
}
```

**`DueñoEscritor` — identidad de escritor TIPADA (no `str` libre, G-10).** `dueño_escritor` es una
referencia **tipada y versionada** a una *writer family* del árbol real (NK1.7-bis), no una cadena
libre. Un `dueño_escritor` que no resuelva a **exactamente una** familia conocida ⇒ `INVALID`; un
replay que no pueda resolverlo ⇒ `INVALID`, nunca un escritor adivinado.

```
DueñoEscritor := {
  writer_family: str,   # identificador de la familia (tabla NK1.7-bis) — vocabulario CERRADO
  schema_version: int,  # versión del contrato de escritura de esa familia
}
```

**`ExpectedAfterState` — unión DISCRIMINADA y versionada (G-10).** `after_state_esperado` **NO** es
`object` genérico cuya interpretación dependa del PLAN: es una unión discriminada, con **una variante
concreta por familia de writer que el árbol REAL de R1-05 necesita** (NK1.7-bis). Cada variante tiene:
`discriminator`, `schema_version`, `writer_family`, `valor_esperado_canónico`, `owner identity`,
`target binding` y su `validator/adjudicator`. **Prohibido** un `dict` genérico; **prohibido** un
`dueño_escritor: str` libre. Una combinación que no case con **ninguna** variante ⇒ `INVALID`
(no interpretable), **nunca** una interpretación ad hoc.

### NK1.7-bis — Familias reales de writer y sus `ExpectedAfterState`

Esta sección enumera, **por inspección del árbol real**, las writer families que un efecto R1-05 puede
producir, y la variante de `ExpectedAfterState` de cada una. **No** se inventan variantes que no
existan. Cada variante lleva un `discriminator` estable.

| writer family (`DueñoEscritor.writer_family`) | artefacto/stream | `discriminator` de `ExpectedAfterState` | `ExpectedAfterState` = valor canónico esperado | `validator/adjudicator` |
|---|---|---|---|---|
| `Sesion` (append de `user`/`assistant`/`tool_call`/`tool_result`) | `S` (`sesiones/<sid>.jsonl`) | `SESSION_PREFIX` | el **prefijo confirmado** esperado del stream tras el append: `{byte_offset, prefix_sha256}` (NK1.3) | `atribuir_tail` + comparación de `prefix_sha256` (NK11.4-bis) |
| `GestorMemoriaNarrativa.registrar_entrada` (append de `entrada.jsonl`) | `N` (`campañas/<c>/narrativa/entradas.jsonl`) | `NARRATIVA_PREFIX` | el prefijo confirmado esperado de `N`: `{byte_offset, prefix_sha256}` (NK1.3) | `atribuir_tail` + `prefix_sha256` |
| `GestorTransiciones` (dominio, estado por id) | `fichero_por_id` (`fichas/<id>.json`, `combates/<id>.json`, `entidades/<n>.json`, `aventuras/…`) | `DOMAIN_TRANSITION_STATE` | el `EstadoPartida`/modelo de dominio **canónico completo** que el conmutador escribe (mismo serializador que la huella del pendiente, `model_dump_json(indent=2)`) | round-trip del modelo (`GestorEstado`) + `sha256` |
| commit (`turno.confirmar`) | `M` (`estado_partida.json`) | `ESTADO_PARTIDA_V2` | el `EstadoPartida` v2 **canónico completo** (los campos reales de `esquemas/estado.py`) | igualdad de campos + `commit_target_sha256` (NK9.4) |
| `RegistroEventosEstado` (eventos) | `E` (`campañas/<c>/eventos.jsonl`) | `EVENT_SET` | la **lista de envolventes COMPLETAS** de `Evento` esperadas (NK1.5-bis) | `clasificar_prueba_evento` (NK1.5-bis) |
| `crear_sesion_estricta` (creación) | `S` (creación) | `CREATED_ARTIFACT` | `{ruta, id_esperado, contenido_sha256, cabecera_bytes_hex}` (== `PruebaCreate`) | clasificador `CREATE` (NK5.1/NK11.4-ter) |

**Reglas duras.**

1. **Una variante por familia REAL.** El conjunto de variantes **es** el de la tabla. **No** se añaden
   variantes hipotéticas (`REWRITE_BACKED`, estados abstractos, etc.).
2. **`discriminator` obligatorio y cerrado.** Una variante con `discriminator` fuera del vocabulario ⇒
   `INVALID`. Dos variantes para el mismo `discriminator` ⇒ `INVALID`.
3. **`writer_family` ↔ `discriminator` coherentes.** Un `ExpectedAfterState` cuyo `writer_family` no
   corresponda a su `discriminator` (p. ej. `SESSION_PREFIX` con `writer_family != Sesion`) ⇒
   `INVALID`.
4. **Ninguna combinación no interpretable.** Una forma que no case con una variante ⇒ `INVALID`, nunca
   una interpretación dependiente del PLAN.
5. **STOP si un writer real no mapea.** Si en la implementación aparece un writer APPEND/dominio real
   **no** listado aquí, el kernel ordena **STOP** y reportarlo (no inventar una variante ambigua).

**Las DOS formas, sin una tercera.**

| `modo_replay` | qué es | qué exige | recovery |
|---|---|---|---|
| `REPLAYABLE` | el efecto es re-despachable | el sobre con los campos obligatorios de **su** clase (tabla de abajo) | re-adjudicar; si `NOT_APPLIED` ⇒ **replay exacto** |
| `RESIDUO_NO_REPLAYABLE_R1_05_104` | el residuo **deliberado** de R1-05-104 | `clase == "APPEND_BACKED"`; `dueño_escritor`/`target_fisico`/binding **completos**; `evento_id == payload_destino == after_state_esperado == null` | **nunca** replay; NK6 decide aborto de unidad o `RECOVERY_REQUIRED` |

**Contenido obligatorio POR CLASE** (un sobre `REPLAYABLE` sin los campos de **su** clase es
`INVALID`; no se le exigen los de otra clase; la fila `RESIDUO` es **exclusiva** de la FORMA B):

| `clase` / modo | campos obligatorios |
|---|---|
| `EVENT_BACKED` / `REPLAYABLE` | `evento_id ≠ null`, `dueño_escritor`, `target_logico`, `argumentos_normalizados`, `after_state_esperado` |
| `APPEND_BACKED` / `REPLAYABLE` | `target_fisico ≠ null` (canónico), `payload_destino` = los bytes exactos, `dueño_escritor` (renderer del stream), `after_state_esperado` |
| `CREATE_BACKED` / `REPLAYABLE` | `target_fisico ≠ null` (ruta canónica a crear), `payload_destino` = los bytes de la cabecera, `after_state_esperado` |
| `APPEND_BACKED` / `RESIDUO_NO_REPLAYABLE_R1_05_104` | `dueño_escritor`, `campaña_id`, `turno_tx_id`, `identidad`, `target_logico`, `target_fisico ≠ null` (canónico) — binding **completo** — y `evento_id == null` ∧ `payload_destino == null` ∧ `after_state_esperado == null` |

**Ninguna otra combinación es legal.** En particular: `EVENT_BACKED`/`CREATE_BACKED` con
`modo_replay == RESIDUO…` ⇒ `INVALID`; un `REPLAYABLE` al que le falta cualquier campo obligatorio de
su clase ⇒ `INVALID` (nunca degradado a residuo); un residuo con `payload_destino`/
`after_state_esperado` presentes ⇒ `INVALID`.

**Reglas duras.**

1. **`dueño_escritor` es obligatorio y se serializa.** Un replay que no pueda resolver el dueño ⇒
   `INVALID`, nunca un escritor adivinado.
2. **`after_state_esperado` no puede ser sólo una huella si el replay necesita reconstruir
   contenido.** O se persiste el **payload suficiente** antes del efecto, o las **entradas** que lo
   producen de forma unívoca por un renderer puro. Un `sha256` suelto sirve **sólo** como oráculo.
3. **El sobre no depende de RAM perdida.** Todo lo que el replay necesita sale del registro durable.
4. **El sobre vive dentro de `U`**, en el campo `replay_envelope` del modelo dueño del efecto: no hay
   segundo diario y no se duplica en padre e hijo.
5. **Un efecto ⇒ un dueño ⇒ una prueba.** El sobre vive en `Suboperacion.replay_envelope` si el
   efecto pertenece a una suboperación, y en `Operacion.replay_envelope` si el efecto es directamente
   de nivel de operación. Nunca en los dos.

### NK1.8 — `Operacion` — contenedora pura o dueña de UN efecto

| campo | tipo | req | significado |
|---|---|---|---|
| `op_id` | `str` (uuid4 hex) | sí | identidad de la operación, generada **antes** de su efecto |
| `operation_seq` | `int` | sí | ordinal contiguo desde `0` (NK1.5), persistido antes del efecto |
| `nombre` | `str` | sí | `nombre_api` de la tool, o `escena.transicionar`, `cierre_sesion`, `resumen`, `sesion.crear` |
| `efecto` | `EfectoPersistido \| None` | **sí** (nullable) | `None` ⇔ **contenedora pura**; presente ⇔ dueña de **exactamente un** efecto |

| forma | cuándo | qué porta | qué **no** existe en ella |
|---|---|---|---|
| **contenedora pura** (`efecto: null`) | todos los efectos de la operación viven en sus suboperaciones | `op_id`, `operation_seq`, `nombre`, `efecto: null` y sus suboperaciones vía `op_padre` | `clase`, `estado`, `prueba`, `replay_envelope`, artefactos de efecto. Una prueba inventada aquí ⇒ `INVALID` |
| **dueña de un efecto** (`efecto: <EfectoPersistido>`) | el efecto es de **nivel de operación** (append del `user`/`assistant` de `S`, entrada narrativa de `cierre_sesion`/`resumen`, creación de la sesión) | su `efecto` completo | prueba/estado/clase **fuera** de `efecto` |

**Regla única:** **un efecto → un `EfectoPersistido` → un dueño → una prueba**. Si todos los efectos
concretos viven en suboperaciones, la `Operacion` es contenedora pura y **no** porta prueba, `clase`
ni `estado`. Si tiene **además** un efecto propio, se modela **explícitamente** en `Operacion.efecto`
y **no** en una suboperación ficticia.

**Prohibido:** interpretar `op_padre` como «el padre hereda/valida las pruebas de sus hijas»;
escribir una prueba en el padre **y** en la hija para el mismo efecto; crear una `Suboperacion` sólo
para rellenar un campo de prueba que es de la operación; exigir `clase`/`estado`/`prueba` a una
operación contenedora.

### NK1.9 — `Suboperacion`

| campo | tipo | req | significado |
|---|---|---|---|
| `subop_id` | `str` | sí | `f"{turno_tx_id}:{subop_seq}"`; único en `U` |
| `subop_seq` | `int` | sí | ordinal contiguo desde `0` (NK1.5); es el orden del protocolo |
| `op_padre` | `str` | sí | `op_id` que la contiene. Relación **sólo** de pertenencia y orden |
| `nombre` | `str` | sí | `hp_xp.aplicar_daño`, `escena.transicionar`, … |
| `efecto` | `EfectoPersistido` | **sí** (siempre, y **completo** desde su inscripción) | el efecto concreto que esta suboperación representa, con su `clase`/`estado`/`prueba`/sobre **dentro** |

**Regla única de suboperación.** Una `Suboperacion` representa **UN** efecto concreto, y ese efecto
es **exactamente una** de las **tres** clases: `EVENT_BACKED` (una transición del conmutador),
`APPEND_BACKED` (un apéndice con destino estructurado y ordinal durable dentro de una operación, p.
ej. la escena) o `CREATE_BACKED` (la creación de un artefacto nuevo con `PruebaCreate`). **No hay una
cuarta clase**, y ninguna de las tres está excluida. **La legalidad de una `Suboperacion` la decide
`Suboperacion.efecto`** —su `clase`, su `prueba` y su `replay_envelope`—, **nunca** la clase del
efecto de su padre: un padre contenedor puro (`efecto: null`) es **plenamente legal** y **no**
condiciona a sus hijas.

**Caso escena.** `escena.transicionar` **no** emite ningún evento: su efecto real es **un apéndice a
`N`**. Se inscribe como suboperación `APPEND_BACKED` con su `PruebaAppend` (renderer del dueño real
de `N`) sellada **antes** del efecto, con `escena_destino_normalizada` estructurada persistida antes
del efecto, con su ordinal durable, y con `APPLIED` derivable de **su** ventana de bytes en `N`
(nunca de un evento inexistente).

**R1-05-K1.10 (destino estructurado de la escena).** El destino normalizado de
`escena.transicionar` se fija como contrato **versionado de R1-05** (el esquema `EntradaNarrativa`
**no** cambia):

```
EntradaNarrativa.tipo == "transicion_escena"
  ⇒ tags[0] == "transicion"                  # marcador de familia, ya existente
  ⇒ tags[1] == escena_destino_normalizada    # POSICIÓN FIJA = autoridad estructurada
```

`escena_destino_normalizada` debe validar contra el mismo normalizador que lo produjo
(`normalizar_destino`) y ser no vacío. El `titulo` y el contenido siguen siendo prosa (no se parsean
jamás); `tags[2]`/`tags[3]` siguen siendo `enfoque`/`personaje_id`. Una entrada `transicion_escena`
sin `tags[1]`, con `tags[1]` vacío, o con un `tags[1]` que no es un destino normalizado ⇒ **frontera
de `N` inválida** ⇒ `RECOVERY_REQUIRED`.

### NK1.11 — Residuo R1-05-104: representación durable y criterio COMPLETO (inline)

**R1-05-K1.11.** El kernel **no** delega al PLAN la decisión de qué es el residuo. Un efecto puede
usar el modo `RESIDUO_NO_REPLAYABLE_R1_05_104` **sólo si TODAS estas condiciones son verdaderas**:

1. `effect class == APPEND_BACKED`;
2. el **target físico**, el **owner**, el **campaign binding** y el **offset inicial** pueden sellarse
   **antes** del efecto;
3. los **bytes exactos** del append **NO** pueden sellarse antes del primer efecto físico;
4. la imposibilidad se debe **exclusivamente** a que el *writer* existente genera **internamente al
   escribir** un valor **no determinista load-bearing** (p. ej. un `timestamp` o un `id` equivalente)
   que su **contrato actual no permite suministrar de antemano**;
5. **no existe una ruta R1-05 ya disponible** que permita pregenerar/injectar ese valor y construir
   los **bytes exactos** (p. ej. un adapter interno que construya el registro con el valor explícito);
6. el *producer* concreto está incluido en la **ALLOWLIST NORMATIVA** `RESIDUE104_ALLOWED_WRITERS`
   (NK1.11-bis).

Si **las seis magnitudes** de NK1.6 pueden sellarse antes del primer efecto (target exacto, bytes,
offsets, hash, dueño y binding, payload de replay) ⇒ el efecto **es** `REPLAYABLE` y declararlo
residuo es `INVALID`. **Prohibido** usar el residuo como opción de implementación.

El residuo conlleva:

- `replay_envelope.modo_replay = "RESIDUO_NO_REPLAYABLE_R1_05_104"`;
- `clase == "APPEND_BACKED"`;
- **binding completo** (`dueño_escritor` (tipado), `campaña_id`, `turno_tx_id`, `identidad`,
  `target_logico`, `target_fisico` canónico);
- `prueba = PruebaAppendResiduo104` (NK1.6 FORMA B: `artefacto`, `offset_inicial`);
- `evento_id == payload_destino == after_state_esperado == null`;
- `estado = "INTENT"` al inscribir.

**Productor del residuo (obligatorio, antes de todo efecto físico):** el residuo se **declara al
inscribir** el efecto, en el mismo acto durable que lo publica en `U` (NK4.2/NK4.3), **antes** de
cualquier efecto físico. **Prohibido** inferirlo retrospectivamente tras un crash o derivarlo de la
ausencia del sobre.

**STOP si el residuo no es expresable.** Si el residuo **no** puede expresarse con este criterio +
allowlist, el kernel ordena **STOP** (no una semántica ambigua).

### NK1.11-bis — `RESIDUE104_ALLOWED_WRITERS`: la allowlist NORMATIVA

El kernel **pobla explícitamente** la allowlist; **no** la decide el PLAN. La inspección del árbol real
de R1-05 da:

```
RESIDUE104_ALLOWED_WRITERS = ∅        # VACÍO
```

**Por qué vacío (inspección del árbol real).** Los producers APPEND del árbol son:

| producer APPEND | valor no determinista load-bearing | ¿injectable con la ruta R1-05 ya disponible? | veredicto |
|---|---|---|---|
| `Sesion._append` (`registrar_usuario`/`registrar_asistente`/`registrar_tool_call`/`registrar_tool_result`) | `timestamp` generado por `_ahora()` vía `registro.setdefault("timestamp", …)` | **Sí**: `setdefault` **respeta** un `timestamp` explícito si el registro se construye con él; un adapter interno R1-05 que construya el registro (y su `timestamp`) y llame a `_append` sella bytes exactos | **REPLAYABLE** (no residuo) |
| `GestorMemoriaNarrativa.registrar_entrada` (de `narrativa.registrar`, `escena.transicionar`, `consecuencia.resolver_caida`, cierre, resumen) | `id`/`timestamp` de `EntradaNarrativa` (default_factory `uuid4`/`_ahora_utc`) | **Sí**: `EntradaNarrativa` (y `crear_entrada`) aceptan `id` y `timestamp` explícitos; el renderer es `entrada.model_dump_json() + "\n"`, determinista dados esos valores | **REPLAYABLE** (no residuo) |

Ninguna familia APPEND real del árbol satisface la condición 5 (todas admiten inyectar el valor no
determinista con una ruta R1-05 disponible) ⇒ `RESIDUE104_ALLOWED_WRITERS = ∅`.

**Consecuencia (semántica reservada, INALCANZABLE hoy).** La semántica de `RESIDUO_NO_REPLAYABLE_R1_05_104`
se **mantiene** (no se elimina), pero queda **reservada e inalcanzable** para los producers actuales:
ninún APPEND del árbol puede declararse residuo mientras la condición 5 siga siendo falsa. **No** se
elimina R1-05-104.

**Reglas duras.**

1. **Sólo entra quien está en la allowlist.** Un writer **fuera** de `RESIDUE104_ALLOWED_WRITERS` que no
   pueda sellar bytes **no** se despacha: es **error de configuración/spec** (no una salida por residuo).
2. **La allowlist es del kernel, no del PLAN.** El PLAN **no** decide quién entra.
3. **Si se añade en el futuro un writer APPEND cuyo valor no determinista no sea inyectable**, el kernel
   (no el PLAN) debe **enmendarse** para incluirlo explícitamente en la allowlist. Hoy: `∅`.

**Techo y reglas estrechas (inalteradas).** El residuo **sólo** es legal bajo las seis condiciones.
**NO** se generaliza a `EVENT_BACKED`/`CREATE_BACKED`, `APPEND_BACKED` arbitrario sin sobre, prueba
incompleta, binding incompleto, o un producer que omitió construir el sobre. Un efecto que **debía** ser
replayable pero perdió su sobre ⇒ `INVALID` (corrupción), **nunca** clean-abort.

**Reglas duras del residuo (SK-4, F-11).**

1. **La decisión es OBJETIVA, no del PLAN.** El PLAN **no** decide replayable frente a residuo: la
   capacidad del implementador **no** entra en el criterio. Con las seis magnitudes sellables ⇒
   `REPLAYABLE`, y la FORMA B es `INVALID` (no una salida alternativa).
2. **`RESIDUO_NO_REPLAYABLE_R1_05_104` NO es una opción de implementación.** Es la consecuencia
   declarada de una imposibilidad **demostrada** de sellar, dentro de las condiciones de R1-05-104.
3. **`EVENT_BACKED` y `CREATE_BACKED` NO pueden usar el residuo** en ninguna rama (sus testigos son
   reproducibles por construcción).

**Techo y reglas estrechas.** El residuo es legal **únicamente** cuando se cumplen **todas** las
condiciones anteriores. **NO** se generaliza a `EVENT_BACKED`/`CREATE_BACKED` sin sobre,
`APPEND_BACKED` arbitrario sin sobre, prueba incompleta, binding incompleto o productor que olvidó
construir el sobre. Un efecto que **debía** ser replayable pero perdió su sobre ⇒ `INVALID`
(corrupción), **nunca** clean-abort. Su resolución es la de NK6.3; **no** existe «commit parcial».

**Desenlace del residuo (SK-4, F-11; sin delegación).** Con `size := longitud_fisica(artefacto)`
medido en el disco actual (clasificador propio, NK5.1):

| medida | clasificación | acción (NK6/NK13) |
|---|---|---|
| `size == offset_inicial` (sin crecimiento **ni** mutación) | `NOT_APPLIED` | aborto limpio de la **unidad** si el predicado completo de NK13 se cumple; si no, `RECOVERY_REQUIRED` |
| `size > offset_inicial` (crecimiento) | `UNDECIDABLE` | `RECOVERY_REQUIRED`, cero escrituras; **nunca** aborto limpio |
| `size < offset_inicial` (truncación) | `UNDECIDABLE` | fallo de integridad del contrato ⇒ `RECOVERY_REQUIRED`, cero escrituras |
| error de medida (permisos, E/S, no regular) | `UNDECIDABLE` | `RECOVERY_REQUIRED`, cero escrituras (fail-closed) |

**Nunca `APPLIED`** sin evidencia exacta (el residuo no tiene bytes ni hash que la produzcan) y
**nunca replay** (N17/NK6.3). **Sin delegación al PLAN en ninguna fila.**

### NK1.10 — Identidad: `turno` vs `turno_tx_id`

- `M.turno` = **contador de turnos conversacionales confirmados**. Sólo avanza en el COMMIT de una
  unidad `NORMAL`.
- `U.turno_tx_id` = **identidad de transacción** de la unidad. Se genera para **toda** unidad, mueva o
  no el contador.

**Prohibido** derivar la identidad del commit del contador.

```
evento_commit_id := uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:commit").hex
```

`NAMESPACE_R1_05` es una constante **en código**, no derivada del repo, la campaña ni el reloj. **Su
valor es un literal publicado por este kernel** (no un UUID aleatorio de runtime, no un
`uuid4()`, no un valor derivado de la máquina):

```
NAMESPACE_R1_05 := uuid5(uuid.NAMESPACE_URL, "dm-agent/namespace/r1-05")
                 = 7db4c14c-46af-5b81-a577-b220010a624c
                 # hex sin guiones: 7db4c14c46af5b81a577b220010a624c
```

La fórmula se da **una vez** para que el literal sea auditable; desde este kernel **el literal es la
autoridad** y la fórmula es su justificación. **Prohibido**: un namespace calculado en runtime a
partir de datos variables, un namespace distinto por módulo, y usar `uuid4()` en cualquier `id`
determinista del protocolo. **Todos** los `id` deterministas de R1-05 usan **este** namespace; hoy
hay exactamente **dos** (y su tabla es la de abajo más el manifest):

| `id` | fórmula |
|---|---|
| evento de commit | `uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:commit").hex` |
| manifest de bootstrap | `uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:manifest").hex` |

**Tipos del `commit_event.tipo` por clase de unidad** (tabla autoritativa única):
| clase de unidad | `commit_event.tipo` |
|---|---|
| `NORMAL` | `turno_confirmado` |
| `TOOL` | `turno_confirmado` |
| `CONTROL_NUEVA` | `sesion_activada` |
| `CONTROL_CIERRE` | `turno_confirmado` |
| `CONTROL_BOOTSTRAP` | `estado_inicializado` |

**Un tipo de commit por clase, sin excepciones.** La reconciliación es un **procedimiento de
recuperación** que devuelve la unidad a su ciclo normal (NK10), **no** un hecho del mundo y **no** una
sexta clase: su commit es el de **su** clase, con el **mismo** `id` derivado del `turno_tx_id`.

**Contenido canónico OBLIGATORIO del `commit_event` (SK-15, F-07/F-08/F-09).** El evento de commit
no es un `Evento` cualquiera: es una representación **única y exacta**, con todos los campos
portantes **sellados una sola vez** y **nunca** regenerados en un reintento:

| campo | valor exacto exigido |
|---|---|
| `id` | `uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:commit").hex` — **fórmula obligatoria** (UUID5), nunca `uuid4()` |
| `tipo` | el de la tabla de arriba según `U.tipo_unidad` (`turno_confirmado` / `sesion_activada` / `estado_inicializado`) |
| `tool` | **`"turno.confirmar"`** exactamente |
| `timestamp` | sellado **una vez** en `PREPARE` y persistido en `U.commit_event`; el reintento lo **lee**, no lo reconstruye |
| `datos` | el **`TARGET` canónico completo** (`EstadoPartida` v2) más las fronteras portantes y `turno_tx_id`/`campaña_id`, tal como los fija NK9.5/NK9.3 |
| `actor`, `objetivo`, `motivo` | según su clase (p. ej. `actor = "coordinador"`); ausentes sólo si su clase no los usa |
| `version_schema` | `1` (el del esquema `Evento`; **no** se añade `campaña_id` a `Evento`) |

`validar_U` **y** el preflight **comprueban** estos campos portantes (no los reparan): un `id` que no
sea UUID5 derivado, un `tipo` fuera de la tabla, un `tool` distinto de `turno.confirmar`, o un `datos`
que no corresponda al `TARGET` recomputado ⇒ `INVALID` (NK12.2 g-bis). Recomputar el `timestamp` o el
`id` en un reintento es un **defecto**: rompería la igualdad byte a byte con el evento persistido.

**Ningún orden del protocolo se deriva de `timestamp`, `st_mtime` ni del orden de directorio.** Toda
decisión de orden usa `effect_seq` (NK1.5-bis-2); los ordinales de dominio `operation_seq`/`subop_seq`
sólo ordenan **dentro** de su dominio.

---

## NK2 — Invariantes

Estos son los invariantes **arquitectónicos** de R1-05. Aquí **no** se repite ningún algoritmo.

| id | invariante |
|---|---|
| **N1** | **Un efecto ⇒ un dueño ⇒ una prueba.** Cada efecto durable perteneciente a una operación tiene exactamente un portador (`Operacion.efecto` o `Suboperacion.efecto`); el commit final es el único efecto de nivel de unidad y su dueño es `U`. |
| **N2** | **Toda salida de un productor durable parsea y pasa `validar_U`.** Ningún productor canónico publica una forma que el validador rechace. |
| **N3** | **El INTENT durable precede a todo efecto físico.** Ningún camino productivo escribe un efecto sin `U` durable con `fsync` que lo inscriba completo. |
| **N4** | **La recuperación re-adjudica la realidad antes de replayar.** El `estado` durable es caché, no autorización. |
| **N5** | **`PREPARE` ⇔ `fase_ejecucion == COMPLETA` `Y` todos los efectos inscritos están `APPLIED`.** Con cualquier efecto en `INTENT`/`NOT_APPLIED`/`UNDECIDABLE`, o con `U.fase_ejecucion != COMPLETA` (esto es, `ejecucion_completa(U) == false`), no se construye `TARGET` ni `commit_event` y no se escribe `M` (NK6.4, N19). |
| **N6** | **El binding de campaña es inmutable.** Toda operación de la unidad escribe en `U.campaña_id`; el llamador no puede redirigirla. |
| **N7** | **Los ordinales son contiguos desde `0`, sin huecos ni duplicados, y se derivan de la colección.** No existe contador persistido; ningún estado durable se deriva del ordinal libre. |
| **N8** | **El commit final lo posee `U`.** No se le crea una `Suboperacion` artificial ni se duplica en la prueba de una operación. |
| **N9** | **Contexto confirmado, y sólo confirmado.** El modelo se alimenta del prefijo confirmado **más** las ventanas `APPLIED` de la unidad en curso, tomadas de los bytes sellados en `U` — nunca de una lectura a ciegas del fichero. |
| **N10** | **Un observable durable ⇒ una acción de recuperación.** Dos filas con el mismo estado durable no pueden ordenar acciones distintas; el mismo disco produce una sola acción. |
| **N11** | **`U` se retira el último.** Se elimina sólo después de que `M` represente durablemente el nuevo punto confirmado. |
| **N12** | **La frontera objetivo corresponde al stream objetivo exacto y confirmado.** La frontera del predecesor nunca mide ni cubre el stream objetivo; el valor exigido es `frontier_objetivo_esperado(U)` (NK7.4, N20). |
| **N13** | **Un observable de frontera inválido ⇒ fail-closed.** La integridad no se infiere de la ausencia de `U`: se **mide**. |
| **N14** | **`M` ausente ⇒ sólo `CONTROL_BOOTSTRAP`.** Nunca `NORMAL`/`TOOL` sobre un manifest inexistente. |
| **N15** | **Ningún efecto `APPLIED` se re-ejecuta.** |
| **N16** | **Cobertura contigua.** Entre `fronteras_iniciales` y la frontera del `TARGET` no hay ni un byte ni un evento no explicado por las pruebas de la unidad y el `commit_event`; la frontera de `S` que la mide es `frontier_objetivo_esperado(U)` (NK7.2, NK7.4). |
| **N17** | **La replayabilidad es un discriminante durable explícito, nunca una ausencia.** |
| **N18** | **La identidad de la unidad precede al sellado de su sobre.** `subop.id == subop.efecto.replay_envelope.identidad` y `op_id == operacion.efecto.replay_envelope.identidad` para todo `U` producido canónicamente. |
| **N19** | **La completitud de ejecución es un PROGRESO DURABLE explícito, nunca una inferencia ni un segundo booleano.** `PREPARE` exige `U.fase_ejecucion == COMPLETA` (NK6.4/NK3-bis); `ejecucion_completa(U)` **se deriva** de la fase y **no** se persiste aparte (NK1.3-quater). Ningún estado durable se deriva de `len(efectos)` ni de `effects_enrolled`. |
| **N20** | **La frontera objetivo es el fold de los efectos `APPLIED`.** `U.sesion_objetivo_frontier == frontier_objetivo_esperado(U)` en todo `U` publicado canónicamente (NK7.4); sin rotación equivale a la del predecesor **sólo** mientras el fold no ha avanzado. |
| **N21** | **Prueba, sobre y target hablan del MISMO efecto.** Un `U` cuyo binding prueba↔sobre no cierra (ruta, payload, bytes, `eventos[0].id`) es `INVALID` y **nunca** se adjudica ni se replaya (NK1.5-ter). |
| **N22** | **Ninguna adjudicación ni escritura de R1-05 ocurre sobre storage no validado en ESTRICTO.** La validación estricta a EOF precede a la recuperación de `U` (NK8.3 paso 0.b). |
| **N23** | **El aborto limpio exige IGUALDAD EXACTA con el testigo, no contención.** Ningún subconjunto por truncación, borrado o desaparición cuenta como limpio (NK13, NK8.5). |
| **N24** | **Invariante de completitud de los productores (metainvariante).** Ningún productor canónico puede publicar una representación que: (1) `validar_U` rechace; (2) no tenga acción de recuperación determinista; (3) declare una `fase_ejecucion` que afirme `COMPLETA` cuando aún quedan efectos obligatorios por inscribir; o (4) marque un efecto `APPLIED` con una frontera objetivo requerida obsoleta. Las cuatro prohibiciones son rojas de test. |
| **N25** | **Unidad incompleta = unidad recuperable, no inválida.** Una `U` estructuralmente válida con `fase_ejecucion != COMPLETA` **no** es `INVALID` por ese solo hecho: es un estado **normal** de recuperación (NK8.3bis). `INVALID` se reserva a combinaciones imposibles, schema corrupto, binding inconsistente, fase ilegal para el tipo, prueba incompatible, o un estado que ningún productor canónico puede emitir (NK12.5). |
| **N26** | **Todo estado incompleto tiene un TRABAJO SIGUIENTE declarado.** De `U.fase_ejecucion` (más el tipo) se deriva **siempre** cuál es el siguiente efecto lógico normativo, sin leer el disco. **Prohibido** inferirlo de `longitud_fisica`, de la ausencia de un fichero o de una heurística. |
| **N27** | **Orden TOTAL de efectos: `effect_seq`.** Todo `EfectoPersistido` de una unidad tiene un `effect_seq` único, contiguo desde `0`, global en `U` (operaciones + suboperaciones). Es el **único** orden que compara efectos entre sí (fold, cobertura, contexto, comparación de frontera). Sin empates (NK1.5-bis-2). |
| **N28** | **Validación estricta ≠ adjudicación.** La integridad física estructural (parseo a EOF, encoding, records completos, schema físico mínimo) se decide **antes** de cualquier escritura de recuperación y **sin** mirar la frontera confirmada; la adjudicación `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE` de la cola pendiente se decide **después**, atribuyendo los bytes `F:P` a una secuencia inicial de efectos `INTENT` de la **misma** `U` ordenada por `effect_seq`. Una sola función **no** responde a las dos preguntas (NK11.4-bis). |
| **N29** | **`bitacora.md` es PROYECCIÓN, nunca autoridad.** No es entrada de recuperación, ni fuente de contexto, ni magnitud de cobertura: su contenido es función pura de `N` confirmado y se regenera de forma determinista (NK8.4bis). El contexto **nunca** depende de una bitácora obsoleta. |
| **N30** | **El prefijo confirmado se verifica por HUELLA, no por longitud.** Toda frontera de artifact appendable (`E`/`N`/`S`) es un `ConfirmedPrefix` con `prefix_sha256 = sha256(bytes[0:byte_offset])` (NK1.3). Antes de adjudicar un tail se verifica la huella del prefijo; mismo tamaño con huella distinta ⇒ FAIL CLOSED. Ningún contexto confirmado se usa sin verificar su huella. |
| **N31** | **UNA sola función de atribución de tail.** `atribuir_tail(U, artifact, confirmed_frontier)` (NK11.4-bis B) es la **única** autoridad de `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE` sobre la cola `F:P`. Un effect puede ser `APPLIED` con EOF más allá de su `offset_final` **solo** si todos los bytes hasta EOF quedan explicados por effects posteriores de la misma `U`. Ninguna regla local (`size > offset_final ⇒ APPLIED`) sobrevive. |
| **N32** | **El gate estructural no exige el target planificado-no-creado, y la frontera de rotación es EJECUTABLE.** Un artifact requerido-y-confirmado debe existir; un artifact planificado por una `CREATE_BACKED INTENT` puede estar ausente (estado esperado, NK11.4-ter). `frontier_objetivo_esperado(U)` tiene una **asignación** ejecutable que inicializa `base` desde la `CREATE_BACKED APPLIED` en una rotación (NK7.4), nunca un comentario ni un `None` residual. |
| **N33** | **Una sola autoridad de inventario.** `inventario_productivo(scope)` (NK8.5) es la **única** función de inventario; la exclusión de artefactos de protocolo es una **regla FIJA derivada** (`es_artefacto_protocolario_no_autoritativo`), nunca un segundo snapshot durable competidor (G-9). `verificar_testigo` compara `current == medida_en_begin.inventario` EXACTAMENTE. |
| **N34** | **El after-state y el dueño son TIPADOS.** `after_state_esperado` es una unión DISCRIMINADA (`ExpectedAfterState`, NK1.7-bis) y `dueño_escritor` es una identidad tipada (`DueñoEscritor`). Un `object` genérico o un `str` libre ⇒ `INVALID` (G-10). Sólo las variantes de las familias REALES del árbol. |
| **N35** | **Tool calls durables con plan por invocación.** Una respuesta del LLM con `tool_calls` fija durablemente su `LLMToolBatch` (lista + orden + identidad por invocación) antes de la primera tool call; cada invocación **mutante** publica su `ToolInvocationPlan` (args canónicos, effects previstos en `effect_seq`, `S.tool_call`/`S.tool_result` pre-sellados, bindings) **antes** de su primer efecto físico (NK4.7-bis). La mutabilidad se decide por **efectos reales**, no por metadata. Tras un crash con el dominio `APPLIED` y el resultado pendiente, la recuperación **continúa** desde el plan y persiste el resultado pre-sellado: **nunca** se re-ejecuta la herramienta ni se fabrica el resultado. |
| **N36** | **El residuo R1-05-104 es explícito y con allowlist del kernel.** El modo `RESIDUO_NO_REPLAYABLE_R1_05_104` exige las **seis** condiciones de NK1.11 y que el producer esté en `RESIDUE104_ALLOWED_WRITERS` (NK1.11-bis), poblada por el kernel, no por el PLAN. Un writer fuera de la allowlist que no pueda sellar bytes **no** se despacha (error de spec). |
| **N37** | **El estado confirmado de `E` es `ConfirmedEventAnchor`, no un prefijo único.** Se compone de (i) el **prefijo pre-commit** `bytes(E)[0:O]` con `O = eventos_byte_offset` y `H = eventos_prefix_sha256 = sha256(bytes[0:O])`, y (ii) el **evento de commit canónico** que empieza exactamente en `O`, con `id == evento_confirmado_id` y `datos` canónico == `M` (NK1.3 r.1-bis). `S` y `N` confirmados llevan `byte_offset`+`prefix_sha256` (= `sha256(bytes[0:byte_offset])`). `evento_confirmado_id` **no** sustituye el ancla física de `E` **ni** el ancla física sustituye a `evento_confirmado_id`: son las dos piezas contiguas. **Prohibido** que `eventos_prefix_sha256` cubra el evento de commit (autorreferencia) o que `eventos_byte_offset` se lea como EOF. El TARGET sella offsets y hashes **finales** coherentes (C-2). |
| **N38** | **`APPLIED` y frontera se publican JUNTOS, también en recovery.** Una sola operación normativa `PUBLICAR_EFECTO_APLICADO` (NK7.3) es la única vía; recovery no puede publicar `APPLIED` con una frontera requerida stale (C-8). |
| **N39** | **La lista y orden de tool calls de una respuesta del LLM son DURABLES.** `LLMToolBatch` fija lista/orden/identidad por invocación antes de la primera tool call; cada invocación (mutante o no) tiene `invocation_id` estable y, si muta, un `ToolInvocationPlan` con su resultado pre-sellado; la mutabilidad se decide por **efectos reales**, no por `modifica[]` (C-4/C-5/C-6). |

---

## NK3 — Tipos de unidad

`tipo_unidad` es un **universo cerrado** de cinco valores: `NORMAL`, `TOOL`, `CONTROL_NUEVA`,
`CONTROL_CIERRE`, `CONTROL_BOOTSTRAP`. **No** hay una sexta y nadie puede añadirla en
implementación. En particular la reconciliación **no** introduce un `tipo_unidad` propio ni abre una
unidad nueva. Un `tipo_unidad` fuera del enum ⇒ `INVALID` ⇒ `RECOVERY_REQUIRED`.

| `tipo_unidad` | punto de entrada externo | comportamiento del turno conversacional | sesión predecesora | sesión objetivo | `sesion_objetivo_frontier` inicial | efecto especial requerido | semántica de `TARGET` | ¿aborto limpio? | reglas propias |
|---|---|---|---|---|---|---|---|---|---|
| **`NORMAL`** | turno conversacional | es el turno: apenda `user` + respuesta del modelo + `assistant`; cada `ToolCall` es un JOIN | `M.sesion_id` | == predecesora (sin rotación) | == `frontier_objetivo_esperado(U)` (NK7.4): la del predecesor al BEGIN, avanzada por sus `APPEND_BACKED` `APPLIED`; nunca `null` | ninguno | `turno := turno_base + 1`; fronteras medidas; escena por NK9.5 | **no** | — |
| **`TOOL`** | `/tool` y comandos cómodos | no es un turno conversacional; registra `tool_call`/`tool_result` en `S` | `M.sesion_id` | == predecesora | == `frontier_objetivo_esperado(U)` (NK7.4); nunca `null` | ninguno | `turno := turno_base` | **sí** | abre unidad **siempre**, mute o no |
| **`CONTROL_NUEVA`** | `/nueva` | no | `M.sesion_id` | id **planificado** (`"sesion-" + uuid4().hex`), ≠ predecesora | `null` hasta que la `CREATE_BACKED` del objetivo esté `APPLIED` | la `CREATE_BACKED` de la sesión nueva | `turno := turno_base`; `sesion_id := sesion_objetivo_id`; `sesion_bytes_confirmados := sesion_objetivo_frontier.byte_offset` | **no** | id decidido por el protocolo, no por el reloj; creación **estricta** |
| **`CONTROL_CIERRE`** | `/cerrar` | no | `M.sesion_id` | == predecesora | == `frontier_objetivo_esperado(U)` (NK7.4); nunca `null` | ninguno (2 × `APPEND_BACKED` a `N`, más 1 si invoca al resumidor) | `turno := turno_base` | **sí** | `bitacora.md` es **proyección derivada** de `N` (NK8.4bis), no un artefacto de efecto |
| **`CONTROL_BOOTSTRAP`** | arranque con `M` ausente | no | **`null` / AUSENTE en TODAS las fases** (no hay `M`) | id **planificado** en la prueba `CREATE_BACKED` | `null` hasta que la `CREATE_BACKED` esté `APPLIED` | la `CREATE_BACKED` de la sesión inicial | `turno := 0`; campos derivados de un `M` vacío (NK11.4) | **no** | `prueba_manifest.existia == false`; testigo de storage nuevo (NK8.5); predicado de storage nuevo; `M` ausente |

**Columna «efecto especial requerido» y cierre.** Los efectos obligatorios de cada clase —los que
`fase_ejecucion` vigila (NK3-bis/NK3-ter)— son exactamente los de esa columna más los que la
composición de NK8.4 fija por clase (`user`/`assistant` en `NORMAL`; `tool_call`/`tool_result` en
`TOOL`; las dos entradas narrativas en `CONTROL_CIERRE`).

**Reglas duras.**

1. La clase **sólo** cambia: los roles de sesión, el predecesor, el `TARGET`, los efectos
   obligatorios, si `M` puede estar ausente, y el incremento de `turno`. **Todo lo demás** —ciclo,
   pruebas, fronteras, clasificación— es **idéntico** en las cinco.
2. **`M` ausente sólo es legal en `CONTROL_BOOTSTRAP`** (N14).
3. La diferencia de **roles de sesión** es sólo de `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`; en el resto
   los dos roles **coinciden**.
4. El bootstrap **añade** sus reglas propias **sobre** la máquina general, no en lugar de ella.
5. **Existencia de cada `SessionFrontier` por clase y fase** se rige por NK7.
6. El commit final es un efecto de **nivel de unidad**, no una suboperación (N8): la columna «efecto
   especial requerido» nombra **efectos de dominio**, no el commit.

**Quién abre y quién hace JOIN.**

```
begin_unidad(c, tipo, *, sesion_predecesora_id, sesion_objetivo_id):
    si U existe:
        llamador INTERNO   -> JOIN: no-op; devuelve la tx vigente
        llamador EXTERNO   -> RECOVERY_REQUIRED          # ya hay unidad abierta
    si U no existe:
        llamador INTERNO   -> ERROR DE PROGRAMACIÓN      # no hay unidad que unir
        llamador EXTERNO   -> BEGIN (NK8.2)
```

`begin_unidad` **sólo** puede invocarse desde un punto de entrada **externo** (las cinco clases de la
tabla). Toda operación **interna** con `U` activa **pertenece** a la `turno_tx_id` vigente y **no**
abre nada. Un JOIN **hereda** la identidad de la unidad: no puede aportar otra campaña, otra sesión
ni otra aventura; un JOIN con `campaña_id` distinto es `RECHAZO_IDENTIDAD`.

**Puntos de entrada que NO abren unidad:** tools invocadas por el agente; `resumen.*`/`sesion.*` como
tools del LLM; `escena.transicionar`; la reparación al arranque (es `reparar`, no una unidad);
`/guardar`, `/continuar`, `/debug`, `/ayuda`, `/salir`. **No hay unidades anidadas.**

---

### NK3-bis — Completitud DERIVADA de la unidad (`ejecucion_completa(U)`)

**No hay un campo booleano de completitud.** La completitud es una **función derivada** del progreso
durable de la unidad:

```
ejecucion_completa(U) := (U.fase_ejecucion == COMPLETA)
```

`U.fase_ejecucion` (NK1.4, esquema y transiciones en **NK3-ter**) es el **único** observable de
progreso. **Prohibido** persistir `ejecucion_completa` —o cualquier sinónimo— como segundo campo: dos
claves que puedan divergir son dos verdades del mismo hecho (N10/N19). Todo consumidor (gate de
`PREPARE`, `validar_U`, recuperación, matriz K-A) **deriva** el booleano con esta definición; ninguno
lo lee de un campo.

**Definición operativa (idéntica para las cinco clases).**

```
ejecucion_completa(U) == true  ⇔  U.fase_ejecucion == COMPLETA
                               ⇔  el contrato de producción de la clase (NK3-ter) ya produjo
                                  TODOS sus efectos obligatorios, y ninguno de ellos queda pendiente
                                  de inscribir.
```

**Pregunta de cierre:** «¿este tipo de unidad **todavía puede** producir un efecto obligatorio?». Si la
respuesta es **sí**, la fase **no** es `COMPLETA`; sólo cuando es **no** puede publicarse `COMPLETA`.

**Reglas duras.**

1. **Un solo publicador.** El **productor de cierre de ejecución** de la clase es el único que publica
   `fase_ejecucion := COMPLETA`, junto con el último efecto obligatorio **que él conoce**, en la
   **misma** escritura atómica de `U` (o en una escritura atómica inmediatamente posterior al último
   efecto obligatorio). Ni `validar_U`, ni `RECOVER_EFFECT`, ni `RECUPERAR_UNIDAD`, ni el PLAN lo
   publican: la completitud es una decisión de **producción**, no de validación ni de recuperación.
2. **No se infiere.** `len(operaciones)`/`len(suboperaciones)`, `effects_enrolled`, la ausencia de
   suboperación abierta, «todos los actuales están `APPLIED`» y cualquier comparación de cardinalidad
   son **candidatos prohibidos**: un `NORMAL` que perdió el `S.assistant` tiene todos sus efectos
   inscritos `APPLIED` y **no** está completo.
3. **Los helpers privados no se preenumeran.** NK3-ter fija el **hecho observable de cierre** por
   clase y las fases legales; qué función concreta lo publica y cómo se factorizan los pasos internos
   lo decide el PLAN.
4. **El BEGIN publica la fase inicial** (NK8.2 paso 4), que **nunca** es `COMPLETA`, incluso para una
   clase sin efectos de dominio (un `TOOL` sin mutación **también** debe cerrar su ejecución: sus dos
   apéndices son obligatorios).
5. **Monótona hacia delante, una sola vez hacia `COMPLETA`.** La fase avanza **sólo** por la
   transición normativa de su tipo (NK3-ter) y **nunca** retrocede; `COMPLETA` es **terminal** y
   **nunca** vuelve (un re-chequeo con ausencia de evidencia no reabre una unidad cerrada: se
   recupera, NK8.3).
6. **Crash.** Un corte **antes** de publicar `COMPLETA` ⇒ en disco una fase no terminal ⇒ la
   recuperación vuelve a EXECUTE/RECOVER y **jamás** a PREPARE (NK8.3bis). Un corte **después** ⇒
   `COMPLETA` ⇒ `PREPARE` es evaluable **si además** todos los efectos inscritos están `APPLIED`
   (NK6.4).
7. **Atomicidad de la publicación.** La escritura que avanza la fase es **una** escritura atómica
   durable (misma primitiva que el resto de `U`), y su estado resultante debe ser **coherente**:
   **no puede coexistir** `COMPLETA` con una forma que, según NK3-ter, **todavía** tenga un efecto
   obligatorio por inscribir. Esa combinación ⇒ `INVALID` (NK12.2 e-ter).
8. **La fase es un hecho de la UNIDAD, no del disco.** No se deriva de `longitud_fisica` de nadie, ni
   de `mtime`, ni de la presencia de artefactos: se **lee** del campo.

### NK3-ter — `FaseEjecucion`: fases legales y transición normativa por tipo

`FaseEjecucion` es un enum **cerrado** y **global**: `fase_ejecucion ∈ {PREPARANDO, TOOL_PLAN,
PRODUCIENDO, EN_ESPERA_DE_TOOL, PRODUCIENDO_CIERRE, CREANDO_OBJETIVO, COMPLETA}`. Un valor fuera del
enum ⇒ `INVALID`. **Sólo `COMPLETA` es terminal.**

**Fases legales y transición NORMATIVA por tipo de unidad.** La tabla es **única** y fija, por tipo:
(i) la fase inicial del BEGIN, (ii) la secuencia legal de transiciones, (iii) **qué trabajo lógico
sigue** en cada fase no terminal (el «próximo ítem normativo», N26), y (iv) el productor que publica
cada transición.

| `tipo_unidad` | fase inicial (BEGIN) | transiciones legales | trabajo siguiente que la fase declara (N26) | productor de la transición |
|---|---|---|---|---|
| `NORMAL` | `PREPARANDO` | `PREPARANDO → PRODUCIENDO → [EN_ESPERA_DE_TOOL → (TOOL_PLAN) → PRODUCIENDO]* → COMPLETA` | `PREPARANDO` ⇒ falta inscribir `S.user`; `PRODUCIENDO` ⇒ falta el bucle del modelo / los efectos de tool / `S.assistant`; `EN_ESPERA_DE_TOOL` ⇒ falta procesar el `LLMToolBatch` pendiente (sellar/consumir el `ToolInvocationPlan` de la invocación siguiente, NK4.7-bis) y volver a `PRODUCIENDO` | el productor de cada efecto obligatorio avanza la fase; el **productor de cierre de `NORMAL`** publica `COMPLETA` al inscribir `S.assistant` y cerrar el bucle |
| `TOOL` | `PREPARANDO` | `PREPARANDO → TOOL_PLAN → PRODUCIENDO → COMPLETA` | `PREPARANDO` ⇒ falta inscribir `S.tool_call`; `TOOL_PLAN` ⇒ falta sellar el `ToolInvocationPlan` (args canónicos, efectos previstos, `S.tool_call`/`S.tool_result` pre-sellados) **antes** de cualquier efecto mutante (NK4.7-bis); `PRODUCIENDO` ⇒ falta el efecto de la tool (o su ausencia decidida, NK5) y la persistencia del `S.tool_result` **ya sellado** | el productor de cierre de `TOOL` publica `COMPLETA` al persistir `S.tool_result` |
| `CONTROL_NUEVA` | `CREANDO_OBJETIVO` | `CREANDO_OBJETIVO → COMPLETA` | `CREANDO_OBJETIVO` ⇒ falta la `CREATE_BACKED` de la sesión objetivo con su `PruebaCreate` (y la frontera objetivo materializada, NK7.3) | el productor de la `CREATE_BACKED` (o el de cierre de la clase) publica `COMPLETA` al inscribirla |
| `CONTROL_CIERRE` | `PRODUCIENDO_CIERRE` | `PRODUCIENDO_CIERRE → COMPLETA` | `PRODUCIENDO_CIERRE` ⇒ falta la 2.ª entrada narrativa (y la del resumidor si el comando la invoca) | el productor de cierre de `CONTROL_CIERRE` publica `COMPLETA` al inscribir la última entrada obligatoria |
| `CONTROL_BOOTSTRAP` | `CREANDO_OBJETIVO` | `CREANDO_OBJETIVO → COMPLETA` | `CREANDO_OBJETIVO` ⇒ falta la `CREATE_BACKED` de la sesión inicial (y la frontera objetivo materializada) | el productor de la `CREATE_BACKED` del bootstrap publica `COMPLETA` al inscribirla |

**Reglas duras.**

1. **Una fase que el tipo no declara es `INVALID`.** `NORMAL` con `CREANDO_OBJETIVO`, `TOOL` con
   `PRODUCIENDO_CIERRE`, etc. ⇒ `INVALID` (fase ilegal para el tipo, NK12.5).
2. **`PREPARE` exige `COMPLETA`.** Ninguna fase no terminal permite `PREPARE`, ni siquiera cuando el
   trabajo restante «parece innecesario» (p. ej. una transición sin eventos mecánicos): la decisión de
   que no falta nada es del productor de cierre, que es el único que conoce el contrato de su clase.
3. **El próximo ítem normativo es DERIVABLE de la fase.** Para toda fase no terminal, la columna
   «trabajo siguiente» nombra **exactamente** el efecto obligatorio que falta. La recuperación **no**
   lo infiere del disco: lo lee de la fase (N26). **Prohibido** inferirlo de `longitud_fisica`, de un
   fichero ausente o de cualquier heurística.
4. **Una transición por escritura atómica**, junto con el efecto que la provoca; la fase y el efecto
   que la cierra se publican **juntos** (NK4.2/NK7.3).
5. **Contraejemplo obligatorio (SK-1, F-03).** Un `NORMAL` que inscribió `S.user` `APPLIED` y cae
   **antes** de inscribir `S.assistant` queda durablemente en `PRODUCIENDO` (nunca `COMPLETA`). La fase
   dice **exactamente** que falta «producir/inscribir la respuesta del DM». La recuperación re-adjudica
   `S.user`, ve que falta `S.assistant`, **continúa** el trabajo lógico desde esa fase y **no** hay
   `PREPARE` mientras no se inscriba el `S.assistant` (o se aborte la unidad entera por NK13).
   **Nunca** queda una unidad atascada sin acción: la acción es continuar/reconciliar desde la fase.
6. **Recuperación por fase.** `fase != COMPLETA` ⇒ continuar/reconciliar **desde esa fase** (NK8.3bis);
   `fase == COMPLETA` **y** todos los efectos `APPLIED` **y** invariantes vigentes ⇒ `PREPARE`.
7. **La fase no sustituye a la adjudicación.** Saber qué falta **no** autoriza a saltarse la
   re-adjudicación de los efectos ya inscritos (NK6.1): la fase dice **qué trabajo** falta, la prueba
   dice **qué ocurrió**.

---

## NK4 — Productores

Un **productor** es la única ruta por la que un efecto entra en `U`. Todos los productores siguen el
mismo principio: **IDENTIDAD DEL DUEÑO PRIMERO**. Ningún productor exige al llamador un
`EfectoPersistido` completo **antes** de asignar la identidad de su dueño (SG-1).

### NK4.1 — Clases de productor

| productor | qué produce | quién lo invoca |
|---|---|---|
| **A. efecto de nivel de operación** | una `Operacion` **dueña de un efecto** (`efecto != null`) | el coordinador (commit) y las operaciones cuyo efecto no es una transición de dominio (append de `S`, entrada de `N` de `cierre_sesion`/`resumen`, creación de sesión) |
| **B. efecto de nivel de suboperación** | una `Suboperacion` con `efecto` completo | el adaptador de una tool mutante (`nucleo/mutaciones.py`) por cada llamada al conmutador |
| **C. contenedor puro** | una `Operacion` con `efecto: null` | el adaptador, para agrupar el lote de una tool |
| **D. commit de unidad** | el `TARGET` + el `commit_event` canónico, propiedad de `U` | el coordinador, en `PREPARE` |

**Ningún** otro camino escribe en `operaciones`/`suboperaciones`.

### NK4.2 — Productor B: efecto de suboperación (orden normativo único)

```
ctx.tx.preparar_suboperacion(op_id, *, clase, nombre, eventos=None, prueba=None,
                             datos_replay, artefactos,
                             escena_origen=None, escena_destino_normalizada=None) -> subop_id
1. validar op_id ∈ U.operaciones                                   # o INVALID; NADA se escribe todavía
2. subop_seq := len(U.suboperaciones)                              # ordinal de DOMINIO (identidad)
   subop_id  := f"{turno_tx_id}:{subop_seq}"                       # identidad, EN MEMORIA
   effect_seq := U.effects_enrolled                                 # ORDEN TOTAL de efectos (NK1.5-bis-2)
3. derivar en memoria la identidad del dueño: `identidad := subop_id`
4. construir/sellar el `replay_envelope` USANDO esa identidad      # (modo_replay + binding + payload)
5. construir la `prueba` de la `clase` (PruebaEvento/PruebaAppend/PruebaCreate)
6. construir el `EfectoPersistido` COMPLETO: {clase, estado: "INTENT", effect_seq, prueba,
   replay_envelope, artefactos, escena_origen, escena_destino_normalizada}   # identidad coherente
7. construir la `Suboperacion` completa: {subop_id, subop_seq, op_padre: op_id, nombre, efecto}
8. añadirla a la SIGUIENTE snapshot de U (append) ; effects_enrolled := effects_enrolled + 1
9. actualizar_pending_atomico_durable(U)   # UNA sola escritura atómica; la subop queda DURABLE
10. devolver subop_id                       # SÓLO AHORA el llamador ejecuta el efecto
```

**Ventanas de crash.** Corte **antes** del paso 9: **no existe** suboperación durable (la escritura
es atómica) ⇒ no hay efecto que adjudicar. Corte **después** del paso 9: existe la subop **completa**
(identidad + ordinales + prueba de su clase + sobre sellado + `INTENT`) y es adjudicable por su prueba.
**No puede existir** un `subop_id` durable ≠ `replay_envelope.identidad`: el productor los escribe
juntos. **Tampoco** puede existir un `effect_seq` reutilizado: `effects_enrolled` se publica en la
**misma** escritura que el efecto, así que un crash antes de la publicación deja el ordinal **libre**
y el reintento asigna **el mismo** `effect_seq` (nunca otro).

**Invariante (N18).** Para toda suboperación publicada: `subop.id == subop.efecto.replay_envelope.identidad`.
El productor canónico lo garantiza **antes** de publicar `U`; `validar_U` **sólo lo comprueba**, nunca
lo repara.

**El productor no fabrica la prueba: la RECIBE como datos de su clase.**

| clase | datos de prueba | datos de replay |
|---|---|---|
| `EVENT_BACKED` | `PruebaEvento` (envolventes completas) | `evento_id` ≠ `null` + `after_state_esperado` |
| `APPEND_BACKED` | `PruebaAppend` (FORMA A con bytes canónicos) | `payload_destino` = esos bytes |
| `CREATE_BACKED` | `PruebaCreate` | `payload_destino` = bytes de la cabecera |
| **residuo R1-05-104** | `PruebaAppendResiduo104` | **sin** payload de replay; se declara al inscribir |

**La fase se publica con el efecto.** Todo productor que inscribe un efecto obligatorio publica, en la
**misma** escritura atómica, la `fase_ejecucion` que la transición normativa de su tipo exige
(NK3-ter): la fase y el efecto que la cierra son **un solo** hecho durable. El productor de cierre de
la clase publica `COMPLETA` junto con el último efecto obligatorio. **Prohibido** publicar la fase en
una escritura separada del efecto que la provoca.

**Prohibido:** una firma que exija al llamador un `EfectoPersistido` **ya sellado con su identidad**
(exige conocer un `subop_id` no asignado) — es el ciclo SG-1; y una firma que obligue al llamador a
calcular `subop_seq`/`subop_id` por su cuenta.

**Azúcares por clase (no productores universales).** `preparar_transicion(op_id, *, clase, nombre,
eventos, artefactos, datos_replay, escena_origen=None, escena_destino_normalizada=None)` — limitado
explícitamente a `EVENT_BACKED` — y `preparar_transicion_create(op_id, *, nombre, prueba:
PruebaCreate, artefactos, datos_replay)` — `CREATE_BACKED` — aportan los datos de su clase y
**convergen** en `preparar_suboperacion` (mismo orden, misma identidad derivada internamente, misma
publicación atómica). **Ninguno** es productor universal de las tres clases. **TODOS** convergen: la
identidad **nunca** la aporta el llamador.

### NK4.3 — Productor A: efecto de nivel de operación (mismo principio, identidad primero)

```
ctx.tx.preparar_operacion_efecto(nombre, *, clase, datos_prueba, datos_replay, artefactos) -> op_id
1. leer U
2. operation_seq := len(U.operaciones)                             # ordinal de DOMINIO (identidad)
   op_id         := uuid4().hex                                    # identidad, EN MEMORIA
   effect_seq    := U.effects_enrolled                             # ORDEN TOTAL de efectos (NK1.5-bis-2)
3. derivar en memoria la identidad del dueño: `identidad := op_id`
4. construir/sellar el `replay_envelope` USANDO esa identidad
5. construir la `prueba` de la `clase`
6. construir el `EfectoPersistido` COMPLETO: {clase, estado: "INTENT", effect_seq, prueba,
   replay_envelope, artefactos, escena_origen, escena_destino_normalizada}
7. construir la `Operacion` completa: {op_id, operation_seq, nombre, efecto}
8. publicar TODO U en UNA escritura atómica durable ; effects_enrolled := effects_enrolled + 1
9. devolver op_id                                                  # SÓLO AHORA se ejecuta el efecto
```

**Idéntico principio que NK4.2:** la identidad del dueño (`op_id`) se deriva **en memoria** antes de
sellar el sobre. Invariante: `op_id == operacion.efecto.replay_envelope.identidad`.

**Ventanas de crash:** las mismas que NK4.2, sobre la operación.

### NK4.4 — Productor C: contenedor puro

```
ctx.tx.preparar_operacion_contenedora(nombre, artefactos) -> op_id
1. leer U
2. operation_seq := len(U.operaciones)
   op_id := uuid4().hex
3. construir `Operacion(op_id, operation_seq, nombre, efecto=None)`   # contenedora pura
4. publicar TODO U en UNA escritura atómica durable
5. devolver op_id                                                      # los hijos se inscriben DESPUÉS
```

La operación contenedora **no** porta prueba, `clase`, `estado` ni sobre: **no se le exige ninguna**.
Tampoco tiene `effect_seq` (no es un efecto): `effects_enrolled` **no** se incrementa al inscribirla.
Sus hijos se inscriben con NK4.2, uno por uno, cada uno en su propia publicación atómica, y **sólo
ellos** consumen `effect_seq`. La legalidad de la hija la da `Suboperacion.efecto`, **nunca** el padre.

### NK4.5 — Productor D: commit de unidad

Definido en NK9.3. Su dueño es `U` (N8).

### NK4.6 — API del contexto transaccional

El contexto transaccional viaja en el parámetro `ctx` que **ya existe**: `ctx.tx -> ContextoUnidad |
None`. **No** hay estado global mutable; **no** hay cambio de firma de las tools; hay **un** objeto
por unidad, instanciado por el borde y compartido.

```
ctx.tx.preparar_operacion_contenedora(nombre, artefactos) -> op_id
ctx.tx.preparar_operacion_efecto(nombre, *, clase, datos_prueba, datos_replay, artefactos) -> op_id
ctx.tx.preparar_suboperacion(op_id, *, clase, nombre, eventos=None, prueba=None, datos_replay,
                             artefactos, escena_origen=None, escena_destino_normalizada=None) -> subop_id
ctx.tx.preparar_transicion(op_id, *, nombre, eventos, artefactos, datos_replay,
                           escena_origen=None, escena_destino_normalizada=None) -> subop_id
ctx.tx.preparar_transicion_create(op_id, *, nombre, prueba, artefactos, datos_replay) -> subop_id
ctx.tx.campaña_id -> str
ctx.tx.turno_tx_id -> str
ctx.tx.sesion_predecesora_id -> str | None
ctx.tx.sesion_objetivo_id -> str | None
ctx.tx.sesion_predecesora_frontier -> SessionFrontier | None
ctx.tx.sesion_objetivo_frontier -> SessionFrontier | None
ctx.tx.marcar(identidad, estado) -> None          # marcado de estado (INTENT→APPLIED/…)
```

**Reglas duras.**

1. **Ninguna firma de productor recibe un `EfectoPersistido` completo con su identidad.**
2. **`op_id` es parámetro obligatorio** de los productores de suboperación (toda `Suboperacion` exige
   `op_padre`). Si `op_id` no existe en `U.operaciones` ⇒ `INVALID`, **antes** de escribir.
3. **Una operación por adaptador y por lote**: el adaptador abre **su** operación contenedora y la
   **reutiliza** para las N suboperaciones de ese lote. **Nunca** un `op_id` «actual» implícito.
4. **`escena_origen`/`escena_destino_normalizada` son parámetros explícitos**: los fija la tool que
   conoce el destino. **Prohibido** que el coordinador los derive leyendo `N`.
5. **`marcar(identidad, estado)` es el único accesor de marcado de estado.** El **avance de la
   frontera objetivo** es una publicación **explícita** y **atómica** (NK7.3), no un efecto colateral
   de `marcar`.
6. **Prohibido** un `ContextoUnidad` global, un `threading.local`, una variable de módulo, o pasarlo
   por `args`. La ausencia del handle en el camino productivo es un **ERROR DE PROGRAMACIÓN**, no un
   `NOT_APPLIED` silencioso.

### NK4.7 — El lote de una tool

Una tool **no sabe de antemano** cuántas transiciones hará. La llamada del adaptador es **un lote
atómico**:

1. **una** `Operacion` **contenedora pura** (`efecto: null`), creada en la **primera** llamada del
   lote y **reutilizada** por las siguientes;
2. **N** `Suboperacion`, una por llamada, con `op_padre` = esa operación y ordinales crecientes
   contiguos;
3. cada subop se publica **completa** en **UNA** escritura atómica —identidad, ordinal,
   `estado = "INTENT"`, la prueba **completa de su clase** y su `replay_envelope`— **antes** de
   entregar el lote al conmutador;
4. los eventos del lote se despachan tal cual: el `id` que el conmutador apenda es el **que el
   contexto planificó y persistió**.

**Prohibido** cualquier orden «inscribir la subop incompleta → despachar → rellenar la prueba
después»: dejaría `U` sin identidad ni prueba en la ventana entre el despacho y la segunda escritura,
y un efecto podría existir sin sobre que lo re-ejecute. **Después de esta cláusula no hay ninguna
ventana durable en que una subop despachada carezca de su prueba completa.**

### NK4.7-bis — Tool calls durables: `LLMToolBatch` + `ToolInvocationPlan` (G-8, C-4/C-5/C-6)

**El problema que esta sección cierra.** Una tool mutante de dominio puede dejar su efecto de dominio
`APPLIED` y caer **antes** de inscribir `S.tool_result`: el efecto ocurrió, pero `U` no tiene el
resultado del tool. Re-ejecutar la herramienta **duplica** la mutación; omitirla **rompe el bucle**;
fabricar el resultado **carece de receta**; y el efecto `APPLIED` **bloquea** el clean-abort. Además,
una respuesta del LLM puede traer **varias** `tool_calls` (`nucleo/agente.py:420-446` itera
`for tc in resp.tool_calls`) y esa lista **no** se reconstruye regenerando el LLM tras un crash.

**Decisión normativa.** Las estructuras viven **dentro de `TurnoPendiente`** (`U.tool_batches`,
`U.tool_plans`), **no** son un segundo coordinador, ni un segundo diario, ni un sexto `tipo_unidad`
(C2-LITE intacta). **No** están restringidas al `tipo_unidad` `TOOL`: un `ToolCall` mutante dentro de
`NORMAL` usa **las mismas** estructuras. `U.tool_batches` es **append-only**: una `U` con `tipo_unidad`
`NORMAL` abarca **todo** el turno conversacional hasta `S.assistant` y admite **0..N** respuestas del
LLM con `tool_calls`, cada una como **un** `LLMToolBatch` (F-08). El orden de batches es la posición
en la lista; **no** se persiste ningún contador de batch.

```
LLMToolBatch := {
  batch_id:          str,        # identidad ESTABLE del batch (derivada en NK4.7-ter)
  response_identity: str,        # identidad estable de la respuesta del LLM que lo produjo
  invocaciones:      list[Invocacion],   # ORDENADAS; ordinal base 0
}
Invocacion := {
  ordinal:             int ≥ 0,  # posición en la respuesta del LLM (base 0)
  invocation_id:       str,      # identidad ESTABLE, FUNCIÓN de (turno_tx_id, batch_id, ordinal)
  model_tool_call_id:  str | None,   # el `id` del proveedor/modelo si lo aportó; se conserva
  tool_name:           str,      # `nombre_api`
  args_canonicos:      object,   # argumentos VALIDADOS y normalizados (deterministas)
}

ToolInvocationPlan := {           # UNO por invocación; `tool_plans` es APPEND-ONLY
  invocation_id:        str,      # == la de su `Invocacion`
  ordinal:              int ≥ 0,
  tool:                 str,
  args_canonicos:       object,
  mutante:              bool,     # derivado de los EFECTOS REALES (NK4.7-quater), no de `modifica`
  efectos_previstos:    list[EfectoPrevisto],   # efectos de DOMINIO que la tool producirá
  effect_seq_base:      int,      # `effects_enrolled` al sellar el plan (orden total)
  tool_result_canonico: EnvolventeToolResult,   # el resultado EXACTO a persistir/devolver
  tool_result_effect_seq: int,    # `effect_seq` del append de `S.tool_result`
  append_tool_call:     EfectoPersistido,       # el efecto EXACTO de `S.tool_call` (pre-sellado)
  append_tool_result:   EfectoPersistido,       # el efecto EXACTO de `S.tool_result` (pre-sellado)
  appends_diferidos:    list[EfectoPersistido], # recetas de APPEND #2..N que todavía no pueden
                                                # inscribir su `INTENT` sin violar NO FUTURE PREFIX
  bindings: {campaña_id, sesion_objetivo_id, targets},
}
```

**Flujo normativo.**

```
RESPUESTA DEL LLM #r con tool_calls [T0, T1, …, Tk]:
 0. ANTES de la primera tool call: PUBLICAR durablemente un `LLMToolBatch([T0..Tk])`
    apendido a `U.tool_batches` (una escritura atómica; `[]` si no hay respuesta con tool_calls).
    A partir de aquí la lista y el orden son CONOCIDOS sin volver a llamar al LLM. El `batch_id`
    distingue cada respuesta (NK4.7-ter); un retry de la MISMA respuesta reusa el mismo `batch_id`.
    Un batch **nuevo** (`batch_id` distinto) sólo se apenda cuando TODOS los batches previos están
    **COMPLETOS** (cada invocación con su `ToolInvocationPlan` y todos los efectos de ese plan
    `APPLIED`): el resultado pre-sellado del batch previo ya es durable antes de pedir la siguiente
    respuesta (F-08). El retry del MISMO `batch_id` es idempotente aunque el batch siga en ejecución.
 para cada Ti, en orden de ordinal:
 1. PHASE TOOL_PLAN: `planificar_invocacion_herramienta(Ti)` -> `ToolInvocationPlan` (SIN mutar)
 2. PUBLICAR durablemente el `ToolInvocationPlan` de Ti (append a `U.tool_plans`, UNA escritura
    atómica) + TODOS sus effects determinables, ANTES del primer efecto físico de Ti
    · efecto APPEND #1 puede inscribirse como `INTENT` en la publicación si su prefijo físico
      ya existe (`S.tool_call`/`N`);
    · los APPEND #2..N de la MISMA invocación, cuyo `INTENT` dependería de un prefijo que aún no
      existe, quedan en `plan.appends_diferidos` como recetas pre-selladas (misma
      `effect_seq`/writer/target/bytes/prueba/sobre). **No** son efectos opcionales ni una segunda
      autoridad: su `effect_seq` ya está anticipado en `plan.efectos_previstos`;
    · al pasar a existir el prefijo exigido, la siguiente receta se materializa como `INTENT`
      (una por vez, en orden de `effect_seq`) **exactamente** con la receta sellada: no se
      recomputa negocio, RNG, LLM ni payload. La receta permanece como evidencia del plan y no
      compite como estado físico paralelo (tras materializar, el `EfectoPersistido` inscrito es la
      autoridad, y `validar_U` exige que receta y efecto coincidan). NO FUTURE PREFIX intacto.
 3. ejecutar los effects de DOMINIO de Ti por `effect_seq`; persistir `S.tool_call`/`S.tool_result`
    YA SELLADOS
 4. siguiente Ti (vuelve a 1)
```

**Recovery tras un crash.** El `LLMToolBatch` durable demuestra **qué** invocaciones existían y en
**qué** orden; los `ToolInvocationPlan` ya publicados contienen, cada uno, el `S.tool_result`
**pre-sellado**. La recuperación **continúa por `effect_seq`**: adjudica el dominio (ya `APPLIED` ⇒
no se re-ejecuta, N15), persiste el `S.tool_result` desde el plan, y **reanuda** la siguiente
invocación del batch **sin volver a llamar al LLM**. **Nunca** rerun de la mutación, nunca resultado
fabricado, nunca atrapado.

**Reglas duras.**

1. **La lista de tool calls es DURABLE e inmutable.** Con 3 tool_calls, tras crash sigue siendo
   conocido que eran esas 3 y en ese orden (`LLMToolBatch`); **prohibido** recuperarla regenerando el
   LLM.
2. **Una identidad por invocación, siempre.** Toda invocación tiene `invocation_id` **estable**
   derivado de `(turno_tx_id, batch_id, ordinal)` con el namespace de NK1.10 (NK4.7-ter). Si el modelo
   aportó `id`, se conserva **además** como `model_tool_call_id`; **prohibido** depender **sólo** de
   que el proveedor haya dado un id.
3. **Plan por invocación, APPEND-ONLY.** `U.tool_plans` es una **lista** con **un** `ToolInvocationPlan`
   por invocación, en el orden de ordinal. **Prohibido** un único plan inmutable para toda la unidad
   (no representa varias mutantes; C-5). El plan se publica **antes** del primer efecto físico de su
   invocación; **antes** de eso, cero mutaciones de esa invocación.
4. **El `S.tool_result` (y el `S.tool_call`) se pre-sellan** en el plan de su invocación; el recovery
   los persiste desde el plan, **no** los reconstruye.
5. **`planificar_invocacion_herramienta(Ti)` es PURA (PLAN ≠ APPLY).** Calcula effects exactos,
   resultado canónico, `S.tool_call`/`S.tool_result` exactos y targets/bindings **sin** aplicar la
   mutación (extraer/refactorizar la lógica existente; **no** cambia UX ni API externa).
6. **`tool_batches`/`tool_plans` viven DENTRO de `U`** y **no** son exclusivos de `tipo_unidad == TOOL`.
7. **Identidad ligada a los records de `S`.** El efecto que persiste `S.tool_call` y el que persiste
   `S.tool_result` quedan ligados a la **misma** invocation recipe (`invocation_id`/
   `model_tool_call_id`). **Prohibido** un `S.tool_call APPLIED` sin identidad/receta durable que
   permita continuar (C-7/K).
8. **STOP si una tool mutante REAL no puede separarse en PLAN→APPLY sin cambiar su comportamiento de
   producto:** el kernel lo declara `TOOL PLAN ARCHITECTURE IMPACT SUSPECTED` reportando la
   herramienta concreta. **Prohibido** una solución ambigua.
9. **APPEND diferido (NO FUTURE PREFIX, contrato v2).** `ToolInvocationPlan.appends_diferidos` es una
   lista ORDENADA (por `effect_seq` ascendente) de recetas pre-selladas de la MISMA invocación,
   usada sólo para los APPEND #2..N cuyo `INTENT` inmediato anticiparía bytes de un prefijo que aún
   no existe. Cada receta pertenece a un `effect_seq` ya presente en `efectos_previstos`, con el
   writer/target/bytes/prueba/sobre EXACTOS que tendrá su `INTENT`. `validar_U` comprueba: `effect_seq`
   único y en `efectos_previstos`, sin colisión con otra invocación, writer `N`, binding de campaña y
   `turno_tx_id`, target⇔prueba dentro de la campaña, `after_state`/`evento_id` nulos, bytes/payload
   coherentes, orden creciente, y (si ya está materializado) coincidencia exacta con el
   `EfectoPersistido` inscrito. Guardar una receta no es un efecto opcional ni una segunda autoridad.

### NK4.7-ter — Identidad determinista del batch y de la invocación

```
batch_id       := uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:batch:{response_identity}").hex
response_identity := identidad estable de la respuesta del LLM (p. ej. el ordinal de iteración del
                     bucle dentro de la unidad, no un timestamp)
invocation_id  := uuid5(NAMESPACE_R1_05, f"{turno_tx_id}:{batch_id}:{ordinal}").hex
```

**Regla dura.** `invocation_id` **no** depende de que el modelo haya provisto `id`: es función pura de
`(turno_tx_id, batch_id, ordinal)` con `NAMESPACE_R1_05` (NK1.10). `model_tool_call_id` es información
**adicional** conservada, no la identidad primaria.

### NK4.7-quater — Mutabilidad según EFECTOS REALES (no `modifica[]`) (C-6)

**Prohibido** concluir que una herramienta es read-only a partir de metadata declarativa como
`modifica = []`. La clasificación normativa de mutabilidad se obtiene del **effect plan REAL**:

```
es_invocacion_mutante(Ti) ⇔ planificar_invocacion_herramienta(Ti).efectos_previstos ≠ []
```

Toda escritura real (a `S`, `N`, `E` o estado de dominio) **debe** aparecer como `EfectoPersistido`
preinscrito en el `ToolInvocationPlan` de su invocación. Un **writer directo oculto** fuera del plan
(una escritura que no se refleja en `efectos_previstos`) **no está permitido** bajo R1-05.

**Inspección del árbol real (citada por C-6):** `consecuencia.resolver_caida`
(`herramientas/consecuencia.py:265` declara `modifica=[]` pero `:398` llama a `registrar_entrada` sobre
`N`) y `exploracion.resolver_accion`/`exploracion.tirada_habilidad`
(`herramientas/exploracion.py:907/:1114` y `:1023/:1230` respectivamente) **escriben directo a `N`**
sin pasar por `GestorTransiciones`. Su mutabilidad **real** las incluye como mutantes en su plan; su
`modifica=[]` declarativo es **irrelevante** a efectos del protocolo. Se sigue que **toda** tool cuyos
`efectos_previstos ≠ []` (incluidos estos writers directos) sella plan e inscribe sus efectos como
`EfectoPersistido`. Ninguna de estas herramientas exige cambiar el comportamiento de producto: su
escritura es determinista y planificable antes de aplicarla.

### NK4.8 — El camino directo (`transiciones=None`)

La vía directa de `nucleo/mutaciones.py` con `transiciones=None` (escribir estado sin `P`) **se
declara fuera del protocolo de R1-05** y se **prohíbe en el borde productivo**. Sigue existiendo para
fixtures y montaje de escenario (no se borra). El borde construye **siempre** el conmutador y lo
reparte **una vez**. La prohibición se aserta por AST: los módulos de `nucleo/` que construyen
adaptadores deben cablear el conmutador.

---

## NK5 — Máquina de estados de efecto

```
                        ┌── (prueba de AUSENCIA concluyente) ──> NOT_APPLIED
                        │
  BEGIN ──> INTENT ─────┼── (prueba de EFECTO) ────────────────> APPLIED   (terminal)
                        │
                        └── (sin prueba decidible) ────────────> UNDECIDABLE ──> RECOVERY_REQUIRED
                                                                              (fail-closed)
```

| estado | significado | salidas |
|---|---|---|
| `INTENT` | el efecto está **durablemente inscrito** en `U` y aún no adjudicado como concluido | → `APPLIED` / `NOT_APPLIED` / `UNDECIDABLE` |
| `APPLIED` | la prueba durable demuestra que el efecto ocurrió **exactamente como se planificó** | **terminal** (no se re-ejecuta) |
| `NOT_APPLIED` | la prueba durable demuestra que el efecto **NO** ocurrió | **no terminal**: si la unidad vive ⇒ replay (si es replayable) y re-adjudicación; si no puede completarse ⇒ aborto de **unidad** o `RECOVERY_REQUIRED` |
| `UNDECIDABLE` | ni «ocurrió» ni «no ocurrió» pueden demostrarse | fail-closed: `RECOVERY_REQUIRED`, cero escrituras; sólo con **evidencia nueva** → `APPLIED`/`NOT_APPLIED` |

**INTENT = efecto durable completo registrado.** Inscribir un efecto es publicar su `EfectoPersistido`
completo (clase, `estado = "INTENT"`, prueba de su clase, sobre, binding) en una escritura atómica,
**antes** de todo efecto físico.

**Adjudicación.** Dada la prueba durable y el disco **actual**, la adjudicación clasifica el efecto en
`APPLIED` / `NOT_APPLIED` / `UNDECIDABLE`. Cada clasificador es un **predicado total** (siempre
devuelve una de las tres, sin «no sé»).

- **`APPLIED` ⇒ no replay.**
- **`UNDECIDABLE` ⇒ fail closed.**
- **`NOT_APPLIED` ⇒ la acción depende de `modo_replay`** (NK6).

**No existe un estado productivo `APPEND`.** `APPEND_BACKED` es una **clase**, no un estado.

**Antes de INTENT, un efecto puede no registrarse; después de INTENT durable, es REQUERIDO.** El flujo
puede decidir **antes** de inscribir un efecto que ese efecto no hace falta; entonces **no se
registra**. Pero una vez que un efecto tiene INTENT durable, ese efecto es **requerido por la
unidad**: no existe la combinación «INTENT durable + `NOT_APPLIED` + opcional + saltar y commitear».
**No** hay campo `required: bool` ni equivalente. El único modo de abandonar un efecto ya inscrito es
el **aborto de la unidad entera** (NK13).

### NK5.1 — Clasificadores por clase

**`EVENT_BACKED`.** La lista de eventos esperados se clasifica **agregada y una sola vez**, con el
algoritmo de **NK1.5-bis** (`clasificar_prueba_evento`): `APPLIED` (todos presentes e iguales),
`NOT_APPLIED` (todos ausentes con `E` ya validado en **estricto**), `UNDECIDABLE` (**subconjunto
propio** presente —no hay replay parcial en R1-05, NK1.5-bis regla 5—), `INTEGRITY_ERROR` (algún `id`
presente con payload distinto). **No** existe una clasificación por evento: el efecto tiene **un**
`estado`.

**`EVENT_BACKED` con `after_state` de dominio (`DOMAIN_TRANSITION_STATE`, `GestorTransiciones`).**
Una transición de dominio es una suboperación `EVENT_BACKED` (NK1.7-bis); su adjudicación consume
**la prueba agregada de evento** (oráculo de **existencia**, NK1.5-bis) **y** el
`after_state_esperado` `DOMAIN_TRANSITION_STATE` (oráculo de **integridad**: round-trip del modelo +
`sha256` contra `ruta`, NK1.7-bis/NK1.5-quater). No hay una segunda clasificación por estado ni un
tipo durable nuevo: si la prueba es `NOT_APPLIED`/`UNDECIDABLE`/`INTEGRITY_ERROR`, ese es el estado
del efecto; si la prueba es `APPLIED`, el `after_state` se consume como integridad —ruta
ausente/ilegible ⇒ `UNDECIDABLE`; contenido divergente ⇒ `INTEGRITY_ERROR`; contenido exacto ⇒
`APPLIED`. `reparar_transiciones` (R0-03, NK0.5/NK0.6) corre **antes** (paso 0.a) y cierra el `P`:
la adjudicación observa el estado/eventos finales.

**`APPEND_BACKED` (FORMA A, `REPLAYABLE`).** Ninguna regla local puede declarar `APPLIED` mirando
sólo esta unidad y su propia ventana: la adjudicación de la cola es **la función única de atribución**
(`atribuir_tail`, NK11.4-bis B). Esto significa: `size > offset_final_esperado` **NO** es `APPLIED`
por sí solo. La clasificación de un efecto `APPEND_BACKED` de una frontera confirmada `F` se computa
con `atribuir_tail(F, artifact, E_pending_en_effect_seq)`; las filas siguientes son **sólo un atajo
válido cuando no hay una cola multi-efecto pendiente** (el caso de un efecto cuyo único productor
pendiente es él mismo, o el residuo):

```
size := longitud_fisica(artefacto)
size == offset_inicial                                            -> NOT_APPLIED
size >= offset_final_esperado
    ∧ sha256(bytes[offset_inicial:offset_final_esperado]) == payload_sha256
    ∧ TODOS los bytes [offset_final_esperado:size] quedan EXPLICADOS EXACTAMENTE por efectos
      posteriores de la MISMA U (por `effect_seq`) o por efectos ya `APPLIED` de la misma U          -> APPLIED
    ∧ si hay bytes [offset_final_esperado:size] NO explicados                              -> UNDECIDABLE
offset_inicial < size < offset_final_esperado,
  o sha256 distinto en la ventana                                 -> CORRUPTION / RECOVERY_REQUIRED
size < offset_inicial                                             -> CORRUPTION / RECOVERY_REQUIRED
```

**Regla dura (N10).** `size > offset_final_esperado` con ventana coincidente **no** es `APPLIED`
cuando los bytes extra **no** se explican exactamente por efectos posteriores de la MISMA U: es
`UNDECIDABLE`. Sólo cuando **todos** los bytes hasta EOF quedan explicados por effects posteriores (o
por efectos ya `APPLIED` de la misma U) se declara `APPLIED` — y entonces se avanza el cursor al
efecto siguiente en `effect_seq`. **Nunca**: «ventana coincidente + bytes extra inexplicados ⇒
`APPLIED`». La única autoridad de esta decisión es `atribuir_tail` (NK11.4-bis B); no existe aquí
una segunda regla.

**`APPEND_BACKED` (FORMA B, `RESIDUO_NO_REPLAYABLE_R1_05_104`) — clasificador PROPIO.** La FORMA B
**no tiene** `bytes_len`, `payload_sha256`, `offset_final_esperado` ni `bytes_canonicos_hex`
(NK1.6 FORMA B): usar el algoritmo de la FORMA A sobre ella es un defecto. Con la evidencia durable
que **sí** existe (`artefacto`, `offset_inicial`) y el disco **actual**:

```
clasificar_residuo104(e):
  size := longitud_fisica(e.prueba.artefacto)          # fail-closed ante stat no resoluble
  size == e.prueba.offset_inicial                      -> NOT_APPLIED   (no hay crecimiento NI mutación)
  size  < e.prueba.offset_inicial                      -> UNDECIDABLE   (truncación: el artefacto no
                                                                         puede ser el que medimos)
  size  > e.prueba.offset_inicial                      -> UNDECIDABLE   (crecimiento: puede ser Nuestro
                                                                         efecto, de un tercero, o parcial)
  error de lectura/medida (permisos, E/S, no regular)  -> UNDECIDABLE   (fail-closed)
```

Reglas duras del residuo:

1. **El residuo NUNCA clasifica `APPLIED`.** No tiene los bytes ni el hash del contenido: no puede
   demostrar que lo escrito sea **exactamente** su efecto. **Prohibido** clasificarlo `APPLIED` por
   «la ventana parece coincidir», y **prohibido** clasificarlo `APPLIED` sin evidencia exacta.
2. **`size > offset_inicial` NO es corrupción ni `NOT_APPLIED`: es `UNDECIDABLE`** —y con ello,
   por la tabla de NK6, `RECOVERY_REQUIRED` con cero escrituras—. **Nunca** aborto limpio en esa
   fila: la cláusula (3) de NK13 exige `NOT_APPLIED` **demostrable**, y un crecimiento no lo es.
3. **`size < offset_inicial` ⇒ `UNDECIDABLE` / fallo de integridad del contrato** (el artefacto no
   puede ser el que se midió): `RECOVERY_REQUIRED`, cero escrituras. **Nunca** aborto limpio.
4. **`NOT_APPLIED` ⇒ la fila del residuo de NK6**: aborto limpio de la unidad **sólo** si
   `aborto_limpio_permitido(U)` completo (NK13); si no, `RECOVERY_REQUIRED`.
5. **`UNDECIDABLE` ⇒ fail-closed** (NK6): `RECOVERY_REQUIRED`, cero escrituras, cero replay.
6. **Nunca replay** (N17/NK6.3): el residuo no es `replayable` en ninguna rama y **nunca** se
   re-despacha.
7. **Un disco ⇒ una acción:** la fila se decide por `size` **medido**, no por `estado` cacheado
   (N10; `estado == "NOT_APPLIED"` no autoriza nada).
8. **Sin delegación al PLAN.** Ninguna de estas cuatro filas se decide por una capacidad del
   implementador: son consecuencia directa del criterio objetivo de NK1.6.

**`CREATE_BACKED`.**

```
ruta no existe                                                    -> NOT_APPLIED
ruta existe ∧ sha256(contenido) == contenido_sha256 ∧ bytes == cabecera_bytes_hex  -> APPLIED
ruta existe ∧ parcial/truncada                                    -> UNDECIDABLE / RECOVERY_REQUIRED
ruta existe ∧ divergente                                          -> INTEGRITY_ERROR / RECOVERY_REQUIRED
```

**La clase cubre todas las escrituras del árbol auditadas.** Lo que no es append ni crear ni evento es
**reescritura atómica**, y en el protocolo **sólo `M` y `U`** se reescriben, por el propio protocolo,
no por operaciones de unidad. `combates/activo.json` es una referencia replayable por `reparar`, así
que su efecto va dentro de una suboperación `EVENT_BACKED` por la `referencia` del pendiente y no
necesita prueba propia. Si en R1-06 aparece un artefacto reescrito por una operación de unidad, se
añade **entonces** `REWRITE_BACKED`.

---

## NK6 — Acción de recuperación (tabla única y algoritmo único)

`NOT_APPLIED` tiene **un único** significado: **«el efecto no ocurrió»**. **No** es «éxito terminal»,
**no** es «omitir y seguir» y **no** es «commit parcial». Toda sección que hable de recuperación
**referencia esta tabla**.

| clasificación | contexto | **acción única** |
|---|---|---|
| **`APPLIED`** | cualquier caso | **no** re-ejecutar; persistir `APPLIED` si `U` no lo refleja; continuar |
| **`NOT_APPLIED`** | efecto con INTENT durable que resulta **re-despachable** (`modo_replay == "REPLAYABLE"`, sobre completo), unidad viva | **RE-ADJUDICAR PRIMERO** contra el disco AHORA; **sólo si** sigue `NOT_APPLIED` ⇒ ejecutar **exactamente** el `replay_envelope`; **RE-ADJUDICAR** otra vez y persistir el `estado` durable |
| **`NOT_APPLIED`** | efecto con INTENT durable **no replayable** (`modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"`) | **aborto limpio de la UNIDAD** (NK13) si `aborto_limpio_permitido(U)`; si no, `RECOVERY_REQUIRED` con el efecto señalado. **Nunca** «reintentar y verás». **Nunca** se infiere de la ausencia del sobre: un sobre `REPLAYABLE` incompleto o ausente es **`INVALID` (corrupción)**, no esta fila |
| **`NOT_APPLIED`** | **tras el replay**: la prueba sigue mostrando ausencia | **no** se puede PREPARAR: `RECOVERY_REQUIRED` |
| **`UNDECIDABLE`** | cualquier caso | **fail-closed**: `RECOVERY_REQUIRED`, cero escrituras |

**La PRUEBA decide antes de que se ejecute nada.** El `estado` durable de `U` es una **caché**, no una
autorización: `estado == "NOT_APPLIED"` **no** autoriza por sí solo una segunda escritura.

### NK6.1 — `RECOVER_EFFECT(effect)` — algoritmo único (SG-3)

```
RECOVER_EFFECT(U, effect):
 1. adjudicar la prueba del efecto contra el disco AHORA          # PRIMERO, SIEMPRE
      · APPLIED      -> si `U` no lo refleja, PUBLICAR_EFECTO_APLICADO (NK7.3): persistir
                        `estado := "APPLIED"` JUNTO con la frontera avanzada del fold (S/N/E) en UNA
                        escritura atómica; NO hay replay; return. **Nunca** un `APPLIED` aislado con
                        frontera stale (C-8).
      · UNDECIDABLE  -> RECOVERY_REQUIRED / fail-closed, cero escrituras; return
      · NOT_APPLIED  -> ir a (2)
 2. ramificar por `effect.replay_envelope.modo_replay`:
    IF `modo_replay == "REPLAYABLE"`:
       2a. ejecutar EXACTAMENTE el `replay_envelope`
           (mismos bytes / mismo event_id / mismo binding)
       2b. RE-ADJUDICAR la prueba y persistir el `estado` durable en `U`:
             · APPLIED      -> seguir; sólo `APPLIED` puede progresar hacia PREPARE
             · NOT_APPLIED  -> no se puede PREPARAR: RECOVERY_REQUIRED (o el retry del contrato)
             · UNDECIDABLE  -> RECOVERY_REQUIRED, fail-closed
    IF `modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"`:
       2c. NO replayar. La adjudicación de (1) usa el clasificador PROPIO del residuo (NK5.1):
             · NOT_APPLIED (artefacto sin crecimiento NI mutación) + `aborto_limpio_permitido(U)`
                           -> aborto limpio de la UNIDAD (NK13): unlink U + fsync(dir), sin COMMIT
             · NOT_APPLIED  y predicado NO elegible -> RECOVERY_REQUIRED, cero escrituras
             · UNDECIDABLE  (crecimiento, truncación o medida no resoluble) -> RECOVERY_REQUIRED,
                              fail-closed, cero escrituras. **Nunca** aborto limpio
    ELSE:                                  # modo_replay ausente o fuera del enum
       2d. INVALID (corrupción, fail-closed) -> RECOVERY_REQUIRED
```

**Ninguna otra ruta.** **Prohibido** el orden «leer `estado == NOT_APPLIED` ⇒ ejecutar el sobre» sin
el paso 1: es exactamente la ventana de crash «replay correcto ⇒ corte antes del `fsync` de la
re-adjudicación ⇒ reinicio» y produce una **segunda** ejecución del efecto (doble apéndice, doble
recreación, doble despacho). **Un solo algoritmo**, sin variante por clase de unidad, y **ninguna**
otra sección declara otro orden.

**La adjudicación (1) y el replay (2a) usan SIEMPRE el target de la prueba y del sobre, que son el
MISMO por N1/N12 (NK1.5-ter):** se clasifica `prueba.artefacto`/`prueba.ruta` y se escribe
`replay_envelope.target_fisico`. Un `U` cuyo binding no cierra **no llega aquí** (INVALID, NK1.5-ter
regla 4): no existe la fila «probar A, replayar B».

**Un `estado` durable `NOT_APPLIED` NUNCA autoriza un replay sin adjudicación fresca.**

### NK6.2 — Transición durable obligatoria tras el replay

El replay **no** termina el caso: termina en **re-adjudicación** y, si la prueba ahora demuestra el
efecto, en la **persistencia durable** de `estado := "APPLIED"` en el `EfectoPersistido` de su dueño,
en la **misma** forma serializada de `U`. Sin ese paso, `U` seguiría diciendo `NOT_APPLIED` sobre un
efecto ya escrito, y el siguiente arranque lo volvería a re-ejecutar (**duplicación**).

**Crash DESPUÉS del replay y ANTES de persistir `APPLIED`.** `U` dice `NOT_APPLIED`, el replay ya
produjo el efecto y un corte llega antes del `fsync` de la re-adjudicación. **Prohibido** re-ejecutar
a ciegas: al reiniciar se **re-adjudica la prueba PRIMERO**; la prueba ya muestra el efecto ⇒
`APPLIED` y **ningún segundo replay**. El estado durable viejo **no** autoriza una segunda escritura:
la prueba es el juez y el estado es su caché.

### NK6.3 — `replayable(efecto)`

Un efecto es `replayable` **si y sólo si** su `EfectoPersistido.replay_envelope.modo_replay ==
"REPLAYABLE"` **y** ese sobre es completo y válido para su clase. Con él la re-ejecución es
determinista. Si `modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"` el efecto es el **residuo
declarado** de R1-05-104 y **nunca** es replayable. **Un sobre ausente o un sobre `REPLAYABLE`
incompleto NO es residuo: es `INVALID` (corrupción)** — no llega a la tabla de NK6, fail-closed.

### NK6.4 — Gate de `PREPARE` (condiciones duras e independientes)

`PREPARE` —y con él la transición `CLASE-A → CLASE-B`— es legal **sólo** si se cumplen **las cuatro**
condiciones:

```
PREPARE_LEGAL(U)
  ⇔  (A) U.fase_ejecucion == COMPLETA            # el productor de cierre PUBLICÓ la fase terminal
                                                 #   (NK3-bis/NK3-ter); equivalente a
                                                 #   ejecucion_completa(U) == true
  ∧  (B) TODOS los EfectoPersistido de U están APPLIED   # los inscritos, adjudicados ahora
  ∧  (C) los invariantes vigentes de U se cumplen ahora (validar_U ⇒ VÁLIDO/CLASE_A)
  ∧  (D) las fronteras son EXACTAS (`U.sesion_objetivo_frontier == frontier_objetivo_esperado(U)`,
         NK7.4/N20) y los bindings son válidos (NK1.5-ter)
```

1. **(A) es una condición DURA e independiente de (B).** «Todos los **inscritos** están `APPLIED`»
   **no** prueba que la unidad **terminara de inscribir** sus efectos obligatorios: un `NORMAL` que
   publicó `S.user` `APPLIED` y cayó **antes** de inscribir `S.assistant` está en fase `PRODUCIENDO`
   (nunca `COMPLETA`) ⇒ **no** hay `PREPARE`. Completitud **no** se infiere de `len(efectos)`, ni de
   `effects_enrolled`, ni de «todos los actualmente registrados están `APPLIED`»: se **deriva** de la
   fase.
2. **La fase la publica un productor, nunca un validador ni un recuperador.** Sólo el productor
   normativo de cierre de la clase (NK3-bis/NK3-ter) publica `fase_ejecucion := COMPLETA`; `validar_U`
   **no** lo calcula, y la recuperación **no** lo inventa: recuperar efectos `APPLIED` **no** completa
   la unidad (NK8.3 paso 4).
3. **Con (A) verdadero y algún efecto en `INTENT`/`NOT_APPLIED`/`UNDECIDABLE`** no se construye
   `TARGET` ni `commit_event` y no se escribe `M`: se aplica la acción de la tabla de NK6 (replay
   exacto + re-adjudicación, aborto de la unidad entera, o `RECOVERY_REQUIRED`). **No existe** el
   commit parcial.
4. **(A) falso ⇒ NO `PREPARE` en NINGUNA clase**, ni siquiera cuando el trabajo restante «parece
   innecesario» (p. ej. una transición sin eventos mecánicos): la decisión de que no falta nada es
   del productor de cierre, que es el único que conoce el contrato de su clase.
5. **(A) y (B) se publican en escrituras separadas**, cada una atómica: la fase puede ser `COMPLETA`
   con efectos aún no adjudicados (crash entre ambas), y eso es una recuperación normal (NK8.3), **no**
   una forma inválida. La forma **inválida** es `PREPARED` con algún efecto no-`APPLIED` (NK12.2
   e-bis) o `PREPARE` con `fase_ejecucion != COMPLETA`.

---

## NK7 — Fronteras de sesión (SG-4)

`SessionFrontier` está definido en NK1.3. Aquí se fija **cuándo existe cada frontera** y **quién la
hace avanzar**.

### NK7.1 — Existencia por tipo × fase (tabla ÚNICA)

Cuatro conceptos que **no** se confunden, cada uno con **dueño serializado**:

| concepto | dónde vive en `U` | qué significa |
|---|---|---|
| (i) sesión **predecesora** | `sesion_predecesora_id` | la sesión que `M` declaraba en el BEGIN; puede **no existir** (bootstrap) |
| (ii) frontera **predecesora** | `sesion_predecesora_frontier` | la frontera **medida** del stream predecesor; `null` ⇔ (i) es `null` |
| (iii) sesión **objetivo** | `sesion_objetivo_id` | el ID **PLANIFICADO** de la sesión que la unidad deja activa. Un ID **no** es una frontera |
| (iv) frontera **objetivo** | `sesion_objetivo_frontier` | la frontera **MATERIALIZADA** del stream objetivo |

`fronteras_iniciales` **no** es el dueño de (iv): es la fotografía del BEGIN, y en una rotación **sólo**
contiene la frontera de (ii).

| `tipo_unidad` | fase serializada | `sesion_predecesora_id` | `sesion_predecesora_frontier` | `sesion_objetivo_id` | `sesion_objetivo_frontier` |
|---|---|---|---|---|---|
| `NORMAL`, `TOOL`, `CONTROL_CIERRE` | `CLASE-A` o `CLASE-B` — **sin rotación** | **PRESENTE** (== `M.sesion_id`) | **PRESENTE** (de `M`/`fronteras_iniciales`) | **PRESENTE**, == predecesora (mismo `session_id`) | **PRESENTE** desde el BEGIN; **mismo stream** que el predecesor; **nunca** `null` |
| `CONTROL_NUEVA` | `CLASE-A`, **antes** de que la `CREATE_BACKED` del objetivo esté `APPLIED` | **PRESENTE** (== `M.sesion_id`) | **PRESENTE** | **PRESENTE** = id **planificado** (su ruta/bytes viven en `efecto.prueba`) | **AUSENTE** (`null`); su ausencia **no** es error |
| `CONTROL_NUEVA` | `CLASE-A` **desde** que la `CREATE_BACKED` está `APPLIED` | **PRESENTE** (sin cambio) | **PRESENTE** (sin cambio) | **PRESENTE**, el mismo ID de la prueba | **PRESENTE**, atada a `sesion_objetivo_id`; `byte_offset` = frontera física **actual** del stream objetivo |
| `CONTROL_NUEVA` | `CLASE-B` (`PREPARED`) | **PRESENTE** | **PRESENTE** | **PRESENTE** | **PRESENTE obligatoriamente** |
| `CONTROL_BOOTSTRAP` | `CLASE-A`, **antes** de que la `CREATE_BACKED` esté `APPLIED` | **AUSENTE / `null`** (no hay `M`) | **AUSENTE / `null`** | **PRESENTE** = id **planificado** | **AUSENTE** (`null`); su ausencia **no** es error |
| `CONTROL_BOOTSTRAP` | `CLASE-A` **desde** que la `CREATE_BACKED` está `APPLIED` | **AUSENTE / `null`** | **AUSENTE / `null`** | **PRESENTE**, el mismo ID | **PRESENTE**, con la frontera física actual |
| `CONTROL_BOOTSTRAP` | `CLASE-B` (`PREPARED`) | **AUSENTE / `null`** | **AUSENTE / `null`** | **PRESENTE** | **PRESENTE obligatoriamente** |

**Reglas duras.**

1. **`NORMAL`/`TOOL`/`CONTROL_CIERRE`:** los dos frontier **coinciden** con el mismo `session_id`;
   falta uno ⇒ `INVALID`. `sesion_objetivo_id == sesion_predecesora_id`. **Ninguno** puede ser `null`,
   y **desde el BEGIN**: `sesion_objetivo_frontier` **nace igual** a `sesion_predecesora_frontier` y
   **nunca** pasa por `null`. Su `byte_offset` es la frontera **medida** de ese stream (la del BEGIN,
   `F`) y **puede exceder la longitud de la cabecera** si ya hay registros: **nunca** se exige
   `byte_offset == len(cabecera)` aquí.
2. **`CONTROL_NUEVA` antes de la `CREATE_BACKED` `APPLIED`:** la frontera objetivo **no existe** y su
   ausencia **no** es error; lo que **sí** debe estar es el `sesion_objetivo_id` planificado dentro de
   `efecto.prueba`. Un frontier objetivo presente antes de la creación ⇒ `INVALID`.
3. **`CONTROL_NUEVA` desde la `CREATE_BACKED` `APPLIED`:** el frontier objetivo **debe** existir,
   atado **exactamente** a `sesion_objetivo_id`. Su `byte_offset` inicial es la frontera física de la
   sesión recién creada **medida post-`fsync` de su cabecera** (en ese instante = longitud real de la
   cabecera); **desde entonces avanza con los efectos legítimos**, de modo que `PREPARED` exige la
   frontera confirmada **actual** (que puede ser ≥ la cabecera). **No** se le aplica el offset del
   predecesor y **no** se congela en la cabecera.
4. **`TARGET` (`PREPARED`) de `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`:** `sesion_objetivo_frontier` es
   **obligatoria**; `TARGET.sesion_id = sesion_objetivo_id` y `TARGET.sesion_bytes_confirmados` = el
   `byte_offset` de **ese** frontier. **Nunca** el offset del predecesor ni de `fronteras_iniciales`.
5. **`CONTROL_BOOTSTRAP`:** el predecesor es legalmente `null`/AUSENTE en **TODAS** las fases.
   `validar_U` **acepta** esa ausencia y **nunca** la convierte en una frontera ficticia de longitud
   `0`, ni el BEGIN construye una frontera de predecesor inexistente. En `PREPARED` el objetivo es
   obligatorio.
6. **La fase se decide por el discriminante de `U`** (`CLASE-A`/`CLASE-B`) **más** la adjudicación de
   la `CREATE_BACKED` del objetivo; nunca por heurística, `mtime` ni «¿existe el fichero?». Una vez
   que la frontera objetivo existe, `sesion_objetivo_id` es **el mismo** en todas las fases.
7. **Un solo veredicto por disco.** Para un disco dado, exactamente **una** fila aplica. Si dos filas
   podrían aplicar, `validar_U` devuelve `INVALID` (no elige).
8. **Una frontera se identifica por su `session_id`, no por su posición.** `validar_U` compara
   `sesion_predecesora_frontier.session_id == sesion_predecesora_id` y
   `sesion_objetivo_frontier.session_id == sesion_objetivo_id`.

### NK7.2 — Fronteras de `E`, `N` y cobertura contigua

```
cubierto(artefacto, desde, hasta) :=
    concatenación de ventanas DISJUNTAS y CONTIGUAS, cada una probada por
      (i) una operación/suboperación APPLIED de ESTA unidad, o
      (ii) la frontera confirmada del predecesor (`U.prueba_manifest`) + el `commit_event`
    · E : desde `prueba_manifest.evento_confirmado_id` (o inicio) hasta `e_tail`; el estado confirmado
          de `E` es `ConfirmedEventAnchor` (NK1.3 regla 1-bis): el **prefijo pre-commit**
          `bytes(E)[0:eventos_byte_offset]` (verificado contra `eventos_prefix_sha256`) **más** el
          evento de commit canónico que empieza en `eventos_byte_offset` con `id ==
          evento_confirmado_id`, verificado contra `M` (N37). **No** se exige `len(E) ==
          eventos_byte_offset`: tras el commit, `len(E) >= O + len(evento de commit)`, y cualquier
          cola posterior es de una `U` posterior (NK11.4-bis B)
    · S : desde `U.sesion_objetivo_frontier` — SIEMPRE el stream OBJETIVO, nunca
          `sesion_predecesora_frontier` — hasta `longitud_fisica(S)`
    · N : desde `U.fronteras_iniciales.narrativa_bytes` hasta `longitud_fisica(N)`
    · PREPARED: `sesion_objetivo_frontier` es obligatoria en toda unidad que crea/cambia de sesión
cualquier byte NO explicado, o cualquier evento VÁLIDO NO reclamado  ->  NO CUBIERTO
    -> COMMIT BLOQUEADO: INVALID/UNDECIDABLE + RECOVERY_REQUIRED, cero escrituras
```

La frontera de `S` que esta fórmula consume es **exactamente** `frontier_objetivo_esperado(U)`
(NK7.4): cobertura contigua y frontera objetivo son la **misma** magnitud, no dos.

**Cola ajena:** un byte apendado por un tercero fuera de las ventanas de la unidad ⇒ **no cubierto** ⇒
bloquear. **Reconstrucción de contexto:** `contexto_de_unidad` es la única receta; usa los
`SessionFrontier` y las ventanas de esta regla, y ningún consumidor de contexto lee `S`/`N` por otro
camino.

**`contexto_de_unidad` usa EXCLUSIVAMENTE estado CONFIRMADO (SK-9, D17).** Sus entradas son: el
`EstadoPartida` confirmado (`M`); las fronteras confirmadas; los efectos **`APPLIED`** pertinentes (sus
ventanas selladas); la escena/destino **confirmados** cuando aplica; y los resultados **confirmados**.
**Nunca**: un efecto `INTENT`, `NOT_APPLIED` o `UNDECIDABLE`; una cola física no confirmada (`S`/`N`
más allá de la frontera confirmada); ni una `bitacora.md` obsoleta (NK8.4bis: no es autoridad ni fuente
de contexto).

```
contexto_de_unidad(c, M, U) :=
    S_bytes_conf := S[:M.sesion_bytes_confirmados]          # prefijo confirmado
    N_bytes_conf := N[:M.narrativa_bytes_confirmados]
    E_conf       := bytes(E)[0 : M.eventos_byte_offset]     # prefijo PRE-COMMIT confirmado (huella)
                    # el estado confirmado de E es ConfirmedEventAnchor (NK1.3 r.1-bis): este prefijo
                    # MÁS el evento de commit C que empieza en O con C.id == evento_confirmado_id
                    # (verificado contra M). `eventos_byte_offset` es el INICIO del commit event, NO el
                    # EOF: `len(E)` puede ser mayor (el propio C, y/o la cola de una U posterior).
    ventanas     := ventanas_contexto(U)                    # abajo: SÓLO campos existentes
    contexto     := decodificar(S_bytes_conf ‖ ventanas_S en orden)
                    ‖ decodificar(N_bytes_conf ‖ ventanas_N en orden)
                    ‖ eventos(E_conf) ‖ bloque de contexto operativo (combates activos)

ventanas_contexto(U) -> list[ventana]      # cada ventana: (arquetipo, artefacto, bytes canónicos)
  # Los efectos viven SIEMPRE en `efecto` del dueño (Operacion.efecto o Suboperacion.efecto):
  # NO existe `Operacion.estado` ni `Operacion.prueba` (NK1.8). Se itera `efecto`.
  # TODO orden entre efectos usa `effect_seq` (NK1.5-bis-2), NUNCA operation_seq/subop_seq entre sí.
  1. unitarios := para cada dueño d ∈ (U.operaciones ∪ U.suboperaciones) con d.efecto != None
                  y d.efecto.estado == "APPLIED", ordenados por d.efecto.effect_seq:
                    si d.efecto.clase == "APPEND_BACKED"
                       ∧ d.efecto.replay_envelope.modo_replay == "REPLAYABLE"
                       ∧ d.efecto.prueba.artefacto ∈ {S del objetivo, N}:
                         ventana(artefacto := d.efecto.prueba.artefacto,
                                 bytes := d.efecto.prueba.bytes_canonicos_hex)
                    # un efecto APPLIED de OTRAS rutas (subop CREATE_BACKED de sesión, EVENT_BACKED
                    # de dominio, residuo 104) NO aporta bytes a S/N: no es una ventana de stream.
  2. escenas := para cada s ∈ U.suboperaciones con s.nombre == "escena.transicionar"
                  ∧ s.efecto.estado == "APPLIED" ∧ s.efecto.escena_destino_normalizada != None,
                  ordenadas por s.efecto.effect_seq:
                    (artefacto := s.efecto.prueba.artefacto, bytes := s.efecto.prueba.bytes_canonicos_hex)
  3. resultado := unitarios ∪ escenas, SIN duplicados: si el dueño de una escena ya aparece en
                  `unitarios` (es el mismo `EfectoPersistido`), se cuenta UNA vez por su `effect_seq`.
```

Reglas duras de la reconstrucción de contexto (SK-9):

1. **Sólo campos que existen.** La iteración es sobre `dueño.efecto.estado` y `dueño.efecto.prueba`.
   **Prohibido** iterar `Operacion.estado`, `Operacion.prueba`, `Operacion.clase` o cualquier campo
   de efecto **fuera de `efecto`** (esos campos no existen y su lectura es el defecto corregido
   aquí). Un `U` con campos de efecto paralelos ⇒ `INVALID` (NK12.2 f.1).
2. **La escena APPLIED está DENTRO del contexto.** Una suboperación `escena.transicionar` `APPLIED`
   aporta su ventana de `N` **y** su destino estructurado `escena_destino_normalizada` (el paso 2
   garantiza que la ventana de la escena no se pierde por no ser un efecto de nivel de operación);
   omitirla dejaría fuera del contexto una escena confirmada.
3. **Ventana tomada de los bytes sellados en `U`**, nunca del fichero; el recorte por frontera es por
   **bytes**.
4. **Orden por `effect_seq` del efecto** (NK1.5-bis-2), nunca por `operation_seq`/`subop_seq` entre
dominios, ni por posición física ni por `timestamp`.
5. **Un efecto `INTENT`/`NOT_APPLIED`/`UNDECIDABLE` no aporta contexto.** El contexto **no** observa
   intenciones ni colas no confirmadas de `S`/`N`.
6. **Es la ÚNICA receta** (resumen y cierre de sesión usan la misma); cualquier segundo camino que
   lea `S`/`N` «hasta `st_size`» es una violación de N9/N16.

### NK7.3 — `PUBLICAR_EFECTO_APLICADO`: publicación ATÓMICA de `APPLIED`+frontera (SG-4, C-8)

Hay **una sola** operación normativa que publica un efecto como `APPLIED` junto con su frontera
avanzada: `PUBLICAR_EFECTO_APLICADO(U, efecto, evidencia_fisica)`. Vale **tanto** para el camino de
ejecución (`NORMAL`/`TOOL`) **como** para la **recuperación** (`RECOVER_EFFECT`). **No hay dos caminos

de actualización.**

```
PUBLICAR_EFECTO_APLICADO(U, efecto, evidencia_fisica):
 1. fsync del artefacto afectado                       # la frontera se mide DESPUÉS del fsync
 2. RE-ADJUDICAR la prueba del efecto (NK5/NK6)         # la clasificación decide, no el llamador
        · NO APPLIED -> NO se publica APPLIED (rama igual a NK5.1: CORRUPTION/UNDECIDABLE/NOT_APPLIED)
 3. si sale APPLIED, construir EN MEMORIA el siguiente snapshot de U con, JUNTAS, TODAS las
    actualizaciones coherentes que el efecto provoque:
        · efecto.estado := "APPLIED"
        · SI el efecto toca el stream OBJETIVO (S):
              sesion_objetivo_frontier := frontier_objetivo_esperado(U con el efecto ya APPLIED)
                  # NO se copia `frontier_medida` a ciegas: se publica el valor que el FOLD de
                  # NK7.4 demuestra; incluye byte_offset Y prefix_sha256 NUEVOS (NK1.3 regla 3).
        · SI el efecto toca N: la frontera confirmada de N avanza en la MISMA snapshot
              (narrativa_bytes/prefix_sha256 del fold de N), cuando corresponda al COMMIT.
        · SI el efecto toca E: el par eventos_byte_offset/eventos_prefix_sha256 avanza en la MISMA
              snapshot SOLO cuando el efecto es un APPEND pre-commit de ESTA unidad (es decir, bytes
              que quedan ANTES del evento de commit de la unidad); el evento de commit en sí **no**
              forma parte del prefijo y **no** modifica `eventos_prefix_sha256` (NK1.3 r.1-bis)
        · cualquier campo derivado obligatorio (effect_seq, fase, etc.)
 4. publicar ESE U en UNA sola escritura atómica durable
```

**Regla dura de recuperación (C-8).** La recuperación **NO** puede publicar `effect.estado := APPLIED`
dejando una frontera requerida **stale**. Si el efecto mueve una frontera (objetivo/N/E), la
re-adjudicación `APPLIED` en `RECOVER_EFFECT` (NK6.1) publica **exactamente** el mismo snapshot
atómico que el camino de ejecución: `APPLIED` **y** la frontera del fold, **juntos**. Un `U` con
`APPLIED` y frontera obsoleta es `INVALID` (NK7.4 regla 2 / C13): republicarlo por una vía separada
es un defecto.

**Reglas duras.**

1. **`APPLIED` y la frontera objetivo avanzada se publican JUNTOS**, en **una** escritura atómica.
   Dos publicaciones dejarían a un corte el estado «`APPLIED` + frontera objetivo requerida obsoleta»,
   forma que `validar_U` rechaza.
2. **Para `APPEND_BACKED` replayable**, la frontera objetivo esperada **normalmente** deriva de
   `offset_final_esperado` si ésa es la magnitud autorizada por la prueba (es la frontera del stream
   tras escribir exactamente esos bytes).
3. **Sólo se publica la frontera OBJETIVO desde un efecto del stream OBJETIVO.** Un `APPEND_BACKED`
   `APPLIED` sobre `N` publica `N` (no toca `sesion_objetivo_frontier`) y participa en la cobertura
   contigua de `N` (NK7.2).
4. **Crash ANTES de la publicación:** `U` puede seguir mostrando el efecto no-`APPLIED` y/o la
   frontera obsoleta; la recuperación re-adjudica y **reconstruye** la frontera (paso 2).
5. **Crash DESPUÉS de la publicación:** `APPLIED` y la frontera avanzada existen **juntas**.
6. **Ningún productor canónico puede publicar `APPLIED` con la frontera objetivo requerida
   obsoleta.** La regla del «fresh header» (frontera inicial = longitud de la cabecera) aplica **sólo**
   en el instante de la `CREATE_BACKED` inicial (NK12.4); desde entonces la frontera **avanza** con
   cada efecto legítimo `APPLIED` sobre el stream objetivo.
7. **La frontera objetivo de una unidad sin rotación también avanza** con los efectos legítimos
   `APPLIED` sobre ese stream (es el mismo stream que el predecesor).

### NK7.4 — `frontier_objetivo_esperado(U)`: la frontera objetivo es un FOLD de los `APPLIED`

**El problema que esta sección cierra.** Dos reglas incompatibles a la vez: «el productor **avanza**
la frontera objetivo con cada efecto `APPLIED`» (NK7.3) y «sin rotación el `byte_offset` de la
frontera objetivo **coincide exactamente** con la del predecesor» (validación de roles). Tras el
**primer** append legítimo las dos no pueden ser verdaderas. La corrección **no** es «objetivo ==
predecesor siempre»: es que la frontera objetivo **parte** del predecesor y representa **exactamente
la frontera confirmada** tras los efectos `APPLIED` de la unidad sobre ese stream.

```
frontier_objetivo_esperado(U) -> SessionFrontier | None
  # CASO 1 — ROTACIÓN (CONTROL_NUEVA/CONTROL_BOOTSTRAP): el objetivo NACE con la CREATE_BACKED
  si U.tipo_unidad IN {CONTROL_NUEVA, CONTROL_BOOTSTRAP}:
      create := el efecto CREATE_BACKED del objetivo dentro de U (Operacion.efecto o Suboperacion.efecto,
                con prueba.id_esperado == U.sesion_objetivo_id)
      si create == None ∨ create.estado != "APPLIED":
          RETURN None                       # antes de la creación: ausencia LEGAL (NK7.1)
      # RAMA EJECUTABLE (no un comentario): el BASE es la frontera inicial DERIVADA del CREATE
      base := ConfirmedPrefix(              # NK11.4-ter FRONTIER INITIALIZATION
                  artifact identity = U.sesion_objetivo_id,
                  ruta_relativa     = create.prueba.ruta,
                  byte_offset       = len(bytes(create.prueba.cabecera_bytes_hex)),
                  prefix_sha256     = sha256(bytes(create.prueba.cabecera_bytes_hex)),
                  sha256_cabecera   = sha256(bytes(create.prueba.cabecera_bytes_hex)),
                  rol               = "sesion_objetivo")
      objetivo := base
      # desde aquí, el MISMO fold avanza la frontera con los APPEND_BACKED REPLAYABLE APPLIED
      # sobre el stream objetivo (paso común de abajo).
  # CASO 2 — SIN ROTACIÓN (NORMAL/TOOL/CONTROL_CIERRE): mismo stream que el predecesor
  sino:
      base := U.sesion_predecesora_frontier     # = frontera MEDIDA del BEGIN (`F`),
                                                #   == U.fronteras_iniciales.sesion_predecesora
      si base == None: RETURN None              # imposible sin rotación (INVALID, NK7.1 regla 1)
      objetivo := base
  # PASO COMÚN — recorrido EN ORDEN TOTAL por `effect_seq` (NK1.5-bis-2), SÓLO efectos APPLIED del objetivo
  para cada d ∈ (U.operaciones ∪ U.suboperaciones) con d.efecto != None
        ordenados por d.efecto.effect_seq:
      e := d.efecto
      si e == None ∨ e.estado != "APPLIED": continue
      si e.clase != "APPEND_BACKED": continue      # CREATE_BACKED fija la frontera en su propio
                                                   #   momento (arriba), EVENT_BACKED no toca S
      si e.artefacto_efectivo != <stream objetivo de U>: continue   # N u otra ruta: no toca esto
      objetivo := SessionFrontier(session_id=U.sesion_objetivo_id,
                                  ruta_relativa=<la del objetivo>,
                                  byte_offset=<frontera DEMOSTRADA por e>,
                                  prefix_sha256=<sha256 de los bytes [0:byte_offset] del objetivo>,
                                  sha256_cabecera=<la del objetivo>,
                                  rol="sesion_objetivo")
      # "frontera DEMOSTRADA por e":
      #   · FORMA A (REPLAYABLE):  offset_final_esperado   (= offset_inicial + bytes_len);
      #                            su prefix_sha256 se deriva del prefijo confirmado + los bytes de e
      #   · FORMA B (residuo 104):  NO demuestra frontera ⇒ NO participa del fold (REGLA DURA 3)
  RETURN objetivo
```

**La rama de rotación es EJECUTABLE, no un comentario (G-2).** Tras crear la sesión objetivo y caer
**antes** de actualizar `U`, el fold **no** da `None`/ajeno: da la frontera inicial derivada de la
`CREATE_BACKED APPLIED` (NK11.4-ter). **Prohibido** dejar esa rama como comentario, `pass`, un `None`
residual o una nota de que «el mismo fold avanza»: debe existir una **asignación** que materialice
`base` desde la `CREATE_BACKED APPLIED`, con su `prefix_sha256` derivado de los bytes exactos de la
cabecera.

**Un solo fold, una sola magnitud (SK-2, D4).** El `byte_offset` resultante es `F + Σ bytes_len de
los APPEND_BACKED REPLAYABLE APPLIED sobre el stream objetivo`, en orden `effect_seq`.
`sha256_cabecera` es el de la cabeza del stream (invariante de la unidad). **La misma función** la usan
el productor (NK7.3), `validar_U` (NK12.2 f-bis.2), la cobertura contigua (NK7.2) y la recuperación.
**Prohibido** que cualquiera de los cuatro calcule una variante distinta: dos fronteras de `S` capaces
de divergir son el defecto que esta sección cierra.

**Reglas duras.**

1. **Es una función del `U` observado, no del disco.** No mide `longitud_fisica` de nadie: recorre
   efectos `APPLIED` y suma sus fronteras **demostradas**. Es **recomputable** por el validador, por
   la recuperación y por el productor, y da el **mismo** resultado (N2/N10).
2. **`validar_U` compara `U.sesion_objetivo_frontier == frontier_objetivo_esperado(U)`** —no
   `== ` la frontera predecesora salvo cuando el fold **aún no ha avanzado**:
   `NORMAL` recién abierto (`U` sin efectos `APPLIED`) ⇒ objetivo == predecesor ⇒ `VALID`;
   tras el append `APPLIED` (frontera `F+n`) ⇒ objetivo == `F+n` ⇒ `VALID`;
   `U` con un `APPLIED` que exige `F+n` pero con `sesion_objetivo_frontier.byte_offset == F`
   (frontera **obsoleta**) ⇒ **`INVALID`**.
3. **El residuo R1-05-104 no avanza el fold ni se lo exige.** La FORMA B no demuestra frontera
   (no tiene `offset_final_esperado`): un `APPEND_BACKED` residuo `APPLIED` **no** participa del fold,
   y el fold **no** puede exigirle un avance. Si la implementación necesitase derivarlo, tendría que
   sellar bytes —que es exactamente lo que R1-05-104 declara imposible—: **prohibido** inferirlo de
   `longitud_fisica`.
4. **Coherencia con el BEGIN.** El valor del fold en un `U` recién abierto es la frontera medida del
   BEGIN (`F`), que **puede exceder** la longitud de la cabecera si el stream ya tenía registros: esa
   igualdad con el predecesor **no** es «frontera == longitud de cabecera» (SF-2) y **no** se
   universaliza.
5. **La frontera objetivo nunca se toma de `fronteras_iniciales`** (que sólo contiene la del
   predecesor) en una rotación, ni de otro stream: `session_id` del fold == `U.sesion_objetivo_id`.
6. **Cobertura contigua y fold son la misma magnitud:** `cubierto(S, ...)` (NK7.2) recorre desde
   `frontier_objetivo_esperado(U)`, así que un `APPLIED` que avanza el fold **reduce** lo que queda
   por cubrir y un `APPLIED` ausente ⇒ byte no explicado ⇒ `COMMIT` bloqueado. **Prohibido** mantener
   dos fronteras de `S` (una «del productor» y otra «del validador») capaces de divergir.

---

## NK8 — Ciclo de vida de la unidad

```
BEGIN ──> OPEN (CLASE-A) ──> EXECUTE/RECOVER EFFECTS ──> PREPARE ──> PREPARED (CLASE-B)
               │                      │                        │
               │                      └── UNDECIDABLE ─┐        └── INVALID ──┐
               │                                      ▼                      ▼
               │                                 RECOVERY_REQUIRED      RECOVERY_REQUIRED
               │                                 (fuera del camino feliz) (fuera del camino feliz)
               └── aborto limpio de UNIDAD (NK13) ──> CLEANUP (unlink U)

PREPARED ──> PREDECESSOR ──> COMMIT ──> TARGET ──> CLEANUP
                 │                          ▲
                 └── TARGET (M ya == TARGET) ┘   # 0 despachos, sólo verificar y limpiar
```

`OPEN` = nombre de la versión serializada `CLASE-A`; `PREPARED` = `CLASE-B`. `INVALID` y
`RECOVERY_REQUIRED` están **fuera** del camino feliz y producen cero escrituras.

**Estados de la unidad (uno por disco, N10).** `OPEN` = `CLASE-A` **y** `fase_ejecucion != COMPLETA`
(equivalente a `ejecucion_completa(U) == false`); `EXECUTE/RECOVER` = `CLASE-A`, con efectos no
adjudicados; `PREPARED` = `CLASE-B` (exige `fase_ejecucion == COMPLETA` y todos los efectos `APPLIED`,
NK12.2 e-bis). **Un `CLASE-B` con la fase no terminal es INVALID (forma imposible), no un estado.**

**Regla única de recuperabilidad (N25; D de esta corrección).** Si el schema y los bindings de `U` son
coherentes **y** `fase_ejecucion` es una fase **legal no terminal** para su `tipo_unidad`, entonces `U`
es **`VALID` RECOVERABLE**: `fase_ejecucion` determina el siguiente trabajo lógico (N26/NK3-ter).
`INVALID` **solo** si **ningún productor canónico** puede haber producido ese estado durable. En
particular:

- `CLASE-A` + fase legal no terminal ⇒ **`VALID` RECOVERABLE** (estado **normal**: EXECUTE en curso).
- `CLASE-B` + fase no terminal ⇒ **`INVALID`** (imposible: `PREPARE` exige `COMPLETA`; ningún productor
  emite esa combinación).
- un efecto `INTENT`/`NOT_APPLIED`/`UNDECIDABLE` **no** es `INVALID` por sí solo (NK5).

**Mismo disco ⇒ UNA clasificación.** `validar_U`, C14/e-bis, las matrices, los oráculos y el camino de
recuperación usan **esta** regla: no existe una lectura que diga «recuperable» y otra que diga
`INVALID` para el mismo disco. La incompletitud de una unidad válida **nunca** es `INVALID`; y una
forma que ningún productor canónico puede emitir **siempre** es `INVALID`.

### NK8.1 — Requisitos de transición durable

| transición | requisito durable |
|---|---|
| `ADMISSION → BEGIN` | la admisión (NK11) devuelve `ADMITIDO`; cero escrituras hasta el BEGIN |
| `BEGIN → OPEN` | `U` `CLASE-A` publicada con `tmp + fsync + link + fsync(dir)`; **sólo tras el retorno con éxito** se permiten efectos. Un `U` truncado implica, por construcción, que no hay ningún efecto de esa unidad |
| `OPEN → EXECUTE` | cada efecto se inscribe **completo** (`INTENT` + prueba + sobre) en una escritura atómica **antes** de ejecutarse |
| `EXECUTE/RECOVER → PREPARE` | **`U.fase_ejecucion == COMPLETA`** (NK3-bis/NK3-ter) **Y** todos los efectos inscritos `APPLIED` (NK6.4). Se ejecuta `RECOVER_EFFECT` (NK6.1) sobre cada uno antes |
| `PREPARE → PREPARED` | **una** escritura atómica con las **tres** claves `commit_event*` (NK9.3). Es la **única** transición `CLASE-A → CLASE-B` |
| `PREPARED → PREDECESSOR/COMMIT_PENDIENTE/TARGET` | preflight (NK9.4) clasifica el disco |
| `PREDECESSOR → COMMIT` | **un** despacho de `turno.confirmar(target=TARGET, eventos=[commit_event])` |
| `COMMIT_PENDIENTE → TARGET` | R0-03 completa el append del **mismo** `commit_event` persistido; **cero** reconstrucción |
| `COMMIT → TARGET` | verificación: `M` == `TARGET` y `verificar_commit_event_confirmado(M, E)` (el commit event empieza exactamente en `M.eventos_byte_offset` con `id == M.evento_confirmado_id`) |
| `TARGET → CLEANUP` | `unlink U` + `fsync(dir)`; idempotente (`missing_ok`) |

### NK8.2 — BEGIN

```
begin(campaña_id, *, tipo_unidad, sesion_predecesora_id, sesion_objetivo_id) -> turno_tx_id
 1. admitir_unidad(campaña_id)                     # NK11.2. Si no ADMITIDO -> error, CERO escrituras
 2. tx := uuid4().hex                              # la identidad, no un reloj
 3. prueba_manifest := leer M AHORA y fijar su prueba (NK1.2)
      · M existe -> {existia:true, sha256, representacion: <campos de M>}
      · M ausente -> {existia:false, sha256: sha256_de_vacio, representacion: null}
 4. U := {version_schema:2, turno_tx_id:tx, tipo_unidad, campaña_id:c,
          sesion_predecesora_id, sesion_objetivo_id,
          sesion_predecesora_frontier:<paso 6>, sesion_objetivo_frontier:<paso 6-bis>,
          fase_ejecucion: <FASE INICIAL de NK3-ter para este tipo_unidad>,   # NUNCA COMPLETA
          effects_enrolled: 0,
          turno_base: M.turno (o 0 si M ausente), prueba_manifest,
          operaciones:[], suboperaciones:[], estado:"abierta"}
      # CLASE-A: las TRES claves commit_event* NO SE ESCRIBEN. Prohibido commit_event: null.
      # NO se persiste contador de ordinales de dominio: operation_seq/subop_seq se DERIVAN de
      # len(lista), base 0; `effects_enrolled` cuenta EFECTOS (no elementos) y arranca en 0.
      # NO se persiste `ejecucion_completa`: la completitud se DERIVA de la fase (NK1.3-quater).
 5. si tipo_unidad ∈ {"TOOL", "CONTROL_CIERRE", "CONTROL_BOOTSTRAP"}:
        U.clasificacion_storage := capturar_testigo(campaña_id, U)     # TestigoStorage del BEGIN
      # esquema y algoritmo: NK8.5. Se construye ANTES de publicar U y ANTES de cualquier efecto.
      # Obligatorio para toda unidad ELEGIBLE PARA ABORTO LIMPIO (TOOL, CONTROL_CIERRE, NK13) y para
      # el bootstrap: sin testigo, la cláusula (4.a) de NK13 sería inalcanzable.
 6. sesion_predecesora_frontier := SessionFrontier(...) | None
      # · si sesion_predecesora_id != null -> SessionFrontier(id=<id>, ruta=<canónica>,
      #        rol="sesion_predecesora", byte_offset=longitud_fisica(S))
      # · si sesion_predecesora_id == null -> NULL. PROHIBIDO fabricar una frontera ficticia con un
      #   id inexistente o un offset 0/null "porque en bootstrap no hay M".
    fronteras_iniciales := {evento_tail: último id físico de E (o None),
                            sesion_predecesora: <ese MISMO objeto> | None,
                            narrativa_bytes: longitud_fisica(N)}
      # FORMA ÚNICA de `FronterasIniciales` (R1-05-K1.3-bis): objeto de TRES claves, NUNCA una lista.
      # `narrativa_bytes` es la ÚNICA fuente de la frontera de N en toda la unidad.
 6-bis. sesion_objetivo_frontier := frontier_objetivo_esperado(U)   # NK7.4 (fold)
      # · SIN ROTACIÓN (NORMAL/TOOL/CONTROL_CIERRE): sesion_objetivo_id := sesion_predecesora_id ;
      #   sesion_objetivo_frontier := frontier_objetivo_esperado(U) = la del paso 6 (PRESENTE, nunca
      #   null): el fold sin efectos APPLIED devuelve la base. Su byte_offset es la frontera MEDIDA
      #   del paso 6 y PUEDE exceder la longitud de la cabecera.
      # · CON CREACIÓN/ROTACIÓN (CONTROL_NUEVA/CONTROL_BOOTSTRAP): objetivo = ID PLANIFICADO
      #   presente y frontera AUSENTE hasta la CREATE_BACKED APPLIED (NK12.4).
 7. crear_pending_durable_exclusivo(U)             # tmp + fsync + link + fsync(dir)
 8. devolver tx
```

### NK8.3 — `RECUPERAR_UNIDAD` — punto de entrada único del arranque, toda clase

```
RECUPERAR_UNIDAD(c, U):
 0. ORDEN DE ADMISIÓN (SK-5) — ninguna escritura de R1-05 antes del escalón obligatorio:
      0.a reparar R0-03 SIEMPRE primero, y SÓLO por su protocolo (NK9.1 / NK11.2 paso 1):
            sanear_cola de `E` (cambio de longitud legítimo) + cerrar `P` por huella. Producción: R0-03.
            Si `P` no es resoluble -> RECOVERY_REQUIRED, CERO escrituras de R1-05.
      0.b VALIDACIÓN ESTRUCTURAL FÍSICA, a EOF, del storage que la recuperación VA a usar — **la
          pregunta (A), ver NK11.4-bis**: parseo COMPLETO hasta EOF, encoding válido, records
          completos, JSON válido, schema físico mínimo válido, prefijo confirmado íntegro,
          identidad/cabecera legítima:
            validar_eventos_estricto(E) y, para el predecesor/objetivo tocado,
            validar_sesion_estricto(S) y validar_narrativa_estricta(N) (NK11.4)
            Un record roto o truncado, un encoding inválido, un record incompleto o un JSON inválido
            en el storage relevante
            -> FAIL CLOSED: RECOVERY_REQUIRED, CERO replay, CERO append, CERO unlink,
               CERO escritura de U/M. **Nada** se adjudica contra un log estructuralmente roto.
            # IMPORTANTE: que el EOF físico EXCEDA la frontera confirmada NO es, por sí solo,
            # corrupción: es la cola pendiente (paso 0.b-bis). La pregunta (A) NO compara con la
            # frontera: sólo decide integridad física.
            # GATE ESTRUCTURAL ≠ EXIGIR QUE EL TARGET PLANIFICADO EXISTA (NK11.4-ter): un artifact
            # REQUERIDO YA CONFIRMADO (con frontera confirmada, p.ej. el predecesor de M) debe estar
            # presente y estructuralmente válido; un artifact PLANIFICADO PERO AÚN NO CREADO (el
            # target de una CREATE_BACKED en INTENT ligada a esa `U`) puede estar AUSENTE: su
            # ausencia es un ESTADO ESPERADO, no un error estructural. El gate NO exige que el target
            # de una CREATE_BACKED exista antes de adjudicar la creación.
      0.b-0 VERIFICACIÓN DEL PREFIJO CONFIRMADO DE `E` (N30/N37, C-1/C-2): para `E` confirmado,
            releer `bytes(E)[0 : M.eventos_byte_offset]` y comprobar
            `sha256(bytes[0:eventos_byte_offset]) == M.eventos_prefix_sha256` (íd. S/N con sus
            fronteras confirmadas, NK1.3). Una sustitución de IGUAL LONGITUD dentro del prefijo
            pre-commit -> FAIL CLOSED (RECOVERY_REQUIRED, cero escrituras), aunque el tail-id de `E`
            siga casando. **Después** se verifica el **evento de commit confirmado**
            `verificar_commit_event_confirmado(M, E)` (NK1.3 r.1-bis): un registro que empieza
            EXACTAMENTE en `O = M.eventos_byte_offset`, con `id == M.evento_confirmado_id`, carga
            canónica de su clase y `datos` == `M`. Cualquier fallo -> FAIL CLOSED. Este segundo
            escalón es el que detecta una sustitución de igual longitud del PROPIO commit event
            (Q2/Q3) después de `unlink U`. **No** se exige `len(E) == O`: el propio commit event y,
            tras él, la cola legítima de una `U` POSTERIOR viven más allá de `O` y se adjudican por
            `atribuir_tail` (0.b-bis), no se declaran corrupción. Sólo tras estas comprobaciones se
            adjudican los events/tails.
      0.b-bis ADJUDICACIÓN DE LA COLA PENDIENTE — **la pregunta (B), NK11.4-bis**: la ÚNICA autoridad es
            `atribuir_tail(U, artifact, confirmed_frontier)` (NK11.4-bis B). Con `F` := frontera
            CONFIRMADA (prefijo YA verificado por su `prefix_sha256`, NK1.3) y `P` := EOF físico:
              · `P == F` -> no hay cola: los efectos PENDING del artifact -> `NOT_APPLIED`.
              · `P > F` -> procesar los effects de la MISMA `U` sobre ese artifact en `effect_seq`
                CRECIENTE, avanzando un cursor por los bytes canónicos EXACTOS de cada APPEND
                replayable:
                  · segmento físico == bytes canónicos -> ese effect `APPLIED`, cursor avanza.
                  · cursor llega a EOF antes de un effect -> `NOT_APPLIED`; los effects POSTERIORES
                    dependientes -> `UNDECIDABLE`.
                  · bytes extra no explicables exactamente -> `UNDECIDABLE` (fail-closed).
                  · un effect puede ser `APPLIED` con EOF más allá de su `offset_final` SÓLO si TODOS
                    los bytes posteriores hasta EOF quedan explicados por effects posteriores de la
                    MISMA `U` en `effect_seq`.
                 **Nunca**: ventana coincidente + bytes extra inexplicados -> `APPLIED`.
              · `P < F` -> truncación -> `RECOVERY_REQUIRED`, cero escrituras.
            **No** se escribe encima de una cola no atribuida. El prefijo `[0:F]` es intocable y se
            verifica ANTES de atribuir (NK1.3).
      0.c SÓLO con (0.b) superado -> adjudicar/reconciliar U (pasos 1-6).
      # La validación ESTRUCTURAL es el GATE de la adjudicación, no un informe posterior (SK-5).
      # Usar un lector TOLERANTE como oráculo de adjudicación exige ESTE gate previo (NK11.4).
      # UNA SOLA función NO responde a las dos preguntas: `validar_sesion_estricto(path, frontera=…)`
      # NO decide la adjudicación (NK11.4-bis, D3).
 1. validar_U (§NK12)                             # cualquier violación -> RECOVERY_REQUIRED
 2. reparar/cerrar P                              # ya hecho en (0.a); idempotente si se repite
 3. RECOVER EFFECTS: para cada EfectoPersistido, ejecutar RECOVER_EFFECT (NK6.1)
      · APPLIED      -> no re-ejecutar; persistir APPLIED si U no lo refleja
      · NOT_APPLIED  -> ramifica por `modo_replay` (NK6.1): replay exacto + re-adjudicación, o
                        aborto limpio de unidad / RECOVERY_REQUIRED para el residuo
      · UNDECIDABLE  -> PARAR: RECOVERY_REQUIRED, cero escrituras
      # cada adjudicación usa, si procede, un lector de frontera validado en (0.b): `buscar_por_id`
      # sobre un log YA probado válido, o un lector estricto equivalente.
 3-bis. NO se publica `COMPLETA` aquí JAMÁS. La recuperación NO completa unidades:
      recuperar todos los efectos inscritos no equivale a que el EXECUTE haya terminado (NK8.3bis).
 4. si la unidad es CLASE-A (OPEN):
      · CONTROL_BOOTSTRAP -> exigir además sus reglas propias (NK11.3) y, si todo aplica, PREPARE
      · cualquier otra clase -> PREPARE cuando TODOS los efectos estén adjudicados APPLIED **Y**
        `U.fase_ejecucion == COMPLETA` (NK6.4); si la fase NO es terminal -> NK8.3bis
 5. si la unidad es CLASE-B (PREPARED) -> PREDECESSOR/COMMIT_PENDIENTE/TARGET (NK9.4) y COMMIT (NK9)
 6. nunca se abre otra unidad mientras U exista: la recuperación es la ÚNICA acción admitida sobre
    una campaña con U presente
```

### NK8.3bis — Unidad INCOMPLETA: es RECUPERABLE y SIEMPRE tiene trabajo siguiente

Una unidad estructuralmente válida con `fase_ejecucion != COMPLETA` **no** es `INVALID` por ese solo
hecho (N25): es un estado durable **normal** y su acción es determinista. **Prohibido** tratarla como
inválida por incompleta.

```
si U.fase_ejecucion != COMPLETA:                    # equivalente a ejecucion_completa(U) == false
    1. adjudicar y recuperar los efectos INSCRITOS por las reglas normales (RECOVER_EFFECT),
       incluido el replay exacto de los `NOT_APPLIED` replayables (es determinista: reproduce
       EXACTAMENTE lo planificado).
    2. derivar el PRÓXIMO TRABAJO NORMATIVO de la fase (NK3-ter, columna «trabajo siguiente»):
       la fase dice EXACTAMENTE qué efecto obligatorio falta por inscribir. **NO** se infiere del
       disco, ni de `longitud_fisica`, ni de la ausencia de un fichero (N26).
    3. CONTINUAR/RECONCILIAR desde esa fase: el productor de la clase inscribe el efecto que falta
       (con su INTENT completo y su fase transicionada en la misma escritura atómica, NK4) y, al
       inscribir el último efecto obligatorio, publica `fase_ejecucion := COMPLETA`.
       La recuperación **no** publica `COMPLETA` por sí misma: lo hace el productor de cierre
       cuando el trabajo lógico se completa.
    4. NO se construye `TARGET`, NO se escribe `M`, NO se `unlink`a `U` mientras la fase no sea
       terminal: la unidad queda `CLASE-A`/`CLASE-B` según su forma, con el disco coherente.
    5. desenlace para una unidad que NO puede completarse: **aborto limpio** (NK13) si el predicado
       se cumple íntegro; si no, `RECOVERY_REQUIRED` con la fase y/o el efecto señalados.
```

**Contraejemplo obligatorio (SK-1, F-03).** Un `NORMAL` que inscribió `S.user` `APPLIED` y cayó antes
de inscribir `S.assistant` queda durablemente en `PRODUCIENDO`. La fase dice exactamente que falta
«producir/inscribir la respuesta del DM». La recuperación re-adjudica `S.user`, ve la fase, continúa
el trabajo lógico desde ahí y **no** hay `PREPARE` mientras no se inscriba `S.assistant` (o se aborte
la unidad entera por NK13). **Nunca** queda una unidad atascada sin acción: la acción es
continuar/reconciliar desde la fase.

**Prohibido** cerrar una unidad incompleta por vía de recuperación: ni «el PLAN completará los
efectos faltantes», ni «publico `COMPLETA` porque ya no parece faltar nada», ni `unlink U` para que el
predecesor vuelva a regir. **Una fase no terminal es un estado durable válido y su acción es
determinista** (N10): re-adjudicar, derivar el próximo trabajo de la fase, continuar; **nunca**
preparar.

**Dónde queda `INVALID` (N25, NK12.5).** `INVALID` se reserva a: combinaciones imposibles (p. ej.
`CLASE-B` con fase no terminal), schema corrupto, binding inconsistente, **fase ilegal para el tipo**
(NK3-ter), prueba incompatible con su clase, o un estado durable que **ningún productor canónico
puede emitir**. La incompletitud **no** está en esa lista.

**La recuperación ES R1-05, no R1-06.** Adjudicar los efectos propios de la unidad dentro de `U` y
preparar/despachar el commit pendiente es lo que hace que el commit de R1-05 sea exactly-once. Lo que
R1-06 aporta es la **política de producto** sobre los veredictos `RECOVERY_REQUIRED` y
`DELEGADO_R1_06`, **no** la capacidad de reconciliar.

**Lo que una unidad `CLASE-A` recuperable NO puede hacer:** completar efectos no probados. Los efectos
`NOT_APPLIED` se ejecutan **con sus bytes/envolventes persistidos** (replay determinista), y los no
replayables se resuelven por la fila correspondiente de NK6. **Nunca** se re-ejecuta una tool entera
para «completar» una suboperación ausente.

### NK8.4 — Protocolos por clase (composición de los pasos ya definidos)

Toda clase sigue el mismo esqueleto: `admitir_unidad` → `begin_unidad` → efectos (cada uno con su
INTENT completo antes del efecto, NK4) → `PREPARE`/COMMIT (NK9) → `unlink U` + `fsync(dir)`.

| clase | composición |
|---|---|
| `NORMAL` | `op(S.user)` (`APPEND_BACKED` de nivel de operación: INTENT con bytes canónicos → append → `APPLIED` + `PUBLICAR_EFECTO_APLICADO`; fase `PREPARANDO → PRODUCIENDO`) → contexto `contexto_de_unidad(c, M, U)` (NK7.2) → bucle del modelo y sus `tool_calls` (cada `dispatch_api` es JOIN; su validación de schema es `JOIN-FASE-0` antes del INTENT; cada tool de sesión es `APPEND_BACKED`; cada transición de dominio es subop `EVENT_BACKED`; fase `PRODUCIENDO ↔ EN_ESPERA_DE_TOOL`) → `op(S.assistant)` → **cierre de ejecución** (`fase_ejecucion := COMPLETA`, NK3-bis/NK3-ter) → COMMIT con `turno := turno_base + 1` |
| `TOOL` | `/tool` abre **siempre** unidad `TOOL`, mute o no (registra `tool_call`/`tool_result` en `S` para todo comando): FASE 0 completa (NK11.1) → `op(S, tool_call)` (fase `PREPARANDO → PRODUCIENDO`) → si la tool es **mutante** (por **efectos reales**, NK4.7-quater): PHASE `TOOL_PLAN` (NK4.7-bis: sellar `ToolInvocationPlan` + `S.tool_call`/`S.tool_result` pre-sellados) → ejecutar los effects de dominio por `effect_seq` → persistir el `S.tool_result` YA SELLADO → clasificar todo → **cierre de ejecución** (`COMPLETA`) → COMMIT con `turno := turno_base` |
| `CONTROL_CIERRE` | `2 × registrar_entrada` (cada una UNA operación `APPEND_BACKED` con su `PruebaAppend` completa; bytes y `timestamp` sellados ANTES del efecto; el replay escribe esos bytes sin llamar a `crear_entrada`) + 1 si el comando invoca al resumidor; `bitacora.md` es **proyección derivada** de `N` (NK8.4bis) y NO un artefacto de efecto → **cierre de ejecución** (`PRODUCIENDO_CIERRE → COMPLETA`) → COMMIT con `turno := turno_base` |
| `CONTROL_NUEVA` | ver el bloque `CONTROL_NUEVA` de abajo |
| `CONTROL_BOOTSTRAP` | ver NK11.3 |

**`CONTROL_NUEVA` — creación estricta de la sesión objetivo.**

```
nueva_sesion():
 1. admitir_unidad(c)                              # si no ADMITIDO: no se crea nada
 2. sesion_id_nuevo := "sesion-" + uuid4().hex     # el protocolo decide, NO el reloj
 3. begin_unidad(CONTROL_NUEVA, sesion_predecesora_id=M.sesion_id,
                 sesion_objetivo_id=sesion_id_nuevo)
      U CLASE-A con la operación DUEÑA de UN efecto CREATE_BACKED, en INTENT:
        {op_id, operation_seq, nombre:"sesion.crear",
         efecto:{clase:"CREATE_BACKED", estado:"INTENT",
                 prueba:{ruta, id_esperado, contenido_sha256, cabecera_bytes_hex},
                 replay_envelope:{… clase="CREATE_BACKED", target_fisico=ruta,
                                   payload_destino=cabecera_bytes_hex …}}}
      # la operación dueña de un efecto lo porta en `efecto`; NO hay campos hermanos
 4. crear_sesion_estricta(dir_sesiones, id=sesion_id_nuevo, campaña_id=c, bytes_cabecera=…)
 5. fsync del artefacto creado ; medir la frontera OBJETIVO del stream creado (post-fsync)
 6. PUBLICAR_EFECTO_APLICADO (NK7.3): en UNA escritura atómica, estado := APPLIED
    Y sesion_objetivo_frontier := F
 7. TARGET: sesion_id := sesion_objetivo_id ; sesion_bytes_confirmados := F.byte_offset ;
            turno := turno_base
 8. COMMIT (una sola transición; commit_event.tipo = "sesion_activada")
 9. sólo ahora el REPL admite input
```

**`crear_sesion_estricta`.** `O_CREAT|O_EXCL`, **sin rama de reapertura**. `FileExistsError` ⇒ se lee el
contenido y se compara con la prueba: `==` ⇒ es la **misma** creación (`APPLIED`); `!=` ⇒
`ErrorCreacionSesion`, fail-stop, cero escrituras. **Prohibido** para esta operación: **reabrir** en
colisión; **inventar** otro id; seleccionar por segundos o por `mtime`. La cabecera de apertura
(`{"tipo":"sesion","campaña_id":…,"timestamp":…}`) se escribe y se `fsync`ea, luego el fichero
**nunca** queda de 0 bytes cuando la creación termina: la frontera objetivo se mide **después** de que
la `CREATE_BACKED` esté `APPLIED` (nunca un `0` fabricado). **No** se hereda offset de nadie; **no** se
crea un `sesion.activar` ni un evento separado: la activación es un **efecto de la unidad**.

**`TOOL` — encadenamiento de los dos apéndices.** Son **dos** operaciones `APPEND_BACKED`: la segunda
tiene `offset_inicial := offset_final_esperado` de la primera. Un crash entre ambas deja la primera
`APPLIED` y la segunda `INTENT`; **no hay COMMIT** mientras la segunda no esté `APPLIED`: la segunda es
**requerida** y se **re-ejecuta por sus bytes** hasta quedar `APPLIED`. **Nunca** se cierra la frontera
con `tool_call` y sin `tool_result`, y **nunca** se inventa el registro que falta. Si la tool es
**mutante** (`TOOL` o `ToolCall` mutante de `NORMAL`), su primer efecto físico exige el
`ToolInvocationPlan`
durable (NK4.7-bis): un crash con el dominio `APPLIED` y el `S.tool_result` pendiente **continúa**
desde el plan y persiste el resultado **pre-sellado** — **nunca** re-ejecuta la herramienta.

`resumen.*` y `sesion.*` **no** abren unidad propia: hacen JOIN.

### NK8.4bis — `bitacora.md`: PROYECCIÓN derivada, no autoridad

Medición real del árbol que esta cláusula conserva: `memoria/narrativa.py:59-69` apenda **primero**
`entradas.jsonl` y **después** `bitacora.md`; **sólo `N` adjudica** el efecto (la prueba de un efecto
narrativo apunta a `narrativa/entradas.jsonl`, NK1.6). De ahí las reglas:

1. **`bitacora.md` es un artefacto DERIVADO, reconstruible y NO autoritativo.** No es fuente de
   verdad de ningún eje de `M`, no participa de la cobertura contigua (N16: su frontera **no** se
   mide) y **no** recibe efecto propio, prueba ni suboperación. El efecto narrativo es el append a
   `N`, con `dueño_escritor` = `GestorMemoriaNarrativa` (`entradas.jsonl`, compacto) y su
   `PruebaAppend`.
2. **Es contenido PRODUCTIVO para el testigo del bootstrap** (NK8.5): existe si y sólo si hay
   entradas; un `bitacora.md` sin `entradas.jsonl` correspondiente es evidencia de uso ⇒ clase B.
3. **Renderizador puro y propietario único.** El renderer es el del dueño real
   (`_seccion_markdown`: encabezado `## {timestamp} — {Tipo}` [+ `: {titulo}`], línea vacía,
   `contenido`, línea vacía, `Tags: …` si hay, `Importancia: …`, `Origen: …` si hay) seguido de
   `"\n"`, y cada sección se apenda seguida de **otro** `"\n"` (`narrativa.py:29-39,68-69`). El
   `timestamp`, el `titulo`, los `tags`, la `importancia` y el `origen` salen de la `EntradaNarrativa`
   **confirmada**, nunca se regeneran.
4. **Regeneración determinista (la receta de reconstrucción si el `.md` diverge o falta):**

   ```
   regenerar_bitacora(campaña_id):
       entradas := líneas FÍSICAS de N hasta la frontera CONFIRMADA (M.narrativa_bytes_confirmados),
                   en su orden físico, cada una validada como EntradaNarrativa (estricto)
       texto    := concatenar(_seccion_markdown(e) + "\n" para cada e)   # renderer del dueño
       escribir bitacora.md de forma atómica (tmp + fsync + replace + fsync del DIRECTORIO)
   ```

   Reglas: **`N` manda**; el `.md` se **reconstruye** desde `N` y nunca al revés; la regeneración es
   **idempotente** (mismo `N` ⇒ mismo `bitacora.md` byte a byte) y **nunca** se dispara durante la
   adjudicación de un efecto (no altera ninguna clasificación).
4-bis. **PUNTO DE DETECCIÓN (SK-10, D16).** La proyección se comprueba en **un** momento normativo:
   **DESPUÉS de completar la recuperación de R1-05 y ANTES de aceptar una petición nueva** (es decir,
   entre el escalón (4) y el escalón (5) de la precedencia de NK11.2-bis). Si `bitacora.md` falta o
   diverge de `regenerar_bitacora(campaña_id)`, se **regenera** por la receta del punto 4. **No** hay
   fase que lo omita: un corte durante la regeneración deja un `.md` incompleto, y el **siguiente**
   arranque lo vuelve a detectar y regenerar. La regeneración **no** requiere replay semántico: su
   contenido es **función pura** del `N` confirmado.
5. **Cuándo se escribe:** como cola del mismo escritor que apenda `N`, **después** del append a `N`,
   dentro de la operación `APPEND_BACKED` que ya tiene su prueba sellada (crecimiento del mismo
   efecto).
6. **Qué NO es:** no es un cuarto stream, no tiene prueba ni replay propios, no se apenda «a mano»
   en una operación aparte, y **no** se le exige `PruebaAppend` (su contenido es función pura de `N`).
   Un `bitacora.md` que diverja de la regeneración es una **proyección obsoleta**, no corrupción de
   protocolo: se regenera; **prohibido** clasificar un efecto por su contenido.
7. **NO es entrada de recuperación ni fuente de contexto (N29).** Ni `RECUPERAR_UNIDAD`, ni
   `contexto_de_unidad` (NK7.2), ni `validar_U`, ni la cobertura contigua leen su contenido. Un
   contexto reconstruido **nunca** depende de una bitácora obsoleta: si el `.md` está viejo, el
   contexto sigue siendo correcto porque se reconstruye desde `N` confirmado, y la proyección se
   regenera en el punto 4-bis.

### NK8.5 — `TestigoStorage`: esquema y algoritmo (única definición)

El `TestigoStorage` es la evidencia durable que permite decidir «storage demostrablemente vacío ⇒
bootstrap legal» y «aborto limpio EXACTO» sin `mtime`, sin `glob` de patrones y sin inferencia.

**NO es exclusivo del bootstrap (SK-8, F-04).** Se captura en el **BEGIN** de **toda** unidad cuyo
tipo puede ser **elegible para aborto limpio** —es decir, `TOOL` y `CONTROL_CIERRE` (NK13, set cerrado
de tipos)—. Sin testigo, la cláusula (4.a) de NK13 sería inalcanzable (y fallar por su ausencia
volvería el aborto inalcanzable; reconstruirlo a posteriori permitiría un falso-clean). En
`CONTROL_BOOTSTRAP` el testigo vive además en `U.clasificacion_storage` (NK1.4), porque el predicado
de storage nuevo lo usa; en `TOOL`/`CONTROL_CIERRE` vive en el mismo campo, con el mismo esquema. Es
**inmutable** desde el BEGIN.

**El testigo debe probar el estado INICIAL EXACTO de los artefactos relevantes.** Por artefacto,
incluye **semánticamente**: `kind` (`ArtifactRef`, NK1.5-ter); ruta canónica (layout REAL); identidad
lógica; **existencia/ausencia**; `bytes` (tamaño); **`sha256`** del contenido confirmado relevante (o
del artefacto completo, según su tipo); `sha256_cabecera` cuando aplica; la **frontera confirmada**
que corresponde; y el **binding de campaña** cuando aplica. **La misma longitud NO basta:** dos
contenidos distintos con el mismo `bytes` divergen en `sha256` y ⇒ `ROTO`.

```
TestigoStorage := {
  version_schema:   int,                  # 1
  campaña_id:       str,                  # == U.campaña_id (== directorio)
  tipo_unidad:      str,                  # TOOL | CONTROL_CIERRE | CONTROL_BOOTSTRAP
  medida_en_begin: {
    M_path:         str,                  # ruta canónica relativa de `M` (estado_partida.json)
    M_ausente:      bool,                 # true sólo en bootstrap (P1)
    inventario:     list[EntradaInventario],   # == inventario_productivo(scope) EXACTO (ÚNICO mapa
                                               #   productivo; ver abajo). NO existe una segunda lista
                                               #   competidora `no_autoritativas`.
    sesion_autoritativa: Optional[EntradaInventario],   # clase A ⇒ null
    fronteras_confirmadas: {              # lo que el BEGIN AUTORIZA por artefacto
      evento_tail:           str | None,
      sesion_bytes:          int | None,
      narrativa_bytes:       int | None,
    },
  },
  layout: {                               # rutas que la unidad va a tocar, canónicas relativas
    M_path, E_path, S_path, N_path: str,
  },
  artefactos_de_protocolo: list[str],     # EXCLUSIÓN DECLARADA, por ROL: "turno_pendiente.json",
                                          # "transicion_pendiente.json (P abierto por esta unidad)",
                                          # ".{nombre}.{uuid}.tmp de publicación"
  operacion: { tool: "turno.confirmar", tipo_evento: <el de su clase, NK1.10> },
}

EntradaInventario := {
  ruta_rel:        str,      # canónica, relativa a la raíz del storage, según el layout REAL
  kind:            str,      # "eventos" | "sesion" | "narrativa" | "fichero_por_id" | "agregado" |
                             #   "directorio"  (== ArtifactRef.kind, NK1.5-ter)
  id_logico:       str,      # identidad del sujeto descrito
  campaña_id:      str | None,   # binding de campaña cuando el layout lo sitúa dentro de la campaña;
                                 #   None para artefactos GLOBALES por layout (sesiones)
  clase_artefacto: str,      # "fichero_por_id" | "agregado" | "stream" | "sesion" | "directorio"
  existe:          bool,     # existencia observada en el BEGIN (ausente ≠ vacío)
  bytes:           int,      # longitud física medida (0 si ausente)
  sha256:          str | None,   # huella del contenido CONFIRMADO relevante (o del artefacto
                                 #   completo, por tipo); OBLIGATORIA para artefactos existentes
  sha256_cabecera: str | None,   # huella de la CABECERA del artefacto si la clase la define
  frontera_confirmada: int | None,   # frontera confirmada del stream, si es un stream
  forma:           str | None,   # forma exacta cuando la entrada es NO autoritativa ("lista_vacia",
                                 #   "stream_0_bytes", "directorio_sin_entradas")
  autoritativa:    bool,     # clasificada por la tabla de artefactos de NK12.3
}
```

**Algoritmo (único; productor y lector son el mismo).**

**UNA SOLA autoridad de inventario (G-9).** Existe **una** función normativa de inventario —
`inventario_productivo(scope)`— que enumera los artifacts dentro del scope y los filtra con una regla
**FIJA** (`es_artefacto_protocolario_no_autoritativo(path)`). El `TestigoStorage` captura **exactamente**
ese mapa. **No** existe una segunda lista durable (`no_autoritativas`) capaz de producir un resultado
distinto: **prohibido** el doble inventario. Dos listas capaces de divergir son dos verdades del mismo
hecho (N10). Si hace falta **documentar** exclusiones, se expresan como **regla derivada única**
(`es_artefacto_protocolario_no_autoritativo`, NK11.3), **no** como snapshot competidor.

```
capturar_testigo(campaña_id, U) -> TestigoStorage      # en el BEGIN, para TOOL/CONTROL_CIERRE/BOOTSTRAP
  := inventario_productivo(scope = campaña_id)
     + fronteras confirmadas del BEGIN + layout + regla de exclusión (derivada, única)

inventario_productivo(scope) -> MAPA canónico ordenado {ruta_rel -> EntradaInventario}
  1. recorrer el CONTRATO_DE_DIRECTORIOS (NK12.3), del DISCO, expandiendo nombres reales
     (sin glob de ids esperados).
  2. clasificar CADA entrada por CLASE de artefacto según la tabla de NK12.3, con la MISMA función
     en el BEGIN y en cada verificación (una sola implementación; comparar dos clasificaciones
     distintas es el defecto que se corrige).
  3. EXCLUIR mediante la regla FIJA `es_artefacto_protocolario_no_autoritativo(path)`: son
     artefactos de PROTOCOLO (por ROL, no por allowlist de nombres adivinados) `U` de esta unidad,
     `.{nombre}.{uuid}.tmp` de publicación, y `P` ABIERTO POR ESTA UNIDAD. La exclusión es una FUNCIÓN.
  4. fail-closed: directorio ilegible / entrada no legible / clase no decidible -> FALLO
     (⇒ clase B / testigo ROTO), nunca un mapa parcial.
  5. DEVOLVER el mapa canónico ordenado (por `ruta_rel`) de artifacts PRODUCTIVOS. **Un solo mapa.**

verificar_testigo(c, U) -> OK | ROTO
  1. current := inventario_productivo(scope = el mismo del BEGIN)   # MISMA función, misma regla fija
  2. comparar EXACTAMENTE  current == medida_en_begin.inventario  (fingerprints/identities definidos
     abajo), entrada a entrada:
       · eliminados := begin.inventario \ current
           · cualquier entrada PRODUCTIVA ausente -> ROTO                 # la unidad no borra nada
       · nuevos := current \ begin.inventario
           · M_path                          -> ROTO   (el commit ya ocurrió: rige el preflight normal)
           · S_path (sesión OBJETIVO de la unidad) -> VÁLIDA sólo si `session_id == U.sesion_objetivo_id`
                  y el efecto `CREATE_BACKED` está APPLIED o en curso
           · cualquier otra ruta PRODUCTIVA   -> ROTO
       · comparación EXACTA de las entradas presentes en AMBOS, campo a campo
           (`ruta_rel`, `kind`, `id_logico`, `campaña_id`, `clase_artefacto`, `bytes`, `sha256`,
            `sha256_cabecera`, `frontera_confirmada`):
           · cualquier diferencia de bytes, de sha256 o de sha256_cabecera -> ROTO
           · MISMA LONGITUD CON DISTINTO `sha256` (sustitución de igual tamaño) -> ROTO  # N23
           · `bytes_observados < bytes` (TRUNCADO)       -> ROTO              # NUNCA un subconjunto
           · `bytes_observados > bytes` (CRECIMIENTO)    -> ROTO, con la excepción ÚNICA y declarada:
                el crecimiento del PREFIJO del stream OBJETIVO por `_append` de ESTA unidad, medido
                contra su prueba APPEND_BACKED (y sólo ese)
  3. OK sólo si el paso 2 no produjo ninguna diferencia.
```

**Reglas duras.**

1. **Ausente ≠ vacío, y vacío ≠ perdido.** Un artefacto ausente **hoy** que el testigo no listaba
   como ausente ⇒ `ROTO`. Un artefacto listado como ausente que **aparece** ⇒ es una entrada nueva
   del paso (3) y se juzga por su regla.
2. **Comparación EXACTA (no `⊆`).** El delta se computa por **igualdad exacta de entradas**, y una
   entrada truncada (`bytes_observados < bytes`) es `ROTO`. `verificar_testigo` **nunca** acepta
   «subconjunto de lo permitido».
3. **El testigo cubre rutas comodin.** Cualquier `fichas/<id_nuevo>.json`, `combates/<id_nuevo>.json`
   o agregado bajo `entidades/` se clasifica por su clase, no por coincidencia con una lista: por eso
   el inventario es por **entrada de directorio** y no por ruta conocida.
4. **El testigo no se rompe a sí mismo.** La `U` propia, sus `.tmp` de publicación y el `P` que
   **esta** unidad abrió NO son productivos: se excluyen por rol. Un `.tmp` residual de una
   publicación interrumpida tampoco es un `U` publicado.
5. **Lo produce el BEGIN de toda unidad abortable y del bootstrap;** `verificar_testigo` lo **lee**;
   **ninguna** otra sección reimplementa la clasificación ni la comparación. Los nombres exactos de
   los helpers privados son del PLAN; la **semántica** del testigo es de este kernel.
6. **Una sustitución de la MISMA longitud no es limpia (SK-13, F-04).** El testigo incluye `sha256`:
   un fichero reemplazado por otro de igual tamaño diverge en la huella ⇒ `ROTO` ⇒ no hay aborto
   limpio. Comparar sólo `bytes` es el defecto que esta regla cierra.

---

## NK9 — PREPARE y COMMIT

### NK9.1 — R0-03 primero, siempre

`reparar_transiciones(c)` es el **paso 1** del COMMIT y de la admisión y **nunca** se reordena. Si un
`P` murió entre la escritura de estado y el append, `reparar` lo cierra por la **huella** y **apenda**
el evento desde el pendiente; la clasificación se hace **después** de la reparación, desde cero. Jamás
se evalúa `TARGET` antes de reparar.

### NK9.2 — Orden exacto del COMMIT

```
COMMIT(unidad) -> APPLIED_CTX | RECOVERY_REQUIRED
 1. reparar_transiciones(c)                              # R0-03 SIEMPRE primero
 1-bis. GATE DE COMPLETITUD (NK6.4): si U.fase_ejecucion != COMPLETA -> NO hay PREPARE:
      se admiten SÓLO acciones de recuperación deterministas (NK8.3bis: re-adjudicar y recuperar
      efectos inscritos; continuar el trabajo lógico desde la fase; aborto limpio si el predicado de
      NK13 se cumple). CERO construcción de TARGET, CERO commit_event, CERO escritura de M.
      # Un `NORMAL` que perdió su `S.assistant` puede tener TODOS sus efectos inscritos APPLIED y
      # caer aquí: la completitud no se infiere del número de efectos.
 2. clasificar TODOS los efectos (operaciones y suboperaciones)   # en orden `effect_seq`
      · cualquier efecto en INTENT/NOT_APPLIED/UNDECIDABLE -> NO se prepara: RECOVERY_REQUIRED,
        o la acción de NK6 (re-adjudicación y, sólo si procede, replay exacto, o aborto limpio)
      · alguna APPLIED con `effect_seq` > algún INTENT -> RECOVERY_REQUIRED (orden roto)
 3. e_tail := último id físico de E                       # ANTES del commit event; puede ser None
 4. sesion_bytes := longitud_fisica(S_objetivo) ; narrativa_bytes := longitud_fisica(N)
      e_precommit_offset := longitud_fisica(E)            # == len(E) con el log ESTRICTAMENTE validado
      e_precommit_sha256 := sha256(bytes(E)[0:e_precommit_offset])
      # `e_precommit_offset`/`e_precommit_sha256` son el PREFIJO PRE-COMMIT: cubren SÓLO los bytes que
      # existen ANTES de que el commit event se construya y se appenda. **NO** incluyen el commit
      # event actual (que aún no existe en este paso). Esto es lo que evita la autorreferencia
      # (NK1.3 r.1-bis): el commit event contiene el TARGET (= M), así que un hash que lo cubriese se
      # incluiría a sí mismo. `eventos_byte_offset := e_precommit_offset`.
      # N ausente => 0 (stream legal); S ausente NO es 0 => INVALID/fail-closed. Medidos post-fsync.
      # C-2: los OFFSET finales van acompañados de sus HASHES finales en el TARGET (paso 5),
      # recomputados del prefijo físico: sha256(bytes(S)[0:sesion_bytes]), etc.
 4-bis. COBERTURA CONTIGUA (NK7.2): cualquier byte NO explicado o evento VÁLIDO NO reclamado
      -> COMMIT BLOQUEADO: INVALID/UNDECIDABLE + RECOVERY_REQUIRED, cero escrituras
 5. TARGET := recomposición determinista (NK9.5)
      # el TARGET lleva el `EstadoPartida` v2 CANÓNICO COMPLETO (no un after-state abstracto):
      # los 8 campos reales del esquema (NK1.1) + las fronteras portantes. Se construye UNA VEZ.
      # `TARGET.eventos_byte_offset := e_precommit_offset` y
      # `TARGET.eventos_prefix_sha256 := e_precommit_sha256` (NO se recalculan tras el append del
      # commit event: el commit event NO forma parte del prefijo pre-commit).
 6. commit_event := construir UNA SOLA VEZ (NK9.3)
      # PRECEDENCIA (SK-15): el TARGET del paso 5 CONSUME `commit_event.id`
      # (`evento_confirmado_id := commit_event.id`), así que el `id` —función pura del `turno_tx_id`,
      # NK1.10— se DERIVA antes de recomponer el TARGET. El COMMIT es el ÚNICO productor del
      # commit_event: el paso 6 se ejecuta una vez y su resultado se persiste en el paso 7. **No**
      # existe otro punto que construya el evento ni otra escritura de las tres claves.
 7. persistir en U (UNA escritura atómica): commit_event, commit_event_orden, commit_target_sha256
 8. preflight_commit(c, U) -> PREDECESSOR | COMMIT_PENDIENTE | TARGET | INVALID
      · PREDECESSOR      -> M == predecesor ∧ `commit_event.id ∉ E` (E aún NO contiene el commit):
                            UN despacho de turno.confirmar(target=TARGET, eventos=[commit_event])
      · COMMIT_PENDIENTE -> M == TARGET (todos los campos) ∧ `commit_event.id ∉ E` ∧ E termina
                            EXACTAMENTE en `O = TARGET.eventos_byte_offset` (el orden R0-03 escribió
                            M antes de apendar el evento): R0-03 completa el append del MISMO
                            `commit_event` canónico persistido en U; **cero** reconstrucción del evento;
                            reclasificar tras el append (debe dar TARGET) (NK9.4)
      · TARGET           -> el commit físico YA está demostrado (ConfirmedEventAnchor completo):
                            CERO despacho (no-op verificado) (NK9.4)
      · INVALID          -> RECOVERY_REQUIRED, cero escrituras
 9. verificar: M cargado == TARGET (round-trip, TODOS los campos canónicos) ;
               verificar_commit_event_confirmado(M, E) (NK1.3 r.1-bis: prefijo pre-commit + commit
               event canónico en O, `C.id == M.evento_confirmado_id`, `C.datos == M`) ;
               E[commit_event.id] == U.commit_event (byte a byte, mientras U existe) ;
               len(S) == sesion_bytes_confirmados ; len(N) == narrativa_bytes_confirmados
               # NO se exige `len(E) == eventos_byte_offset`: tras el append, `len(E) == O + len(C)
               # (+ cola posterior legítima de una U posterior)`.
10. eliminar_pending_durable(U) ; fsync del directorio     # SIEMPRE EL ÚLTIMO
11. sólo ahora la unidad está CERRADA; el REPL admite input nuevo
```

**Orden exacto, sin ambigüedad (SK-15, F-08).** El orden es **único** y observable:

```
PREPARED  ->  ejecutar el `turno.confirmar` interno por la maquinaria R0-03 normal  ->  verificar el
`EstadoPartida` final EXACTO y el evento de commit EXACTO  ->  clasificar TARGET  ->  `unlink` de `U`
EL ÚLTIMO
```

`TARGET` significa **el commit físico ya está demostrado** (no «lo voy a hacer»). **Nunca** se
clasifica `TARGET` **antes** de que el commit físico ocurra; **nunca** se `unlink`a `U` antes de
verificar `M == TARGET` y `E[commit_event.id] == U.commit_event`. Un `TARGET` **exacto** ⇒ **cero
re-despacho** (idempotente, NK9.7).

**Tras un COMMIT limpio, `M.evento_confirmado_id` es el `id` del evento de commit que empieza
EXACTAMENTE en `M.eventos_byte_offset`** (el último registro que el COMMIT apendó; ningún evento
posterior pertenece a esta unidad). Ninguna operación posterior a la escritura de `M` y anterior al
`unlink` de `U` puede apendar eventos: el COMMIT es el último productor de eventos de la unidad.
**Caso de cero eventos mecánicos:** un turno sin tool mutante produce `E` con `e_tail = None`, es decir
`O = 0`, y **sí** un `turno_confirmado`; tras el COMMIT el commit event es el registro `[0:len(C)]` y
`M.evento_confirmado_id == commit_event.id`.**

**Una sola escritura de `M`.** Ninguna clase puede producir dos escrituras de `M` en una unidad: el
`TARGET` se compone **una** vez y lo escribe **una** vez la única llamada a `turno.confirmar`. Un
segundo escritor de `M` sería un segundo juicio sobre «cuál es el punto confirmado».

### NK9.3 — `PREPARE`: evento canónico y atomicidad

```
PREPARAR_COMMIT(c, U):
 0. exigir PREPARE_LEGAL(U) (NK6.4): `fase_ejecucion == COMPLETA` ∧ todos los efectos APPLIED ∧
    fronteras EXACTAS (`sesion_objetivo_frontier == frontier_objetivo_esperado(U)`) ∧ bindings
    válidos. Si falla cualquier condición -> NO hay PREPARE.
 1. TARGET := recomponer el TARGET definitivo (NK9.5), determinista desde U; lleva el `EstadoPartida`
    v2 canónico COMPLETO (todos los campos del esquema, no un after-state abstracto). Para `E`,
    `TARGET.eventos_byte_offset := e_precommit_offset = len(E)` MEDIDO ANTES del commit event y
    `TARGET.eventos_prefix_sha256 := sha256(bytes(E)[0:e_precommit_offset])`; **NO** se recalcula
    después del append del commit event (el commit event no forma parte del prefijo pre-commit,
    NK1.3 r.1-bis). Esto es lo que rompe la autorreferencia: `datos` contiene el `TARGET`, pero el
    prefijo hasheado no contiene al commit event.
 2. commit_event := construir el evento canónico UNA SOLA VEZ:
      id        = uuid5(NAMESPACE_R1_05, f"{c}:{U.turno_tx_id}:commit")   # MISMA fórmula para toda clase
      timestamp = sellado AHORA, una única vez          # NUNCA se regenera en un reintento
      tipo      = <tabla de NK1.10 según U.tipo_unidad>
      tool      = "turno.confirmar"                      # EXACTO
      datos     = <el TARGET canónico completo + fronteras portantes + campaña_id + turno_tx_id>
      actor/objetivo/motivo/version_schema = <los de su clase, NK1.10>
 3. persistir en U, ATÓMICAMENTE y DURABLE:      # UNA sola escritura => CLASE-A -> CLASE-B
      # PRECEDENCIA (SK-15): el COMMIT (paso 1 de NK9.2) es el ÚNICO productor del commit_event,
      # y NK9.2 persiste las tres claves en su paso 7, DESPUÉS de recomponer el TARGET (paso 5).
      # El commit_event se construye UNA SOLA VEZ en la preparación que precede a esa persistencia;
      # este paso NO se ejecuta antes de que exista el `evento_confirmado_id` que el TARGET consume.
      U.commit_event         := commit_event.model_dump()   # envolvente COMPLETA (9 campos)
      U.commit_event_orden   := (len(U.suboperaciones) - 1) si hay suboperaciones, else 0
      U.commit_target_sha256 := sha256(TARGET_json)
 4. SÓLO AHORA entrar en el preflight y, si procede, despachar
```

**El evento de commit se construye exactamente una vez**, se persiste en `U` **antes** de que exista
efecto alguno del COMMIT, y **todos** los reintentos usan **esa misma representación**: el reintento
**no** invoca el constructor del evento, lo **lee** de `U`. (El constructor sella `timestamp` con
`default_factory`, así que reconstruirlo daría otro `timestamp` y la comparación de igualdad —que
compara el JSON completo— daría `INTEGRITY_ERROR` en lugar de un cierre idempotente.) Se persiste la
**envolvente completa** (los 9 campos de `Evento`, incluidos `id` y `timestamp`). **No** se persiste
el `TARGET` completo: se persiste sólo su **huella**, para detectar que un tercero escribió `M` entre
el intento y el reintento.

**Atomicidad.** Los tres campos del paso 3 son **una sola** escritura atómica de `U`
(`mkstemp(dir=parent)` + `fsync` + `os.replace`), **no** tres. Es la **única** transición
`CLASE-A → CLASE-B`. **NO** se publica `commit_event` por partes: **antes** del `os.replace` la `U`
publicada sigue siendo la `CLASE-A` válida (el `tmp` **no** es publicación); **después** la `U`
publicada es la `CLASE-B` completa. No existe el estado «parcialmente publicado». Desde el instante en
que el paso 3 retorna, `U.commit_event` es **INMUTABLE**.

### NK9.4 — Preflight: `PREDECESSOR` / `COMMIT_PENDIENTE` / `TARGET` / `INVALID`

**Precondición:** `U` es **`CLASE-B`**. Una `U` `CLASE-A` **no** entra aquí: se recupera por NK8.3.

Convención: `O := TARGET.eventos_byte_offset` (offset de **inicio** del evento de commit
confirmado), `H := TARGET.eventos_prefix_sha256 = sha256(bytes(E)[0:O])`, `C := commit_event`
canónico de la unidad (persistido en `U`).

```
PREDECESSOR : M == predecesor esperado, decidido por U.prueba_manifest:
                · prueba_manifest.existia == true  =>  sha256(M) == prueba_manifest.sha256
                                                       ∧ campos(M) == prueba_manifest.representacion
                                                       ∧ M.turno == U.turno_base
                                                       ∧ M.campaña_id == U.campaña_id
                                                       ∧ la frontera de sesión de M casa con
                                                         SessionFrontier(sesion_predecesora).byte_offset
                · prueba_manifest.existia == false =>  M NO existe (sólo CONTROL_BOOTSTRAP)
              ∧  commit_event.id NO está en E           # M aún NO es TARGET y E no tiene el commit
COMMIT_PENDIENTE :                                  # estado intermedio de commit (orden real R0-03:
                                                    # M escrito ANTES del append del evento)
              ∧  M == TARGET (igualdad de CAMPOS)
              ∧  commit_event.id NO está en E
              ∧  E termina EXACTAMENTE en O (= TARGET.eventos_byte_offset)
              ∧  sha256(bytes(E)[0:O]) == H
TARGET      : M == TARGET exacto (igualdad de CAMPOS) ∧ sha256(TARGET) == U.commit_target_sha256
              ∧  verificar_commit_event_confirmado(M, E)          # NK1.3 r.1-bis (prefijo PRE-COMMIT
                                                                  # + commit event canónico en O):
                                                                  #  · sha256(bytes(E)[0:O]) == H
                                                                  #  · un registro empieza EXACTAMENTE en O
                                                                  #  · su id == M.evento_confirmado_id
                                                                  #  · tool == "turno.confirmar", tipo ∈ NK1.10
                                                                  #  · datos == M (campo a campo)
              ∧  E[commit_event.id] === U.commit_event (byte a byte)   # binding fuerte mientras U existe
              ∧  M.evento_confirmado_id == commit_event.id
              ∧  el registro de commit empieza EN O y NO existe una discrepancia física no explicada
                 en el punto de commit
              ∧  len(S) == TARGET.sesion_bytes_confirmados
              ∧  sha256(bytes(S)[0:TARGET.sesion_bytes_confirmados]) == TARGET.sesion_prefix_sha256   # C-2
              ∧  len(N) == TARGET.narrativa_bytes_confirmados
              ∧  sha256(bytes(N)[0:TARGET.narrativa_bytes_confirmados]) == TARGET.narrativa_prefix_sha256  # C-2
              ∧  sha256(bytes(E)[0:TARGET.eventos_byte_offset]) == TARGET.eventos_prefix_sha256        # C-1
              ∧  commit_event_orden == (len(suboperaciones) - 1) si hay subops, else 0
              ∧  U.sesion_objetivo_frontier == frontier_objetivo_esperado(U)   # NK7.4 (N20)
INVALID     : ninguna de las anteriores, o cualquier comprobación de integridad falla
```

**`len(E)` NO se compara con `O`.** `O` es el **inicio** del evento de commit, no el EOF: tras el
commit, `len(E) == O + len(bytes_canónicos(C))` **más**, si existe, la cola legítima de una `U`
**posterior** (bytes posteriores al commit que `atribuir_tail` adjudica contra esa `U`, NK11.4-bis B).
**Prohibido** exigir `len(E) == O` (era el defecto) y **prohibido** tratar la cola posterior legítima
como corrupción. La igualdad **exacta** `len(E) == O + len(C)` sólo se exige cuando **no** existe una
`U` posterior con efectos sobre `E`.

**`M == COMMIT_PENDIENTE` no es `TARGET` ni `INVALID`.** Es el estado durable normal del orden real
R0-03 (`guardar_estado`: escribir estado **y luego** apendar el evento; ver `transicion.py`): `M` ya
está escrito como `TARGET` pero el evento de commit aún no está en `E`, de modo que `E` termina en `O`.
La recuperación lo completa apendando el **MISMO** `commit_event` canónico ya persistido en `U`
(cero reconstrucción, cero nuevo `id`/`timestamp`); tras el append se reclasifica y debe dar `TARGET`
(NK9.7 idempotente).

`M == PREDECESSOR` **no** se decide por «ejes coherentes» (no era decidible: `U` no guardaba los
campos del predecesor); se decide por la **prueba de predecesor**. `M == TARGET` se decide por
**campos** (TODOS los campos canónicos del `EstadoPartida` v2); la huella `commit_target_sha256` es la
comprobación **rápida** y la igualdad de campos es el juez. `INVALID` incluye: `U` no es `CLASE-B`;
`M` no iguala `prueba_manifest` ni el `TARGET`; `M == TARGET` pero `commit_event.id` ausente de `E`
tras la reparación; mismo `id` con payload distinto; el commit event no empieza exactamente en `O`;
la huella del prefijo pre-commit no casa; fronteras distintas; `commit_event_orden` incoherente; hueco
en la cobertura contigua.

**Carga canónica del commit (SK-15, F-07).** El preflight **no** se satisface con
`Evento.model_validate` más la huella del `TARGET`: **exige** que el `commit_event` persistido sea el
**canónico** de su clase. Son `INVALID` (cero despacho, cero escrituras):

- un `id` que **no** sea `uuid5(NAMESPACE_R1_05, f"{c}:{turno_tx_id}:commit").hex`;
- un `tipo` fuera de la tabla de NK1.10 para `U.tipo_unidad`;
- un `tool != "turno.confirmar"`;
- un `datos` que no contenga el `TARGET` canónico completo (o que difiera de él en cualquier campo);
- un `commit_event_orden != (len(suboperaciones) - 1)` (o `!= 0` sin suboperaciones);
- `U.sesion_objetivo_frontier != frontier_objetivo_esperado(U)` (NK7.4).

Sin estas comprobaciones, una `CLASE-B` autoconsistente con un evento aleatorio pasaría `PREDECESSOR` y
se despacharía: el defecto que esta cláusula cierra.

**Verificación del commit tras el cleanup (sin `U`).** Una vez hecho el `unlink` de `U`, el bucket
`TARGET` de este preflight ya no aplica (no hay `U`), pero la integridad del estado confirmado de `E`
**sigue siendo verificable** con `M` + `E` solos, por `verificar_commit_event_confirmado(M, E)
(NK1.3 r.1-bis)` — el ancla es el propio `M`, **no** un `commit_event_sha256` (que sería
autorreferencial). El arranque lo ejecuta en el escalón 0.b-0 de NK8.3 / NK11.2-bis. **No** se
"inventa" que `evento_confirmado_id` basta: se verifica el **contenido** del commit event contra `M`.

| clasificación | acción | prohibido |
|---|---|---|
| **PREDECESSOR** | **un** despacho de `turno.confirmar(target=TARGET, eventos=[commit_event])`; reclasificar tras él (debe dar `TARGET`) | — |
| **COMMIT_PENDIENTE** | completar el append del **mismo** `commit_event` persistido (R0-03), sin reconstruirlo; reclasificar tras él (debe dar `TARGET`) | construir un evento nuevo; cambiar `id`/`timestamp` |
| **TARGET** | **NO** se despacha: cero escritura de estado, cero re-evento, cero apéndice, **cero incremento de `turno`**; verificar `verificar_commit_event_confirmado(M, E)` + `unlink U` + `fsync(dir)`. Si el `unlink` ya estaba hecho ⇒ **CERRADO** | despachar, escribir, incrementar |

**`TARGET` significa que el commit físico YA está demostrado** —no que se vaya a hacer—. **Nunca** se
clasifica `TARGET` **antes** del commit; **nunca** se `unlink`a `U` antes de verificar `M == TARGET` y
`E[commit_event.id] == U.commit_event` (byte a byte). Un `TARGET` **exacto** ⇒ **cero re-despacho**
(idempotente, NK9.7).
| **INVALID** | `RECOVERY_REQUIRED` con motivo accionable | cero despacho, cero escrituras |

### NK9.5 — `TARGET` — objeto derivado, no un estado global

`TARGET` es un `EstadoPartida` v2 **completo y canónico** (no un after-state abstracto): se
**recompone** de forma determinista desde `(M, U, pruebas)` al preparar el commit, y se persiste sólo
su huella. **Es recomputable; no se persiste.**

```
TARGET := M_actual con
    id := uuid5(NAMESPACE_R1_05, f"{c}:{turno_tx_id}:manifest")  si M NO existe (bootstrap)
          M.id  si M existe (el id del manifest NO cambia de unidad en unidad)
    campaña_id := U.campaña_id                            # == directorio (inmutable)
    turno := turno_base + (1 si tipo_unidad == "NORMAL" else 0)
    sesion_id := U.sesion_objetivo_id                     # rol OBJETIVO
    sesion_bytes_confirmados := U.sesion_objetivo_frontier.byte_offset   # dueño único
    sesion_prefix_sha256 := U.sesion_objetivo_frontier.prefix_sha256     # hash FINAL (C-2)
    narrativa_bytes_confirmados := narrativa_bytes
    narrativa_prefix_sha256 := narrativa_prefix_final                    # hash FINAL (C-2)
    eventos_byte_offset := e_precommit_offset                 # INICIO del evento de commit (C-1)
    eventos_prefix_sha256 := e_precommit_sha256               # hash del prefijo PRE-COMMIT (C-1)
    evento_confirmado_id := commit_event.id               # preasignado y ya persistido
      # ORDEN (SK-15): `commit_event.id` es función pura de `(campaña_id, turno_tx_id)` (NK1.10) y
      # por tanto se deriva ANTES de recomponer el TARGET; el COMMIT (NK9.2) construye el evento una
      # sola vez en su paso 6 y lo persiste en el 7. El TARGET se construye sobre el `id`, no al revés.
      # `eventos_byte_offset` = offset de INICIO del commit event, NO `len(E)` post-append: el prefijo
      # hasheado no contiene al commit event (NO autorreferencia, NK1.3 r.1-bis).
    escena_actual := escena_target (abajo)
    fase_actual := COMBATE si hay combate activo else EXPLORACION
    personaje_activo_id := derivación sin leer M vivo (NK9.6)
    version_schema := 2                                   # la puerta estricta de `M` v2
```

**Coherencia OBLIGATORIA offset/huella en el TARGET (C-2).** Toda posición load-bearing del TARGET
que haya avanzado en esta unidad lleva **su** huella final de prefijo, **no** la heredada del
predecesor. **Prohibido**: `sesion_bytes_confirmados = F+n` con `sesion_prefix_sha256 = h0`
(heredado de `F`). Antes de sellar el `TARGET`, el COMMIT **verifica físicamente** el prefijo
correspondiente y **recomputa** su SHA-256 exacto:

```
sesion_prefix_sha256   := sha256(bytes(S)[0 : sesion_bytes_confirmados])
narrativa_prefix_sha256:= sha256(bytes(N)[0 : narrativa_bytes_confirmados])
eventos_prefix_sha256  := sha256(bytes(E)[0 : eventos_byte_offset])   # prefijo PRE-COMMIT: cubre SÓLO
                                                                      # los bytes anteriores al
                                                                      # commit event (NO incluye C)
```

**Para `E`, la huella es del prefijo PRE-COMMIT (C-1, corrección del ancla de commit).**
`eventos_byte_offset` es el offset de **inicio** del evento de commit canónico y
`eventos_prefix_sha256 = sha256(bytes(E)[0:eventos_byte_offset])`; **NO** cubre el commit event
(autorreferencia imposible: `commit_event.datos` contiene el `TARGET`). **Prohibido**: sellar
`eventos_byte_offset = len(E)` (post-append) o hacer que `eventos_prefix_sha256` dependa de bytes que
contienen `eventos_prefix_sha256`. La coherencia offset/huella de `E` es, por tanto, la del **prefijo
pre-commit**, y el evento de commit se confirma por su identidad/carga canónica (`ConfirmedEventAnchor`,
NK1.3 r.1-bis).

(`sesion_prefix_sha256` puede tomarse de `U.sesion_objetivo_frontier.prefix_sha256`, que es la misma
magnitud por el fold NK7.4; las de `N`/`E` se computan desde la frontera final confirmada.) Un
`TARGET` cuyo offset y huella no casen por construcción ⇒ `RECOVERY_REQUIRED`, cero escrituras: **no**
se sella un `M` que viole su propio validador.

**El `TARGET` es el `EstadoPartida` v2 COMPLETO (SK-15, F-09).** Los campos de arriba son los del
esquema v2 (`esquemas/estado.py`): `id`, `campaña_id`, `personaje_activo_id`, `fase_actual`,
`escena_actual`, `turno`, `sesion_id`, `sesion_bytes_confirmados`, `sesion_prefix_sha256`,
`evento_confirmado_id`, `eventos_byte_offset`, `eventos_prefix_sha256`, `narrativa_bytes_confirmados`,
`narrativa_prefix_sha256`, `version_schema`. **No** es un after-state abstracto ni un diff: es el
objeto canónico completo, con el **mismo** serializador del conmutador (`model_dump_json(indent=2)`),
que es el que produce la huella del pendiente de R0-03.

**Escena (`escena_target`).** Sea `applied_scene_subops` := las suboperaciones de escena
(`nombre == "escena.transicionar"`) con `estado == "APPLIED"`:

```
si applied_scene_subops ≠ ∅:  escena_target := escena_destino_normalizada de la de MAYOR effect_seq
si applied_scene_subops = ∅:  escena_target := escena_actual de PREDECESSOR
```

Reglas: nunca `max()` sobre un conjunto indefinido (el conjunto vacío tiene rama explícita); una subop
`NOT_APPLIED` trailing **no** cambia la escena; una subop `UNDECIDABLE` relevante **bloquea** el commit
(`RECOVERY_REQUIRED`); funciona con unidades sin suboperaciones (escena del predecesor); el orden es
`subop_seq`. `escena.transicionar` **no** escribe `M`: inscribe una suboperación `APPEND_BACKED` con su
destino estructurado y luego apenda `N`. `escena_actual` se materializa en el COMMIT y sólo ahí.

**El tipo `transicion_escena` tiene UN productor.** `narrativa.registrar` **rechaza** el tipo
`transicion_escena` (no está en el `enum` de su schema y su `ejecutar` lo rechaza con mensaje
accionable): el **único** productor es `escena.transicionar`, que inscribe la suboperación
`APPEND_BACKED` de escena con su prueba y su `escena_destino_normalizada` **antes** del efecto. El
destino de `N` (`tags[1]`) y el destino de `U` son **el mismo** valor, con **un** dueño por escrito.

### NK9.6 — Autoridad de los ejes vivos

**`fase_actual`** es el estado para el **siguiente** input, no un historial. R1-05 materializa **sólo**
`{COMBATE, EXPLORACION}`: `COMBATE` si existe combate activo, `EXPLORACION` en otro caso. `SOCIAL`,
`VIAJE`, `GESTION` y `DESCANSO` **se declaran no materializables** en R1-05 por falta de señal real en
el árbol. **Prohibido** usar `DESCANSO` como «la última acción fue descansar».

**`personaje_activo_id`** es un **sink**: se **deriva** en el COMMIT. Precedencia **determinista**:

| # | fuente | cuándo manda | lectura permitida |
|---|---|---|---|
| 1 | combate activo (con `personaje_id`) | siempre que exista | sí: estado operativo vigente, no un checkpoint |
| 2 | `M.personaje_activo_id` del **PREDECESOR** (`U.prueba_manifest.representacion`) | cuando (1) no aplica **y** el valor del predecesor es **válido** (ficha existente) | **sí, obligatorio**: preservar el eje válido. Se lee la **copia probada** del BEGIN, no el `M` vivo |
| 3 | último combate de la campaña | cuando (1) y (2) no aplican | sí |
| 4 | única ficha de la campaña | cuando (1)-(3) no aplican | sí |
| 5 | ninguna ⇒ `None` | cuando hay varias fichas sin señal | — |

Se **prohíbe** derivar del `M` vivo durante la unidad y usar fuentes no enumeradas (heurísticas,
`mtime`, «el más reciente»). Efecto observable: un commit administrativo **nunca** vacía ni cambia el
personaje activo si ya había uno válido. En el bootstrap se calcula **sin** `M` (fuentes 1, 3, 4; la 2
aporta `None` por construcción).

### NK9.7 — Idempotencia del COMMIT

- **`turno`:** el valor destino es **función** de `(U.turno_base, U.tipo_unidad)`, no de un contador
  leído tras el crash. Repetir el COMMIT N veces produce el mismo `TARGET`.
- **`commit_event_id`:** función determinista de `(c, U.turno_tx_id)`. Segunda ejecución ⇒ mismo `id`.
- **operaciones `APPLIED`:** su clasificación es estable; no se re-despachan.
- **`unlink`:** `missing_ok=True`; idempotente.

| estado observado | veredicto | acción |
|---|---|---|
| `commit_event.id ∈ E` y `U` ausente | unidad cerrada | verificar `verificar_commit_event_confirmado(M, E)` (NK1.3 r.1-bis); nada más |
| `commit_event.id ∈ E` y `U` presente con `M == TARGET` | COMMIT hecho, cierre incompleto | verificar `verificar_commit_event_confirmado(M, E)` → `unlink U` → `fsync dir` |
| `commit_event.id ∉ E` y `U` presente con `M` predecesor | COMMIT no hecho | `PREDECESSOR`: reintentar el COMMIT completo con el **mismo** evento |
| `commit_event.id ∉ E` y `U` presente con `M == TARGET` (**`E` termina en `O`**) | COMMIT a medias (orden R0-03: estado antes de evento) | **`COMMIT_PENDIENTE`**: completar el append del **mismo** `commit_event` persistido; reclasificar ⇒ `TARGET` |
| `commit_event.id ∉ E` y `U` ausente | inconsistente | `RECOVERY_REQUIRED` |
| `commit_event.id ∈ E` pero `M` no es ni predecesor ni `TARGET` | integridad | `RECOVERY_REQUIRED` |

---

## NK10 — Reconciliación

### NK10.1 — Frontera dura

R1-05 **sólo** reconcilia la evidencia de una unidad **existente** que R1-05 **misma** produjo. Si
**no** hay `U` y las fronteras del manifest/log/sesión parecen históricas/obsoletas/no probables,
R1-05 **no** inventa «pruebas de unidad»: **fail-closed** (`RECOVERY_REQUIRED`) ⇒ **R1-06**.

| caso | qué es | quién lo cierra |
|---|---|---|
| **(A) evidencia de R1-05** — una `U` **existente** cuyo estado de frontera es demostrable desde las **pruebas del propio protocolo** | protocolo interno de R1-05, durante la recuperación/admisión de esa `U` | **R1-05** (esta primitiva) |
| **(B) reconciliación histórica/legada** — un `M` v1 migrado con fronteras `null`, o cualquier storage cuyo `S`/`E`/`N` no esté cubierto por pruebas del protocolo | decisión de producto sobre datos sin prueba | **R1-06**; R1-05 falla cerrado |

**Prohibido:** abrir una unidad nueva (`CONTROL_CIERRE` u otra) para reconstruir una unidad
desaparecida; inventar pruebas de unidad; fabricar fronteras legadas; apendar un evento administrativo
fuera de la unidad; exigir un `S` que no es medible. **La invocación automática desde el arranque no
existe** en ninguna fase por diseño (sería «fabricar CLEAN»).

### NK10.2 — `reconciliar_unidad_existente(U)` — procedimiento de recuperación

```
reconciliar_unidad_existente(c, U) -> RECONCILIADO | RECHAZADO(motivo)
  pre-A: U EXISTE y es válida. NO se abre ninguna unidad nueva.
         Si no hay U -> RECHAZADO(sin_unidad) y la admisión devuelve RECOVERY_REQUIRED
                        (el caso histórico/legado es R1-06, NO se reconcilia aquí)
  pre-B: M existe y version_schema == 2
  pre-C: TODAS las fronteras a reconciliar son DEMOSTRABLES por pruebas de ESA U (caso A).
         Si alguna frontera es `null` porque el M viene del MIGRADOR v1→v2 o de un storage legado
         SIN prueba (caso B) -> RECHAZADO(legado) y M SIN CAMBIOS.

 1. reparar R0-03 si procede                       # SIEMPRE primero
 2. re-leer los artefactos del predecesor (E, S, N según el caso)
 3. ADJUDICAR cada EfectoPersistido de ESA U con su prueba
 4. convertir según prueba a APPLIED / NOT_APPLIED / UNDECIDABLE (durable, en U)
        · UNDECIDABLE -> RECHAZADO vía RECOVERY_REQUIRED (fail-closed, cero escrituras)
 5. para cada NOT_APPLIED: RECOVER_EFFECT (NK6.1) — RE-ADJUDICAR PRIMERO; sólo si sigue
    NOT_APPLIED, ejecutar el replay_envelope (si replayable) y RE-ADJUDICAR otra vez
 6. persistir U actualizada (una escritura atómica)
 7. VOLVER AL MISMO CICLO (NK8): la reconciliación NO es un desvío y NO es un final alternativo
 8. PREPARE normal (NK9.3) cuando TODOS los efectos están APPLIED
 9. el commit es EL MISMO commit_event canónico de la unidad (NK9.3): mismo `id` derivado del
    `turno_tx_id`, `tipo` el de SU clase de unidad, NUNCA un tipo propio de reconciliación
10. COMMIT normal (NK9) -> TARGET.evento_confirmado_id := commit_event.id
      · TARGET recomputado con las reglas de SU clase: NORMAL produce turno := turno_base + 1 —
        la reconciliación NO lo salta
11. TARGET/CLEANUP normales: verificar, unlink U, fsync(dir)
      M.id NO cambia; sólo las fronteras demostrables pasan a su valor probado.
      La reconciliación NO realiza mutaciones propias adicionales sobre S/N. S/N sólo pueden
      cambiar como consecuencia de los replays exactos de los efectos originales del paso 5.
```

**Reglas duras.**

- **NO existe** (prohibido expresamente): un **commit alternativo**; un **ID de commit nuevo**; un
  **payload de reconciliación especial**; un **evento de recuperación propio** separado del commit
  canónico; y un **`CONTROL_CIERRE` artificial**. La reconciliación **genera los mismos eventos que ya
  existían**: los de los efectos originales adjudicados y el `commit_event` canónico de la unidad.
- **RECONCILIATION-OWNED WRITES = 0:** sin nuevo append narrativo/sesión, sin evento de recovery, sin
  payload de recovery, sin segundo camino de commit. **PERO** puede invocar el **replay exacto de un
  efecto original**; si ese efecto era `APPEND_BACKED` sobre `S`/`N`, **ese** replay puede escribir
  `S`/`N`. El guard/test distingue el **origen de la mutación**, no «ningún write durante la
  reconciliación».
- `reconciliar_unidad_existente` **no** es una operación de `U`, ni un `EfectoPersistido`, ni un
  dueño de prueba: es un **procedimiento**. Conserva el `tipo_unidad` y el `turno_tx_id` de la `U`
  existente.
- Propiedades exigidas: **idempotente** (segunda invocación sobre un `M` ya reconciliado ⇒
  `RECHAZADO(ya_reconciliado)`, cero escrituras); **cero adivinación** (toda frontera sale de una
  prueba del protocolo, nunca de un `stat` sobre un artefacto sin prueba); **cero `mtime`**; **una**
  escritura de `M`; **una sola acción** para un disco dado.

**Matriz de reconciliación.**

| # | disco | qué se comprueba | clasificación | acción |
|---|---|---|---|---|
| J1 | unidad cerró su efecto pero `M` quedó por detrás; fronteras demostrables | `pre-C` | `RECONCILIADO` | una escritura de `M` por `turno.confirmar`; `evento_confirmado_id := commit_event.id` |
| J2 | `M` v1 migrado (fronteras `null`, caso B) | `pre-C` falla ⇒ legado | `RECHAZADO(legado)` | `M` **sin cambios**; la admisión sigue `RECOVERY_REQUIRED`; es **R1-06** |
| J3 | segunda invocación sobre un `M` ya reconciliado | idempotencia | `RECHAZADO(ya_reconciliado)` | cero escrituras |
| J4 | `E` con línea corrupta en la frontera | validadores estrictos | `RECHAZADO` | `M` sin cambios |
| J5 | hay `U` presente (unidad abierta) | `pre-A` | **no** es rechazo de la reconciliación de evidencia: la `U` abierta se resuelve **por el ciclo NK8 normal**, que opera sobre esa misma `U` | la vía **legada** sí rechaza por `ya_hay_unidad` |
| J6 | la reconciliación debe cerrar su COMMIT canónico | tras el COMMIT, el commit event empieza en `M.eventos_byte_offset` con `id == M.evento_confirmado_id` y `datos == M` (`verificar_commit_event_confirmado(M, E)`); sin `U` posterior, además `tail(E) == M.evento_confirmado_id` | `RECONCILIADO` | el **mismo** commit canónico de la unidad; **cero** eventos propios |

---

## NK11 — Admisión y FASE 0

### NK11.1 — FASE 0 — validación pura antes del BEGIN

**Todo** punto de entrada externo ejecuta una **FASE 0 read-only** antes de `BEGIN`. La FASE 0 **no
escribe nada**: ni `U`, ni `S`, ni `N`, ni `E`, ni `M`, ni el registro de campaña, ni `P`. Si falla ⇒
**ERROR con CERO escrituras** y el protocolo no arranca. `INVALID REQUEST ⇒ ZERO WRITES` incluye cero
`U`, cero `tool_call`/`tool_result` en `S`, cero entrada narrativa y cero `Evento`.

**ZERO WRITES se mide DESDE la admisión de la petición externa, no desde el arranque del proceso.**

| fase | qué hace | ¿puede escribir? |
|---|---|---|
| **ADMISIÓN / RECUPERACIÓN de estado pre-existente** | `reparar_transiciones` (R0-03), cierre de un `P` colgado, recuperación de una unidad abierta (NK8.3) | **sí, legítimamente**: son reparaciones de estado previo, no efectos de la petición nueva |
| **FASE 0 de la petición nueva** | validación pura A/B/C/D | **no, nunca** |

Una recuperación puede **avanzar** (reparar `P`, ejecutar un replay `NOT_APPLIED` probado) y **después**
toparse con un `UNDECIDABLE`; lo que se asevera es que el corte `UNDECIDABLE` produce **cero escrituras
posteriores a él**, no que el proceso entero haya escrito cero.

**Alcance de FASE 0.** «Toda petición inválida se rechaza antes de cualquier llamada al modelo» es
**imposible** para los argumentos del LLM: `AgenteDM.responder` apenda el `user` y **luego** llama al
modelo; los `ToolCall` con sus `argumentos` no existen hasta que la respuesta llega.

| origen de la petición | qué se promete | cuándo se valida |
|---|---|---|
| `/tool` y comandos cómodos | FASE 0 **completa** (bloques A/B/C/D) **antes** del `BEGIN`; cero escrituras, cero llamada al modelo | antes de `admitir_unidad` |
| argumentos de un `ToolCall` del modelo | validación de **bloque A** (schema) **antes del INTENT de esa tool** y de su efecto; **no** se afirma que la unidad, el `user` apendado o la llamada al modelo no hayan ocurrido — ya ocurrieron | `JOIN-FASE-0`, en el despacho de esa tool |
| argumentos internos (`resumen.*`, `cierre_sesion`, `escena.transicionar`) | sin FASE 0 propia: son **JOIN** de la unidad vigente y su validación es la de su tool | — |

Para un `ToolCall` inválido la promesa es: **cero efectos de dominio, cero escrituras de esa tool,
cero `Evento`, cero suboperación**, y la unidad `NORMAL` en curso sigue su curso con `ok=False`.

**La frontera de FASE 0 — cuatro bloques y sólo cuatro.**

| bloque | contenido |
|---|---|
| **A. sintáctico / schema** | `validar_argumentos_herramienta(h, args)`: depende sólo de `(h.schema, args)`: puro y decidible |
| **B. capacidad** | la tool es `INTERNAL` y la capacidad solicitada es externa ⇒ `HerramientaNoAccesible` |
| **C. identidad / binding** | `campaña_id` / `sesion_id` / `aventura_id` |
| **D. precondiciones read-only** | condiciones decidibles sobre el estado actual **sin** efecto |

**El límite, explícito.** Una condición que **sólo** puede conocerse **después** de un efecto **NO**
convierte la petición en inválida pre-BEGIN (resultado de la propia tool, lectura de `M` mutado por la
unidad en curso, artefacto que la unidad aún no escribió, resultado de **otra** tool del mismo turno):
producen un **resultado de ejecución** (`ok=False`), no un `INVALID REQUEST`.

**`JOIN-FASE-0`.** En el despacho de **cada** `ToolCall` del modelo y antes de **cualquier** efecto de
esa tool: (1) resolución por el mismo registro + bloque B; (2) `validar_argumentos_herramienta(h,
tc.argumentos)` — el **mismo** validador único; (3) si falla ⇒ `ok=False` **sin** INTENT, **sin**
suboperación y **sin** efecto; (4) si pasa ⇒ el INTENT durable sigue el orden de NK4. **Prohibido**:
llamar a `ejecutar` de una tool cuyo schema no validó; mover esta validación después del efecto; o
prometer «cero escrituras de la unidad».

**Capacidad `INTERNAL`.** `Herramienta` declara `capacidad: str = "PUBLIC"`; el `Protocol` **no** impone
el atributo a las implementaciones existentes (las tools registradas siguen declarando sólo los seis
miembros actuales) y el default `"PUBLIC"` **no rompe ninguna**.

```
dispatch_api(nombre_api, ctx, *, capacidad=EXTERNAL, **args):
    interno := nombre_api_a_interno(nombre_api)      # por nombre API ("turno_confirmar")
    h       := obtener(interno)                      # y por nombre interno ("turno.confirmar")
    si capacidad == EXTERNAL y h.capacidad == INTERNAL:
        -> HerramientaNoAccesible                    # CERO escrituras, CERO ejecutar
    …validación de schema…
    -> h.ejecutar(ctx, **args)
```

El gate cubre los **dos** vocabularios. **Ninguna excepción, para ninguna tool INTERNAL:** una
herramienta `INTERNAL` **jamás** es invocable por `/tool`, por los comandos cómodos ni por el LLM,
**tampoco** `turno.confirmar`. La única vía de ejecución de `turno.confirmar` es el despacho
**programático del coordinador** con capacidad solicitada `INTERNAL`. `esquemas_disponibles` **omite**
las `INTERNAL`. **Prohibido** una constante con forma de lista de nombres de tools a ocultar fuera del
registro. **Tools `INTERNAL` en R1-05: sólo `turno.confirmar`.**

### NK11.2 — Admisión — predicado exacto

```
admitir_unidad(campaña_id) -> ADMITIDO | RECOVERY_REQUIRED(motivo) | BOOTSTRAP_REQUERIDO | DELEGADO_R1_06

 0. GATE DE STORAGE (SK-5): el orden de recuperación es el de NK8.3 paso 0 y de NK11.2-bis, y no se
      reordena:
      (0.a) reparar_transiciones(c) SIEMPRE primero (R0-03: sanear_cola de `E` + cerrar `P`);
      (0.b) VALIDACIÓN ESTRUCTURAL FÍSICA a EOF (NK11.4-bis A) del storage que la recuperación de
            R1-05 vaya a usar; un record roto o truncado -> FAIL CLOSED (RECOVERY_REQUIRED, cero
            replay, cero append, cero escritura de U/M). La validación estructural NO compara con
            la frontera confirmada: un EOF físico mayor que la frontera es la COLA PENDIENTE.
      (0.b-bis) ADJUDICACIÓN DE LA COLA PENDIENTE (NK11.4-bis B): exacta -> APPLIED/NOT_APPLIED;
            divergente/no atribuible -> UNDECIDABLE (cero escrituras).
 1. reparar_transiciones(c)                       # ya ejecutado en (0.a); idempotente
      TransicionPendienteNoResolvible -> RECOVERY_REQUIRED(ruta de P)
 2. validar U (validar_U):                        # SÓLO tras (0.b): la validación estructural es el GATE
      ilegible / formato desconocido / version_schema != 2 -> RECOVERY_REQUIRED
      INVALID (incluye commit_event:null o bloque de preparación incompleto) -> RECOVERY_REQUIRED
      CLASE_A (tres claves ausentes) -> RECUPERAR_UNIDAD (NK8.3); NUNCA se delega al preflight
                                        (que exige CLASE-B); CONTROL_BOOTSTRAP -> NK11.3
      CLASE_B (tres claves presentes y coherentes) -> RECUPERAR_UNIDAD (NK8.3)
      en TODOS los casos de U presente: RECOVERY_REQUIRED si la recuperación no concluye
      ausente -> seguir
 3. cargar M:
      ausente             -> clasificar_storage(c) (NK12.3)
                               clase A (storage) -> BOOTSTRAP_REQUERIDO
                               clase B (storage) -> DELEGADO_R1_06
      ErrorEstadoInvalido -> RECOVERY_REQUIRED        # "no lo entiendo" ≠ "no hay frontera"
      version_schema == 1 -> RECOVERY_REQUIRED        # v1 => migración + reconciliación (NK14.1)
      version_schema != 2 -> RECOVERY_REQUIRED
      v2 válido           -> seguir
 4. validar E ESTRUCTURALMENTE a EOF (NK11.4; pregunta (A) de NK11.4-bis)  # sobre el log COMPLETO
      # La comparación con la frontera confirmada NO es de integridad: un EOF físico mayor que
      # `M.evento_confirmado_id` es la cola pendiente, adjudicada por NK11.4-bis (B).
 5. tail_físico(E) tras el prefijo pre-commit: el estado confirmado de `E` es `ConfirmedEventAnchor`
      (NK1.3 r.1-bis). Si `tail_físico(E) == M.evento_confirmado_id` (sin cola posterior) -> frontera
      confirmada al día; si hay registros DESPUÉS del commit event -> cola pendiente de una `U`
      posterior, admisible SÓLO por atribución exacta (NK11.4-bis B); si el registro en `O` no es el
      commit event esperado, o su huella/carga difiere -> FAIL CLOSED; si `len(E) < O + len(C)` ->
      truncación / registro incompleto en `O` -> FAIL CLOSED -> RECOVERY_REQUIRED
      (el `COMMIT_PENDIENTE` —completar el append del mismo `commit_event` persistido— sólo es
      recuperable con `U` presente: NK9.4; sin `U` la reconstrucción de `C` está prohibida)
 6. sesión exacta (validador ESTRICTO):
      M.sesion_id es None -> RECOVERY_REQUIRED
      resolver la ruta de M.sesion_id; ausente -> RECOVERY_REQUIRED
      campaña_de_apertura() == M.campaña_id -> si no, RECOVERY_REQUIRED
      M.sesion_bytes_confirmados no es None Y validar_sesion_estricto(S, frontera=…) OK
 7. narrativa exacta (validador ESTRICTO):
      M.narrativa_bytes_confirmados no es None Y validar_narrativa_estricta(N, frontera=…) OK
      y M.escena_actual coherencia: == "" ∨ == escena_destino del tags[1] de la ÚLTIMA entrada
      transicion_escena con offset < narrativa_bytes_confirmados
 8. identidades: M.campaña_id == campaña resuelta; M.sesion_id != None; el evento de commit
      confirmado existe y casa (escalón 0.b-0: `verificar_commit_event_confirmado(M, E)`);
      no existe transicion_pendiente.json; M.version_schema == 2
 9. ADMITIDO -> NORMAL / TOOL / CONTROL_* permitidos
```

**Precedencia exacta (SK-5, F-13), sin excepción (idéntica a NK11.2-bis):**

```
(1) R0-03 SÓLO por su protocolo  ->  (2) VALIDACIÓN ESTRUCTURAL a EOF de E/N/S [y de los artefacts
    relevantes] —sin exigir que el target PLANIFICADO de una CREATE_BACKED INTENT exista (NK11.4-ter)—
    ->  (3) VERIFICAR EL PREFIJO CONFIRMADO de cada artifact confirmado (S/N/**E**, NK1.3)  ->  (4) RECONCILIAR
    el CREATE pending/targets (NK11.4-ter)  ->  (5) ATRIBUIR LOS TAILS (`atribuir_tail`, NK11.4-bis B)
    ->  (6) ADJUDICAR LOS EFFECTS (`RECOVER_EFFECT`, NK6.1)  ->  (7) CONTINUAR la `fase_ejecucion` de la
    unidad (NK8.3bis) y `PREPARE`/COMMIT si es terminal  ->  (8) reparar las proyecciones derivadas si
    aplica (`bitacora.md`, NK8.4bis)  ->  (9) SÓLO ENTONCES FASE 0 de la petición nueva  ->  (10) BEGIN
    de la unidad nueva
    # si algo del storage necesario está estructuralmente roto -> FAIL CLOSED en (2), sin replay ni
    # append de R1-05. **No existe otra precedencia viva.**
```

**La FASE 0 de la petición nueva NO precede a la recuperación de una `U` existente.** «Cero
escrituras antes del BEGIN» se refiere a las escrituras **atribuibles a la petición NUEVA**; las
escrituras necesarias para recuperar trabajo **previo** (reparar `P`, replay exacto de un `NOT_APPLIED`
probado, publicación de un `APPLIED`, continuación desde la fase, regeneración de la proyección
derivada) **no** pertenecen a la petición nueva y son legítimas (NK11.1).

**Ningún lector tolerante es oráculo de adjudicación** sin el escalón (2) sobre el mismo storage
(E2): `buscar_por_id`/`_lineas_crudas` (que **omiten** líneas no-JSON: `estado/eventos.py:75-107`)
se usan **sólo** sobre un log ya probado válido en estricto, o se sustituyen por un lector estricto
equivalente. La decisión de **cómo** factorizarlo es del PLAN; la **precedencia** es de este kernel.
**Prohibido** usar `buscar_por_id` (camino productivo) como **oráculo** de reclasificación sobre un
log NO validado en estricto: un `NOT_APPLIED` obtenido así produciría un append sobre un log corrupto.

**Cualquier tail extra ⇒ se adjudica, no se rechaza en seco (NK11.4-bis).** Los pasos 4-7 convierten
la admisión en un **chequeo de integridad**, no en una inferencia. Un **fallo estructural** produce
`RECOVERY_REQUIRED` con motivo accionable y **cero** escrituras, **cero** llamadas al modelo y
**cero** apéndices de `S`. **No existe** la rama «no entiendo ⇒ sigo». Pero un **EOF físico mayor que
la frontera confirmada** **no** es corrupción por sí mismo: es una **cola pendiente** que se adjudica
exactamente (paso 3-bis / NK11.4-bis).

**Con `U` presente NO se rechaza en seco: se RECUPERA.** Toda `U` que deserialice (`CLASE_A` o
`CLASE_B`) se entrega a `RECUPERAR_UNIDAD`. `RECOVERY_REQUIRED` se devuelve **sólo** cuando la
recuperación **no puede concluir**.

**Frontera de escena de la admisión.** «Destino» es **`tags[1]`** (posición fija, validada); «última»
es la **última entrada física** de `N` con `tipo == "transicion_escena"` cuyo offset de inicio sea
`< M.narrativa_bytes_confirmados`; **no** se parsea prosa ni `titulo`. Si la última entrada
`transicion_escena` confirmada no tiene `tags[1]` válido ⇒ `RECOVERY_REQUIRED`.
`M.escena_actual == ""` es válido **sólo** si no hay ninguna entrada `transicion_escena` confirmada.

### NK11.2-bis — Precedencia ÚNICA de arranque / recuperación / FASE 0 (SK-5, F-13)

Esta es la **única** precedencia de arranque. Ninguna otra sección la reordena ni la contradice.

```
1. REPARACIÓN R0-03 de bajo nivel        # `reparar_transiciones`: sanear_cola de E + cerrar P por huella
2. VALIDACIÓN ESTRUCTURAL ESTRICTA a EOF  # de los artifacts relevantes (E, S, N y los que se toquen);
      # SIN exigir que el target PLANIFICADO de una CREATE_BACKED INTENT exista (NK11.4-ter)
3. VERIFICAR EL PREFIJO CONFIRMADO de cada artifact ya confirmado (S, N **y E**)
      # sha256(bytes[0:F]) == F.prefix_sha256 (NK1.3); para E: sha256(bytes(E)[0:M.eventos_byte_offset])
      # == M.eventos_prefix_sha256 (prefijo PRE-COMMIT) y ADEMÁS el evento de commit canónico que
      # empieza en M.eventos_byte_offset con id == M.evento_confirmado_id y datos == M
      # (verificar_commit_event_confirmado, NK1.3 r.1-bis). Mismatch de igual tamaño -> FAIL CLOSED
      # (C-1/C-2). `len(E) > O` NO es error: es el commit event y/o la cola de una U posterior.
4. RECONCILIAR el CREATE pending / los targets (NK11.4-ter): el objetivo planificado-no-creado es
      NOT_APPLIED (ausencia esperada); el creado exacto es APPLIED; parcial/divergente/colisión/campaña
      ajena -> RECOVERY_REQUIRED
5. ATRIBUIR LOS TAILS con `atribuir_tail` (NK11.4-bis B), en orden `effect_seq`
6. ADJUDICAR LOS EFFECTS: `RECOVER_EFFECT` de cada efecto (NK6.1) + persistir el estado durable
7. CONTINUAR la `fase_ejecucion` de la unidad (NK8.3bis): re-adjudicar, derivar el trabajo siguiente,
      continuar; `PREPARE`/COMMIT sólo si la fase es terminal y todos los efectos APPLIED (NK6.4)
8. REPARAR PROYECCIONES DERIVADAS si aplica      # `bitacora.md` (NK8.4bis, punto 4-bis)
9. SÓLO ENTONCES FASE 0 de la petición NUEVA     # validación pura (NK11.1)
10. BEGIN de la unidad NUEVA
```

**Un solo orden, sin una segunda precedencia viva.** Los escalones (1)-(8) son la recuperación; (9)-(10)
son la petición nueva. **Ninguna** otra sección define otra precedencia.

**Reglas duras.**

1. **La FASE 0 de la petición nueva NO precede a la recuperación de una `U` existente.** Si hay `U`,
   primero se reconcilia/recupera (escalones 3-7); la FASE 0 de la petición nueva viene **después**
   (escalón 9).
2. **«Cero escrituras antes del BEGIN» = escrituras de la petición NUEVA.** Las escrituras necesarias
   para recuperar trabajo **previo** **no** pertenecen a la petición nueva y son legítimas (NK11.1):
   reparar `P`, replay exacto de un `NOT_APPLIED` probado, publicar un `APPLIED`, continuar desde la
   fase, regenerar la proyección derivada.
3. **`bitacora.md` se comprueba en el escalón 8, nunca antes.** No es entrada de recuperación (N29):
   su detección es **después** de completar la recuperación (escalones 1-7) y **antes** de aceptar una
   petición nueva (escalón 9).
4. **Un solo observable durable ⇒ una sola acción (N10).** Para un mismo disco, esta precedencia
   produce una **única** secuencia: no hay una lectura que dé cero escrituras y otra que dé escrituras
   de recuperación ante el mismo estado (el defecto F-13).
5. **Ante `/tool` inválido con unidad pendiente:** se recupera la `U` (escalones 3-7) y **luego** se
   rechaza la petición inválida con **cero escrituras atribuibles a esa petición** (escalón 9). No hay
   contradicción entre «cero escrituras» y «recuperar»: son sujetos distintos.
6. **Un solo arranque, un solo orden.** El escalón (1) es de R0-03 y **nunca** se reordena (NK9.1); el
   escalón (5) es de R1-05 y **nunca** precede al (3).

**`M` ausente: `BOOTSTRAP_REQUERIDO` (clase A storage) o `DELEGADO_R1_06` (clase B storage). Nunca
`NORMAL`/`TOOL`, nunca «seguir».**

### NK11.4-bis — Validación ESTRUCTURAL frente a ADJUDICACIÓN (SK-5, F-01; dos preguntas, no una)

**Una sola función no puede responder a las dos preguntas.** `validar_sesion_estricto(path,
*frontera=…*)` **no** decide la adjudicación: la pregunta (A) es de **integridad física** y la (B) es
de **adjudicación de la cola pendiente**.

**(A) VALIDACIÓN ESTRUCTURAL FÍSICA** — se ejecuta **antes** de cualquier recuperación de R1-05 que
pueda escribir:

```
validar_estructura_fisica(artefacto) -> OK | ROTO
  · parseo COMPLETO hasta EOF          · encoding válido (UTF-8 estricto)
  · records COMPLETOS (todo record termina en su separador)
  · JSON válido en cada record          · schema físico MÍNIMO válido por tipo
  · prefijo confirmado intacto          · identidad / cabecera legítima
```

Un record roto o truncado ⇒ **FAIL CLOSED** (cero escrituras de R1-05). **Ningún lector tolerante es
oráculo.** **IMPORTANTE:** que el EOF físico **exceda** la frontera confirmada **no** es, por sí solo,
corrupción: es la **cola pendiente** que juzga (B). La pregunta (A) **no** compara con la frontera.

**(B) ADJUDICACIÓN DE LA COLA PENDIENTE — `atribuir_tail`, la ÚNICA autoridad.** Con `F` :=
frontera **CONFIRMADA** (con su `prefix_sha256` verificado, NK1.3) y `P` := EOF **físico**.

```
atribuir_tail(U, artifact, frontier) ->  mapa { effect_seq -> APPLIED | NOT_APPLIED | UNDECIDABLE }

  # ENTRADA: el prefijo confirmado YA verificado (sha256(bytes[0:F]) == frontier.prefix_sha256); los
  #          bytes [F:P]; los efectos PENDING de ESA U que afectan a ESE artifact; el orden global
  #          `effect_seq`.
  # Si el prefijo NO verifica -> FAIL CLOSED antes de entrar aquí (NK1.3): no hay atribución.

  si P == F:  no hay cola pendiente: todos los efectos PENDING del artifact -> NOT_APPLIED.

  si P > F:   # procesar los efectos de la MISMA U sobre ESE artifact en `effect_seq` CRECIENTE
    cursor := F
    para cada effect e (de ESA U, sobre ESE artifact) en `effect_seq` creciente:
        si e no es APPEND replayable (o es residuo104):  continuar (su adjudicación es la de su clase)
        seg := e.bytes_canonicos_hex        # bytes EXACTOS de e
        si los bytes [cursor : cursor+len(seg)] coinciden EXACTAMENTE con `seg`:
            e -> APPLIED ; cursor := cursor + len(seg)      # cursOR avanza
        sino:
            # el siguiente segmento físico NO coincide con los bytes canónicos de e
            si cursor == P:   e -> NOT_APPLIED
            sino:             e -> UNDECIDABLE              # bytes no explicables
            # los efectos POSTERIORES dependientes NO pueden asumirse APPLIED
            para todo effect posterior f:   f -> UNDECIDABLE
            FAIL CLOSED (fin)
    # tras procesar todos: si cursor alcanza EOF exactamente, la cola está ENTERAMENTE explicada
    si cursor == P:
        # todo APPLIED
    sino:                                              # cursor < P : quedan bytes NO explicados
        el efecto que debería seguir -> UNDECIDABLE     # bytes extra inexplicados

  si P < F:   TRUNCADO -> fallo de integridad: RECOVERY_REQUIRED, cero escrituras.
```

**Reglas duras.**

1. **UNA sola función de atribución.** No existe una segunda regla de tail attribution. Reglas locales
   como «`size > offset_final_esperado` ⇒ `APPLIED`» (o cualquier equivalente que mire sólo la ventana
   de un efecto y el `size` total) están **prohibidas**: la decisión la toma `atribuir_tail`.
2. **Un effect puede clasificarse `APPLIED` aunque el EOF físico esté MÁS ALLÁ de su propio
   `offset_final`** — **sólo si TODOS los bytes posteriores hasta EOF quedan explicados exactamente
   por effects POSTERIORES de la MISMA U en `effect_seq`**. Si queda un byte extra inexplicado ⇒
   `UNDECIDABLE` (nunca `APPLIED`).
3. **El cursor llega a EOF antes de un effect ⇒ ese effect = `NOT_APPLIED`** y los effects posteriores
   **dependientes** NO pueden asumirse `APPLIED`; su adjudicación es `UNDECIDABLE`.
4. **Bytes no explicables exactamente ⇒ `UNDECIDABLE` / fail-closed.** **Nunca**: «ventana coincidente +
   bytes extra inexplicados ⇒ `APPLIED`».
5. **Las dos preguntas se contestan por separado, con funciones distintas.** Prohibido un único
   `validar_sesion_estricto(path, frontera=…)` que devuelva `BYTES_EXTRA`/`TRUNCADO` **y** se use como
   veredicto de adjudicación. Con `U` en `INTENT`, append físico completo `F+n` y crash antes de
   actualizar `U`, `frontera=F` daría `BYTES_EXTRA` y `frontera=F+n` daría `TRUNCADO`: **ninguna
   frontera única cubre ambos observables válidos**. Por eso (A) no mira la frontera y (B) atribuye la
   cola por `effect_seq`.
6. **Nunca se escribe encima de una cola no atribuida.**
7. **El prefijo confirmado es intocable y se verifica PRIMERO.** `sha256(bytes[0:F]) == F.prefix_sha256`
   (NK1.3) es el gate de (B): una cola legítima **nunca** autoriza a modificar `[0:F]`.
8. **Un solo oráculo de existencia para `EVENT_BACKED`:** `buscar_por_id` sobre un log **ya probado
   válido en estricto** (NK11.4), o un lector estricto equivalente.
9. **Un disco ⇒ una clasificación.** `atribuir_tail` es un predicado total: para el mismo disco y la
   misma `U` devuelve el MISMO mapa de adjudicaciones. No depende del llamador, ni de la clase, ni de
   la fase: no existe «una adjudicación para el productor y otra para el validador».

### NK11.4-ter — Ciclo de vida ÚNICO del target creado: CREATE y rotación como una sola máquina

El `CREATE` y la rotación de sesión **no** son dos mecanismos: son **una** máquina con un lifecycle
único. Esta sección es la **única** definición del estado pre-creación, de la clasificación del
`CREATE`, del binding de campaña de la cabecera y de la inicialización de la frontera objetivo.

**ANTES del `CREATE`.** Una operación `CREATE_BACKED` en `INTENT` ligada a un target planificado se
caracteriza por:

- `planned target id` **presente** (`PruebaCreate.id_esperado == U.sesion_objetivo_id == stem(PruebaCreate.ruta)`);
- `target path` real **presente** (`PruebaCreate.ruta` canónica relativa);
- `target frontier = None` (`sesion_objetivo_frontier == null`, NK7.1);
- el fichero target **puede estar AUSENTE**.

La **ausencia** del target es un **ESTADO ESPERADO**, **no** un error estructural: existe un
`CREATE_BACKED INTENT` ligado a ese target. Por eso el gate estructural (NK8.3 paso 0.b, NK11.4-bis A)
**distingue**:

| artifact | ¿debe existir antes de adjudicar? |
|---|---|
| artifact **requerido Y ya confirmado** (el predecesor de `M`, un `E`/`N` con frontera confirmada) | **sí**: su ausencia es `RECOVERY_REQUIRED` (fail-closed) |
| artifact **planificado pero aún no creado** (target de una `CREATE_BACKED INTENT` de esa `U`) | **no**: su ausencia es el **estado inicial esperado** ⇒ `NOT_APPLIED` (replay de la creación, si es replayable) |

**Clasificación del `CREATE` (única).**

```
ruta no existe                                                         -> NOT_APPLIED
ruta existe ∧ bytes == cabecera_bytes_hex ∧ sha256 == contenido_sha256  -> APPLIED
ruta existe ∧ parcial/truncada                                         -> UNDECIDABLE / integrity failure (RECOVERY_REQUIRED)
ruta existe ∧ divergente (cabecera de otro id/campaña, contenido distinto) -> UNDECIDABLE / integrity failure
ruta existe ∧ COLLISION (ya hay un artifact ajeno en esa ruta)         -> UNDECIDABLE / integrity failure
```

**Un mismo disco ⇒ una acción.** La ausencia del target de una `CREATE_BACKED INTENT` clasifica
`NOT_APPLIED` **tanto** para el gate estructural **como** para el clasificador: **no** puede haber
«el gate ordena `RECOVERY_REQUIRED` (S ausente)» y «el clasificador ordena replay (`ruta no existe →
NOT_APPLIED`)» ante el mismo disco. Ambos leen la **misma** distinción de la tabla de arriba: target
planificado-no-creado ≠ artifact requerido ausente.

**CAMPAIGN / IDENTITY BINDING (obligatorio ANTES de sellar el CREATE).** `cabecera_bytes_hex` debe
decodificar exactamente a una cabecera cuyos campos **REALMENTE EXISTENTES** coincidan con el schema
físico real. **La cabecera real de sesión es** `{"tipo":"sesion","campaña_id":…,"timestamp":…}` y
**NO contiene `sesion_id`** (verificado: `persistencia/sesion.py:234-237`). **Prohibido** exigir a la
cabecera un campo que el schema físico no escribe.

El binding de **campaña** se demuestra por la cabecera:

```
decoded_header.campaña_id == U.campaña_id          # NO una `U` de campaña A creando cabecera de B
```

El binding de **identidad de sesión** se demuestra por la **ruta/stem canónica**, no por la cabecera
(que no porta el id):

```
PruebaCreate.id_esperado == U.sesion_objetivo_id == ArtifactRef.id_logico == stem(PruebaCreate.ruta)
∧ la ruta canónica no existe ya con contenido ajeno (ausencia exacta o colisión ⇒ fail-closed)
```

Una `U` de campaña A **no** puede sellar una cabecera de campaña B: esa combinación ⇒ `INVALID`
**antes** del replay (cero escrituras, cero creación). La validación de la cabecera **solo** exige
campos **que realmente existen**; el `sesion_id` se liga por `id_esperado`/`stem(ruta)`, **no** por la
cabecera. **Prohibido** inventar un campo `sesion_id` en la cabecera o exigirlo retroactivamente.

**FRONTIER INITIALIZATION (cuando el `CREATE` queda `APPLIED`).** Se inicializa **explícitamente** la
frontera objetivo del stream creado, como `ConfirmedPrefix` (NK1.3):

```
sesion_objetivo_frontier = ConfirmedPrefix(
    artifact identity = sesion_objetivo_id, ruta_relativa = PruebaCreate.ruta,
    byte_offset = len(exact initial bytes),
    prefix_sha256 = sha256(exact initial bytes),        # los bytes EXACTOS de la cabecera
    sha256_cabecera = sha256(cabecera),
    rol = "sesion_objetivo")
```

Ese es el **BASE del fold** de esa nueva sesión. Después, los effects `APPEND_BACKED` posteriores
avanzan desde esa frontier (NK7.3/NK7.4).

**Reglas duras.**

1. **El gate estructural no exige que el target planificado exista.** Distinguir «artifact requerido
   ya confirmado» de «artifact planificado pero aún no creado» es obligatorio; la ausencia del segundo
   es un estado esperado.
2. **El binding de campaña de la cabecera es previo al sellado y previo al replay.**
   `decoded_header.campaña_id == U.campaña_id` (campaña) y `PruebaCreate.id_esperado ==
   U.sesion_objetivo_id == ArtifactRef.id_logico == stem(ruta)` (identidad, por **ruta/stem**, no por
   la cabecera); cualquier desajuste ⇒ `INVALID`.
3. **La frontera objetivo de un `CREATE` `APPLIED` nace como `ConfirmedPrefix` derivada del CREATE.**
   `frontier_objetivo_esperado(U)` tiene una **rama EJECUTABLE explícita** (NK7.4): si el target fue
   creado por un `CREATE_BACKED APPLIED`, `base := frontier inicial derivada del CREATE`. **No** un
   comentario, **no** un `None` residual.
4. **Un solo lifecycle.** Registro de creación (`crear_sesion_estricta`), campaña de la cabecera,
   frontera inicial y posterior avance por append son **una** máquina, no dos (creación vs rotación).

### NK11.3 — Bootstrap: `CONTROL_BOOTSTRAP` `CLASE-A`

`M` ausente **no** es CLEAN: significa «no hay ancla de confirmación», no «no hay historia».

**Predicado de storage nuevo** (`es_storage_nuevo_bootstrapeable`, NK12.3) ⇒ **clase A**; su negación ⇒
**clase B**. Sólo **A** puede bootstrapear.

**Alcance del bootstrap: POR CAMPAÑA OBJETIVO, no global (SK-8, F-12).** La frescura de
`CONTROL_BOOTSTRAP` **no** significa «instalación globalmente vacía». Se evalúa para:

- **la campaña objetivo** (la que se va a bootstrapear), y
- **los artefactos planificados** de esa campaña/unidad (su `M`, su `E`, su `N`, su sesión inicial, su
  inventario autoritativo).

Otras campañas legítimas y otras sesiones **NO** bloquean crear una campaña nueva. En particular, una
sesión válida de **otra** campaña (`clase_sesion` S2 con `x != campaña_id`) **no** impide el bootstrap:
el directorio `storage/sesiones/` es **compartido** por layout (NK1.5-ter), y una sesión de otra campaña
es evidencia de uso **de esa otra campaña**, no de la que se bootstrapea. Por eso la cláusula P6′ se
evalúa **por campaña objetivo** (NK12.3).

El bootstrap fresco exige: (i) la campaña objetivo **no** tiene estado de producto previo incompatible;
(ii) los ids/rutas planificados **no** colisionan; (iii) la relación sesión↔campaña de la sesión inicial
planificada es coherente (D-13); (iv) los artefactos objetivo esperados están **ausentes o frescos**. El
storage compartido **puede** contener datos de otras campañas.

```
RECUPERAR_BOOTSTRAP_CLASE_A(c, U):       # O1-O8
 1. leer U                               # ilegible -> INVALID_BOOTSTRAP
 2. reconciliar las pruebas de los efectos propios (todos requeridos)
 3. localizar el PRIMER efecto con INTENT durable NO APPLIED (por operation_seq)
 4. según su adjudicación (RECOVER_EFFECT, NK6.1: re-adjudicar antes de ejecutar):
      NOT_APPLIED  -> re-adjudicar; si sigue NOT_APPLIED, ejecutar ESE efecto con su prueba durable,
                      re-adjudicarlo, actualizar U de forma durable, y volver a (3)
      APPLIED      -> NO repetir; persistir APPLIED si U no lo refleja y continuar
      UNDECIDABLE  -> PARAR: RECOVERY_REQUIRED, cero escrituras, cero dispatch
 5. SÓLO cuando TODOS los efectos necesarios para construir un TARGET válido estén APPLIED
      -> PREPARAR_COMMIT y entrar en el preflight
```

**La operación propia del bootstrap** es la `CREATE_BACKED` de la sesión inicial, **no** un efecto del
commit. Su adjudicación tras el reinicio:

| # | disco | clasificación | acción permitida | prohibido |
|---|---|---|---|---|
| A | el fichero **no existe** | `NOT_APPLIED` | crear con `crear_sesion_estricta` usando **exactamente** el id y la ruta persistidos, escribiendo `cabecera_bytes_hex` tal cual | generar otro id; usar el id por defecto |
| B | existe y **coincide** con la prueba | `APPLIED` | **reconciliar `U`** (marcar `APPLIED`) y continuar | recrear; reabrir; cambiar el id |
| C | existe **parcial/truncado** | `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED` | detener: cero commit, cero escrituras de dominio | tratarlo como `NOT_APPLIED`; recrear encima; continuar al commit |
| D | existe **divergente** | `INTEGRITY_ERROR` ⇒ `RECOVERY_REQUIRED` | detener; reportar ruta y los dos hashes | cualquier criterio temporal (`mtime`) |

La fila C es la ventana medida: la ruta se publica con `O_CREAT|O_EXCL` **antes** de que la cabecera se
escriba y se `fsync`ee, así que el fichero es observablemente vacío o truncado en medio. Se resuelve
**fail-closed**, nunca con `mtime`.

**Condiciones `O1-O8` de `CLASE-A` de bootstrap** (conjunción total; el fallo de cualquier cláusula ⇒
`INVALID_BOOTSTRAP`):

```
O1. U legible y completo, U.tipo_unidad == "CONTROL_BOOTSTRAP"
O2. U.campaña_id == campaña resuelta por el borde (== directorio)
O3. U.turno_tx_id coherente y U.prueba_manifest.existia == false
O4. M NO existe
O5. testigo de clase A persistido en el BEGIN y VÁLIDO AHORA
O6. no existe transicion_pendiente.json (tras reparar)
O7. U.commit_event ESTRICTAMENTE AUSENTE (las tres claves)
O8. la unidad NO es TARGET ni un reintento-de-commit
```

`INVALID_BOOTSTRAP` (⇒ `RECOVERY_REQUIRED`, cero despacho, cero escrituras, cero `unlink`) si: `U` no
es `CONTROL_BOOTSTRAP`; `U` ilegible / formato desconocido / `commit_event` presente y no válido;
`U.campaña_id` ≠ campaña resuelta o `turno_tx_id` incoherente; el storage ya no coincide con el testigo
(O5 roto); apareció **estado productivo ajeno**; identidad divergente; `commit_event` divergente; falla
cualquier invariante (tail físico incompatible, fronteras que no casan, `P` no resolvible).

**Si `M` está ausente y cualquier artefacto autoritativo tiene contenido (clase B), el bootstrap NO
continúa:** no fabrica fronteras, no construye `M`, no apenda `estado_inicializado` y no hace `unlink
U`. Devuelve `BOOTSTRAP_DELEGADO_A_R1_06` con el inventario **medido**, **cero escrituras** y cero
llamadas al modelo. **`M` ausente sin una `U` de `CONTROL_BOOTSTRAP` sigue siendo `INVALID`** en el
preflight normal.

**El testigo de clase A no se rompe a sí mismo.** El universo que mide es el **inventario productivo**
(lo que prueba estado de juego previo) y **excluye** los **artefactos de protocolo** que el propio
R1-05 crea para orquestar la unidad: la `U` de esta unidad, sus temporales de publicación
(`.{nombre}.{uuid}.tmp`) y el `P` de R0-03 cuando lo abre el protocolo.

```
resultado_testigo := verificar_testigo(c, U)
# autoridad normativa única: NK8.5
```

**NK11.3 NO redefine** el algoritmo del testigo: **no** reimplementa `inventario_productivo`, ni las
exclusiones, ni la igualdad, ni los fingerprints, ni las excepciones de sesión objetivo. **Sólo consume
el resultado producido por NK8.5**, que es la **única** definición del esquema y del algoritmo
(`verificar_testigo`, `inventario_productivo`, exclusiones por ROL, comparación exacta).

**Un fichero productivo nuevo, no explicado, SÍ rompe el testigo** ⇒ `ROTO` ⇒ `INVALID_BOOTSTRAP`.
**Un artefacto de protocolo residual** (un `.tmp` de una publicación interrumpida) **no** es un `U`
publicado ni estado productivo: se ignora en el delta. **Prohibido** una **allowlist accidental de
nombres** como criterio de exclusión: la exclusión es **por clase**.

**No se introduce semilla:** el BEGIN persiste sólo datos deterministas; **no** se añade campo
`seed`/`commit_seed`/`timestamp_inicial`: el `commit_event_id` deriva del `turno_tx_id` (función pura,
recomputable idéntica) y el `timestamp` se sella **una vez** en la preparación.

### NK11.4 — Validadores estrictos y lectores de frontera

**La admisión no puede usar lectores tolerantes** (que omiten líneas ilegibles y vacías). Usa
primitivos **estrictos**, y **cada** validador declara **su rama de ausencia**: **no** se generaliza
«ausente = vacío».

```
validar_eventos_estricto(ruta_eventos, *, E_campaña) -> ResultadoValidacionE
validar_narrativa_estricta(ruta, *, N_campaña, frontera) -> ResultadoValidacionN
validar_sesion_estricto(ruta, *, S_campaña, frontera) -> ResultadoValidacionS
```

| stream | fichero ausente |
|---|---|
| `E` | ⇒ `VACIO` (stream vacío **legal**; equivale a frontera `0`). **No** se hace `stat` a ciegas ni se crea el fichero |
| `N` | ⇒ `VACIO` (íd.) |
| `S` | ⇒ **fail-closed** (`AUSENTE`): la sesión autoritativa o existe con cabecera, o no se puede declarar |

**Dos preguntas, dos lectores (SK-5, F-01; NK11.4-bis).** Los detectores de abajo son los de la
pregunta **(A) INTEGRIDAD ESTRUCTURAL**. La pregunta **(B) ADJUDICACIÓN DE LA COLA PENDIENTE** NO se
contesta aquí: `BYTES_EXTRA(offset=frontera)` en estos lectores significa «hay bytes más allá de la
frontera que se le pidió validar» —un **hecho de medida**, no un veredicto de corrupción— y la cola se
juzga después por atribución exacta (NK11.4-bis B). Un `> frontera` **no** es, por sí solo,
`RECOVERY_REQUIRED`.

**Detectores de `E` (integridad estructural).**

| # | condición | veredicto |
|---|---|---|
| 1 | línea no vacía que **no** parsea como `Evento` | `INVALIDO` (nº de línea) |
| 1-bis | `version_schema` del `Evento` **no soportado** (sólo `1`) | `VERSION_NO_SOPORTADA` |
| 2 | última línea **sin** `\n` terminal (truncada) | `TRUNCADO` |
| 3 | bytes tras el último evento confirmado | `BYTES_EXTRA` con offset (medida; la adjudicación es de NK11.4-bis B) |
| 4 | `id` **duplicado** en el fichero | `DUPLICADO` |
| 5 | mismo `id` con payload distinto | `DIVERGENTE` |
| 6 | `commit_event.id` esperado **ausente** | `ESPERADO_AUSENTE` |

**`validar_sesion_estricto`.**

```
 1. bytes := read_bytes(ruta)                       # el fichero ENTERO, no un lector tolerante
 2. len(bytes) >= frontera     # < -> TRUNCADO ; > -> BYTES_EXTRA(offset=frontera), MEDIDA de cola
                               #   pendiente (la adjudica NK11.4-bis B, NO este lector)
 3. bytes[:frontera] decodifica UTF-8 estricto      # -> NO_UTF8
 4. frontera == 0 ∨ bytes[frontera-1:frontera] == b"\n"    # -> TRUNCADO_SIN_NL
 5. descomponer en líneas físicas por b"\n" (ninguna vacía -> LINEA_VACIA)
 6. cada línea parsea a un OBJETO JSON (dict)       # -> NO_OBJETO
      · tipo es una cadena no vacía                 # -> REGISTRO_SIN_TIPO
      · tipo ∈ {sesion, user, assistant, tool_call, tool_result}   # -> TIPO_DESCONOCIDO
      · la FORMA POR TIPO casa (tabla abajo)        # -> FORMA_REGISTRO
      · si tipo == "sesion", campaña_id == S_campaña   # -> SESION_AJENA
      · si tipo lleva campaña_id, == S_campaña         # -> SESION_AJENA
 7. timestamp presente y cadena si el registro lo declara (no se compara, no se ordena)
 8. un solo registro de apertura, y SÓLO en la primera línea
                                    # -> APERTURA_DUPLICADA / APERTURA_NO_PRIMERA
```

**Forma por tipo** (los consumidores asumen campos concretos):

| `tipo` | campos exigidos |
|---|---|
| `sesion` | `campaña_id: str` (no vacío); `timestamp: str` |
| `user`, `assistant` | `content: str` |
| `tool_call` | `nombre_api: str` no vacío; `argumentos: object` |
| `tool_result` | `nombre_api: str` no vacío; `ok: bool`; `resultado: object` |

Un registro con `tipo` conocido pero campos ausentes o de otro tipo ⇒ `FORMA_REGISTRO` ⇒ fail-closed,
**nunca** «lo intento leer igual».

**`validar_narrativa_estricta`.** Frontera exacta; UTF-8 estricto y último byte `\n` (si
`frontera > 0`); cada línea parsea como `EntradaNarrativa` (`extra="forbid"`) ⇒ `NO_ENTRADA`;
`entrada.campaña_id == campaña` ⇒ `ENTRADA_AJENA`; `version_schema == 1` ⇒ si no,
`VERSION_NO_SOPORTADA`; si `tipo == "transicion_escena"`: `tags[0] == "transicion"` y `tags[1]` no
vacío y normalizado ⇒ `DESTINO_NO_ESTRUCTURADO`.

**Firma con campaña esperada.** Todo validador estricto recibe la **campaña esperada** como parámetro y
rechaza entradas de otra campaña; un validador sin la campaña es **incompleto**. Cada detector tiene su
fixture que **debe** fallar.

**`_lineas_crudas` NO se cambia.** Sus consumidores legítimos —la reparación— necesitan tolerancia.
`sanear_cola` **puede** añadir un `\n` o retirar un fragmento: es un cambio de longitud legítimo, ya
contemplado porque `reparar` corre **antes**; la validación estricta corre sobre el fichero ya saneado.

**Frontera de `N` de la unidad: `fronteras_iniciales.narrativa_bytes`.** Es la medición del BEGIN y la
**única** fuente de esa frontera (R1-05-K1.3-bis regla 3): la cobertura contigua de `N` (NK7.2), el
clasificador de `N` y la recuperación leen **ese** campo. **No existe** ninguna variante
`narrativa_bytes_iniciales`/`n_bytes_inicial`: citarla es un defecto de implementación.

**Autoridad de sesión.**

| situación | autoridad | fallback histórico por `mtime` |
|---|---|---|
| `M` v2 existe y valida | **`M.sesion_id`** | no se consulta |
| `U` existe | **`U`** (`sesion_predecesora_id` / `sesion_objetivo_id`) | no se consulta |
| `M` ausente | fallback histórico declarado, **sin autoridad de protocolo** | se consulta, declarado |

La retirada completa del fallback es **R1-06**.

### NK11.5 — FASE 0: el validador de schema — decisión cerrada

El validador usa **`h.schema`** de la propia herramienta, resuelta por el **mismo** registro. **No** se
duplican reglas en otro sitio.

**Inventario real medido por AST sobre `src/dm_agent/herramientas/*.py`:** los keywords con semántica
de validación son `type`, `properties`, `required`, `additionalProperties` (sólo como `false`),
`enum`, `minimum`, `maximum`, `items` (sólo sub-schema único). `description` y `default` **no** validan
(el validador **no** inyecta defaults). `minItems`/`maxItems`/`minLength`/`maxLength`/`pattern`/`anyOf`/
`oneOf`/`allOf`/`const`/`uniqueItems`/`multipleOf`/`not`/`format`: **0** ocurrencias.

**Cobertura completa del dialecto real, recursivamente.** `integer` **no** admite `bool` ni un `float`
con parte fraccionaria; `number` admite `int`; `enum` compara por valor JSON; `minimum`/`maximum` sólo
se aplican a números; `additionalProperties` sólo se admite como `false`; `items` sólo como sub-schema
único.

**Fail-closed ante keyword desconocido.** Si un `h.schema` contiene un keyword **no soportado**, el
validador **falla cerrado** con un error de **configuración** (no de argumentos): nunca validación
parcial silenciosa.

**Equivalencia de veredicto.** Si el despacho puede rechazar una petición **puramente** porque viola
`h.schema`, esa misma petición **debe** ser rechazada en FASE 0, **antes** del BEGIN. Es una
**equivalencia**, no una contención de subconjunto.

**Un solo validador autoritativo.**

```
validar_argumentos_herramienta(h: Herramienta, args: dict[str, Any]) -> ResultadoValidacion
    # OK | ERROR(motivo, ruta)   ; ruta = "enemigos[2].hp_max"
```

La usan **los dos** puntos: FASE 0 y el dispatch, sobre el **mismo** objeto `h`. **Prohibido** un
validador reducido pre-BEGIN más un validador completo post-BEGIN. El validador es **puro**: no lee
disco, no consulta `ctx`, no usa reloj, no muta `args`, no inyecta `default`.

**Validador interno, sin dependencia nueva.** `jsonschema` no está instalado ni es dependencia, y
**pydantic no sirve** (valida modelos pydantic, no un `h.schema` dict arbitrario; traducir cada schema
perdería `additionalProperties`, `enum` y las cotas). Se implementa un validador **interno** del
dialecto real. **Puntos de aplicación:** `/tool` y tools del LLM; ambos resuelven por el **mismo**
registro **antes** de despachar.

### NK11.6 — Binding de campaña

**Autoridad.** Toda operación dentro de una unidad escribe **únicamente** en `U.campaña_id`. El
contexto transaccional es la fuente del `campaña_id` que la tool recibe. Si el llamador **también**
aporta `campaña_id`, debe ser **exactamente igual** a `U.campaña_id` (o al del runtime, en FASE 0). El
desajuste es `RECHAZO_IDENTIDAD` **antes de cualquier efecto**: cero escrituras, cero llamadas al
modelo.

| familia | ¿recibe `campaña_id` explícito? | de dónde sale la autoridad | fuera de unidad | mismatch |
|---|---|---|---|---|
| tools mutantes del LLM | **NO**: se retira del schema; lo inyecta `ctx.tx` | `ctx.tx.campaña_id` (== `U.campaña_id`) | n/a | `RECHAZO_IDENTIDAD` pre-efecto |
| tool `INTERNAL` del coordinador (`turno.confirmar`) | **sí** (es el borde programático) | el coordinador, desde `U` | n/a | `RECHAZO_IDENTIDAD` |
| tools de **lectura** del LLM | **NO** si hay unidad; **sí** si no la hay | `ctx.tx.campaña_id` **o** el runtime resuelto (R1-04) | **sí**: `campaña_id` del runtime | si llega explícito y difiere ⇒ `RECHAZO_IDENTIDAD` |
| comandos de borde (`/nueva`, `/cerrar`, `/tool`, bootstrap, arranque) | n/a | campaña **resuelta por el borde** (R1-04) | **sí** | n/a |

Reglas duras: dentro de una unidad la autoridad es **siempre** `U.campaña_id`; el llamador **nunca**
puede aportar una campaña distinta; **fuera** de unidad la autoridad es el **runtime resuelto** por
R1-04; el PLAN **no** elige ninguna de estas filas, sólo **cómo** se implementa la retirada/inyección.

**Dónde vive la regla:** en **un solo** punto, el borde de despacho (el único por el que pasa toda
tool). La aserción se ejecuta **también** en FASE 0, es decir **antes** de `begin_unidad` y de
cualquier INTENT.

**Extensiones con evidencia (y sólo con evidencia):** `sesion_id` del llamador **ligada** (distinto de
`U.sesion_objetivo_id`, y de `U.sesion_predecesora_id` durante una rotación ⇒ `RECHAZO_IDENTIDAD`);
`aventura_id` **ligada por pertenencia** a `U.campaña_id`; `personaje_id` **no ligada** (el aislamiento
lo da la ruta dentro de la campaña).

**`I-CAMP`:** la comprobación es **previa al efecto** y un `RECHAZO_IDENTIDAD` es **cero** escrituras y
**no** abre operación en `U`.

### NK11.7 — Preflight semántico: dos niveles

Dos responsabilidades distintas: **coordinador** ⇒ decide «¿debo despachar el commit?»; **conmutador**
(`GestorTransiciones`) ⇒ garantiza «si me despachan, no escribiré estado sobre un `event_id` ya
presente».

**En `_preparar`, si `contiene_id(ev.id)` para cualquier evento del lote ⇒ error**, **antes** de abrir
`P` y de escribir el estado. En un commit **vivo** un `id` presente sólo puede venir de un bug de reuso
o de un replay, y ambos se rechazan aquí. La deduplicación **idéntica** queda reservada a la
**reparación**, que es donde es legítima. Como el bucle **pre-asigna** los `id`, el preflight **nunca**
dispara en el camino vivo y **sí** dispara ante un reuso.

### NK11.8 — El escritor normativo `turno.confirmar`

El coordinador **construye el `TARGET` en memoria** y llama **programáticamente** a una tool
**registrada** del conmutador, `turno.confirmar`, por la vía normal del registro. **El coordinador NO
escribe `M` directamente.** `M` la escribe el **conmutador** (`GestorTransiciones.guardar_estado` →
`GestorEstado.escribir_estado_partida_por_texto`), exactamente como lo hace una tool mutante con una
ficha.

**Por qué esto cumple `AGENTS.md §8`** («ninguna ruta de código no-tool puede modificar
`EstadoPartida`… a través de una tool con validación»): (1) `§8` pide «a través de una **tool** con
validación», no «a través del LLM»; `turno.confirmar` es una `Herramienta` del registro, con
`nombre`/`descripcion`/`schema`/`requiere`/`modifica`/`ejecutar`, pasa por `disponible`/`ejecutar` y su
validación es la del esquema pydantic del `TARGET` más el round-trip del conmutador; (2) el llamador
**programático** no es una excepción nueva: hay comandos del operador que ya son llamadores no-LLM y
precedente de tool de motor no expuesta al modelo; (3) `turno.confirmar` entra en la capacidad
`INTERNAL` y **no** aparece en `esquemas_disponibles`; un operador **no puede** invocarla por `/tool`:
el gate `EXTERNAL` la rechaza **antes** del `BEGIN` y **antes** de `ejecutar`, con cero escrituras.
**No** existe la rama «entra y cae en `TARGET`».

```
turno.confirmar(campaña_id, *, target: dict, eventos: list[Evento], tipo_unidad: str,
                turno_tx_id: str) -> ResultadoHerramienta
```

Delega en `GestorTransiciones.guardar_estado` con ≥1 evento (obligatorio). El `TARGET` se serializa con
el mismo criterio que valida el conmutador («el texto se serializa **una vez** y se valida tal cual»),
para que la huella del pendiente corresponda a los bytes escritos.

**`sesion.activar` NO existe.** La activación de sesión de `CONTROL_NUEVA` es un **efecto de la
unidad** (la `CREATE_BACKED`) y su consecuencia en `M` la materializa la **única** llamada a
`turno.confirmar`. La única tool `INTERNAL` de R1-05 es `turno.confirmar`; no se crea toolset ni skill
nueva.

### NK11.9 — Salidas de la CLI/REPL — fatal vs recuperable

| clase | cuándo | contrato |
|---|---|---|
| **FATAL DE ARRANQUE** | antes de que exista un REPL: construcción del contexto, resolución de campaña, `--nueva`/`--continuar`, admisión de arranque | mensaje por stdout y **`return 2`**; cero escrituras; cero entrada al REPL (`ErrorResolucionCampaña`, `RECOVERY_REQUIRED` en arranque, `BOOTSTRAP_DELEGADO_A_R1_06`, `ErrorLLM`) |
| **RECUPERABLE EN REPL** | con el REPL vivo: `/tool` con schema inválido, capacidad `INTERNAL`, `RECHAZO_IDENTIDAD`, `RECOVERY_REQUIRED` de una unidad | mensaje formateado por el propio comando y **el REPL sigue** (el código de salida del proceso **no** cambia) |

Un `RECOVERY_REQUIRED` **de unidad** en caliente **no** cierra el proceso: cierra **esa** operación con
su mensaje y deja el estado durable intacto. Un `RECOVERY_REQUIRED` de **arranque** sí es fatal. Ninguna
de las dos rutas escribe.

---

## NK12 — `validar_U`

### NK12.1 — Naturaleza y alcance

`validar_U` **no es una autoridad**: es la **validación ejecutable** de NK1-NK11. **No** introduce
semántica nueva: **no** decide la recuperación (NK6), **no** prepara ni despacha el commit (NK8/NK9),
**no** define los tipos de sesión (NK7/NK3), **no** fabrica pruebas ni fronteras. **Sólo rechaza**
payloads no conformes. Si una regla de abajo no cita un kernel, es un **defecto**.

**Regla núcleo:** **toda salida de un productor durable canónico satisface `validar_U`.**

### NK12.2 — Los nueve checks (y ninguno más)

Nueve letras (`a`-`h`) con sus variantes (`a-bis`, `c-bis`, `e-bis`, `e-ter`, `f-bis`, `f-bis.3`,
`f-ter`, `f.3-bis`, `g-bis`) **una sola definición por check**: cada variante **cita** la cláusula que
la define y **no** introduce semántica nueva. Las referencias a `U.fase_ejecucion` (y a la completitud
**derivada** `ejecucion_completa(U)`), a `frontier_objetivo_esperado(U)`, a la carga canónica del
commit y al binding prueba↔sobre son **comprobaciones**, no decisiones: las deciden NK3-bis/NK3-ter,
NK7.4, NK1.10/NK12.2 g-bis y NK1.5-ter respectivamente.

```
validar_U(c, U) -> CLASE_A | CLASE_B | INVALID(motivo)
 a. version_schema == 2 y el payload deserializa con el esquema v2 (campos obligatorios presentes);
    version_schema NO SOPORTADA (≠ 2) => INVALID (fail-closed, nunca "lo ignoro")
    · `fase_ejecucion` es OBLIGATORIO y de un valor del enum de NK3-ter, LEGAL para `tipo_unidad`
      (ausente, fuera del enum, o una fase que el tipo no declara => INVALID; NK12.5)
    · `effects_enrolled` es OBLIGATORIO y `int >= 0` (ausente => INVALID)
    · `fronteras_iniciales` es OBLIGATORIO y con la FORMA ÚNICA de R1-05-K1.3-bis (objeto de tres claves)
    · `sesion_objetivo_frontier`, si no es null, satisface el fold (N20, NK12.2 f-bis.2)
    · NO existe un campo booleano `ejecucion_completa` (ni sinónimo) en el payload: su presencia =>
      INVALID (dos verdades del mismo hecho, NK1.3-quater)
 a-bis. BINDING PRUEBA ↔ SOBRE ↔ TARGET (N21, NK1.5-ter): todo EfectoPersistido cumple f.3-bis. Un
    `U` cuyo binding no cierra => INVALID **antes** de cualquier adjudicación o replay. Un `U` con
    prueba en un target y sobre en otro NO es adjudicable por ningún camino.
 b. tipo_unidad ∈ {NORMAL, TOOL, CONTROL_NUEVA, CONTROL_CIERRE, CONTROL_BOOTSTRAP}
 c. turno_tx_id: cadena no vacía; campaña_id == campaña resuelta
 c-bis. ROLES DE SESIÓN POR TIPO × FASE (tabla ÚNICA de NK7.1):
    · sesion_predecesora_id y sesion_objetivo_id PRESENTES (el campo único `sesion_id` ambiguo NO se
      acepta). Un solo rol con dos significados => INVALID.
    · sesion_predecesora_frontier.session_id == sesion_predecesora_id (o null ⇔ el ID es null);
      sesion_objetivo_frontier.session_id == sesion_objetivo_id cuando el campo no es null.
    · La fila aplicable se busca en NK7.1 por (tipo_unidad, fase serializada, adjudicación de la
      CREATE_BACKED del objetivo). Exactamente una fila aplica; NINGUNA o DOS => INVALID (no se elige).
    · CONTROL_BOOTSTRAP: predecesor AUSENTE/null en TODAS las fases (aceptado; su frontera de
      predecesor NO se exige ni se construye); objetivo = ID PLANIFICADO presente desde el BEGIN;
      sesion_objetivo_frontier AUSENTE (null) antes de la CREATE_BACKED APPLIED y OBLIGATORIA desde
      ella; en PREPARED el objetivo (frontera incluida) es OBLIGATORIO.
    · CONTROL_NUEVA: predecesora y objetivo PRESENTES (IDs distintos = rotación normal);
      sesion_objetivo_frontier AUSENTE (null) antes de la CREATE_BACKED APPLIED —ausencia que NO es
      error— y OBLIGATORIA desde ella, atada a sesion_objetivo_id. Un frontier objetivo presente
      antes de crear la sesión => INVALID.
    · NORMAL/TOOL/CONTROL_CIERRE: predecesora == objetivo con el MISMO session_id y AMBOS presentes;
      falta uno o alguno es null => INVALID. Sus dos frontier COINCIDEN, y sesion_objetivo_frontier es
      PRESENTE DESDE EL BEGIN (el objetivo es el mismo stream que el predecesor): un null aquí => INVALID.
    · la frontera objetivo NO se compara con «la longitud de la cabecera» de forma universal:
        · SIN ROTACIÓN: `U.sesion_objetivo_frontier == frontier_objetivo_esperado(U)` (NK7.4): al
          BEGIN —sin efectos `APPLIED`— coincide EXACTAMENTE con la frontera predecesora medida para
          ese mismo stream (NO con la longitud de la cabecera): con registros tras la cabecera,
          F.byte_offset > header_length es LEGAL => VALID. Tras el primer `APPEND_BACKED` `APPLIED`
          sobre el objetivo, la frontera almacenada EXIGIDA pasa a ser F+n de ese efecto (VALID), y
          una frontera almacenada obsoleta (F con un `APPLIED` que exige F+n) => INVALID. La
          igualdad con la predecesora NO es un invariante permanente.
        · NUEVA SESIÓN: antes de la CREATE_BACKED APPLIED, target_id planificado PRESENTE y
          target_frontier == null (ausencia legal). Desde que la CREATE_BACKED queda APPLIED, el
          byte_offset inicial es la frontera física exacta de la sesión recién creada tras escribir y
          fsync de su cabecera (en ESE instante = longitud real de la cabecera); esa igualdad NO es un
          invariante universal: tras efectos legítimos la frontera AVANZA más allá de la cabecera.
          NO se congela el target en la cabecera.
      validar_U discrimina por tipo_unidad × fase × (sesión recién creada / ya avanzada); NO puede usar
      un equality universal con la longitud de la cabecera ni un equality universal con la frontera
      predecesora.
    · sesion_objetivo_id es el MISMO en todas las fases de la unidad: materializar la frontera NO
      cambia el ID planificado. Cualquier campaña_id distinta => INVALID
 d. prueba_manifest coherente: existia:true => representacion completa y no null; existia:false =>
    representacion null (sólo CONTROL_BOOTSTRAP)
 e. fronteras y roles coherentes con prueba_manifest: si existia:true,
    sesion_predecesora_frontier.byte_offset == prueba_manifest.representacion.sesion_bytes_confirmados
    y sesion_predecesora_frontier.prefix_sha256 == prueba_manifest.representacion.sesion_prefix_sha256
    (íd. narrativa: `narrativa_bytes_confirmados`/`narrativa_prefix_sha256`); discrepancia -> INVALID
 e-bis.1. PREFIJO CONFIRMADO COHERENTE (N30, G-1/C-1): `sesion_bytes_confirmados`/`narrativa_bytes_confirmados`/
    `eventos_byte_offset` con valor entero exigen su `*_prefix_sha256` correspondiente (sha256 de
    bytes[0:offset]); un offset entero con huella null, o una huella con offset null, o un
    `SessionFrontier.prefix_sha256` ausente -> INVALID. El prefijo confirmado de todo artifact
    appendable (S/N/E) se verifica por huella, no por longitud. Para `E`, el par
    `eventos_byte_offset`/`eventos_prefix_sha256` es el ancla del **prefijo PRE-COMMIT** (offset de
    INICIO del evento de commit + `sha256(bytes(E)[0:eventos_byte_offset])`); `evento_confirmado_id`
    **no** lo sustituye — completa el ancla con la identidad lógica del evento de commit canónico que
    empieza en `eventos_byte_offset` (NK1.3 r.1-bis, `ConfirmedEventAnchor`; sin autorreferencia).
 e-bis.2. PREPARED ⇒ FASE TERMINAL + TODOS LOS EFECTOS APPLIED: si las tres claves commit_event* están
    PRESENTES (CLASE-B), entonces U.fase_ejecucion == COMPLETA (equivalente a
    ejecucion_completa(U) == true) **Y** TODO EfectoPersistido de U.operaciones y
    U.suboperaciones tiene estado == "APPLIED". Cualquier efecto en INTENT/NOT_APPLIED/UNDECIDABLE
    con las tres claves presentes, o CLASE-B con `fase_ejecucion != COMPLETA` => INVALID (forma
    serializada imposible «PREPARED sin ejecución completa» / «PREPARED con efecto pendiente»).
    NOTA: en CLASE-A una fase NO terminal es la forma NORMAL y NO es INVALID: la unidad
    sigue en EXECUTE. `validar_U` NO decide si la fase DEBÍA ser `COMPLETA`: sólo comprueba el campo.
 e-ter. FORMA DEL PROGRESO DE LA UNIDAD: `fase_ejecucion` es un valor del enum NK3-ter PRESENTE
    siempre (es obligatorio: su ausencia => INVALID, fail-closed, nunca un default `COMPLETA`). Su
    valor no se infiere de ninguna otra clave del payload. **No puede coexistir** `fase_ejecucion ==
    COMPLETA` con una forma que, por NK3-ter, todavía tenga un efecto obligatorio por inscribir: p. ej.
      · NORMAL con `COMPLETA` y sin `S.assistant` inscrito (no existe un efecto `APPLIED` cuyo
        `prueba.artefacto`/`target` sea `S` con `after_state_esperado` del rol assistant), o
      · TOOL con `COMPLETA` y sin `tool_result` inscrito, o
      · CONTROL_CIERRE con `COMPLETA` y con menos de dos `APPEND_BACKED` sobre `N`, o
      · CONTROL_NUEVA/CONTROL_BOOTSTRAP con `COMPLETA` y sin la `CREATE_BACKED` del objetivo inscrita
    => INVALID. La comprobación es de FORMA observable (¿existe el efecto de cierre exigido por
    NK3-ter?), nunca una heurística sobre nombres de tools del PLAN.

    **La incompletitud NO es INVALID (N25).** CLASE-A con `fase_ejecucion != COMPLETA` es un estado
    durable VÁLIDO y RECUPERABLE (NK8.3bis), no una forma inválida. `INVALID` se reserva a las formas
    de NK12.5.
 f. DUENOS Y PRUEBAS DISCRIMINADAS POR CLASE. ids únicos (op_id, subop_id); op_padre referencia una
    Operacion PRESENTE; ordinales por f-bis.
      f.1. FORMA DE Operacion: contenedora pura (efecto == None y SIN clase/estado/prueba/
           replay_envelope propios) — ACEPTADA sin exigirle prueba ni sobre; o dueña de UN efecto
           (efecto != None, completo dentro de ese campo). Una Operacion con efecto == None Y
           prueba/estado/clase propios => INVALID; una Operacion con campos de efecto FUERA de efecto
           => INVALID.
      f.2. FORMA DE Suboperacion: efecto OBLIGATORIO, presente y COMPLETO (clase, estado, prueba de su
           clase, sobre). Su legalidad la decide Suboperacion.efecto, NUNCA la clase del efecto de
           op_padre: un padre contenedor puro (efecto == None) es VÁLIDO y NO condiciona a sus hijas.
           Un estado fuera del enum productivo (INTENT/APPLIED/NOT_APPLIED/UNDECIDABLE) => INVALID
           siempre; en particular el literal legado "APPEND" se rechaza (fail-closed hacia R1-06). La
           prueba NO se lee ni se escribe en ningún campo de U fuera de efecto.prueba.
      f.3. clase ⇔ TIPO EXACTO DE PRUEBA (para todo efecto, en cualquier estado del enum):
           · EVENT_BACKED  => prueba = PruebaEvento (eventos = envolventes completas, lista NO VACÍA
             con `id`s ÚNICOS, NK1.5-bis); el `replay_envelope.evento_id` del sobre == eventos[0].id;
             NO se le exige ni se le admite PruebaAppend/PruebaCreate;
           · APPEND_BACKED => prueba = PruebaAppend; con modo_replay == "REPLAYABLE" exige
             bytes_canonicos_hex no vacío, len(bytes) == bytes_len, sha256(bytes) == payload_sha256;
             con modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104" (FORMA B) exige artefacto canónico y
             offset_inicial y NO exige los campos del payload de replay (bytes_len/payload_sha256/
             offset_final_esperado/bytes_canonicos_hex ausentes). Un residuo con bytes_canonicos_hex
             presente, o un REPLAYABLE sin él, => INVALID;
           · CREATE_BACKED  => prueba = PruebaCreate ({ruta canónica relativa, id_esperado,
             contenido_sha256, cabecera_bytes_hex}).
           INVALID explícito: EVENT_BACKED+PruebaAppend, APPEND_BACKED+PruebaCreate,
           CREATE_BACKED+PruebaEvento, DOS pruebas para un efecto, CERO prueba, y CREATE_BACKED sin
           campo de prueba.
 f.3-bis. BINDING PRUEBA ↔ SOBRE ↔ TARGET (N21, NK1.5-ter): para todo EfectoPersistido,
           · replay_envelope.target_fisico == prueba.artefacto (APPEND_BACKED, ambas formas) o
             == prueba.ruta (CREATE_BACKED) o null (EVENT_BACKED);
           · APPEND_BACKED REPLAYABLE: replay_envelope.payload_destino == prueba.bytes_canonicos_hex
             ∧ prueba.offset_final_esperado == prueba.offset_inicial + prueba.bytes_len
             ∧ prueba.bytes_len == len(bytes(prueba.bytes_canonicos_hex))
             ∧ prueba.payload_sha256 == sha256(bytes(prueba.bytes_canonicos_hex));
           · CREATE_BACKED: replay_envelope.payload_destino == prueba.cabecera_bytes_hex;
           · las rutas de la prueba / del target se resuelven por el `ArtifactRef` de su LAYOUT REAL
             (NK1.5-ter): los artefactos INTRA-CAMPAÑA (`eventos`, `narrativa`, `fichero_por_id`,
             `agregado`) resuelven DENTRO de `campañas/<U.campaña_id>/`; una SESIÓN resuelve a
             `sesiones/<sid>.jsonl` (GLOBAL) y su pertenencia se demuestra por
             `campaña_de_apertura() == U.campaña_id` (relación durable D-13), NO por anidamiento de
             directorio. Una sesión de OTRA campaña, o una sesión sin vínculo demostrable => INVALID
             / RECHAZO_IDENTIDAD;
           · si `after_state_esperado` nombra una ruta o declara longitudes/hashes, coinciden con los
             de la prueba (NK1.5-quater); si describe artefactos, son de ESTA campaña.
           Cualquier desajuste => INVALID (fail-closed, ANTES de adjudicar y ANTES de replayar).
           Un `U` con prueba en A y sobre en B NUNCA se adjudica: no existe la fila «probar A,
           replayar B».
      f.4. UN DUEÑO POR EFECTO: el EfectoPersistido de un efecto vive en Operacion.efecto O en
           Suboperacion.efecto, nunca en los dos: dos dueños del mismo efecto => INVALID.
      f.4-bis. INVARIANTE DE IDENTIDAD: para toda Suboperacion,
           subop_id == subop.efecto.replay_envelope.identidad; para toda Operacion dueña de un efecto,
           op_id == operacion.efecto.replay_envelope.identidad. Desajuste => INVALID (binding roto).
           El productor lo garantiza ANTES de publicar U; validar_U NUNCA lo repara.
      f.5. NO hay regla universal «toda suboperación es EVENT_BACKED»; tampoco «toda Operacion porta
           prueba».
      f.6. Efectos con modo_replay == RESIDUO_NO_REPLAYABLE_R1_05_104: son VÁLIDOS si y sólo si
           clase == "APPEND_BACKED", binding completo, y evento_id == payload_destino ==
           after_state_esperado == null. Su caso se resuelve por NK6 (aborto de unidad o
           RECOVERY_REQUIRED); NO existe una tercera salida «commit parcial». Un efecto NO declarado
           como residuo al que le falta el sobre REPLAYABLE => INVALID (corrupción, fail-closed).
 f-bis. ORDINALES DE DOMINIO: operation_seq y subop_seq son enteros, únicos, estrictamente crecientes,
    CONTIGUOS desde 0 y sin huecos; subop_id == f"{turno_tx_id}:{subop_seq}"; NO existe campo contador
    de ordinales persistido. Hueco/duplicado/mismatch => INVALID
 f-bis.3 ORDEN TOTAL DE EFECTOS (`effect_seq`, NK1.5-bis-2): todo `EfectoPersistido` lleva un
    `effect_seq: int >= 0` ÚNICO en toda la unidad (operaciones y suboperaciones comparten dominio),
    CONTIGUO desde 0 y sin huecos, contando `U.effects_enrolled` efectos.
      · `effect_seq` duplicado, con hueco, negativo, ausente, o fuera de rango => INVALID
      · `max(effect_seq) != U.effects_enrolled - 1` (con `effects_enrolled >= 1`), o
        `effects_enrolled != nº total de EfectoPersistido inscritos` => INVALID
      · una operación CONTENEDORA PURA (`efecto == null`) NO tiene `effect_seq` y NO cuenta en
        `effects_enrolled`: su presencia con `effect_seq` => INVALID
      · NINGÚN consumidor ordena efectos entre sí por `operation_seq`/`subop_seq` (son de dominio):
        el orden total es `effect_seq`
 f-quater. TOOL CALLS DURABLES (`tool_batches`/`tool_plans`, NK4.7-bis; C-4/C-5/C-6/C-10; F-08):
    · `tool_batches` es una **lista** (posiblemente `[]`), APPEND-ONLY en orden de round; cada
      `LLMToolBatch` tiene `batch_id`/`response_identity` estables; `batch_id` ÚNICO entre batches;
      `invocaciones` con `ordinal` CONTIGUO desde 0 **de su batch**, sin duplicados; cada
      `invocation_id` == `uuid5(NAMESPACE_R1_05, f"{turno_tx_id}:{batch_id}:{ordinal}").hex`;
      `batch_id` == `uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:batch:{response_identity}").hex`
      (NK4.7-ter, recomputable);
      cada `tool_name` no vacío; args canónicos presentes. Batch #1 ordinal 0 y batch #2 ordinal 0
      son ambos válidos y con `invocation_id` distinto (el `batch_id` desambigua).
    · `tool_plans` es una **lista** (posiblemente `[]`) con **a lo sumo un** plan por `invocation_id`;
      cada plan referencia una invocación **existente** de **algún** batch de `tool_batches`;
      los `ordinal` de los planes de un mismo batch son contiguos desde 0. Sin `invocation_id`
      duplicado; sin plan huérfano. Cada plan casa campo a campo con **su** invocación (resuelta
      por `invocation_id` dentro de **su** batch): `ordinal`, `tool` == `tool_name`,
      `args_canonicos` (F-08).
    · cada `ToolInvocationPlan` liga su `S.tool_call`/`S.tool_result` por su `invocation_id`; los
      `effect_seq` de sus effects son únicos y GLOBALES a `U` (contiguos con el resto, f-bis.3),
      **nunca** reiniciados por batch.
    · `appends_diferidos` (contrato v2, NK4.7-bis regla 9): lista ORDENADA por `effect_seq`
      ascendente de recetas `EfectoPersistido` `APPEND_BACKED`/`REPLAYABLE` de la MISMA invocación.
      Cada receta debe cumplir: `effect_seq` perteneciente a `efectos_previstos` del plan (y no
      reclamado por otra invocación); sin `effect_seq` ni receta duplicada dentro del plan; writer
      `GestorMemoriaNarrativa.registrar_entrada`; `campaña_id`/`turno_tx_id` == los de `U`;
      `target_fisico == prueba.artefacto` con el artefacto dentro de `campañas/<U.campaña_id>/`;
      `after_state_esperado == evento_id == null`; bytes/payload coherentes por f.3-bis; y cada
      `effect_seq` de `efectos_previstos` está INSCRITO **o** tiene receta (sin huérfanos). Si el
      `effect_seq` ya está inscrito, la receta debe coincidir con el `EfectoPersistido` (clase,
      writer, target, payload y bytes); divergencia => INVALID. Cualquier fallo de estas condiciones
      => INVALID (fail-closed).
    · un plan está **publicado antes** de sus effects (los effects del plan aparecen en `U`, salvo las
      recetas `appends_diferidos`, que se materializan una a una en orden de `effect_seq`).
    · **NO** es INVALID que existan `tool_batches`/`tool_plans` en un `tipo_unidad != TOOL`: es la forma
      normal de un `ToolCall` mutante dentro de `NORMAL` (C-4).
    · Un `S.tool_call APPLIED` **sin** un `ToolInvocationPlan`/invocación durable que lo ligue =>
      INVALID (C-6/C-7): ninguna invocación puede quedar sin identidad/receta para continuar.
 f-bis.2 FRONTERA OBJETIVO = FOLD DE LOS APPLIED (N20):
    · U.fronteras_iniciales tiene la FORMA ÚNICA de R1-05-K1.3-bis (objeto de TRES claves: `evento_tail`,
      `sesion_predecesora`, `narrativa_bytes`). Cualquier otra forma (lista de SessionFrontier, una
      cuarta clave, `sesion_predecesora` con un entero o un `id` desnudo, o `narrativa_bytes` ausente)
      => INVALID. `fronteras_iniciales.sesion_predecesora` debe ser el MISMO objeto (mismo `session_id`
      y mismo `byte_offset`) que `sesion_predecesora_frontier`; discrepancia => INVALID
    · U.sesion_objetivo_frontier == frontier_objetivo_esperado(U) (NK7.4), comparando `session_id`,
      `ruta_relativa`, `byte_offset` y `sha256_cabecera`. En particular:
        · sin rotación y sin efectos APPLIED sobre el objetivo: == la frontera predecesora (VALID)
        · sin rotación con un APPEND_BACKED REPLAYABLE APPLIED: == F+n de ese efecto (VALID)
        · sin rotación con un APPLIED que exige F+n y una frontera almacenada obsoleta (F) => INVALID
        · el fold NO incluye efectos RESIDUO_NO_REPLAYABLE_R1_05_104 (no demuestran frontera)
        · con rotación tras la CREATE_BACKED APPLIED: la frontera del stream creado, ya avanzada por
          sus efectos legítimos; NO se compara con la frontera del predecesor ni con la longitud de
          la cabecera
    · sesion_objetivo_frontier.session_id == sesion_objetivo_id cuando no es null (ya en c-bis): se
      recomprueba aquí contra el fold, no contra `fronteras_iniciales`
 f-ter. RELACIÓN PADRE-HIJA: op_padre es SÓLO pertenencia y orden. El padre no hereda ni valida la
    prueba, el sobre ni los bytes de sus hijas; una hija no copia el efecto del padre; el contenedor
    puro no condiciona a sus hijas. Prueba/sobre duplicados entre padre e hijo => INVALID
 g. las tres claves commit_event*: TODAS ausentes => CLASE_A; TODAS presentes => CLASE_B (y
    Evento.model_validate + sha256(TARGET recomputado) == commit_target_sha256); cualquier otra
    combinación, o una presente con valor null => INVALID
 g-bis. CARGA CANÓNICA DEL COMMIT (SK-15, F-07; sólo si las tres claves están presentes): el
    `commit_event` persistido tiene que ser el CANÓNICO de su clase; si no => INVALID. En particular:
      · `id == uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:commit").hex`
      · `tipo` == el de la tabla de NK1.10 para `U.tipo_unidad`
      · `tool == "turno.confirmar"`
      · `datos` contiene el `TARGET` canónico completo (todo campo igual) y las fronteras portantes
      · `version_schema == 1` (no se añade `campaña_id` a `Evento`)
    Un `CLASE-B` autoconsistente con un evento aleatorio NO pasa: sin este check se despachar‘a un
    commit no canónico.
 h. SOBRE DE REPLAY POR EFECTO Y BINDING: todo EfectoPersistido tiene EXACTAMENTE UN replay_envelope
    DENTRO DE SÍ — no cero, no dos, y no en un campo paralelo. replay_envelope == null => INVALID
    SIEMPRE. El sobre declara su modo_replay y ata campaña_id == U.campaña_id, turno_tx_id ==
    U.turno_tx_id, target lógico y (si aplica) físico canónico RELATIVO —sin ".." ni ruta absoluta—, y
    el dueño/escritor esperado:
      · modo_replay == "REPLAYABLE" => el sobre lleva los campos obligatorios DE SU CLASE; si falta
        cualquiera => INVALID;
      · modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104" => clase == "APPEND_BACKED" (otra clase =>
        INVALID), binding completo presente, y evento_id == payload_destino == after_state_esperado ==
        null; cualquier campo de replay presente => INVALID;
      · modo_replay ausente o fuera del enum => INVALID.
    El `dueño_escritor` es un `DueñoEscritor` TIPADO (NK1.7) que resuelve a exactamente UNA writer
    family de NK1.7-bis; y `after_state_esperado` es una variante de `ExpectedAfterState` (unión
    DISCRIMINADA de NK1.7-bis), coherente con `dueño_escritor`. Un `dueño_escritor: str` libre, un
    `after_state_esperado` no interpretable, un `discriminator` fuera del vocabulario, o una
    combinación discriminator/writer_family incoherente => INVALID (fail-closed; NO una interpretación
    dependiente del PLAN).
```

**Qué `validar_U` NO decide** (para no ser un séptimo protocolo): que todos los efectos requeridos
estén `APPLIED` es una **regla de acción** (NK6.4), no de forma.

**Debe ACEPTAR sin excepción:** una `Operacion` con `efecto == None` (contenedora pura); una
`Suboperacion` `CREATE_BACKED` con `PruebaCreate`; una `Suboperacion` `APPEND_BACKED` con
`PruebaAppend`; un efecto con `modo_replay == RESIDUO…` que cumple f.6.

**Debe RECHAZAR:** una subop cuya legalidad se haga depender de la clase del efecto del padre;
cualquier `estado` fuera del enum productivo; un `replay_envelope == null`; un sobre `REPLAYABLE`
incompleto; `modo_replay` ausente/fuera del enum.

### NK12.3 — Clasificación de storage (bootstrap)

`M` ausente no autoriza nada por sí solo: la admisión distingue **dos clases disjuntas** de storage.

```
clasificar_storage(campaña_id):
  A. DEMOSTRABLEMENTE VACÍO (nuevo)  ⇔  es_storage_nuevo_bootstrapeable(campaña_id) == True
  B. LEGADO / PRE-EXISTENTE          ⇔  NOT A
```

Son complementarias y disjuntas por construcción: no hay tercer estado. **A** es la **única** clase que
puede bootstrapear.

**Inventario autoritativo — por ENTRADAS de directorio, no por rutas conocidas.** Los escritores crean
rutas de **comodín** cuyo nombre sólo se conoce al ejecutarse (`fichas/<nuevo_id>.json`,
`combates/<nuevo_id>.json`), así que una lista de rutas concretas **no prueba** nada. El inventario se
deriva del **disco**, expandido por un **contrato de directorios** (constante única de código):

```
inventario_autoritativo(campaña_id) -> conjunto de entradas autoritativas
  para cada (dir_rel, tipo) del CONTRATO_DE_DIRECTORIOS:
      dir_abs := storage/campañas/<c>/<dir_rel>
      si not dir_abs.is_dir(): continue               # dir ausente => sin entradas
      para cada entrada e de dir_abs.iterdir():       # NOMBRES REALES, no patrones
          clasificar por TIPO del directorio:
            · dir de fichero-por-id  -> toda entrada es AUTORITATIVA por presencia
            · dir de agregado        -> autoritativa salvo fichero regular que deserializa a []
            · dir de stream          -> autoritativa salvo fichero regular de 0 bytes

CONTRATO_DE_DIRECTORIOS :=            # constante ÚNICA, cada fila con su tipo
  [ ("fichas", id), ("combates", id), ("snapshots", id), ("entidades", agregado),
    ("aventuras", id_contenedor), ("narrativa", mixto_stream_y_id),
    ("", id: estado_partida.json, turno_pendiente.json, transicion_pendiente.json, eventos.jsonl) ]
```

Reglas del inventario: (1) universo **derivado del disco**, no una enumeración de ids; (2) **sin `glob`
de patrones conocidos**; (3) **fail-closed** ante directorio ilegible (`PermissionError`, entrada no
legible) ⇒ `False`; (4) **UNA** función de inventario (`inventario_productivo(scope)`, NK8.5) que
devuelve **un solo** mapa canónico ordenado de artifacts productivos; la exclusión de los artefactos de
protocolo es una **regla FIJA derivada** (`es_artefacto_protocolario_no_autoritativo(path)`), **nunca**
un segundo snapshot durable competidor (`no_autoritativas` está **prohibido**, G-9); (5) comparación con el testigo
(NK8.5, `verificar_testigo`).

**"Vacío" es un predicado POR CLASE DE ARTEFACTO, no global.**

| clase de artefacto | ¿un fichero vacío/`[]`/`{}` cuenta como "vacío"? | por qué |
|---|---|---|
| fichero por id dentro de un directorio (`fichas/<pid>.json`, `combates/<cid>.json`, `aventuras/<aid>/meta.json`, `combates/activo.json`, `snapshots/*`) | **NO, nunca**: su **presencia** (aunque sea 0 bytes, `{}`, `[]` o malformado) ⇒ **clase B** | el nombre del fichero **es** el id de una entidad; el fichero sólo puede existir por una escritura. `{}` en `fichas/<pid>.json` no es "vacío": es una `Ficha` inválida, es decir un write truncado o corrompido, y los dos son historia |
| agregado de entidades — **sólo** los cinco nombres reales `entidades/{pnj,lugares,pistas,objetivos,frentes}.json` | **sí, sólo la forma válida vacía** (`[]` y **sólo** `[]`) | el fichero es un array de entidades: `[]` es el valor que produce un almacén sin ninguna entidad. Cualquier otra cosa (`{}`, `null`, 0 bytes, malformado) ⇒ **clase B**. **Cualquier otro nombre** bajo `entidades/` ⇒ **clase B por presencia** |
| stream append-only (`E`, `N`) | **sí, sólo 0 bytes** | un `.jsonl` vacío es el estado inicial real. **Prohibido** tratar "0 líneas no vacías" como vacío si el fichero tiene **bytes** |
| directorio (`fichas/`, `combates/`, `entidades/`, `snapshots/`, `narrativa/`) | **sí, si no contiene ninguna entrada** | `crear_campaña_si_no_existe` **siempre** crea `fichas/` sin acto de juego; un directorio sin entradas es estructural |
| `sesiones/<sid>.jsonl` | predicado propio `clase_sesion` (abajo) | 0 bytes ⇒ `SIN_HISTORIA`; > 0 bytes ⇒ `HISTORIA`/`INDETERMINADA` |

**Regla de ambigüedad:** si un artefacto **no encaja exactamente** en una fila "vacío" ⇒ **NO es vacío**
⇒ `False` (clase B, fail-closed). Si la implementación no puede decidir la clase de una entrada ⇒
`False`. **Aserto estructural:** todo fichero JSON que no sea un agregado de entidades ni un stream
append-only `E`/`N` de 0 bytes es **autoritativo por presencia**, sin excepción por tamaño ni forma.

**Predicado de storage nuevo.**

```
es_storage_nuevo_bootstrapeable(campaña_id) -> bool
  # True SÓLO si puede PROBARSE que no hubo juego previo. NO consulta mtime, ni "último fichero",
  # ni orden de directorio.
  P1. no existe M
  P2. no existe turno_pendiente.json
  P3. no existe transicion_pendiente.json
  P4. E ausente, o existe con EXACTAMENTE 0 bytes (=> frontera física 0 explícita)
  P5. N ausente, o existe con EXACTAMENTE 0 bytes (=> frontera física 0 explícita)
  P6'. la frescura de sesiones se juzga POR CAMPAÑA OBJETIVO (SK-8, F-12). Para cada entrada s de
       sesiones/*.jsonl se computa clase_sesion(s) y, si es HISTORIA con cabecera, campaña_de_apertura(s):
         · s con clase_sesion == INDETERMINADA                          -> BLOQUEA (=> False)
         · s con clase_sesion == HISTORIA ∧ campaña_de_apertura(s) == campaña_id
                                                                        -> BLOQUEA (=> False)
         · s con clase_sesion == HISTORIA ∧ campaña_de_apertura(s) == None (histórica SIN cabecera)
                                                                        -> BLOQUEA (=> False): su
              campaña NO es demostrable, y NO se asume que sea de otra campaña
         · s con clase_sesion == HISTORIA ∧ campaña_de_apertura(s) == x != campaña_id
                                                                        -> **NO** bloquea: es evidencia
              de uso de OTRA campaña
         · s con clase_sesion == SIN_HISTORIA ∧ existe                    -> NO bloquea
         · la sesión OBJETIVO planificada (sesion-… del bootstrap): si NO existe es SIN_HISTORIA;
           si existe con historia ⇒ BLOQUEA
       # Semántica ÚNICA con A43/M31 y con NK11.3: bootstrap por campaña objetivo, no global.
  P7. para TODA entrada e del inventario de ENTRADAS: NINGUNA cae en el conjunto autoritativo
  P8. la campaña está registrada y su meta.json es válido según el contrato de R1-01
  => True sólo si P1 ∧ … ∧ P8. Cualquier entrada autoritativa, o cualquier ambigüedad => False.
```

**`clase_sesion` — predicado por contenido productivo.** `storage/sesiones/` es **compartido** y la
**única** evidencia de pertenencia es la cabecera de apertura; `campaña_de_apertura()` devuelve `None`
para una sesión cuya primera línea no es `{"tipo":"sesion",…}`, y el borde la trata como histórica y
**continúa**. Por tanto una sesión **no vacía y sin cabecera** pasaría un predicado ingenuo.

```
clase_sesion(s) -> SIN_HISTORIA | HISTORIA | INDETERMINADA
  S0. `s` no existe                                       -> SIN_HISTORIA
  S1. `s` existe con 0 bytes / 0 líneas físicas           -> SIN_HISTORIA   (estructural)
  S2. cabecera válida {"tipo":"sesion", campaña_id: x}
        · x == campaña_id  -> HISTORIA
        · x != campaña_id  -> HISTORIA    (sesión de OTRA campaña: evidencia de uso del storage)
  S3. histórico legítimo: primera línea no-`sesion` (p. ej. `user`) ∧ `s` NO vacía  -> HISTORIA
  S4. corrupto / no interpretable (primera línea truncada sin `\n`, no-UTF-8, no-JSON, o cabecera
      tipo=="sesion" sin campaña_id válido)               -> INDETERMINADA  (fail-closed)
  S5. cualquier otro caso                                 -> INDETERMINADA  (fail-closed)
```

La clase A (storage) exige, para la campaña objetivo, `P6′` (arriba): **no** bloquea una sesión
`HISTORIA` de **otra** campaña; **sí** bloquea una `HISTORIA` de **esta** campaña, una `INDETERMINADA`,
y una `SIN_HISTORIA` ausente de la sesión objetivo planificada. Una sesión histórica **sin cabecera**
(`HISTORIA` con `campaña_de_apertura() == None`, S3) **bloquea**: su campaña no es demostrable y **no**
se asume que sea de otra campaña. Sólo **no** bloquea una `HISTORIA` cuya cabecera declare
`campaña_id != campaña_id` (evidencia de uso de otra campaña). El predicado **no usa `mtime`**.

**Permitido en clase A** (no la descalifica): el `meta.json` de una campaña registrada; los directorios
de la campaña y sus subdirectorios **vacíos**; y `storage/_backups/` (AGENTS §16, fuera del inventario).

### NK12.4 — Frontera del avance objetivo (referencia)

El productor del avance de la frontera objetivo está en **NK7.3** y la **magnitud** que se exige es
`frontier_objetivo_esperado(U)` (**NK7.4**, el fold de los `APPEND_BACKED` `APPLIED`, en orden
`effect_seq`). La regla del «fresh header» (frontera inicial = longitud de la cabecera) aplica **sólo**
en el instante de la `CREATE_BACKED` inicial; desde entonces la frontera **avanza** con cada efecto
legítimo `APPLIED` sobre el stream objetivo, y `validar_U` compara contra el fold — **no** contra la
frontera predecesora de forma universal (NK12.2 c-bis/f-bis.2).

### NK12.5 — Qué es `INVALID` y qué NO (SK-2, F-06; set CERRADO)

`INVALID` es la marca de un **estado durable que ningún productor canónico puede emitir** o de una
combinación imposible. Es un set **cerrado**; **no** incluye la incompletitud.

| `INVALID` ES (y sólo esto) | |
|---|---|
| **combinación imposible** | p. ej. `CLASE-B` con `fase_ejecucion != COMPLETA`; `PREPARED` con un efecto no-`APPLIED` |
| **schema corrupto** | payload que no deserializa; `version_schema` no soportada; campo obligatorio ausente; enum fuera de rango |
| **binding inconsistente** | prueba↔sobre↔target no cierra (rutas, payloads, hashes, `eventos[0].id`); campaña del sobre ≠ `U.campaña_id`; sesión de otra campaña |
| **fase ilegal para el tipo** | `fase_ejecucion` que el `tipo_unidad` no declara (NK3-ter) |
| **prueba incompatible** | `clase` ≠ tipo de prueba; dos pruebas; cero prueba; residuo en clase que no lo admite |
| **estado sin productor canónico** | una forma que ningún productor de NK4 puede emitir (p. ej. contenedora pura con prueba inventada) |

| `INVALID` NO ES | |
|---|---|
| **unidad INCOMPLETA** | `fase_ejecucion != COMPLETA` en `CLASE-A` es un estado **normal** y **recuperable** (NK8.3bis): NO es `INVALID` |
| **cola pendiente** | EOF físico > frontera confirmada NO es corrupción por sí solo (NK11.4-bis) |
| **efecto no adjudicado** | `INTENT`/`NOT_APPLIED`/`UNDECIDABLE` son estados **productivos** válidos (NK5), no formas inválidas |

**Regla dura (N25).** Ninguna matriz puede decir `RECOVER` y `INVALID` para el mismo observable: si un
estado es recuperable (tiene acción determinista), `validar_U` **debe** aceptarlo. La incompletitud de
una unidad válida es **recuperable**, nunca `INVALID`.

---

## NK13 — Aborto limpio

**El aborto limpio es una decisión de UNIDAD, no un estado de efecto.** Es un predicado **cerrado y
observable**, sin política externa. El fallo de cualquier cláusula ⇒ **no** hay aborto limpio: se
reanuda o se falla cerrado.

```
aborto_limpio_permitido(U)
  ⇔  tipo_unidad ∈ {TOOL, CONTROL_CIERRE}                 # set CERRADO, por tipo
  ∧  (1) la unidad está OPEN (CLASE-A; no ha preparado commit)
  ∧  (2) ningún efecto de U está APPLIED y ninguno está UNDECIDABLE
  ∧  (3) TODOS los efectos inscritos están DEMOSTRABLEMENTE NOT_APPLIED
  ∧  (3-bis) NINGÚN efecto inscrito es `replayable` (NK6.3)
  ∧  (4) ninguna cola durable ni artefacto atribuible a esta unidad está presente/aplicado:
          (4.a) el testigo se verifica con IGUALDAD EXACTA (NK8.5 verificar_testigo) — ver abajo;
          (4.b) ninguna ventana de la unidad está escrita;
          (4.c) ninguna CREATE_BACKED APPLIED;
          (4.d) ninguna frontera física EXCEDE la que el BEGIN midió
  ∧  (5) commit_event AUSENTE y M == U.prueba_manifest
  => abandonar la UNIDAD ENTERA: unlink U ; fsync(dir) ; sin COMMIT ; sin tocar M
```

**(4.a) — el predicado no usa `⊆`.** La redacción anterior aceptaba «fronteras físicas **⊆**
`U.fronteras_iniciales`», y una **contención** admite exactamente los estados que NO son limpios:
una truncación por debajo de la frontera inicial, una pérdida de datos, un artefacto **desaparecido**.
La redacción correcta es una **igualdad exacta** contra lo que el BEGIN autorizó:

```
storage_limpio_respecto_al_begin(U) -> bool       # la única definición; la usa NK13 y NK8.5
  # exige que U tenga TestigoStorage (NK8.5): TOOL y CONTROL_CIERRE lo capturan en el BEGIN.
  # Si U no lo tiene (o está ROTO), el predicado es NO limpio: fail-closed.
  · para CADA artefacto productivo presente en el BEGIN:
        medida ACTUAL EXACTAMENTE IGUAL (bytes, sha256 y sha256_cabecera) => ok
        MISMA LONGITUD con DISTINTO sha256 (sustitución de igual tamaño) => NO limpio
        diferencia de bytes (mayor, menor o distinta) => NO limpio   # truncación y crecimiento NO son limpios
        ausente ahora => NO limpio                                  # desaparición NO es limpio
  · para CADA artefacto nuevo (no presente en el BEGIN):
        autorizado EXPLÍCITAMENTE por el protocolo de ESTA unidad (la sesión objetivo de una
        CREATE_BACKED) => ok; cualquier otro => NO limpio
  · para CADA artefacto declarado AUSENTE en el BEGIN y presente ahora:
        la ÚNICA excepción es la sesión objetivo anunciada por la prueba `CREATE_BACKED`
        => ok; cualquier otro => NO limpio                              # ausente ≠ vacío ≠ perdido
  · un fichero truncado, uno borrado, uno con bytes distintos, uno SUSTITUIDO por otro de igual
    longitud, o una ruta desaparecida NO son «limpios»: la comparación es de IDENTIDAD (bytes +
    sha256), no de contención ni de longitud.
```

Reglas duras de (4):

1. **Ninguna cláusula se relaja para «dejar sitio» a una excepción.** El único crecimiento admitido
   es un `APPEND_BACKED` `APPLIED` de esta unidad (y entonces (2)/(3) ya bloquean el aborto).
   **Ningún subconjunto cuenta como limpio** (N23): la comparación es **exacta** contra el testigo.
2. **El residuo `R1_05_104` `NOT_APPLIED`** (artefacto sin crecimiento NI mutación, NK5.1) es la fila
   que **puede** habilitar el aborto; y sólo con `storage_limpio_respecto_al_begin(U) == True`. Con el
   target **truncado** o **crecido** el residuo es `UNDECIDABLE` (NK5.1) ⇒ no hay aborto limpio.
3. **Ausencia de `U` ⇒ la unidad no está abierta:** (1) falla (la unidad abierta es el sujeto del
   predicado).
4. **El aborto limpio es una decisión de UNIDAD, no un estado de efecto.** Una sola acción por disco
   (N10).

**Precedencia NORMATIVA entre REPLAY y ABORTO LIMPIO** (sin «preferencia» y sin exigir cero efectos
inscritos):

1. se adjudican **todos** los efectos (`RECOVER_EFFECT`);
2. si algún efecto inscrito está `NOT_APPLIED` **y** es `replayable` (`modo_replay == REPLAYABLE`) ⇒ la
   **única** acción es **replay** + **re-adjudicación durable**; el aborto limpio **no es elegible**
   (la cláusula (3-bis) es falsa);
3. si existen **únicamente** efectos bajo el **residuo declarado de R1-05-104**
   (`modo_replay == RESIDUO…`), **demostrablemente `NOT_APPLIED`**, y se cumple el resto del predicado
   cerrado ⇒ el aborto limpio **puede** ser elegible — **no** se exige «cero efectos inscritos»: el
   residuo declarado es exactamente la clase estrecha que sí lo permite;
4. si el residuo **no** satisface completamente el predicado ⇒ `RECOVERY_REQUIRED`, cero escrituras;
5. un efecto `APPLIED` o `UNDECIDABLE` no inventa un clean-abort: se aplican sus reglas (`APPLIED` ⇒
   no se re-ejecuta; `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED`).

**Un mismo disco produce una sola acción.**

**El set de tipos es CERRADO y enumera, no delega.** No existe una condición «la política lo permite»:
una política no es un observable.

| `tipo_unidad` | ¿aborto limpio? | por qué |
|---|---|---|
| `TOOL` | **sí** | unidad administrativa sin rotación: sus efectos son apéndices a `S` (y subops de dominio), todos `NOT_APPLIED` por (3); descartarla deja el disco **exactamente** como antes del BEGIN |
| `CONTROL_CIERRE` | **sí** | íd.: el cierre abandona y el predecesor sigue siendo el vigente |
| `NORMAL` | **no** | contiene el turno conversacional del jugador (`S.user`): abandonarlo perdería el mensaje y su `turno_base`; se reanuda por replay o se falla cerrado |
| `CONTROL_NUEVA` | **no** | puede haber creado `S2`; si la creación no está `APPLIED` el artefacto no existe y **igual** el desenlace es reanudar/fail-closed antes que introducir un cuarto camino; si está `APPLIED`, lo bloquea (4) |
| `CONTROL_BOOTSTRAP` | **no** | un aborto aquí re-abre el bootstrap sobre un storage que ya escribió; su resolución es fail-closed (R1-06) |

**Un `NOT_APPLIED` individual NO es éxito.** El aborto limpio **no** convierte un efecto `NOT_APPLIED`
en «aplicado y listo»: sólo puede abandonar la **unidad entera** bajo (0)-(5), y **nunca** deja un
`TARGET` ni un `M` escrito.

**Prohibido:** tratar `NOT_APPLIED` como éxito terminal de un efecto con INTENT durable y seguir al
COMMIT; omitir ese efecto y cerrar igual; preparar un `TARGET` con un efecto en `NOT_APPLIED`/
`UNDECIDABLE`; borrar `U` mientras la unidad tiene un efecto `APPLIED` (no se deshace un efecto
`APPLIED`); declarar un efecto opcional/saltable una vez que tiene INTENT durable; y el **commit
parcial** (NK6.4/NK9.2).

**Regla de excepción.** **Prohibido** marcar «abortada» porque Python lanzó una excepción. Tras la
excepción, el protocolo ejecuta el **mismo** clasificador (NK5.1): prueba presente y ausencia
concluyente ⇒ `NOT_APPLIED`; efecto demostrado ⇒ `APPLIED`; prueba incoherente ⇒ `UNDECIDABLE` +
`RECOVERY_REQUIRED`; ningún artefacto de la operación existe todavía ⇒ `NOT_APPLIED`. Una excepción
**no** es evidencia: es sólo el disparador del clasificador.

---

## NK14 — Ventanas de crash (fronteras atómicas)

Convención universal: **toda fila asume `reparar_transiciones(c)` ejecutado primero**, y además
—desde la corrección SK-5— que la validación **ESTRUCTURAL** del storage relevante (NK8.3 paso 0.b,
NK11.4-bis) se ejecutó ANTES de adjudicar cualquier efecto: si sale estructuralmente rota, la única
fila aplicable es «FAIL CLOSED, cero escrituras». La **cola pendiente** (EOF físico > frontera
confirmada) se adjudica aparte, por atribución a efectos `INTENT` de la misma `U` ordenados por
`effect_seq` (NK11.4-bis). «Admite» = el REPL acepta input nuevo. **Cero** timestamps, `mtime`, «el más
reciente», «reintentar y ver» o heurística de cualquier clase.

**Primitivas de durabilidad.**

```
crear_pending_durable_exclusivo(ruta, texto):
    tmp := dir / f".{ruta.name}.{uuid4().hex}.tmp"      # NO publicado
    open O_WRONLY|O_CREAT|O_EXCL ; write ; fflush ; fsync ; close
    os.link(tmp, ruta)      # publica SIN sobrescribir; FileExistsError si ya existe (exclusión)
    os.unlink(tmp)
    fsync_dir(dir)

actualizar_pending_atomico_durable(ruta, texto):
    tmp := … ; write ; flush ; fsync(tmp) ; os.replace(tmp, ruta) ; fsync_dir(dir)

eliminar_pending_durable(ruta):  os.unlink(ruta) ; fsync_dir(dir)
```

**Dos propiedades separadas:** **EXCLUSIÓN** (cardinalidad 1) la da `O_EXCL` + el predicado de
admisión, y **no** requiere `fsync` de directorio; **DURABILIDAD** requiere `fsync` de fichero **y** de
directorio, y el retorno del BEGIN ocurre **después** del `fsync` de directorio. La vía directa
(`_crear_exclusivo`) escribe en la **ruta publicada**: un corte a mitad deja un fichero truncado en la
ruta publicada, así que `U` **no** la usa. Ningún `fsync` de directorio existe hoy en el árbol: R1-05
lo introduce **sólo** para `U` y `M`.

| productor / efecto | ANTES de la publicación atómica | DESPUÉS de la publicación | DESPUÉS del efecto físico / antes de actualizar `U` | DESPUÉS de actualizar `U` |
|---|---|---|---|---|
| **sellado de identidad** (op/subop) | no existe el elemento durable ⇒ no hay efecto que adjudicar; reintento asigna el **mismo** ordinal libre | existe el elemento **completo** (`INTENT` + prueba + sobre + identidad) y es adjudicable | — | — |
| **BEGIN** | nada (o `tmp` no publicado) ⇒ no hay `U`; re-BEGIN limpio | `U` `CLASE-A` válida y durable; la ventana de creación no contiene operaciones | — | — |
| **APPEND** (`S`/`N`) | `U`(INTENT) + `size == offset_inicial` ⇒ `NOT_APPLIED` ⇒ replay por bytes | — | `U`(INTENT) + bytes completos ⇒ `APPLIED`, sólo marcar | `size > offset_final_esperado` **sólo si** `atribuir_tail` (NK11.4-bis B) explica TODO el sufijo (`offset_final_esperado:size`) por effects posteriores de la MISMA `U`; en caso contrario ⇒ `UNDECIDABLE` (escritor ajeno posterior **no** se denuncia como `APPLIED`). **No** hay regla local: la autoridad es `atribuir_tail` |
| **APPEND parcial** | — | — | `offset_inicial < size < offset_final_esperado`, o `sha256` distinto en la ventana ⇒ `CORRUPTION` ⇒ `RECOVERY_REQUIRED` | íd. |
| **estado confirmado de `E`** (`ConfirmedEventAnchor`, NK1.3 r.1-bis) | — | prefijo pre-commit `[0:O]` verificado por huella **y** commit event canónico en `O` | bytes de `[0:O]` sustituidos con igual longitud ⇒ huella distinta ⇒ **FAIL CLOSED**; registro en `O` no canónico (`id`/`datos`/`tool`/`tipo`)/no empieza en `O` ⇒ **FAIL CLOSED** (Q2/Q3, incluso tras `unlink U`); `len(E) == O` con `M == TARGET` ⇒ **COMMIT_PENDIENTE** (append del evento) | `len(E) > O + len(C)` por una `U` POSTERIOR legítima ⇒ se adjudica por `atribuir_tail` (no es corrupción) |
| **CREATE + frontera** (`CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`) | `U`(INTENT) + fichero ausente ⇒ `NOT_APPLIED` ⇒ crear con id/ruta/bytes persistidos | — | ruta publicada, cabecera parcial/truncada ⇒ `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED` (no recrear encima) | cabecera completa ⇒ `APPLIED` ⇒ marcar (idempotente); fichero divergente ⇒ `INTEGRITY_ERROR` ⇒ `RECOVERY_REQUIRED` |
| **avance de la frontera objetivo** (NK7.3) | `U` puede mostrar el efecto no-`APPLIED` y/o la frontera obsoleta; la recuperación re-adjudica y **reconstruye** la frontera | `APPLIED` **y** frontera avanzada existen **juntas** (una sola escritura) | — | — |
| **replay de un `NOT_APPLIED`** | — | — | el replay ya produjo el efecto y un corte llega antes del `fsync` de la re-adjudicación ⇒ al reiniciar se **re-adjudica PRIMERO**: la prueba ya muestra el efecto ⇒ `APPLIED` y **cero** segundos replays | `U` refleja `APPLIED`; `PREPARE` procede |
| **PREPARE** (`CLASE-A → CLASE-B`) | antes del `os.replace`: `U` publicada sigue siendo `CLASE-A` válida (el `tmp` **no** es publicación) | después: `U` `CLASE-B` **completa** (las tres claves) | — | tras el `replace` y antes del `fsync` de directorio: `U` es `CLASE-B` o, tras pérdida, `CLASE-A`; ambas son versiones **válidas** de la misma unidad ⇒ reclasificar desde cero |
| **COMMIT final** | `U`(abierta) ⇒ preparar | `commit_event` durable, `M` predecesor, `id ∉ E` ⇒ **PREDECESSOR**: **1** despacho con el evento persistido | estado escrito (`M == TARGET`), evento no, `E` termina en `O` ⇒ **COMMIT_PENDIENTE**: R0-03 apenda el **mismo** evento persistido ⇒ reclasificar ⇒ `TARGET` | `M == TARGET` + `verificar_commit_event_confirmado(M, E)` (commit event en `O`, `id == evento_confirmado_id`, `datos == M`) ⇒ **TARGET**: verificar → `unlink U` → `fsync dir`; `unlink` hecho y `fsync` no ⇒ presente ⇒ reintento, ausente ⇒ cerrado. Tras `unlink`: la integridad se sigue verificando con `M`+`E` (NK1.3 r.1-bis) |
| **cola pendiente** (EOF > frontera confirmada) | — | — | append físico completo, crash antes de actualizar `U` ⇒ cola exactamente esperada ⇒ `APPLIED` + frontera en una escritura (NK11.4-bis) | cola divergente/no atribuible ⇒ `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED`; **nunca** se escribe encima |
| **fase de ejecución** (NK3-ter) | la fase y el efecto que la cierra se publican juntos; un crash antes deja la fase anterior | `fase_ejecucion != COMPLETA` ⇒ `CLASE-A` recuperable | la recuperación deriva el trabajo siguiente de la fase y **continúa** (NK8.3bis) | `fase_ejecucion == COMPLETA` ⇒ `PREPARE` evaluable si además todos los efectos están `APPLIED` (NK6.4) |
| **bitácora** (NK8.4bis) | — | — | `N` fsyncado y crash antes del `.md` ⇒ proyección divergente/ausente | el **siguiente** arranque la regenera (paso 4-bis de NK11.2-bis); **cero** efecto sobre adjudicaciones |

**Estados totales del COMMIT** (NK9.7) cubren las filas de la última columna. **Ninguna fila con el
mismo observable durable ordena acciones distintas** (N10).

**Estados del testigo del bootstrap:** ver NK11.3 (matriz I, resumida): la `U` propia y los `.tmp` no
rompen el testigo; un fichero productivo nuevo, una entrada desaparecida, un cambio de bytes fuera de
la sesión planificada o una entrada que pasa de no-autoritativa a autoritativa ⇒ `ROTO` ⇒
`INVALID_BOOTSTRAP`.

### NK14.1 — Migración v1→v2

Migrador **idempotente** en `scripts/migraciones/001_estado_partida_v1_a_v2.py` y **cero** migración de
storage real.

| aspecto | decisión |
|---|---|
| entrada | `estado_partida.json` con `version_schema == 1` |
| salida | `version_schema == 2`; **tres** campos de frontera NUEVOS a `null` (UNKNOWN) —`sesion_bytes_confirmados`, `evento_confirmado_id`, `narrativa_bytes_confirmados`— y el gate `version_schema` de `1 → 2`; el resto conservado |
| backup | **antes** de mutar, copia en `storage/_backups/<c>/<timestamp>/` (AGENTS §16); la copia se **verifica antes** de retirar/reemplazar |
| idempotencia | aplicar 2× ⇒ bytes idénticos |
| efecto sobre la admisión | el `M` v2 migrado ⇒ `RECOVERY_REQUIRED` con motivo «el manifest migrado de v1 no puede probar sus fronteras» |

**Los nombres de los campos del migrador están fijados por el esquema REAL de `EstadoPartida`**
(`src/dm_agent/esquemas/estado.py:29-36`), no por una enumeración genérica de «fronteras»:

| # | campo del `M` v1 (real) | valor en el `M` v2 migrado |
|---|---|---|
| 1 | `sesion_id` | se **conserva** tal cual (es un `str \| None` y **ya existe** en v1: no lo crea el migrador) |
| 2 | `sesion_bytes_confirmados` (**nuevo** en v2) | `null` (UNKNOWN) |
| 2-bis | `sesion_prefix_sha256` (**nuevo** en v2) | `null` (UNKNOWN; ⇔ offset `null`) |
| 3 | `evento_confirmado_id` (**nuevo** en v2) | `null` (sin eventos confirmados) |
| 4 | `narrativa_bytes_confirmados` (**nuevo** en v2) | `null` (UNKNOWN) |
| 4-bis | `narrativa_prefix_sha256` (**nuevo** en v2) | `null` (UNKNOWN; ⇔ offset `null`) |
| 5 | `eventos_byte_offset` (**nuevo** en v2) | `null` (UNKNOWN) |
| 5-bis | `eventos_prefix_sha256` (**nuevo** en v2) | `null` (UNKNOWN; ⇔ offset `null`) |
| — | resto de campos de v1 (`id`, `campaña_id`, `personaje_activo_id`, `fase_actual`, `escena_actual`, `turno`) | se **conservan** sin cambio |
| — | `version_schema` | `1 → 2` |

**Aclaraciones duras.**

1. **Los campos de frontera NUEVOS en v2 son TRES de offset, y los tres pasan a `null` (UNKNOWN):
   `sesion_bytes_confirmados`, `evento_confirmado_id` y `narrativa_bytes_confirmados`**, más
   `eventos_byte_offset`. Además, v2 añade los campos de **huella del prefijo confirmado**
   (`sesion_prefix_sha256`, `narrativa_prefix_sha256`, `eventos_prefix_sha256`, NK1.3), que también
   pasan a `null` (UNKNOWN ⇔ offset `null`). El resto de cambios v1→v2 es el **gate de versión**
   `version_schema` (`1 → 2`). **No** se toca `sesion_id`: **ya existe** en v1 y se **conserva** (no lo
   crea el migrador, no pasa a `null`). La tabla de `M` v2 (NK1.1) declara las fronteras nullable de
   offset más sus huellas, más `sesion_id`, que es v1.
2. **El migrador NO crea fronteras históricas** y **no** toca `sesion_id`, `escena_actual`, `turno`,
   `fase_actual` ni `personaje_activo_id`.
3. La implementación de R1-05 **no** incluye la migración de storage real: es **R1-06**. Aquí sólo se
   fija la **forma de los campos** para que el migrador de R1-05 sea coherente con el esquema (SK-14);
   **no** se anticipa ninguna fase posterior.

**No** se inventan fronteras históricas: `null` = DESCONOCIDO ≠ `0` = vacío confirmado. R1-05 **no**
reconcilia el `M` migrado (evidencia legada sin prueba, caso B): su admisión devuelve
`RECOVERY_REQUIRED` y su primitiva devuelve `RECHAZADO(legado)` sin tocar nada.

---

## NK15 — Criterios de aceptación y conformidad

Sólo criterios **externamente significativos**. Cada uno es observable con la suite.

| id | criterio | cómo se mide |
|---|---|---|
| **A1** | crear/elegir campaña y arrancar admite `NORMAL`/`TOOL` con `M` v2 válido | test de admisión end-to-end |
| **A2** | continuación **exacta**: `M` es el último punto confirmado con fronteras medidas | `M` == `TARGET` round-trip por clase |
| **A3** | unidad `TOOL` directa: abre y cierra su unidad exactamente una vez | espía sobre `begin_unidad`/`turno.confirmar` |
| **A4** | `CONTROL_NUEVA` crea la sesión objetivo y deja `M.sesion_id` = id objetivo y su frontera medida | matriz C7/C9 |
| **A5** | bootstrap sólo con storage demostrablemente nuevo; con historia ⇒ `BOOTSTRAP_DELEGADO_A_R1_06` | predicado de storage nuevo + testigo |
| **A6** | crash alrededor de **cada** frontera atómica de NK14 ⇒ acción determinista y cero duplicación | matriz NK14, cada fila con su test de fallo inyectado |
| **A7** | rechazo cross-campaña: campaña/ruta del llamador nunca redirige una operación; un replay cross-campaña ⇒ `INVALID`, cero escrituras | binding completo + ruta canónica |
| **A8** | validación estricta a EOF: cada detector de NK11.4 con su fixture negativa | G-strict |
| **A9** | sin efectos duplicados: ningún `APPLIED` se re-ejecuta; el replay no duplica apéndices | matrices A4/A5, B3, C4; contador de apéndices == 1 |
| **A10** | sin commit parcial: con un efecto no-`APPLIED` **no** se escribe `M` | gate de `PREPARE` |
| **A11** | comportamiento determinista del residuo R1-05-104: se declara, no se replaya, aborto de unidad o `RECOVERY_REQUIRED` | matriz A9/B6 + precedencia de NK13 |
| **A12** | `U` discriminada: el BEGIN **omite** las tres claves; `null` ⇒ `INVALID`; una o dos claves ⇒ `INVALID` | serializar el `U` del BEGIN e inspeccionar el JSON |
| **A13** | round-trip de `CLASE-A` con nullable legítimos a `null` valida e iguala | test de round-trip; `exclude_none` prohibido |
| **A14** | ninguna petición inválida de FASE 0 produce escrituras | los casos de NK11.1/NK11.5 con asertos de ausencia de `U`/apéndices/eventos/`M` |
| **A15** | ninguna tool `INTERNAL` es alcanzable desde `/tool` ni desde el LLM | gate `EXTERNAL` sobre los dos vocabularios |
| **A16** | cardinalidad de `U` ≤ 1 por campaña | dos BEGIN ⇒ el segundo `RECOVERY_REQUIRED`; `O_EXCL` |
| **A17** | una operación contenedora pura es construible, válida, sin prueba inventada y no condiciona a sus hijas | `validar_U` acepta; productor sin `prueba` |
| **A18** | una subop `CREATE_BACKED` tiene forma serializada real, productor normativo y round-trip | serializar/releer campo a campo; `validar_U` |
| **A19** | la frontera objetivo de `CONTROL_NUEVA` es la del stream objetivo, no la del predecesor | matriz C7/C9 |
| **A20** | `PREPARE` rechaza un efecto `INTENT`/`NOT_APPLIED`/`UNDECIDABLE` | gate de `PREPARE` |
| **A21** | la reconciliación de una `U` existente vuelve al ciclo normal y no genera acción alternativa | matriz J6 |
| **A22** | el aborto limpio es determinista: el mismo disco ⇒ una sola acción | precedencia de NK13 |
| **A23** | `APPEND_BACKED` sellado con el renderer del dueño real | bytes de `S` (espaciado) y `N` (compacto) byte-idénticos; renderer equivocado ⇒ `CORRUPTION` |
| **A24** | una unidad sin suboperaciones produce un `TARGET` válido | `applied_scene_subops == ∅` ⇒ escena del predecesor |
| **A25** | **sin commit parcial por composición incompleta:** un `NORMAL` con `S.user` `APPLIED` y `fase_ejecucion != COMPLETA` **no** escribe `M` | test de composición parcial (Y1) |
| **A26** | **frontera objetivo = fold:** un `NORMAL` con un append `APPLIED` publica `F+n` y `validar_U` devuelve `CLASE_A`; una frontera obsoleta (`F` con `APPLIED` que exige `F+n`) ⇒ `INVALID` | Y2 + C13 |
| **A27** | **prueba y replay hablan del mismo target:** un `U` con prueba en A y sobre en B ⇒ `INVALID` y **cero** adjudicación/replay | Y9 + C9/C10 |
| **A28** | **residuo 104 determinista:** sin crecimiento ⇒ `NOT_APPLIED`; con crecimiento ⇒ `UNDECIDABLE` ⇒ **sin** aborto limpio | Y11/Y12 + M18/M19 |
| **A29** | **validación estricta antes de la recuperación:** `E` con línea corrupta ⇒ `RECOVERY_REQUIRED` y **cero** escrituras de R1-05 | Y3 + M22 |
| **A30** | **multi-evento:** todos presentes ⇒ `APPLIED`; todos ausentes ⇒ `NOT_APPLIED`; subconjunto parcial ⇒ `UNDECIDABLE` | Y10 + M12-M14 |
| **A31** | **aborto limpio EXACTO:** un storage truncado, con un artefacto desaparecido o **sustituido por otro de igual longitud** **no** es limpio; sólo la igualdad exacta (bytes + sha256) con el testigo lo permite | Y11/Y12 + NK13(4.a) + NK8.5 |
| **A32** | **namespace estable:** el `commit_event.id` de un `(campaña, turno_tx_id)` es idéntico entre implementaciones conformes | literal `7db4c14c-46af-5b81-a577-b220010a624c` en código |
| **A33** | **binding de campaña sin `Event v2`:** un `replay_envelope.campaña_id` distinto de `U.campaña_id` ⇒ `INVALID`, cero escrituras; el log buscado es el de `U` | Y13 + NK1.5-ter regla 5 |
| **A34** | **contexto reconstruido con campos existentes:** una escena `APPLIED` aparece en el contexto | Y15 + NK7.2 regla 2 |
| **A35** | **bitácora proyectada/regenerada determinista:** regenerar dos veces produce bytes idénticos y no altera ninguna clasificación | Y15 + NK8.4bis |
| **A36** | **progreso durable, no un booleano:** `fase_ejecucion` es el ÚNICO observable; `ejecucion_completa(U) == (fase_ejecucion == COMPLETA)`; un payload con un campo booleano de completitud ⇒ `INVALID` | Y1/Y6 + NK1.3-quater + NK12.2 a |
| **A37** | **toda unidad incompleta tiene trabajo siguiente:** de `fase_ejecucion` se deriva el efecto obligatorio que falta, **sin** leer el disco; la recuperación continúa desde la fase | Y1/Y6 + NK3-ter |
| **A38** | **orden TOTAL de efectos:** dos efectos que avanzan el mismo stream con `effect_seq` `0` y `1` producen **una** frontera única; `effect_seq` duplicado/hueco/desincronizado ⇒ `INVALID` | Y5 + NK1.5-bis-2 + NK12.2 f-bis.3 |
| **A39** | **validación estructural ≠ adjudicación:** EOF físico > frontera confirmada **no** es corrupción; una cola exacta se adjudica `APPLIED`; una cola divergente ⇒ `UNDECIDABLE`; un record roto ⇒ fail-closed | Y2/Y3/Y4 + NK11.4-bis |
| **A40** | **binding de campaña por layout REAL:** una sesión en `storage/sesiones/<sid>.jsonl` con `campaña_de_apertura() == U.campaña_id` ⇒ `VALID`; una sesión de **otra** campaña ⇒ `INVALID` | Y7/Y8 + NK1.5-ter |
| **A41** | **`REPLAYABLE` vs residuo es OBJETIVO:** con las seis magnitudes sellables, declarar residuo ⇒ `INVALID`; `EVENT_BACKED`/`CREATE_BACKED` con residuo ⇒ `INVALID` | NK1.6 + NK12.2 f.3 |
| **A42** | **`TestigoStorage` no es exclusivo del bootstrap:** `TOOL`/`CONTROL_CIERRE` lo capturan en el BEGIN; sin él, el aborto limpio es inalcanzable | Y11 + NK8.5 + NK13(4.a) |
| **A43** | **bootstrap POR CAMPAÑA:** con otras campañas y sesiones existentes, el bootstrap de una campaña objetivo fresca es legal; una sesión de otra campaña **no** lo bloquea | Y13 + NK11.3 + NK12.3 P6′ |
| **A44** | **precedencia ÚNICA de arranque:** con `U` pendiente y una petición inválida, se recupera **primero** (escalones 3-7) y luego se rechaza la petición con cero escrituras atribuibles a ella | Y1 + NK11.2-bis |
| **A45** | **integridad del prefijo confirmado:** una sustitución de igual longitud dentro del prefijo confirmado de `S`/`N`/`E` ⇒ FAIL CLOSED; el contexto sólo usa prefijos con `prefix_sha256` verificado | Z1 + NK1.3 + NK7.2 |
| **A46** | **una sola función de atribución de tail:** un effect puede ser `APPLIED` con EOF posterior sólo si todos los bytes hasta EOF quedan explicados por effects posteriores de la misma `U`; bytes extra inexplicados ⇒ `UNDECIDABLE` | Z5/Z6 + NK11.4-bis B + NK5.1 |
| **A47** | **CREATE lifecycle único:** target planificado ausente ⇒ `NOT_APPLIED` (no error estructural); target exacto ⇒ `APPLIED` + `ConfirmedPrefix` inicial; cabecera de otra campaña ⇒ `INVALID` antes del replay | Z2/Z3/Z4 + NK11.4-ter |
| **A48** | **rotación ejecutable:** tras CREATE+crash, `frontier_objetivo_esperado(U)` da la frontera inicial derivada del CREATE (no `None`/ajena) | Z3 + NK7.4 |
| **A49** | **unidad incompleta recuperable:** `CLASE-A` con fase legal no terminal es `VALID` RECOVERABLE con siguiente acción; mismo disco ⇒ una clasificación | Z7 + M2 + NK8.3bis/NK12.5 |
| **A50** | **bootstrap por campaña:** bootstrap de campaña B con sesión válida de campaña A es legal (sin colisión); bloquea misma id/ruta/binding | Z8 + NK11.3/NK12.3 P6′ |
| **A51** | **Tool calls durables:** `LLMToolBatch`+`ToolInvocationPlan` por invocación; una tool mutante con el dominio `APPLIED` y el `tool_result` pendiente **continúa** desde el plan y persiste el resultado pre-sellado; **cero** rerun | Z9 + NK4.7-bis |
| **A52** | **testigo con una sola autoridad:** `current == inventario_productivo(scope)` EXACTO; misma longitud/distinto hash ⇒ no limpio | Z10 + NK8.5/NK13 |
| **A53** | **after-state tipado:** una combinación genérica/no interpretable de `after_state_esperado`/`dueño_escritor` ⇒ `INVALID` (unión discriminada, no `object`/`str`) | Z11 + NK1.7/NK1.7-bis |
| **A54** | **residuo104 explícito:** writer ∈ allowlist ⇒ fila del residuo; writer ∉ allowlist que no puede sellar bytes ⇒ **no** dispatch (error de spec); hoy `RESIDUE104_ALLOWED_WRITERS = ∅` | Z12/Z13 + NK1.11/NK1.11-bis |
| **A55** | **prefijo de `E` con ancla durable (`ConfirmedEventAnchor`):** `M` lleva `eventos_byte_offset` (INICIO del commit event)+`eventos_prefix_sha256` (huella del prefijo PRE-COMMIT); una sustitución de igual longitud de ese prefijo ⇒ FAIL CLOSED; el commit event se verifica contra `M` sin autorreferencia | H1/H14/H15 + NK1.3 r.1-bis + N37 |
| **A56** | **TARGET con offsets+hashes coherentes:** un `TARGET` con offset avanzado y hash heredado ⇒ `INVALID`; para `E`, el offset es de INICIO del commit event (no `len(E)`) y su huella cubre sólo el prefijo pre-commit; no se sella un `M` que viole su validador | H2 + NK9.5/NK9.4 + N37 |
| **A57** | **APPLIED+frontier atómicos en recovery:** recovery publica `APPLIED` junto con la frontera avanzada (una escritura) | H3 + NK7.3/NK6.1 + N38 |
| **A58** | **`atribuir_tail` autoridad única:** exact `A` + extra no atribuible ⇒ `UNDECIDABLE` (ninguna regla local da `APPLIED`) | H4 + NK11.4-bis B + N31 |
| **A59** | **NORMAL con 0..N tool calls durables (multi-round, F-08):** `tool_batches` append-only fija lista/orden por respuesta; cada invocación tiene identidad (ordinal local por batch) y plan; `validar_U` acepta `tool_batches`/`tool_plans` en `NORMAL` | H5/H6/H17 + NK4.7-bis + NK12.2 f-quater |
| **A60** | **reanudación de la 2.ª tool sin rerun:** T1 con dominio `APPLIED` y crash antes del resultado ⇒ se persiste el `S.tool_result` desde el plan; **cero** rerun | H7 + NK4.7-bis + N39 |
| **A61** | **mutabilidad por efectos reales:** una tool con `modifica=[]` pero efecto real sobre `N` se clasifica mutante por su plan real | H8 + NK4.7-quater |
| **A62** | **CREATE usa el header REAL:** header sin `sesion_id` con path/id/campaña correctos ⇒ `VALID`; campaña mismatch ⇒ `INVALID` | H9/H10 + NK11.4-ter |
| **A63** | **`TestigoStorage` en todo tipo abortable:** BEGIN `TOOL`/`CONTROL_CIERRE` con testigo ⇒ `VALID`; unidad abortable sin testigo ⇒ `INVALID` | H11/H12/H13 + NK1.3-ter/NK1.4/NK8.5 |

**Gates exactos del repo** (idénticos a los de la fase):

```
conda activate rpg
pip install -e .[dev]
pytest
ruff check .          ; ruff format --check .
mypy src/dm_agent
python scripts/check_perfil.py
python scripts/check_linea_base.py     # SIN re-anclar (R0-04)
make check             # si existe el target
```

`filterwarnings=["error"]` (un warning nuevo es rojo); **toda sonda de auditoría va a `/tmp`**, nunca
dentro del árbol; todo banco que escriba `U`, `M`, sesiones o narrativa usa `tmp_path` y **nunca** toca
`./storage`.

---

## Apéndice K-A — Matriz ÚNICA productor → salida durable → `validar_U` → recuperación

Esta matriz es **normativa** y es la **única** tabla de «productor / estado → `validar_U` → acción».
Cada fila: **productor o estado durable** → **forma observada** → **resultado de `validar_U`** →
**clasificación / acción determinista**. Todos los estados emitidos por productores canónicos ⇒
`VÁLIDO`. Toda forma válida ⇒ **una** acción determinista. Ninguna fila con el mismo observable
durable ordena acciones distintas (N10).

**Cobertura mínima exigida y dónde está:** BEGIN de las cinco clases (P1-P5); `NORMAL` en cada fase no
terminal (P6-P9); contenedor puro (P10); efecto de operación (P11-P13); efecto de suboperación
(P14-P16); `APPEND` replayable ausente / físicamente aplicado con `U` obsoleta / cola divergente
(P17, P18, M23); residuo 104 sin cambio / con crecimiento (M18, M19); `EVENT` ninguno / todos /
subconjunto (M12-M14); `CREATE` ausente / exacto / divergente (M7); avance de frontera (P19, M15);
fase `COMPLETA` (P20); `PREPARED` (P21, M20); commit (P22, M24); `TARGET` (M25).

### K-A.1 — Productores legítimos (salida VÁLIDA)

| # | productor | forma durable | `validar_U` |
|---|---|---|---|
| 1 | BEGIN `NORMAL` | `U` `CLASE-A`, predecesora == objetivo, **ambas fronteras presentes y objetivo == fold (== predecesora)**, `fase_ejecucion == PREPARANDO`, `effects_enrolled == 0`, sin claves `commit_event*` | `CLASE_A` |
| 2 | BEGIN `TOOL` | íd. (sin rotación), `fase_ejecucion == PREPARANDO`, `clasificacion_storage` presente (NK8.5) | `CLASE_A` |
| 3 | BEGIN `CONTROL_CIERRE` | íd. (sin rotación), `fase_ejecucion == PRODUCIENDO_CIERRE`, `clasificacion_storage` presente | `CLASE_A` |
| 4 | BEGIN `CONTROL_NUEVA` | `CLASE-A`, predecesora ≠ objetivo, objetivo = id planificado, `sesion_objetivo_frontier == null`, `fase_ejecucion == CREANDO_OBJETIVO` | `CLASE_A` |
| 5 | BEGIN `CONTROL_BOOTSTRAP` | `CLASE-A`, predecesor `null` (sin frontera de predecesor), objetivo = id planificado, frontera objetivo `null`, `prueba_manifest.existia == false`, `clasificacion_storage` presente (NK8.5), `fase_ejecucion == CREANDO_OBJETIVO` | `CLASE_A` |
| 6 | `NORMAL` en `PREPARANDO` (tras inscribir `S.user`) | `fase_ejecucion == PRODUCIENDO`, `effects_enrolled == 1`, `op(S.user)` `INTENT`/`APPLIED` | `CLASE_A` |
| 7 | `NORMAL` en `PRODUCIENDO` (bucle del modelo) | `fase_ejecucion == PRODUCIENDO`, efectos del bucle inscritos, sin `S.assistant` | `CLASE_A` |
| 8 | `NORMAL` en `EN_ESPERA_DE_TOOL` | `fase_ejecucion == EN_ESPERA_DE_TOOL`, el efecto del `ToolCall` pendiente | `CLASE_A` |
| 9 | `NORMAL` tras inscribir `S.assistant` (cierre) | `fase_ejecucion == COMPLETA`, todos los efectos obligatorios inscritos | `CLASE_A` (o `CLASE_B` si ya hay `PREPARE`) |
| 10 | contenedor puro | `Operacion` con `efecto == null`, sin `effect_seq`/clase/estado/prueba/sobre; `effects_enrolled` **no** cambia | `CLASE_A` |
| 11 | operación `EVENT_BACKED` | `Operacion.efecto` con `clase = EVENT_BACKED`, `PruebaEvento`, sobre `REPLAYABLE` con `evento_id`/`after_state_esperado`; `op_id == sobre.identidad`; `effect_seq` asignado | `CLASE_A` |
| 12 | operación `APPEND_BACKED` replayable | `Operacion.efecto` con `PruebaAppend` FORMA A (`bytes_canonicos_hex` coherente) + sobre `REPLAYABLE` con `target_fisico`/`payload_destino`/`after_state_esperado` | `CLASE_A` |
| 13 | operación `CREATE_BACKED` (si legal) | `Operacion.efecto` con `PruebaCreate` + sobre `REPLAYABLE` con `payload_destino` = cabecera; `id_esperado == stem(ruta)` | `CLASE_A` |
| 14 | subop `EVENT_BACKED` | `Suboperacion.efecto` con `PruebaEvento` + sobre `REPLAYABLE`; `subop_id == sobre.identidad` | `CLASE_A` |
| 15 | subop `APPEND_BACKED` replayable (escena) | `Suboperacion.efecto` con `PruebaAppend` FORMA A + `escena_origen`/`escena_destino_normalizada` + sobre `REPLAYABLE` | `CLASE_A` |
| 16 | subop `CREATE_BACKED` | `Suboperacion.efecto` con `PruebaCreate` + sobre `REPLAYABLE` de su clase; `id_esperado == U.sesion_objetivo_id == stem(ruta)` | `CLASE_A` |
| 17 | **residuo R1-05-104** | `Suboperacion.efecto` (o `Operacion.efecto`) con `clase == APPEND_BACKED`, `modo_replay == RESIDUO_NO_REPLAYABLE_R1_05_104`, binding completo, `PruebaAppendResiduo104`, payload nulo, **prueba↔sobre con `target_fisico == artefacto`**, y las seis magnitudes de NK1.6 **no** sellables | `CLASE_A` (**VÁLIDO**, no `INVALID`) |
| 18 | post-`CREATE_BACKED` `APPLIED` + frontera objetivo (una escritura) | efecto `APPLIED` + `sesion_objetivo_frontier` atada al objetivo con su `byte_offset` | `CLASE_A`/`CLASE_B` |
| 19 | post-`APPEND_BACKED` `APPLIED` + frontera objetivo avanzada (una escritura) | efecto `APPLIED` + `sesion_objetivo_frontier.byte_offset` = frontera física actual del stream objetivo | `CLASE_A`/`CLASE_B` |
| 20 | recuperación stale → `APPLIED` (con frontera) | efecto `APPLIED` persistido **JUNTO** con la frontera avanzada del fold (S/N/E) en UNA escritura atómica (NK7.3 `PUBLICAR_EFECTO_APLICADO`) | `CLASE_A`/`CLASE_B` |
| 21 | productor de cierre de la clase | `fase_ejecucion := COMPLETA` junto con el último efecto obligatorio (misma escritura) | `CLASE_A` (o `CLASE_B` si ya hay `PREPARE`) |
| 22 | `PREPARE` | `CLASE-B`: las tres claves `commit_event*` presentes, `commit_event` canónico (id UUID5, tipo de NK1.10, `tool == turno.confirmar`), `commit_event_orden == len(subops) - 1` (o `0`), `fase_ejecucion == COMPLETA`, todos los efectos `APPLIED`, frontera == fold | `CLASE_B` |
| 23 | commit físico ejecutado (`turno.confirmar` interno) | `M == TARGET` (todos los campos), el commit event empieza EXACTAMENTE en `M.eventos_byte_offset`, `E[commit_event.id] == U.commit_event` y (en ese instante, sin U posterior) `tail(E) == commit_event.id` (`verificar_commit_event_confirmado(M, E)`) | `CLASE_B` |
| C1 | **corrupción:** `replay_envelope == null` | efecto sin sobre | `INVALID` |
| C2 | **corrupción:** sobre `REPLAYABLE` incompleto para su clase | p. ej. `APPEND_BACKED` sin `bytes_canonicos_hex` | `INVALID` |
| C3 | **corrupción:** `commit_event` presente y `commit_event_orden` ausente | forma B incompleta | `INVALID` |
| C4 | **corrupción:** `clase` ≠ tipo de prueba | `EVENT_BACKED` + `PruebaAppend` | `INVALID` |
| C5 | **corrupción:** `estado == "APPEND"` | literal legado | `INVALID` |
| C6 | **corrupción:** `op_id != sobre.identidad` | binding roto | `INVALID` |
| C7 | **corrupción:** `PREPARED` con un efecto `INTENT` | forma serializada imposible | `INVALID` |
| C8 | **corrupción:** `replay_envelope` duplicado padre/hijo | dos dueños | `INVALID` |
| C9 | **corrupción:** prueba en A y sobre en B (`APPEND_BACKED.prueba.artefacto != replay_envelope.target_fisico`) | binding prueba↔sobre roto (NK1.5-ter) | `INVALID` (nunca se adjudica: no existe «probar A, replayar B») |
| C10 | **corrupción:** `CREATE_BACKED.prueba.ruta != replay_envelope.target_fisico` | íd. | `INVALID` |
| C11 | **corrupción:** `EVENT_BACKED` con `replay_envelope.evento_id != prueba.eventos[0].id`, o con `eventos == []` o `id`s repetidos | prueba multi-evento incoherente (NK1.5-bis) | `INVALID` |
| C12 | **corrupción:** `fronteras_iniciales` como lista de `SessionFrontier`, con una cuarta clave o con `sesion_predecesora` desnuda | forma de `FronterasIniciales` rota (R1-05-K1.3-bis) | `INVALID` |
| C13 | **corrupción:** `sesion_objetivo_frontier.byte_offset == F` cuando un `APPEND_BACKED` `APPLIED` del objetivo exige `F+n` | frontera obsoleta (NK7.4) | `INVALID` |
| C14 | **corrupción:** `CLASE-B` con `fase_ejecucion != COMPLETA`, o `fase_ejecucion == COMPLETA` con la forma de la clase todavía pendiente de un efecto obligatorio (NK3-ter) | progreso incoherente (NK12.2 e-bis/e-ter) | `INVALID` |
| C15 | **corrupción:** `fase_ejecucion` ausente o fuera del enum, o fase ilegal para el tipo | campo obligatorio ausente / fase ilegal (NK12.2 a, NK12.5) | `INVALID` |
| C16 | **corrupción:** campo booleano de completitud (`ejecucion_completa` o sinónimo) presente en el payload | dos verdades del mismo hecho (NK1.3-quater) | `INVALID` |
| C17 | **corrupción:** `effect_seq` duplicado, con hueco, negativo, o `effects_enrolled` desincronizado | orden total roto (NK1.5-bis-2) | `INVALID` |
| C18 | **corrupción:** `commit_event.id` que no es UUID5 derivado, `tipo` fuera de NK1.10, `tool != "turno.confirmar"` o `datos` que no contiene el `TARGET` canónico | carga canónica del commit (NK12.2 g-bis) | `INVALID` |
| C19 | **corrupción:** `CREATE_BACKED` con `id_esperado != U.sesion_objetivo_id` o `!= stem(prueba.ruta)` | binding CREATE (NK1.5-ter B4) | `INVALID` |
| C20 | **corrupción:** sesión de OTRA campaña (`campaña_de_apertura() != U.campaña_id`) | binding de campaña por relación durable (NK1.5-ter regla 2) | `INVALID` / `RECHAZO_IDENTIDAD` |
| C21 | **corrupción:** `APPEND_BACKED` con las seis magnitudes de NK1.6 sellables declarado `RESIDUO…`, o `EVENT_BACKED`/`CREATE_BACKED` con `RESIDUO…` | residuo mal declarado (NK1.6/NK1.11) | `INVALID` |

### K-A.2 — Matriz de estado → `validar_U` → clasificación / recuperación (filas exigidas)

Cada fila es **una sola** acción para un disco dado. «Re-adjudicar» siempre es el **paso 1** de
`RECOVER_EFFECT` (NK6.1), sobre un storage ya validado **estructuralmente** (NK8.3 paso 0.b,
NK11.4-bis).

| # | observable durable | `validar_U` | clasificación | acción determinista |
|---|---|---|---|---|
| M1 | BEGIN de cualquiera de las 5 clases (`fase_ejecucion != COMPLETA`, efecto obligatorio aún no inscrito) | `CLASE_A` | — | EXECUTE continúa desde la fase; **no** hay `PREPARE` (NK6.4) |
| M2 | unidad **INCOMPLETA** (`fase_ejecucion != COMPLETA`), efectos inscritos adjudicados | `CLASE_A` **obligatoriamente** (un `CLASE-B` con fase no terminal es `INVALID`, e-bis/C14: ningún productor canónico lo emite) | `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE` por efecto | NK8.3bis: re-adjudicar; derivar el trabajo siguiente de la fase y **continuar/reconciliar**; **NUNCA** `TARGET`/`M`/`unlink` mientras la fase no sea terminal; si no puede completarse ⇒ aborto limpio (NK13) o `RECOVERY_REQUIRED`. **NO** es `INVALID` (N25) |
| M3 | unidad **COMPLETA** (`fase_ejecucion == COMPLETA`) y todos los efectos `APPLIED` | `CLASE_A` (si el commit aún no se preparó) | `APPLIED` | `PREPARE` legal (NK6.4) |
| M4 | contenedora pura (`Operacion.efecto == null`, sin prueba/estado/clase/`effect_seq`) | `CLASE_A` | — | válida; **no** aporta contexto ni prueba; sus hijas se juzgan por su propio `efecto` |
| M5 | operación `EVENT_BACKED` (sobre `REPLAYABLE`, `evento_id == eventos[0].id`) | `CLASE_A` | `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE` (NK1.5-bis) | `APPLIED` ⇒ no replay; `NOT_APPLIED` ⇒ re-adjudicar + replay del lote; `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED` |
| M6 | operación `APPEND_BACKED` replayable (FORMA A) | `CLASE_A` | según NK5.1 FORMA A | `APPLIED` ⇒ no replay; `NOT_APPLIED` ⇒ re-adjudicar + replay exacto; `CORRUPTION` ⇒ `RECOVERY_REQUIRED` |
| M7 | operación `CREATE_BACKED` (si legal) — **ausente / exacto / divergente** | `CLASE_A` | según NK5.1 CREATE | ausente ⇒ `NOT_APPLIED` ⇒ crear con id/ruta/bytes persistidos; exacto ⇒ `APPLIED`; parcial/divergente/colisión ⇒ `UNDECIDABLE`/`INTEGRITY_ERROR` ⇒ `RECOVERY_REQUIRED` |
| M8 | subop `EVENT_BACKED` | `CLASE_A` | íd. M5 | íd. M5 (el dueño es la subop) |
| M9 | subop `APPEND_BACKED` replayable (escena) | `CLASE_A` | íd. M6 | íd. M6; aporta su ventana + `escena_destino_normalizada` al contexto (NK7.2) |
| M10 | subop `APPEND_BACKED` **residuo 104** | `CLASE_A` (válida) | NK5.1 FORMA B: `NOT_APPLIED` / `UNDECIDABLE` | `NOT_APPLIED` + predicado completo ⇒ aborto limpio; si no, `RECOVERY_REQUIRED`; `UNDECIDABLE` (creció/truncó) ⇒ `RECOVERY_REQUIRED`, **cero** escrituras |
| M11 | subop `CREATE_BACKED` | `CLASE_A` | íd. M7 | íd. M7 |
| M12 | `EVENT_BACKED` multi-evento, **todos ausentes** y `E` estructuralmente válido | `CLASE_A` | `NOT_APPLIED` | re-adjudicar + replay del lote exacto + re-adjudicar (NK6.1/NK1.5-bis) |
| M13 | `EVENT_BACKED` multi-evento, **todos presentes** e iguales | `CLASE_A` | `APPLIED` | persistir `APPLIED`; **cero** replay |
| M14 | `EVENT_BACKED` multi-evento, **subconjunto propio** | `CLASE_A` | `UNDECIDABLE` (sin replay parcial en R1-05, NK1.5-bis regla 5) | `RECOVERY_REQUIRED`, cero escrituras |
| M15 | post-`APPEND_BACKED` `APPLIED` con frontera objetivo avanzada **en la misma escritura** | `CLASE_A`/`CLASE_B` | `APPLIED` | válido; la frontera == fold (N20) |
| M16 | post-`CREATE_BACKED` `APPLIED` con frontera objetivo materializada | `CLASE_A`/`CLASE_B` | `APPLIED` | válido; `TARGET.sesion_bytes_confirmados` = esa frontera |
| M17 | `estado` durable `NOT_APPLIED` pero la prueba **demuestra el efecto** | `CLASE_A`/`CLASE_B` | `APPLIED` (la prueba manda, el estado es caché) | `PUBLICAR_EFECTO_APLICADO` (NK7.3): persistir `APPLIED` **JUNTO** con la frontera avanzada del fold (S/N/E) en la MISMA escritura atómica; **cero** replay (NK6.2). **Nunca** un `APPLIED` aislado con frontera stale (C-8) |
| M18 | residuo 104 con `size == offset_inicial` | `CLASE_A` | `NOT_APPLIED` | aborto limpio (si el predicado completo) o `RECOVERY_REQUIRED`; **nunca** replay |
| M19 | residuo 104 con `size > offset_inicial` (o `<`, o medida no resoluble) | `CLASE_A` | `UNDECIDABLE` | `RECOVERY_REQUIRED`, cero escrituras; **nunca** aborto limpio (NK5.1, NK13) |
| M20 | `PREPARED` (`CLASE-B`, `fase_ejecucion == COMPLETA`, todos `APPLIED`) | `CLASE_B` | — | PREDECESSOR ⇒ 1 despacho; TARGET ⇒ verificar + `unlink`; INVALID ⇒ `RECOVERY_REQUIRED` (NK9.4) |
| M21 | `U` con binding prueba↔sobre roto (prueba A / sobre B) | `INVALID` | — | `RECOVERY_REQUIRED`, cero escrituras; **ninguna** adjudicación ni replay |
| M22 | storage con record roto/truncado en `E` (o `S`/`N` estructuralmente roto) | (no se llega: gate 0.b) | — | FAIL CLOSED: `RECOVERY_REQUIRED`, cero replay/append/unlink/escritura de R1-05 |
| M23 | EOF físico `P > F` con cola **no atribuible** a una secuencia inicial de efectos `INTENT` de `U` | `CLASE_A`/`CLASE_B` según forma | `UNDECIDABLE` | `RECOVERY_REQUIRED`, cero escrituras; **no** se escribe encima de la cola (NK11.4-bis) |
| M24 | `M == TARGET` exacto y `E[commit_event.id] == U.commit_event` | `CLASE_B` | — | **TARGET**: cero re-despacho, verificar + `unlink U` + `fsync(dir)` (NK9.7) |
| M25 | `commit_event.id ∈ E` con `U` ausente | (n/a: no hay `U`) | unidad cerrada | **nada** (idempotente, NK9.7) |
| M26 | `commit_event.id ∉ E` con `U` presente y `M == predecesor` | `CLASE_B` | — | **PREDECESSOR**: **1** despacho con el evento persistido (nunca reconstruido) |
| M27 | `U` con `fase_ejecucion` ilegal para su `tipo_unidad` | `INVALID` | — | `RECOVERY_REQUIRED`, cero escrituras (NK3-ter/NK12.5) |
| M28 | `U` con `effect_seq` duplicado/hueco o `effects_enrolled` desincronizado | `INVALID` | — | `RECOVERY_REQUIRED`, cero escrituras (NK1.5-bis-2) |
| M29 | `U` con `commit_event` no canónico (id no UUID5, tipo/tool/datos divergentes) | `INVALID` | — | `RECOVERY_REQUIRED`, cero escrituras; **cero** despacho (NK12.2 g-bis) |
| M30 | `bitacora.md` ausente o divergente de `regenerar_bitacora` (tras completar la recuperación) | `CLASE_A`/`CLASE_B` | — | regenerar la proyección (tmp + fsync + replace + fsync dir) **antes** de aceptar petición nueva (NK8.4bis punto 4-bis) |
| M31 | bootstrap con otras campañas/sesiones de otra campaña presentes | `CLASE_A` (bootstrap) | — | `P6′` por campaña objetivo ⇒ bootstrap **legal** si el alcance de la campaña objetivo es fresco (NK11.3/NK12.3) |

### K-A.3 — Matriz de consolidación G (K1-K20: durable state → realidad física → clasificación → next action)

Esta matriz es la **vista consolidada** de la corrección G. **No** añade una segunda autoridad: cada
fila **cita** la cláusula que la define (`atribuir_tail`, NK11.4-ter, NK7.4, NK6.1, NK8.5, NK1.7-bis,
NK1.11-bis). Cada fila ordena **UNA** acción.

| # | durable state | realidad física | clasificación | next action (única) |
|---|---|---|---|---|
| **K1** | frontera confirmada `F` con `prefix_sha256` | bytes `[0:F]` con **el mismo byte_offset y el mismo sha256** | `CONFIRMADO` | usar `[0:F]` como contexto confirmado; adjudicar la cola por `atribuir_tail` (NK1.3, NK7.2) |
| **K2** | frontera confirmada `F` con `prefix_sha256` | bytes `[0:F]` con **igual longitud, distinto sha256** (sustitución) | `FAIL CLOSED` | `RECOVERY_REQUIRED`, cero escrituras (NK1.3 regla 1) |
| **K3** | efecto `APPEND_BACKED INTENT`, `offset_inicial = F` | `size == offset_inicial` (sin crecimiento) | `NOT_APPLIED` | replay exacto del sobre (si replayable) + re-adjudicar (NK6.1) |
| **K4** | efecto `APPEND_BACKED INTENT`, `F` confirmada | bytes == `bytes_canonicos_hex` exactos | `APPLIED` | persistir `APPLIED` + avanzar frontera en la misma escritura (NK7.3); sin replay |
| **K5** | efecto `APPEND_BACKED INTENT` + efecto POSTERIOR de la MISMA `U` | EOF = bytes del effect + bytes canónicos del effect posterior, en `effect_seq` | ambos `APPLIED` | `atribuir_tail`: aplicar los dos, persistir `APPLIED` en orden `effect_seq` (NK11.4-bis B) |
| **K6** | efecto `APPEND_BACKED INTENT` | ventana esperada + bytes EXTRA **no explicados** por effects posteriores | `UNDECIDABLE` | `RECOVERY_REQUIRED`, cero escrituras; **nunca** `APPLIED` (NK11.4-bis B regla 2/4) |
| **K7** | `CREATE_BACKED INTENT`, target planificado, `target_frontier = None` | ruta target **AUSENTE** | `NOT_APPLIED` | replay de la creación con id/ruta/bytes persistidos (NK11.4-ter / NK5.1) |
| **K8** | `CREATE_BACKED INTENT`, target planificado | ruta presente con bytes == `cabecera_bytes_hex` y `sha256 == contenido_sha256` | `APPLIED` | marcar `APPLIED` + `frontier inicial = ConfirmedPrefix` del CREATE (NK11.4-ter) |
| **K9** | `CREATE_BACKED INTENT`, `U.campaña_id = A` | cabecera decodificada con `campaña_id = B ≠ A` | `INVALID` (antes del replay) | `RECOVERY_REQUIRED`, cero escrituras, cero creación (NK11.4-ter CAMPAIGN BINDING) |
| **K10** | `CREATE_BACKED INTENT` | ruta presente, parcial/divergente/colisión | `UNDECIDABLE` / integrity failure | `RECOVERY_REQUIRED`, cero escrituras; **nunca** recrear encima (NK5.1/NK11.4-ter) |
| **K11** | `CLASE-A` + fase legal **no terminal** (schema/bindings coherentes) | estructura física válida | `VALID` RECOVERABLE | re-adjudicar; derivar el trabajo siguiente de la fase; **continuar** (NK8.3bis, NK12.5, N25) |
| **K12** | bootstrap de campaña B, con sesión válida `HISTORIA` de campaña A | `P1-P8` con `P6′` por campaña objetivo | clase **A** (bootstrap legal) | `BOOTSTRAP_REQUERIDO` ⇒ `CONTROL_BOOTSTRAP` (NK11.3/NK12.3 P6′) |
| **K13** | `TOOL`/`NORMAL` mutante, `ToolInvocationPlan` sellado en `U`, **sin** efecto de dominio aún | fase `TOOL_PLAN`/`PRODUCIENDO`, ningún efecto físico | plan durable | ejecutar los effects de dominio por `effect_seq` (NK4.7-bis) |
| **K14** | `TOOL`/`NORMAL` mutante, domain effect `APPLIED`, `S.tool_result` aún `INTENT` | dominio aplicado, resultado no persistido | dominio `APPLIED`, result pendiente | **continuar desde el `ToolInvocationPlan`** y persistir el `S.tool_result` **pre-sellado**; **NO** re-ejecutar la herramienta (NK4.7-bis) |
| **K15** | `TOOL` mutante, **todos** los effects `APPLIED` | efecto + `S.tool_result` persistidos | `COMPLETA` | cierre de ejecución + `PREPARE`/COMMIT (NK3-ter/NK6.4) |
| **K16** | `TOOL`/`CONTROL_CIERRE` `CLASE-A`, todos `NOT_APPLIED` no replayables, testigo | inventario == testigo **EXACTO** (bytes + sha256) | clean-abort elegible | `unlink U` + `fsync(dir)`; sin COMMIT (NK13(4.a), NK8.5) |
| **K17** | `TOOL`/`CONTROL_CIERRE` `CLASE-A`, testigo | artifact con **igual longitud, distinto sha256** | `ROTO` (no limpio) | `RECOVERY_REQUIRED`, cero escrituras; **no** clean-abort (NK8.5 regla 6, NK13(4.a)) |
| **K18** | efecto `APPEND_BACKED` con `modo_replay = RESIDUO…` de un writer ∈ `RESIDUE104_ALLOWED_WRITERS` | caso del residuo (NK5.1 FORMA B) | residuo declarado | `NOT_APPLIED` + predicado completo ⇒ aborto limpio; si no, `RECOVERY_REQUIRED`; **nunca** replay (NK6.1 2c, NK13) |
| **K19** | efecto `APPEND_BACKED` **no** replayable de un writer **∉** allowlist | bytes no sellables | **error de configuración/spec** | **NO dispatch** hasta enmendar el kernel; `RESIDUE104_ALLOWED_WRITERS = ∅` hoy (NK1.11-bis) |
| **K20** | `PREPARED` (`CLASE-B`, fase `COMPLETA`, todos `APPLIED`) | `M == PREDECESSOR` / `M == TARGET` / otra | `PREDECESSOR` / `TARGET` / `INVALID` | 1 despacho / verificar+`unlink` / `RECOVERY_REQUIRED` (NK9.4) |

**Cada fila: UNA action.** Ningún mismo observable durable ordena dos acciones (N10).

### K-A.4 — Matriz de consolidación H (H1-H15: cierre C-1..C-8 + M-1)

| # | durable state | realidad física | clasificación | next action (única) |
|---|---|---|---|---|
| **H1** | `M` con `eventos_byte_offset`/`eventos_prefix_sha256` confirmados (**prefijo pre-commit**) | `E` con **igual longitud, bytes del prefijo pre-commit sustituidos** | `FAIL CLOSED` | `RECOVERY_REQUIRED`, cero escrituras (NK1.3 regla 1-bis, C-1) |
| **H14** | `M` con `eventos_byte_offset`=`O` y commit event canónico confirmado; **tras `unlink U`** | commit event sustituido por otro de **igual longitud** (mismo `id`, `datos` alterado) | `FAIL CLOSED` | `RECOVERY_REQUIRED`, cero escrituras: `verificar_commit_event_confirmado(M, E)` exige `C.datos == M` y `C.id == M.evento_confirmado_id` (sin `U`, sin huella autorreferencial; NK1.3 r.1-bis) |
| **H15** | `M == TARGET`, `commit_event.id ∉ E`, `E` termina en `O` (guardado estado-antes-de-evento de R0-03) | evento de commit aún no apendado | `COMMIT_PENDIENTE` | R0-03 apenda el **mismo** `commit_event` persistido en `U` (cero reconstrucción); reclasificar ⇒ `TARGET` (NK9.2/NK9.4) |
| **H2** | `TARGET` con `sesion_bytes_confirmados = F+n` y `sesion_prefix_sha256` heredado `h0` | — | `INVALID` (por construcción) | `RECOVERY_REQUIRED`, cero escrituras: **no** se sella un `M` que viole su validador (NK9.5 coherencia, C-2) |
| **H3** | `U` APPEND `INTENT`, frontera `F`; bytes físicos exactos hasta `F+n`; crash antes de actualizar `U` | exact effect presente | `APPLIED` + frontera nueva | `PUBLICAR_EFECTO_APLICADO`: `APPLIED` **y** `F+n`/`h1` en UNA escritura atómica (NK7.3, C-8) |
| **H4** | exact `A` + bytes extra no atribuibles | `size > offset_final(A)` | `UNDECIDABLE` | `atribuir_tail` (NK11.4-bis B); `RECOVERY_REQUIRED`, cero escrituras (C-3) |
| **H5** | `NORMAL` con **una** tool call mutante: `tool_batches[0]`+`tool_plans` válidos | plan publicado, dominio pendiente | `VALID` | ejecutar el plan por `effect_seq`; persistir `S.tool_result` pre-sellado (NK4.7-bis, C-4) |
| **H6** | `NORMAL` con **dos** tool calls en UNA respuesta: `LLMToolBatch[T0,T1]`; T0 completo; crash antes del plan de T1 | T1 aún sin plan | `VALID` | reanudar T1 desde el batch durable (T1 conocido), sellar su plan, **sin** llamar al LLM (NK4.7-bis, C-5) |
| **H17** | `NORMAL` multi-round (F-08): batch #1 completo; crash antes de la respuesta LLM #2 | `tool_batches=[B1]`, fase `PRODUCIENDO`, sin batch #2 | `VALID` | ceñirse a B1 (ya completo): **no** se fabrica B2; el avance exige una **nueva inferencia** LLM (no es recovery del batch anterior); la unidad sigue `CLASE-A` no terminal. La fase es `PRODUCIENDO` (bucle del modelo, K-A.1 fila 7), **no** `EN_ESPERA_DE_TOOL`: no hay `ToolCall` pendiente (NK3-ter) |
| **H7** | T1 domain effect `APPLIED`; crash antes de `S.tool_result` | resultado no persistido | `APPLIED`, result pendiente | persistir el `S.tool_result` **desde el plan de T1**; **cero** rerun (NK4.7-bis, C-5/C-8) |
| **H8** | tool real con `modifica=[]` pero **efecto real sobre `N`** | escritura directa a `N` | **mutante** (por efectos reales) | sellar `ToolInvocationPlan`; inscribir el efecto como `EfectoPersistido` (NK4.7-quater, C-6) |
| **H9** | `CREATE_BACKED INTENT`, header **sin `sesion_id`**, path/id/campaña correctos | target ausente | `NOT_APPLIED` (ausencia esperada) | replay de la creación; `id` ligado por `stem(ruta)`/`id_esperado`, no por el header (NK11.4-ter, C-7) |
| **H10** | `CREATE_BACKED INTENT`, `decoded_header.campaña_id != U.campaña_id` | — | `INVALID` (antes del replay) | `RECOVERY_REQUIRED`, cero escrituras (NK11.4-ter, G-7/C-7) |
| **H11** | BEGIN `TOOL` con `clasificacion_storage` presente | testigo capturado | `VALID` | `CLASE_A` (NK1.3-ter/NK1.4, M-1) |
| **H12** | BEGIN `CONTROL_CIERRE` con `clasificacion_storage` presente | testigo capturado | `VALID` | `CLASE_A` (NK1.3-ter/NK1.4, M-1) |
| **H13** | unidad **abortable** (`TOOL`/`CONTROL_CIERRE`) **sin** `TestigoStorage` | — | `INVALID` | `RECOVERY_REQUIRED`: el aborto limpio exige testigo (NK1.4/NK8.5/NK13, M-1) |

**Cada fila: UNA action.** Todos deterministas.
