# VERIFICACIÓN SOL W3 — CLOSURE (M-1 / M-2) — R1-06

> **Review final adversarial de cierre.** SÓLO review: no se corrige producto, no se modifican
> tests, no se stagea, no se commitea. Este documento es la **única** creación.
>
> Modelo: GPT-5.6 Sol · thinking high · contexto fresco · sin fallback.
> Base: `84e917a05a2a1c40cafab9b61388769b636e2d8b` (`main`).
> Review roja histórica preservada intacta: `VERIFICACION-SOL-W3.md`
> (`sha256 c436fd77533cc74da56f830b8928a1a7207f9325471ea818c19a7764a617f301`).
> Corrección auditada: `CORRECCION-W3-M1-M2.md`.

---

## VEREDICTO

```
M-1: CLOSED  (PASS)
M-2: CLOSED  (PASS)

0 Critical
0 Moderate
0 nuevos findings
```

**W3-I1 = A PRESERVADO** · `FORMA_V2_NULL` = AUTHORIZED TRANSFORM SEMANTICS · L3 fail-closed.
**R1-06 W3: CERRADA** en lo que respecta a M-1/M-2 y a las propiedades load-bearing de W3.

La review roja histórica (`VERIFICACION-SOL-W3.md`) **no** se edita ni se reinterpreta: sus 2
Moderate quedan formalmente **cerrados** por esta ronda.

---

## 0 — PREFLIGHT

```
git rev-parse HEAD        -> 84e917a05a2a1c40cafab9b61388769b636e2d8b   ✔
git branch --show-current -> main                                        ✔
git diff --cached --stat  -> (vacío)                                     ✔ 0 staged
```

Tracked modificado (esperado): `scripts/r1_05/escenarios_commit.py`,
`scripts/r1_05/escenarios_w13.py`, `src/dm_agent/estado/gestor.py`,
`tests/test_auditoria_rutas_mutacion.py`.
Untracked W3: `src/dm_agent/estado/migracion_transforms.py`,
`tests/test_migracion_transforms_r1_06.py`, `.scratch/r1-06-impl/w3/`.
**0 W4+** (sin `arranque`/`bucle`/journal/fallbacks en el diff).

---

## 1 — M-1: pending-U bypass — CLOSED

### Finding original (rojo histórico)

`transformar_estado_legacy` usaba `DiagnosticoStorage.tiene_u` —parámetro inyectable— como
autoridad del gate D6. Un objeto stale/forjado con `tiene_u=False` permitía publicar `M` con
`turno_pendiente.json` presente. Reproducido en `VERIFICACION-SOL-W3.md` §M-1.

### Corrección auditada

- Helper `_exigir_sin_u_pendiente(raiz, campaign_id)` (`migracion_transforms.py:459`) que
  **re-deriva del disco** con el resolutor canónico R1-05 `arranque.ruta_u`
  (importado en `:54`, usado en `:469`).
- **Sin parser alternativo**: no deserializa `TurnoPendiente`, no llama a `validar_U`, no recupera,
  no borra ni modifica `U`. Sólo pregunta «¿hay estado `U` que impida migrar?».
- Cualquier presencia física bloquea, válida o corrupta: `ruta.exists() or ruta.is_symlink()`.
- Doble revalidación: temprana (`:511`, antes de idempotencia/evidencia) y **final** (`:587`),
  tras la verificación de backup y el re-chequeo TOCTOU, inmediatamente antes del punto de no
  retorno (la escritura). La autoridad es el estado físico en el momento de mutar.
- `diagnostico.tiene_u` **deja de leerse** en el producto (sólo aparece en docstrings). El
  parámetro `diagnostico` sigue usándose sólo para `clase` (etiqueta de backup) y `corrupto`
  (que no es bypass de publicación: `ev.m_corrupto` es independiente y un v2/v1 inválido bloquea
  por adjudicación).

### Evidencia adversarial ejecutada (probes sobre `tmp_path`)

Con `diagnostico = replace(diagnosticar_storage(...), tiene_u=False)` forjado, para cada forma
física de `U`:

| forma física de `turno_pendiente.json` | resultado | M |
|---|---|---|
| fichero JSON arbitrario | `ErrorPendienteU` | v1 (intacto) |
| JSON malformado (`no-es-json`) | `ErrorPendienteU` | v1 |
| symlink colgante | `ErrorPendienteU` | v1 |
| directorio con ese nombre | `ErrorPendienteU` | v1 |
| symlink a fichero existente | `ErrorPendienteU` | v1 |
| **ausente (control)** | `PUBLICADO` | v2 |

U no se muta (byte-idéntica). El control demuestra que la revalidación no bloquea un transform
válido.

### Tests permanentes

`tests/test_migracion_transforms_r1_06.py`: `test_m1_forged_diagnostico_false_blocks` (`:607`),
`test_m1_stale_diagnostico_blocks` (`:626`), `test_m1_invalid_u_fails_closed` (`:640`),
`test_m1_no_u_does_not_block` (`:653`). No son tautológicos: reproducen el probe exacto del rojo
histórico (M-1A) y el escenario stale (M-1B).

### Sensibilidad

Neutralizando `_exigir_sin_u_pendiente` (⇒ `return`) y volviendo a confiar sólo en el flag: **4
RED** (`test_pending_u_blocks` + los 3 tests M-1). Restaurado (`sha256`/`diff` idénticos), 0
mutación residual. Es decir, el test **muerde** si se reintroduce el bypass.

### Chequeo de orden/ventana

El gate final (`:587`) precede a `GestorEstado(...).escribir_estado_partida_por_texto` (`:590`).
Una `U` que aparezca entre ambas revalidaciones (sólo posible fuera del modelo S1, que prohíbe
writers concurrentes) queda cubierta por el gate final. Bajo S1, la autoridad física en el punto
de mutación es correcta.

**M-1: CLOSED.**

---

## 2 — M-2: publicación de `M` sin `fsync_dir` — CLOSED

### Finding original (rojo histórico)

W3 publicaba por `GestorEstado.escribir_estado_partida_por_texto` → `_escribir_json_atomico`
(`tmp + fsync(fichero) + replace`, **sin** `fsync_dir(parent)`), contra PLAN §8-W3 M-5 y su
sensitivity «quitar `fsync_dir` ⇒ rojo». El probe de Sol veía `fsync_dir` sólo para los
directorios de backup.

### Corrección auditada

- `gestor.py:33`: `from dm_agent.estado.io import _escribir_json_atomico, fsync_dir`.
- `escribir_estado_partida_por_texto` (`gestor.py:296`) ejecuta el orden exacto:
  `write tmp → fsync(tmp/file) → os.replace → fsync_dir(destino.parent)` (`:309`).
- `destino.parent` es el **padre real de `estado_partida.json`**, i.e.
  `storage/campañas/<campaign_id>/`, distinto de los `_backups/<c>/<id>/` (que usa el namespace
  propio del módulo `backup`).
- Cambio **estrecho al owner**: no se toca globalmente `_escribir_json_atomico` (fichas, meta,
  combate, selección, aventura intactos); no se pone `fsync_dir` en `migracion_transforms.py`
  (W3 no se convierte en owner de durabilidad).
- Sin cambios de payload, serialización, ownership, semántica de eventos ni fronteras.
- Error semantics: si el `replace` tuvo éxito y `fsync_dir` falla, el `OSError` se **propaga**; no
  hay éxito durable declarado ni rollback destructivo.

### Evidencia adversarial ejecutada

- **Target:** con spy sobre `gestor.fsync_dir`, la publicación W3 real registra
  `campañas/C` (no sólo `_backups/...`).
- **Order:** en el momento de `fsync_dir(campañas/C)` el `estado_partida.json` ya es
  `version_schema=2` ⇒ el `replace` ocurrió antes. Medido: `[('fsync_dir', '<tmp>/campañas/C', 2)]`.
- **Failure:** `fsync_dir` → `OSError` ⇒ `transformar_estado_legacy` propaga `OSError` (no
  `PUBLICADO`); `eventos.jsonl` byte-idéntico; estado físico documentado (M ya en v2 por el
  `replace` previo).
- **False positive de backup:** el spy está en el namespace de `gestor`; los `fsync_dir` de backup
  viven en `backup`, así que no contaminan la aserción. Si la publicación no fsync-ea el padre, el
  spy queda vacío y el test cae RED.

### Tests permanentes

`test_m2_fsync_dir_targets_campaign_parent` (`:665`), `test_m2_replace_precedes_fsync_dir`
(`:686`), `test_m2_fsync_dir_failure_does_not_report_success` (`:706`).

### Sensibilidad

Eliminando temporalmente `fsync_dir(destino.parent)` del writer: **3 RED** (los 3 tests M-2).
Restaurado (`sha256`/`diff` idénticos), 0 mutación residual.

**M-2: CLOSED.**

---

## 3 — Regresión R1-05 provocada por M-2: instrumento alineado (no finding)

Añadir el `fsync` de directorio del `M` introduce un `os.fsync` adicional dentro de
`CoordinadorUnidad.commit_unidad`. El crash harness de R1-05 cuenta ordinales de `os.fsync`, así
que el `fsync` del append de `C` pasa de `#5` a `#6`.

Revisión adversarial:
- La secuencia con el fix es `#4 temp de M, #5 dir de M, #6 append de C`; el kernel NK14 ya exigía
  `fsync_dir` para `M` («R1-05 lo introduce sólo para `U` y `M`»). El harness estaba desalineado con
  el código; la corrección lo alinea. **No** cambia semántica de eventos/ownership/fronteras.
- `escenarios_commit.py` y `escenarios_w13.py`: `despues_c` `objetivo 5 → 6` con comentario.
  `antes_m`/`despues_m` (ordinales de `os.replace`) no cambian.
- Los tests de crash **no** son tautológicos: asertan estado post-crash. `despues_c` exige
  `M.turno == 1`, evento `C` presente y parseable, `evento_confirmado_id` casando, y recuperación
  sin segundo `C` (`test_crash_despues_c_deja_target`, `test_recovery_target_no_duplica_evento`,
  `test_w13_n7_normal_commit_after_c`).
- Regresión: `tests/test_commit_crash.py` + `tests/test_e2e_crash_matrix.py` = **33 passed**.

No es un cambio de R1-05 (sólo el instrumento de inyección), y queda registrado en el diff.

---

## 4 — W3-I1 = A preservado

Spot-check ejecutado sobre el árbol corregido:

- **L3 (sin `M`):** `RECOVERY_REQUIRED`, **13 bloqueantes**, 0 `M` creado.
- **`M` v1:** `PUBLICADO`; las 7 fronteras con clase única `FORMA_V2_NULL`.

`FORMA_V2_NULL` sigue siendo **semántica de transformación autorizada** (NK14.1 + `001` referenciado
por el PLAN §8-W3), **no** `PROVEN_NULL` histórico ni default genérico. `PROVEN_NULL ≠ UNKNOWN`,
all-or-nothing (14/15 bloquea), `CONFLICT` fail-closed, validadores R1-05 intactos. Las 4 campañas
reales siguen `RECOVERY_REQUIRED` (2 publicables / 13 `UNKNOWN`). **No se reabre la adjudicación A.**

---

## 5 — Guard impact

- **G-E1:** `escribir_estado_partida_por_texto` sigue siendo el **único** writer de
  `estado_partida.json`; la derivación por `_escribir_json_atomico` no cambia al añadir `fsync_dir`.
- **G-L:** `estado/migracion_transforms.py` sigue siendo el único caller administrativo nuevo; W3
  no usa el primitivo atómico ni `guardar_estado_partida`/`guardar_campaña`.
- `PRIMITIVOS_ATOMICOS` sin cambios; `fsync_dir` no entra en ese conjunto.
- Guards (6 ficheros): **141 passed**.

---

## 6 — Gates (counts reales, árbol final)

| gate | resultado |
|---|---|
| W0 `tests/test_backup_r1_06.py` | **23 passed** |
| W1 `tests/test_migracion_deteccion_r1_06.py` | **38 passed** |
| W2 `tests/test_migracion_r1_06.py` | **39 passed** |
| W3 `tests/test_migracion_transforms_r1_06.py` | **44 passed** |
| R1-05 crash (`test_commit_crash` + `test_e2e_crash_matrix`) | **33 passed** |
| R1-05 writer/durabilidad (`test_io_durable` + `test_campaña_gestor`) | **35 passed** |
| guards (6 ficheros) | **141 passed** |
| full `pytest -q` | **3494 passed** (270.49 s) |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 311 files already formatted |
| `mypy src/dm_agent` | Success (96 files) |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |

Real storage: fingerprint `99179dc9ff9bacaac90ce4c4f9a18105126756c470abe743d6f29abbcb988305`
(49 files) **before == after**; 0 `meta.json`, 0 `M`, 0 selector. **UNTOUCHED.**

---

## 7 — Riesgos residuales (LOW, fuera de M-1/M-2)

- **L-1 (LOW):** `diagnostico.corrupto` sigue siendo un booleano inyectable. No es bypass de
  publicación (un v1/v2 inválido bloquea por adjudicación y `ev.m_corrupto` se computa del disco),
  pero un valor forjado sólo cambia `UNDECIDABLE` por `RECOVERY_REQUIRED`. No bloqueante.
- **L-2 (LOW):** el nuevo `fsync_dir` propaga `OSError` dentro de `commit_unidad` de R1-05 (M
  escrito, sin append de `C`). Es el comportamiento contractual de M-2 («no declarar éxito
  durable»); la adjudicación de ese residuo corresponde a W5. No bloqueante.
- **W-1/W-2/W-3** de la review original siguen LOW/tracked sin efecto contractual.

---

## CLOSURE TABLE

```
W3 SCOPE:                 PASS (sin W4+)
M-1 pending-U bypass:     CLOSED
  PHYSICAL REVALIDATION:  YES (arranque.ruta_u, early + late)
  FORGED DIAGNOSTIC:      SAFE (probe: ErrorPendienteU)
  STALE DIAGNOSTIC:       SAFE (probe: ErrorPendienteU)
  INVALID/SYMLINK/DIR U:  FAIL-CLOSED (probe)
  U MUTATED:              NO
  SENSITIVITY:            4 RED (restaurado)
M-2 missing fsync_dir:    CLOSED
  WRITER:                 GestorEstado.escribir_estado_partida_por_texto (único)
  FSYNC_DIR TARGET:       campañas/<c> (probe)
  FSYNC_DIR ORDER:        after replace (probe: M==v2 en fsync_dir)
  FSYNC_DIR FAILURE:      OSError propagado, no éxito (probe)
  FALSE POSITIVE BACKUP:  NO (namespace propio)
  SENSITIVITY:            3 RED (restaurado)
R1-05 crash instrument:   ALIGNED (ordinal 5→6; 33 passed)
W3-I1:                    ADJUDICATED A PRESERVED
FORMA_V2_NULL:            AUTHORIZED TRANSFORM SEMANTICS
§5.7:                     EXACT (15/15)
FRONTIERS:                7/7
PROVEN NULL ≠ UNKNOWN:    YES
UNKNOWN / CONFLICT:       FAIL-CLOSED
14/15:                    BLOCKED
DEFAULT FABRICATION:      BLOCKED
CANDIDATE:                ALL-OR-NOTHING
R1-05 SEMANTICS:          REUSED / INTACT
M WRITER:                 SINGLE
G-L:                      NARROW
BACKUP:                   SOUND
TOCTOU:                   SAFE
EVENTS:                   BYTE-IDENTICAL
V1 PREIMAGE:              PROTECTED
IDEMPOTENCE:              SOUND
REAL STORAGE:             UNTOUCHED
W0/W1/W2/W3:              23 / 38 / 39 / 44 PASS
R1-05 CRASH:              33 PASS
FULL:                     3494 PASS
QUALITY:                  GREEN
STAGED:                   0
COMMIT:                   NONE
```

---

## RESULTADO FINAL

```
R1-06 W3 SOL CLOSURE REVIEW
APROBADA

0 Critical
0 Moderate
M-1: CLOSED
M-2: CLOSED
W3-I1: ADJUDICATED A PRESERVED
R1-05: FROZEN (instrumento de crash alineado, sin cambio semántico)
REAL STORAGE: UNTOUCHED
W4-W7: NOT IMPLEMENTED
STAGED: 0
COMMIT: NONE

READY TO COMMIT W3.
```

**NO se corrige. NO se stagea. NO se commitea.** Review roja histórica preservada.
