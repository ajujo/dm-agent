# VERIFICACIÓN SOL W2 — R1-06
## Adopción legacy + entry point administrativo + selector

- **Rol:** reviewer adversarial de W2.
- **Modelo:** GPT-5.6 Sol (thinking high).
- **Contexto:** fresco.
- **Modo:** REVIEW ONLY. 0 ediciones de producto, 0 ediciones de tests, 0 staging, 0 commits.
- **Base de implementación:** `59c81ebd5ca926525dcebb2d8e70b2f8d1497cb0`.
- **Autoridad primaria:** PLAN R1-06 congelado `doc/plans/2026-10-01-r1-06-…md` (§5.3/§5.4/§5.4.1/§5.7/§6/§7.1/§8) + `ADJUDICACION-R1-06.md` D1-D7/C-1/R-1/R-2 + `PLAN-FREEZE-R1-06.md`.
- **Veredicto:** **R1-06 W2 SOL REVIEW APROBADA — 0 Critical / 0 Moderate.** READY TO COMMIT W2.

---

## 0 — PREFLIGHT

| chequeo | comando | resultado |
|---|---|---|
| HEAD | `git rev-parse HEAD` | `59c81ebd5ca926525dcebb2d8e70b2f8d1497cb0` ✅ |
| branch | `git branch --show-current` | `main` ✅ |
| staged | `git diff --cached --stat` | vacío (0 staged) ✅ |
| W2 dirty | `git status --short` | sólo paths esperados + evidencia `?? .scratch/r1-06-impl/w2/` ✅ |

Paths W2 reales:

```
 M src/dm_agent/cli.py
 M tests/test_auditoria_rutas_mutacion.py
?? src/dm_agent/estado/adopcion_legacy.py
?? src/dm_agent/estado/migracion.py
?? tests/test_migracion_r1_06.py
```

No hay otros archivos de producto/test modificados. El resto de `??` en `git status` son scratch histórico de R1-02/R1-05 y documentación previa, fuera de W2.

## 1 — DIFF BOUNDARY

`git diff --name-status` (tracked) = `M cli.py`, `M tests/test_auditoria_rutas_mutacion.py`. Nuevos = `adopcion_legacy.py`, `migracion.py`, `test_migracion_r1_06.py`, `.scratch/r1-06-impl/w2/`.

Ausencias confirmadas (no hay scope creep):

| artefacto | estado |
|---|---|
| `src/dm_agent/esquemas/migracion.py` (journal) | ausente |
| `src/dm_agent/estado/migracion_transforms.py` (W3) | ausente |
| transform `M` / import de `migraciones/001_*` | ausente (`rg migraciones|001_estado|migrar_archivo` → NONE en W2) |
| `estado_partida.json` publication | ausente |
| startup automigration | ausente (`rg estado.migracion|adopcion_legacy src/dm_agent/nucleo/` → NONE) |
| retirada de fallbacks / `--campaña_activa` | ausente |
| `arranque.py`, `bucle.py`, `transicion.py`, `gestor.py`, `seleccion.py`, `backup.py`, `migracion_deteccion.py` | no modificados (R1-05/W0/W1 intactos) |

## 2 — PLAN VS IMPLEMENTATION (W2.a / W2.b / W2.c)

Comparación literal contra el PLAN §8 W2 (no contra el prompt de wave).

### W2.a — identidad/adopción legacy (`estado/adopcion_legacy.py`)

| PLAN §8 W2 / §5.4 | implementación | veredicto |
|---|---|---|
| capability admin, **no** writer; delega en `GestorEstado.escribir_meta_por_texto` | `adopcion_legacy.py:286` llama al writer único; no importa `_escribir_json_atomico` ni define `escribir_*` | PASS |
| exige backup `VERIFIED` | `_exigir_backup_verificado` (`:158`) exige `completo`+`verificado` y **re-verifica físicamente** | PASS |
| campos sólo demostrables `id`/`nombre`/`creado_en`/`version_schema` | `derivar_campaña` §5.4.1; `creado_en` = `min(timestamp)` atribuible o fail-closed | PASS |
| idempotente: bytes idénticos ⇒ no-op; distintos ⇒ fail-closed | `resultado_si_ya_registrada` (`:190`) + rama de conflicto en `adoptar_campaña_legacy` | PASS |
| 0 eventos / `eventos.jsonl` byte-idéntico | no toca `eventos.jsonl`; tests de bytes/size/sha256 y ausencia | PASS |
| sólo L3; `U` bloquea; mixed/unknown/corrupt no adoptan | `adoptar_campaña_legacy` gates + gate `U` previo en el orquestador | PASS |

### W2.b — entry point administrativo (`cli.py` + `estado/migracion.py`)

| PLAN §7.1 | implementación | veredicto |
|---|---|---|
| `dm-agent migrar-storage --campaña <id>` por identidad | `_crear_parser_migrar_storage` / `_main_migrar_storage` | PASS |
| no depende de resolver/registro/selector/`campaña_activa` | `main()` despacha en `cli.py:152` **antes** del parser normal y de `SesionInteractiva` | PASS |
| sin target: enumera read-only y no muta | `enumerar_legacy` sólo L3; lista y retorna 0 | PASS |
| `--dry-run` sólo clasifica | retorna antes de backup/adopción | PASS |
| `--todas` | itera ids explícitos; no autoselecciona (`permitir_selector_s0=not multi`) | PASS |
| validación id: simple, no `..`/absoluto/symlink | `_validar_campana_id` (W1) + `is_symlink` en el diagnóstico | PASS |
| errores tipados + exit code | catch de `ErrorMigracion/ErrorDeteccion/ErrorAdopcion/ErrorBackup` → exit 2 | PASS |

### W2.c — selector (§5.3)

| PLAN §5.3 | implementación | veredicto |
|---|---|---|
| S0/S1/S2/S3 representables | `clasificar_selector` (`migracion.py:79`) | PASS |
| `--campaña` explícito es el objetivo; no lo elige el selector | `migrar_campaña_legacy(campaign_id)` | PASS |
| no reescribe el selector por defecto; sólo `--seleccionar` o S0 | `_publicar_selector` (`:111`) | PASS |
| `campaña_activa` nunca autoridad | no se lee en ningún punto | PASS |
| S2/S3 + `--seleccionar` ⇒ fail-closed antes de mutar | precheck en `migrar_campaña_legacy`; error tipado | PASS |
| publicación atómica/idempotente por `guardar_seleccion_de_campaña` | reutiliza writer R1-04 | PASS |
| backup del selector antes de reemplazo | `_respaldar_selector` en `_backups/_selector/<ts>/` | PASS |
| migrar A no cambia el selector de B/C/D | test de aislamiento | PASS |

Sin features de W3-W7 adelantadas.

## 3 — DEVIACIÓN DECLARADA: journal / `esquemas/migracion.py`

**Adjudicación: (A) no hay contradicción que deje W2 incompleta. PASS con explicación.**

Evidencia literal del PLAN congelado:

- §8 **W2** lista `estado/migracion.py` como «(orquestador + **journal**)», `esquemas/migracion.py` como *New file* y «Salida: `meta.json` v1 durable + **journal**».
- §7.1 (flujo del entry point) escribe el orden: «detección read-only (W1) → backup verificado (W0) → adopción administrativa (§5.4) → transforms/reconciliación (W3) → **journal (W5)** → resultado».
- §8 **W5** tiene por objetivo «Migración interrumpida + reanudación idempotente + mixed-schema», con `estado/migracion.py` (journal) como owner y §5.5/§5.6 dedicadas a la adjudicación física y crash windows.

Conclusión: el PLAN se contradice internamente entre la lista de artefactos de W2 (§8) y la asignación semántica explícita de §7.1/§8-W5. La implementación siguió §7.1. La ausencia de journal **no deja W2 funcionalmente incompleta**: el DoD de W2 (4 campañas registradas, 0 eventos, reaplicar ⇒ 0 cambios, selector §5.3, writer único) se cumple; la idempotencia se logra por comparación física byte a byte, no por `migracion_id`. La durabilidad de crash-windows y la reanudación son de W5 por título y owner. Es un **defecto del texto del PLAN**, no un gap de implementación. Se registra como `L-1` (abajo).

## 4 — ADJUDICACIÓN S0-S5 (state machine §5.3)

**Resultado: W2 ownership COMPLETE.** `clasificar_selector` implementa S0/S1/S2/S3, que son los **estados físicos del artefacto**.

S4 y S5 **no son estados almacenados** sino relaciones de precedencia, y W2 las cubre:

- **S4** («explícita distinta del selector»): el PLAN §5.3 fija «la explícita identifica el objetivo; el selector no se reescribe salvo selección explícita». Es exactamente el comportamiento de `migrar_campaña_legacy` (target = argumento) + `_publicar_selector` (no reescribe salvo `--seleccionar`). Cubierto por `test_w2c_selector_current_not_overwritten`.
- **S5** («current + `campaña_activa` distinta: gana S1»): W2 **no lee** `campaña_activa` en ningún punto; S1 nunca es sobreescrito por ella. Cubierto por `test_w2c_campana_activa_no_autoridad`.

La retirada definitiva de `campaña_activa` del runtime es W6 (PLAN §8 W6), no W2. No hay casos S4/S5 pendientes que W2 deba implementar.

## 5-9 — BACKUP, IDENTIDAD Y TOCTOU

- **Backup before mutation (PROVEN por control flow, no por solo test):** `migrar_campaña_legacy` ordena `diagnóstico → gate U → idempotencia → precheck selector → crear_backup (:244) → re-diagnóstico (:253) → adoptar (:260)`. La mutación de `meta.json` vive en `adopcion_legacy.py:286` y está precedida por `_exigir_backup_verificado` (`:158`). No existe camino a `escribir_meta_por_texto` sin backup VERIFIED.
- **Backup state requerido: `VERIFIED` (CORRECT).** PLAN §6: «Un backup sin `VERIFIED` no autoriza mutación». `RESTORABLE` es del contrato de consumo (W0/W5), no la precondición de W2. W2 exige VERIFIED y no RESTORABLE. Correcto.
- **Backup identity (BOUND):** `_exigir_backup_verificado` exige `manifest.campaign_id == campaign_id` y re-verifica el directorio derivado de `manifest.migracion_id`, comprobando además que el manifest real releído declare la misma campaña. `campaign_id` no es informativo.
- **Backup physical re-verify (SAFE):** probe P1 — se creó un backup VERIFIED y se tampereó una copia **después** de `crear_backup` y **antes** de adoptar; resultado `ErrorBackupNoVerificado`, 0 `meta.json`. No se confía en el flag cacheado; `verificar_backup` recomputa hashes.
- **TOCTOU source (SAFE dentro del modelo S1):** tras `crear_backup` se re-ejecuta `diagnosticar_storage` y se aborta si cambia clase/`U`. El PLAN §6 declara la migración single-process y exclusiva (modelo S1), y la detección source-entre-inventario-y-verificación vive en W0. No se observó fallo de precondición evadido.

## 10-11 — PENDING U / U EDGE

- **Pending U BLOCKS.** El gate `diagnostico.tiene_u` precede a idempotencia, backup y adopción. Probe P2: `turno_pendiente.json` con JSON inválido se sigue detectando (`tiene_u=True`, clase `None`/unknown) ⇒ `ErrorPendienteU`, 0 meta. Probe P4: meta ya idéntica + `U` posterior ⇒ exit 2, sin mutación. W2 no recupera, no borra, no interpreta la `U`.
- **U inválida/corrupta no se degrada a «no pending»:** `tiene_u = _es_fichero_regular(...)` no parsea el contenido; cualquier fichero presente bloquea. Correcto.

## 12-16 — WRITERS, G-E1, G-L, CAPABILITY BOUNDARY

- **Single physical meta writer (SINGLE):** `adopcion_legacy` y `estado/migracion.py` no llaman a `_escribir_json_atomico`; delegan en `GestorEstado.escribir_meta_por_texto` (`gestor.py:304`). El CLI no escribe meta.
- **G-E1 (PRESERVED):** `_escritores_sin_evento_por_escritor() == {"meta.json": {"escribir_meta_por_texto"}, …}` (test verde). La tabla `_ESCRITORES_SIN_EVENTO` no cambió.
- **`PRIMITIVOS_ATOMICOS` no ampliado:** la lista (en `tests/test_auditoria_rutas_mutacion.py:68`) no fue tocada por el diff.
- **G-L (NARROW):** `AUTORIZADOS_A_ESCRIBIR` pasa de 2 a 3 módulos añadiendo exactamente `estado/adopcion_legacy.py` (autorización del PLAN §5.4, R-1). No hay directorio, wildcard, tool de gameplay ni CLI genérica. El universal derivado del árbol reconoce el nuevo caller. Sensibilidad verificada: insertar un caller no autorizado sigue siendo detectable por G-L (negros existentes verdes).
- **Capability boundary:** `rg` de `adopcion_legacy|migrar_campaña_legacy` en `src/` sólo aparece en `cli.py`, `migracion.py`, `adopcion_legacy.py`. `nucleo/` y `herramientas/` no lo importan. No puede alcanzarse desde gameplay normal ni desde el tool registry.

## 17-19 — ZERO EVENT / FABRICACIÓN

- `adopcion_legacy` no toca `eventos.jsonl`; no usa `guardar_campaña` ni apenda nada.
- **Events BYTE-IDENTICAL:** `test_w2a_zero_event_bytes_size_sha256` compara `(read_bytes, size, sha256)`; `test_w2a_zero_event_absent_stays_absent` cubre ausencia. Sensibilidad S3 ejecutada: insertar un `open(..., "a").write()` durante la adopción ⇒ test **RED**. La guarda protege bytes, no un contador parseado.
- No existe `campaña_creada` administrativo.

## 20-24 — SCHEMA, campaign_id, nombre, creado_en

- **`Campaña` REAL:** `derivar_campaña` construye sólo `id`, `nombre`, `creado_en`, `version_schema=1`; `extra="forbid"`, `version_schema` validado =1. Sin bump inventado.
- **campaign_id:** el meta se construye con el `id` del target explícito; probe/§21: `--campaña A` con `B` legacy deja `B` byte-idéntica.
- **nombre = id** (ADMIN, §5.4.1), sin heurística human-friendly.
- **`creado_en` SAFE:** `derivar_creado_en` (`:120`) usa `min(timestamp)` físicamente atribuible (`narrativa/entradas.jsonl` con `campaña_id`, `eventos.jsonl` con `datos.campaña_id`) y lo interpreta con `datetime.fromisoformat` exigiendo zona. **No usa `now()`, `mtime` ni `ctime`.** Semántica lower-bound conservada.
- **created_en NEGATIVE:** fixture sin evidencia atribuible ⇒ `ErrorCreadoEnNoDerivable`, 0 meta (test verde). No hay fallback a current time.
- `migracion.py:103` usa `datetime.now(UTC)` **sólo** para nombrar el directorio de backup del selector; no es autoridad de `meta.json`.

## 25-29 — IDEMPOTENCE / CONFLICT / CRASH DE ESCRITURA

- **Idempotence SOUND:** segundo intento de una adopción completada ⇒ `ya_registrada=True`, meta bytes idénticos, eventos idénticos, **sin nuevo backup**. Probe de crash después de backup: retry crea un `migracion_id` nuevo sin destruir el backup previo (ambos VERIFIED). Sin retención inventada.
- **Exact expected meta:** bytes coincidentes ⇒ no-op (política del PLAN §5.4).
- **Conflicting meta ⇒ fail-closed:** `ErrorMetaConflicto`, sin overwrite (test verde).
- **Corrupt meta:** `_leer_registro` marca corrupto ⇒ L8 ⇒ no L3 ⇒ rechazo; y si el fichero existe e ilegible, `resultado_si_ya_registrada` lanza `ErrorMetaConflicto`. No hay reparación por existencia de backup.
- **Meta write failure:** probe/test: el writer lanza ⇒ 0 selector, meta ausente, eventos intactos. Retry idempotente. Estado físico interpretable.

## 30-36 — CLI ORDER / REACHABILITY / TARGET / PATH / UX

- **CLI command order:** `main()` (`cli.py:152`) despacha `migrar-storage` antes de `argparse` normal y de `SesionInteractiva`; no hay `resolver_campaña`/`validar_registrada`/listado current previo.
- **CLI legacy reachability (REACHABLE):** probe E2E sobre tmp storage legacy sin meta: exit 0 y meta creada. Sensibilidad §32 ejecutada: insertar `validar_registrada` antes del flujo admin ⇒ `test_w2b_cli_reaches_unregistered_legacy` **RED**; restaurada.
- **Explicit target only / no heuristics:** el target es siempre el argumento; probe P5 (`A` inexistente, `B` presente ⇒ exit 2, `B` intacta); `campaña_activa`/selector/orden de directorio no influyen (test).
- **Path safety:** `../evil`, `..`, absoluto y separadores rechazados por `_validar_campana_id` (exit 2). Symlink de campaña rechazado (`diagnosticar_storage` → `ErrorCampanaInexistente`, probe P3).
- **Error UX:** pending U / unknown / corrupt / mixed / backup failure / id inválido ⇒ exit 2 con mensaje contractual (sin traza cruda) para los casos listados.

## 37-47 — SELECTOR (§5.3) Y ORDEN

- **Selector owner:** reutiliza `guardar_seleccion_de_campaña` (R1-04); no hay segundo writer de `seleccion_campana.json`. `_respaldar_selector` copia a `_backups/_selector/`.
- **G-S (PRESERVED):** el artefacto se escribe sólo por el writer; los 6 ficheros de guarda dan 141 passed.
- **S1 current A + adoptar B:** A permanece A; B se adopta sin cambiar el selector (test). Con `--seleccionar`, se hace backup y se publica B.
- **S0 absent:** publica la campaña adoptada (regla 2 del PLAN). `--todas` no autoselecciona.
- **S2 corrupto:** sin `--seleccionar` no bloquea y no se toca; con `--seleccionar` fail-closed antes de mutar.
- **S3 dangling:** no se rescata; sin `--seleccionar` no se toca; si apunta al target adoptado pasa a S1 **sin reescribir** (semántica prevista).
- **Meta → selector order SAFE:** `_publicar_selector` se llama tras `adoptar_campaña_legacy` y tras verificar `meta_path.is_file()`. Sensibilidad §44 ejecutada: mover `_publicar_selector` antes del backup ⇒ `test_w2c_meta_before_selector` **RED**; restaurada.
- **Crash windows INTERPRETABLE:** tras backup sin meta ⇒ legacy intacta, backup VERIFIED, 0 meta, selector ausente; retry seguro. Tras meta sin selector ⇒ meta confirmada, selector ausente, retry idempotente que publica el selector. Fallo del writer selector tras meta ⇒ meta persiste y retry idempotente.

## 48-56 — NO M / NO TRANSFORM / NO HISTORY / NO STARTUP / W1 INTEGRATION / L3

- **M NOT CREATED:** no aparece `estado_partida.json` (test).
- **M TRANSFORM ABSENT:** no hay import de `migraciones/001_*` ni `migrar_archivo` (grep NONE).
- **NO HISTORY RECONCILIATION:** no se derivan turno/escena/personaje/sesión/fronteras.
- **NO STARTUP AUTOMIGRATION:** `nucleo/` no importa `migracion`/`adopcion_legacy`.
- **W1 INTEGRATION:** W2 consume `diagnosticar_storage`; no duplica clasificador; adoptable = L3 exactamente.
- **L3 ADOPTION / L8/unknown/mixed:** sólo L3 muta; corrupción/unknown/mixed ⇒ fail-closed. El umbrella L8 de W1 no se adopta por un flag `migrable`.
- **Real storage read-only probe (UNTOUCHED):** las 4 campañas reales clasifican L3, `tiene_u=False`, sin corrupt/mixed/unknown, y **todas** tienen `creado_en` derivable:

```
campana_bench_a  L3  creado_en=2026-06-22T16:39:54.855112+00:00
campana_demo     L3  creado_en=2026-06-20T17:25:08.776261+00:00
campana_qa_turno L3  creado_en=2026-06-21T15:28:13.738995+00:00
campana_tyr      L3  creado_en=2026-06-20T08:19:48.473605+00:00
selector: S0 ausente
```

`TREE UNCHANGED: True`; 49 ficheros; **0** `meta.json`; **0** `M`; selector ausente. **No se ejecutó `migrar-storage` sobre storage real.**

## 57-58 — BACKUP FAILURE / REUSE

- **Failure cleanness:** ENOSPC simulado ⇒ 0 meta, 0 selector, eventos sin diff.
- **Reuse:** retry no destruye backups previos ni aplica retención.

## 59-62 — REAL STORAGE / SENSITIVITIES / TEST QUALITY / GAP OWNERSHIP

- Real storage: ver arriba.
- **Sensibilidades ejecutadas y restauradas:**

| sensibilidad | test | resultado |
|---|---|---|
| skip backup verification | `test_w2a_backup_not_verified_blocks` | **RED** |
| direct meta write (bypass writer) | `test_w2a_meta_written_by_single_writer` | **RED** |
| append event | `test_w2a_zero_event_bytes_size_sha256` | **RED** |
| registered-only CLI resolver | `test_w2b_cli_reaches_unregistered_legacy` | **RED** |
| selector before meta | `test_w2c_meta_before_selector` | **RED** |

Restauración verificada con `diff -q`; `test_migracion_r1_06.py` vuelve a 39 passed tras restaurar. 0 mutación residual.

- **Test quality:** los 39 tests espían el writer real y ejecutan el original; comprueban comportamiento/orden físico (backup presente al escribir meta, meta presente al escribir selector), no implementación vacua. La guarda zero-event protege bytes, no conteo parseado.
- **Gap ownership W2:** G1 (registro L3), G9 (aislamiento cross-campaña, W2/W5) y G13 (entry point + mensaje, W2/W4/W7) cubiertos; G11 cubre la parte de idempotencia de W2 (el marcador/journal queda W5). No se adelantó cobertura de W3+.

## 63-69 — REGRESIONES Y QUALITY

Comandos reales (entorno `rpg`, Python 3.11.14):

| gate | comando | resultado |
|---|---|---|
| W0 | `pytest tests/test_backup_r1_06.py` | **23 passed** ✅ |
| W1 | `pytest tests/test_migracion_deteccion_r1_06.py` | **38 passed** ✅ |
| W2 focal | `pytest tests/test_migracion_r1_06.py` | **39 passed** ✅ |
| guards (6 ficheros) | `test_auditoria_biblioteca_aventura / dialecto_schema / guards_r1_05 / rutas_mutacion / supresion / writers_directos` | **141 passed** ✅ |
| CLI/resolver + startup | `test_campana_resolver / campanas_enumeracion / bootstrap / bootstrap_abort / arranque_precedencia / e2e_crash_matrix` | **97 passed** ✅ |
| selección + guards extra | `test_seleccion_estado / writers_directos / guards_r1_05 / supresion / seleccion_esquema` | **82 passed** ✅ |
| full suite | `pytest -q` | **3450 passed in 259.41s** ✅ |
| ruff check | `ruff check src tests` | All checks passed ✅ |
| ruff format | `ruff format --check src tests` | 279 files already formatted ✅ |
| mypy | `mypy src/dm_agent` | Success: no issues found (95 files) ✅ |

**QUALITY: GREEN.** Nota: el «Abrir (279 / 95)» de la verificación de Pi corresponde a *279 ficheros ya formateados* y *95 ficheros type-chequeados*, es decir GREEN, no un pendiente.

## 70-72 — HYGIENE, R1-05, IMPLEMENTABILIDAD W3

- **Diff hygiene:** sin debug prints en producto (los `print` de `cli.py` son output contractual), sin TODO/FIXME load-bearing, sin ids reales hardcodeados (`rg campana_*` en producto → NONE), sin `mtime`/`now()` como autoridad, allowlist estrecha, sin writer accidental, sin artefactos W3+.
- **R1-05 FROZEN:** `arranque.py`, `bucle.py`, `transicion.py`, `seleccion.py`, `gestor.py`, `backup.py`, `migracion_deteccion.py` no modificados; C2-LITE/`TurnoPendiente`/proofs/effect ownership/`ConfirmedEventAnchor` intactos.
- **W3 implementability:** W3 puede añadir transforms + reconciliación por evidencia sobre el orquestador `migracion.py` sin rediseñar el gate de backup, el entry point, la adopción de meta ni el comportamiento de selector. W5 añadirá el journal de forma aditiva. Sin rediseño estructural inmediato.

---

## FINDINGS

### Critical: 0

### Moderate: 0

### LOW (no bloqueantes)

- **L-1 — Contradicción interna del PLAN (texto, no implementación).** `doc/plans/…r1-06…md` §8 W2 lista journal/`esquemas/migracion.py` como salida de W2, mientras §7.1 asigna «journal (W5)» y §8 W5 lo posee. La implementación sigue §7.1. Recomendación: erratum del PLAN para que §8 W2 no liste el journal como artefacto entregable; no afecta al DoD de W2.
- **L-2 — `--todas --seleccionar` termina con el selector en la última campaña enumerada.** Comportamiento explícito por `--seleccionar`, pero ambiguo. Sin impacto en la operación por campaña explícita. Documentar o prohibir la combinación si se quiere UX más estrecha.
- **L-3 — `--storage` acepta una raíz arbitraria.** Es una affordance de test/administración sobre una CLI de confianza; el `--campaña` sí está confinado (`_validar_campana_id` + anti-symlink). No rompe el boundary de capability.
- **L-4 — `adoptar_campaña_legacy` confía en el `DiagnosticoStorage` recibido.** Sólo es alcanzable por el orquestador admin y tests; éste pasa el diagnóstico fresco. Defensa-en-profundidad posible (re-diagnosticar dentro de la capability) pero no requerida por el contrato congelado.
- **L-5 — `creado_en` se deriva de la fuente viva en el momento de la adopción, no del manifest de backup.** Dentro del modelo S1 (single-process, sin writer concurrente) no hay ventana. Si en el futuro se levanta S1, re-verificar fuente vs backup antes de publicar.

---

## CLOSURE TABLE

```
W2 SCOPE:                          PASS
PLAN DEVIATION:                    ADJUDICATED
W2.a:                              PASS
W2.b:                              PASS
W2.c:                              PASS
S0-S5:                             COMPLETE FOR W2
BACKUP REQUIRED STATE:             CORRECT (VERIFIED)
BACKUP BEFORE MUTATION:            PROVEN
BACKUP IDENTITY:                   BOUND
TOCTOU:                            SAFE (S1)
PENDING U:                         BLOCKS
META WRITER:                       SINGLE
PHYSICAL WRITER:                   escribir_meta_por_texto
G-E1:                              PRESERVED
G-L:                               NARROW
G-S:                               PRESERVED
EVENTS:                            BYTE-IDENTICAL
created_en:                        SAFE
IDEMPOTENCE:                       SOUND
CLI LEGACY:                        REACHABLE
CLI TARGET:                        EXPLICIT
SELECTOR:                          PLAN-CONFORMANT
META→SELECTOR ORDER:               SAFE
CRASH WINDOWS:                     INTERPRETABLE
M:                                 NOT CREATED
M TRANSFORM:                       ABSENT
JOURNAL:                           PLAN-CONFORMANT (W5)
STARTUP AUTOMIGRATION:             ABSENT
REAL STORAGE:                      UNTOUCHED
W0:                                23 PASS
W1:                                38 PASS
W2:                                39 PASS
FULL:                              3450 PASS
QUALITY:                           GREEN
R1-05:                             FROZEN
W3-W7:                             ABSENT
STAGED:                            0
```

---

## APROBACIÓN

Se cumplen todas las condiciones del approval bar: 0 Critical, 0 Moderate, desviación adjudicada, ownership S0-S5 resuelto, backup VERIFIED correcto y anterior a toda mutación, identidad ligada, `U` bloquea, writer físico único, G-E1/G-S preservados, G-L estrecha, eventos byte-idénticos, `creado_en` seguro, idempotencia sólida, CLI alcanza legacy no registrada, target explícito, orden meta→selector seguro, crash windows interpretables, sin `M`, sin scope W3+, storage real intacto, suite completa verde y quality explícitamente verde.

```
R1-06 W2 SOL REVIEW APROBADA
0 Critical
0 Moderate
PLAN DEVIATION:      ADJUDICATED
W2.a:                PASS
W2.b:                PASS
W2.c:                PASS
S0-S5:               W2 OWNERSHIP COMPLETE
BACKUP REQUIRED STATE: VERIFIED
BACKUP BEFORE MUTATION: PROVEN
BACKUP IDENTITY:     BOUND
TOCTOU:              SAFE
PENDING U:           BLOCKS
META WRITER:         SINGLE
PHYSICAL WRITER:     escribir_meta_por_texto
G-E1:                PRESERVED
G-L:                 NARROW
G-S:                 PRESERVED
EVENTS:              BYTE-IDENTICAL
created_en:          SAFE
IDEMPOTENCE:         SOUND
CLI LEGACY:          REACHABLE
CLI TARGET:          EXPLICIT
SELECTOR:            PLAN-CONFORMANT
META→SELECTOR:       ORDER SAFE
CRASH WINDOWS:       INTERPRETABLE
M:                   NOT CREATED
M TRANSFORM:         NOT IMPLEMENTED
JOURNAL:             PLAN-CONFORMANT (W5)
STARTUP AUTOMIGRATION: NOT IMPLEMENTED
REAL STORAGE:        UNTOUCHED
W0:                  23 passed
W1:                  38 passed
W2:                  39 passed
FULL:                3450 passed
QUALITY:             GREEN
R1-05:               FROZEN
W3-W7:               NOT IMPLEMENTED
READY TO COMMIT W2.

NO product edits.
Y PARA.
```
