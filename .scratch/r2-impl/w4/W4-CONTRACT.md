# W4-CONTRACT — R2 Wave 4: progressive disclosure + anti-spoiler

> **Implementation artifact (not committed).** Base
> `17fe15b339d3ed1b345cebb57740dedff7cb55f0` (`main`, R2-W3 + R3-W3 integrados).
> Worktree `~/Lab/Workspace/dm-agent-r2-w4`, branch `r2-w4`.
>
> Autoridad: `doc/plans/2026-10-06-r2-script-escena-verdad.md` §4.5/§10/W4;
> `.scratch/r2-plan/{H1-FROZEN,TEST-MAP-R2,RISK-MAP-R2,PROPERTY-EQUIVALENCE-MAP-R2}.md`;
> `docs/decisiones/D-VISION-03-aventura-guion.md`; `docs/GLOSARIO.md`.

---

## 1 — Scope

W4 construye **un único choke point de divulgación progresiva** (`proyectar`) y el
constructor del bloque de contexto (`ConstructorContextoGuion`), y lo cablea al prompt del
DM (`AgenteDM._messages_base` → `bloque_guion`). **No** cambia el runtime legacy:
`ESCENAS`/`ALIAS_DESTINO` siguen siendo la autoridad hasta W5; no hay `resolver_destino`
productivo, ni proyección de compatibilidad productiva, ni cutover, ni `M` v3/`002`, ni
conformance.

## 2 — Ficheros

| fichero | acción | contenido |
|---|---|---|
| `src/dm_agent/nucleo/disclosure.py` | crear | `ContextoGuion` (tipo nuevo), `proyectar`, `ErrorDisclosure` y proyecciones por entidad (`_proyectar_npc`/`_proyectar_encuentro`/`_proyectar_tesoro`). |
| `src/dm_agent/memoria/contexto_guion.py` | crear | `ConstructorContextoGuion`: resuelve aventura activa + guion + escena actual y construye los bloques DM/jugador aceptando **solo** `ContextoGuion`. |
| `src/dm_agent/nucleo/agente.py` | modificar | `AgenteDM.constructor_guion` + `_bloque_guion()`; `construir_mensajes_llm` gana el bloque de guion. |
| `src/dm_agent/nucleo/bucle.py` | modificar | inyección de `ConstructorContextoGuion(self.gestor)` en `_construir_agente`. |
| `tests/test_anti_spoiler.py` | crear | matriz anti-spoiler con guion señuelo de marcadores únicos y ausencia byte a byte. |
| `tests/test_disclosure_boundary.py` | crear | fronteras de disclosure: choke point único, sin guion crudo al prompt, sin `guion.md`, fail-closed, precedencia y proyección por entidad. |

## 3 — Semántica de alcance permitido (lectura literal del PLAN)

`proyectar(guion, *, escena_actual_id, audiencia)`:

1. Resuelve `capitulo_actual` = capítulo que contiene `escena_actual_id`.
   - `escena_actual_id == ""` ⇒ `capitulo_inicial_id` es el capítulo permitido.
   - escena desconocida o `capitulo_inicial_id` inexistente ⇒ `ErrorDisclosure` (fail-closed).
2. **Escenas permitidas = las escenas del capítulo permitido con `orden <= orden` de la
   escena actual** (y todas las del capítulo inicial cuando no hay escena actual). Esta es
   la lectura que hace no redundantes las dos cláusulas del PLAN («incluye capítulo actual
   + escena actual» y «excluye capítulos/**escenas futuras**»): el capítulo es la unidad de
   divulgación, pero una escena posterior dentro del mismo capítulo sigue siendo futura y
   queda fuera. Es la opción **conservadora** (no puede filtrar un futuro).
3. `ContextoDM`: incluye `Visibilidad.JUGADOR` + `Visibilidad.DM`; **excluye**
   `Visibilidad.OCULTO`. La escena actual aporta sus secretos DM.
4. `ContextoJugador`: solo `Visibilidad.JUGADOR`. Sin ids internos, requisitos,
   cerraduras, alias, secretos ni destinos.
5. Entidades referenciadas (`Escena.npcs`, `Encuentro`, `Tesoro`) se proyectan **por
   entidad** (LOW-10) y con el mismo filtro de audiencia. `Final`/`Hito`/`aliases_destino`
   no tienen anclaje de capítulo ⇒ fuera de alcance.

## 4 — Anti-spoiler: 4 superficies (denominador LOW-2)

| # | superficie | productor | consumidor | permitido | canarios prohibidos | test |
|---|---|---|---|---|---|---|
| 1 | contexto LLM | `proyectar(dm)` → `ConstructorContextoGuion.construir_bloque_dm` → `bloque_guion` | prompt del DM | capítulo/escena permitidos, DM de la escena actual | futuro, OCULTO, finales, hitos | `test_bloque_guion_sin_futuro`, `test_capitulo_futuro_no_entra`, `test_escena_futura_no_entra`, `test_oculto_excluido`, `test_tesoro_final_excluidos` |
| 2 | salida de tool orientada a jugador | `proyectar(jugador)` (fuente de `datos["escena"]` de W5) | narración/datos del jugador | solo JUGADOR | DM, OCULTO, futuro, refs internas | `test_datos_sin_futuro`, `test_campos_dm_no_jugador` |
| 3 | render de narración de jugador | `render_escena_jugador_md` (W2) sobre la escena permitida | jugador | solo JUGADOR | DM, OCULTO, ids/destinos/alias | `test_renderer_sin_futuro`, `test_npc_secreto_excluido` |
| 4 | render usado por runtime | ninguno (`guion.md` no es fuente) | — | — | `guion.md`, `render_guion_md` completo | `test_guion_md_no_es_fuente` |

Regla: cada test usa marcadores únicos y asertan **ausencia byte a byte** sobre el payload
serializado/bloque (no solo ausencia de campo en un objeto parseado), con **control
positivo** DM y jugador para descartar el filtro que vacía todo.

## 5 — Fronteras load-bearing

- El constructor acepta **solo** `ContextoGuion` (LOW-3); ningún camino entrega
  `GuionAventura` a `ConstructorContextoGuion`/`construir_mensajes_llm`.
- El filtro corre **antes** de `construir_mensajes_llm` (el bloque es `str`).
- `guion.md` no es fuente (LOW-4).
- Disclosure/proyección son puras/read-only: 0 escrituras.

## 6 — Non-goals

Sin cutover (W5), sin proyección de compatibilidad productiva (W5), sin retirada de
`ESCENAS` (W5), sin `M` v3/`002` (W6), sin conformance (W7), sin couplings R3.
