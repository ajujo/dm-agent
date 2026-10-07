# W3-CONTRACT — R2 W3: fixture estricta de las 8 escenas + equivalencia

> **Implementation artifact (not committed).** COMMON IMPLEMENTATION BASE
> `c6ac7256d35b7148ff49f128ce0331489703cd1e`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w3`, branch `r2-w3`.
>
> Autoridad: `doc/plans/2026-10-06-r2-script-escena-verdad.md` W3 + §6, con
> `.scratch/r2-plan/{H1-FROZEN,PROPERTY-EQUIVALENCE-MAP-R2,TEST-RETIREMENT-MAP-R2,`
> `TEST-MAP-R2,RISK-MAP-R2,VERIFICACION-SOL-PLAN-R2-FINAL-CLOSURE}.md`.

---

## 1 — Scope

W3 convierte las 8 escenas hardcodeadas en una **fixture estructurada de equivalencia
estricta** (A) y crea **fixtures de capacidad separadas** (B), con tests que prueban la
preservación propiedad a propiedad. **No** cambia el runtime: `ESCENAS` sigue siendo la
autoridad productiva hasta W5. NO hay disclosure (W4), cutover (W5), `M` v3/`002` (W6) ni
conformance (W7).

## 2 — Ficheros

| fichero | acción | contenido |
|---|---|---|
| `tests/fixtures/guion_8_escenas.json` | crear | Fixture A: `GuionAventura` con las 8 escenas formalizadas (prosa, opciones, riesgos, efectos, condiciones, `aliases_destino` exactos). |
| `tests/fixtures/guion_8_escenas_oracle.json` | crear | Oráculo A congelado desde `ESCENAS`/`ALIAS_DESTINO` (test-only; reuso W5). |
| `tests/fixtures/guion_capacidades/{ventanas,ocultos,dm_only,tesoros,topologias}.json` | crear | Fixtures B (capacidades R2 fuera de A). |
| `tests/_guion_compat_w3.py` | crear | Soporte de test: `proyectar_escena_compatibilidad`, `resolver_destino`, `rotar_opciones_md5`, `_proyectar_condiciones_legacy`, `cargar_fixture`. |
| `tests/test_fixture_8_escenas.py` | crear | Carga/valida/renderiza, 8 escenas exactas, no-hechos-nuevos, no-escena-genérica, capacidades separadas, iluminación None, AS-8, no-bypass. |
| `tests/test_propiedad_equivalencia_r2.py` | crear | Equivalencia property-by-property contra el oráculo vivo; P-18; contabilidad `P_before==P_after`. |

**Ownership de la proyección:** `proyectar_escena_compatibilidad` y `resolver_destino` viven
en el **soporte de test W3** porque el PLAN W3 no lista ningún fichero de producto para ellas
(y W5 las posee como producto en §4.7.1/§4.7.2). Son puras y test-only; no hay segunda verdad
de producto.

## 3 — Clasificación legacy (A/B/C/D)

| campo legacy | clase | representación nueva |
|---|---|---|
| `id`, `nombre`, `descripcion` | A world/script | `Escena.id`/`titulo`/`descripcion` |
| `opciones` | A presentación | `Escena.opciones_sugeridas` (orden/texto exactos) |
| `riesgos` | A world/script | `Escena.riesgos` (orden/texto exactos) |
| `efectos_de_entrada` | A world/script | `Escena.efectos_de_entrada` (`a_dict()` exacto) |
| `condiciones_de_acceso` objeto/condición | A world/script | `Acceso.cerradura.requisito` (scene-local, `destino=None`) |
| `opciones` rotadas / `estado` | C synthetic | `proyectar_escena_compatibilidad` |
| `ALIAS_DESTINO` | D resolución | `GuionAventura.aliases_destino` (global exacto) |
| `iluminacion` | — (no existía) | `None` = NOT SPECIFIED (no se infiere de la prosa) |

La llave `obj:llave` de `camara_sellada` y los dos accesos que alojan las condiciones legacy
son **formalización** de hechos que la prosa ya afirma/declara, no hechos nuevos.

## 4 — Invariantes

- 8 escenas exactas; slugs y orden conservados; `validar_guion(A) == []`.
- Precedencia: ID exacto → alias global → alias local → `None` (fail closed).
- MD5 exacto: `md5(f"{personaje_id}:{id}").hexdigest()` base 16, `% len`, `[idx:]+[:idx]`, `[]`
  si vacío.
- `iluminacion=None` en las 8 (NOT SPECIFIED).
- La fixture A es **canónica para la regresión**, pero **no** es autoridad de runtime (W5).
- Sin parser Markdown, sin writer, sin consumidor runtime.

## 5 — Non-goals

Cutover de runtime / retirada `ESCENAS` (W5) · `proyectar`/`ContextoDM`/`ContextoJugador`
(W4) · `M` v3/`002` (W6) · conformance/ADR (W7) · autoría (R5) · R3.

## 6 — G11

`test_fixture_8_escenas.py` + `test_propiedad_equivalencia_r2.py` cierran G11 (migración de
fixture de equivalencia estricta). G9 W2 permanece cerrado; W4 sigue dueña de la divulgación.
