# VERIFICACIÓN W8a — FASE 0 read-only (bloque A)

> R1-05 W8a. Sesión fresca. **Sin commit** (pendiente de review posterior).
> Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK11.1, NK11.5) y PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (§W8a).

## 0. Estado formal y preflight

| check | valor |
|---|---|
| HEAD esperado | `ddd7d811c7111602cf45911ffdfc16eafec5e460` |
| HEAD real (`git rev-parse HEAD`) | `ddd7d811c7111602cf45911ffdfc16eafec5e460` ✅ |
| cambios tracked antes | 0 ✅ |
| untracked preexistentes | 131 (ajenos; preservados) ✅ |
| baseline de partida | `2827 passed` (reproducido) ✅ |
| W7 | cerrada/congelada (no tocada) ✅ |

Historia inmediata: `91386fb` (implementación W7) → `ddd7d81` (evidence W7). HEAD pedido = `ddd7d81`.

## 1. Cláusulas normativas aplicadas

- **NK11.1** — FASE 0 read-only, cuatro bloques A/B/C/D, `INVALID REQUEST ⇒ ZERO WRITES`.
- **NK11.5** — validador de schema: `validar_argumentos_herramienta(h, args) -> OK | ERROR(motivo, ruta)`;
  dialecto real (`type/properties/required/additionalProperties:false/enum/minimum/maximum/items`);
  fail-closed ante keyword desconocido; sin inyectar `default`; **un solo** validador autoritativo.
- **R1-05-130/131/145** — fail-closed de configuración; equivalencia de veredicto; validador único.
- **PLAN §W8a** — ficheros `validacion_schema.py` (nuevo) + `registro.py` (seam); tests
  `test_validacion_schema.py`, `test_validacion_schema_fase0.py`,
  `test_auditoria_dialecto_schema.py`, `test_fase0_readonly.py`; «sin consumidor productivo hasta
  W8b/W9».

## 2. Orden FASE 0 y recorte de W8a

Orden canónico (kernel NK11.1 + §9.8 histórico): `parse(0) → lookup(1) → schema/args(2) →
capacidad(3) → identidad(4) → precondiciones read-only(5) → admitir/BEGIN(6+)`.

W8a implementa **lookup(1) + bloque A(2)** y expone el seam `resolver`/`validar_argumentos`.
No reordena ni implementa 3-6. Detalle y adjudicación de la contradicción del prompt en
`MAPA-NORMATIVO-W8a.md` §0.

## 3. Parse / lookup

| propiedad | evidencia |
|---|---|
| lookup exacto por nombre interno | `RegistroHerramientas.resolver` (`registro.py`) |
| lookup exacto por nombre API | idem vía `nombre_api_a_interno` existente |
| sin fuzzy / sin alias inventados | `test_seam_fase0_tool_desconocida_fail_closed` |
| tool desconocida fail-closed | `HerramientaNoRegistrada` (excepción existente, NK11.1) |
| «parse» de forma raíz | `validar_argumentos_herramienta` valida `type:object` contra `None`/lista/scalar (`test_args_no_objeto_contra_schema_objeto`) |

No se introduce parse raw de `/tool` (es el borde externo W8b/W9; ver §9).

## 4. Schema / argumentos (`validar_argumentos_herramienta`)

Cubierto por `tests/test_validacion_schema.py` (20 casos) y
`tests/test_auditoria_dialecto_schema.py`:

- `required`, `additionalProperties:false`, `type`, `enum` por valor JSON (bool ≠ int),
  `minimum`/`maximum`, `items` recursivo, objetos anidados con ruta (`enemigos[0].hp_max`).
- `integer` no admite `bool` ni `float` fraccionario; `number` admite `int`.
- `description`/`default` no validan; **no** se inyecta `default`; **no** se muta `args`.
- Keyword desconocido ⇒ `error_configuracion=True` (fail-closed), incluso si el campo no se aporta.
- Inventario AST real: 0 keywords no soportados (`test_inventario_real_del_dialecto_no_tiene_keywords_no_soportados`).

## 5. `validar_argumentos_herramienta` es read-only y autoritativo

- Módulo puro: no importa `persistencia`/`memoria`/`estado`/`nucleo` ni `os`/`shutil`/`subprocess`
  (`test_validacion_schema_no_importa_nada_que_escriba_o_lea_disco`).
- No llama a `open`/`write*`/`append`/`begin`/`ejecutar`/`publicar`/`uuid4`/reloj
  (`test_validacion_schema_no_llama_a_escritura_ejecucion_ni_begin`).
- El seam `registro.validar_argumentos` no despacha ni ejecuta
  (`test_seam_fase0_del_registro_no_despacha_ni_ejecuta`).
- Un solo validador: el seam delega en la función libre
  (`test_seam_fase0_usa_el_mismo_validador`, `test_un_solo_validador_autoritativo`).

## 6. Identity / campaign → **fuera de W8a** (W8b)

NK11.6 (binding de campaña) y bloque C (identidad) pertenecen a **W8b** según la tabla de ownership
del PLAN (líneas 141-144) y su §W8b; W8a no los implementa. Ver `MAPA-NORMATIVO-W8a.md` §0. No se
ejercen casos «wrong identity/wrong campaign» en W8a: no existen aún. Se documenta como frontera.

## 7. ZERO WRITES (válido e inválido)

Dos oráculos en `tests/test_fase0_readonly.py`:

1. **Inventario byte-a-byte** (ruta, tamaño, `sha256`, `mtime_ns`, incluye directorios) del árbol
   productivo antes/después, para válido y para required-ausente/adicional/tipo/enum:
   `test_fase0_validos_e_invalidos_cero_escrituras`.
2. **Guardia de primitivas de escritura** independiente de la ruta: `open`, `Path.write_*`,
   `Path.touch/mkdir/unlink`, `os.replace/remove/mkdir/makedirs` fallan si se invocan durante la
   FASE 0 (válido, inválido, tool desconocida): `test_fase0_no_usa_ninguna_primitiva_de_escritura`.

Además: `test_fase0_no_crea_directorio_inexistente`, `test_herramienta_desconocida_cero_escrituras`.

## 8. NO BEGIN / NO INTENT / NO batch / NO APPLY / no effect_seq

- No existe ningún `BEGIN`/`admitir_unidad`/`begin_unidad` en la ruta W8a (AST §5).
- No se publica `LLMToolBatch`/`ToolInvocationPlan`; no se llama a W7 (`planificacion.py` intacto).
- No se llama a `dispatch`/`ejecutar` desde la FASE 0: `test_seam_fase0_no_ejecuta_la_tool`.
- Sin `ctx.tx` productivo, sin routing APPLY, sin main-loop (W9).

## 9. Tools reales (sección 30)

`test_fase0_sobre_tools_reales` y `test_fase0_sobre_tool_real_anidada` validan schemas **reales**
(leídos de las clases, sin instanciar): `consecuencia.resolver_caida`,
`exploracion.resolver_accion`, `exploracion.tirada_habilidad`, `escena.transicionar`,
`combate.añadir_enemigo` (válido/enum/rango anidado). No se ejecuta negocio.

## 10. Determinismo

Mismo `(schema, args)` ⇒ mismo veredicto, sin reloj/aleatoriedad/uuid
(`test_validador_puro_es_idempotente_y_determinista`, repetición en el test de cero-escrituras).

## 11. Fronteras

### 11.1 W8a → W8b (capacidad/exposición)
- `registro.py`/`validacion_schema.py` no contienen `PUBLIC`/`INTERNAL`/`capacidad`/
  `HerramientaNoAccesible`/`binding_campana` (`test_w8a_no_introduce_semantica_de_capacidad_w8b`).
- `turno.confirmar` sigue **no registrada** (`test_turno_confirmar_sigue_no_registrada`); el test W5
  `tests/test_turno_confirmar_no_expuesta.py` sigue verde.
- El `dispatch` productivo **aún no** valida schema: la integración + gate llegan en W8b
  (`test_dispatch_productivo_no_valida_aun_schema_w8b`).
- RG W8a: `rg 'PUBLIC|INTERNAL|capability|capacidad|binding_campana'` sobre los ficheros W8a → 0 hits.
  Sí aparecen `dispatch_api`/`esquemas_disponibles` en `registro.py`, **preexistentes y sin cambios**
  (`git diff` sólo añade el seam). `esquemas_disponibles` **no** se modificó.

### 11.2 W8b → W9 (main-loop)
- Sin cambios en `nucleo/agente.py` ni `nucleo/bucle.py` (`git diff --stat` vacío).
- Sin `ctx.tx` productivo, sin startup, sin routing APPLY.

## 12. Congelación de waves previas

`git diff --stat` tracked: sólo `src/dm_agent/herramientas/registro.py` (+29) y
`tests/test_r1_05_baseline.py`. Ninguno de W3/W5/W6/W7 tocado (`agente.py`, `bucle.py`,
`planificacion.py`, `planificadores.py`, `coordinador.py`, `commit.py`, `reconciliacion.py`,
`transicion.py` sin cambios).

## 13. Baseline

Retirado **sólo** `validar_argumentos_herramienta` de `SIMBOLOS_R1_05_AUSENTES`
(`tests/test_r1_05_baseline.py`), que era el único símbolo pendiente y W8a lo introduce. No se retiró
ningún símbolo W8b/W9/startup. `python scripts/check_linea_base.py` ✅.

## 14. Tests y gates

Comando focal PLAN:
```
pytest tests/test_validacion_schema.py tests/test_validacion_schema_fase0.py \
       tests/test_auditoria_dialecto_schema.py tests/test_fase0_readonly.py -q   # 51 passed
```

| gate | resultado |
|---|---|
| W8a focal (+baseline+turno_confirmar) | **60 passed** |
| W7 / W6 / W5 / W4 / W3 / W2 / W1 / W0b / audit subsets | 51 / 79 / 91 / 122 / 84 / 121 / 70 / 31 / 77 passed |
| `ruff check src tests scripts` | **All checks passed** |
| `ruff format --check src tests scripts` | **260 files already formatted** |
| `mypy src/dm_agent` | **Success: no issues found in 84 source files** |
| `python scripts/check_linea_base.py` | ✅ |
| `python scripts/check_perfil.py` | ✅ |
| **`pytest -q` (suite completa)** | **2878 passed** (baseline 2827 + 51 nuevos) |

Nota: `ruff check .` (dot, no el gate) reporta 28 errores **preexistentes en `.scratch/`** (probes de
W4/W5 ajenos a W8a); el gate del PLAN (`src tests scripts`) está limpio. `mypy scripts` tiene un fallo
**preexistente** de doble módulo `_regreso` (`scripts/_regreso/`), no tocado por W8a y fuera del gate
del PLAN (`mypy src/dm_agent`).

## 15. Sensibilidad de los tests (step 38)

Cada mutación se aplicó temporalmente, se ejecutó el test y se restauró el fichero
(diff posterior vacío). Evidencia:

| # | mutación | test que debe fallar | resultado |
|---|---|---|---|
| A | `validar_argumentos_herramienta` omite `_validar` | `tests/test_validacion_schema.py` | **11 failed** |
| B | `resolver` cae a `next(iter(...))` (acepta desconocida) | `test_seam_fase0_tool_desconocida_fail_closed` + `test_herramienta_desconocida_cero_escrituras` | **2 failed** |
| C | validación llama a `open(..., "w")` | `test_fase0_no_usa_ninguna_primitiva_de_escritura` | **1 failed** |
| D | `capacidad = "PUBLIC"` en `registro.py` | `test_w8a_no_introduce_semantica_de_capacidad_w8b` | **1 failed** |
| F | `begin()` en la FASE 0 | `test_validacion_schema_no_llama_a_escritura_ejecucion_ni_begin` | **1 failed** |
| G | el seam llama a `self.dispatch` | `test_seam_fase0_del_registro_no_despacha_ni_ejecuta` | **1 failed** |
| E | registrar `turno.confirmar` en el registro | `test_turno_confirmar_no_expuesta.py` (W5) + `test_turno_confirmar_sigue_no_registrada` | cubierto por W5 (guarda viva) |

## 16. Desviaciones / adjudicaciones (reportadas)

1. **Alcance del prompt vs PLAN/kernel.** El prompt pedía «FASE 0 completa (parse/identity/campaign)».
   El PLAN asigna A→W8a y B/C/D→W8b, y su rollback dice «sin consumidor productivo hasta W8b/W9».
   Se siguió el PLAN: W8a = bloque A + seam. Identidad/campaña/capacidad → **W8b**.
2. **`dispatch` productivo.** El kernel R1-05-145 pide que el dispatch use el validador. Probado en
   W8a, el wiring rompe **12 tests productivos** (mensajes de error y kwargs internos `_hp_antes`),
   contradiciendo el rollback de W8a. Se difiere a **W8b** (junto con el gate, tal como describe el
   pseudocódigo de `dispatch_api`); `test_dispatch_productivo_no_valida_aun_schema_w8b` guarda la
   frontera. Esto es una **diferencia conocida** entre el plan de tests W8a («mismo validador en FASE
   0 y dispatch») y la implementación W8a; queda para adjudicación del review.
3. **Parse raw de `/tool`** no existe en W8a (borde externo W8b/W9). Los casos adversariales de JSON
   inválido/null/array se cubren como validación de forma raíz en `validar_argumentos_herramienta`.
4. **`boolean` donde `integer`**: cubierto (`integer` rechaza `bool`); `NaN`/`Infinity` no se
   introducen porque el contrato de argumentos es `dict` ya parseado (parse JSON es del borde).

## 17. Declaración

R1-05 **W8a IMPLEMENTADA Y VERDE — PENDIENTE PHASE-0 REVIEW**.
FASE 0 READ-ONLY (bloque A) integrada; parse/lookup/schema/`validar_argumentos_herramienta`
read-only; valid e inválido zero-write; 0 BEGIN/INTENT/effect_seq/tool execution/batch/plan;
determinista; `turno.confirmar` sigue no expuesta; 0 semántica W8b/W9.
**No commit. No W8b. No W9.**
