# VERIFICACION-W6 — R2 W6: `M` v3 + 002 + coherencia escena/capítulo

> **Implementation artifact (not committed).** Base
> `32aac59e6927741456eae4e861895a4f9d207d66`. Worktree `~/Lab/Workspace/dm-agent-r2-w6`,
> branch `r2-w6`. Entorno conda `rpg`.
>
> **Import provenance:** todas las corridas con `PYTHONPATH=src`; `dm_agent.__file__` =
> `~/Lab/Workspace/dm-agent-r2-w6/src/dm_agent/__init__.py`.

---

## 0 — Preflight

```
HEAD   -> 32aac59e6927741456eae4e861895a4f9d207d66   OK
branch -> r2-w6                                      OK
staged -> 0
```

## 1 — `M` v3

- `VERSION_ESQUEMA_ESTADO = 3`; `EstadoPartida.capitulo_id: str = ""`; gate estricto rechaza
  `!= 3` con «migración».
- `EfectoPersistido.capitulo_origen`/`capitulo_destino_normalizada`;
  `RepresentacionManifest.capitulo_id`.
- `capitulo_target` y `escena_target` del **mismo** efecto APPLIED de mayor `effect_seq`.
- `recomponer_target`: `escena_actual`, `capitulo_id`, `version_schema=3` en la publicación
  atómica del COMMIT existente (un solo writer). Guard M1.6.
- Tool: `capitulo_destino_normalizada` = capítulo de la escena destino (`tags[4]`).
- Admisión `I-M1` en `arranque.admitir_unidad` ⇒ `RECOVERY_REQUIRED` ante divergencia.

## 2 — Migración 002

Ver `MIGRATION-002-MATRIX.md`. Cadena v1→001→v2→002→v3; v1 directo rechazado; idempotente;
backup verificado; sin fabricación de capítulo.

## 3 — Gates

| gate | comando | resultado |
|---|---|---|
| W6 focal | `pytest -q tests/test_migracion_002_v2_a_v3.py tests/test_coherencia_escena_capitulo.py tests/test_migracion_v3_produccion.py` | **26 passed** |
| R1-05/R1-06 conformance | `test_conformance_r1_05.py test_conformance_r1_06.py` | **157 passed** |
| R1-05/R1-06 crash | `test_arranque_crash.py test_e2e_crash_matrix.py test_producer_crash.py test_commit_crash.py test_coordinador_crash_boundaries.py test_scene_durable_ownership.py` | **green** |
| W5 | `test_escena_estructurada.py` | **28 passed** |
| W4 | `test_anti_spoiler.py test_disclosure_boundary.py` | **44 passed** |
| suite completa | `PYTHONPATH=src pytest -q` | **4006 passed** (329.44 s) |
| `ruff check` / `ruff format --check` | — | All checks passed / 355 files |
| `mypy src/dm_agent` | — | Success: 111 source files |
| `check_perfil` / `check_linea_base` | — | ✓ / ✓ |

**Baseline integrada:** 3980. **Final:** 4006 = 3980 + **26** tests W6.

## 3bis — Corrección W6-M1: derivación productiva de capítulo

`estado/migracion_v3.py` concentra la transformación v2→v3 y `derivar_capitulo`; el script
`002` la reexporta. `migracion_transforms._publicar_v3_desde_v2` migra un `M` v2
current-shaped por la ruta productiva `migrar_campaña_legacy`, derivando el capítulo
autoritativo (o `""` si no es inequívoco). `tests/test_migracion_v3_produccion.py` (4 tests)
son evidencia M1.12 a nivel productivo. Detalle en `CORRECCION-W6-M1.md`.

## 4 — Sensibilidad (copia aislada `/tmp/w6-sens`, restaurada/borrada)

| # | mutante | test objetivo | resultado |
|---|---|---|---|
| 1 | divergencia aceptada (sin fail-closed) | `test_divergente_lanza` | **RED** |
| 2 | capítulo UNKNOWN con escena no-current (ambos guards) | `test_capitulo_unknown_con_escena_no_es_current` | **RED** |
| 3 | capítulo elegido de otro efecto | `test_escena_y_capitulo_del_mismo_efecto` | **RED** |
| 4 | `002` fabrica capítulo ambiguo | `test_v2_a_v3_sin_evidencia_no_fabrica` | **RED** |
| 5 | `002` acepta v1 directo | `test_v2_a_v3_rechaza_v1` | **RED** |
| 6 | capítulo del primer capítulo para cualquier escena | `test_verificar_coherencia_campaña_coherente` | **RED** |
| 7 | aceptar `""` como current manteniendo solo un guard | (combinado) | **RED** |

Sin residuo. La guarda M1.6 tiene doble barrera (UNKNOWN + divergencia): retirar una sola no
crea mix; retirar ambas ⇒ RED.

## 5 — Fronteras

- **R1-05:** orden de efectos, atomicidad, recovery, dedupe, `turno_pendiente`/
  `transicion_pendiente`: sin cambios semánticos. L3/L4/L5 conservan disposición R1-06.
- **W5:** autoridad estructurada intacta; P-18; ruta de condición; compat.
- **W6 no implementa:** segundo writer de `M`, repair, `M` v3 fuera del COMMIT.
- **R3 coupling:** 0. **H2:** 4+4+4.
- **W4-L01:** tracked, no tocado.

## 6 — Migración de tests R1-05

Los fixtures que representaban `M` v2 pasan a v3 (`capitulo_id`). Donde el escenario exige
**v2 en disco** (legado L4/L5), se escribe v2 **crudo** (el modelo exige v3) y los
detectores lo representan como v3 con `capitulo_id=""` sin fabricar. `001` sigue emitiendo
v2; `test_migracion_001_v1_a_v2.py` no cambia de versión objetivo.

## 7 — Veredicto

R2-W6 COMPLETE, PENDING SOL REVIEW. `M` v3 con `capitulo_id`, `002` v2→v3, `I-M1`
fail-closed en admisión, same-effect target, crash A/B/C/D coherentes, L3/L4/L5 preservados.
**READY FOR SOL R2-W6 HIGH-RISK REVIEW.**
