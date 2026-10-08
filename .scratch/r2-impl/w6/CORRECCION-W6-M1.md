# CORRECCION-W6-M1 — derivación productiva de `capitulo_id` para `M` v2 current

> **Correction artifact.** Base `32aac59e6927741456eae4e861895a4f9d207d66`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w6`, branch `r2-w6`. La review original
> `.scratch/r2-impl/w6/VERIFICACION-SOL-W6.md` se conserva **sin editar** (REJECT 0C/1M).

## 1 — Reproducción original (pre-corrección)

- `estado/migracion_transforms.py::adjudicar_campos` inyectaba `capitulo_id=""`
  incondicionalmente (sin cargar el guion).
- `estado/migracion_deteccion.py` representaba un v2 current como v3 con
  `capitulo_id=""` y `arranque.admitir_unidad` (`leer_m`) rechazaba v2 ⇒ el `M` caía en
  **L8 / `RECOVERY_REQUIRED`**.
- `scripts/migraciones/002_estado_partida_v2_a_v3.py` era standalone (no seleccionado por
  `migrar_campaña_legacy`).
- Resultado: un `M` v2 current quedaba `RECOVERY_REQUIRED` en lugar de migrar a v3 current
  con el capítulo derivado (M1.7/M1.12).

## 2 — Causa raíz

El flujo productivo (`migrar_campaña_legacy`) no tenía una ruta v2-current → v3 con
derivación autoritativa; y la detección no reconocía un v2 current como migrable.

## 3 — Corrección exacta

- **Fuente única compartida:** nuevo `src/dm_agent/estado/migracion_v3.py` con
  `migrar_payload_v2_a_v3` y `derivar_capitulo` (usando
  `coherencia_capitulo.guion_autoritativo`/`capitulo_de`). El script
  `scripts/migraciones/002_…` ahora **reexporta** esa función (sin duplicar semántica).
- **Detección:** `migracion_deteccion` clasifica un v2 con registro como
  `L5_M_V2_LEGACY` migrable (mientras las 7 fronteras null siguen siendo L5; sin registro
  sigue mixed/fail-closed).
- **Transform productivo:** `migracion_transforms._leer_m_v2_valido` solo es `YA_ACTUAL`
  para v3 o v2 con las 7 fronteras null (L5). Un v2 current-shaped se migra con
  `_publicar_v3_desde_v2`: deriva el capítulo autoritativo, publica v3 (capítulo derivado
  o `""`), con el backup/verificación existente y escritura atómica.
- **Sin cambios** en: mismo-efecto, writer COMMIT, crash, `ErrorCapituloIncoherente`, W5,
  R3, semántica de `002` (dominio v2 + v3 idempotente aprobado), `001` (sigue v1→v2).

## 4 — Derivación autoritativa

`derivar_capitulo(gestor, campaña_id, escena)`:
`guion_autoritativo` (aventura activa registrada única) → `capitulo_de(guion, escena)`.
Sin escena, sin guion o sin capítulo único ⇒ `""`. No se buscan scripts ajenos, ni
first/mtime/lexicográfico.

## 5 — Tests productivos nuevos (`tests/test_migracion_v3_produccion.py`)

Usan la ruta real `migrar_campaña_legacy` (no `002.migrar_archivo`):

| test | aserción |
|---|---|
| `test_m112_produccion_deriva_capitulo` | v2 current + guion activo `cap:test` ⇒ v3 con `capitulo_id="cap:test"` (M1.12) |
| `test_m112_produccion_escena_desconocida_sin_fabricar` | escena ausente ⇒ v3 con `capitulo_id=""` |
| `test_m112_produccion_guion_ajeno_no_deriva` | aventura NO activa con la misma escena ⇒ `capitulo_id=""` |
| `test_m112_gestor_carga_v3` | tras migrar, `GestorEstado.cargar_estado_partida` lee v3 con el capítulo |

## 6 — Sensibilidad (copia aislada, restaurada)

| mutante | test | resultado |
|---|---|---|
| A `derivar_capitulo` siempre `""` | `test_m112_produccion_deriva_capitulo` | **RED** |
| B primer capítulo arbitrario | `test_m112_produccion_escena_desconocida_sin_fabricar` | **RED** |
| C guion ajeno (primera aventura, ignora activa) | `test_m112_produccion_guion_ajeno_no_deriva` | **RED** |
| D bypass de backup | (mecanismo compartido `_exigir_backup_verificado`; cubierto por R1-06) | n/a |

## 7 — Gates (post-corrección)

| gate | resultado |
|---|---|
| W6 focal | **26 passed** (10 migración 002 + 12 coherencia + 4 producción) |
| R1-05/R1-06 conformance + crash/durable | **238 passed** |
| W5 | **46 passed** |
| W4 | **44 passed** |
| R3 smoke | **84 passed** |
| suite completa | **4006 passed** (329.44 s) = 3980 + 26 |
| `ruff check` / `ruff format --check` | All checks passed / 357 files |
| `mypy` / `check_perfil` / `check_linea_base` | 112 files / ✓ / ✓ |

## 8 — Invariantes preservados

L3 (0 M), L4/L5 (`RECOVERY_REQUIRED`), I-M1, mismo efecto, crash A/B/C/D, W5, R3
coupling 0. `002` semántica sin cambio; `001` sigue v1→v2; cadena
v1→001→v2→002/productivo→v3.
