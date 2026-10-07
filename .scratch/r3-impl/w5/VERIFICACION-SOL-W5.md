# VERIFICACION-SOL-W5 — Revisión adversarial de implementación (R3 Wave 5)

- **Rol:** reviewer adversarial de implementación · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 correcciones, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8` · `~/Lab/Workspace/dm-agent-r3-w5` · rama `r3-w5`.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8` (== base) ✅ |
| branch | `r3-w5` ✅ |
| staged | 0 ✅ |
| diff real | `src/dm_agent/herramientas/planificadores_lectura.py` (M) + `src/dm_agent/herramientas/personaje.py`, `tests/test_tools_personaje.py` (nuevos) |
| `PYTHONPATH=src`; `dm_agent.__file__` | `/home/ajujo/Lab/Workspace/dm-agent-r3-w5/src/dm_agent/__init__.py` ✅ |

## 1 — Método

Lectura íntegra del plan R3 (Task 8) y los ocho artefactos de autoridad, en especial
`ACTIVE-CHARACTER-CONTRACT-R3.md`, `TEST-MAP-R3.md` y el cierre Sol del plan. Inspección del
código real y sondas read-only fuera de los tests (`/tmp`): pureza por hash de árbol,
semántica de `obtener_activo` en todos los estados, contrato de equipo W4 a través de las
tools, H2 y fronteras W6/W7. Suites declaradas y auditorías ejecutadas.

## 2 — Hallazgo

### F1 · MODERATE · `personaje.obtener_activo` aplica un fallback de «única ficha» no autorizado en W5 (R3-W5-A2)

**Autoridad.**
- Plan R3, Task 8 (`…asistido.md:402-421`): la única especificación de `obtener_activo` es
  «es lectura; la mutación se llama `personaje.seleccionar` y llega en W7». **No** define
  precedencia ni fallback.
- `ACTIVE-CHARACTER-CONTRACT-R3.md`: la precedencia (selección > combate > predecesor >
  única ficha > `None`) se introduce en `estado/commit.py::derivar_ejes_vivos` (§3), y el
  propio contrato la acota a **W7** (§4 «Costuras exactas a tocar (W7)», §5 «Contrato
  observable (tests W7)»). §1: `null` = «sin personaje activo confirmado».
- Ausencia de cualquier mención de «única ficha» para `personaje.obtener_activo` en
  `TEST-MAP-R3.md`, `RISK-MAP-R3.md`, `PLAN-CORRECTION-R3.md` y el RECON.

**Tool:** `personaje.obtener_activo`.
**Fichero/línea:** `src/dm_agent/herramientas/personaje.py:226-227`
(`if len(fichas) == 1: return self._ficha_activa(..., fuente="unica_ficha")`), documentado en
el docstring del módulo (`:7-8`) y en el de la tool (`:191-193`).

**Reproducción** (read-only, `PYTHONPATH=src`): campaña `c` con una ficha `pj_a` y
`M.personaje_activo_id = None`.

```
M=None + 1 ficha  -> ok=True  activo=pj_a  fuente=unica_ficha
M=None + 2 fichas -> ok=True  activo=None  fuente=None
M=None + 0 fichas -> ok=True  activo=None  fuente=None
M=pj_b            -> ok=True  activo=pj_b  fuente=seleccion_confirmada
```

**Esperado.** Con `M.personaje_activo_id = None`, W5 debe informar **sin personaje activo
confirmado** (`{"activo": None}`): la lectura fiel de `M`. El fallback de única ficha es
semántica de derivación de W7 (`derivar_ejes_vivos`), no de la tool de lectura W5.

**Precedencia (si el fallback estuviera autorizado).** La implementación salta directamente a
`única ficha` sin consultar el **combate activo**, que en el contrato tiene precedencia
**superior**. La sonda confirma que `personaje.py` no menciona `combate` ni `_combate_activo`.
Es decir, ni siquiera la precedencia pre-W7 está completa: una campaña multi-ficha con combate
activo y `M=None` devolvería `None`, mientras la derivación autorizada devolvería el personaje
del combate.

**Impacto.** No hay mutación durable (la tool sigue siendo read-only), pero expone una
«selección efectiva» que W7 todavía no define, con una precedencia parcial e inconsistente con
la derivación de COMMIT. El test `test_obtener_activo_fallback_unica_ficha`
(`tests/test_tools_personaje.py:308-315`) fija la conducta disputada.

**Corrección mínima.** En W5, `obtener_activo` reporta solo la selección **confirmada** de `M`
(misma campaña) o `{"activo": None}`; retirar el fallback `len(fichas) == 1` y su
`fuente="unica_ficha"`. El fallback y la precedencia completa se implementan en W7
(`derivar_ejes_vivos`/`personaje.seleccionar`). Ajustar el test que lo pina. No se implementa
aquí.

### LOW (no bloqueantes)

- **L1 · metadato `fuente` inventado.** El resultado `{"activo":…, "fuente":…}` no está en el
  plan; `fuente` es metadato de UX, no semántica durable. Aceptable si W7 no lo interpreta como
  autoridad; conviene que el contrato de salida lo fije.
- **L2 · `personaje.validar` valida el `personaje_id` candidato** vía `resolver_personaje_id`
  (sin escaneo de colisión). Está dentro del contrato W4/W5 y no cambia el resultado `ok/errores`.
  Sin impacto.

## 3 — Preguntas primarias

### R3-W5-A1 · Factory/registration — **SOUND (A)**

`crear_herramientas_personaje_lectura(gestor)` (`personaje.py:245`) es un helper read-only:
no recibe `registro_eventos` ni `transiciones`, y su nombre **no** empieza por `crear_tools_`,
así que ni entra en `FAMILIAS_MUTANTES` ni en la convención de descubrimiento de familias
mutantes (verificado: `git diff` de `tests/test_auditoria_rutas_mutacion.py` vacío;
`test_auditoria_rutas_mutacion.py` verde). No hay `personaje.crear`/`seleccionar`/`guardar`.
**Decisión: A — helper read-only autorizado; sin colisión con W6.**

### R3-W5-A2 · `obtener_activo` — **MODERATE (F1)**

El fallback `unica_ficha` es W7/derivación aplicado en W5 sin autorización; además omite la
precedencia de combate. Ver F1.

### Precedencia — **GAP**

W5 no debe calcular la selección efectiva. Si se autorizara, debería respetar
combate > predecesor > única ficha; la implementación no consulta combate.

## 4 — Resto de verificaciones

| # | Punto | Resultado |
|---|---|---|
| 3 | Nombres exactos y sin alias; sin quinta tool | ✅ 4/4 |
| 4 | `TOOLS_LECTURA`: +4 nombres W5, existentes preservados | ✅ |
| 5 | Registro real: `crear_registro_planificadores_lectura` devuelve 4/4, `mutante=False` | ✅ |
| 6 | `FAMILIAS_MUTANTES`/escritores sin diff; auditoría 73 passed | ✅ |
| 7 | Pureza por hash de árbol: las 4 con `bytes_delta=0` | ✅ |
| 8 | Eventos: 0 en las 4 | ✅ |
| 9 | Sin COMMIT/`GestorTransiciones`/`turno.confirmar` en el call graph | ✅ |
| 10 | H2 exacto 4+4+4, `paladin` ausente, `fuente` singleton | ✅ |
| 11 | Salida de catálogo sin paths/internals/hechizos/competencias | ✅ |
| 12 | `proponer` delega en `construir_borrador` (W4); sin fórmulas duplicadas | ✅ |
| 13 | `proponer` determinista (test + sonda) | ✅ |
| 14 | `proponer` no crea fichero/borrador | ✅ |
| 15 | Contrato de equipo W4 por tool: exact acepta; empty/weapon-only/no-armor/cleric-no-shield/duplicate rechazan | ✅ |
| 16 | `validar` → `validar_elecciones` + `resolver_personaje_id` | ✅ |
| 17 | Salida `validar` = `ok`/`errores`, sin campos inventados | ✅ |
| 18 | `validar` no persiste ni repara | ✅ |
| 19/20 | `obtener_activo`: fallback no autorizado / precedencia incompleta | ❌ F1 |
| 21 | `M.personaje_activo_id` ya existe en el esquema; se lee tal cual | ✅ |
| 22 | Same-campaign: cross-campaign fail-closed, sin fuga | ✅ |
| 23 | Id activo ausente en la campaña → fail-closed | ✅ |
| 24 | >1 ficha sin selección → `None` (sin heurísticas) | ✅ |
| 25 | Ficha legacy única: se devuelve sin migrar bytes | ✅ (aunque la devolución está afectada por F1) |
| 26 | 0 fichas → `None` | ✅ |
| 27 | Ficha corrupta → error de lectura, sin auto-reparación | ✅ |
| 28 | Forma de retorno incluye `fuente` (L1) | ⚠️ LOW |
| 29 | Sin segunda autoridad durable: 0 caché, 0 escritura de `M`, 0 fichero selector | ✅ |
| 30 | `obtener_activo` no comparte handler con `seleccionar` (que no existe) | ✅ |
| 31 | Identidad canónica por catálogo; sin mapas hardcodeados; IDs desconocidos fallan | ✅ |
| 32 | ID candidato: sintaxis pura; sin escaneo de colisión | ✅ |
| 33 | H2 sin cambios de bytes | ✅ |
| 34 | Legacy Tyr: bytes intactos al leer | ✅ |
| 35 | W6 ausente (`crear`, `personaje_id_ocupado`, eventos, persistencia) | ✅ |
| 36 | W7 ausente (`seleccionar`, escritura de `M`, COMMIT) | ✅ |

## 5 — Corridas, calidad y fronteras

| Suite | Resultado |
|---|---|
| W5 focal | **33 passed** |
| W4 focal | **50 passed** |
| R3 W0–W4 | **168 passed** |
| R2 guion | **88 passed** |
| Auditorías (`test_auditoria_rutas_mutacion` + `test_w9_tool_coverage`) | **73 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **3951 passed** |

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 349 |
| `mypy src/dm_agent` | ✅ 110 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |

- **Sensibilidad (reproducida en `/tmp/w5r-sens`)**: control 33; `m1 proponer escribe` 1F,
  `m3 obtener_activo escribe M` 1F, `m_fallback_removed` 2F; control final 33. Evidencia del
  implementador: 8/8 mutantes RED (`.scratch/r3-plan/evidencia/wave-5/sensibilidad.txt`).
- **Pureza (sonda independiente)**: las cuatro `ok=True`, `eventos=0`, `bytes_delta=0`.
- **Fronteras**: H2 diff 0; `FAMILIAS_MUTANTES` sin diff; W5 no toca `nucleo/bucle.py`;
  R2 coupling 0.

## 6 — Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `…/dm-agent-r3-w5/src/dm_agent/__init__.py` |
| BASE | PASS |
| W5 OWNERSHIP | SOUND (salvo F1) |
| TOOLS | 4/4 |
| TOOLS_LECTURA | 4/4 |
| READ REGISTRY | 4/4 |
| MUTANTE | FALSE ×4 |
| WRITES | 0 |
| EVENTS | 0 |
| BYTE DELTA | 0 |
| CATALOGO | SOUND |
| PROPONER | PURE |
| PROPONER→W4 | DELEGATES |
| VALIDAR | PURE |
| VALIDAR→W4 | DELEGATES |
| R3-W5-A1 FACTORY | SOUND (A) |
| R3-W5-A2 OBTENER_ACTIVO | **MODERATE (F1)** |
| ACTIVE PRECEDENCE | **GAP** (fallback no autorizado; omite combate) |
| SAME CAMPAIGN | SOUND |
| MULTIPLE FICHAS | SOUND |
| UNIQUE FICHA | **NOT AUTHORIZED in W5** |
| LEGACY | NO MIGRATION |
| SECOND ACTIVE AUTHORITY | NONE (durable) |
| SELECCIONAR | ABSENT |
| CREAR | ABSENT |
| FAMILIAS_MUTANTES | UNCHANGED |
| W4 EQUIPMENT | PRESERVED |
| COMPETENCIAS | ABSENT |
| SPELLS | ABSENT |
| H2 | 4+4+4 |
| H-COMPENDIO | DEFERRED |
| R2 COUPLING | 0 |
| W5 | 33 |
| FULL | 3951 |
| QUALITY | GREEN |
| STAGED | 0 |

## 7 — Veredicto

**R3-W5 SOL REVIEW — REJECT.**

- **0 Critical · 1 Moderate (F1 · R3-W5-A2).** 2 LOW (L1–L2).
- **Finding F1 (MODERATE).** `personaje.obtener_activo` aplica un fallback de «única ficha»
  (`personaje.py:226-227`, `fuente="unica_ficha"`) que pertenece a la derivación de W7
  (`derivar_ejes_vivos`) y no está autorizado para la tool de lectura W5; además omite la
  precedencia de combate. Reproducción: `M.personaje_activo_id=None` + una ficha ⇒ devuelve esa
  ficha; lo esperado en W5 es `{"activo": None}`. Impacto: semántica de selección efectiva
  anticipada e inconsistente con la derivación W7; sin mutación durable. **Corrección mínima:**
  reportar solo `M.personaje_activo_id` (misma campaña) o `None`; diferir fallback/precedencia a
  W7 y ajustar el test que lo pina.

El resto de W5 es sólido: 4/4 tools read-only registradas y clasificadas `mutante=False`,
pureza 0 bytes/0 eventos, delegación correcta en W4 con su contrato de equipo intacto, H2
4+4+4, legacy sin migrar y fronteras W6/W7 limpias.

NO corrections made. Y PARA.
