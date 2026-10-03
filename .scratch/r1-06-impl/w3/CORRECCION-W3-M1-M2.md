# CORRECCIÓN W3 — M-1 (pending-U) + M-2 (fsync_dir) — R1-06

> Ronda de corrección 1 de W3, cerrando los **2 Moderate** de
> `.scratch/r1-06-impl/w3/VERIFICACION-SOL-W3.md` (histórica, NO editada).
> Base `84e917a05a2a1c40cafab9b61388769b636e2d8b`. W0/W1/W2 CLOSED. R1-05 FROZEN.
> **W3-I1 = A preservado** (ADJUDICATED A, CONFORME). No se amplía scope. No W4+. 0 staged, 0 commit.

---

## 1. Resultado

```
M-1: CLOSED   (pending-U revalidado FÍSICAMENTE)
M-2: CLOSED   (M publication: file fsync + replace + dir fsync)
W3-I1 = A preservado
```

| propiedad | antes | después |
|---|---|---|
| `diagnostico.tiene_u=False` forjado + U real | publica M v2 | `ErrorPendienteU`, M intacto |
| diagnóstico stale (sin U) + U creada después | publica M v2 | `ErrorPendienteU`, M intacto |
| U física inválida/corrupta | bloqueaba sólo si el diagnóstico lo decía | fail-closed físico |
| `fsync_dir` del padre de `estado_partida.json` | ausente | presente, tras el `replace` |
| fallo de `fsync_dir` | n/a | propaga `OSError`; no declara éxito durable |

---

## 2. M-1 — pending-U bypass

### Root cause

`transformar_estado_legacy` consultaba `DiagnosticoStorage.tiene_u` (parámetro
`diagnostico` inyectable por el caller) como autoridad del gate D6. Un objeto stale/forjado con
`tiene_u=False` permitía publicar `M` con una `turno_pendiente.json` presente en disco.

### Corrección

- Helper nuevo `_exigir_sin_u_pendiente(raiz, campaign_id)` en
  `src/dm_agent/estado/migracion_transforms.py:459`.
- **Revalida físicamente** con el resolutor canónico de ruta de R1-05
  `arranque.ruta_u` (`:54`, `:469`). No parsea, no recupera, no borra, no modifica `U`.
  Cualquier presencia física (fichero **o** symlink, válida o corrupta) ⇒ `ErrorPendienteU`.
  Una U inválida es fail-closed, nunca «no hay U».
- Se invoca **dos** veces: temprano (`:511`, antes de la idempotencia/evidencia) y en la
  **revalidación final** (`:587`), después del backup y del re-chequeo TOCTOU, inmediatamente
  antes del punto de no retorno (la escritura). La autoridad es el disco en el momento de mutar.
- No se redefine semántica de `U` (pending/admissible/recoverable): W3 sólo pregunta si existe
  estado que impide migrar. La ownership de recuperación sigue en R1-05/W4.

### No duplicate semantics

Se reutiliza `arranque.ruta_u` (R1-05). No hay parser alternativo de `TurnoPendiente`. W3 no
llama a `validar_U` ni a `recuperar_unidad`: sólo detecta presencia.

### Tests (nuevos)

| test | escenario | aserción |
|---|---|---|
| `test_m1_forged_diagnostico_false_blocks` | U real + `replace(diag, tiene_u=False)` | `ErrorPendienteU`, M byte-idéntico (v1), U byte-idéntica |
| `test_m1_stale_diagnostico_blocks` | diagnóstico sin U → crear U → invocar con el viejo | `ErrorPendienteU`, M intacto |
| `test_m1_invalid_u_fails_closed` | U malformada + diag forjado false | `ErrorPendienteU`, M intacto |
| `test_m1_no_u_does_not_block` | sin U | `PUBLICADO` (control) |

### Sensibilidad M-1 (medida)

Neutralizada la revalidación física (`_exigir_sin_u_pendiente` ⇒ `return`) y vuelto a confiar sólo
en el flag: **4 RED** — `test_pending_u_blocks`, `test_m1_forged_diagnostico_false_blocks`,
`test_m1_stale_diagnostico_blocks`, `test_m1_invalid_u_fails_closed`. Restaurado
(`sha256` pre/post idéntico), `diff -q` OK, 0 mutación residual.

---

## 3. M-2 — `M` publication sin `fsync_dir`

### Root cause

`migracion_transforms` publicaba por `GestorEstado.escribir_estado_partida_por_texto` →
`_escribir_json_atomico`, que hace `tmp + fsync(fichero) + replace` **sin** `fsync_dir(parent)`.
El PLAN §8-W3 M-5 exige `tmp + fsync + replace + fsync_dir`; su sensitivity «quitar `fsync_dir` ⇒
rojo» no era satisfacible.

### Corrección (owner más estrecho)

- `src/dm_agent/estado/gestor.py`: `from dm_agent.estado.io import _escribir_json_atomico, fsync_dir`
  (`:33`).
- `GestorEstado.escribir_estado_partida_por_texto` (`:296`) ahora ejecuta, en este orden exacto:

  ```
  write tmp  →  fsync(tmp/file)  →  os.replace(tmp, destino)  →  fsync_dir(destino.parent)  →  success
  ```

  (`fsync_dir(destino.parent)` en `:309`, tras `_escribir_json_atomico` en `:308`).

- `fsync_dir` es del padre real de `estado_partida.json`, es decir
  `storage/campañas/<campaign_id>/`. Se distingue de los `fsync_dir` de `_backups/<c>/<id>/`
  (que usa el módulo `backup`, namespace propio).
- **No** se modifica globalmente `_escribir_json_atomico` (afecta a fichas, meta, combate,
  selección, aventura). El cambio es estrecho al writer de `estado_partida.json`.
- **No** se pone `fsync_dir` en `migracion_transforms.py`: W3 no se convierte en owner de
  durabilidad física. El writer único sigue siendo
  `GestorEstado.escribir_estado_partida_por_texto`; G-E1 y G-L intactos.
- **Sin cambios** de payload, serialización (`model_dump_json(indent=2)`), ownership, semántica de
  eventos ni fronteras. Monotónicamente más durable.

### Error semantics

Si el `replace` tiene éxito y el `fsync_dir` falla, el `OSError` de `fsync_dir` **se propaga**: la
operación no reporta éxito durable. No hay rollback destructivo del nuevo `M` (el estado físico
puede existir en v2 pero sin durabilidad confirmada; W5 adjudicará crash/interruption). Backup y
eventos intactos.

### Tests (nuevos)

| test | aserción |
|---|---|
| `test_m2_fsync_dir_targets_campaign_parent` | el spy sobre el `fsync_dir` de `gestor` ve `campañas/<c>` (no sólo backups) |
| `test_m2_replace_precedes_fsync_dir` | en el `fsync_dir` del padre, el `M` ya es v2 (el `replace` ocurrió antes) |
| `test_m2_fsync_dir_failure_does_not_report_success` | `fsync_dir` → `OSError` ⇒ `pytest.raises(OSError)`; eventos intactos; estado físico documentado |

`M-2D` (sólo `fsync_dir` de backup): cubierto porque el spy es sobre el namespace de `gestor`; si
la publicación no fsync-ea el padre, `test_m2_fsync_dir_targets_campaign_parent` falla (es la
sensitivity de abajo).

### Sensibilidad M-2 (medida)

Eliminado temporalmente `fsync_dir(destino.parent)` del writer: **3 RED** —
`test_m2_fsync_dir_targets_campaign_parent`, `test_m2_replace_precedes_fsync_dir`,
`test_m2_fsync_dir_failure_does_not_report_success`. Restaurado (`sha256` pre/post idéntico),
`diff -q` OK, 0 mutación residual.

---

## 4. Regresión R1-05 provocada por M-2 (y su alineación)

Añadir el `fsync` de directorio del `M` introduce un `os.fsync` adicional dentro de
`CoordinadorUnidad.commit_unidad`. El crash harness de R1-05 (W13/W5) **cuenta ordinales de
`os.fsync`** para inyectar el crash en una frontera atómica. Al añadir `#5 dir de M`, el `fsync`
del append de `C` pasa de ordinal **5 a 6**.

**No** es un cambio de semántica de eventos ni de R1-05: es la alineación del instrumento con la
secuencia durable que el kernel NK14 ya exigía para `M` («R1-05 lo introduce sólo para `U` y `M`»).
Cambios mínimos:

- `scripts/r1_05/escenarios_commit.py`: `despues_c` `objetivo=5 → 6` (+ comentario de la secuencia
  `#4 temp M, #5 dir M, #6 append C`).
- `scripts/r1_05/escenarios_w13.py`: `commit_despues_c` `objetivo=5 → 6`.

Verificación: `pytest -q tests/test_commit_crash.py tests/test_e2e_crash_matrix.py` ⇒ **33 passed**.
`antes_m`/`despues_m` (ordinales de `os.replace`) no cambian.

---

## 5. W3-I1 = A preservado

No se toca la adjudicación de Sol ni la semántica de `FORMA_V2_NULL`:

- `FORMA_V2_NULL` sigue siendo **AUTHORIZED TRANSFORM SEMANTICS** para `M` v1→v2 (NK14.1 + 001
  referenciado por el PLAN §8-W3): `null = UNKNOWN`, no valor histórico afirmado.
- **No** es `PROVEN_NULL` histórico ni default genérico.
- L3 (sin `M`) sigue sin beneficiarse de `FORMA_V2_NULL`: `campaña_id` + `version_schema`
  publicables, 13 `UNKNOWN` ⇒ `RECOVERY_REQUIRED`.
- `PROVEN_NULL ≠ UNKNOWN`, all-or-nothing, 14/15 blocked, CONFLICT fail-closed, R1-05 validators:
  intactos.
- Las 4 campañas reales siguen `RECOVERY_REQUIRED` con su evidencia real (2/13).

---

## 6. Guard impact

- **G-E1** (universo de escritores): `escribir_estado_partida_por_texto` sigue siendo el **único**
  writer de `estado_partida.json`; la derivación por `_escribir_json_atomico` no cambia por añadir
  `fsync_dir`. `test_ge1_*` verde.
- **G-L**: `estado/migracion_transforms.py` sigue siendo el único caller administrativo nuevo; W3
  no usa el primitivo atómico ni `guardar_estado_partida`/`guardar_campaña`. `test_auditoria_rutas_mutacion` **70 passed**.
- `PRIMITIVOS_ATOMICOS` sin cambios; `fsync_dir` no entra en ese conjunto.
- Resto de guards: writers directos 8, guards R1-05 25, supresión 29, dialecto 7, biblioteca
  aventura 2 ⇒ **141 passed**.

---

## 7. Diff final

```
 M scripts/r1_05/escenarios_commit.py     (M-2: ordinal fsync 5→6, instrumento)
 M scripts/r1_05/escenarios_w13.py        (M-2: ordinal fsync 5→6, instrumento)
 M src/dm_agent/estado/gestor.py          (M-2: fsync_dir del padre del M)
 M tests/test_auditoria_rutas_mutacion.py (W3 G-L, ya en W3)
?? src/dm_agent/estado/migracion_transforms.py   (M-1: revalidación física de U)
?? tests/test_migracion_transforms_r1_06.py      (M-1+M-2: +7 tests)
?? .scratch/r1-06-impl/w3/                        (evidencia)
```

0 staged. 0 commit. Sin W4+. Sin cambios en `nucleo/`, `esquemas/`, journal, fallbacks.

---

## 8. Gates (counts reales)

| gate | resultado |
|---|---|
| W0 `tests/test_backup_r1_06.py` | **23 passed** |
| W1 `tests/test_migracion_deteccion_r1_06.py` | **38 passed** |
| W2 `tests/test_migracion_r1_06.py` | **39 passed** |
| W3 `tests/test_migracion_transforms_r1_06.py` | **44 passed** (37+7) |
| R1-05 crash `test_commit_crash.py` + `test_e2e_crash_matrix.py` | **33 passed** |
| `test_io_durable.py` + `test_campaña_gestor.py` | (incluidos en full) |
| guards (6 ficheros) | **141 passed** |
| full `pytest -q` | **3494 passed** (267.38 s) |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 311 files already formatted |
| `mypy src/dm_agent` | Success (96 files) |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |

Storage real read-only: fingerprint
`99179dc9ff9bacaac90ce4c4f9a18105126756c470abe743d6f29abbcb988305` (49 files) **before == after**.
0 `meta.json`, 0 `M`, 0 selector.

---

## 9. Self-check

```
M-1: CLOSED
FORGED diagnostico.tiene_u=False + REAL U: BLOCKED            (test_m1_forged_diagnostico_false_blocks)
STALE DIAGNOSTIC: BLOCKED                                     (test_m1_stale_diagnostico_blocks)
INVALID U: FAIL-CLOSED                                        (test_m1_invalid_u_fails_closed)
U MUTATED: NO                                                 (byte-idéntica)
M-2: CLOSED
FSYNC_DIR CAMPAIGN PARENT: YES                                (test_m2_fsync_dir_targets_campaign_parent)
AFTER REPLACE: YES                                            (test_m2_replace_precedes_fsync_dir)
FSYNC_DIR FAILURE RETURNS SUCCESS: NO                         (test_m2_fsync_dir_failure_does_not_report_success)
BACKUP FSYNC FALSE POSITIVE: NO                               (spy sobre namespace de gestor)
M WRITER: STILL SINGLE                                        (G-E1/G-L verdes)
W3-I1: A PRESERVED
FORMA_V2_NULL: TRANSFORM-ONLY
L3: UNCHANGED / FAIL-CLOSED
REAL STORAGE: UNTOUCHED
W4-W7: ABSENT
STAGED: 0
```

**STATUS: READY FOR SOL W3 CLOSURE REVIEW.**
