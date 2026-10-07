# VERIFICACION-SOL-W4 — Revisión adversarial de implementación (R3 Wave 4)

- **Rol:** reviewer adversarial de implementación · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `17fe15b339d3ed1b345cebb57740dedff7cb55f0` · `~/Lab/Workspace/dm-agent-r3-w4` · rama `r3-w4`.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `17fe15b339d3ed1b345cebb57740dedff7cb55f0` ✅ |
| branch | `r3-w4` ✅ |
| staged | 0 ✅ |
| diff real (tracked) | `esquemas/__init__.py`, `personaje/identidad.py` |
| nuevos (untracked) | `esquemas/personaje.py`, `personaje/creacion.py`, `tests/test_personaje_creacion.py`, evidencia |
| `PYTHONPATH=src`; `dm_agent.__file__` | `/home/ajujo/Lab/Workspace/dm-agent-r3-w4/src/dm_agent/__init__.py` ✅ |

Sin ediciones colaterales: `compendio/` diff 0, R2 diff 0, R1/R0 diff 0.

## 1 — Método

Lectura íntegra del plan R3 y de los ocho artefactos de la autoridad, el RECON, los reviews
integrados W0–W3 (SOURE-MAP W2, Sol W2, Sol W3) y el código real. Sondas read-only fuera de
los tests (`/tmp`) para equipamiento↔CA, matriz de CA, tipos de ID y pureza. Reproducción de
la suite y gates declarados.

## 2 — Hallazgos

### F1 · MODERATE · Equipamiento y CA se contradicen (R3-W4-A2)

**Autoridad.**
- Plan, «Tabla de valores iniciales» (`…asistido.md:104-118`): `equipo_inicial` tiene por
  **fuente el catálogo (SRD)**; `ca_base_equipo`/`tope_destreza`/`escudo` son datos del
  **paquete de creación de la clase** y R3 aplica la aritmética mínima.
- Plan, Task 7 (`:373-378`): `construir_ficha` debe ser **coherente** (IDs + display +
  `inventario`).
- `VERIFICACION-SOL-PLAN-R3-CLOSURE.md:196-198` (riesgo residual 3): el paquete de equipo
  debe fijarse de forma **determinista y única** por clase «para que
  `ca_base_equipo`/`tope_destreza`/`escudo` sean unívocos».
- `personaje/catalogo.py:74`: «R3 no tiene catálogo de objetos: el paquete de cada clase
  **es** el conjunto de referencia».
- W2 Sol review L-1: la interpretación de armadura pesada se difiere a W4 (fórmula), pero
  no autoriza variar el paquete.

**Fichero/línea.**
- `src/dm_agent/esquemas/personaje.py:44` — `equipo_inicial: list[ItemEquipoInicial] | None`.
- `src/dm_agent/personaje/creacion.py:214-231` (`_inventario_efectivo`) usa
  `elecciones.equipo_inicial` si viene.
- `src/dm_agent/personaje/creacion.py:186` (`ca = paquete.ca_base_equipo + … + paquete.escudo`)
  siempre usa el paquete de clase, **nunca** el inventario efectivo.
- `src/dm_agent/personaje/creacion.py:258` (`calcular_valores_iniciales(clase, …)`) confirma
  que la CA no recibe el inventario.
- Test que sella la semántica no autorizada:
  `tests/test_personaje_creacion.py:194` (`…equipo_subconjunto_del_paquete_ok`).

**Reproducción** (read-only, `PYTHONPATH=src`):

```
fighter  equipo_inicial=[]         -> inventario=[]                 ca=16
fighter  equipo_inicial=[espadon]  -> inventario=['espadon']        ca=16
fighter  cota equipado=False       -> inventario=['cota'](equipado=False) ca=16
cleric   equipo_inicial=[]         -> inventario=[]                 ca=14   (escudo +2 fantasma)
cleric   sin escudo                -> inventario=['camisa','maza']  ca=14
```

Código: `construir_ficha(EleccionesPersonaje(..., equipo_inicial=[]), catalogo)` devuelve una
`Ficha` con `inventario == []` y `ca == 16` (fighter) / `ca == 14` (cleric).

**Impacto en estado persistido.** La `Ficha` pasa el esquema (no valida inventario↔CA) y, en
W6, se persistiría una ficha sin armadura/escudo con CA derivada del paquete. R4-04
recalcularía desde el inventario real y contradiría el valor R3 ya guardado. El `equipado`
ni siquiera se consulta. Es una incoherencia mecánica durable, no cosmética.

**¿Está autorizado?** No de forma explícita. El plan lista `equipo_inicial` en
`EleccionesPersonaje` y valida `objeto_id inexistente`, pero **no** describe selección por
subconjunto ni la relación inventario→CA; la autoridad congelada fija un paquete único y
determinista con CA unívoca. El contrato del implementador
(`.scratch/r3-impl/w4/W4-CONTRACT.md` §5) amplía la semántica a «subconjunto editado», que
el plan no concede. El prompt define explícitamente este caso como MODERATE («equipment and
CA contradict»).

**Corrección mínima.** Derivar inventario y entradas de CA de la **misma** fuente. Opción
preferente (coherente con W2/closure): usar siempre
`clase.paquete_creacion.equipo_inicial` para el inventario y no aceptar overrides que alteren
el paquete; retirar/ajustar la semántica de subconjunto y su test. Alternativa si se decide
autorizar edición: rechazar cualquier equipo que cambie la armadura/escudo de los que depende
la CA o recalcular la CA desde el inventario efectivo (imposible en R3 sin catálogo de
objetos). No se implementa aquí.

### LOW (no bloqueantes)

- **L1 · duplicados/`cantidad`.** `validar_elecciones` no rechaza `objeto_id` repetidos ni
  manipulación de `cantidad` (`creacion.py:134-139`): `[cota(1), cota(5)]` produce
  `inventario` duplicado con `validar_elecciones(...) == []`. Subordinado a F1.
- **L2 · `equipado` ignorado para CA.** Consistente con F1; si el inventario es la fuente,
  `equipado=False` debería retirar la contribución.
- **L3 · taxonomía de error.** `construir_ficha` con `personaje_id` explícito inválido lanza
  `PersonajeIdInvalido`, no `ErrorCreacion` (`creacion.py:234-259` → `resolver_personaje_id`).
  Tipado y determinista; sin impacto mecánico. El plan no exige unificar la taxonomía.
- **L4 · API pública.** `calcular_valores_iniciales` es importable y podría usarse como
  recalculadora de CA; hoy no tiene consumidores. No es un motor de equipo, pero conviene
  mantenerla como detalle de creación.

## 3 — Preguntas primarias

### R3-W4-A1 · Personaje_id — **A**

El plan Task 6 (`:359-362`) asigna a W4 `generar_personaje_id(nombre)` y el algoritmo F-7
(base, normalización, `nombre_no_derivable`) como **candidato no persistente**; W6 posee
colisión (`personaje_id_ocupado`), reserva y publicación. La implementación coincide:
`generar_personaje_id`/`validar_personaje_id` (identidad.py) y `resolver_personaje_id`
(creacion.py) son puros; **cero** escaneo de ficheros, `mtime`, `random`, sufijos o
persistencia (verificado por grep). **Decisión: A — derivación/sintaxis en W4; colisión +
creación durable en W6.** Sin scope creep.

### R3-W4-A2 · Equipamiento↔CA — **MODERATE** (F1)

Ver arriba. El pleno completo puede omitir/alterar armadura y escudo y la CA sigue saliendo
del paquete fijo; no autorizado explícitamente.

### R3-W4-A3 · Cierre LOW armadura pesada — **SOUND**

La fórmula literal `min(mod, tope)` con `tope=0` penalizaría la Des negativa, y W2/Sol L-1
asignó expresamente la corrección de la fórmula a W4. El caso `tope_destreza == 0 → 0` es el
cierre autorizado, no una reescritura de mecánica SRD. Probado: fighter Des 8 → CA 16; Des 20
→ CA 16. **CLOSED.** (Independiente de F1: la CA sale del paquete, lo cual es correcto; el
defecto es permitir que el inventario diverja del paquete.)

## 4 — Resto de verificaciones

| # | Punto | Resultado |
|---|---|---|
| 3 | Pureza: snapshot de FS sin cambios; 0 eventos, 0 COMMIT, 0 `M` | ✅ |
| 4 | Sin registro de tools (`TOOLS_LECTURA`/`crear_tools_personaje` intactos) | ✅ |
| 5 | Flujo rápido: IDs→catálogo, `sugerencia_atributos`, paquete W2, display derivado, determinista | ✅ |
| 6 | Flujo completo: atributos explícitos admitidos y recalculados | ✅ |
| 7 | `equipado` coherente con la fuente de CA | ❌ (F1/L2) |
| 8 | Validación equipo: `objeto_id` ajeno rechazado; duplicados no (L1) | ⚠️ |
| 9 | Sugerencia no restringe el flujo completo | ✅ |
| 10 | Identidad canónica real; `paladin` falla; `validar_identidad_canonica` antes de retornar | ✅ |
| 11 | Legacy intacto; W4 no escribe/migra fichas | ✅ |
| 12 | `hp_max = dado_golpe + mod(CON)`; `hp_actual = hp_max`; CON 8/10/20 verificado | ✅ |
| 13 | `bonificador_competencia = 2` | ✅ |
| 14 | Sin motor de CA/equipo general | ✅ |
| 15 | Pesada Des 8 → 16 | ✅ |
| 16 | Pesada Des alta → 16 | ✅ |
| 17 | Medio Des 8 → 14 (negativo se aplica) | ✅ |
| 18 | Medio Des alta → 17 | ✅ |
| 19 | Sin tope Des 8 → rogue 10 / wizard 9 | ✅ |
| 20 | Sin armadura wizard 10 + mod | ✅ |
| 21 | Orden de `Atributos` y modificador correctos | ✅ |
| 22 | Edición completa recalcula hp/ca desde atributos explícitos | ✅ |
| 23 | Dominio 1–30 de `Atributos`; sin point-buy | ✅ |
| 24 | Procedencia: valor + `fuente` + `metodo` por valor; sin DSL | ✅ |
| 25 | Sin staleness: `metodo` describe la fórmula fija realmente usada | ✅ (para el paquete; ver F1) |
| 26 | Equipo W2 → `ObjetoInventario` (id/nombre/cantidad/equipado), sin daño/peso/oro | ✅ (cuando no hay override) |
| 27 | Caster = identidad, sin conjuros | ✅ |
| 28 | `competencias` ausente | ✅ |
| 29 | Sin skill/salvaciones/daño/hechizos/XP; sin `calcular_ca` runtime | ✅ |
| 30 | ID: regex `^[a-z0-9_]{1,64}$`, slug NFKD, sin random/mtime/FS | ✅ |
| 31 | Sin `personaje_id_ocupado` durable ni sobrescritura/R0-03 | ✅ |
| 32 | `construir_ficha` in-memory, sin `guardar`/ruta/evento, identidad validada | ✅ |
| 33 | `ErrorCreacion` determinista; `NombreNoDerivable`/`PersonajeIdInvalido` tipados | ✅ |
| 34 | H2 byte-idéntico, 4+4+4 | ✅ |
| 35 | H-COMPENDIO no implementado | ✅ |
| 36 | 38 tests; ningún test cubre inventario reducido vs CA (por eso F1 no se detecta) | ❌ (cobertura) |
| 37 | Sondas obligatorias de F1 ejecutadas | ✅ (ver F1) |
| 38 | Sensibilidad reportada reproduce; mutación de coerción inventario↔CA no detectada | ✅/⚠️ |
| 39 | W5/W6/W7 ausentes | ✅ |
| 40 | R2 coupling 0 | ✅ |
| 41 | R3 W0–W3 (118) y R2 (88) verdes | ✅ |

## 5 — Corridas y calidad

| Suite | Resultado |
|---|---|
| W4 focal | **38 passed** |
| R3 W0–W3 | **118 passed** |
| R2 guion | **88 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **3862 passed** (5:09) |

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 342 |
| `mypy src/dm_agent` | ✅ 107 |
| `check_perfil` | ✅ |
| `check_linea_base` | ✅ |

## 6 — Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `…/dm-agent-r3-w4/src/dm_agent/__init__.py` |
| BASE | PASS |
| W4 OWNERSHIP | SOUND |
| WRITES | 0 |
| TOOLS | 0 |
| EVENTS | 0 |
| R3-W4-A1 PERSONAJE_ID | **A** (candidato W4; colisión/persistencia W6) |
| QUICK FLOW | SOUND |
| FULL FLOW | **GAP** (override de equipo no autorizado) |
| R3-W4-A2 EQUIPMENT↔CA | **MODERATE — contradictorio** |
| CANONICAL IDENTITY | SOUND |
| HP | SOUND |
| PROFICIENCY | SOUND |
| R3-W4-A3 HEAVY LOW | **SOUND — CLOSED** |
| HEAVY NEGATIVE DEX | SOUND |
| MEDIUM NEGATIVE DEX | SOUND |
| MEDIUM CAP | SOUND |
| UNCAPPED NEGATIVE DEX | SOUND |
| UNARMORED | SOUND |
| PROCEDENCIA | SOUND |
| INITIAL EQUIPMENT | SOUND (sin override) / GAP con override |
| CASTER | IDENTITY ONLY |
| COMPETENCIAS | ABSENT |
| SPELLS | ABSENT |
| GENERAL RULE ENGINE | NONE |
| W5 | ABSENT |
| W6 | ABSENT |
| W7 | ABSENT |
| H2 | UNCHANGED |
| H-COMPENDIO | DEFERRED |
| R2 COUPLING | 0 |
| W4 | 38 |
| FULL | 3862 |
| QUALITY | GREEN |
| STAGED | 0 |

## 7 — Veredicto

**R3-W4 SOL REVIEW — REJECT.**

- **1 Critical: 0**
- **1 Moderate: F1 (equipamiento↔CA contradictorios, R3-W4-A2)**
- 4 LOW no bloqueantes (L1–L4).

**Finding F1 — MODERATE**
- **Autoridad:** plan §Tabla de valores iniciales (`:104-118`), Task 7 (`:373-378`);
  `VERIFICACION-SOL-PLAN-R3-CLOSURE.md:196-198`; `personaje/catalogo.py:74`.
- **Fichero/línea:** `esquemas/personaje.py:44`; `personaje/creacion.py:134-139,186,214-231,258`;
  `tests/test_personaje_creacion.py:194`.
- **Reproducción:** `construir_ficha(fighter, equipo_inicial=[])` → `inventario=[]`, `ca=16`;
  `construir_ficha(cleric, equipo_inicial=[])` → `inventario=[]`, `ca=14`.
- **Impacto persistido:** W6 guardaría una `Ficha` sin armadura/escudo con CA del paquete; R4-04
  la contradeciría. `equipado=False` no altera la CA.
- **Corrección mínima:** unificar la fuente de inventario y CA en
  `clase.paquete_creacion.equipo_inicial` (o rechazar overrides que cambien armadura/escudo);
  ajustar la semántica de subconjunto y su test.

W4 es puro, determinista y read-only; identidad canónica, HP, competencia, cierre de armadura
pesada y frontera R3/R4 son sólidos. El único defecto es la coherencia equipamiento↔CA, que
alcanza estado durable vía W6.

NO corrections made. Y PARA.
