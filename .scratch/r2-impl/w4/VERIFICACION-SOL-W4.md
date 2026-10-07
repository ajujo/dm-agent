# VERIFICACION-SOL-W4 — R2-W4 adversarial implementation review

> **REVIEW ONLY. NO corrections made.** No product/test/plan edits. No staging. No commit.
> Created only this document.
>
> Rol: REVIEWER ADVERSARIAL (Sol, contexto fresco). Worktree `~/Lab/Workspace/dm-agent-r2-w4`,
> branch `r2-w4`, base `17fe15b339d3ed1b345cebb57740dedff7cb55f0`.
>
> **Import provenance:** `PYTHONPATH=src python -c "import dm_agent; print(dm_agent.__file__)"`
> → `/home/ajujo/Lab/Workspace/dm-agent-r2-w4/src/dm_agent/__init__.py`. OK.

---

## 0 — Preflight

| comprobación | resultado |
|---|---|
| `git rev-parse HEAD` | `17fe15b339d3ed1b345cebb57740dedff7cb55f0` == base | PASS |
| `git branch --show-current` | `r2-w4` | PASS |
| `git diff --cached` | vacío (0 staged) | PASS |
| tracked modificados | `nucleo/agente.py` (+23), `nucleo/bucle.py` (+2) | esperado W4 |
| untracked | `.scratch/r2-impl/w4/`, `nucleo/disclosure.py`, `memoria/contexto_guion.py`, `tests/_guion_decoy_w4.py`, `tests/test_anti_spoiler.py`, `tests/test_disclosure_boundary.py` | esperado W4 |
| `herramientas/escena.py` vs base | vacío | PASS |

---

## 1 — VEREDICTO

**R2-W4 SOL REVIEW: REJECT. 0 Critical, 1 Moderate.**

La arquitectura de disclosure es sólida: un único choke point (`proyectar`), `ContextoGuion`
como tipo nuevo, fronteras LOW-3/LOW-4, fail-closed, prompt final limpio y sin cutover. **Pero
el `ContextoDM` materializado incluye referencias anidadas a entidades `OCULTO`/futuras**
(`Acceso.requisito.ref`, `Acceso.cerradura.requisito.ref`, `Tesoro.objetos`,
`Encuentro.enemigos`) que el contrato prohíbe («excluye … todo `Visibilidad.OCULTO`»). El
prompt LLM final no las renderiza, pero el `ContextoGuion` —el resultado del choke point— sí,
y los tests no lo cubren.

---

## 2 — R2-W4-A1 (ventana de disclosure)

**Decisión: SOUND (subconjunto conservador de la ventana autorizada).**

Texto congelado (`doc/plans/2026-10-06-r2-script-escena-verdad.md` §4.5):

> «`ContextoDM`: incluye capítulo actual + escena actual; campos `dm` de la escena actual;
> **excluye** capítulos/escenas futuras y todo `Visibilidad.OCULTO`. Resuelve
> `capitulo_inicial_id` como capítulo permitido cuando `escena_actual_id == ""`.»

y §10:

> «contiene **capítulo y escena permitidos** … **NO** incluye escenas futuras ni capítulos
> futuros.» (`D-VISION-03`: «consumo por secciones: capítulo actual + contexto»).

La implementación (`disclosure.py::proyectar`, `max_orden = actual.orden`) incluye las escenas
del **capítulo actual con `orden <= actual`**. Es un subconjunto del «capítulo actual
permitido»; las escenas futuras del mismo capítulo y los capítulos futuros quedan fuera. No
hay sobre-inclusión respecto de la autoridad: incluir escenas previas del capítulo está
autorizado por «capítulo actual». **No es leak.** La exclusión de escenas posteriores del
mismo capítulo es la lectura que hace no redundante «excluye capítulos/**escenas futuras**» y
es la opción conservadora.

## 3 — R2-W4-A2 (prompt estructurado vs autoridad de runtime)

**Decisión: A — puente temporal autorizado, no autoridad dual.**

Wave 4 lista explícitamente como product files `nucleo/agente.py` (`_messages_base →
bloque_guion`) y `nucleo/bucle.py` (inyección del constructor de guion). Wave 5 es quien
«consume structured truth y retira `ESCENAS`». Por tanto inyectar el guion filtrado en el
prompt **es** W4; la resolución de transiciones sigue siendo legacy (`ESCENAS`/`ALIAS_DESTINO`)
hasta W5.

`LOW-9` («entre W3 y W5 la fixture estructurada existe pero es no-autoritativa; el runtime
sigue usando `ESCENAS` hasta W5») se refiere a la **autoridad de transición** y a la
equivalencia de regresión, no prohíbe la proyección de contexto (que W4 posee). No hay dos
autoridades de resolución: una sola (legacy) resuelve transiciones; la proyección solo
filtra/describe el capítulo permitido. **SOUND.**

## 4 — R2-W4-A3 (denominador de 4 superficies)

**Decisión: SOUND — el denominador coincide literalmente con el PLAN.**

§4.5 (LOW-2) enumera exactamente:
1. contexto LLM (`bloque_guion` → `ContextoDM`);
2. salida de tool orientada a jugador (`escena.transicionar.datos` → `ContextoJugador`);
3. proyección de narración orientada a jugador (`render_escena_jugador_md`);
4. render usado por runtime (**ninguno**: `guion.md` no es fuente).

La superficie 4 **es** una aserción de ausencia **por definición del PLAN** (no una superficie
sustituida por la implementación). `render_guion_md` no se llama en ningún punto productivo
(`grep` en `src/`: solo su propio módulo y `render/__init__.py`). **SOUND.**

Superficie 2: el PLAN la ancla en `escena.transicionar.datos` (W5). W4 prueba el **productor**
(`proyectar(jugador)`), que es la responsabilidad de W4; el cableado es W5. La distinción
LOW-01 está documentada en `W4-CONTRACT.md` §4 (superficie 2 = «fuente de `datos["escena"]` de
W5»). No se reclama cutover.

---

## 5 — Hallazgo (MODERATE)

**W4-M01 — `ContextoDM` filtra `OCULTO` a nivel de entidad, pero no sus referencias anidadas.**

- **Severidad:** MODERATE.
- **Autoridad:** PLAN §4.5 («excluye … todo `Visibilidad.OCULTO`»); §10; `esquemas/guion.py`
  (`OCULTO` = «no proyectable en R2 … indiferenciable de ausente para el runtime»);
  encargo §9/§10/§13/§15.
- **Fichero/línea:** `src/dm_agent/nucleo/disclosure.py`:
  - `238` `enemigos=list(encuentro.enemigos) if es_dm else []`
  - `251` `objetos=list(tesoro.objetos) if es_dm else []`
  - `283`/`284` `requisito=_requisito_contexto(acceso.requisito)` / `cerradura=…`
  - `289` `alias=list(acceso.alias)`
- **Superficie:** `ContextoDM` (superficie 1, capa de datos del choke point). El prompt final
  (`construir_bloque_dm` → `construir_mensajes_llm`) no renderiza estos campos, por lo que
  **no** es CRITICAL; pero `ContextoGuion` es el resultado del choke point y su invariante de
  exclusión de `OCULTO` se incumple.
- **Reproducción (producto real):** construir una escena con
  - un objeto `obj:hidden_nested` con `Visibilidad.OCULTO`, y
  - un acceso JUGADOR con `requisito`/`cerradura` `OBJETO ref=obj:hidden_nested`,
  - un `Encuentro` DM con `enemigos=[npj:future_nested]` (NPC `OCULTO`),
  - un `Tesoro` DM con `objetos=[obj:hidden_nested]`;
    `proyectar(guion, escena_actual_id="cur", audiencia="dm").model_dump_json()` contiene
    `obj:hidden_nested` y `npj:future_nested` (ids de entidades `OCULTO`/futuras). El jugador
    (`audiencia="jugador"`) **no** los contiene. El prompt final tampoco (el bloque no
    renderiza requisitos/cerraduras/enemigos/objetos-de-tesoro).
- **Ceguera de tests:** el señuelo `tests/_guion_decoy_w4.py` no declara `requisito`/`cerradura`
  ni `enemigos`/`objetos`; los tests anti-spoiler solo comprueban tokens de **nombre**, nunca
  los ids anidados. `grep` confirma 0 ocurrencias de `OCULTO_REQ`/`enemigos`/`cerradura` en
  `tests/test_anti_spoiler.py` y `tests/test_disclosure_boundary.py`.
- **Impacto:** hoy latente (ningún consumidor productivo serializa `ContextoGuion` fuera del
  bloque). Cualquier consumidor futuro que recorra `ContextoGuion` (o un `model_dump`) expone
  la existencia/id de entidades `OCULTO`/futuras, rompiendo la semántica «indiferenciable de
  ausente».
- **Corrección mínima:** en `_proyectar_acceso`/`_proyectar_tesoro`/`_proyectar_encuentro`
  filtrar las refs anidadas a entidades no visibles para la audiencia (o, más simple,
  omitir `requisito`/`cerradura`/`alias` de `AccesoContexto` y `enemigos`/`objetos` de las
  entidades, dado que el bloque no los renderiza y el PLAN no los exige para W4). Añadir un
  canario `OCULTO_REQ`/futuro en el señuelo y su aserción de ausencia en `ContextoDM`.

### Observación LOW (no bloqueante)

- **W4-L01 — fallback `_escena_actual` a `""`.** `contexto_guion.py::_escena_actual` captura
  `ErrorEstado` (incluye `ErrorEstadoInvalido`) y devuelve `""`; con `escena_actual_id == ""`
  `proyectar` sirve el **capítulo inicial completo**. Un `estado_partida.json` corrupto se
  degrada silenciosamente a «principio de aventura» en lugar de fail-closed. No filtra
  futuro/`OCULTO` (solo el capítulo inicial permitido), por lo que no es leak; es robustez.

---

## 6 — Auditoría por secciones

### 6.1 Choke point único (§3) — PASS
`proyectar` es el único punto que consume `GuionAventura` para disclosure. `render/guion_md.py`
es el render de autoría (no productivo); `esquemas/guion_validacion.py` valida; `gestor.cargar_guion`
carga. No hay shadow filter.

### 6.2 Raw guion escape (§4) — PASS
Ningún camino productivo serializa/interpola `GuionAventura.model_dump()`/`repr()` hacia el
prompt. `construir_mensajes_llm` recibe `bloque_guion: str`. AST + comportamiento verificados.
`render_guion_md` no se llama en `src/` productivo.

### 6.3 ContextoDM / DM positivo / negativo (§5–§8) — PASS en bytes finales
Prompt real de `AgenteDM._messages_base()` (gestor real + aventura activa + guion señuelo +
`M.escena_actual`): `CURRENT_JUG` y secretos DM presentes; `OCULTO` (nombre), capítulo futuro,
escena futura, escena futura del mismo capítulo, finales/hitos: **ausentes**. `PRIOR_SCENE`
presente (autorizado por «capítulo actual», ver A1).

### 6.4 OCULTO vs DM (§9) — **GAP (W4-M01)**
Con `Visibilidad.DM`: presente (autorizado). Con `Visibilidad.OCULTO`: nombre/contenido
ausente, pero **id referenciado presente** en `ContextoDM` (requisitos/cerraduras/enemigos/
objetos-de-tesoro).

### 6.5 Proyección de entidades (§10–§11) — **GAP parcial (W4-M01)**
`_proyectar_npc`/`_proyectar_encuentro`/`_proyectar_tesoro` filtran la entidad raíz por
visibilidad y omiten ids/secretos para el jugador. Pero para el DM, `enemigos` y `objetos`
(campos de la entidad raíz) llevan refs crudas sin filtrar, y `Acceso.requisito`/`cerradura`
también. Llegan ids de entidades `OCULTO`/futuras.

### 6.6 ContextoJugador / DM→player / OCULTO→player (§12) — PASS
`proyectar(jugador).model_dump_json()`: sin tokens DM, OCULTO, futuro, ids (`obj:`/`npj:`/
`enc:`/`tes:`), requisitos, cerraduras, alias ni `destino_escena_id`. Positivos actuales
presentes.

### 6.7 W2-01 regression (§13) — PASS (jugador)
Acceso visible → requisito `OCULTO`, cerradura → objeto DM, destino futuro, alias privado:
**0 leakage al jugador** (modelo y `render_escena_jugador_md`). El DM model no (W4-M01).

### 6.8 Futuro (§14–§15) — PASS en bytes finales
Escena futura del mismo capítulo, capítulo futuro y escena futura: ausentes del prompt/player.
Referencias anidadas a entidades futuras: **presentes en el modelo DM** (W4-M01).

### 6.9 Fail-closed (§16) — PASS
Escena desconocida, capítulo inicial desconocido y audiencia inválida ⇒ `ErrorDisclosure`.
Aventura activa ≠ 1 ⇒ `None` (sin «primera aventura»). Nunca guion completo/primera escena.

### 6.10 W0/W1/W2/W3 regresión (§32) — PASS
R2 W0-W3 = **115 passed**. R3 smoke (catálogo + W3 identidad) = **118 passed**.

### 6.11 W4 / FULL / QUALITY / STAGED (§33–§35) — PASS
W4 focal **40 passed**; FULL **3864 passed** (315.18 s); ruff check/format, mypy (107),
`check_perfil`, `check_linea_base`: GREEN; 0 staged.

### 6.12 No W5/W6, legacy runtime, writes, R3 (§26–§28, §31) — PASS
Sin `proyectar_escena_compatibilidad`/`resolver_destino` productivos; `herramientas/escena.py`,
`ESCENAS`, `ALIAS_DESTINO` intactos; `ConstructorContextoGuion` read-only
(`test_constructor_read_only`); 0 coupling R3; sin `M` v3/`002`.

---

## 7 — CLOSURE TABLE

| campo | valor |
|---|---|
| IMPORT SOURCE | `/home/ajujo/Lab/Workspace/dm-agent-r2-w4/src/dm_agent/__init__.py` |
| BASE | **PASS** |
| W4 OWNERSHIP | **SOUND** |
| R2-W4-A1 DISCLOSURE WINDOW | **SOUND** (subconjunto del capítulo actual autorizado; sin futuro) |
| R2-W4-A2 PROMPT/RUNTIME AUTHORITY | **A — puente temporal autorizado** |
| DISCLOSURE CHOKE POINT | **UNIQUE** |
| RAW GUION TO PROMPT | **NO** |
| CONTEXTODM | **GAP** (W4-M01: refs anidadas OCULTO/futuras en el modelo) |
| CURRENT DM SECRET | **VISIBLE** |
| OCULTO→DM | **GAP** (ids en `ContextoDM`; no en el prompt final) |
| FUTURE SAME CHAPTER | **ABSENT** |
| FUTURE CHAPTER | **ABSENT** |
| REFERENCED ENTITY LEAK | **GAP** (DM model; jugador limpio) |
| CONTEXTOJUGADOR | **SOUND** |
| DM→PLAYER | **ABSENT** |
| OCULTO→PLAYER | **ABSENT** |
| NESTED REF LEAK | **GAP** (DM model; jugador 0) |
| R2-W4-A3 4-SURFACE DENOMINATOR | **SOUND** (coincide literalmente con el PLAN) |
| ANTI-SPOILER | **4/4 en bytes finales; GAP en `ContextoDM` (W4-M01)** |
| FINAL PROMPT BYTES | **CLEAN** |
| MARKDOWN SOURCE | **NO** |
| WRITES | **0** |
| LEGACY RUNTIME | **UNCHANGED** |
| ESCENAS | **AUTHORITATIVE** |
| W5 | **NOT IMPLEMENTED** |
| W6 | **NOT IMPLEMENTED** |
| R3 COUPLING | **0** |
| W4 | **40** |
| FULL | **3864** |
| QUALITY | **GREEN** |
| STAGED | **0** |

---

## 8 — Declaración

**R2-W4 SOL REVIEW — REJECT.**

- **0 Critical · 1 Moderate (W4-M01).**
- MODERATE: `ContextoDM` incumple «excluye todo `OCULTO`» al materializar referencias
  anidadas (`Acceso.requisito.ref`, `Acceso.cerradura.requisito.ref`, `Tesoro.objetos`,
  `Encuentro.enemigos`) a entidades `OCULTO`/futuras. El prompt final no las renderiza, pero
  `ContextoGuion` —resultado del choke point— sí, y los tests son ciegos a ellas.
- SOUND: window A1, autoridad A2, denominador A3, choke point único, raw-guion guard,
  `ContextoJugador`, DM→player, OCULTO→player, fail-closed, legacy runtime intacto, sin
  W5/W6, 0 writes, 0 R3 coupling.
- Corregir W4-M01 (filtrar/omitir refs anidadas no visibles + canario de regresión) y
  re-verificar antes de commit.

**NO corrections made.**

**Y PARA.**
