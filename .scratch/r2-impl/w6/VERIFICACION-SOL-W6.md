# VERIFICACION-SOL-W6 — R2-W6 high-risk adversarial review

> **REVIEW ONLY. NO corrections made.** No product/test/plan/migration edits. No staging.
> No commit. Created only this document.
>
> Rol: ADVERSARIAL HIGH-RISK REVIEWER (Sol, contexto fresco). Worktree
> `~/Lab/Workspace/dm-agent-r2-w6`, branch `r2-w6`, base
> `32aac59e6927741456eae4e861895a4f9d207d66`.
>
> **Import provenance:** `PYTHONPATH=src python -c "import dm_agent; print(dm_agent.__file__)"`
> → `/home/ajujo/Lab/Workspace/dm-agent-r2-w6/src/dm_agent/__init__.py`. OK.

---

## 0 — Preflight

| comprobación | resultado |
|---|---|
| `git rev-parse HEAD` == base | PASS |
| branch `r2-w6` | PASS |
| `git diff --cached` | vacío (0 staged) |
| commit | ninguno |
| untracked/modified | 35 tracked + 4 nuevos + 4 evidence |

## 1 — VEREDICTO

**R2-W6 SOL REVIEW: REJECT. 0 Critical, 1 Moderate.**

La coherencia escena↔capítulo está bien construida (mismo efecto, un writer, admisión
fail-closed, crash coherente, L3/L4/L5 preservados). **Pero el caso M1.7/M1.12 «migración
current exitosa» no está entregado en el flujo productivo:** el transform productivo
(`migracion_transforms`) inyecta `capitulo_id=""` sin derivar, y el script `002` es
standalone (no seleccionado por `migrar_campaña_legacy`). Un `M` v2 current se clasifica
**corrupto (L8)** en vez de migrar a v3 current con el capítulo derivado.

---

## 2 — R2-W6-A1 (I-M1 load-bearing) — SOUND

- `arranque.admitir_unidad` llama `verificar_coherencia_campaña` para todo `M` no nulo
  (`arranque.py:386`); es el choke point de arranque/bucle/detección
  (`admitir_unidad` callers: `nucleo/arranque.py:845`, `nucleo/bucle.py:452`,
  `estado/migracion_deteccion.py:386`).
- Probe real (campaña `w6` + guion `cap:test`):
  - coherente → sin «capítulo incoherente»;
  - divergente (`sotano`/`cap:otro`) → `RECOVERY_REQUIRED: capítulo incoherente: … != derivado 'cap:test'`;
  - `escena!=""` + `capitulo_id==""` → `RECOVERY_REQUIRED: capitulo_id UNKNOWN no es un M current (M1.6)`;
  - `escena!=""` sin guion → `RECOVERY_REQUIRED: capítulo no verificable`;
  - `escena==""` + `capitulo_id!=""` → `RECOVERY_REQUIRED` (M1.6).
- **LOAD-BEARING**, no warning-only.

## 3 — R2-W6-A2 (mismo efecto) — SOUND

`escena_target` y `capitulo_target` comparten `_subops_escena_applied` y el `max(effect_seq)`.
Probe `_u` con dos APPLIED (E0: a/capA, E1: b/capB) ⇒ ambos `b`/`capB`. Mutante «capítulo de
otro efecto» (min) ⇒ RED. Orden por `effect_seq` (R1 intacto); sin mtime/array-order/LLM.

## 4 — R2-W6-A3 (crash) — SOUND (con nota LOW)

- Publicación atómica: `recomponer_target` fija `escena_actual`, `capitulo_id`,
  `version_schema=3` en el MISMO `EstadoPartida`; guard M1.6 aborta
  (`ErrorTargetIncoherente`) si escena≠"" y capítulo=="". Un solo writer durable
  (`commit.py:562`); `coordinador.py:1996` solo copia a `PruebaManifest`; migradores son
  transform de forma (no writers runtime).
- Matriz A/B/C/D: R1-05 producer/commit/coordinador/e2e/arranque suites verdes (81 en el
  subset focal) con la guarda de coherencia activa; nunca par mixto.
- **LOW:** `recomponer_target` preserva el predecesor cuando no hay APPLIED; si el
  predecesor fuera incoherente (no admitible current), el target lo heredaría. No
  alcanzable por estados admitidos (la admisión lo impide), pero conviene una revalidación
  de coherencia del target antes de publicar.

## 5 — R2-W6-A4 (dominio de 002) — transform SOUND; wiring GAP → W6-M1

- `002.migrar_payload_v2_a_v3`: v2 → v3 (capítulo aportado o `""`); v3 → copia idéntica;
  v1/otra → `ErrorMigracion`. **El dominio v2(+v3 idempotente) es exactamente M1.7**
  («idempotente: aplicar sobre v3 devuelve copia idéntica»). No es una desviación.
- Cadena 001→002: `001` sigue emitiendo v2; `test_migracion_001_v1_a_v2.py` sin cambio de
  objetivo.
- Backup: `shutil.copy2` + verificación sha256 por bytes; fallo de backup aborta antes de
  mutar; escritura atómica.
- **GAP productivo (W6-M1, abajo).**

## 6 — R2-W6-A5 (migración de fixtures) — SOUND

- Fixtures que representan **esquema nativo** se actualizan a v3 (`test_bitacora_*`,
  `test_aborto_limpio`, `test_commit_orden`, `test_esquemas_f3`, harness
  `_r1_05_harness/{w5,w6,factories}.py`, `scripts/r1_05/escenarios_*.py`). Categoría A.
- Inputs **legado en disco** permanecen raw v2/v1: `test_migracion_deteccion_r1_06.py`
  (L4 v1, L5 v2), `_escribir_m_v2_nulo` (v2 crudo), `test_migracion_r1_06.py` (v1 de
  entrada). Categoría B preservada.
- Diffs de aserciones: solo versión de salida 2→3 y conteo de campos 15→16; sin retirar
  `raises`/`RECOVERY_REQUIRED`/comparaciones. **Assertion force preservada.**

---

## 7 — HALLAZGO

**W6-M1 — migración v2→v3 current no entregada en el flujo productivo (MODERATE).**

- **Autoridad:** PLAN §4.6 M1.7 («002 deriva `capitulo_id` si inequívoco; salida v3») y
  M1.12 («migración current exitosa»); Ficheros W6 incluye `estado/migracion_transforms.py`
  y `scripts/migraciones/002_…`.
- **Ruta runtime/migración:** `migracion_transforms.adjudicar_campos` inyecta
  `capitulo_id=""` **siempre** (`FORMA_V2_NULL`), sin cargar el guion; `migracion_deteccion`
  representa un v2 como v3 `capitulo_id=""` y `arranque.admitir_unidad` (`leer_m`) rechaza
  v2 ⇒ un v2 current cae en **L8/`RECOVERY_REQUIRED`** en lugar de migrar a un v3 current
  con el capítulo derivado. `scripts/migraciones/002_…` **no es seleccionado** por
  `migrar_campaña_legacy` (CLI `migrar-storage`).
- **Bytes/reproducción:** `_bootstrap` de una campaña current v3
  (`escena_actual=""`, `capitulo_id=""`), reescribir el `M` como v2 (quitar `capitulo_id`,
  `version_schema=2`):
  - `diagnosticar_storage` → `L8` (`M v2 no admitido: M ilegible/inválido … version_schema=2`);
  - `migrar_campaña_legacy` → `ErrorMetaConflicto` / no produce v3 current;
  - `002.migrar_archivo(..., capitulo_id="cap:…")` sí migra, pero **ningún caller
    productivo deriva** `capitulo_id`.
- **Impacto durable:** un `M` v2 que era current pasa a `RECOVERY_REQUIRED` sin intentar la
  derivación autorizada; el caso «v2 current → v3 current» de M1.12 no existe. No hay
  pérdida de datos (backup disponible) ni admisión incoherente, por eso MODERATE.
- **Corrección mínima:** derivar `capitulo_id` desde el guion autoritativo en el transform
  productivo (o enrutar el `M` v2 por `002`) cuando `escena_actual != ""` y la
  aventura/guion son únicos e inequívocos; si no, `""` (UNKNOWN). `002` ya soporta el
  parámetro; falta el caller que lo resuelve. Añadir un test productivo
  (detección→migración) del caso v2 current.

## 8 — Otras comprobaciones

- `VERSION_ESQUEMA_ESTADO = 3`; `EstadoPartida.capitulo_id: str = ""`; gate estricto.
- `ErrorCapituloIncoherente` no se traga: `admitir_unidad` lo convierte en
  `RECOVERY_REQUIRED`; no hay ruta que lo trate como current.
- L3/L4/L5: conformance R1-06 (157) verde; L4/L5 conservan `RECOVERY_REQUIRED`; L3 no crea
  `M`.
- W5: `test_escena_estructurada.py` 28 + equivalencia OK; `GuionAventura` autoridad única.
- R3 coupling: 0.
- Full: **4002**; quality GREEN (ruff check/format, mypy 111, check_perfil,
  check_linea_base); 0 staged.

## 9 — CLOSURE TABLE

| campo | valor |
|---|---|
| IMPORT SOURCE | `/home/ajujo/Lab/Workspace/dm-agent-r2-w6/src/dm_agent/__init__.py` |
| BASE | **PASS** |
| M VERSION | **3** |
| capitulo_id | **SOUND** |
| I-M1 | **LOAD-BEARING** |
| CURRENT COHERENCE | **SOUND** |
| EMPTY CHAPTER | **UNKNOWN / NOT CURRENT** |
| ErrorCapituloIncoherente | **LOAD-BEARING** |
| SCENE/CHAPTER | **SAME EFFECT** |
| EFFECT ORDER | **UNCHANGED** |
| M WRITERS | **1** |
| ATOMIC PAIR | **YES** |
| CRASH A | **SOUND** (predecesor coherente) |
| CRASH B | **SOUND** (nuevo coherente) |
| CRASH C | **SOUND** |
| CRASH D | **SOUND** |
| 002 WIRED | **GAP** (standalone; no seleccionado por el flujo productivo) |
| 002 DOMAIN | **v2 (+v3 idempotente) = M1.7** |
| 002 VALID CURRENT | **GAP** (sin derivación productiva) |
| 002 AMBIGUOUS | **`""`** |
| 002 WRONG SCRIPT | **SAFE** (script-level) |
| 002 IDEMPOTENCE | **transform v3 → copia idéntica (M1.7)** |
| 001→002 | **SOUND** |
| BACKUP | **EXACT** |
| L3 | **PRESERVED** |
| L4 | **RECOVERY_REQUIRED** |
| L5 | **RECOVERY_REQUIRED** |
| FIXTURE MIGRATION | **SOUND** |
| ASSERTION FORCE | **PRESERVED** |
| W5 | **NO REGRESSION** |
| R3 COUPLING | **0** |
| W6 | **22** |
| FULL | **4002** |
| QUALITY | **GREEN** |
| STAGED | **0** |

---

## 10 — Declaración

**R2-W6 SOL REVIEW — REJECT. 0 Critical, 1 Moderate.**

- W6-M1 (MODERATE): el flujo productivo no entrega la migración current de M1.7/M1.12;
  `migracion_transforms` fija `capitulo_id=""` sin derivar y `002` no está cableado, de modo
  que un `M` v2 current queda `RECOVERY_REQUIRED` en lugar de migrar a v3 current con el
  capítulo derivado. `002` en sí es sound (dominio M1.7, idempotente, backup exacto).
- SOUND: I-M1 load-bearing, mismo efecto, un writer, par atómico, crash A/B/C/D coherentes,
  L3/L4/L5 preservados, fixtures legado intactos, W5 sin regresión, quality green.
- **NO corrections made.**
- Corregir W6-M1 y re-verificar antes de commit.

**Y PARA.**
