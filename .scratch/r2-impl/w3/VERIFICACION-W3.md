# VERIFICACION-W3 — R2 W3: fixture estricta + equivalencia

> **Implementation artifact (not committed).** COMMON IMPLEMENTATION BASE
> `c6ac7256d35b7148ff49f128ce0331489703cd1e`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w3`, branch `r2-w3`. Entorno conda `rpg`.
>
> **Import provenance:** toda la verificación usa `PYTHONPATH=src`;
> `dm_agent.__file__` = `~/Lab/Workspace/dm-agent-r2-w3/src/dm_agent/__init__.py`.

---

## 0 — Preflight

```
HEAD    -> c6ac7256d35b7148ff49f128ce0331489703cd1e   OK
branch  -> r2-w3                                      OK
clean   -> 0 staged / 0 tracked modificado antes de editar   OK
```

## 1 — Cambios

Nuevos: `tests/fixtures/guion_8_escenas.json`,
`tests/fixtures/guion_8_escenas_oracle.json`,
`tests/fixtures/guion_capacidades/{ventanas,ocultos,dm_only,tesoros,topologias}.json`,
`tests/_guion_compat_w3.py`, `tests/test_fixture_8_escenas.py`,
`tests/test_propiedad_equivalencia_r2.py`, `.scratch/r2-impl/w3/`.

0 ficheros de producto modificados; `herramientas/escena.py` (ESCENAS/ALIAS_DESTINO) intacto;
0 R3.

## 2 — Fixture A

- 8 escenas, slugs y orden exactos; `validar_guion(A) == []`; carga por `GuionAventura` y
  renderiza por W2 sin bypass.
- `aliases_destino` = `ALIAS_DESTINO` exacto (44 entradas).
- `iluminacion=None` en las 8 (NOT SPECIFIED).
- Formalización: `obj:llave` en `camara_sellada` y un acceso con `cerradura` por condición
  (camara→objeto llave; biblioteca→condición `atado`), sin topología inventada.

## 3 — Fixtures B

`guion_capacidades/{ventanas,ocultos,dm_only,tesoros,topologias}.json`: 5 guiones válidos con
ventana / OCULTO / DM-only / tesoro / topología. Sin contaminar la fixture A (ids disjuntos).

## 4 — Gates

| gate | comando | resultado |
|---|---|---|
| W3 focal | `PYTHONPATH=src pytest tests/test_fixture_8_escenas.py tests/test_propiedad_equivalencia_r2.py -q` | **27 passed** |
| W0 regresión | `tests/test_guion_esquema.py` | 34 passed |
| W1 regresión | `tests/test_guion_loader.py tests/test_guion_validadores.py` | 30 passed |
| W2 regresión | `tests/test_render_guion.py` | 24 passed |
| R3 smoke | licencia+esquema+loader+contenido | 56 passed |
| auditoría | `tests/test_auditoria_rutas_mutacion.py` | 70 passed |
| suite completa | `PYTHONPATH=src pytest -q` | **3803 passed** (296.35 s) |
| ruff check / format | `src tests scripts` | All checks passed / 337 files |
| mypy | `src/dm_agent` | Success: no issues in 104 source files |
| check_perfil / check_linea_base | scripts | ✓ / ✓ |

- **Baseline integrada:** 3776.
- **Final:** **3803** = 3776 + **27** tests W3. Delta exacto; 0 tests retirados.

## 5 — Sensitivities (copia aislada `/tmp/w3sens`, restaurada/borrada; `diff -q` idéntico)

| # | mutante | test objetivo | resultado |
|---|---|---|---|
| S1 | cambiar un string de `riesgos` | `test_equivalencia_8_escenas` | **RED** |
| S2 | invertir `opciones_sugeridas` | `test_equivalencia_8_escenas` | **RED** |
| S3 | vaciar `efectos_de_entrada` de camara | `test_proyeccion_compatibilidad_equivalente` | **RED** |
| S4 | `a_dict()` conserva `None` (serializa clave presente) | `test_proyeccion_compatibilidad_equivalente` | **RED** |
| S5 | cambiar target de un alias global | `test_aliases_globales_exactos` | **RED** |
| S6 | cambiar dirección/índice del MD5 | `test_md5_rotacion_exacta` | **RED** |
| S7 | `resolver_destino` devuelve passthrough (legacy success) | `test_p18_unknown_destino_cambio_por_autoridad` | **RED** |
| S8 | fabricar `iluminacion` en una escena `None` | `test_fixture_iluminacion_no_fabricada` | **RED** |

## 6 — Invariantes / fronteras

- **LEGACY RUNTIME:** UNCHANGED; `ESCENAS`/`ALIAS_DESTINO` intactos; W3 no cablea la tool.
- **Fixture A:** canónica para la regresión, **no** autoridad de runtime (W5).
- **R3 COUPLING:** 0.
- **P-18:** único cambio por autoridad; FAIL-CLOSED.
- **TEST DEF MAP:** 112 / KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0 (migración en W5).
- L-01/L-02/L-03 y LOWs W0/W1/W2: no tocados.

## 7 — Hallazgos

- **Product bugs:** 0. **Plan blockers:** 0 (L-02, ruta de evaluación de condiciones, sigue
  tracked y se resolvió localmente en la fixture A/W5).
- Estado: W3 focal 27; full 3803; quality GREEN; staged 0; commit NONE.
  **READY FOR SOL R2-W3 REVIEW.**
