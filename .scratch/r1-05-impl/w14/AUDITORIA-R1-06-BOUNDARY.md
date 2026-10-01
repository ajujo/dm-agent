# AUDITORÍA FRONTERA R1-05 → R1-06 (W14)

> Documento NO normativo. Frontera declarada en kernel `NK0.3`, PLAN §10 y AGENTS.
> R1-05 **detecta / preserva evidencia / fail-closed / delega**; **nunca migra productivamente**.

---

## 1. Tabla de responsabilidades

| responsabilidad | R1-05 | R1-06 |
|---|---|---|
| migración de `storage/` real / campañas legacy sin `meta.json` | detecta y rechaza (`--campaña` la rechaza; `resolucion_campana` devuelve «se requiere migración (R1-06)») | **sí** |
| `M` v1 en disco (fronteras ausentes) | `RECOVERY_REQUIRED` / `RECHAZADO(legado)`, sin escribir | **sí** (migra y reconcilia) |
| `M` v1 con fronteras `null` migrado (caso B) | preserva y falla cerrado | **sí** |
| startup repair general de campañas históricas ambiguas | no inventa pruebas ni fabrica fronteras | **sí** |
| transformación de schemas legados (v1→v2 productivo) | sólo **forma** (`scripts/migraciones/001_*`), nunca invocado por producto | **sí** |
| retirada del fallback `Sesion.ultima` / `campaña_activa` legacy | **no** retira; queda como fallback de transición documentado | **sí** |
| consumo de backups/evidence de repair | no | **sí** |
| modelo de capítulo (`M` v3) | no (R2) | no |
| UX de reanudación (R9) / concurrencia multi-proceso | no | no |

## 2. Verificación (evidencia)

| comprobación | comando/evidencia | resultado |
|---|---|---|
| migrador 001 no es invocado por producto | `grep -rn "migrar_payload\|001_estado" src/dm_agent` → sólo referencias de comentario en `esquemas/*.py`; **0 imports de `scripts`** en `src/` | PASS |
| migrador 001 es forma-only | `scripts/migraciones/001_estado_partida_v1_a_v2.py` docstring: «sólo la forma… no recorre campañas, no arranca nada y no se invoca desde el producto» | PASS |
| `M` v1 ⇒ fail-closed | `test_arranque_precedencia.py::test_m_v1_recovery_required`, `::test_m_v1_con_u_es_recovery_required`; `test_reconciliacion.py::test_j2_rechaza_legado_m_v1` | PASS |
| clase B ⇒ `DELEGADO_R1_06`, sin escribir `M` | `test_arranque_precedencia.py::test_m_ausente_clase_b_delegado`, `::test_arrancar_delegado_no_escribe_m` | PASS |
| `Sesion.ultima` sigue existiendo (no retirada) | `src/dm_agent/persistencia/sesion.py:456` | PASS |
| `campaña_activa` legacy sigue existiendo | `src/dm_agent/estado/resolucion_campana.py:122,199` | PASS |
| retirada global legacy no ocurre en R1-05 | `nucleo/bucle.py:499` («su retirada global es de R1-06, no de W11») | PASS |
| bootstrap por campaña, no global | `test_bootstrap.py::test_bootstrap_por_campana_otra_sesion_no_bloquea`; `test_arranque_producto_e2e.py::test_f2_bootstrap_otra_campana_con_sesion_no_bloquea` | PASS |
| no consumo de backups | `grep backup src/dm_agent` → sólo comentario histórico en `nucleo/mutaciones.py:189` | PASS |
| fail-closed no borra storage | `git diff --name-status b19521e..HEAD | grep ^D` (sin `.scratch`) → vacío | PASS |

## 3. Veredicto

**R1-06 BOUNDARY INTACT.** No hay migración productiva, ni reparación histórica, ni retirada global
de legacy, ni consumo de backups en R1-05. R1-05 detecta, preserva y delega.
