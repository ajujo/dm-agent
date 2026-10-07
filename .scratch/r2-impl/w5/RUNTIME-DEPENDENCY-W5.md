# RUNTIME-DEPENDENCY-W5 — dependencia productiva de `ESCENAS`/`ALIAS_DESTINO`

> **Evidence artifact.** Base `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8`.
> Guarda AST (LOW-7) + conductual sobre `src/`.

## 1 — Símbolos retirados

| símbolo legacy | ¿en `src/`? | disposición |
|---|---|---|
| `ESCENAS` | **0** (solo nombrarlo en docstring/W5-CONTRACT) | retirado del runtime |
| `ALIAS_DESTINO` | **0** | retirado del runtime |
| `normalizar_destino` | **0** | sustituido por `resolver_destino` |
| `_seleccionar_escena` | **0** | eliminado |
| `_seleccionar_opciones_escena` | **0** | sustituido por `_rotar_opciones_md5` |

Barrido AST de `src/**/*.py` (nombres `Name`/`Attribute`): `[]`.

## 2 — Guardas de test

- `test_escena_estructurada.py::test_ast_sin_dependencia_de_escenas`: AST del módulo
  producto; `ESCENAS`/`ALIAS_DESTINO`/`normalizar_destino`/`_seleccionar_*` ausentes.
- `test_escena_estructurada.py::test_modulo_no_expone_escenas_ni_alias_destino`:
  `hasattr` falso para ambos símbolos (no quedan como datos alcanzables).
- `test_escena_estructurada.py::test_sin_aventura_activa_falla`: sin guion resoluble ⇒
  `ok=False` (no fallback).

## 3 — Sensibilidad de la guarda

Mutante aislado: declarar `ESCENAS = {}` y consultarlo en `resolver_destino` ⇒
`test_ast_sin_dependencia_de_escenas` + `test_modulo_no_expone_escenas_ni_alias_destino`
**RED**. Restaurado sin residuo.

## 4 — Fuentes de test

`tests/_escena_runtime_w5.py` carga la fixture A y monta el guion; `tests/_regreso/
linea_base.jsonl` conserva las defs vivas. `guion_8_escenas_oracle.json` es el oráculo
congelado (test-only). Ninguno es alcanzable por el runtime de producto.
