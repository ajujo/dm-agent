# VERIFICACION-SOL-W5 — R2-W5 adversarial cutover review

> **REVIEW ONLY. NO corrections made.** No product/test/plan edits. No staging. No commit.
> Created only this document.
>
> Rol: REVIEWER ADVERSARIAL (Sol, contexto fresco). Worktree
> `~/Lab/Workspace/dm-agent-r2-w5`, branch `r2-w5`, base
> `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8`.
>
> **Import provenance:** `PYTHONPATH=src python -c "import dm_agent; print(dm_agent.__file__)"`
> → `/home/ajujo/Lab/Workspace/dm-agent-r2-w5/src/dm_agent/__init__.py`. OK.

---

## 0 — Preflight

| comprobación | resultado |
|---|---|
| `git rev-parse HEAD` == base | PASS |
| branch `r2-w5` | PASS |
| `git diff --cached` | vacío (0 staged) |
| commit | ninguno |
| product changes | `herramientas/escena.py`, `prompts/system_dm_minimo.md` (+ tests/evidence) |

## 1 — VEREDICTO

**R2-W5 SOL REVIEW: APPROVED. 0 Critical, 0 Moderate.**

El cutover es genuino: `GuionAventura` es la **única** autoridad de script productiva;
`ESCENAS`/`ALIAS_DESTINO` no existen en `src/` (ni como símbolo, dato ni fallback);
`_guion_vigente` es fail-closed; la proyección de compatibilidad, la resolución de destino,
la rotación MD5, las condiciones de entrada (escena destino) y los efectos derivan del
**mismo** objeto `guion` cargado una vez por transición. Sin W6, sin R3, sin segunda verdad.

## 2 — R2-W5-A1 (autoridad única de runtime) — SOUND

- `src/` AST sweep de símbolos `ESCENAS`/`ALIAS_DESTINO`/`normalizar_destino`/
  `_seleccionar_escena`/`_seleccionar_opciones_escena`: **[]** (solo menciones en
  docstrings/comentarios).
- Sin tabla hardcodeada equivalente: los únicos ids de escena en `src/` son la palabra
  clave de selección (`seleccion_tools.py`, heurística de exposición de tool) y un
  comentario de `guion.py`. No hay datos de escena.
- `grep "import tests/from tests"` en `src/`: **0**. Ningún `tests/fixtures` es fuente.
- `_guion_vigente` es el único cargador; `resolver_destino`/
  `proyectar_escena_compatibilidad`/`_evaluar_requisitos` reciben el `GuionAventura`
  resuelto. Fallo ⇒ `ok=False`; sin fallback.

## 3 — R2-W5-A2 (fixture A ≠ runtime) — SOUND

`test_escena_estructurada.py` y el soporte montan la fixture A **en tests**;
`_guion_vigente` lee `GestorEstado.listar_aventuras` + `cargar_guion` (storage de la
campaña). `src/` no referencia `guion_8_escenas.json` ni ningún fixture. La fixture es
oráculo de regresión, no fuente de producción.

## 4 — `_guion_vigente` — SOUND (fail-closed)

`gestor.listar_aventuras(campaña_id)` filtrado por `AventuraEstado.ACTIVA`; **exactamente
una** activa ⇒ `cargar_guion`; en otro caso `None`. Guion ausente/malformado/binding
cruzado ⇒ `ErrorGuion*` capturado ⇒ `None`. Aventura activa ausente o múltiple ⇒ `None`.
Sin primera aventura, sin mtime, sin guion sintético. El llamador convierte `None` en
`ok=False` con error determinista.

## 5 — Proyección de compatibilidad — SOUND

`proyectar_escena_compatibilidad(escena, personaje_id)` es pura y determinista; no escribe,
no reutiliza `ContextoDM`/`ContextoJugador`. Campos exactos (§4.7.1): `id`, `nombre`,
`descripcion`, `estado="activa"`, `opciones` (rotadas), `riesgos`,
`condiciones_de_acceso`, `efectos_de_entrada`. `ganchos = opciones[:3]` va en el
**top-level** de `datos`, no dentro de `datos["escena"]` (verificado en transición real).
Sin `npcs`/`tesoros`/`secreto`/`encuentro`/`visibilidad`/internals.

## 6 — MD5 / efectos / aliases — EXACT

- MD5 reproducido independientemente para múltiples `personaje_id` (incl. `""`): semilla,
  `.encode()` UTF-8, `hexdigest`, base 16, `% len`, rotación izquierda; `[]` sin opciones.
- Efectos: universo `{cambia_hp, requiere_llave, pierde_tiempo, revela_peligro}`; `None`
  omitido, `False` conservado; fixture A = 3 no vacíos / 5 `{}`.
- Aliases fixture A = **44** == oráculo; sin normalización de acentos ni fuzzy.

## 7 — Resolución de destino — SOUND

`resolver_destino`: ID exacto → alias global → alias local (de `Acceso` de la escena actual
`M.escena_actual`) → `None`. Probe de colisión: local `"puerta"→pozo_seco` vs global
`"puerta"→pasillo_humedo` ⇒ **global gana**. Sin escena actual: ID y global resuelven;
local-only ⇒ `None`. P-18: `ok=False`, `datos == {}`, sin escena genérica; único cambio por
autoridad.

## 8 — R2-W5-A3 (autoridad de condición) — SOUND

Ruta fijada: escena **destino**, `Acceso.cerradura.requisito`. Probe: escena actual
`biblioteca_derruida` (condición `atado`) → destino `sotano` ⇒ `ok=True`; destino
`biblioteca_derruida` con `atado` ⇒ `ok=False`. Nunca lee la cerradura de la escena actual.
Coherente con el legacy (`_evaluar_condiciones_acceso(escena_destino, ficha)`) y con L-02.

Tipos de requisito: `OBJETO`/`CONDICION` bloquean (mismos `ok`/error que el legacy);
`ESCENA_VISITADA`/`FLAG` son informativos. Autorizado: `ESCENA_VISITADA` es **R6** según
§5 del PLAN (no R2) y `FLAG` no tiene estado runtime en R2; el legacy tenía un `else`
informativo para tipos no soportados. No se inventa enforcement.

## 9 — R2-W5-A4 (112 defs / retiradas) — SOUND

- Mapa: 112 = KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0.
- `tests/_regreso/retiradas.jsonl` registra **6 nodeids** ausentes:
  - 4 REPLACE de P-18: `TestDestinoDesconocido::{test_destino_desconocido_ok,
    test_destino_desconocido_escena_generica}`,
    `TestAliasDestino::test_normalizar_destino_desconocido`,
    `TestCondicionesAcceso::test_destino_desconocido_tiene_ambas_claves` → reemplazados por
    `test_resolver_destino_desconocido` (f5101) y `test_destino_desconocido_falla`
    (`test_escena_estructurada.py`).
  - 2 MIGRATE de P-20: `TestAliasDestino::{test_normalizar_destino_exacto, alias}` →
    `test_resolver_destino_exacto`/`test_resolver_destino_alias` (misma fuerza, producto).
- Los 18 REPLACE restantes (tests directos de `ESCENAS`, G3/G4, etc.) conservan su nodeid y
  se re-apuntan al **oráculo congelado** (`guion_8_escenas_oracle.json`), preservando la
  aserción. **RETIRE 0**. Ninguna propiedad retirada.
- P-01…P-45: 45→45, PRESERVED 44, CHANGED P-18, UNEXPLAINED 0 (oráculo + producto).

## 10 — W4 / superficies / prompt

- W4 anti-spoiler **44 passed**; `ContextoDM` nested-safe, OCULTO/futuro ausentes,
  player/final prompt clean. El cutover no toca `nucleo/disclosure.py`.
- `datos["escena"]` serializado: solo la forma legacy (8 campos). Sin futuro/OCULTO.
- Tres superficies distintas: compat projection, `ContextoDM`, `ContextoJugador`; ninguna
  aliasa a otra.
- `system_dm_minimo.md`: el texto describe la semántica real (autoridad del guion, unknown
  fail-closed, precedencia). No pide al LLM normalizar alias ni decidir destinos; no
  reintroduce fallback.

## 11 — Coherencia de fuente (una instantánea) — SOUND

`_guion_vigente` se invoca **una vez** en `_calcular_transicionar`; el mismo `guion` en
memoria alimenta resolución, condiciones, proyección y efectos. No hay segunda carga ni
mezcla de instantáneas dentro de una transición.

## 12 — Fronteras

- **W6:** ausente (sin `capitulo_id`/`version_schema`/`002`/recovery nuevo en el diff).
- **R3 coupling:** 0.
- **Writes:** `_calcular_transicionar` es pura; la tool no muta estado fuera de su subop.
- **W4-L01:** sigue tracked (no lo empeora el cutover).

## 13 — Gates

| gate | resultado |
|---|---|
| W5 focal | **28 passed** |
| migradas + W4 | **225 passed** |
| W4 anti-spoiler | **44 passed** |
| suite completa | **3946 passed** (317.44 s) |
| `ruff check` / `ruff format --check` | All checks passed / 349 files |
| `mypy` / `check_perfil` / `check_linea_base` | 109 files / ✓ / ✓ |

## 14 — Sensibilidad (copia aislada, restaurada)

| mutante | test | resultado |
|---|---|---|
| fallback a `ESCENAS` | AST/module guard | **RED** |
| local antes que global | colisión global vs local | **RED** |
| unknown ⇒ éxito/genérica | P-18 | **RED** |
| semilla MD5 invertida | MD5 | **RED** |
| `False` omitido | efectos | **RED** |
| condición de escena actual | ruta destino | **RED** |
| compat con campo estructurado | field set/datos | **RED** |

## 15 — Observaciones LOW (no bloqueantes)

- **L-01 (bookkeeping).** El `ref` de las 2 retiradas P-20 (`test_normalizar_destino_exacto`
  / `alias`) reza «P-18 REPLACE»; son MIGRATE de P-20 (normalización id/alias) y su fuerza
  se preserva en `test_resolver_destino_exacto`/`alias`. Sin impacto semántico.
- **L-02 (naming test).** `f5101`/`f5102` conservan un alias local
  `ESCENAS = ORACLE_GUION["escenas"]` para los tests de estructura; es oráculo test-only, no
  el símbolo productivo. `src/` = 0.

---

## CLOSURE TABLE

| campo | valor |
|---|---|
| IMPORT SOURCE | `/home/ajujo/Lab/Workspace/dm-agent-r2-w5/src/dm_agent/__init__.py` |
| BASE | **PASS** |
| W5 OWNERSHIP | **SOUND** |
| SCRIPT AUTHORITY | **STRUCTURED ONLY** |
| ESCENAS PRODUCT REFS | **0** |
| ALIAS_DESTINO PRODUCT REFS | **0** |
| RUNTIME FIXTURE FALLBACK | **NONE** |
| `_guion_vigente` | **SOUND** (fail-closed, aventura activa única) |
| COMPAT PROJECTION | **SOUND** |
| COMPAT FIELD SET | **EXACT** (8 campos; `ganchos` top-level) |
| MD5 | **EXACT** |
| EFFECTS | **EXACT** |
| ALIASES | **44 EXACT** |
| PRECEDENCE | **ID→GLOBAL→LOCAL→FAIL** |
| NO-CURRENT | **SOUND** |
| P-18 | **SOLE CHANGE** |
| CONDITION ROUTE | **DESTINATION** |
| REQ TYPES | **AUTHORIZED** (ESCENA_VISITADA/FLAG deferred) |
| 112 DEF MAP | **SOUND** |
| REPLACE | **22** |
| RETIRE | **0** |
| P01-P45 | **45→45** |
| PRESERVED | **44** |
| UNEXPLAINED | **0** |
| W4 ANTI-SPOILER | **GREEN** |
| datos["escena"] | **SAFE** |
| PROMPT | **TOOL-ALIGNED** |
| W6 | **ABSENT** |
| R3 COUPLING | **0** |
| W5 | **28** |
| FULL | **3946** |
| QUALITY | **GREEN** |
| STAGED | **0** |

---

## Declaración

**R2-W5 SOL REVIEW — APPROVED.**

- **0 Critical · 0 Moderate.**
- STRUCTURED CUTOVER: **CLOSED**.
- SCRIPT AUTHORITY: **GuionAventura ONLY**.
- ESCENAS / ALIAS_DESTINO: **NO RUNTIME AUTHORITY**.
- COMPAT PROJECTION: **SOUND**. MD5: **EXACT**. ALIASES: **44 EXACT**.
- PRECEDENCE: **ID→GLOBAL→LOCAL→FAIL**. P-18: **SOLE AUTHORITY CHANGE**.
- CONDITION ROUTE: **DESTINATION**.
- PROPERTY MAP: **45→45 / 44 preserved / P-18 only / 0 retired / 0 unexplained**.
- TEST DEF MAP: **112 = 44/46/22/0**.
- W4: **NO REGRESSION**. W6: **NOT IMPLEMENTED**.
- FOCAL: **28**. FULL: **3946**. QUALITY: **GREEN**.
- **READY TO COMMIT R2-W5.**

Observaciones L-01/L-02: LOW, no bloqueantes.

**NO corrections made.**

**Y PARA.**
