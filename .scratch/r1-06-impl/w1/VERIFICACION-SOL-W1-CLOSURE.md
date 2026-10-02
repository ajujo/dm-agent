# VERIFICACIÓN SOL — R1-06 W1 CLOSURE (M-1..M-4)

> Cierre final de W1 sobre la corrección M1-M4. **MODO: CLOSURE REVIEW ONLY.** No se
> corrigió producto, no se modificaron tests, no hubo staging ni commit. Único artefacto
> creado: `.scratch/r1-06-impl/w1/VERIFICACION-SOL-W1-CLOSURE.md`.
>
> Modelo: GPT-5.6 Sol (thinking high), contexto fresco, sin fallback.

---

## 0. Preflight

```
$ git rev-parse HEAD
2c003c758513540f832f7a1ee24717e49d4f5459          # == base declarada
$ git branch --show-current
main
$ git diff --cached --stat
(vacío)                                              # 0 staged
$ git diff --name-status
(vacío)                                              # 0 tracked modificados
```

Dirty solo en paths W1 esperados: `src/dm_agent/estado/migracion_deteccion.py`,
`tests/test_migracion_deteccion_r1_06.py`, `.scratch/r1-06-impl/w1/`.
`tests/_r1_06_harness.py` sin modificar. **Preflight OK.**

## 1. Review histórica intacta

`.scratch/r1-06-impl/w1/VERIFICACION-SOL-W1.md` conserva su veredicto **RECHAZADA (ROJO)**,
**0 Critical / 4 Moderate / 2 Low**; mtime previo a esta ronda y contenido no reescrito.
**No editada.**

## 2–5. M-1 — fronteras

- `_fronteras_todas_null` usa `CAMPOS_FRONTERA_V2` importada de `esquemas/estado.py`; no
  queda lista manual (`_FRONTERAS_OFFSET` eliminada).
- `CAMPOS_FRONTERA_V2` **contiene exactamente las 7 fronteras reales** (verificado contra
  los campos del schema): `sesion_bytes_confirmados`, `sesion_prefix_sha256`,
  `evento_confirmado_id`, `eventos_byte_offset`, `eventos_prefix_sha256`,
  `narrativa_bytes_confirmados`, `narrativa_prefix_sha256` (count=7).
- **Empírico:** `M` v2 válido con `eventos_byte_offset=0` + `eventos_prefix_sha256` y el
  resto a `null` ⇒ `clase=None`, `mixed_schema=True`, `migrable=False`. **No L5.**
- **Tabla 7/7:** `model_construct` all-null ⇒ helper `True`; cada uno de los 7 campos a
  no-null ⇒ helper `False`. `fields that failed to break all-null: []`.
- **Mutación:** volver al tuple parcial (`evento_confirmado_id`) ⇒
  `test_m1_eventos_byte_offset_no_null_no_es_l5` **1 failed**; restaurado ⇒ verde.
  Producto idéntico al baseline pre-mutación (`diff -q` OK).

## 6–10. M-2 — selector

- `_estado_selector` solo devuelve `S1_CURRENT` si: selector válido (S2 si corrupto/symlink),
  target directorio no-symlink, **y** `_leer_registro(...)` verdadero (registro real,
  `Campaña` válida e `id == directorio`). No basta `is_dir()`.
- **Empírico:** target legacy existente sin `meta.json` ⇒ `S3_DANGLING`; target registrado
  ⇒ `S1_CURRENT`; target inexistente ⇒ `S3_DANGLING`; selector corrupto ⇒ `S2_CORRUPTO`.
- Sin rescate heurístico (`campaña_activa`/`mtime`/otro directorio).
- **Mutación:** eliminar el bloque de registro y devolver `CURRENT` tras `is_dir()` ⇒
  `test_m2_selector_target_existente_sin_registro_es_dangling` **1 failed**; restaurado ⇒ verde.

## 11–16. M-3 — symlink evidence

- `_hay_symlink_en_evidencia` recorre `dir_campana` con `os.walk(followlinks=False)` y
  detecta cualquier symlink (fichero o directorio) sin seguirlo. Si hay symlink,
  `diagnosticar_storage` fail-closa (`L8`, `corrupto=True`, `migrable=False`) y **no**
  consulta `es_storage_nuevo_bootstrapeable`/`_hay_historia`.
- Defensa en profundidad en `_leer_blog_bytes`, `_leer_registro`, `_leer_m_cruda`,
  `_es_fichero_regular` (U), loops de sesiones y `_hay_backup_de_campana`.
- **Empírico:**
  - `A/eventos.jsonl -> B/eventos.jsonl` ⇒ A `clase=L8`, `corrupto=True` (no L3).
  - `A/meta.json -> B/meta.json` ⇒ A `clase=L8`, `registro_corrupto=True` (no L0/current).
  - symlink interno ⇒ `clase=L8`, `corrupto=True`.
  - fingerprint A+B before/after **idéntico**; el symlink sigue existiendo; B permanece L3.
- **Mutación:** neutralizar `symlink_evidencia=False` ⇒
  `test_m3_symlink_eventos_no_es_evidencia` **1 failed**; restaurado ⇒ verde.

## 17–21. M-4 — L6 (`campaña_activa`)

- `DiagnosticoStorage.campaña_activa_legacy: str | None` (dimensión ortogonal; no nueva
  `ClaseStorage`). Param keyword-only opcional `campaña_activa`; el caller lo aporta.
- **Empírico:**
  - L3 sin `campaña_activa` ⇒ `clase=L3`, `L6=None`.
  - L3 con `campaña_activa="campana_demo"` ⇒ `clase=L3`, `L6='campana_demo'`.
  - `S1_CURRENT` + `campaña_activa="otra"` ⇒ `sel=S1_CURRENT`, `L6='otra'` (no override).
  - Diagnosticar A con `campaña_activa='B'` ⇒ `campana_id='A'`, `clase=L3` (target no cambia).
  - `campaña_activa` no rescata selector dangling (`test_m4_..._no_rescata_selector_dangling`).
- **Mutación:** forzar `campaña_activa_legacy=None` ⇒
  `test_m4_l3_con_campaña_activa_l6_true` **1 failed**; restaurado ⇒ verde.

## 22–23. Pureza / read-only

- `git diff --name-status` vacío (producto/tests untracked, sin modificación tracked); el
  producto restaurado coincide byte a byte con el baseline pre-mutación.
- Audit estático del owner module: **0** coincidencias de
  `mkdir|touch|write*|open(w)|replace|rename|unlink|fsync|backup|escribir_|guardar_|
  shutil.copy|rmtree`. Sin `001`/transform/journal/writer. Sin `mtime`/`Sesion.ultima`.

## 24–27. Spot checks CURRENT / UNKNOWN / CORRUPT / MIXED / L9 / L8

- **CURRENT sound:** `test_l1_current_clean` + `test_sensitivity_current_requires_evidencia`
  (borrar `M` ⇒ deja de ser L1). M-1..M-4 no aflojan L1.
- **UNKNOWN fail-closed:** `test_unknown_*`.
- **CORRUPT distinct:** `test_l8_*`.
- **MIXED fail-closed:** `test_unknown_m_v2_sin_registro_es_mixed`.
- **L9:** M1-M4 no amplían la inferencia; `_hay_backup_de_campana` solo se consulta con
  `clase is None and not corrupto`, y ahora además ignora backups symlink. **L-1 sigue LOW
  TRACKED (owner W5).**
- **L8:** L-2 sin nueva pérdida de información load-bearing. **L-2 sigue LOW TRACKED.**

## 28. Real storage (read-only)

`campana_bench_a`, `campana_demo`, `campana_qa_turno`, `campana_tyr` ⇒ **4× L3**,
`L6='campana_demo'` (de `config/proyecto.json`), `sel=S0_AUSENTE`, `migrable=True`.
`TREE UNCHANGED: True` (49 ficheros). El valor L6 es **evidencia**, no autoridad de selección.

## 29–33. Gates

```
pytest -q tests/test_backup_r1_06.py                 -> 23 passed
pytest -q tests/test_migracion_deteccion_r1_06.py    -> 38 passed
audit guards (6 ficheros)                            -> 141 passed
pytest -q                                            -> 3411 passed in 258.31s
ruff check src tests                                 -> All checks passed!
ruff format --check src tests                        -> 276 files already formatted
mypy src/dm_agent                                    -> Success: no issues found (93 files)
check_perfil / check_linea_base                      -> ✓ / ✓
```

## 34–35. Boundaries

- **W2-W7 ausente:** `estado/migracion.py`, `estado/adopcion_legacy.py`,
  `esquemas/migracion.py`, `estado/migracion_transforms.py`, `estado/migracion_journal.py`
  no existen; sin `migrar-storage`/selector publication/M transform/startup/journal.
- **R1-05 frozen:** sin cambios en `TurnoPendiente`, C2-LITE, effect ownership, proofs,
  `ConfirmedEventAnchor`. W1 solo detecta/informa.

---

## CLOSURE TABLE

```
M-1:                     CLOSED
FRONTIERS:               7/7
M-1 SENSITIVITY:         RED
M-2:                     CLOSED
S1 CURRENT:              REGISTERED ONLY
LEGACY TARGET:           NOT CURRENT
M-2 SENSITIVITY:         RED
M-3:                     CLOSED
SYMLINK EVIDENCE:        BLOCKED
CROSS-CAMPAIGN:          ISOLATED
M-3 SENSITIVITY:         RED
M-4:                     CLOSED
L6:                      SURFACED
campaña_activa:          NON-AUTHORITATIVE
M-4 SENSITIVITY:         RED
READ-ONLY:               PROVEN
CURRENT:                 SOUND
UNKNOWN:                 FAIL-CLOSED
CORRUPT:                 DISTINCT
MIXED:                   FAIL-CLOSED
L-1:                     LOW TRACKED
L-2:                     LOW TRACKED
REAL STORAGE:            UNTOUCHED
W0:                      23 PASS
W1:                      38 PASS
FULL:                    3411 PASS
QUALITY:                 GREEN
R1-05:                   FROZEN
W2-W7:                   ABSENT
STAGED:                  0
```

## FINDINGS

**Ninguno.** 0 Critical, 0 Moderate. L-1/L-2 permanecen LOW TRACKED sin nueva evidencia
que justifique subirlos. No se detecta scope creep, write path, heurística histórica,
regresión W0 ni reinterpretación de L0-L9.

---

## VEREDICTO

**R1-06 W1 CLOSURE REVIEW — APROBADA (VERDE).**

- 0 Critical / 0 Moderate.
- M-1 CLOSED · fronteras 7/7 (schema) · sensibilidad RED.
- M-2 CLOSED · S1 solo con target registrado · legacy no current · sensibilidad RED.
- M-3 CLOSED · symlink evidence bloqueado · cross-campaña aislado · sensibilidad RED.
- M-4 CLOSED · L6 surfaceado · `campaña_activa` no autoritativa · sensibilidad RED.
- READ-ONLY proven · CURRENT sound · UNKNOWN/CORRUPT/MIXED preservados.
- L-1/L-2 LOW TRACKED · real storage untouched · W0 23 · W1 38 · full 3411 · quality GREEN
  · R1-05 frozen · W2-W7 absent · staged 0.

**W1: APPROVED — READY TO COMMIT W1.**

NO product edits. Y PARA.
