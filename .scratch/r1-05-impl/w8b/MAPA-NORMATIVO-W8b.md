# MAPA NORMATIVO — R1-05 W8b

> Estado: FASE 0 de implementación (recon read-only). HEAD verificado:
> `a9588b1c8ead3925a1a421d47ba4a628fc302aef`.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`
> (NK11.1, NK11.5, NK11.6, NK11.8, NK11.9) y PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (§W8b, tabla de
> ownership L141-144, §W9). La SPEC `2026-09-21-r1-05-*` es **histórica y no normativa**.
> W8a **cerrada y congelada** (`a4f6f1a`/`a9588b1`): sólo el bloque A (validador puro
> `validar_argumentos_herramienta` + seam read-only `resolver`/`validar_argumentos`).

## 0. Alcance adjudicado (kernel/PLAN manda)

| bloque | contenido | owner |
|---|---|---|
| A. schema | `validar_argumentos_herramienta` (puro) | W8a — **congelado** |
| B. capacidad | `capacidad` PUBLIC/INTERNAL + gate `EXTERNAL` | **W8b** |
| C. identidad/binding | `campaña_id`/`sesion_id`/`aventura_id` (NK11.6) | **W8b** |
| D. precondiciones | `disponible(ctx)` read-only | **W8b** (integración en el borde) |
| E. `dispatch_api` | lookup → capacidad → schema → binding → precondiciones → ejecutar | **W8b** |
| F. INTERNAL programático | `dispatch_api(..., capacidad=INTERNAL)` | **W8b** (seam; sin call-site productivo) |
| G. main-loop/parse/routing | `agente.py`/`bucle.py`, parse raw | **W9** — **NO se toca** |

**Desviación reportada (prompt §6 vs PLAN).** El prompt §6 exige que W8b sea el primer
commit que *registra* `turno.confirmar` de forma productiva. El PLAN asigna el registro
productivo al main-loop (**§W9**: «registrar `turno.confirmar` **con su gate ya
presente** (W8b)») y la lista de ficheros de W8b **no** incluye `nucleo/bucle.py` ni
`estado/coordinador.py`. Se sigue el PLAN: W8b introduce capacidad + gate + vocabulario
externo filtrado (de modo que el registro productivo de W9 sea seguro), y demuestra el
registro INTERNAL en registros aislados y en la vía programática. El registro en el
registro del bucle queda, por PLAN, en W9 (ver §G).

## 1. Tabla normativa

`puede ejecutar` = ¿puede llegar a `h.ejecutar` en un veredicto afirmativo?;
`puede escribir` = ¿puede producir efectos durables en ese paso?

| # | requisito | cláusula | owner | fichero real | test | rechazo | puede ejecutar | puede escribir |
|---|---|---|---|---|---|---|---|---|
| B1 | `Herramienta.capacidad` con default normativo `PUBLIC` sin romper implementaciones | NK11.1 | W8b | `herramientas/base.py` (`capacidad_de`) | `test_capacidad_internal.py::test_default_capacidad_public` | n/a | n/a | no |
| B2 | capacidad declarada `INTERNAL` en `turno.confirmar` | NK11.8 | W8b | `herramientas/turno.py` | `test_capacidad_internal.py::test_turno_confirmar_es_internal` | n/a | n/a | no |
| B3 | gate `EXTERNAL` rechaza `INTERNAL` por nombre API | NK11.1/NK11.8 | W8b | `herramientas/registro.py` | `test_capacidad_internal.py::test_dispatch_api_externo_rechaza_internal` | `HerramientaNoAccesible` | **no** | no |
| B4 | gate cubre los **dos** vocabularios (API e interno) | NK11.1 | W8b | `herramientas/registro.py` | `test_capacidad_internal.py::test_gate_cubre_dos_vocabularios` | `HerramientaNoAccesible` | **no** | no |
| B5 | `esquemas_disponibles` **omite** INTERNAL | NK11.1/NK11.8 | W8b | `herramientas/registro.py` | `test_capacidad_internal.py::test_esquemas_externos_omiten_internal` | n/a (filtro) | n/a | no |
| B6 | sin lista negra de nombres fuera del registro | NK11.1 | W8b | `herramientas/registro.py` | `test_capacidad_internal.py::test_filtro_por_capacidad_no_por_nombre` | n/a | n/a | no |
| C1 | autoridad de campaña: unidad (`ctx.tx`) o runtime | NK11.6 | W8b | `nucleo/binding_campana.py` | `test_binding_campana.py::test_campana_autoridad` | n/a | n/a | no |
| C2 | `campaña_id` del llamador ≠ autoridad ⇒ `RECHAZO_IDENTIDAD` | NK11.6 | W8b | `nucleo/binding_campana.py` | `test_binding_campana.py::test_mismatch_campana_rechaza` | `RECHAZO_IDENTIDAD` | **no** | no |
| C3 | `sesion_id` ligada por relación durable (`campaña_de_apertura`) | NK11.6 | W8b | `nucleo/binding_campana.py` | `test_binding_campana.py::test_sesion_ligada` | `RECHAZO_IDENTIDAD` | **no** | no |
| C4 | `aventura_id` ligada por pertenencia a `campañas/<c>/aventuras/` | NK11.6 | W8b | `nucleo/binding_campana.py` | `test_binding_campana.py::test_aventura_ligada` | `RECHAZO_IDENTIDAD` | **no** | no |
| C5 | cross-campaña fail-closed | NK11.6/I-CAMP/A7 | W8b | `nucleo/binding_campana.py` | `test_binding_campana.py::test_cross_campana_fail_closed` | `RECHAZO_IDENTIDAD` | **no** | no |
| C6 | binding read-only (sin mkdir/backup/save/sesión) | NK11.6/I-CAMP | W8b | `nucleo/binding_campana.py` | `test_binding_campana.py::test_binding_es_read_only` | n/a | n/a | **no** |
| D1 | precondición `disponible(ctx)` se evalúa antes de ejecutar | NK11.1-D | W8b | `herramientas/registro.py` (vía `dispatch`) | `test_capacidad_internal.py::test_precondition_before_execute` | `ok=False` | **no** | no |
| E1 | `dispatch_api` usa el **mismo** validador W8a | NK11.1/NK11.5/R1-05-145 | W8b | `herramientas/registro.py` | `test_capacidad_internal.py::test_dispatch_api_usa_validador_w8a` | `ok=False` | **no** | no |
| E2 | equivalencia de veredicto schema FASE 0 ↔ `dispatch_api` | NK11.5/R1-05-145 | W8b | `herramientas/registro.py` | `test_capacidad_internal.py::test_equivalencia_schema_fase0_dispatch` | n/a | n/a | no |
| E3 | orden lookup → capacidad → schema → binding → precondición → ejecutar | NK11.1 | W8b | `herramientas/registro.py` | `test_capacidad_internal.py::test_orden_de_checks` | varía | varía | no |
| E4 | `dispatch` interno legacy **no** valida schema (kwargs internos) | NK11.1 (JOIN vs borde) | W8b (frontera) | `herramientas/registro.py` | `test_capacidad_internal.py::test_dispatch_interno_legacy_sin_schema` | n/a | sí | según tool |
| F1 | vía programática `dispatch_api(..., capacidad=INTERNAL)` ejecuta INTERNAL | NK11.8 | W8b | `herramientas/registro.py` | `test_capacidad_internal.py::test_via_interna_ejecuta_internal` | n/a | sí | según tool |
| F2 | `turno.confirmar` resoluble/registrable INTERNAL, invisible externo | NK11.8/I-W13 | W8b | `herramientas/turno.py`, `registro.py` | `test_capacidad_internal.py::test_turno_confirmar_registrada_internal` | n/a | n/a | no |
| G1 | main-loop/parse no modificados | PLAN §W9 / prompt §21-22 | **W9** | `nucleo/bucle.py`, `nucleo/agente.py` | `test_capacidad_internal.py::test_w9_boundary_intacto` | n/a | **no en W8b** | **no en W8b** |

## 2. Orden exacto del borde (NK11.1 pseudocódigo)

```
dispatch_api(nombre_api, ctx, *, capacidad=EXTERNAL, **args):
  1. interno := nombre_api_a_interno(nombre_api)          # lookup, fail-closed
  2. h       := obtener(interno)
  3. si capacidad == EXTERNAL y capacidad_de(h) != PUBLIC: # bloque B
        -> HerramientaNoAccesible                         # CERO escrituras, CERO ejecutar
  4. validar_argumentos_herramienta(h, args)               # bloque A (mismo validador W8a)
        si falla -> ok=False                              # sin INTENT, sin efecto
  5. validar binding de campaña (ctx)                      # bloque C (NK11.6)
        si falla -> RECHAZO_IDENTIDAD                     # CERO escrituras
  6. dispatch interno -> h.disponible(ctx)                 # bloque D (precondición)
        si no -> ok=False
  7. h.ejecutar(ctx, **args)                               # sólo aquí se ejecuta/escribe
```

`dispatch` (interno, legado) **no** cambia: no valida schema ni aplica gate (lo usan
los call-sites internos con kwargs como `_hp_antes`); el borde productivo es
`dispatch_api`, que llama a `dispatch` tras aplicar A/B/C.

## 3. Vocabulario (inventario real de tools)

| tool | nombre API | capacidad | razón normativa |
|---|---|---|---|
| `turno.confirmar` | `turno_confirmar` | **INTERNAL** | NK11.8: único escritor de `M`, sólo vía programática del coordinador. |
| todas las demás (ficha, hp_xp, dados, combate, escena, aventura, …) | `<api>` | **PUBLIC** (default) | NK11.1: las tools registradas no declaran `capacidad`; el default `PUBLIC` no rompe ninguna. |

**Sin prefijos mágicos y sin lista negra**: el filtro es `capacidad_de(h)`, no el nombre.

## 4. Propiedad cardinal

La capacidad + el gate + el filtro de vocabulario se introducen en el **mismo** commit.
Desde el instante en que un `RegistroHerramientas` contiene `turno.confirmar`
(capacidad `INTERNAL`), `dispatch_api` la rechaza externamente y `esquemas_disponibles`
la omite: **no existe una ventana `registered ∧ ungated`**.

## 5. Fuera de alcance W8b (declarado)

- Sin `admitir_unidad`/`BEGIN`/INTENT/`effect_seq`/batch/plan (W9).
- Sin parse raw de `/tool` ni de argumentos del LLM (W9).
- Sin cambios en `nucleo/agente.py` ni `nucleo/bucle.py` (W9).
- Sin cambios en W7 (`planificacion.py`, `planificadores.py`), W6 (producers), W5
  (`commit.py`, coordinador) ni W4 (coordinador/aborto).
- Sin registro productivo en el registro del bucle (PLAN §W9).
