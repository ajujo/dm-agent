# ACTIVE-PRECEDENCE-MATRIX-W7 — precedencia de `personaje_activo_id`

Sonda real (`PYTHONPATH=src:.`) sobre `derivar_ejes_vivos(u, raiz, ...)` con `U` de
`tests/_r1_05_harness/w5.py` (M v3) y `tests/_r1_05_harness/w6.py` (predecesor).

| # | Selección | Combate | Predecesor (`M` probado) | `fichas` | Resultado esperado | Resultado |
|---|---|---|---|---|---|---|
| 1 | `pj_s` | `pj_c` | — | `[pj_s, pj_c]` | `pj_s` (selección gana) | `pj_s` ✅ |
| 2 | — | `pj_c` | — | `[pj_c]` | `pj_c` (combate) | `pj_c` ✅ |
| 3 | — | — | `pj_p` | `[pj_p, pj_x]` | `pj_p` (predecesor) | `pj_p` ✅ |
| 4 | — | — | — | `[pj_u]` | `pj_u` (única ficha) | `pj_u` ✅ |
| 5 | — | — | — | — | `None` | `None` ✅ |
| 6 | — | — | — | `[a, b]` | `None` (multi, sin señal) | `None` ✅ |
| 7 | `pj_x` | — | — | `[pj_a]` | `ErrorTargetIncoherente` | excepción ✅ |

- La **selección** de la tabla es una **selección APPLIED**: solo es elegible la invocación
  `personaje.seleccionar` cuyos efectos (`S.tool_call`, `efectos_previstos`, `S.tool_result`)
  están `APPLIED` en `U`. Un plan meramente durable/`INTENT` no gana (corrección F1; ver
  `CORRECCION-W7-F1.md`).
- La selección **no** aparece en `personaje.obtener_activo`: esa tool lee `M` confirmado; la
  precedencia vive en el COMMIT.
- El predecesor se lee de `U.prueba_manifest.representacion` (no del `M` vivo).
- Ninguna fuente usa `mtime`/`first`/`última ficha` como autoridad.

`ACTIVE-PRECEDENCE-MATRIX` tests: `tests/test_seleccion_personaje.py` (precedencia).
