# SELECTION-RECOVERY-MATRIX-W7 — publicación y recuperación de la selección

La selección no tiene journal propio: reutiliza `turno_pendiente.json` (R1-05) y
`transicion_pendiente.json` (R0-03). La intención (`personaje_id`) vive en `U.tool_plans`
(durable), así que cualquier recuperación la vuelve a derivar de forma determinista.

| Escenario | Estado durable observado | Resultado |
|---|---|---|
| Plan `personaje.seleccionar` durable pero `INTENT` | `U.tool_plans` con el plan; efectos no APPLIED | **no elegible**: la derivación devuelve `None`/anterior APPLIED |
| APPLIED antigua + INTENT nueva | dos planes | gana la APPLIED antigua (la INTENT no eclipsa) |
| Antes del COMMIT (plan APPLIED) | `M` sin cambiar; `U` con el plan APPLIED | `M.personaje_activo_id` sigue `None`/viejo |
| COMMIT PREDECESSOR | `M` predecesor; `U` sellado | `turno.confirmar` escribe `TARGET` con la selección (1 despacho) |
| Reintento del MISMO COMMIT (`TARGET` exacto) | `M == TARGET` | 0 re-despacho (idempotente, NK9.7) |
| `COMMIT_PENDIENTE` (estado escrito, evento de commit ausente) | `M == TARGET`, `C ∉ E` | se completa el append del MISMO evento (0 reconstrucción) |
| R0-03 interrumpido | `transicion_pendiente.json` | `reparar_r0_03` recupera por huella antes de clasificar |
| Selección ajeno-campaña | — | falla en el planner **antes** de APPLIED; 0 escrituras |
| Selección de ficha inexistente | — | falla en el planner; 0 escrituras |

Invariantes: nunca `M` apunta a un personaje inexistente (fail-closed por `fichas`); nunca
dos escritores de `M` (`turno.confirmar` es el único); la recuperación converge a
viejo-o-nuevo coherente, nunca a un estado parcial.

Tests: `tests/test_seleccion_personaje.py` (`commit_limpia_pendiente_y_conserva_m`,
`seleccion_ajena_no_muta_m`, `seleccion_a_luego_b_reinicio`) + R1-05
`tests/test_commit_crash.py`, `tests/test_transicion_estado.py`.
