# VERIFICACION-SOL-W6-CLOSURE — R2-W6 focused closure of W6-M1

> **REVIEW ONLY. NO corrections made.** No product/test/plan/migration edits. No staging.
> No commit. Created only this document. `VERIFICACION-SOL-W6.md` remains unchanged.
>
> Rol: ADVERSARIAL CLOSURE REVIEWER (Sol, contexto fresco). Worktree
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
| `VERIFICACION-SOL-W6.md` | intacto (REJECT 0C/1M, W6-M1) |

## 1 — VEREDICTO

**R2-W6 SOL CLOSURE: APPROVED. 0 Critical, 0 Moderate. W6-M1: CLOSED.**

La corrección cablea la ruta productiva: `migracion_deteccion` enruta un `M` v2 con
registro a migrable (L5), `migracion_transforms._publicar_v3_desde_v2` deriva el capítulo
autoritativo y publica v3, y el script `002` comparte la misma implementación. Un v2
current con escena→capítulo inequívoco produce v3 con `capitulo_id` correcto; ambigüedad
⇒ `""` y no-current. Sin regresión en las áreas ya aprobadas.

## 2 — Corrección: alcance y fuente única

- **Nuevo** `src/dm_agent/estado/migracion_v3.py`: `migrar_payload_v2_a_v3` y
  `derivar_capitulo` (usan `coherencia_capitulo.guion_autoritativo`/`capitulo_de`).
- `scripts/migraciones/002_…` **reexporta** (`migrar_payload_v2_a_v3`, `ErrorMigracion`) y
  conserva solo el envoltorio de archivo/backup. Sin duplicar el algoritmo.
- `migracion_deteccion`: v2 con registro ⇒ `L5_M_V2_LEGACY` migrable; firmas rotas ⇒ L8;
  sin registro ⇒ mixed.
- `migracion_transforms`: `_leer_m_v2_valido` es YA_ACTUAL solo para v3 o v2-null; un v2
  current-shaped pasa por `_publicar_v3_desde_v2`.
- Sin cambios sustantivos en `commit.py`, misma-efecto, crash, `ErrorCapituloIncoherente`,
  W5 `escena.py`, R3.

## 3 — Ruta productiva real (probada)

Call graph verificado:
`diagnosticar_storage` → clasificación → `migrar_campaña_legacy` →
`transformar_estado_legacy` → `_publicar_v3_desde_v2` → disco → `arranque.admitir_unidad`.

| probe (ruta productiva) | disco | admisión |
|---|---|---|
| v2 current + guion activo (`sotano`∈`cap:test`) | v3, `escena_actual="sotano"`, `capitulo_id="cap:test"` | coherente (falla solo por datos sintéticos: `sesion_id` ausente / ancla de commit inconsistente) |
| v2 current, escena ausente del guion | v3, `capitulo_id=""` | `RECOVERY_REQUIRED` (capítulo incoherente/UNKNOWN) |
| v2 current, guion de aventura NO activa con la misma escena | v3, `capitulo_id=""` | `RECOVERY_REQUIRED` (capítulo no verificable) |
| v2 current sin guion | v3, `capitulo_id=""` | `RECOVERY_REQUIRED` |

El test `tests/test_migracion_v3_produccion.py` usa `migrar_campaña_legacy` (no
`002.migrar_archivo`). Evidencia M1.12 a nivel productivo.

## 4 — R2-W6-A1 (estanqueidad de detección) — SOUND

| estado v2 | clase | migrable |
|---|---|---|
| current + registro | L5 | **True** |
| current sin registro | None (`mixed_schema`) | False |
| frontera inconsistente (offset sin hash) | L8 corrupto | False |
| campo requerido ausente | L8 corrupto | False |
| 7 fronteras null (L5) | L5 | True |

No hay «todo v2 es current»: la clasificación solo marca migrable; la admisión decide
current vía `I-M1`.

## 5 — Ambigüedad / escena desconocida / guion ajeno

- Escena ausente ⇒ `capitulo_id=""`; no se fabrica primer capítulo.
- Guion de aventura no activa con la misma escena ⇒ **no** deriva (solo la activa
  registrada única).
- Sin escena / sin guion / sin capítulo único ⇒ `""`.

## 6 — Backup (load-bearing)

- El transform productivo usa `crear_backup`/`_exigir_backup_verificado` (mecanismo
  existente). Probe: tampering de un fichero del backup ⇒ `ErrorMigracionNoResumible` y la
  migración **no** publica. Backup exacto y verificado antes del replace.
- Sin segundo formato de backup.

## 7 — L3/L4/L5 (sin cambio)

- L3: no se crea `M`.
- L4 (v1): v1→001→v2→002/productivo→v3 con `capitulo_id=""`; **RECOVERY_REQUIRED**.
- L5 (v2 null): `YA_ACTUAL` (no reescritura); **RECOVERY_REQUIRED**.
- 001 sigue v1→v2; cadena v1→001→v2→002→v3. Los tests históricos L4/L5 mantienen bytes
  v1/v2 crudos.

## 8 — Áreas aprobadas sin regresión

- `I-M1`: coherente aceptado; divergente `ErrorCapituloIncoherente`; escena≠""/capítulo==""
  no-current.
- Misma-efecto: `escena_target`/`capitulo_target` del mismo APPLIED.
- Crash A/B/C/D: subset verde.
- 002 dominio v2(+v3 idempotente) intacto; W5 46; W4 44; R3 smoke 84.

## 9 — Sensibilidad (copia aislada, restaurada)

| mutante | test | resultado |
|---|---|---|
| A `derivar_capitulo` siempre `""` | M1.12 producción | **RED** |
| B primer capítulo arbitrario | escena desconocida | **RED** |
| C guion ajeno (primera aventura, ignora activa) | guion ajeno | **RED** |
| D bypass de backup | tampering del backup | **RED** (fail-closed) |

## 10 — Gates

| gate | resultado |
|---|---|
| W6 focal | **26 passed** (10 migración 002 + 12 coherencia + 4 producción) |
| R1-05/R1-06 conformance + crash/durable | **238 passed** |
| W5 | **46 passed** |
| W4 | **44 passed** |
| R3 smoke | **84 passed** |
| suite completa | **4006 passed** (322.83 s) |
| `ruff check` / `ruff format --check` | All checks passed / 357 files |
| `mypy` / `check_perfil` / `check_linea_base` | 112 files / ✓ / ✓ |

## 11 — Observación LOW (no bloqueante)

- `test_m112_produccion_deriva_capitulo` verifica el **disco** (v3 + `capitulo_id`
  derivado) y que el `M` valida como v3; la admisión-as-CURRENT completa exige además que
  el `M` sea un current íntegro (sesión/ancla de commit coherentes). El `M` sintético del
  test omite esos extremos, por lo que la admisión falla por ellos, no por el capítulo
  (probe: con capítulo correcto el motivo ya no es «capítulo incoherente»). No es un gap de
  W6-M1; convendría un fixture current completo para una aserción ADMITIDO de extremo a
  extremo.

---

## CLOSURE TABLE

| campo | valor |
|---|---|
| IMPORT SOURCE | `/home/ajujo/Lab/Workspace/dm-agent-r2-w6/src/dm_agent/__init__.py` |
| BASE | **PASS** |
| ORIGINAL REVIEW | **PRESERVED** |
| W6-M1 | **CLOSED** |
| PRODUCTIVE MIGRATION | **WIRED** |
| SHARED v3 LOGIC | **SOUND** |
| M1.12 PRODUCT TEST | **REAL** (`migrar_campaña_legacy`, no `002.migrar_archivo`) |
| CURRENT v2 | **→ CURRENT v3** (disco; capítulo coherente) |
| DETECTION | **NARROW / SOUND** |
| AMBIGUOUS | **`""` + NOT CURRENT** |
| UNKNOWN SCENE | **SAFE** |
| WRONG SCRIPT | **SAFE** |
| ACTIVE BINDING | **AUTHORITATIVE** |
| 002 | **NO REGRESSION** |
| 001 | **v1→v2** |
| CHAIN | **SOUND** |
| BACKUP | **EXACT + LOAD-BEARING** (tamper ⇒ fail-closed) |
| L3 | **PRESERVED** |
| L4 | **RECOVERY_REQUIRED** |
| L5 | **RECOVERY_REQUIRED** |
| I-M1 | **NO REGRESSION** |
| SAME EFFECT | **NO REGRESSION** |
| CRASH | **NO REGRESSION** |
| W5 | **GREEN** |
| FOCAL | **26** |
| FULL | **4006** |
| QUALITY | **GREEN** |
| STAGED | **0** |

---

## Declaración

**R2-W6 SOL CLOSURE — APPROVED.**

- **0 Critical · 0 Moderate.**
- W6-M1: **CLOSED**.
- PRODUCTIVE MIGRATION: **WIRED**. CURRENT v2: **migrates to current v3 when unambiguous**.
- DERIVATION: **authoritative GuionAventura**. DETECTION: **sound/narrow**.
- AMBIGUOUS: **UNKNOWN / NOT CURRENT**. WRONG SCRIPT: **NO DERIVATION**.
- 002: **no regression**. CHAIN: **v1→001→v2→002→v3**.
- BACKUP: **load-bearing / verified**. L3: **preserved**. L4/L5: **RECOVERY_REQUIRED**.
- I-M1 / SAME EFFECT / CRASH A/B/C/D: **no regression**.
- FOCAL: **26**. FULL: **4006**. QUALITY: **GREEN**.
- Observación LOW-01 (no bloqueante): test M1.12 asierta el disco; la admisión ADMITIDO de
  extremo a extremo requiere un fixture current completo.
- **READY TO COMMIT R2-W6.**

**NO corrections made.**

**Y PARA.**
