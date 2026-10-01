# VERIFICACIÓN W12 — R1-05 · GUARDS / ESCAPE HATCHES

> HEAD de partida y de cierre: **`13a82da`** (W11 cerrada). 0 staged, sin commit.
> Autoridad: kernel NK4.7-quater/NK4.8/NK11.1/NK11.8 + N2/N3; PLAN §W12.
> Contrato extraído literalmente en `.scratch/r1-05-impl/w12/MAPA-NORMATIVO-W12.md`.
> Sensibilidad: `.scratch/r1-05-impl/w12/SENSITIVITY-W12.md`.
>
> W12 **no** crea semántica nueva. Cierra escapes y añade guards exactamente asignados
> por el kernel/PLAN: NK4.8 (camino directo), NK11.1 (INTERNAL), N2/N3 (INTENT durable
> y productores), NK4.7-quater (sin efectos fuera del coordinador).

## 0. Contrato W12 (extraído literalmente)

| elemento | cita |
|---|---|
| Objetivo | «Cerrar las vías no permitidas, sólo después de que el nuevo camino productivo (W9 main loop + W8b gate) esté funcional: `transiciones=None` en el borde productivo (prohibido), `INTERNAL` no invocable externamente (reafirmación), ningún efecto fuera del coordinator, AST guard del camino directo.» (PLAN §W12) |
| Invariantes | NK4.8, NK11.1 (prohibición), N2, N3 |
| Ficheros | `src/dm_agent/nucleo/bucle.py` (modificar); `tests/test_auditoria_rutas_mutacion.py` (ampliar); `tests/test_auditoria_guards_r1_05.py` (nuevo) |
| Tests exactos | `pytest tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_guards_r1_05.py -v`; `pytest -q` |
| Crash windows | Ninguna |
| Recovery | No aplica |

No hubo **HARD STOP**: el PLAN determina objetivo, invariantes, ficheros y tests.

## 1. Inventario de guards

| ID | propiedad protegida | cláusula | writer/bypass objetivo | guard | test | negro | owner |
|---|---|---|---|---|---|---|---|
| **G-W12-1 / R9** | Ningún módulo de `nucleo/` construye adaptadores/registro sin conmutador (`None` u omitido) | NK4.8 | `_crear_registro`, `crear_tools_*` (7 mutantes), `Mutador*`/`AdaptadorTransicion` | **nuevo** (regla R9 en `tests/test_auditoria_rutas_mutacion.py`) | `test_r9_ningun_modulo_de_nucleo_construye_sin_conmutador`, `test_r9_blanco_el_arbol_real_pasa` | `test_r9_negro_construir_sin_conmutador_marca` + S1/S2 | W12 |
| **G-W12-2** | El borde construye **siempre** el conmutador y lo reparte **una vez** | NK4.8 | registro sin `turno.confirmar` / segundo conmutador | **nuevo** (aserción runtime `_verificar_cableado_conmutador` en `bucle.py`) | smoke productivo + `test_w12_blanco_un_solo_coordinador_y_seam_internal` | S6 | W12 |
| **G-W12-3** | Ningún efecto fuera del coordinador; `ctx.tx` (`co.contexto`) se hila desde el coordinador | NK4.7-quater, N3, N2 | writer directo (`Sesion.*`, `GestorEstado.guardar_*`, `write_text/bytes`) junto al coordinador; `ContextoUnidad` a mano | **nuevo** (`tests/test_auditoria_guards_r1_05.py`) + refuerza W9 | `test_w12_blanco_ningun_efecto_fuera_del_coordinador`, `test_w12_blanco_el_contexto_sale_del_coordinador` | `test_w12_negro_un_writer_directo_junto_al_coordinador_marca`, `test_w12_negro_contexto_construido_a_mano_marca` + S3 | W12 |
| **G-W12-4** | `INTERNAL` no invocable externamente; filtro por capacidad, no por nombre; única INTERNAL | NK11.1, NK11.8, I-W13 | degradar `TurnoConfirmar` a `PUBLIC`; lista negra de nombres; JOIN-FASE-0 sin gate | **nuevo** (reafirmación estructural de W8b) | `test_w12_blanco_gate_por_capacidad_no_por_nombre`, `test_w12_blanco_join_fase0_rechaza_internal`, `test_w12_blanco_unica_internal_y_no_expuesta` | 3 negros unitarios + S5 | W12 |
| **G-W12-5** | Un solo `CoordinadorUnidad` por owner + seam `despachador_interno` (escritor único de `M` = `turno.confirmar`) | NK11.8, I-W8, I-W11 | segundo coordinador; `_coordinador` sin `despachador_interno` | **nuevo** | `test_w12_blanco_un_solo_coordinador_y_seam_internal` | `test_w12_negro_segundo_coordinador_marca`, `test_w12_negro_commit_sin_seam_internal_marca` + S4 | W12 |

## 2. Cambios productivos

| fichero | cambio | por qué no es semántica nueva |
|---|---|---|
| `src/dm_agent/nucleo/bucle.py` | `SesionInteractiva._verificar_cableado_conmutador()` (aserciones) llamada tras `_crear_registro`; comentario NK4.8 | Aserta una propiedad **ya existente**: el bucle ya construía el conmutador y lo pasaba. No cambia el camino; convierte una degradación silenciosa en fallo de arranque. |

No se modificó ningún otro fichero productivo. **No** se creó estado durable, journal,
feature flag, ni campo nuevo (§21).

## 3. Blancos y negros (W12 focal)

```
pytest tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_guards_r1_05.py
→ 79 passed
```

- Blancos sobre el árbol real (W9/W10/W11 + seams legacy): **verde**.
- Negros unitarios por guard: **RED** (tabla §1 y SENSITIVITY §2).
- Mutaciones sobre copia `/tmp` (S1-S6): **RED** con el mensaje del guard correcto.
- Demostración abierto→cerrado en `SENSITIVITY-W12.md` §4.

## 4. Regresión focal (counts reales)

| grupo | comando | resultado |
|---|---|---|
| **W12** | `test_auditoria_rutas_mutacion.py` + `test_auditoria_guards_r1_05.py` | **79 passed** |
| **W11 focal** (precedencia+bootstrap+bootstrap_abort+producto_e2e+crash) | 5 ficheros | **49 passed** (15+8+3+11+12) = esperado |
| W11 crash | `test_arranque_crash.py` | **12 passed** |
| W11 product E2E | `test_arranque_producto_e2e.py` | **11 passed** |
| **W10 focal** | `test_bitacora_proyeccion.py` + `test_bitacora_crash.py` | **49 passed** = esperado |
| **W9 focal** | 6 ficheros | **58 passed** = esperado |
| guards históricos / W8b / R1-04 | capacidad, binding, turno_confirmar, writers_directos, bucle_turno_confirmar, bucle_campana, legacy_campana, resolver, sesion_campana, stale_binding, auditorias | **236 passed** |

## 5. Calidad

```
ruff check src tests scripts        → All checks passed!
ruff format --check src tests scripts → 295 files already formatted
mypy src/dm_agent                   → Success: no issues found in 90 source files
python scripts/check_linea_base.py  → ✓ contrato de regresión válido
python scripts/check_perfil.py      → ✓ configuración válida
pytest -q                           → 3176 passed in 195.71s
```

Baseline W11: **3160 passed**. Total W12: **3176 passed** (+16 = 3 tests R9 + 13 tests
del fichero nuevo). `check_linea_base` **no** pidió rebaseline.

## 6. Audit estático final (dispatch §9/§40)

### 6.1 Direct-write audit (`src/dm_agent`)

| clasificación | módulos | nota |
|---|---|---|
| A. writer legítimo/owner | `estado/io.py`, `estado/gestor.py`, `estado/combate.py`, `estado/eventos.py`, `estado/transicion.py`, `estado/rol_apendice.py`, `memoria/entidades.py`, `memoria/narrativa.py`, `persistencia/sesion.py`, `config/validacion.py` | owners de sus ficheros (R0-03/R1-01); no cambian en W12 |
| B. primitiva durable | `estado/io.py` | `crear/actualizar/eliminar_pending_*`, `fsync_dir` (W2a) |
| C. test/support | (ninguno en `src/`) | el harness vive en `scripts/r1_05/` |
| D. bypass productivo | **ninguno** | `nucleo/` no escribe ficheros |
| E. legacy permitido | `nucleo/agente.py`, ramas no-durables de `nucleo/bucle.py`, `memoria/narrativa.py` | camino previo sin `M` v2 (W9/W11 documentado) |
| F. R1-06 seam | `persistencia/sesion.py` (`Sesion.ultima`), `campaña_activa` legacy | **PRESERVED BY DESIGN** |

`nucleo/bucle.py` y `nucleo/turno_durable.py` sólo contienen `json.dumps` (contenido de
mensajes), no writers de fichero.

### 6.2 Env / feature flags

Único `os.environ` en `src/`: `llm/cliente.py` (`api_key_env`), preexistente. W12 **no**
introduce `getenv`, feature flag ni escape de debug/test que desactive durability,
validation, binding, recovery o guards.

### 6.3 Allowlists

`ALLOWLIST_PRIMITIVOS`, `ALLOWLIST_ESCRITORES`, `AUTORIZADOS_A_ESCRIBIR`,
`PERMITIDOS_GL` **intactas** (sin ampliación). La regla R9 **deriva** las factories por
firma y los adaptadores del árbol: sin entradas fantasma ni globs amplios.

## 7. Fronteras (dispatch §33-§35)

| frontera | estado |
|---|---|
| W9 (planner/effects/replay/commit/appends) | **INTACTA** — ningún fichero W9 modificado |
| W10 (`bitacora_proyeccion.py`) | **INTACTA** — ningún fichero W10 modificado |
| W11 (`arranque.py`, bootstrap, precedencia) | **INTACTA** — ningún fichero W11 modificado; W11 focal 49/49 |
| R1-06 (migración legacy, `M` v1, backups, `Sesion.ultima`) | **PRESERVED BY DESIGN** (seams permitidos, no retirados) |
| W13 (matriz E2E acumulativa) | **0** — no construida |
| W14 (conformance A1-A63) | **0** — no construida |

## 8. Estado git

```
git rev-parse HEAD          → 13a82da09f5db1189174a56b62ba6960c9fe3c65
git diff --name-only        → src/dm_agent/nucleo/bucle.py
                              tests/test_auditoria_rutas_mutacion.py
git status --short          → (untracked) tests/test_auditoria_guards_r1_05.py
                              + untracked ajenos preservados
git diff --cached --stat    → (vacío)
```

**0 staged. Sin commit.** Pendiente de closure review (no lanzado por W12).

## 9. Preparación para la revisión de cierre

| GUARD | WHITE PASS | BLACK RED | OWNER | ESCAPE CLOSED | REGRESSION |
|---|---|---|---|---|---|
| G-W12-1 / R9 | ✅ árbol real | ✅ S1, S2, 3 negros unitarios | W12 | ✅ camino directo | ✅ W12 79 |
| G-W12-2 | ✅ smoke productivo | ✅ S6 (assert NK4.8/NK11.8) | W12 | ✅ registro sin conmutador | ✅ W11 49 |
| G-W12-3 | ✅ `nucleo/` | ✅ S3, 2 negros unitarios | W12 | ✅ efecto fuera del coordinador | ✅ W9 58 |
| G-W12-4 | ✅ registro productivo | ✅ S5, 3 negros unitarios | W12 | ✅ INTERNAL externa / lista negra | ✅ W8b 236 |
| G-W12-5 | ✅ `turno_durable` | ✅ S4, 2 negros unitarios | W12 | ✅ segundo coordinador / seam | ✅ W10 49 |

## 10. Declaración

- Contrato W12 extraído literalmente del kernel/PLAN.
- Todos los guards W12 implementados; todos los blancos GREEN; todos los negros RED.
- Escape hatches W12 CLOSED; ningún guard decorativo (S6 demuestra que la aserción de
  borde es load-bearing y falla en un smoke productivo **sin** el test AST).
- Sin feature-flag bypass; sin direct-writer bypass dentro del alcance W12; allowlists
  estrictas sin ampliar.
- W11/W10/W9 intactas; legacy/R1-06 seams preservados.
- Suite completa green: **3176 passed**. HEAD `13a82da`, 0 staged, sin commit.
- **NO** se lanzó la closure review de GPT-5.6 Sol.

---

## 11. Corrección post-closure review (F-01 / F-02)

> Review Sol: `.scratch/r1-05-impl/w12/VERIFICACION-SOL-W12-GUARDS-CLOSURE.md`
> (0 Critical, 2 Moderate). Adjudicación: `ADJUDICACION-CORRECCION-W12-F01-F02.md`.
> **F-01/F-02 CERRADOS.** Sólo cambian tests/helpers; `src/` no cambia más allá de los
> +35 de `nucleo/bucle.py` ya W12.

### 11.1 Cambios

| fichero | cambio |
|---|---|
| `tests/_auditoria_w12_ast.py` (nuevo) | helpers AST: aliases de import, sumideros físicos, dataflow `Name -> None`, universo de constructores por firma, scan de `CoordinadorUnidad` |
| `tests/test_auditoria_guards_r1_05.py` (ampliado) | G-W12-3 por módulo/función con sumideros crudos y exención legacy símbolo a símbolo; G-W12-5 escanea todo `nucleo/` y resuelve alias; +6 negros, +1 blanco |
| `tests/test_auditoria_rutas_mutacion.py` (R9 reescrito) | universo por firma, alias, `Name=None`, posición, fail-closed; +1 blanco |

`nucleo/bucle.py` **sin cambios nuevos** (`git diff --stat` sigue `+35`).

### 11.2 Guards (post-corrección)

| guard | estado |
|---|---|
| G-W12-1 / R9 | **ROBUSTO** a nuevos adaptadores/factories, alias, `Name=None`, posición |
| G-W12-2 | **INTACTO** (sin cambios; S6 sigue RED) |
| G-W12-3 | **DETECTA** sumideros crudos y helpers |
| G-W12-4 | **INTACTO** (capacidad ≠ nombre) |
| G-W12-5 | **ESCANEA** todo `nucleo/` y detecta coordinadores paralelos/aliasados |

### 11.3 Regresión / focal (counts reales post-corrección)

```
W12 focal (rutas_mutacion + guards_r1_05)              → 87 passed   (baseline 79; +8)
W11 focal (precedencia+bootstrap+abort+producto+crash) → 49 passed
W10 focal (bitacora_proyeccion + bitacora_crash)       → 49 passed
guards históricos (capacidad/binding/turno/writers/...) → 198 passed
pytest -q                                              → 3184 passed (baseline 3176; +8)
```

```
ruff check src tests scripts            → All checks passed!
ruff format --check src tests scripts   → 296 files already formatted
mypy src/dm_agent                       → Success: no issues found in 90 source files
python scripts/check_linea_base.py      → ✓ contrato de regresión válido (0 rebaseline)
python scripts/check_perfil.py          → ✓ configuración válida
```

### 11.4 Fronteras

W9/W10/W11 intactas; R1-06 preserved (0 migración/backup/retirada); 0 W13; 0 W14.
HEAD `13a82da`, 0 staged, sin commit.

---

## 12. Corrección F-03 (package-import / relative-import / fail-closed)

> Micro-closure Sol: `.scratch/r1-05-impl/w12/VERIFICACION-SOL-W12-F01-F02-MICRO-CLOSURE.md`
> (0 Critical, 1 Moderate — F-03). Corrección mínima: **sólo tests/helpers**; `src/` no
> cambia más allá de los +35 ya W12 de `nucleo/bucle.py`.

### 12.1 Cambios

| fichero | cambio |
|---|---|
| `tests/_auditoria_w12_ast.py` | `Aliases` normaliza imports relativos (`_modulo_absoluto`) y expande prefijos de submódulo (`from pkg import sub` → `pkg.sub`); `nombres_universo`, `_prefijo_resoluble` y fail-closed (`_motivo_no_resoluble`, `fallos_coordinador_no_resuelto`). |
| `tests/test_auditoria_rutas_mutacion.py` | +4 negros R9 (package-import, relativo, relativo-símbolo, no resoluble) + 3 blancos. |
| `tests/test_auditoria_guards_r1_05.py` | +3 negros G-W12-5 (package-import, relativo, no resoluble) + 2 blancos; el blanco incorpora `fallos_coordinador_no_resuelto`. |

`nucleo/bucle.py` **sin cambios nuevos** (`git diff --stat src/` sigue `+35`).

### 12.2 Cierre abierto→cerrado

| escape | ANTES | DESPUÉS |
|---|---|---|
| `from pkg import sub; sub.Symbol(...)` sin conmutador (R9) | GREEN (F-03) | **RED** (S14) |
| `from pkg import sub; sub.CoordinadorUnidad(...)` (G-W12-5) | GREEN (F-03) | **RED** (S15) |
| relativos `from . import sub` / `from ..estado import sub` | GREEN (F-03) | **RED** (S16/S17) |
| símbolo relevante con prefijo no resoluble | GREEN (skip silencioso) | **RED fail-closed** (S18/S19) |
| call desconocido **irrelevante** | GREEN | **GREEN** (sin overreach) |

### 12.3 Regresión / focal (counts reales)

```
W12 focal (rutas_mutacion + guards_r1_05)              → 95 passed   (baseline 87; +8)
W11 focal                                              → 49 passed
W10 focal                                              → 49 passed
W9 focal                                               → 58 passed
históricos (writers_directos + W8b + ...)              → 198 passed
pytest -q                                              → 3192 passed (baseline 3184; +8)
```

```
ruff check src tests scripts            → All checks passed!
ruff format --check src tests scripts   → 296 files already formatted
mypy src/dm_agent                       → Success: no issues found in 90 source files
python scripts/check_linea_base.py      → ✓ contrato de regresión válido (0 rebaseline)
python scripts/check_perfil.py          → ✓ configuración válida
```

### 12.4 Fronteras

W9/W10/W11 intactas; R1-06 preserved; 0 W13; 0 W14; 0 cambios de producto. HEAD
`13a82da`, 0 staged, sin commit. Pendiente micro-closure final de Sol.
