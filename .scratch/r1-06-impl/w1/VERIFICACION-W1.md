# VERIFICACIÓN W1 — Detección y clasificación read-only (R1-06)

> Implementación W1 **corregida** tras la review Sol (ronda 1, M-1..M-4). **No** commit,
> **no** staging: pendiente de review Sol de cierre. Fuente ejecutiva: PLAN R1-06 congelado
> y `LEGACY-MATRIX-R1-06.md`. Detalle de la corrección:
> `.scratch/r1-06-impl/w1/CORRECCION-W1-M1-M4.md`.

---

## 1. Base

- **W1 IMPLEMENTATION BASE:** `2c003c758513540f832f7a1ee24717e49d4f5459` (W0 CLOSED).
- R1-05 FROZEN. Sin cambios en C2-LITE, `TurnoPendiente`, effect ownership, proofs,
  `ConfirmedEventAnchor`, W13, W14.

## 2. Contrato extraído

Ver `.scratch/r1-06-impl/w1/W1-CONTRACT.md` (PLAN §8 W1 y LEGACY-MATRIX §2).

## 3. Tabla L0-L9 (LEGACY-MATRIX §2) y cobertura W1

| clase | detección W1 | resultado |
|---|---|---|
| L0 fresh | `es_storage_nuevo_bootstrapeable` | `clase=L0` |
| L1 current clean | `admitir_unidad == ADMITIDO` | `clase=L1` |
| L2 current + U | `admitir_unidad == RECUPERAR` (M v2) | `clase=L2` |
| L3 legacy sin meta | no clase A + historia + sin registro | `clase=L3`, migrable |
| L4 M v1 | `version_schema == 1` | `clase=L4`, migrable |
| L5 M v2 null frontiers | **las 7 `CAMPOS_FRONTERA_V2`** a `null` | `clase=L5`, migrable |
| L6 evidencia legacy | selector (S0-S3) **+** `campaña_activa_legacy` (dato observado) | flags ortogonales |
| L7 sesión histórica | `campaña_de_apertura is None` + HISTORIA | flag `sesion_sin_cabecera` |
| L8 historia corrupta | meta/M ilegibles, M v2 no admitido, symlink en evidencia | `clase=L8`, `corrupto` |
| L9 migración interrumpida | W1 no autoritativa (journal = W5) | `interrupted` + `MIXED_SCHEMA` fail-closed |

**Cobertura:** L0-L5 y L8 como `clase`; L6/L7 como flags ortogonales (globales, por eso no
son clase de campaña); L9 detectada provisionalmente por evidencia física y resuelta a
`MIXED_SCHEMA` fail-closed. No se inventan clases nuevas.

## 4. Product paths

- `src/dm_agent/estado/migracion_deteccion.py` (nuevo): `diagnosticar_storage`,
  `DiagnosticoStorage`, `ClaseStorage`, `EstadoSelector`, `ErrorDeteccion`/
  `ErrorCampanaIdInvalido`/`ErrorCampanaInexistente`.
- `diagnosticar_storage(raiz_storage, campana_id, *, campaña_activa=None)`: la evidencia L6
  es opcional y aportada por el caller (W2/W6); W1 no lee `config/proyecto.json`.

Sin modificaciones en módulos existentes (0 tracked modificados).

## 5. Test paths

- `tests/test_migracion_deteccion_r1_06.py` (**38 tests**).
- Harness W0 `tests/_r1_06_harness.py` sin modificar.

## 6. Read-only proof

- **Estático:** grep del owner module por `mkdir|touch|write_text|write_bytes|open(*,'w')|
  replace|unlink|rename|fsync|crear_backup|restaurar_backup|escribir_|guardar_|_escribir|
  shutil.copy|rmtree` ⇒ **0 coincidencias**.
- **Runtime:** fingerprint `(path, size, sha256)` antes/después idéntico, incluida la ruta de
  error y los casos M-3 con symlinks (`test_pureza_arbol_no_cambia`, `test_pureza_error_path`,
  `test_m3_symlink_purity_y_aislamiento`). No se sigue ni se repara ningún symlink.
- El classifier no crea backup ni exige backup VERIFIED: backup es precondición de
  **mutación**, no de observación.

## 7. Fingerprints (evidencia)

- Fixture L3: fingerprint antes == después (todos los tests que clasifican).
- Storage real (probe read-only): 49 ficheros, `TREE UNCHANGED: True`.

## 8. Clasificaciones conocidas (tests)

`test_l0_fresh_current`, `test_l1_current_clean`, `test_l2_current_con_u`,
`test_l3_legacy_dominante`, `test_l4_m_v1`, `test_l5_m_v2_fronteras_null`,
`test_l8_historia_corrupta_e`, `test_l8_m_ilegible`, `test_l8_meta_corrupto`.

## 9. UNKNOWN / CORRUPT / MIXED_SCHEMA

- `test_unknown_campana_vacia` ⇒ `unknown`, `migrable=False`.
- `test_unknown_m_v2_sin_registro_es_mixed` ⇒ `mixed_schema`.
- `test_unknown_m_ausente_con_registro` ⇒ `unknown` (intermedio W2/W3).
- `test_candidato_l9_interrupted_no_current` ⇒ `interrupted` + `mixed_schema`, no current.
- CORRUPT distinto de fresh/legacy: L8 con `corrupto=True`, `migrable=False`.
- M-1: `test_m1_eventos_byte_offset_no_null_no_es_l5` ⇒ no L5 (frontera poblada).
- M-3: symlink en evidencia ⇒ L8 fail-closed, nunca L3/L0.

## 10. Independencia de heurísticas

`test_mtime_no_influye`: cambiar `mtime` no cambia `clase`/flags. El módulo no consulta
`mtime`/`ctime`/`Sesion.ultima`/orden de directorio.

## 11. Cross-campaña y path safety (M-3)

`test_cross_campaign_isolado` (A=L3, B=L0) y `test_m3_symlink_purity_y_aislamiento`: A con
`eventos.jsonl` symlink a B ⇒ A **no** hereda L3 de B (fail-closed L8); B permanece L3 y el
árbol no cambia. `_hay_symlink_en_evidencia` recorre la campaña sin seguir links; los
lectores directos y los loops de sesiones rechazan symlinks.

## 12. Selector / sesión (M-2)

- `test_selector_ausente` (S0), `test_selector_current` (S1 con campaña **registrada**),
  `test_m2_selector_target_existente_sin_registro_es_dangling` (S3), `test_selector_dangling`
  (S3, inexistente), `test_selector_corrupto` (S2).
- `test_selector_corrupto_no_eleva_current_clean`: selector corrupto + current ⇒ `unknown`.
- `test_sesion_sin_cabecera` (L7).
- S1 exige target **registrado** (PLAN §5.3); sin rescate heurístico. S4/S5 quedan fuera
  del input de W1 (se resolverán en W2/W4 con `--campaña`/`campaña_activa`).

## 13. Sensibilidades load-bearing

| propiedad | test | mutación / disparo | resultado |
|---|---|---|---|
| current exige M | `test_sensitivity_current_requires_evidencia` | borrar M de L1 | deja de ser L1 ⇒ UNKNOWN |
| M-1 frontera real | `test_m1_eventos_byte_offset_no_null_no_es_l5` | `eventos_byte_offset` no null | no-L5, mixed |
| M-1 7/7 | `test_m1_fronteras_table_driven_son_siete` | cada campo de `CAMPOS_FRONTERA_V2` | helper False |
| M-2 registro | `test_m2_selector_target_existente_sin_registro_es_dangling` | target legacy | S3, no S1 |
| M-3 symlink | `test_m3_symlink_eventos_no_es_evidencia` | A→B symlink | L8, no L3 |
| M-4 L6 | `test_m4_l3_con_campaña_activa_l6_true` | `campaña_activa` aportada | L3 + L6 |
| unknown no forzado | `test_unknown_*` | combinación no contemplada | UNKNOWN/MIXED |
| sin heurística | `test_mtime_no_influye` | cambiar `mtime` | misma clase |
| pureza error | `test_pureza_error_path` | artefacto corrupto | 0 escrituras |

Sensitivity ejecutada (romper producto ⇒ rojo; restaurar ⇒ verde): M-1, M-2, M-3 y M-4
(registrada en `CORRECCION-W1-M1-M4.md`).

## 14. Real storage probe (read-only)

Las 4 campañas reales ⇒ **L3**, `registro=False`, `m=False`, `historia=True`,
`migrable=True`. `config/proyecto.json` declara `campaña_activa="campana_demo"`; pasado como
evidencia, `campaña_activa_legacy='campana_demo'` en las cuatro. Árbol sin cambios
(`TREE UNCHANGED: True`, 49 ficheros). No se ejecutó ningún writer/backup/migración.

## 15. Gates

- W1 focal: **38 passed**.
- W0 regression: **23 passed**.
- Audit guards: **141 passed** (25 en `test_auditoria_guards_r1_05.py`).
- `ruff check src tests` ✅ · `ruff format --check src tests` ✅ (276) · `mypy src/dm_agent` ✅ (93).
- `check_perfil` ✅ · `check_linea_base` ✅.
- Full suite: **3411 passed** (3399 + 12). Sin rebaseline.

## 16. Diff boundary

- Tracked modificados: **0**. Staged: **0**. Commit: **NINGUNO**.
- Nuevos/modificados: `src/dm_agent/estado/migracion_deteccion.py`,
  `tests/test_migracion_deteccion_r1_06.py`,
  `.scratch/r1-06-impl/w1/{W1-CONTRACT,VERIFICACION-W1,CORRECCION-W1-M1-M4}.md`.
- W2+ ausente (`migracion.py`, `adopcion_legacy.py`, `esquemas/migracion.py`,
  `migracion_transforms.py` no existen).
- Storage real intacto (0 `M`, 0 `meta.json`, 0 selector).

## 17. Limitaciones conocidas / LOW tracked

- **L-1 (LOW, tracked):** `interrupted` puede activarse con backup sin “parte migrada”.
  Owner probable W5.
- **L-2 (LOW, tracked):** `L8` colapsa causas no-históricas de `RECOVERY_REQUIRED`
  (p. ej. `U INVALID`); fail-closed.
- L9 no se clasifica autoritativamente en W1 (journal = W5).
- S4/S5 del selector quedan para W2/W4.
- El estado intermedio «meta current + M ausente» (W2→W3) se reporta `unknown`.

## 18. Self-review

```
CLASSIFIER WRITES?                NO
MKDIR?                            NO
BACKUP CREATED?                   NO
META WRITTEN?                     NO
M WRITTEN?                        NO
SELECTOR WRITTEN?                 NO
U RECOVERED?                      NO
HEURISTIC HISTORY?                NO
UNKNOWN FORCED INTO KNOWN CLASS?  NO
CURRENT_CLEAN FROM SINGLE MARKER? NO
CROSS-CAMPAIGN LEAK?              NO
REAL STORAGE MUTATED?             NO
W2+ EARLY?                        NO
M-1..M-4:                         CLOSED
```
