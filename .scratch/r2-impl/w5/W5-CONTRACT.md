# W5-CONTRACT — R2 Wave 5: runtime estructurado + compatibilidad legacy

> **Implementation artifact (not committed).** Base
> `afdf333e83e2bc8a1c63ff53363c8eeba900c6b8`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w5`, branch `r2-w5`.
>
> Autoridad: `doc/plans/2026-10-06-r2-script-escena-verdad.md` §4.5/§4.7/§10/W5;
> `.scratch/r2-plan/{PROPERTY-EQUIVALENCE-MAP-R2,TEST-RETIREMENT-MAP-R2,TEST-MAP-R2}.md`;
> W3 fixture A + oracle; W4 disclosure (`VERIFICACION-SOL-W4-CLOSURE.md` APPROVED).

## 1 — Scope

W5 corta el runtime de escena a la **autoridad estructurada** (`GuionAventura`) y retira
`ESCENAS`/`ALIAS_DESTINO` de producción. `escena.transicionar` resuelve destinos con la
precedencia §4.7.2, proyecta `datos["escena"]` con `proyectar_escena_compatibilidad`
(§4.7.1) y evalúa las condiciones de entrada de la **escena destino**. Unknown ⇒ fail
closed (P-18, único cambio por autoridad). No toca `M` v3/`002`/R1-05 (W6).

## 2 — Ficheros

| fichero | acción |
|---|---|
| `src/dm_agent/herramientas/escena.py` | reescrito: runtime estructurado, `resolver_destino`, `proyectar_escena_compatibilidad`, `_evaluar_requisitos`, `_guion_vigente`. Sin `ESCENAS`/`ALIAS_DESTINO`. |
| `src/dm_agent/prompts/system_dm_minimo.md` | sección de transiciones: autoridad del guion + unknown fail-closed + precedencia. |
| `tests/test_escena_estructurada.py` | nuevo: 28 tests de runtime estructurado. |
| `tests/_escena_runtime_w5.py` | nuevo: soporte (fixture A + gestor stub + guion de test). |
| `tests/_guion_compat_w3.py` | reexporta la implementación PRODUCT; solo carga fixture. |
| `tests/test_escena_transicionar_f5101.py` / `f5102.py` | MIGRATE/REPLACE: guion estructurado + P-18 fail-closed + oracle. |
| `tests/test_propiedad_equivalencia_r2.py` | re-point al oráculo congelado + PRODUCT. |
| `tests/test_fixture_8_escenas.py` | `resolver_destino` desde PRODUCT. |
| `tests/test_scene_durable_ownership.py` / `test_bucle_normal_unit.py` | montan guion con `cripta_a34`/`cripta_b` (setup necesario por el cutover). |
| `tests/_regreso/retiradas.jsonl` | 6 defs P-18 REPLACE registradas. |

## 3 — Runtime estructurado

- **Carga:** `_guion_vigente` exige **una única** aventura activa y `cargar_guion`; sin
  aventura única o sin guion legible ⇒ `ok=False` (fail closed). Sin fallback a `ESCENAS`,
  primera aventura ni mtime.
- **Resolución:** `resolver_destino(guion, destino, escena_actual_id="")`:
  1. ID exacto de escena; 2. alias global `aliases_destino`; 3. alias local de `Acceso` de
  la escena actual (`M.escena_actual` pre-W6); 4. `None`.
- **`datos["escena"]`:** `proyectar_escena_compatibilidad` → exactamente `id`, `nombre`,
  `descripcion`, `estado="activa"`, `opciones` (rotadas MD5), `riesgos`,
  `condiciones_de_acceso`, `efectos_de_entrada`. `ganchos = opciones[:3]`.
- **Condiciones (ruta L-02):** cerraduras de la **escena destino**
  (`Acceso.cerradura.requisito`): `OBJETO` (nombre del objeto en inventario) y `CONDICION`
  (en `ficha.condiciones`) bloquean; `ESCENA_VISITADA`/`FLAG` informativos.
- **Sin dual truth:** opciones, riesgos, efectos, payload y condiciones derivan del mismo
  `GuionAventura`. 0 lecturas de `ESCENAS`.

## 4 — Compatibilidad vs disclosure

`proyectar_escena_compatibilidad` (legacy `datos["escena"]`) es distinta de `ContextoDM`/
`ContextoJugador` (W4). No se reutiliza una como otra. La proyección de compatibilidad no
serializa `npcs`/`tesoros`/`secreto`/`encuentro`/`visibilidad`/internals.

## 5 — Non-goals

Sin `M` v3/`capitulo_id`/`002`/recovery R1-05 (W6), sin R3, sin segunda autoridad de script.
