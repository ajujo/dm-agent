# PLAN DE IMPLEMENTACIÓN R1-06 — Recuperación tras cierre abrupto y migración del storage legacy

> **Documento de PLAN.** Decide **dónde**, en **qué orden**, con qué **factoring**, **tests** y
> **commits**. **No** decide semántica durable de gameplay: esa ya está cerrada por el kernel R1-05
> (`doc/specs/2026-09-22-r1-05-kernel-normativo.md`, APPROVED/CANONICAL), que este PLAN **no** toca.
>
> **Estado: APPROVED / FROZEN.** Tercera PLAN review: **0 Critical / 0 Moderate**. No modifica
> ninguna otra autoridad. Base de revisión `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823`; base de
> implementación: commit de freeze R1-06 (ver `.scratch/r1-06-recon/PLAN-FREEZE-R1-06.md`).
>
> **Semántica nueva de gameplay inventada por este PLAN: 0.** R1-06 añade **migración administrativa**
> (registro de campañas legacy y transformación de artefactos históricos), **separada** del protocolo
> `U` de R1-05. Si una wave necesitara redefinir `U`/C2-LITE/effect ownership/ancla, el PLAN se detiene
> y lo reporta como conflicto arquitectónico.
>
> **Adjudicación:** `.scratch/r1-06-recon/ADJUDICACION-R1-06.md` (D1-D7 + correcciones tras review
> Sol). **Review Sol:** `.scratch/r1-06-recon/VERIFICACION-SOL-R1-06-PLAN.md` (histórico, ROJO).
> **Corrección:** `.scratch/r1-06-recon/CORRECCION-PLAN-SOL-R1-06.md` (C-1…M-7 CLOSED).
>
> **Correcciones de la segunda ronda (cierre de C-1, M-1…M-7):** §5.4 (adopción administrativa sin
> eventos), §5.5 (adjudicación física por artefacto), §5.6 (mixed-schema/L9), §6 (contrato de backup
> no autoreferente + restore + ENOSPC), §7 W0-W7 (entry point productivo, reconciliación clase B por
> evidencia, selector, 001 como transform de referencia), §13 (OQ cerradas).
>
> **Correcciones de la tercera ronda (cierre de R-1/R-2):** §5.4 (un único writer físico de
> `meta.json`; `adopcion_legacy` = caller administrativo que delega en `escribir_meta_por_texto`),
> §5.7 (matriz de evidencia por campo de `EstadoPartida`, publicación all-or-nothing), §5.6
> (contrato mínimo fase × artefacto), §6 (exclusión S1/TOCTOU), §7 W2/W3/W4 (sub-cierre interno,
> evidencia, terminología).

---

## 1. Objetivo

Llevar el storage legacy real (4 campañas sin registro ni `M`) a un estado **current** sin pérdida y
con **fail-closed** donde no haya prueba, y hacer que un cierre abrupto real del producto se recupere
de forma determinista, **consumiendo** las primitivas ya entregadas por R1-05.

Resultado esperado (DoD R1.6, `docs/PLAN_FASES.md:191-193`): crear/elegir campaña y aventura,
interrumpir tras cualquier turno, continuar exactamente desde el checkpoint; **las campañas previas
migran sin pérdida**. "Migrar" = **adquirir metadata current (registro) y, cuando la evidencia lo
permita, un `M` reconciliado**; nunca fabricar historia (ver §5.4, §5.6).

---

## 2. Autoridad y alcance

- `docs/PLAN_FASES.md:188-193` (R1.6), `docs/BACKLOG.md:221`, `docs/BACKLOG.md:192`.
- Frontera R1-05/R1-06: spec `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md:286-302`
  (§4.2); kernel `:47-58` (R1-05-K0.3), `:2559-2562` (R1-05-39), `:4619-4675` (NK14.1),
  `:4308-4433` (§16.5), `:4767-4773` (§19.7), `:3764-3766` (R1-05-144).
- `AGENTS.md` §4, §8, §10, §13, §15, §16, §17, §20.
- R1-05 **FROZEN**: `TurnoPendiente`, C2-LITE, effect ownership, `ConfirmedEventAnchor`, W13, W14.
- **No** entra: R2 (capítulos, `version_schema=3`), R9 (UX en caliente), concurrencia multi-proceso
  (modelo de fallo **S1**, `src/dm_agent/estado/transicion.py:31-33`).

---

## 3. Estado actual (baseline)

| gate | valor en `fc3b16b` |
|---|---|
| suite | **3350 passed** |
| lint/format/mypy | verde (`ruff`, `mypy` 90 ficheros) |
| `check_linea_base` / `check_perfil` | verde |
| storage real | 4 campañas legacy sin `meta.json`; **0** `M`; **0** selector |
| fallbacks activos | FB-1 `Sesion.ultima`, FB-2 `campaña_activa`, FB-3 sesión sin cabecera, FB-4 fronteras `null`, FB-7 bootstrap A |

---

## 4. Principios de seguridad (load-bearing)

1. **Migration ≠ gameplay `U`.** El journal de migración (`storage/campañas/<c>/migracion/`) es
   administrativo y **no** reutiliza `TurnoPendiente`, `effect_seq`, proofs ni `ConfirmedEventAnchor`.
   R1-05 sigue siendo el único dueño del recovery de `U`.
2. **Backup before mutation.** Ninguna mutación de storage legacy ocurre sin backup **verificado**
   (contrato §6). W0/W1 no mutan.
3. **Orden frente a `U` pendiente (D6).** `reparar_transiciones (R0-03)` → `admitir_unidad`; si hay `U`
   presente, **recovery R1-05 primero**. **No se migra por debajo de una `U` pendiente**; si el recovery
   de `U` no converge ⇒ fail-closed, sin migración.
4. **No heuristic history.** `mtime`, orden de directorio, «más reciente», `Sesion.ultima`, texto
   narrativo y nombre de sesión **no** fabrican autoridad. Sólo diagnóstico, nunca proof.
5. **Campaign isolation.** Detección, backup, journal, transforms y publicación son **per-campaign**.
   Sin estado global mutable. El selector es el único artefacto global y tiene dueño único (§5.3).
6. **Fail-closed.** Clasificación ambigua o transform `UNDECIDABLE` ⇒ no se muta.
7. **Registro administrativo ≠ creación histórica.** Una campaña existente adquiere metadata current
   **sin fingir que fue creada ahora ni apendar hechos de juego** (§5.4). `eventos.jsonl` permanece
   inmutable y no recibe un `campaña_creada` administrativo.
8. **El journal no es proof del disco.** La reanudación **inspecciona el artefacto físico** y lo
   adjudica contra el journal (§5.5); nunca avanza el journal por confianza.

---

## 5. Modelo de migración

### 5.1 Journal per-campaign

Ruta: `storage/campañas/<c>/migracion/journal.json` (+ `manifest.json`/`manifest.sha256` del backup en
`storage/_backups/<c>/<migracion_id>/`). Modelo Pydantic `JournalMigracion` (versión 1):

| campo | tipo | significado |
|---|---|---|
| `version_journal` | int (=1) | gate de formato del journal |
| `migracion_id` | str (uuid4 hex) | identidad de **esta** migración |
| `campaign_id` | str | aislamiento por campaña |
| `clase_origen` | str | clase detectada (L3/L4/L5/…) |
| `fase` | enum | ver §5.2 |
| `backup_dir` | str (rel) | ruta del backup |
| `backup_manifest_sha256` | str \| None | huella del **companion** `manifest.sha256` verificado |
| `backup_verificado` | bool | backup re-verificado |
| `artefactos` | dict[str, enum §5.5] | adjudicación física por artefacto |
| `publicado` | bool | `current` publicado |
| `creado_en` | str | **informativo**, nunca autoridad |
| `motivo_fallo` | str \| None | para `FALLIDO_UNDECIDABLE` |

### 5.2 Fases y transiciones

```
AUSENTE ──(W1 detecta migrable)──▶ DETECTADO
DETECTADO ──(crear backup)──▶ BACKUP_PENDIENTE
BACKUP_PENDIENTE ──(copias + manifest COMPLETE + companion)──▶ BACKUP_VERIFICADO
BACKUP_VERIFICADO ──(inicia adopción/registro)──▶ ADOPTANDO
ADOPTANDO ──(meta.json current verificado físicamente)──▶ ADOPTADO
ADOPTADO ──(transform(s) de M si procede)──▶ RECONCILIANDO
RECONCILIANDO ──(todas las transforms `aplicado` físicamente)──▶ APLICADO
APLICADO ──(publicación atómica de current)──▶ PUBLICADO
PUBLICADO ──(marca DONE)──▶ DONE
cualquiera ──(ambigüedad)──▶ FALLIDO_UNDECIDABLE   (terminal, requiere humano)
```

Preguntas del encargo, respondidas por el modelo:

- **¿No empezó?** No existe `journal.json` y no hay `current` (`meta.json`) ⇒ `AUSENTE`.
- **¿Backup terminó?** `estado >= BACKUP_VERIFICADO` **y** el manifest se **re-verifica** en cada
  retry contra los bytes copiados y su `manifest.sha256` companion (no se confía en el flag).
- **¿Mutación empezó?** `artefactos` tiene alguna entrada `PHYSICALLY_PRESENT_VALID`, o `fase >=
  ADOPTANDO`.
- **¿Qué transform ocurrió?** Se decide por **inspección física** del artefacto (§5.5), no por el
  journal. El journal sólo declara la **intención**.
- **¿Retry o nueva migración?** Mismo `campaign_id` + `migracion_id` ⇒ retry. `journal` ausente o
  `DONE` ⇒ nueva migración (con `migracion_id` nuevo). Si `current` ya es válido y no hay journal ⇒
  no-op.
- **¿Publicación current terminó?** `publicado == true` **y** `current` valida (re-chequeo). Si el
  proceso murió tras escribir `current` y antes de marcar `publicado`, el retry detecta `current`
  válido y marca `publicado`.
- **¿Doble migración?** `migracion_id` + journal no-`DONE` bloquea una segunda; `current` válido
  bloquea la migración. La publicación usa `tmp + fsync + os.replace + fsync_dir` (§6).
- **¿`current` parcialmente publicado?** Ver §5.6: **es alcanzable** y se detecta por adjudicación
  física; el journal distingue `APLICADO` (aún no publicado) de `PUBLICADO`.

### 5.3 State machine del selector (global, dueño único)

El selector `storage/seleccion_campana.json` es **global** y su dueño es
`src/dm_agent/estado/seleccion.py` (`cargar_seleccion_de_campaña` /
`guardar_seleccion_de_campaña`). Estados:

| estado | definición | acción |
|---|---|---|
| **S0 ausente** | no existe el fichero | `resolver_campaña` decide por precedencia (incl. legacy) |
| **S1 current válido** | esquema v1 + `campaña_id` válido y registrado | **autoridad del startup normal** |
| **S2 corrupto** | JSON/esquema/versión inválida | fail-closed; **no se adivina**; requiere reparación administrativa explícita |
| **S3 apunta a inexistente** | `campaña_id` válido pero sin directorio/registro | fail-closed accionable |
| **S4 contradice `--campaña` legacy** | explícita distinta del selector | la **explícita** identifica el objetivo de la operación; el selector **no** se reescribe salvo selección explícita |
| **S5 current válido + `campaña_activa` legacy distinta** | ambas existen | gana **S1**; `campaña_activa` nunca sobreescribe selector current |

**Reglas de publicación (load-bearing):**

1. `--campaña X` **explícito** identifica la campaña objetivo de esa operación administrativa.
2. Una operación de migración/registro **no reescribe** el selector current por defecto. Sólo publica
   si la operación incluye explícitamente seleccionar (`--seleccionar`), o si no existe selector (S0).
3. `campaña_activa` legacy **nunca** puede sobreescribir un selector S1 válido (D3).
4. S2/S3 ⇒ fail-closed; la reparación es una operación administrativa explícita (no automática).
5. Publicación **atómica** (`tmp + fsync + replace`), **idempotente** (mismos bytes si ya S1 con el
   mismo id), escrita **sólo** por `guardar_seleccion_de_campaña`.
6. El selector es **de proyecto**, no de campaña: antes de un reemplazo que cambie su valor se hace
   **backup** en `storage/_backups/_selector/<timestamp>/seleccion_campana.json`.
7. Test de aislamiento: migrar A **no** cambia el valor del selector de B/C/D.

### 5.4 Adopción administrativa legacy (C-1, R-1) — capability sin writer propio

> **REGISTRO ADMINISTRATIVO LEGACY ≠ CREACIÓN HISTÓRICA DE CAMPAÑA.** Una campaña existente puede
> adquirir `meta.json` current **sin** apendar `campaña_creada` a `eventos.jsonl`.

**Un solo writer físico de `meta.json`.** `meta.json` tiene **exactamente un** writer físico en todo
el árbol: `GestorEstado.escribir_meta_por_texto` (`src/dm_agent/estado/gestor.py:305`), el que deriva
`_ESCRITORES_SIN_EVENTO` / G-E1 y el invariante
`test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado`
(`"meta.json" -> {"escribir_meta_por_texto"}`). R1-06 **no** añade un segundo writer, **no** amplía
`PRIMITIVOS_ATOMICOS` y **no** crea otro primitivo atómico para `meta.json`.

- **Nombre conceptual:** capability administrativa `adoptar_campaña_legacy`.
- **Owner module:** `src/dm_agent/estado/adopcion_legacy.py` (nuevo). **No es un writer**: es un
  **orquestador/capability administrativa**. Delega la escritura en el único writer físico
  `gestor.escribir_meta_por_texto`.
- **Flujo obligatorio:** `adopcion_legacy` → `escribir_meta_por_texto` → `_escribir_json_atomico`
  (primitivo atómico autorizado ya existente). Sin primitivos nuevos para `meta.json`.
- **Responsabilidades de la capability:**
  1. clasifica/prevalida la campaña legacy (W1);
  2. exige backup `VERIFIED` (§6);
  3. deriva exclusivamente campos demostrables (§5.4.1, §5.7);
  4. construye y valida el contenido objetivo de `meta.json`;
  5. invoca `gestor.escribir_meta_por_texto(campaña_id, texto)`;
  6. verifica el resultado físico (relee y compara);
  7. mantiene `eventos.jsonl` byte-idéntico.
- **Autorización G-L:** `estado/adopcion_legacy.py` se añade a `PERMITIDOS_GL` **sólo como caller
  administrativo** del writer existente. G-E1 sigue derivando **un solo** writer
  (`meta.json -> {escribir_meta_por_texto}`); **no** se añade ninguna fila nueva a la derivación de
  escritores sin evento.
- **Quién puede llamarlo:** sólo el orquestador `estado/migracion.py` y el entry point CLI (§7 W2),
  nunca tools de gameplay ni startup genérico. La capability queda acotada por: entry point
  administrativo; precondición de clasificación legacy; backup `VERIFIED`; guard/capability; y
  zero-event invariant. `escribir_meta_por_texto` **no** se convierte en API de gameplay general.
- **Precondiciones:** backup `VERIFIED`; campaña legacy detectada (W1); `id` válido
  (`Campaña._validar_id`); destino `meta.json` ausente o idéntico; campos derivados según
  §5.4.1/§5.7.
- **Input:** `DiagnosticoStorage` (W1) + `ManifestBackup` verificado (W0) + `Campaña` derivada.
- **Output:** `campañas/<c>/meta.json` escrito por el writer único; entrada de journal.
- **Idempotencia:** si `meta.json` existe y sus bytes coinciden con el esperado ⇒ no-op; si existe y
  difiere ⇒ fail-closed. No se reescribe.
- **Invariantes:** **0** eventos apendados; **0** escritura/append/rewrite de `eventos.jsonl`
  (byte-idéntico); **0** uso de `campaña_creada`; **0** `mtime` como autoridad; per-campaign; un solo
  writer físico de `meta.json`.

#### 5.4.1 Campos de `Campaña` — derivables / no inventables

| campo `Campaña` | fuente | clasificación | publicable |
|---|---|---|---|
| `id` | nombre del directorio `campañas/<id>` | DIRECTLY_PRESENT | sí |
| `nombre` | etiqueta administrativa = `id` (o nombre demostrable si existe) | DIRECTLY_PRESENT / ADMIN | sí |
| `creado_en` | `min(timestamp)` físicamente presente y atribuible (entradas de `narrativa/entradas.jsonl` con `campaña_id` == id; `eventos.jsonl`) | DERIVABLE_LOWER_BOUND | sí, como **cota inferior**, no como instante exacto |
| `version_schema` | constante 1 | DIRECTLY_PRESENT | sí |

**Semántica explícita de `creado_en` (OBS LOW 4).** El valor es una **cota inferior** de la antigüedad
conocida (el `timestamp` físico más antiguo atribuible), **no** el instante exacto de creación. El
schema `Campaña` v1 no expresa esa distinción y **no se modifica** (R1-01; R1-05 §22.1). Se registra
en el journal como `creado_en_semantica = lower_bound`. Si no existe ningún `timestamp` físico
atribuible ⇒ `UNKNOWN` ⇒ **fail-closed**: no se inventa con `default_factory=now` ni con `mtime`.
- **No puede inventar:** ningún campo de gameplay (`M`), ningún evento, ninguna frontera, ninguna
  identidad de sesión.

### 5.5 Adjudicación física por artefacto (M-6 / INTENT vs APPLIED)

El journal registra **intención**. El retry decide por **inspección del artefacto final**:

| veredicto físico | significado | acción |
|---|---|---|
| `INTENDED` | journal lo declara, aún no inspeccionado | inspeccionar |
| `PHYSICALLY_ABSENT` | no existe | aplicar transform |
| `PHYSICALLY_PRESENT_VALID` | existe y coincide con la salida esperada (contenido/hash/schema) | **no reescribir**; marcar `aplicado` durablemente |
| `PHYSICALLY_PRESENT_INVALID` | existe y no coincide | `FALLIDO_UNDECIDABLE` / restore-required |
| `AMBIGUOUS` | no se puede demostrar equivalencia | fail-closed |

**Ventana crítica cubierta:** *physical write succeeds → process dies → journal not advanced.*
Restart: inspecciona el artefacto final → valida contenido/hash/schema → si coincide con la salida
esperada, **considera el step aplicado, no reescribe**, avanza el journal durablemente; si no puede
demostrar equivalencia ⇒ **FAIL-CLOSED / restore-required**.

### 5.6 Mixed-schema / L9 (M-6)

Una migración puede publicar varios artefactos (`meta.json`, selector, `estado_partida.json`,
sesión/cabecera, journal). Un corte entre publicaciones deja estado mixto. **No** se enumeran 2^N
combinaciones: se modela por **invariantes de fase**.

- **MIXED_SCHEMA / L9:** conjunto de artefactos físicos que no casa con ninguna fase completa del
  journal (p. ej. `meta.json` current + journal `DETECTADO`; `M` v2 + journal `ADOPTADO`).
- Para cada combinación materialmente alcanzable se define: **DETECTABLE**, **RESUMABLE**,
  **ROLL-FORWARD**, **RESTORE-REQUIRED**, **UNDECIDABLE**.
- Distinción obligatoria (encargo §29): *migración interrumpida reanudable* (artefactos coherentes con
  una fase + journal con `migracion_id`) **vs** *corrupción histórica indeterminada* (sin journal o
  con artefactos que ningún productor canónico emite) ⇒ fail-closed.
- El startup normal **no** reanuda una migración sin journal; W5 es quien define la reanudación.

**Contrato mínimo fase × artefacto (OBS LOW 6).** Antes de W5, el PLAN fija qué artefactos pueden
existir coherentemente en cada macrofase; cualquier otra combinación **no** es `current clean`:

| macrofase | `meta.json` | `M` | selector | journal | si no casa |
|---|---|---|---|---|---|
| `AUSENTE/DETECTADO` | legacy (sin current) | legacy/ausente | S0/S1 ajeno | ausente | hay current ⇒ mixed-schema |
| `BACKUP_*` | legacy | legacy/ausente | sin cambio | DETECTADO→VERIFICADO | coherente si backup existe |
| `ADOPTANDO/ADOPTADO` | current (bytes esperados) | legacy/ausente | según §5.3 | ADOPTADO | `meta` current + journal previo ⇒ mixed-schema |
| `RECONCILIANDO/APLICADO` | current | v2 reconciliado o ausente | sin cambio | RECONCILIANDO/APLICADO | `M` v2 sin journal ⇒ mixed-schema/UNKNOWN |
| `PUBLICADO/DONE` | current | current o fail-closed | final | DONE | cualquier otro ⇒ no `current clean` |

Cualquier combinación que no case con la fase declarada ⇒ `MIXED_SCHEMA`/`UNKNOWN` ⇒ fail-closed o
restore-required; **nunca** `ADMITIDO`. W5 materializa la matriz exhaustiva fase × artefacto.

---

### 5.7 `EstadoPartida` legacy field evidence matrix (R-2)

Campos reales del schema `EstadoPartida` v2 (`src/dm_agent/esquemas/estado.py`): `id`, `campaña_id`,
`personaje_activo_id`, `fase_actual`, `escena_actual`, `turno`, `sesion_id`,
`sesion_bytes_confirmados`, `sesion_prefix_sha256`, `evento_confirmado_id`, `eventos_byte_offset`,
`eventos_prefix_sha256`, `narrativa_bytes_confirmados`, `narrativa_prefix_sha256`, `version_schema`.

`REQUIRED?` = requerido para que un `M` sea **current** (schema + semántica de admisión; un campo
nullable cuya ausencia impide probar la historia cuenta como requerido-semántico).

| FIELD | REQUIRED? | LEGACY SOURCE | CLASSIFICATION | PROOF / ALGORITHM | PUBLICABLE WHEN | FAILURE BEHAVIOR |
|---|---|---|---|---|---|---|
| `id` | sí (schema) | ninguno (no hay `M`; ningún artefacto legacy lleva el id del manifest) | UNKNOWN | — | nunca desde L3 | no se publica `M`; fail-closed |
| `campaña_id` | sí | nombre del directorio + `campaña_id` de `narrativa/entradas.jsonl` | DIRECTLY_PRESENT | identidad de path; match con cabeceras | si casa | mismatch ⇒ fail-closed |
| `personaje_activo_id` | nullable; load-bearing si hay turno | `fichas/<pid>.json` | UNKNOWN | la presencia de una ficha **no** prueba que fuera la activa | nunca desde L3 como prueba | no se publica `M` |
| `fase_actual` | sí (default `exploracion`) | ninguno | UNKNOWN | — | nunca desde L3 | no se publica `M` |
| `escena_actual` | sí (default `""`) | ninguno | UNKNOWN | — | nunca desde L3 | no se publica `M` |
| `turno` | sí (default `0`) | ninguno autoritativo | UNKNOWN | contar eventos **no** es prueba del turno confirmado | nunca desde L3 | no se publica `M` |
| `sesion_id` | requerido-semántico (admisión rechaza `null`) | `sesiones/*.jsonl` | UNKNOWN | sin `M` no hay puntero confirmado; `Sesion.ultima`/`mtime` prohibidos | nunca desde L3 | no se publica `M` |
| `sesion_bytes_confirmados` | requerido-semántico | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| `sesion_prefix_sha256` | requerido si offset | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| `evento_confirmado_id` | requerido-semántico | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| `eventos_byte_offset` | requerido-semántico | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| `eventos_prefix_sha256` | requerido si offset | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| `narrativa_bytes_confirmados` | requerido-semántico | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| `narrativa_prefix_sha256` | requerido si offset | ninguno | UNKNOWN | — | nunca | no se publica `M` |
| `version_schema` | sí | constante 2 | DIRECTLY_PRESENT | — | — | n/a |

**Salida L3 (all-or-nothing).** Para las 4 campañas reales, uno o más campos required son `UNKNOWN`
⇒ **NO se publica `EstadoPartida` current**; la salida es `RECOVERY_REQUIRED`/`UNDECIDABLE` con motivo
accionable. La adopción de `meta.json` (W2) sí ocurre; el `M` no. No existe tercera opción «M
parcial».

**M PUBLICATION IS ALL-OR-NOTHING AT SEMANTIC LEVEL.** Un JSON schema-valid con defaults **no**
equivale a un `M` históricamente válido. Un `M` sólo se publica si **todos** los campos required son
DIRECTLY_PRESENT / DERIVABLE / PROVEN_BY_PHYSICAL_HISTORY. Cualquier `UNKNOWN` required ⇒ no `M`.

---

## 6. Backup contract (formal, no autoreferente)

Artefactos por campaña: `storage/_backups/<c>/<migracion_id>/{manifest.json, manifest.sha256, files/…}`.

`ManifestBackup` (versión 1) — **el hash del manifest NO vive dentro del manifest**:

| campo | notas |
|---|---|
| `version_manifest` | gate |
| `campaign_id` | identidad de campaña |
| `migracion_id` | liga con el journal |
| `clase_origen` | clase detectada |
| `source_root_relative` | raíz de campaña relativa a `storage/` |
| `files[]` | `{relative_path, size, sha256}` de cada fichero copiado |
| `completo` | todas las copias hechas |
| `verificado` | hashes re-comprobados contra `files/` |
| `creado_en` | **informativo** |

- **Huella del manifest:** se publica aparte como `manifest.sha256`
  (`sha256` de los bytes canónicos de `manifest.json`). **Nunca** un campo `manifest_sha256` dentro
  del propio contenido que hashea.
- **Cuatro estados:**
  - **CREATED:** `files/` contiene copias.
  - **COMPLETE:** `completo == true`, inventario == conjunto de origen.
  - **VERIFIED:** `verificado == true` tras recomputar `sha256` y tamaño de cada copia **y** validar
    `manifest.sha256`.
  - **RESTORABLE:** VERIFIED **+** inventario completo **+** cada fichero verifica `size/sha256` **+**
    rutas normalizadas y confinadas **+** existe procedimiento de restauración a un root explícito **+**
    la restauración se prueba en un root temporal **+** el árbol restaurado **vuelve a verificar**
    contra el manifest.
- **Publicación:** copias → `manifest.json` con `completo=true` **atómica** → `manifest.sha256` →
  re-verificación → reescritura atómica con `verificado=true`. Un backup sin `VERIFIED` **no autoriza
  mutación**.
- **Restore policy:** origen `storage/_backups/<c>/<migracion_id>/`; destino explícito
  `storage/campañas/<c>/` (o root temporal en tests). Sin path traversal; sin overwrite silencioso;
  si el destino no está vacío ⇒ fail-closed salvo operación administrativa explícita
  (`restore` a root alternativo). Restore es **operación administrativa**, **nunca** automática en
  startup.
- **Taxonomía de fallo (mínima):** `BACKUP_IO_ERROR`, `BACKUP_ENOSPC`, `BACKUP_HASH_MISMATCH`,
  `BACKUP_MANIFEST_INVALID`, `BACKUP_RESTORE_VERIFY_FAILED`.
- **ENOSPC:** el source permanece **intacto**; el journal queda interpretable; el restart es seguro.
  Regla global: **0 mutación legacy** si el backup no alcanza el nivel requerido por contrato.
- **Path safety:** `relative_path` normalizado y confinado bajo `source_root_relative`; se rechaza
  cualquier componente `..`, absoluto o symlink que escape.
- **Exclusión S1 / TOCTOU (OBS LOW 1).** La migración administrativa es **single-process y exclusiva
  por campaña**: durante `inventory`, `backup`, `verification` y `migration` **ningún** writer de
gameplay muta esa campaña. El modelo de fallo es **S1** (monoproceso,
  `src/dm_agent/estado/transicion.py:31-33`); no se inventa locking distribuido. Si el source cambia
  entre el inventario y la verificación (tamaño/hash no casan) ⇒ backup **NOT VERIFIED** ⇒ no
  autoriza mutación. Sensitivity: alterar el source entre inventario y verificación ⇒ rojo.

---

## 7. Entry points: migración administrativa vs startup

### 7.1 A — Migración explícita administrativa (M-1)

- **Owner:** `src/dm_agent/cli.py` (parser/entry) + `src/dm_agent/estado/migracion.py`
  (orquestación).
- **Comando (conceptual, nombre final según conventions):** `dm-agent migrar-storage`.
  - `--campaña <id>`: migra **una** campaña legacy existente por identidad, **sin** depender de
    `meta.json`, selector current, `Sesion.ultima` ni `mtime`.
  - sin `--campaña`: enumera las campañas legacy bajo `storage/campañas/` (read-only) y requiere
    `--campaña` o `--todas` para aplicar; `--dry-run` por defecto o explícito ⇒ sólo clasificación.
  - `--seleccionar`: publica/actualiza el selector current (si se pide explícitamente).
- **Validación segura del id:** nombre simple, directorio real bajo `storage/campañas/`, no symlink de
  escape, no `..`/absoluto.
- **Root permitido:** exclusivamente `storage/campañas/<id>` y
  `storage/_backups/<id>/<migracion_id>/`.
- **Flujo:** detección read-only (W1) → backup verificado (W0) → adopción administrativa
  (§5.4) → transforms/reconciliación (W3) → journal (W5) → resultado.
- **Result/error contract:** mensaje accionable + exit code; errores tipados (§6, D2).
- **Requisito:** este entry point es el camino claro para migrar **las 4 campañas reales**.

### 7.2 B — Startup normal

- El startup **no** usa el entry point administrativo como heurística de selección.
- Mantiene la precedencia R1-04 (explícita > selector S1 > `campaña_activa` legacy) y `admitir_unidad`
  de R1-05.
- Puede **auto-reconciliar** únicamente casos inequívocos y seguros que cumplan D2 (clasificación
  inequívoca ∧ transformación segura ∧ idempotente ∧ historia demostrable). En cualquier otro caso:
  `RECOVERY_REQUIRED`/`DELEGADO_R1_06` accionable.
- La migración administrativa (A) existe **aunque** el startup no auto-migre.

---

## 8. Waves

### W0 — Backup verificado + harness legacy

- **ID:** W0 (**unificada**; OQ2 cerrada: no se parte salvo demostración empírica en implementación).
- **Objetivo:** primitiva productiva `backup → verificar → restaurar a temp` + fixtures legacy.
- **Authority:** AGENTS §16; spec §19.7 `:4767-4773`; kernel NK14.1 `:4628`; D5; §6 de este PLAN.
- **Entrada:** storage legacy (sólo lectura) / fixtures sintéticas.
- **Salida:** `ManifestBackup` CREATED/COMPLETE/VERIFIED/RESTORABLE + helpers de test.
- **Owner modules:** `src/dm_agent/estado/backup.py` (nuevo).
- **New files:** `src/dm_agent/estado/backup.py`, `src/dm_agent/esquemas/backup.py`,
  `tests/_r1_06_harness.py`.
- **Modified files:** ninguno de `U`/`M`; allowlist de auditoría si procede.
- **Invariantes:** backup precede a toda mutación; verificación byte a byte; manifest **no**
  autoreferente; per-campaign; sin borrado; path safety.
- **Algoritmo:** enumerar inventario (sin `mtime`) → copiar → `manifest.json` COMPLETE →
  `manifest.sha256` → verificar hashes → `verificado=true`; `restaurar(manifest, destino_temp)`
  reproduce bytes y re-verifica.
- **Crash windows:** CW2 (backup parcial = descartable); reintento.
- **Tests:** unit (hash mismatch, ENOSPC simulado ⇒ fail-closed, manifest incompleto), filesystem
  (restore reproducible a temp, re-verificación), aislamiento, path traversal.
- **Negative tests:** backup corrupto, hash alterado, campañas cruzadas, `relative_path` con `..`.
- **Sensitivity:** romper la verificación ⇒ rojo; quitar `fsync_dir` ⇒ rojo.
- **DoD:** primitiva verificable/restaurable con tests; 0 cambios de producto de gameplay.
- **Dependencies:** —
- **Non-goals:** no migra, no muta, no toca selector.

### W1 — Detección y clasificación read-only

- **ID:** W1.
- **Objetivo:** clasificador puro de estados de storage, con salida estructurada, **0 escrituras**.
- **Authority:** kernel NK12.3; spec §12.4; D1/D2.
- **Entrada:** raíz storage + `campaña_id`.
- **Salida:** `DiagnosticoStorage` (`clase`, `tiene_m`, `version_m`, `tiene_registro`,
  `tiene_selector`, `tiene_u`, `historia`, `migrable`, `mixed_schema`, `interrupted`,
  `unknown`, `motivos`).
- **Owner modules:** `src/dm_agent/estado/migracion_deteccion.py` (nuevo); reusa
  `estado/clasificacion_storage.py`.
- **New files:** `src/dm_agent/estado/migracion_deteccion.py`.
- **Invariants:** no consulta `mtime`; toda ambigüedad ⇒ `migrable=False` + motivo; 0 mutación.
  Detecta explícitamente `UNKNOWN`, `MIXED_SCHEMA`, `INTERRUPTED_MIGRATION` cuando hay evidencia.
- **Algoritmo:** por campaña → comprobar `meta.json`/`M`/`U`/selector/sesiones con predicados
  existentes → clasificar en L0…L9 y marcar mixed-schema/unknown → `UNDECIDABLE` si no encaja.
- **Crash windows:** ninguno.
- **Tests:** unit (L0-L9, UNKNOWN, MIXED_SCHEMA), filesystem (storage mixto), `mtime` no influye.
- **Negative tests:** storage corrupto ⇒ `migrable=False`; estado desconocido ⇒ fail-closed.
- **Sensitivity:** introducir `mtime` ⇒ rojo; mezclar campañas ⇒ rojo.
- **DoD:** detección determinista y estructurada; 0 escrituras.
- **Dependencies:** W0.
- **Non-goals:** no muta, no registra, no reconcilia.

### W2 — Adopción/registro legacy (L3) + entry point + selector

- **ID:** W2.
- **Objetivo:** registrar campañas legacy (`meta.json` v1) **sin apendar eventos**; publicar el
  selector current con la state machine §5.3; exponer el entry point administrativo.
- **Authority:** R1-01/ADR-0008; BACKLOG `:192`; `docs/ARQUITECTURA.md:66`; D3/D5/D6; §4.7 y §5.4 de
  este PLAN.
- **Entrada:** `DiagnosticoStorage` de L3 + backup verificado + `--campaña <id>`.
- **Salida:** `meta.json` v1 durable + journal; selector publicado **sólo** si procede (§5.3).
- **Owner modules:** `src/dm_agent/estado/migracion.py` (orquestador + journal);
  `src/dm_agent/estado/adopcion_legacy.py` (capability administrativa, **nuevo**; **no** es writer:
  delega en `gestor.escribir_meta_por_texto`); `src/dm_agent/estado/seleccion.py` (consumo current);
  `src/dm_agent/cli.py` (entry point).
- **New files:** `src/dm_agent/estado/migracion.py`, `src/dm_agent/estado/adopcion_legacy.py`,
  `src/dm_agent/esquemas/migracion.py`.
- **Modified files:** `src/dm_agent/cli.py` (subcomando), `estado/seleccion.py` (consumo),
  allowlist G-L (excepción explícita).
- **Invariantes:** backup antes de mutar; idempotencia por `migracion_id`; `meta.json` atómico
  durable; **0 eventos**; `campaña_activa` nunca autoridad de runtime; per-campaign; `creado_en`
  derivado o fail-closed.
- **Algoritmo:** detectar (W1) → backup (W0) → derivar `Campaña` (§5.4) → `adoptar_campaña_legacy`
  → publicar selector según §5.3 → journal.
- **Migration states:** `DETECTADO→BACKUP_PENDIENTE→BACKUP_VERIFICADO→ADOPTANDO→ADOPTADO→…`.
- **Crash windows:** CW1-CW3, CW5-CW8; parcialmente publicados por adjudicación física (§5.5).
- **Cierre interno (una sola W2, OBS LOW 5):**
  - **W2.a** identidad/adopción legacy (capability §5.4);
  - **W2.b** entry point administrativo (§7.1);
  - **W2.c** publicación del selector (§5.3).
  Son sub-secciones de **una única W2**; su DoD sólo es verde si las tres funcionan juntas. No se
  crean waves nuevas.
- **Tests:** migration fixture (L3→registrada + backup + `eventos.jsonl` **byte-idéntico**: mismos
  bytes, mismo `size`, mismo `sha256`; si no existía, sigue ausente), idempotencia, aislamiento
  cross-campaña, entry point CLI sobre campaña no registrada, G-E1 sensitivity (delegación en
  `escribir_meta_por_texto`; segundo writer físico de `meta.json` ⇒ rojo; `PRIMITIVOS_ATOMICOS`
  ampliado sin autoridad ⇒ rojo).
- **Negative tests:** `guardar_campaña` como writer ⇒ rojo; append de evento ⇒ rojo; backup no
  verificado ⇒ aborta; `creado_en` no derivable ⇒ fail-closed; selector contradictorio (S2/S3) ⇒
  fail-closed.
- **Sensitivity:** borrar el `migracion_id` ⇒ doble migración detectable; añadir un evento ⇒ rojo.
- **Focal regression:** `test_campana_resolver.py`, `test_campanas_enumeracion.py`,
  `test_bootstrap.py`, `test_auditoria_rutas_mutacion.py`.
- **DoD:** las 4 campañas quedan registradas sin pérdida y **sin nuevos eventos** (`eventos.jsonl`
  byte-idéntico); reaplicar ⇒ 0 cambios; selector current según reglas; escritura pasa por el único
  writer físico `escribir_meta_por_texto`.
- **Dependencies:** W0, W1.
- **Non-goals:** no transforma `M`; no retira fallbacks; no fabrica eventos.

### W3 — Transforms + reconciliación histórica por evidencia + `M` v1→v2

- **ID:** W3.
- **Objetivo:** ejecutar transforms legacy con **reconciliación por evidencia** (matriz §5.7) y
  `M` v1→v2 durable; nada de “bootstrap” vacío; publicar sólo si **todos** los campos required son
  DIRECTLY_PRESENT / DERIVABLE / PROVEN_BY_PHYSICAL_HISTORY (all-or-nothing §5.7).
- **Authority:** spec §16.4/§16.5; kernel NK14.1; §19.7; D1/D2/D4; §6 de este PLAN.
- **Entrada:** campaña adoptada (W2) + backup; `M` v1 si existe; `meta.json` corrupto; sesión sin
  cabecera.
- **Salida:** artefactos current o `FALLIDO_UNDECIDABLE`.
- **Owner modules:** `src/dm_agent/estado/migracion_transforms.py` (nuevo). Consume la **transformación
  pura** de `scripts/migraciones/001_*` **reimplementada/extraída**, nunca su writer. Produce la
  clasificación campo a campo de la matriz §5.7 (evidence matrix) y los algoritmos por campo.
- **New files:** `src/dm_agent/estado/migracion_transforms.py`.
- **Modified files:** `estado/gestor.py` (reparación `meta.json` con backup).
- **001 = REFERENCE TRANSFORM / LEGACY TOOL, NO PRODUCT WRITE PATH (M-5):** el script existente
  `scripts/migraciones/001_estado_partida_v1_a_v2.py` **no** se usa como writer productivo porque
  publica con `Path.replace` **sin `fsync`** ni `fsync_dir`, y su backup single-file no es
  `ManifestBackup`. La migración productiva pasa por: backup W0 → transform pura → writer durable
  (`tmp + fsync + replace + fsync_dir`) → journal.
- **Invariantes:** no fabricar offsets/hashes/IDs/frontiers/eventos; `UNKNOWN ⇒ FAIL-CLOSED`;
  **M PUBLICATION ALL-OR-NOTHING AT SEMANTIC LEVEL** (ningún default convierte `UNKNOWN` en current);
  cada transform determinista e idempotente; backup al inicio; adjudicación física (§5.5).
- **Algoritmo:** inventariar transforms → clasificar cada campo contra la matriz §5.7
  (DIRECTLY_PRESENT / DERIVABLE / PROVEN_BY_PHYSICAL_HISTORY / UNKNOWN) → si **algún** required es
  UNKNOWN ⇒ no publicar `M` (`RECOVERY_REQUIRED`/`UNDECIDABLE`); si **todos** son publicables ⇒
  aplicar `M` v1 vía transform pura → reparar `meta.json` sólo si es derivable.
- **Migration states:** `RECONCILIANDO` con `artefactos[tid]`.
- **Crash windows:** CW4-CW6; physical-write-before-journal (§5.5).
- **Tests:** migration fixture (`M` v1→v2 durable, meta corrupto), crash-safe publication,
  startup integration, unit.
- **Negative tests:** frontera `null` no demostrable ⇒ fail-closed; heurística de reparación ⇒ rojo;
  usar `migrar_archivo` directo ⇒ rojo; **S-M1** borrar proof de `turno` ⇒ no `M`; **S-M2** borrar
  proof de `escena_actual` ⇒ no `M`; **S-M3** frontera `UNKNOWN` ⇒ no `M`; **S-M4** inyectar default
  para un campo `UNKNOWN` ⇒ rojo; **S-M5** `M` parcialmente publicado ⇒ detector lo clasifica
  `MIXED_SCHEMA`/`CORRUPT`, nunca `current clean`.
- **Sensitivity:** auto-fabricar una frontera ⇒ rojo; quitar `fsync_dir` ⇒ rojo.
- **Focal regression:** `test_migracion_001_v1_a_v2.py`, `test_reconciliacion.py`,
  `test_arranque_precedencia.py`.
- **DoD:** transforms demostradas aplicadas con publicación durable; ningún `UNDECIDABLE` muta; 0
  fabricación; transform lógica == `001`.
- **Dependencies:** W0-W2.
- **Non-goals:** no rediseña reconciliación de evidencia R1-05; no toca `U`.

### W4 — Reconciliación legacy clase B + integración de arranque

- **ID:** W4.
- **Objetivo:** integrar campañas legacy en el arranque current con orden canónico y **decisión por
  evidencia**, no por “bootstrap” vacío. Consume **sólo** el resultado de W3: `RECONCILIABLE` (todos
  los campos required demostrables) o `UNDECIDABLE` (algún required UNKNOWN ⇒ fail-closed). W4 **no**
  inventa campos ni completa `M` por su cuenta.
- **Nombre conceptual:** **RECONCILIACIÓN LEGACY CLASE B** (se abandona “bootstrap B” para no inducir
  a un `M` vacío).
- **Authority:** kernel NK11.2-bis/NK11.3; spec §4.2, §12.4 (R1-05-144); D6; §5.4 de este PLAN.
- **Entrada:** storage legacy + journal/current.
- **Salida:** `EstadoArranque` con reconciliación o fail-closed; **nunca** un `M` vacío.
- **Owner modules:** `src/dm_agent/nucleo/arranque.py`, `src/dm_agent/nucleo/bucle.py`.
- **New files:** ninguno (extensión de `arranque.py`).
- **Modified files:** `nucleo/arranque.py` (decisión clase B; **no** escritura dentro de
  `admitir_unidad`), `nucleo/bucle.py` (orden de arranque).
- **Invariantes:** orden `R0-03 → admit U → recovery U (R1-05) → detección → adopción/backup/
  reconciliación → M current o fail-closed → bitácora → bucle`; **`U` precede a migración**; no
  duplica bootstrap clase A; `admitir_unidad` **sigue siendo read-only** (la mutación vive en el
  orquestador).
- **Algoritmo:** en el orquestador, clase B ⇒ verificar journal/current → si migrable y sin `U` y D2
  se cumple, ejecutar adopción/reconciliación (W2/W3) → si procede, `M` reconciliado; si `U` presente,
  recovery primero; si `M` no deriva ⇒ fail-closed accionable.
- **Crash windows:** startup interrumpido entre migración y reconciliación; reintento.
- **Tests:** filesystem, startup integration, ordering con `U`.
- **Negative tests:** `U` pendiente + migración ⇒ no migra; historia no demostrable ⇒ fail-closed;
  historia con algún campo `UNKNOWN` ⇒ **no** `M` vacío ⇒ rojo si se crea.
- **Sensitivity:** invertir el orden (migrar antes de U) ⇒ rojo; crear `M` vacío ⇒ rojo.
- **Focal regression:** `test_arranque_precedencia.py`, `test_bootstrap.py`, `test_bootstrap_abort.py`,
  `test_e2e_crash_matrix.py`.
- **DoD:** campaña clase B con todos los campos load-bearing demostrables arranca; sin ellos,
  fail-closed; R1-05 intacto.
- **Dependencies:** W0-W3.
- **Non-goals:** no reescribe bootstrap A; no toca recovery de `U`.

### W5 — Migración interrumpida + reanudación idempotente + mixed-schema

- **ID:** W5.
- **Objetivo:** comportamiento definido ante crash en cada ventana; **adjudicación física**;
  exactly-once; mixed-schema.
- **Authority:** AGENTS §10/§16; D5/D7; §5.5/§5.6/§6 de este PLAN.
- **Entrada:** journal + backup en cualquier estado.
- **Salida:** migración completada o `FALLIDO_UNDECIDABLE`/`RESTORE-REQUIRED`.
- **Owner modules:** `estado/migracion.py` (journal), `nucleo/arranque.py` (detección).
- **New files:** ninguno (consolida W2/W3).
- **Modified files:** `estado/migracion.py`, `nucleo/arranque.py`.
- **Invariantes:** re-verificación del backup en cada retry; transforms idempotentes; adjudicación
  física por artefacto; no doble migración; el journal **no** sustituye la inspección del disco.
- **Algoritmo:** al arranque, si `journal` existe y `fase != DONE` → reanudar por adjudicación física
  (§5.5); clasificar mixed-schema (§5.6) en DETECTABLE/RESUMABLE/ROLL-FORWARD/RESTORE-REQUIRED/
  UNDECIDABLE; physical-write-before-journal: no reescribir, avanzar journal durablemente.
- **Migration states:** todos.
- **Crash windows:** CW1-CW8 completas + physical-write-before-journal.
- **Tests:** filesystem (kill entre fases), hard-kill, unit, mixed-schema fixtures.
- **Negative tests:** reejecutar tras `DONE` ⇒ no-op; borrar `migracion_id` ⇒ doble migración
  detectable; journal “avanzado” sin artefacto físico ⇒ fail-closed.
- **Sensitivity:** eliminar la marca `publicado` ⇒ doble publicación detectable; confiar sólo en
  journal ⇒ rojo.
- **Focal regression:** `test_e2e_crash_matrix.py`, suite.
- **DoD:** toda ventana tiene acción determinista; retry idempotente; mixed-schema clasificado.
- **Dependencies:** W0-W4.
- **Non-goals:** no introduce un segundo coordinador de gameplay.

### W6 — Retirada de fallbacks legacy

- **ID:** W6.
- **Objetivo:** retirar FB-1/FB-2 (y disponer FB-3/FB-4) sólo tras demostrar que el path current
  cubre los legacy soportados.
- **Authority:** spec §4.2 `:300-301`, §14.4; `docs/ARQUITECTURA.md:66`; D3.
- **Entrada:** campañas registradas (W2) y reconciliadas (W3/W4).
- **Salida:** path current sin `mtime`/`Sesion.ultima` como autoridad; `campaña_activa` ignorado.
- **Owner modules:** `persistencia/sesion.py`, `nucleo/bucle.py`, `estado/resolucion_campana.py`,
  `config/proyecto.json` (valor, no borrado físico obligatorio).
- **New files:** ninguno.
- **Modified files:** los anteriores.
- **Invariantes:** `Sesion.ultima` fuera de todo camino de selección current; `campaña_activa` nunca
  autoridad de runtime; un selector S1 válido gana siempre (§5.3).
- **Algoritmo:** sustituir el fallback por `M.sesion_id`/selector; degradar `campaña_activa` a input
  sólo en migración.
- **Tests:** startup integration (sin mtime, sin legacy); sensitivity de `campaña_activa` (cambiarla
  no altera la selección current si hay S1).
- **Negative tests:** reintroducir `mtime`/legacy ⇒ rojo.
- **DoD:** disposición de cada fallback aplicada; arranque current sin heurística.
- **Dependencies:** W0-W5.
- **Non-goals:** no toca `M`/`U`; no borra datos.

### W7 — E2E crash matrix + conformance final

- **ID:** W7.
- **Objetivo:** matriz E2E de storage/recovery y conformidad R1-06.
- **Authority:** spec R1-05 `:5121-5125`; AGENTS §4; `scripts/r1_05/crash_harness.py`.
- **Entrada:** todos los caminos.
- **Salida:** suite E2E + `test_conformance_r1_06.py`.
- **Owner modules:** `tests/`, `scripts/r1_06/`.
- **New files:** `tests/test_e2e_r1_06.py`, `tests/test_conformance_r1_06.py`, `scripts/r1_06/`.
- **Modified files:** ninguno productivo.
- **Algoritmo:** N/A (tests).
- **Tests E2E (casos de findings incluidos):** L3→current; fresh; current clean; pending U; M legacy;
  corrupt fail-closed; interrupted resume; second restart; wrong campaign; isolation;
  backup verified/restorable/ENOSPC; fallbacks retirados; startup usable; **C-1: registro legacy no
  añade eventos**; **M-1: varias campañas migradas por identidad explícita**; **M-2: campo `M`
  `UNKNOWN` ⇒ fail-closed**; **M-3: contradicción de selector**; **M-4: hash/restore/ENOSPC**; **M-5:
  crash-safe M migration**; **M-6: physical write before journal update**.
- **Negative tests:** doble migración, fabricación, mtime selection, evento apendado.
- **Sensitivity:** por cada propiedad load-bearing.
- **DoD:** matriz n/n; full suite verde; quality verde.
- **Dependencies:** W0-W6.
- **Non-goals:** no implementa producto nuevo.

---

## 9. Test-gap mapping (G1-G13 → owner)

| gap | wave(s) | test nuevo |
|---|---|---|
| G1 registro L3 | W2 | `eventos.jsonl` inmutable + `meta.json` adoptado |
| G2 backup reusable | W0 | manifest VERIFIED + restore a temp + ENOSPC |
| G3 reconciliación L4/L5 | W3 | tabla de evidencia + fail-closed |
| G4 reconciliación clase B | W4 | `M` reconciliado o fail-closed (sin vacío) |
| G5 E2E recuperación producto | W7 | kill → continue exact |
| G6 retirada `Sesion.ultima` | W6 | sin `mtime` en current |
| G7 retirada `campaña_activa` | W6 | selector S1 gana; legacy no sobreescribe |
| G8 migración interrumpida | W5 | resume exactly once + mixed-schema |
| G9 aislamiento cross-campaña | W2/W5 | per-campaign state + selector aislado |
| G10 consumo/restore backups | W0 | verificado/restaurable |
| G11 marcador/versión migrada | W2/W5 | idempotencia multi-fichero |
| G12 `meta.json` corrupto | W3/W6 | reparación/fail-closed |
| G13 política/UX reanudación | W2/W4/W7 | entry point + mensaje + acción |

---

## 10. Risk mapping

4 Critical / 7 Moderate. Ver `ADJUDICACION-R1-06.md §7` (actualizado). Todos con wave, invariante y
proof/sensitivity.

| riesgo | mitigación corregida | wave | proof |
|---|---|---|---|
| **RC-1** pérdida de datos | backup VERIFIED + RESTORABLE + publicación durable | W0/W2/W3 | restore test + ENOSPC |
| **RC-2** campaña equivocada | entry point por identidad explícita + selector S1 precedencia | W1/W2/W6 | negative test mtime/legacy |
| **RC-3** fabricar historia | adopción administrativa sin eventos + `UNKNOWN ⇒ fail-closed` | W2/W3/W4 | E sin cambios + campo UNKNOWN |
| **RC-4** backup no restaurable | contrato RESTORABLE + companion hash | W0 | restore+re-verify |
| **RM-1** doble migración/mixed-schema | journal + adjudicación física + phases | W5 | crash windows |
| **RM-2** fallback enmascara corrupción | retirada FB-1/FB-2 | W6 | startup tests |
| **RM-3** orden de arranque | orden canónico en orquestador (no en `admitir_unidad`) | W4 | integration |
| **RM-4** aislamiento cross-campaña | estado per-campaign + selector dueño único | W2/W5 | isolation tests |
| **RM-5** `meta.json` corrupto | reparación con backup / fail-closed | W3/W6 | fixture corrupta |
| **RM-6** idempotencia sin marcador | journal `migracion_id` + adjudicación física | W2/W5 | retry tests |
| **RM-7** migrar con `U` pendiente | `U` precede a migración | W4 | ordering tests |

---

## 11. Wave dependency graph (sin ciclos)

```
W0 ─▶ W1 ─▶ W2 ─▶ W3 ─▶ W4 ─▶ W5 ─▶ W6 ─▶ W7
                     ▲
                     └── (W5 reusa journal de W2/W3; W7 al final)
```

Cada wave es bisectable: W0/W1 no mutan; W2 adopta con backup; W3 transforma; W4 integra; W5 endurece
crash; W6 retira; W7 valida.

---

## 12. Validación del PLAN (checklist)

- [x] Toda mutación legacy tiene backup previo (W0 obliga a W2+).
- [x] Cada crash window (CW1-CW8) + physical-write-before-journal tiene comportamiento definido.
- [x] Cada clase legacy L0-L9 tiene destino; L9/mixed-schema definido (§5.6).
- [x] Cada fallback FB-1…FB-9 tiene disposición.
- [x] G1-G13 con owner.
- [x] 4 Critical + 7 Moderate con mitigación.
- [x] Sin dependencia circular entre waves.
- [x] Cada wave con DoD y no-goals.
- [x] Registro legacy sin eventos (C-1).
- [x] Entry point productivo definido (M-1).
- [x] Reconciliación clase B por evidencia, sin `M` vacío (M-2).
- [x] Selector con state model y precedencia (M-3).
- [x] Backup no autoreferente + RESTORABLE + ENOSPC (M-4).
- [x] `001` no es writer productivo (M-5).
- [x] Mixed-schema detectable (M-6).
- [x] Journal ≠ proof físico (M-6).
- [x] OQ1/OQ2 cerradas; wave count = 8 (M-7).
- [x] Un solo writer físico de `meta.json`; `adopcion_legacy` delega en él (R-1).
- [x] Matriz de evidencia por campo de `EstadoPartida`; publicación all-or-nothing (R-2).
- [x] `UNKNOWN` required ⇒ no `M`; ningún default convierte `UNKNOWN` en current (R-2).
- [x] Exclusión S1/TOCTOU declarada (OBS LOW 1).
- [x] `creado_en` como cota inferior explícita (OBS LOW 4).

---

## 13. Open questions

**Ninguna.** OQ1 y OQ2 quedan **cerradas** por decisión del encargo:

- **OQ1 (cerrada):** R1-06 es **un único ticket/fase** con waves W0-W7. No se crean sub-tickets
  preventivos.
- **OQ2 (cerrada):** **Wave count = 8**. W0 permanece **unificada** (harness legacy + backup
  verificado). Sólo podrá dividirse posteriormente si durante la implementación se demuestra
  empíricamente que una única W0 no puede cerrarse verde y bisectable.

**Decisiones D1-D7:** cerradas. **Decisiones humanas pendientes: 0.**
