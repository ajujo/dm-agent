# VERIFICACIÓN — R1-05 W8b

> PUBLIC/INTERNAL · CAPABILITY · IDENTITY/CAMPAIGN BINDING · EXTERNAL DISPATCH GATE
> Modelo: DeepSeek V4.1 Flash · thinking: high · sesión fresca.
> HEAD de partida verificado: `a9588b1c8ead3925a1a421d47ba4a628fc302aef`.
> Historia inmediata: `a4f6f1a` (implementación W8a) → `a9588b1` (evidence W8a).
> Baseline reproducido: `pytest -q` → **2878 passed**.
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK11.1/NK11.5/NK11.6/
> NK11.8/NK11.9) y PLAN `2026-09-23-r1-05-checkpoint-autosave-coherente.md` (§W8b/W9, tabla
> L141-144). La SPEC `2026-09-21-r1-05-*` es histórica y no normativa.

## 1. Resultado

`R1-05 W8b IMPLEMENTADA Y VERDE — PENDIENTE CAPABILITY/BINDING REVIEW` (no commit).

- `pytest -q`: **2919 passed** (2878 baseline + 41 nuevos W8b).
- `ruff check src tests scripts`: **All checks passed**.
- `ruff format --check src tests scripts`: **263 files already formatted**.
- `mypy src/dm_agent`: **Success: no issues found in 85 source files**.
- `python scripts/check_linea_base.py`: ✅.
- `python scripts/check_perfil.py`: ✅.

## 2. Ficheros

### Producto (7 modificados + 1 nuevo)
| fichero | cambio |
|---|---|
| `src/dm_agent/herramientas/base.py` | constantes `CAPACIDAD_PUBLIC/INTERNAL/EXTERNAL` + `capacidad_de(h)` (default `PUBLIC`). **No** se añade `capacidad` al `Protocol` (el kernel prohíbe imponerlo a las implementaciones existentes; hacerlo rompía mypy en `bucle.py`). |
| `src/dm_agent/herramientas/registro.py` | `HerramientaNoAccesible`; `dispatch_api(nombre, ctx, *, capacidad=EXTERNAL, **args)` con orden lookup → capacidad → schema → binding → `dispatch` (precondición+ejecución); resolución por API o nombre interno; `esquemas_disponibles` omite no-PUBLIC. `dispatch` interno **sin** cambios. |
| `src/dm_agent/herramientas/turno.py` | `capacidad = CAPACIDAD_INTERNAL`; comentarios actualizados a W8b. |
| `src/dm_agent/nucleo/binding_campana.py` **(nuevo)** | autoridad de campaña, mismatch `RECHAZO_IDENTIDAD`, `sesion_ligada_a`, `aventura_ligada_a`, `validar_binding_de_despacho`, `retirar/inyectar_campaña_id` (puras). Read-only. |

### Tests (5 modificados + 2 nuevos)
| fichero | cambio |
|---|---|
| `tests/test_capacidad_internal.py` **(nuevo)** | capacidad, gate, vocabulario externo, validador W8a, equivalencia, orden, binding de borde, precondición, vía INTERNAL, `turno.confirmar`, cero-ejecución/cero-escritura, boundary W9. |
| `tests/test_binding_campana.py` **(nuevo)** | autoridad, mismatch, sesión, aventura, cross-campaña, inyección/retirada puras, read-only. |
| `tests/test_turno_confirmar_no_expuesta.py` | adaptado: «no registrada» → «registrable INTERNAL, no expuesta externamente». |
| `tests/test_auditoria_dialecto_schema.py` | la guarda W8a `test_w8a_no_introduce_semantica_de_capacidad_w8b` se sustituye por `test_w8b_introduce_capacidad_y_gate` (W8b cruza la frontera por diseño). `dispatch` sigue sin validar schema (test intacto). |
| `tests/test_cli.py`, `tests/test_agent_tool_robustness.py` | dobles con `schema={"type":"object","properties":{},"additionalProperties":False}` que recibían args → `{"type":"object"}` (contrato real del doble; no se toca el validador). |

## 3. Invariantes y orden

```
dispatch_api(nombre_api, ctx, *, capacidad=EXTERNAL, **args):
  1. h := resolver(nombre_api)                    # API o nombre interno, fail-closed
  2. capacidad != INTERNAL y capacidad_de(h) != PUBLIC
        -> HerramientaNoAccesible                 # CERO escrituras, CERO ejecutar
  3. validar_argumentos_herramienta(h, args)      # MISMO validador W8a
        falla -> ResultadoHerramienta(ok=False)
  4. validar_binding_de_despacho(args, ctx)       # NK11.6
        falla -> RECHAZO_IDENTIDAD (ok=False)
  5. dispatch(h.nombre, ctx, **args)              # disponible (D) + ejecutar (E)
```

Cláusulas: NK11.1 A/B/C/D, NK11.5 (validador único), NK11.6 (binding), NK11.8 (gate `EXTERNAL`
+ `turno.confirmar` INTERNAL), NK11.9 (errores recuperables sin traceback), I-W13 (ningún commit
`registered ∧ ungated`), I-CAMP (pre-efecto, cero escrituras), I-W8.

## 4. Tests focal

| selección | resultado |
|---|---|
| **W8b focal** (`test_capacidad_internal.py test_binding_campana.py`) | **41 passed** |
| W8a focal (validacion_schema, fase0, auditoria_dialecto, fase0_readonly) | 51 passed |
| W7 (planificadores, tool_planning/recovery/crash, writers_directos) | 51 passed |
| W6 (producers + coordinador_producers) | 85 passed |
| W5 (commit_* + ancla_commit* + turno_confirmar) | 92 passed |
| W4 (coordinador_* + reconciliacion) | 82 passed |
| W3 (validacion_estricta_*) | 47 passed |
| W2 (testigo, inventario, sesion_jsonl, seleccion_estado) | 66 passed |
| W1 (aventura_esquema, turno_pendiente, seleccion_esquema, sesion_campana) | 102 passed |
| W0b (harness_selfcheck) | 15 passed |
| audit (rutas_mutacion, writers_directos, tool_discipline, identidad) | 144 passed |
| baseline | 2 passed |
| **suite completa** | **2919 passed** |

## 5. Sensibilidad (step 40)

Cada mutación se aplicó temporalmente sobre el fichero, se ejecutó el test y se restauró.
El script compara `sha256` antes/después: **ficheros idénticos al inicio**.

| # | mutación | test | resultado |
|---|---|---|---|
| M1 | `esquemas_disponibles` no filtra INTERNAL | `test_capacidad_internal.py` | **4 failed**, 26 passed |
| M2 | gate `EXTERNAL` acepta INTERNAL | `test_capacidad_internal.py` | **8 failed**, 22 passed |
| M3 | `turno.confirmar` marcada `PUBLIC` (literal) | `test_capacidad_internal.py` | **2 failed**, 28 passed |
| M4 | `dispatch_api` omite la validación de schema | `test_capacidad_internal.py` | **9 failed**, 21 passed |
| M5 | mismatch de campaña aceptado | `test_binding_campana.py` | **2 failed**, 9 passed |
| M6 | `nucleo/bucle.py` importa `binding_campana` | `test_w9_boundary_intacto` | **1 failed**, 29 passed |

Sensibilidad de M5/M6 confirmada; M1-M4 confirman gate/vocabulario/validador. (Una mutación
previa de M3 a `CAPACIDAD_PUBLIC` produjo `1 error` por nombre no importado: se repitió con el
literal `"PUBLIC"` para que el fallo fuese conductual.)

## 6. Autorreview (step 45)

| # | propiedad | veredicto |
|---|---|---|
| 1 | modelo de capacidad exacto (`PUBLIC`/`INTERNAL`, default `PUBLIC`) | ✅ |
| 2 | PUBLIC visible externamente | ✅ |
| 3 | INTERNAL invisible externamente (`esquemas_disponibles`) | ✅ |
| 4 | INTERNAL rechazado por `dispatch_api` externo | ✅ |
| 5 | `turno.confirmar` registrable/INTERNAL | ✅ |
| 6 | `turno.confirmar` NO expuesta | ✅ |
| 7 | no ventana `registered ∧ ungated` (gate en el mismo commit) | ✅ |
| 8 | validador W8a reutilizado | ✅ |
| 9 | sin segundo validador | ✅ |
| 10 | veredicto de schema equivalente FASE 0/`dispatch_api` | ✅ |
| 11 | identidad de campaña correcta | ✅ |
| 12 | wrong identity reject | ✅ |
| 13 | campaign binding correcto | ✅ |
| 14 | cross-campaign reject | ✅ |
| 15 | binding read-only | ✅ |
| 16 | reject zero-write | ✅ |
| 17 | reject no execute | ✅ |
| 18 | aliases no bypass (no hay aliases; gate por tool resuelta) | ✅ |
| 19 | registry no mutation | ✅ |
| 20 | 0 main-loop | ✅ |
| 21 | 0 raw parse | ✅ |
| 22 | 0 startup | ✅ |
| 23 | final writer audit reservado W9 | ✅ |

## 7. Freeze check (step 44)

`git diff --stat` vacío en `nucleo/agente.py`, `nucleo/bucle.py`, `estado/planificacion.py`,
`herramientas/planificadores.py`, `estado/coordinador.py`, `estado/commit.py`. Sin cambios en
W7/W6/W5/W4. Sin `ctx.tx` productivo, sin JOIN, sin startup.

## 8. Desviaciones / adjudicaciones (reportadas)

1. **Registro productivo de `turno.confirmar` (prompt §6 vs PLAN).** El prompt pide que W8b sea el
   primer commit que la *registra* productivamente. El PLAN asigna el registro del bucle a **W9**
   (§W9: «registrar `turno.confirmar` con su gate ya presente (W8b)») y la lista de ficheros de
   W8b no incluye `nucleo/bucle.py` ni `estado/coordinador.py`. Se sigue el PLAN: W8b introduce
   capacidad + gate + filtro de vocabulario (de modo que el registro de W9 ya es seguro) y prueba
   el registro INTERNAL en registros aislados. `turno.confirmar` no está en el registro productivo
   del bucle todavía (correcto por PLAN). No existe ventana `registered ∧ ungated`: en cualquier
   registro que la contenga, el gate ya está.
2. **`capacidad` fuera del `Protocol`.** El kernel dice «el `Protocol` **no** impone el atributo a
   las implementaciones existentes». Añadirlo como miembro del `Protocol` rompía `mypy` (las tools
   reales no lo declaran). Se implementa el default normativo en `capacidad_de`, no en el
   `Protocol`.
3. **`validacion_schema.py` intacto.** El validador de W8a (bloque A) sigue puro y sin capacidad/
   binding: el gate/binding viven en `registro.py`/`binding_campana.py` (NK11.5).
4. **`dispatch` interno intacto.** La validación se cablea en `dispatch_api` (borde externo +
   vía programática INTERNAL), no en `dispatch` (call-sites internos legacy con kwargs como
   `_hp_antes`). Es la decisión de la review W8a («el borde correcto es `dispatch_api`»).
5. **Mensaje de rechazo por `/tool`.** `bucle._dispatch_y_formatear` captura la excepción de forma
   genérica y añade «(mutación posiblemente aplicada)»; el mensaje es impreciso para un rechazo de
   capacidad, pero §22/§44 prohíben tocar `bucle.py` en W8b. Queda como mejora de W9.

## 9. Declaración

```
R1-05 W8b IMPLEMENTADA Y VERDE — PENDIENTE CAPABILITY/BINDING REVIEW

PUBLIC/INTERNAL INTEGRADO
CAPABILITY GATE INTEGRADO
EXTERNAL VOCABULARY FILTRA INTERNAL
dispatch_api USA VALIDATOR W8a
VEREDICTO SCHEMA W8a/dispatch_api EQUIVALENTE
IDENTITY BINDING INTEGRADO
CAMPAIGN BINDING INTEGRADO
CROSS-CAMPAIGN FAIL-CLOSED
REJECTION ZERO-WRITE CONFIRMADO
REJECTION 0 TOOL EXECUTION
turno.confirmar REGISTRADA INTERNAL (seam aislado; productiva en W9 por PLAN)
turno.confirmar NO EXPUESTA EXTERNAMENTE
0 VENTANA REGISTERED+UNGATED
INTERNAL PROGRAMMATIC SEAM PREPARADO
0 RAW EXTERNAL PARSE
0 MAIN-LOOP
0 ctx.tx/JOIN PRODUCTIVO
0 STARTUP
FINAL WRITER ROUTING AUDIT RESERVADA W9
W9 BOUNDARY INTACTO

NO commit. NO W9.
```

---

## CORRECCIÓN POST-REVIEW (GPT-5.6 Sol RED → fixes)

> Esta verificación describe el estado **pre-review**. Tras el RED (3 Critical / 1 Moderate /
> 3 Minor) se aplicó la corrección dirigida; ver
> `ADJUDICACION-CORRECCION-REVIEW-W8b.md`.

- **C-W8B-01** cerrado: `dispatch_api` ya **no** tiene parámetro `capacidad`; capacidad
  EXTERNAL hardcodeada y seam separada `dispatch_interno` (INTERNAL). Payload no eleva.
- **C-W8B-02** cerrado: binding fail-closed sin autoridad; `registro.campaña_autoridad`
  (runtime de confianza) fijado por el borde. `agente.py` intacto.
- **C-W8B-03** cerrado: id canónico (reutiliza `_nombre_simple_segmento`) + containment
  `resolve()/relative_to`, con cobertura de traversal/absoluto/symlink.
- **M-W8B-01** cerrado: `turno.confirmar` registrada productivamente en `_crear_registro`
  (solo registro; uso programático en W9).
- **Minors** 1/2/3 cerrados.
- Suite: **2929 passed**.
