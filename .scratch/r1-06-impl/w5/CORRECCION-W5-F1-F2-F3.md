# CORRECCIÓN W5 F1-F2-F3 — R1-06

> Corrección quirúrgica de los 3 Moderate del `VERIFICACION-SOL-W5.md` (rechazo, ronda 1).
> **No** nuevas features, **no** refactor general, **no** W6/W7, **no** PLAN RISK pristine L3,
> **no** corrección oportunista del LOW F4. Base:
> `41530f2753056b8272fb10b6071b2396c6dc1e04` (`main`, W0-W4 CLOSED, W5 uncommitted).
> **No commit, no stage.**

---

## 1. Diff de la corrección

```
M  src/dm_agent/estado/migracion.py          (matriz closed-world + F2 + F3; +141 líneas netas)
?? scripts/r1_06/escenarios_w5.py            (crash point CW2 real)
?? tests/test_migracion_interrumpida_r1_06.py (+9 tests, +6 filas de matriz)
?? .scratch/r1-06-impl/w5/CORRECCION-W5-F1-F2-F3.md
```

`io.py`, `arranque.py`, `esquemas/migracion.py`, `cli.py` **sin tocar**. Sin W6/W7. Sin retirada de
fallbacks.

---

## 2. F1 — Matriz closed-world (root cause)

### Root cause

`adjudicar_migracion` era una cadena `if/elif` con un **catch-all** final:

```python
return _res(  # pragma: no cover - cubierto por igualdad de enum
    OutcomeMigracion.UNDECIDABLE,
    f"combinación de fase no prevista: {journal.fase}",
)
```

`RECONCILIANDO`/`APLICADO` sólo aparecían dentro de un `in (ADOPTADO, RECONCILIANDO, APLICADO)`.
Eliminarlas de ese tuple las hacía caer al catch-all `UNDECIDABLE` y la suite seguía verde: la
matriz no era exacta ni exhaustiva y el default enmascaraba la ausencia.

### Corrección

`src/dm_agent/estado/migracion.py`:

- Cada fase §5.2 tiene un **adjudicador explícito** en una estructura closed-world:

```python
_ADJUDICADORES: dict[FaseMigracion, Callable[[_Adjudicacion], AdjudicacionMigracion]] = {
    FaseMigracion.AUSENTE: _adj_ausente,
    FaseMigracion.DETECTADO: _adj_detectado,
    FaseMigracion.BACKUP_PENDIENTE: _adj_backup_pendiente,
    FaseMigracion.BACKUP_VERIFICADO: _adj_backup_verificado,
    FaseMigracion.ADOPTANDO: _adj_adoptando,
    FaseMigracion.ADOPTADO: _adj_adoptado,
    FaseMigracion.RECONCILIANDO: _adj_reconciliando,
    FaseMigracion.APLICADO: _adj_aplicado,
    FaseMigracion.PUBLICADO: _adj_publicado,
    FaseMigracion.DONE: _adj_done,
    FaseMigracion.FALLIDO_UNDECIDABLE: _adj_fallido,
}

assert frozenset(_ADJUDICADORES) == frozenset(FaseMigracion), (
    "matriz de adjudicación W5 incompleta: falta una fase normativa del PLAN §5.2"
)
```

- El dispatch es `return _ADJUDICADORES[journal.fase](contexto)` (indexación directa, **sin
  catch-all**). Una fase sin adjudicador rompe la importación.
- `fases_adjudicadas()` expone la propiedad para el test.
- `AUSENTE` (estado lógico) se adjudica explícitamente como `UNDECIDABLE` fail-closed.
- El default `UNDECIDABLE` para fases normativas **desaparece**.

### Matriz explícita (fase × estado físico → acción exacta)

| fase | backup | meta | acción |
|---|---|---|---|
| AUSENTE (persistida) | — | — | UNDECIDABLE (inválida) |
| DETECTADO | VALID | * | ROLL_FORWARD |
| DETECTADO | INVALID (publicado) | * | RESTORE_REQUIRED |
| DETECTADO | ABSENT/residuo | VALID | **UNDECIDABLE (mixed F3)** |
| DETECTADO | ABSENT/residuo | ABSENT | RESUMABLE |
| BACKUP_PENDIENTE | idem DETECTADO | | idem |
| BACKUP_VERIFICADO | INVALID | * | RESTORE_REQUIRED |
| BACKUP_VERIFICADO | * | INVALID | RESTORE_REQUIRED |
| BACKUP_VERIFICADO | * | VALID | ROLL_FORWARD |
| BACKUP_VERIFICADO | * | ABSENT | RESUMABLE |
| ADOPTANDO | idem BACKUP_VERIFICADO | | idem |
| ADOPTADO | INVALID | * | RESTORE_REQUIRED |
| ADOPTADO | * | INVALID | RESTORE_REQUIRED |
| ADOPTADO | * | no VALID | UNDECIDABLE (journal ahead) |
| ADOPTADO | * | VALID | ROLL_FORWARD |
| RECONCILIANDO | idem ADOPTADO | | idem |
| APLICADO | idem ADOPTADO | | idem |
| PUBLICADO | INVALID | * | RESTORE_REQUIRED |
| PUBLICADO | * | INVALID | RESTORE_REQUIRED |
| PUBLICADO | * | VALID | ROLL_FORWARD |
| PUBLICADO | * | no VALID | RESTORE_REQUIRED |
| DONE | — | VALID | ALREADY_COMPLETE |
| DONE | — | no VALID | UNDECIDABLE |
| FALLIDO_UNDECIDABLE | — | — | UNDECIDABLE (terminal) |

### Tests F1

- `test_f1_fases_normativas_adjudicadas`: `fases_adjudicadas() == frozenset(FaseMigracion)`.
- `test_matriz_tabla_fase_artefacto` ampliado con 6 filas: `ADOPTANDO` (×2), `RECONCILIANDO`
  (×2), `APLICADO` (×2), con acción exacta (ROLL_FORWARD/UNDECIDABLE), no sólo pertenencia a enum.

### Sensibilidades F1 (copia aislada, restaurada)

| mutación | resultado |
|---|---|
| quitar `FaseMigracion.RECONCILIANDO` del dispatch | import/collection **ERROR** (`assert` closed-world) |
| quitar `FaseMigracion.APLICADO` del dispatch | import/collection **ERROR** |
| quitar `RECONCILIANDO` + neutralizar el `assert` | `test_f1_fases_normativas_adjudicadas` **FAILED** |

---

## 3. F2 — CW2 backup parcial

### Shape físico exacto (W0)

`crear_backup` (PLAN §8-W0): `destino.mkdir → files/ → copiar → manifest.json COMPLETE →
manifest.sha256 → verificar → VERIFIED`. Un corte abrupto puede dejar:

- **(a) no committed**: `_backups/<c>/<mid>/files/…` con copias parciales y **sin `manifest.json`**.
  Es la ventana CW2 (`backup parcial = descartable; reintento`).
- **(b) published-invalid**: `manifest.json` presente pero corrupto/tampered/contenido perdido/
  companion ausente/ajeno. **Fail-closed** (no se degrada la seguridad W0).
- **(c) wrong campaign**: manifest de otra campaña ⇒ fail-closed.

### Corrección

`_estado_backup_fisico` distingue por la **presencia del manifest publicado**, no por el fallo de
verificación:

```python
if ruta_manifest.is_symlink():
    return PHYSICALLY_PRESENT_INVALID, ruta
if not ruta_manifest.is_file():
    # Residuo de crear_backup abortado (CW2) sin manifest publicado: ABSENT (descartable).
    return PHYSICALLY_ABSENT, ruta
try:
    manifest = leer_manifest_backup(ruta)
except ErrorBackup:
    return PHYSICALLY_PRESENT_INVALID, ruta   # publicado pero inválido/tampered/ajeno
```

Con el residuo clasificado `ABSENT`, `_asegurar_backup` cae en la rama de creación; `crear_backup`
ya descarta residuos sin manifest (`_descartar_backup_parcial`) y recrea. Adjudicación de
`DETECTADO`/`BACKUP_PENDIENTE` + residuo ⇒ `RESUMABLE`, no `RESTORE_REQUIRED`.

### Tests F2

- `test_f2_residuo_sin_manifest_es_resumable_no_restore`: residuo sin manifest ⇒ `RESUMABLE`;
  resume ⇒ `DONE` con backup committed.
- `test_f2_backup_publicado_fichero_perdido_sigue_invalid`: manifest publicado + fichero perdido ⇒
  `RESTORE_REQUIRED`.
- `test_hardkill_cw2_backup_parcial_resume_recrea`: **crash real** (hard-kill) en el boundary CW2;
  el residuo no committed se adjudica `RESUMABLE` y el retry recrea el backup.
- Cobertura preexistente preservada: `test_physical_outranks_stale_journal_backup_tampered`
  (tampered ⇒ RESTORE_REQUIRED), `test_backup_wrong_campaign_fail_closed` (ajeno ⇒ fail-closed),
  `test_matriz_backup_pendiente_con_backup_valido_roll_forward` (publicado válido ⇒ ROLL_FORWARD).

### Crash point real

`scripts/r1_06/escenarios_w5.py` gana `cw2_backup_parcial`: envuelve
`backup._publicar_manifest` y llama `ctx.ready()` **antes** del primer manifest, sobre
`mig.migrar_campaña_legacy` real. El padre mata (SIGKILL) y el test reanuda con el flujo
productivo. No es fixture sintético.

### Sensibilidad F2

Volver a clasificar el residuo no-manifest como `PHYSICALLY_PRESENT_INVALID` ⇒
3 tests **RED** (`test_f2_residuo_sin_manifest_es_resumable_no_restore`,
`test_f2_f3_residuo_parcial_no_es_preimage`,
`test_hardkill_cw2_backup_parcial_resume_recrea`).

---

## 4. F3 — `meta.json` current sin preimage

### Violación

En `DETECTADO`/`BACKUP_PENDIENTE` la rama sólo miraba `backup`; si era `ABSENT` devolvía
`RESUMABLE`. Con `meta.json` current ya presente, el resume creaba un backup **después** de la
adopción: no demuestra el preimage anterior a la mutación (viola PLAN §5.6 `hay current ⇒
mixed-schema` y D5 pre-migración).

### Corrección

En `_adj_backup_en_curso` (fases previas al backup), tras descartar backup/meta `INVALID`:

```python
if (ctx.meta is PHYSICALLY_PRESENT_VALID
        and ctx.backup is not PHYSICALLY_PRESENT_VALID):
    return UNDECIDABLE  # mixed-schema: no hay backup VERIFIED pre-migración
if ctx.backup is PHYSICALLY_PRESENT_VALID:
    return ROLL_FORWARD
return RESUMABLE
```

No se usa `mtime`/`creado_en`/heurística de provenance: la decisión sale de
`journal + backup verificado + matriz física`. `meta current` con backup preimage `VALID` sigue
`ROLL_FORWARD` (no se falla cerrado todo meta-current).

### Tests F3

- `test_f3_ausente_current_meta_sin_backup_fail_closed`: **sin journal** + current meta + sin
  backup ⇒ `UNDECIDABLE`; `reanudar` falla; 0 mutación.
- `test_f3_detectado_current_meta_sin_backup_fail_closed`: journal `DETECTADO` + current meta +
  sin backup ⇒ `UNDECIDABLE`; **0 backup post-adopción**; 0 rewrite de `meta`.
- `test_f3_legal_w2_w3_interruption_resumable`: backup VERIFIED + meta W2 + journal atrasado
  (`ADOPTANDO`) ⇒ `ROLL_FORWARD` y resume a `DONE` (handoff legítimo intacto).
- `test_f3_current_meta_preimage_backup_roll_forward`: current meta + backup bound ⇒
  `ROLL_FORWARD`.
- `test_f2_f3_residuo_parcial_no_es_preimage`: current meta + **sólo residuo parcial sin manifest**
  ⇒ `UNDECIDABLE` (un residuo CW2 no equivale a preimage verificado).

### Sensibilidad F3

Reintroducir `RESUMABLE` en la rama mixed ⇒ 2 tests **RED**
(`test_f3_detectado_current_meta_sin_backup_fail_closed`,
`test_f2_f3_residuo_parcial_no_es_preimage`).

---

## 5. F4 — TRACKED, sin cambio

`BACKUP_VERIFICADO`/`ADOPTANDO` + `meta` válido + backup **ausente** sigue devolviendo
`ROLL_FORWARD`; el journal puede terminar `DONE` con `backup_verificado=True` y `backup_dir`
inexistente. Reproducido tras la corrección ⇒ **F4 TRACKED LOW, no corregido deliberadamente**
(no estaba en el alcance F1-F3). F1/F2/F3 no lo modifican.

---

## 6. Invariantes preservados

- **PHYSICAL > JOURNAL:** `adjudicar_migracion` sigue leyendo el disco para meta/backup/M antes de
  decidir; el journal sólo declara intención.
- **PHYSICAL AHEAD / NO REPLAY:** `test_physical_ahead_roll_forward_no_replay` y
  `test_resume_idempotente_bytes_estables` verdes (spies 0 llamadas).
- **JOURNAL AHEAD:** `ADOPTADO`/`RECONCILIANDO`/`APLICADO` sin meta ⇒ `UNDECIDABLE`.
- **PENDING U:** `adjudicar_migracion` consulta `U` física primero; `migrar_campaña_legacy` la
  re-chequea. Verdes.
- **W2/W3:** un único writer de `meta.json` (`adoptar_campaña_legacy` reutilizado), `M` vía
  `transformar_estado_legacy` (W3), W3-I1=A intacto.
- **W4-A1=A:** `reconciliar_arranque` sigue read-only; `MIGRATION_REQUIRED` blocking.
- **PRISTINE L3:** sin journal + L3 ⇒ `MIGRATION_REQUIRED`; F2 no lo convierte en interrumpido.
- **Eventos:** byte-idénticos (sin nuevos writers).
- **Aislamiento, symlink, path traversal, single-writer, durabilidad:** sin cambios.

---

## 7. Gates (reales)

| gate | pre-corrección | post-corrección |
|---|---|---|
| W0 `test_backup_r1_06.py` | 23 | **23** |
| W1 `test_migracion_deteccion_r1_06.py` | 38 | **38** |
| W2 `test_migracion_r1_06.py` | 39 | **39** |
| W3 `test_migracion_transforms_r1_06.py` | 44 | **44** |
| W4 `test_arranque_reconciliacion_r1_06.py` | 21 | **21** |
| W5 `test_migracion_interrumpida_r1_06.py` | 56 | **71** |
| `test_arranque_precedencia.py` | 15 | **15** |
| startup/binding (`arranque_precedencia`15 + `arranque_crash`12 + `arranque_producto_e2e`11) | 38 | **38** |
| guards (`auditoria_rutas_mutacion`70 + `auditoria_guards_r1_05`25) | 95 | **95** |
| R1-05 crash (`commit_crash`11 + `e2e_crash_matrix`22) | 33 | **33** |
| R1-05 conformance | 128 | **128** |
| full `pytest -q` | 3571 | **3586** |

`ruff check` ✓ · `ruff format --check` ✓ (315 files) · `mypy` ✓ (97 files) · `check_perfil` ✓ ·
`check_linea_base` ✓.

`storage/` real: 49 ficheros, 0 journals, 0 cambios; 4× L3 pristine ⇒ `MIGRATION_REQUIRED`.
**0 staged.**

---

## 8. Sensibilidades (registro real)

| finding | mutación temporal | resultado |
|---|---|---|
| F1 | quitar `RECONCILIANDO` del dispatch | collection **ERROR** (assert closed-world) |
| F1 | quitar `APLICADO` del dispatch | collection **ERROR** |
| F1 | quitar `RECONCILIANDO` + neutralizar assert | test F1 **RED** |
| F2 | residuo sin manifest → `INVALID` | **3 RED** |
| F3 | mixed → `RESUMABLE` | **2 RED** |

Todas restauradas: `diff -q` limpio contra copia temporal; `git diff --stat` idéntico.
