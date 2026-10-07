# VERIFICACION-SOL-W4-CLOSURE — Revisión adversarial de cierre de F1 (equipamiento ↔ CA)

- **Rol:** reviewer adversarial de cierre · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** CLOSURE REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `17fe15b339d3ed1b345cebb57740dedff7cb55f0` · `~/Lab/Workspace/dm-agent-r3-w4` · rama `r3-w4`.
- **Objeto:** cierre de F1 / R3-W4-A2 tras `CORRECCION-W4-F1.md`.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `17fe15b339d3ed1b345cebb57740dedff7cb55f0` (== base) ✅ |
| branch | `r3-w4` ✅ |
| staged | 0 ✅ |
| commit | ninguno ✅ |
| `PYTHONPATH=src`; `dm_agent.__file__` | `/home/ajujo/Lab/Workspace/dm-agent-r3-w4/src/dm_agent/__init__.py` ✅ |
| `VERIFICACION-SOL-W4.md` | intacto; contiene `F1 · MODERATE` y `R3-W4 SOL REVIEW — REJECT` ✅ |

## 1 — Pregunta primaria de cierre

**¿Puede un resultado W4 exitoso tener un `Ficha.inventario` que difiera mecánicamente del
equipo usado para calcular `Ficha.ca` y su procedencia? → NO.**

`_inventario_del_paquete(clase)` (`creacion.py:247-260`) materializa **siempre**
`clase.paquete_creacion.equipo_inicial`; `calcular_valores_iniciales` usa `clase.paquete_creacion`
(`ca_base_equipo`/`tope_destreza`/`escudo`) y `construir_ficha:303` conecta el inventario con
esa función. Es la misma fuente por construcción.

## 2 — Corrección y alcance

- Producto: `src/dm_agent/personaje/creacion.py`.
  - `_firma_equipo` (`:106`) → `objeto_id → (nombre, cantidad, equipado)`, `None` si hay ids repetidos.
  - `_equipo_coincide_paquete` (`:120`) → igualdad de firmas; `validar_elecciones` (`:165`) la exige.
  - `_inventario_del_paquete` (`:247`) → inventario canónico.
- Tests: `tests/test_personaje_creacion.py` (subconjunto-positivo eliminado; +12 netos).
- Docs: `CORRECCION-W4-F1.md`, `W4-CONTRACT.md` §5.
- Sin cambios en `esquemas/personaje.py`, `identidad.py`, H2, R5/R6/R7 ni R4.
- **Sin scope creep** W5/W6/W7/R4.

## 3 — Sondas (read-only, `PYTHONPATH=src`)

### Flujo rápido (todas las clases)

| clase | inventario == paquete | CA |
|---|---|---|
| fighter | ✅ | 16 |
| cleric | ✅ | 14 |
| rogue | ✅ | 13 |
| wizard | ✅ | 11 |

### Positivo

- Paquete exacto → aceptado; inventario canónico; CA del paquete.
- Paquete en orden invertido → aceptado (semántica por `objeto_id`, conjunto con ids únicos;
  el catálogo no da significado al orden) y el inventario resultante sigue siendo el canónico.

### Negativos (todos `ErrorCreacion` determinista)

| Caso | Resultado |
|---|---|
| `equipo_inicial=[]` | REJECT |
| solo arma (`[espadon]`) | REJECT |
| sin cota de malla | REJECT |
| cleric sin escudo | REJECT (sin +2 fantasma) |
| `equipado` invertido | REJECT |
| cantidad alterada | REJECT |
| nombre alterado | REJECT (la igualdad incluye display) |
| item ajeno | REJECT |
| **duplicado idéntico** (`[cota, cota, …]`) | **REJECT** |
| **duplicado con cantidad alterada** | **REJECT** |

**Edge case duplicados (primario).** `_firma_equipo` devuelve `None` en cuanto repite
`objeto_id`, así que un duplicado —idéntico o con tupla distinta— nunca colapsa a un dict que
pase la igualdad. Verificado en ejecución, no solo por test.

### Coherencia CA

- fighter Des 14 → 16; Des 8 → 16; Des 20 → 16 (pesada ignora Des, incl. negativa).
- cleric Des 8 → 14 (negativo se aplica); Des 20 → 17 (positivo recortado a +2); escudo real
  presente/equipado en el inventario.
- rogue Des 8 → 10 (sin tope, negativo aplica).
- wizard Des 8 → 9; sugerencia por defecto (Des 12) → 11 (10 + mod, sin armadura fantasma).

### Procedencia

`fuente = srd_5.2.1`; `ca.metodo = ca_base_equipo + min(mod(destreza), tope_destreza) + escudo`
(y variante pesada). El escudo/armadura referidos están en el inventario; no hay afirmación
de piezas ausentes.

### Edición completa

Atributos explícitos válidos (p. ej. todos 10) siguen aceptándose y recalculan hp/ca
(`hp=10`, `ca=16`). La corrección no convierte el flujo completo en quick-only; solo fija el
equipo, que W4 no puede generalizar.

### Pureza

Snapshot de FS sin cambios; `storage/` ausente; 0 escrituras, 0 eventos, 0 COMMIT.

## 4 — Resto de verificaciones

| # | Punto | Resultado |
|---|---|---|
| 24 | R3-W4-A1: `generar_personaje_id`/`validar_personaje_id` puros; `resolver_personaje_id` sin colisión/escaneo/sufijo | ✅ sin regresión |
| 25 | R3-W4-A3: `tope_destreza==0 → 0` intacto | ✅ sin regresión |
| 31 | W5 read tools / W6 creación / W7 selección | ABSENT |
| 32 | H2 `compendio/` diff 0, 4+4+4 | ✅ |
| 33 | sin motor de armadura/equipo/armas/objetos, hechizos, skills, XP | ✅ |
| 34 | tests pinnean empty/weapon-only/armor-missing/shield-missing/equipped-mutation/duplicates/foreign/exact-positive | ✅ |
| 35 | sensibilidad independiente (abajo) | ✅ |
| 30 | pureza | ✅ |

## 5 — Sensibilidad independiente (copias `/tmp/w4c-sens`)

Control `base`: **50 passed**.

| Mutante | Resultado |
|---|---|
| `m_subset` (aceptar subconjunto) | **11 failed** |
| `m_inventario` (inventario diverge del paquete) | **3 failed** |
| `m_dup` (quitar la guarda de duplicados) | **1 failed** |
| `m_heavy` (`min(mod,0)` viejo) | **1 failed** |
| `m_medium` (recortar el negativo) | **4 failed** |
| `m_prov` (procedencia omitida) | **1 failed** |

Sin residuo: control final **50 passed**. Evidencia:
`.scratch/r3-plan/evidencia/wave-4/sensibilidad-f1-closure.txt`.

## 6 — Corridas y calidad

| Suite | Resultado |
|---|---|
| W4 focal | **50 passed** |
| R3 W0–W3 | **118 passed** |
| R2 guion | **88 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **3874 passed** |

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 342 |
| `mypy src/dm_agent` | ✅ 107 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |

## 7 — Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `…/dm-agent-r3-w4/src/dm_agent/__init__.py` |
| BASE | PASS |
| ORIGINAL REVIEW | PRESERVED |
| F1 | **CLOSED** |
| R3-W4-A1 | **NO REGRESSION** |
| R3-W4-A2 | **CLOSED** |
| R3-W4-A3 | **NO REGRESSION** |
| EQUIPMENT POLICY | **EXACT PACKAGE** |
| EMPTY OVERRIDE | REJECT |
| SUBSET | REJECT |
| ARMOR OMIT | REJECT |
| SHIELD OMIT | REJECT |
| EQUIPPED MUTATION | REJECT |
| DUPLICATE ID | REJECT |
| FOREIGN ITEM | REJECT |
| EXACT PACKAGE | ACCEPT |
| INVENTORY↔CA | COHERENT |
| PHANTOM ARMOR | IMPOSSIBLE |
| PHANTOM SHIELD | IMPOSSIBLE |
| HEAVY NEG DEX | SOUND |
| MEDIUM NEG DEX | SOUND |
| UNCAPPED | SOUND |
| PROCEDENCIA | COHERENT |
| FULL ATTRIBUTES | EDITABLE |
| WRITES | 0 |
| TOOLS | 0 |
| EVENTS | 0 |
| L1 | **SUBSUMED/CLOSED BY F1** (la igualdad de paquete rechaza duplicados y cantidad alterada; sin validación genérica añadida) |
| L2 | **SUBSUMED BY F1** (cualquier mutación de `equipado` rompe la igualdad; sin mecánica de equipar) |
| L3 | TRACKED |
| L4 | TRACKED |
| W5/W6/W7 | ABSENT |
| H2 | UNCHANGED |
| W4 | 50 |
| FULL | 3874 |
| QUALITY | GREEN |
| STAGED | 0 |

## 8 — Veredicto

**R3-W4 SOL CLOSURE — APPROVED**

- **0 Critical · 0 Moderate**
- **F1: CLOSED** — no existe ningún resultado W4 exitoso con inventario y CA/procedencia que
  describan equipos distintos.

```
R3-W4-A1: NO REGRESSION
R3-W4-A2: CLOSED
R3-W4-A3: NO REGRESSION
EQUIPMENT: EXACT DETERMINISTIC CLASS PACKAGE
SUBSET: REJECTED
INVENTORY↔CA: COHERENT
PHANTOM ARMOR: IMPOSSIBLE
PHANTOM SHIELD: IMPOSSIBLE
HEAVY-ARMOR LOW: CLOSED
PROCEDENCIA: COHERENT
FULL FLOW: EDITABLE WITHIN W4-REPRESENTABLE FIELDS
WRITES: 0   TOOLS: 0   EVENTS: 0
L1: SUBSUMED/CLOSED BY F1   L2: SUBSUMED BY F1
L3: TRACKED   L4: TRACKED
W5/W6/W7: NOT IMPLEMENTED
H2: UNCHANGED 4+4+4
FOCAL: 50   FULL: 3874
QUALITY: GREEN
```

**READY TO COMMIT R3-W4.**

NO corrections made. Y PARA.
