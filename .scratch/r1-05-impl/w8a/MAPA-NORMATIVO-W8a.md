# MAPA NORMATIVO — R1-05 W8a (FASE 0 read-only, bloque A)

> Estado: FASE 0 de implementación (read-only recon). HEAD: `ddd7d811c7111602cf45911ffdfc16eafec5e460`.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK11.1, NK11.5) y PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (W8a / W8b / W9).
> La SPEC `2026-09-21-r1-05-*` es **histórica y no normativa**.

## 0. Adjudicación de alcance (contradicción detectada en el prompt y en el PLAN)

El prompt del operador describe W8a como «FASE 0 completa: parse, lookup, schema, argumentos,
identity, campaign, read-only». El kernel NK11.1 define FASE 0 como **cuatro bloques** (A/B/C/D).
El **PLAN** reparte esos bloques por wave:

| fuente | bloque A (schema) | bloques B/C/D |
|---|---|---|
| PLAN tabla de ownership (líneas 141-144) | **W8a** (`validacion_schema.py`, NK11.5) | **W8b** (`base.py`/`registro.py` + `binding_campana.py`, NK11.6) |
| PLAN §W8a objetivo/cambios/tests | validador puro + resolución por registro; **sin gate** | — |
| PLAN §W8a rollback | «sin consumidor productivo hasta W8b/W9» | — |
| PLAN §W8b objetivo | — | capacidad PUBLIC/INTERNAL, gate EXTERNAL, binding de campaña |

La frase del §W8a «identidad/binding (bloque C) y precondiciones read-only (bloque D)» es un
**residuo de la antigua W9a** y **contradice** (a) la tabla de ownership del propio PLAN,
(b) la lista de «Ficheros previstos» de W8a (sólo `validacion_schema.py` + `registro.py`),
(c) los «Tests exactos» de W8a (sólo schema/cero-escrituras) y (d) el §W8b, que reclama el binding.

**Decisión (siguiendo kernel/PLAN, como exige el prompt):** W8a implementa **sólo el bloque A**
(validador `validar_argumentos_herramienta` + resolución por el mismo registro + defensa en
profundidad en `dispatch`). B/C/D/H (capacidad, identidad, campaña, exposición) quedan **fuera** y
pertenecen a **W8b**; la ejecución (I) es **W9**. Se reporta en `VERIFICACION-W8a-PHASE0-READONLY.md`.

## 1. Tabla check → input → autoridad → error → orden → puede escribir → owner

| # | check | input | autoridad | error | orden | ¿escribe? | owner |
|---|---|---|---|---|---|---|---|
| A1 | parse de forma de `args` (tipo raíz) | `args` (dict/None/list/scalar) | `h.schema.type` | `ok=False` (type) | 1 | **no** | W8a |
| A2 | tool lookup | nombre interno o API | `RegistroHerramientas._herramientas`/`_api_a_interno` | `HerramientaNoRegistrada` (fail-closed) | 1 (antes de schema) | **no** | W8a |
| A3 | schema validation | `(h.schema, args)` | `validar_argumentos_herramienta(h, args)` | `ResultadoValidacion(ok=False, motivo, ruta)` | 2 | **no** | W8a |
| A4 | argument validation (required/enum/type/limits/items/additionalProperties) | `(h.schema, args)` | idem | idem | 2 | **no** | W8a |
| A5 | fail-closed keyword desconocido | `h.schema` | NK11.5 (`R1-05-130`) | error de **configuración** | 2 (audit previo) | **no** | W8a |
| B | capacidad PUBLIC/INTERNAL | `h.capacidad`, capacidad solicitada | NK11.1 (bloque B) | `HerramientaNoAccesible` | 3 | **no** | **W8b** |
| C | identidad / binding | `campaña_id`/`sesion_id`/`aventura_id` | NK11.6 | `RECHAZO_IDENTIDAD` | 4 | **no** | **W8b** |
| D | precondiciones read-only | estado actual | NK11.1 (bloque D) | `ok=False`/rechazo | 5 | **no** | **W8b** |
| E | parse raw JSON de `/tool` | línea de comando | §9.8 (histórico) / NK11.1 | rechazo pre-BEGIN | 0 | **no** | **W8b/W9** (borde) |
| F | campaña (runtime) | runtime R1-04 | NK11.6 | `RECHAZO_IDENTIDAD` | 4 | **no** | **W8b** |
| H | capability/exposure gate (`turno.confirmar`) | caller externo/interno | NK11.8 | `HerramientaNoAccesible` | 3 | **no** | **W8b** |
| I | ejecución/APPLY/BEGIN | `ctx.tx` | NK3/NK4/NK8 | — | 6+ | **sí** | **W9** |

## 2. Orden exacto de FASE 0 (kernel NK11.1 + §9.8 histórico) y recorte W8a

```
FASE 0 completa (NK11.1):
  1. parse (borde externo; no en W8a)                      -> W8b/W9
  2. lookup por el MISMO registro                           -> W8a (A2)
  3. schema / argumentos (bloque A)                         -> W8a (A1/A3/A4/A5)
  4. capacidad (bloque B)                                   -> W8b
  5. identidad/binding (bloque C)                           -> W8b
  6. precondiciones read-only (bloque D)                    -> W8b
  --- fin FASE 0 ---
  7. admitir_unidad / BEGIN                                 -> W9
```

W8a sólo posee `2` y `3`. No reordena nada: los pasos 4-7 no se implementan.

## 3. Contrato del validador (NK11.5 / R1-05-145)

```
validar_argumentos_herramienta(h: Herramienta, args: dict[str, Any]) -> ResultadoValidacion
    # OK | ERROR(motivo, ruta) ; ruta = "enemigos[2].hp_max"
```

- **Puro**: no lee disco, no consulta `ctx`, no usa reloj, no muta `args`, no inyecta `default`.
- **Dialecto real** (inventario AST medido): `type`, `properties`, `required`,
  `additionalProperties` (sólo `false`), `enum`, `minimum`, `maximum`, `items` (sub-schema único).
- `description`/`default` **no validan** (y `default` **no** se inyecta).
- Keyword desconocido ⇒ error de **configuración**, fail-closed.
- `integer` no admite `bool`; `number` sí admite `int`.
- `enum` compara por valor JSON (bool ≠ int).
- Un **solo** validador autoritativo, usado por FASE 0 y por el `dispatch` (defensa en profundidad).

## 4. Propiedad cardinal de W8a

`FASE 0 rechazada ⇒ ZERO WRITES`. Como W8a no posee ningún writer (el módulo no importa
`persistencia`/`memoria`/`estado` ni llama a `begin`/`ejecutar`/`publicar`/`append`), la propiedad
se cumple **estructuralmente** y se verifica con inventario byte-a-byte sobre `tmp_path`.

## 5. Fuera de alcance W8a (declarado)

- Sin `PUBLIC`/`INTERNAL`/`capacidad`/`tipos._api` gate (W8b).
- Sin `binding_campana.py` (W8b).
- Sin registro de `turno.confirmar` (W8b; el test W5 `test_turno_confirmar_no_expuesta.py` sigue verde).
- Sin cambios en `nucleo/bucle.py` ni `nucleo/agente.py` (W9).
- Sin parse raw de `/tool`, sin `admitir_unidad`, sin `BEGIN`, sin INTENT, sin batch/plan.
