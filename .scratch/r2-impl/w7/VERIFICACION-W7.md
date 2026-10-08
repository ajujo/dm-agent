# VERIFICACION-W7 — R2 W7: conformance final / documentación

> **Conformance artifact (not committed).** Base
> `8b22eda84c0630ec593ce3e0a0cc2015b2541a84`. Worktree `~/Lab/Workspace/dm-agent-r2-w7`,
> branch `r2-w7`. Modo: **conformance/docs only**; **0 semantic product delta**.
>
> **Import provenance:** `PYTHONPATH=src`; `dm_agent.__file__` =
> `~/Lab/Workspace/dm-agent-r2-w7/src/dm_agent/__init__.py`.

---

## 0 — Preflight / product-diff guard

```
HEAD   -> 8b22eda84c0630ec593ce3e0a0cc2015b2541a84   OK
branch -> r2-w7                                       OK
staged -> 0; tracked clean
src/dm_agent tree (base == now): b4c5d7e47b4cb82da44e6a4f66e8b99663f8eed8
git diff HEAD -- src/ scripts/migraciones/ : ∅  (semantic product delta = 0)
```

## 1 — H1 / autoridad de script

- Fuente canónica: `GuionAventura` estructurado versionado; Markdown derivado y
  regenerable; sin round-trip.
- Producto: 0 referencias a `ESCENAS`/`ALIAS_DESTINO`/`normalizar_destino`/`_seleccionar_*`
  (barrido AST de `src/` = `[]`). Referencias a `ESCENAS` en tests = oráculo test-only
  (clasificado; no autoridad de runtime).

## 2 — Contabilidad final

- Property map: **45 → 45 / 44 preserved / P-18 only / 0 retired / 0 unexplained**.
- Test def map: **112 = KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0**.
- `retiradas.jsonl` = disposición de nodos de test, no retirada semántica.

## 3 — Gates

| gate | comando | resultado |
|---|---|---|
| W0–W3 | `test_guion_{esquema,loader,validadores}.py test_render_guion.py` | **88 passed** |
| W3/W5 equivalencia | `test_escena_estructurada.py test_propiedad_equivalencia_r2.py test_fixture_8_escenas.py` | **55 passed** |
| W4 anti-spoiler | `test_anti_spoiler.py test_disclosure_boundary.py` | **44 passed** |
| W6 `M` v3 | `test_migracion_002_v2_a_v3.py test_coherencia_escena_capitulo.py test_migracion_v3_produccion.py` | **26 passed** |
| R1 conformance+crash | `test_conformance_r1_0{5,6}.py` + crash/durable | **238 passed** |
| validadores/loader/render | `test_guion_validadores.py test_guion_loader.py test_render_guion.py` | **54 passed** |
| auditoría | `test_auditoria_rutas_mutacion.py test_w9_tool_coverage.py` | **73 passed** |
| **FULL** | `PYTHONPATH=src pytest -q` | **4026 passed** (329.13 s) |
| `ruff check` / `ruff format --check` | — | All checks passed / 357 files |
| `mypy` / `check_perfil` / `check_linea_base` | — | 112 files / ✓ / ✓ |

## 4 — Invariantes verificados

| invariante | resultado |
|---|---|
| SCRIPT AUTHORITY | `GuionAventura` ONLY |
| ESCENAS / ALIAS_DESTINO runtime | 0 |
| 8-scene strict equivalence | GREEN |
| PROPERTY MAP | 45→45 / 44 preserved / P-18 only / 0 retired / 0 unexplained |
| TEST DEF MAP | 112 = 44/46/22/0 |
| ANTI-SPOILER (4 superficies) | GREEN |
| COMPAT projection | SOUND (pura, determinista, no persistida, separada de DM/Jugador) |
| MD5 | EXACT |
| ALIASES | 44 EXACT; precedencia ID→GLOBAL→LOCAL→FAIL |
| CONDITION ROUTE | DESTINATION (`Acceso.cerradura.requisito`) |
| M VERSION | 3 |
| I-M1 | SOUND (load-bearing en admisión) |
| PRODUCTIVE v2→v3 | SOUND (derivación autoritativa; ambiguo ⇒ `""`) |
| 001/002 chain | v1→001→v2→002→v3; 001 emite v2 |
| L3 / L4 / L5 | PRESERVED / RECOVERY_REQUIRED / RECOVERY_REQUIRED |
| CRASH A/B/C/D | SOUND (old coherent pair o new coherent pair) |
| DoD R2 | SATISFIED (ver `W7-CONFORMANCE-MATRIX.md`) |
| R3 COUPLING | 0 |
| R4 LEAK | 0 |
| H1 | SOUND |

## 5 — Sensibilidad (reutilizada, sin bytes revisados cambiados)

Mutantes load-bearing reproducidos en sus waves (aislados, sin residuo):
W4 nested/OCULTO/futuro → RED; W5 ESCENAS-fallback / precedencia / P-18 / MD5 / condición
→ RED; W6 misma-efecto / divergencia / migración ambigua / backup → RED. Ningún byte de
producto/test revisado cambió desde esos cierres, por lo que se citan los resultados
verificados.

## 6 — Fronteras de docs

- No se reescribe ningún historial REJECT; se preservan correcciones y cierres.
- Artefactos W7: `W7-CONFORMANCE-MATRIX.md`, `R2-FINAL-CLOSURE-MATRIX.md`,
  `VERIFICACION-W7.md`.
- LOWs carried forward con disposición explícita (ver `R2-FINAL-CLOSURE-MATRIX.md` §6).

## 7 — Veredicto

R2-W7 COMPLETE, PENDING SOL FINAL REVIEW. Integración W0–W6 conforme al contrato congelado,
sin cambios de producto. **READY FOR SOL R2 FINAL REVIEW.**
