# ADJUDICACIÓN — CORRECCIÓN FINAL W12 · F-03 (PACKAGE-IMPORT / RELATIVE-IMPORT / FAIL-CLOSED)

> Ticket: R1-05 W12 (guards/escape-hatch closure). HEAD `13a82da`, 0 staged, sin commit.
> Finding de origen: `VERIFICACION-SOL-W12-F01-F02-MICRO-CLOSURE.md` §5 — **F-03,
> Moderate** (0 Critical, 1 Moderate). Autoridad: NK4.8, NK11.8/I-W8, PLAN §W12.
>
> Regla aplicada: corregir **sólo** F-03 y sus tests/evidence. No se reabre F-01 ni los
> guards aprobados (G-W12-2/G-W12-3/G-W12-4). `src/` no cambia más allá de los `+35` ya
> W12 de `nucleo/bucle.py`.

---

## 0. Resumen

| finding | severidad | clasificación | estado |
|---|---|---|---|
| F-03 — alias de submódulo (`from pkg import sub`) y relativos no resueltos; skip silencioso (fail-open) | Moderate | STRUCTURAL GUARD GAP / FAIL-CLOSED | **CLOSED** |

Cero cambios de producto. Sólo `tests/_auditoria_w12_ast.py` y los dos ficheros de test
W12.

---

## 1. ROOT CAUSE

`Aliases.resolver` (antes):

- `Aliases._construir` sólo registraba `ImportFrom` con `nodo.module` no nulo; un
  `from . import sub` (módulo `None`, `level >= 1`) **no se registraba**.
- Los módulos relativos se guardaban crudos (`".mutaciones"`, `"..estado"`), sin
  normalizar contra el paquete, así que nunca casaban con las claves absolutas del
  universo.
- En `resolver`, al expandir una cadena `a.b.f`, sólo se consultaba `self.modulos`
  (alias de `import X as Y`), **nunca `self.simbolos`** (`from pkg import sub`). Un
  submódulo importado por `from` quedaba como módulo literal `"sub"`.
- En `_espec_de` y `construcciones_coordinador`, cuando el módulo resuelto no casaba, se
  devolvía `None`/se descartaba la construcción **en silencio** (fail-open).

Consecuencia: `from dm_agent.nucleo import mutaciones; mutaciones.MutadorFicha(...,
transiciones=None)` y `from dm_agent.estado import coordinador;
coordinador.CoordinadorUnidad(...)` quedaban GREEN; igual con relativos.

---

## 2. CORRECCIÓN

### 2.1 Modelo normalizado de símbolo (`Aliases`)

- `_modulo_absoluto(module, level, paquete)` normaliza relativos:
  `from . import x` → `dm_agent.nucleo.x`; `from .mutaciones import X` →
  `dm_agent.nucleo.mutaciones`; `from ..estado import x` → `dm_agent.estado`;
  `from ..estado.coordinador import X` → `dm_agent.estado.coordinador`.
- `_construir` registra **todo** `ImportFrom` (incluido `from . import sub`).
- `resolver` expande el primer componente de `a.b.f` tanto desde `self.modulos` como
  desde `self.simbolos`: `sub.Symbol` → `pkg.sub.Symbol`. Todo es AST, sin `substring`
  textual.

### 2.2 Fail-closed (§21)

- `nombres_universo(universo)` = nombres simples derivados por firma.
- `_prefijo_resoluble(func, aliases)` = el prefijo `a` de `a.b.f` es un alias de módulo
  conocido.
- `_motivo_no_resoluble(nodo, aliases, nombres)`: si el **nombre final** pertenece al
  universo R9 y el prefijo no es resoluble, emite
  `R9 linea N: <nombre> no resoluble/clasificado (NK4.8 fail-closed)`.
- `fallos_coordinador_no_resuelto(arbol)`: análogo para `CoordinadorUnidad`
  (`NK11.8 fail-closed`).
- **No overreach**: un call desconocido irrelevante (`misterio.helper_normal(...)`) no
  dispara fail-closed; sólo símbolos del universo/coordinador.

---

## 3. LOS REPROS DE F-03, INVERTIDOS

Sobre copia aislada (`/tmp/w12base` → `/tmp/w12cases/<caso>`), corridos desde dentro de
la copia mutada. Baseline: W12 focal **95 passed**.

| # | repro original (antes GREEN) | ahora | guard / mensaje |
|---|---|---|---|
| 1 | `from dm_agent.nucleo import mutaciones; mutaciones.MutadorFicha(..., transiciones=None)` | **RED** | `nucleo/_probe_fp.py probe_fp: R9 linea 5: MutadorFicha con transiciones=None (NK4.8)` |
| 2 | `from dm_agent.estado import coordinador; coordinador.CoordinadorUnidad(raiz, c)` | **RED** | `_probe_coord_fp.py:probe:5 CoordinadorUnidad fuera de owner (I-W11/NK11.8)` |
| 3 | relativos `from . import mutaciones` / `from .mutaciones import MutadorFicha` / `from .bucle import _crear_registro` + `transiciones=None` | **RED** | `R9 linea 5: MutadorFicha con transiciones=None`; `… _crear_registro con transiciones=None` |
| 4 | relativo `from ..estado import coordinador` + `coordinador.CoordinadorUnidad(...)` | **RED** | `_probe_coord_rel.py:probe:5 CoordinadorUnidad fuera de owner` |
| 5 | `misterio.MutadorFicha(..., transiciones=None)` (prefijo no resoluble) | **RED** | `R9 linea 2: MutadorFicha no resoluble/clasificado (NK4.8 fail-closed)` |
| 6 | `misterio.CoordinadorUnidad(raiz, c)` (prefijo no resoluble) | **RED** | `probe:2 CoordinadorUnidad no resoluble/clasificado (NK11.8 fail-closed)` |

**No-falsos-positivos** (GREEN): package-import y relativo **con** conmutador real;
coordinador package-import con owner + `despachador_interno`; call desconocido
irrelevante; árbol real entero.

**Regresión de los cierres previos** (sin cambios): `from X import Y as Z` RED,
`Name=None` RED, omisión RED, posicional RED, nuevo adaptador RED, segundo coordinador
(`bucle.py`/módulo nuevo/alias) RED, `open("w")` RED, helper writer RED, `open("r")`
GREEN, `json.dumps` GREEN.

---

## 4. DIFF Y FRONTERAS

```
M  src/dm_agent/nucleo/bucle.py           +35   (sin cambios nuevos; W12 original)
M  tests/test_auditoria_rutas_mutacion.py +160  (R9: package-import/relativo/fail-closed)
?? tests/_auditoria_w12_ast.py            (normalización de imports + fail-closed)
?? tests/test_auditoria_guards_r1_05.py   (G-W12-5: package-import/relativo/fail-closed)
```

- `git diff --stat src/` → sólo `bucle.py +35`. **0 cambios de producto.**
- W9/W10/W11: focal 58/49/49, intactas. R1-06: preserved. W13/W14: 0.

## 5. RESULTADOS

```
W12 focal (rutas_mutacion + guards_r1_05)   → 95 passed   (baseline 87; +8)
W11 focal                                    → 49 passed
W10 focal                                    → 49 passed
W9 focal                                     → 58 passed
históricos                                   → 198 passed
pytest -q                                    → 3192 passed (baseline 3184; +8)
ruff check / format --check                  → green (296 files formatted)
mypy src/dm_agent                            → green (90 files)
check_linea_base / check_perfil              → green, sin rebaseline
```

HEAD `13a82da`, 0 staged, sin commit. Pendiente micro-closure final de Sol.

## 6. HARD STOP — no disparado

No se cambió producto, ni se introdujo parser/import system general, ni allowlist amplia;
no se rompió ningún import/coordinador legítimo; no se reabrió F-01 ni se invadió
W13/W14/R1-06. La corrección es mínima y vive en tests/helpers.
