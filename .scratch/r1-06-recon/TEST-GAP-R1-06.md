# TEST-GAP R1-06 — cobertura actual vs propiedades de R1-06

> Recon R1-06. Sólo inventario; **no** se escriben tests.
> Base `fc3b16b`. Cobertura medida por lectura de los ficheros de test existentes.

---

## 1. Cobertura existente (heredada de R1-05 / R1-04)

| área | fichero(s) de test | tipo | cubre |
|---|---|---|---|
| Admisión / precedencia de arranque | `test_arranque_precedencia.py` (16) | startup integration | `ADMITIDO`/`BOOTSTRAP`/`DELEGADO_R1_06`/`RECOVERY_REQUIRED`; `M` v1; prefijo sustituido |
| Bootstrap clase A | `test_bootstrap.py` (8), `test_bootstrap_abort.py` (3) | filesystem + crash | bootstrap idempotente, por campaña, abort/recovery |
| Clasificación storage NK12.3 | `test_clasificacion_storage.py` (~30) | unit filesystem | P1-P8, clases de sesión S0-S5, contrato de directorios |
| Reconciliación evidencia propia | `test_reconciliacion.py` (10) | unit filesystem | J1/J2/J3, `RECHAZADO(legado)`, sin-`U`, commit canónico |
| Migrador `001` v1→v2 | `test_migracion_001_v1_a_v2.py` (7) | fixture sintética | forma, idempotencia, backup verificado (tmp_path) |
| Resolver de campaña R1-04 | `test_campana_resolver.py` (~33) | unit | registrada/legacy/corrupta; precedencia; no-fallback |
| Aviso legacy `campaña_activa` | `test_legacy_campana.py` (~15) | startup integration | aviso stderr, no persistencia |
| Sesión ↔ campaña | `test_sesion_campana.py`, `test_bucle_campana.py` | unit/integration | `continuar_ultima`, cabecera de apertura |
| Crash real E2E R1-05 | `test_e2e_crash_matrix.py` (22) | hard-kill (hijo+SIGKILL) | fronteras atómicas de `U`/`M`/commit |
| Escena durable F-W14-02 | `test_scene_durable_ownership.py` (6) | filesystem + crash | subop escena, `escena_target`, `M.escena_actual` |
| Conformidad R1-05 | `test_conformance_r1_05.py` (128) | oracle nodeid | A1-A63 |

---

## 2. Gaps para las propiedades de R1-06

| # | propiedad R1-06 | cobertura actual | gap | clase de test faltante |
|---|---|---|---|---|
| G1 | **Migración productiva de `storage/` real (L3)** — registrar las 4 campañas legacy con backup verificado | ninguna (el `001` nunca toca storage real) | total | migration fixture + filesystem |
| G2 | **Backup primitiva reusable en producto** (API `backup → verificar → mutar`) | sólo dentro del migrador `001` (archivo único) | no hay función productiva que R1-06 pueda invocar | unit + filesystem |
| G3 | **Reconciliación histórica/legada (L4/L5)** — política sobre `M` v1 migrado / fronteras `null` | `test_reconciliacion.py::test_j2_rechaza_legado_m_v1` sólo prueba el **rechazo** | falta la resolución R1-06 (política) | unit + startup integration |
| G4 | **Bootstrap de storage legado (clase B)** | `test_bootstrap.py::test_clase_b_no_bootstrapea` prueba que **no** bootstrapea (handoff) | falta el bootstrap real de clase B | filesystem + startup integration |
| G5 | **Recuperación de producto tras cierre abrupto E2E** («matar el proceso tras un turno → continuar exactamente») | R1-05 cubre crash de `U`; no hay smoke E2E de R1 completo | total | hard-kill E2E |
| G6 | **Retirada de `Sesion.ultima` (FB-1)** | `test_bucle_campana.py` ejercita continuar; ningún test exige su ausencia | total | startup integration |
| G7 | **Retirada de `campaña_activa` legacy (FB-2)** | `test_legacy_campana.py` prueba el aviso (lo mantiene) | falta el estado post-retirada | startup integration |
| G8 | **Migración interrumpida / mixed-schema (L9)** | ninguna | total | filesystem + crash |
| G9 | **Aislamiento cross-campaña de la migración** | `test_binding_campana.py` cubre binding de arranque; no migración | parcial | unit + filesystem |
| G10 | **Consumo/verificación/restore de backups** | ninguna (el manifest R1-02 no se lee en tests) | total | unit + filesystem |
| G11 | **Marcador/versión de campaña migrada** (idempotencia multi-fichero) | ninguna | total | filesystem |
| G12 | **`meta.json` corrupto: reparación/retiro (FB-8)** | `test_campana_resolver.py` verifica el error; no la reparación | total | unit + filesystem |
| G13 | **Política/UX de reanudación** | ninguna | total | E2E / startup integration |

**Conteo de gaps: 13** (2 unit/filesystem de primitiva, 4 migration/filesystem, 4 startup integration,
2 hard-kill E2E, 1 mixed-class).

---

## 3. Clasificación por tipo de test

- **unit**: G2, G3, G9, G10, G12.
- **filesystem / migration fixture**: G1, G4, G8, G11.
- **startup integration**: G3, G4, G6, G7, G13.
- **hard-kill E2E**: G5, G8.
- **conformance (matriz)**: nueva fila R1-06 (análoga a `test_conformance_r1_05.py`).

---

## 4. Notas de método (para no re-baseline)

- Todos los fixtures legacy de R1-05 son **sintéticos** (`tmp_path`); no existe `tests/fixtures/`
  (verificado: directorio ausente). Cualquier test de migración de storage real debe crear su propio
  árbol temporal.
- La suite actual es **3350 passed** (`fc3b16b`). Los tests nuevos de R1-06 **suman**; no se
  re-ancla `tests/_regreso/linea_base.jsonl` sin autorización (R0-04).
- El **hard-kill** ya tiene harness en `scripts/r1_05/crash_harness.py` reutilizable para el smoke
  E2E de R1-06.
