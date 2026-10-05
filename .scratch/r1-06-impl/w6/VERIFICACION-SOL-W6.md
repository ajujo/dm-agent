# VERIFICACIÓN SOL — W6 (R1-06)

> **Rol:** Reviewer adversarial **independiente** de W6.
> **Modelo:** GPT-5.6 Sol · thinking high · contexto fresco · sin fallback.
> **Modo:** REVIEW ONLY. 0 ediciones de producto, 0 ediciones de tests, 0 ediciones de
> evidencia, 0 staging, 0 commit. Sonda de sensibilidades sobre copia aislada
> (`/tmp/w6rev`, `tar` del árbol sin `.git`/`__pycache__`/`.scratch`, `PYTHONPATH` a la copia).
> **Base:** `897119c191791570d122d4b61395ea8f81939e76` (`main`, R1-06 W5 CLOSED AND COMMITTED).
> **Autoridad:** PLAN R1-06 congelado §8-W6 (`:619-638`), §7.1/§7.2, §5.3, §5.7; D3 y
> disposición de fallbacks de `ADJUDICACION-R1-06.md`; `LEGACY-MATRIX-R1-06.md`;
> `TEST-GAP-R1-06.md`; `PLAN-FREEZE-R1-06.md`; spec/kernel R1-05 §14.4.

---

## 0 — PREFLIGHT

```
git rev-parse HEAD        -> 897119c191791570d122d4b61395ea8f81939e76   ✅
git branch --show-current -> main                                        ✅
git diff --cached --stat  -> (vacío)                                     ✅ 0 staged
```

Diff tracked (solo W6):

```
 M src/dm_agent/estado/resolucion_campana.py     (-FB-2; vocabulario via)
 M src/dm_agent/nucleo/bucle.py                  (-FB-2 borde; -FB-1 continuar_ultima)
 M tests/test_arranque_reconciliacion_r1_06.py
 M tests/test_bucle_campana.py
 M tests/test_bucle_producto_e2e.py
 M tests/test_campana_resolver.py
 M tests/test_legacy_campana.py
 M tests/test_sesion_campana.py
 M tests/test_transicion_tools.py
 M tests/test_w9_tool_coverage.py
?? tests/test_retiro_fallbacks_r1_06.py           (focal W6, 17 casos)
?? .scratch/r1-06-impl/w6/                        (contrato + evidencia W6)
```

Sin `cli.py`, sin `persistencia/sesion.py`, sin `migracion*.py`, sin `arranque.py`, sin
`seleccion.py`, sin `config/proyecto.json`. **W7 ausente** (`test_e2e_r1_06.py`,
`test_conformance_r1_06.py`, `scripts/r1_06/` no existen ni aparecen en el diff). Storage real:
**49 ficheros**, 4× L3, 0 `meta.json`, 0 `M`, 0 selector; `git status storage/ config/` limpio.

---

## 1 — W6-A1: significado de «degradar `campaña_activa` a input sólo en migración»

### 1.1 Autoridad literal (no inferida de la implementación)

- **PLAN §8-W6** (`:619-638`): «Algoritmo: sustituir el fallback por `M.sesion_id`/selector;
  degradar `campaña_activa` a input sólo en migración».
- **PLAN §7.1** (entry point administrativo): `--campaña <id>` migra **una** campaña «por
  identidad, **sin** depender de `meta.json`, selector current, `Sesion.ultima` ni `mtime`»; sin
  `--campaña`: «enumera las campañas legacy bajo `storage/campañas/` (read-only) y **requiere
  `--campaña` o `--todas` para aplicar**».
- **PLAN §5.3 regla 1** (`:158`): «`--campaña X` **explícito** identifica la campaña objetivo de
  esa operación administrativa». **S5**: «`campaña_activa` legacy **nunca** puede sobreescribir un
  selector S1 válido».
- **PLAN §8-W2 invariantes**: «`campaña_activa` **nunca** autoridad de runtime».
- **ADJUDICACION D3**: «**Puede usarse** como input legacy durante la migración/registro. Tras
  publicar el mecanismo current, deja de ser autoridad runtime». (Permisivo, no obligatorio.)
- **Disposición de fallbacks FB-2**: «**KEEP AS LEGACY INPUT ONLY**; ignorado por current tras
  publicación».
- **§7.2-B**: el startup «**no** usa el entry point administrativo como heurística de selección».

### 1.2 Adjudicación

**W6-A1 = B.**

En la autoridad congelada **no existe ningún caso normativo** en el que `campaña_activa` elija el
target: sin target explícito el migrador **requiere** `--campaña` o `--todas` (§7.1) y la
identidad la fija el explícito (§5.3 regla 1). La opción A («input de targeting cuando no hay
target explícito») contradice literalmente §7.1. `campaña_activa` sólo entra como **dato/evidencia
read-only** del proceso de migración/diagnóstico (D3 «puede usarse como input legacy», disposición
«LEGACY INPUT ONLY»), y `--campaña`/`--todas` son las **únicas** autoridades de targeting
administrativo.

### 1.3 ¿Satisface la implementación B?

- `DiagnosticoStorage.campaña_activa_legacy: str | None` **existe y surfacea** el valor sin
  cambiar `clase` ni target (`src/dm_agent/estado/migracion_deteccion.py:304-327,440`), verificado
  por `test_m4_*` (W1) y por el focal `test_fb2_es_evidencia_de_migracion_no_autoridad`.
- `resolver_campaña` **ya no recibe `proyecto`** y no hay ningún `.get("campaña_activa")` en
  producto; el único caller de producto es `bucle.py:305` y no toca legacy.
- **`--todas`**: **AUTHORIZED**, no inventado por W6. Introducido en W2 (`84e917a`) y amparado por
  §7.1. `enumerar_legacy` (`migracion.py:208`) enumera L3 por directorio, **no** usa
  `campaña_activa`, `mtime` ni selector.

Conclusión: B queda satisfecha. **No procede W6-A1-M1**.

### 1.4 Observación LOW (no bloquea)

El entry point productivo (`_main_migrar_storage`) **nunca** alimenta
`diagnosticar_storage(campaña_activa=...)` con el valor real de `config/proyecto.json`; el campo
`campaña_activa_legacy` queda `None` en producción y sólo lo pueblan tests/sondas. «Input sólo en
migración» está **estructuralmente disponible** (parámetro keyword-only + campo read-only), pero
**no consumido** en el camino productivo. D3 es permisivo («puede usarse») y W1-M4 ya lo cerró
como «el caller lo aporta»; el cableado es de W1/W2, **no** una regresión de W6. Se registra como
**LOW**.

---

## 2 — W6-A2: cobertura no-fallback de continuación/binding tras retirar `Sesion.ultima`

### 2.1 Inventario de tests retirados (neto −18)

El neto −18 es exactamente `test_campana_resolver.py` (−11) + `test_legacy_campana.py` (−7);
`test_sesion_campana.py` y `test_bucle_campana.py` quedan netos 0, `test_arranque_reconciliacion`
neto 0. Ficheros crudos: 37 defs retirados, 19 añadidos.

| fichero | defs retirados | defs añadidos | neto | propiedad retirada | estado |
|---|---|---|---|---|---|
| `test_campana_resolver.py` | 15 | 4 | −11 | FB-2: legacy gana/tolera/precede; valor malformado; path-escape legacy; explícita/persistida inválida→legacy | **obsoleta** (W6 elimina la vía) / cubierta por 4 rewrites + focal |
| `test_legacy_campana.py` | 15 | 8 | −7 | FB-2: aviso de deprecación (4 literales), aviso 1×, stderr, no-mutación, diagnóstico «no registrada» | **obsoleta** (no hay vía que avisar) / cubierta por 8 rewrites + focal |
| `test_sesion_campana.py` | 3 | 3 | 0 | continuar sesión **histórica sin cabecera** vía FB-1 (aviso+continúa, no muta); N1 | **obsoleta**: estado no admisible (v. 2.2) / N1 reforzado |
| `test_bucle_campana.py` | 3 | 3 | 0 | T-CLI-3/4 resueltos por config legacy | **reescritos** a selector moderno, mismas properties |
| `test_arranque_reconciliacion_r1_06.py` | 1 | 1 | 0 | target resuelto por FB-2, W4 no admite | **reescrito** a selector moderno, W4-A1=A intacto |

Las 15 eliminaciones de `test_legacy_campana.py` son **todas** propiedades del aviso de la vía
legacy, que el PLAN elimina normativamente (§8-W6: «`campaña_activa` ignorado»; disposición
FB-2). Las 15 de `test_campana_resolver.py` son propiedades de precedencia/tolerancia FB-2. Ninguna
es «selección explícita», «selector», «binding» ni «errores de invalidación», que sobreviven.

### 2.2 La retirada de FB-1 no pierde cobertura de binding

El retiro de los 3 tests de sesión histórica **no** pierde cobertura viva: la rama
`campaña_de_apertura() is None` (aviso+continúa) es **inalcanzable** post-admisión. Sonda
independiente (`/tmp`, cabecera=`{"tipo":"user",...}` y `M.sesion_id` apuntándole):

```
constructor raised ErrorResolucionCampaña: ... (M v2 no admitido:
campaña de apertura None != M.campaña_id 'campana_a')
```

`validar_sesion_estricto` exige que la sesión autoritativa de un `M` current case la campaña; el
estado «histórico» sólo aparecía porque FB-1 elegía por `mtime` una sesión **no** señalada por
`M.sesion_id`. Al retirar FB-1 esa ruta deja de existir — su eliminación es correcta y la rama de
aviso queda como defensa. Análogamente, `M.sesion_id` nulo se rechaza en admisión (sonda: M con
`sesion_id=None` ⇒ fail-closed en el constructor), por lo que las ramas defensivas de
`continuar_ultima` no son huecos de cobertura. La propiedad viva (fail-closed) la cubren
`test_fb1_sesion_autoritativa_ausente_fail_closed`,
`test_fb1_sesion_autoritativa_de_otra_campana_fail_closed` y el gate W4/W5.

### 2.3 Cobertura de W4-A1 y W5 no regresiona

El test W4 `test_seleccion_moderna_resuelve_target_pero_w4_no_admite` conserva la separación
«target resolution ≠ storage admission» con autoridad moderna (`resueltos == [("a","persistida")]`)
y el fail-closed `MIGRATION_REQUIRED`. W5 permanece intacto (diff sin `migracion.py`/`arranque.py`).

**W6-A2: cobertura no-fallback preservada. 18 retirados justificados; 17 focales cargados.**

---

## 3 — Fallback map (reconstrucción independiente)

| lectura | ocurrencias en producto | clasificación | veredicto |
|---|---|---|---|
| `Sesion.ultima` | sólo definición (`persistencia/sesion.py:456`); 0 callers producto (grep + call-graph) | API de persistencia | **RETIRED como autoridad**; conservada sin caller |
| `campaña_activa` | sólo docstrings; ningún `.get("campaña_activa")`; `migracion_deteccion.campaña_activa_legacy` (parámetro opcional) | evidencia migración read-only | **IGNORED en runtime**; conservada como evidencia |
| `resolver_campaña` | 1 caller producto (`bucle.py:305`) | selection authority | explícita > selector > ninguna |
| `continuar_ultima` | 1 caller producto (`cli.py:166`) | session authority | `M.sesion_id` siempre |
| `mtime`/`max`/`sorted sessions` como autoridad | ninguna en selección/continuación | — | **ABSENT** |
| `--campaña`/`--todas` (migración) | `cli.py` W2 | admin targeting | **AUTHORIZED** |

---

## 4 — Runtime: precedencia, negros y sensibilidades

### 4.1 Precedencia runtime (post-W6)

`--campaña` > selector persistido > **ERROR**. Verificado por focal:
`test_fb2_explicita_gana_a_todo`, `test_fb2_selector_gana_a_campana_activa`,
`test_fb2_sin_fuentes_es_error`. Explicita inválida y selector inválido **no** caen a legacy
(`test_fb2_explicita_invalida_no_cae_a_campana_activa`,
`test_fb2_selector_invalido_no_cae_a_campana_activa`, esta última exige la **concreta**
`ErrorSeleccionInvalida` — corrección del parent confirmada). Mensaje de error orienta a
`--campaña`/`seleccion_campana.json`, no a editar `proyecto.json`
(`test_error_no_sugiere_editar_proyecto`).

### 4.2 FB-2 negro con A **current**

`test_fb2_campana_activa_no_decide_el_arranque` monta `A` current (admissible) y demuestra que el
fallo es por retirada de la autoridad, no por gate W4. `test_fb2_runtime_readonly_y_config_byte_estable`
verifica 0 escrituras + config byte-estable. **PASS.**

### 4.3 Sensibilidades (reproducidas independientemente en `/tmp/w6rev`)

| id | mutación | resultado real | esperado |
|---|---|---|---|
| **S-FB2** | reintroducir `campaña_activa` como 3ª fuente en el borde | **2 RED** (`test_fb2_campana_activa_no_decide_el_arranque`, `test_fb2_runtime_readonly_y_config_byte_estable`) | RED ✅ |
| **S-FB1** | reintroducir `Sesion.ultima` en `continuar_ultima` | **2 RED** (`test_fb1_continuar_usa_m_sesion_id_no_mtime`, `test_guard_bucle_no_usa_sesion_ultima`) | RED ✅ |
| **S-MIG-REACH** | hacer `migrar_campaña_legacy` dependiente del resolver runtime | **RED** (`test_migracion_explicita_alcanza_l3_no_registrada`; knock-on del admin-precedence) | RED ✅ |
| **S-MIG-PREC** | `campaña_activa` A sobreescribe target admin B | **1 RED** (`test_legacy_input_no_sobreescribe_target_admin_explicito`) | RED ✅ |

Copia restaurada; el repo real no se tocó.

### 4.4 Probe real (read-only)

`resolver_campaña(GestorEstado("storage"), "storage", campaña_explicita=None)` ⇒
`ResultadoResolucion(campaña_id=None, via='ninguna')`; `campaña_activa="campana_demo"` **ignorada**;
`enumerar_legacy` ⇒ 4 L3 alcanzables por admin. `git status storage/ config/` limpio.

### 4.5 Migración

Precedencia admin: `--campaña`/`--todas` (identidad explícita) > `campaña_activa` (evidencia,
sin autoridad). `--todas` **authorized** (W2/§7.1), sólo enumera L3 y no filtra por
`campaña_activa`; con `--todas` no publica selector S0 (`permitir_selector_s0=not multi`).
Admin no pasa por el resolver runtime.

---

## 5 — Continuación / binding

| caso | autoridad | resultado | test |
|---|---|---|---|
| current, `M.sesion_id=S_A`, cabecera=A | `M.sesion_id` | success | `test_continuar_con_autoridad_moderna` |
| `--continuar` elige la sesión de M aunque otra tenga `mtime` mayor | `M.sesion_id` | success (no mtime) | `test_fb1_continuar_usa_m_sesion_id_no_mtime` |
| `M.sesion_id` dangling | fail-closed | error, sin buscar otra | `test_fb1_sesion_autoritativa_ausente_fail_closed` |
| `M.sesion_id` de otra campaña (binding) | fail-closed | error | `test_fb1_sesion_autoritativa_de_otra_campana_fail_closed` |
| sesión sin registro de apertura | fail-closed (admisión) | error | `test_t_cli_10_sesion_sin_registro_de_apertura_no_es_continuable` |
| sesión de otra campaña no muta `.jsonl` | fail-closed | bytes idénticos | `test_fb1_continuar_sin_resultado_no_muta` |
| `--nueva` | selector/explícita | success sin `Sesion.ultima` | `test_nueva_sesion_con_autoridad_moderna` |

Sin heurística de `mtime`/`max`/`sorted sessions` como autoridad en selección/continuación.

---

## 6 — Guards, escrituras, scope

### 6.1 Guard AST (`test_guard_bucle_no_usa_sesion_ultima`)

Detecta `Attribute(attr="ultima")` en `nucleo/bucle.py`: cubre **llamada directa** y **alias de
atributo** (`S.ultima`). **No** cubre `getattr(Sesion, "ultima")(...)` ni la indirección vía helper
en otro módulo. Es un **tripwire de regresión nominal**, no un control de seguridad: la retirada
sustantiva de FB-1 se verifica por S-FB1 (RED) y por el call-graph (0 callers). **LOW.**

### 6.2 Escrituras

- 0 writers nuevos; `PRIMITIVOS_ATOMICOS`/G-L intactos.
- Runtime no-selección: 0 escrituras de selector/meta/M/journal/sesión/eventos
  (`test_fb2_runtime_readonly_y_config_byte_estable`, firma byte a byte).
- `config/proyecto.json` byte-estable; `campaña_activa` **no** se borra (retirement semántico, no
  cleanup destructivo).

### 6.3 W4-A1 / W5 / F4 / L3

`MIGRATION_REQUIRED` sigue bloqueante; admisión read-only; W5 intacto; **F4 LOW TRACKED**
(`VERIFICACION-SOL-W5-CLOSURE.md` §4.5); PLAN RISK L3 (4 L3 sin `M`, no jugables hasta migración)
**TRACKED**; W6 no inventa los 13 campos de `M`. Pristine L3 sin fabricación.

---

## 7 — Recuentos reales

| gate | real | esperado |
|---|---|---|
| W0 `test_backup_r1_06.py` | 23 | 23 |
| W1 `test_migracion_deteccion_r1_06.py` | 38 | 38 |
| W2 `test_migracion_r1_06.py` | 39 | 39 |
| W3 `test_migracion_transforms_r1_06.py` | 44 | 44 |
| W4 `test_arranque_reconciliacion_r1_06.py` | 21 | 21 |
| W5 `test_migracion_interrumpida_r1_06.py` | 71 | 71 |
| W6 `test_retiro_fallbacks_r1_06.py` | **17** | 17 |
| precedencia `test_arranque_precedencia.py` | 15 | 15 |
| R1-05 crash (`commit_crash` 11 + `e2e_crash_matrix` 22) | 33 | 33 |
| R1-05 conformance | 128 | 128 |
| guards (`auditoria_rutas_mutacion` 70 + `auditoria_guards_r1_05` 25) | 95 | 95 |
| FULL `pytest -q` | **3585 passed** | 3585 |

`test_campana_resolver` 24, `test_legacy_campana` 8, `test_sesion_campana` 41,
`test_bucle_campana` 17. El −1 sobre 3586 es la retirada neta de tests FB-2/legacy, justificada
por §2; no es finding por sí solo.

---

## 8 — Quality gates

```
ruff check src tests scripts          -> All checks passed!
ruff format --check src tests scripts -> 316 files already formatted
mypy src/dm_agent                     -> Success (97 files)
check_perfil                          -> ✓
check_linea_base                      -> ✓
staged                                -> 0
```

---

## 9 — Finding candidates evaluados (ninguno C/M)

| # | candidato | severidad | dictamen |
|---|---|---|---|
| 1 | Guard AST evadible por `getattr`/indirección | **LOW** | tripwire nominal; retirada sustantiva verificada por S-FB1 + call-graph |
| 2 | `campaña_activa` migration-input no cableado en producción | **LOW** | capacidad disponible (keyword-only + campo read-only); D3 permisivo; owner W1/W2, no W6 |
| 3 | Docstrings/tests en `test_cli_campana.py` citan la vía legacy retirada (p. ej. `test_la_via_legacy_no_persiste_el_artefacto` ahora asserta error temprano) | **LOW** | pasan y la propiedad W4-A1 está cubierta por el test W4 reescrito; sólo naming/docs |
| 4 | Ramas defensivas inalcanzables en `continuar_ultima` (`m is None`, `sesion_id None`, binding) | **LOW** | defensa en profundidad; admisión las precede; no es defecto |

Sin **Critical** ni **Moderate**. `pytest.raises(Exception, ...)` en `tests/test_campaña_transicion.py:473`
es preexistente y **fuera** del diff W6.

---

## 10 — CLOSURE TABLE

```
W6-A1:                      B
MIGRATION INPUT SEMANTICS:  evidencia/dato read-only en diagnóstico W1;
                            NUNCA authority de target (target = --campaña/--todas)
--todas:                    AUTHORIZED (PLAN §7.1; introducido en W2 84e917a)
FB-2:                       RETIRED (runtime)
campaña_activa runtime:     IGNORED (0 lecturas producto)
campaña_activa migration:   DiagnosticStorage.campaña_activa_legacy read-only (no elige target)
RUNTIME PRECEDENCE:         --campaña > selector persistido > ERROR
NO MODERN SELECTION:        ERROR
EXPLICIT INVALID:           NO FALLBACK
SELECTOR INVALID:           NO FALLBACK (ErrorSeleccionInvalida)
ADMIN L3 REACHABILITY:      PRESERVED
FB-1:                       RETIRED (authority)
Sesion.ultima:              NON-AUTHORITATIVE (0 callers producto; API conservada)
CONTINUE AUTHORITY:         M.sesion_id (R1-05 §14.4)
M.sesion_id:                AUTHORIZED
WRONG-CAMPAIGN SESSION:     BLOCKED (fail-closed)
NO SESION_ID / DANGLING:    BLOCKED (admisión; sin fallback)
MTIME AUTHORITY:            ABSENT
18 REMOVED TESTS:           JUSTIFIED
17 W6 TESTS:                LOAD-BEARING
TEST WEAKENING:             NONE
PARENT TEST FIX:            CONFIRMED (ErrorSeleccionInvalida)
S-FB2:                      RED
S-FB1:                      RED
S-MIG-REACH:                RED
S-MIG-PREC:                 RED
W4-A1:                      A PRESERVED
W5:                         INTACT
F4:                         LOW TRACKED
PRISTINE L3:                NO FABRICATION
PLAN RISK L3:               TRACKED
REAL STORAGE:               UNTOUCHED (49 files; 4 L3; 0 meta/M/selector)
W7:                         ABSENT
W0:                         23
W1:                         38
W2:                         39
W3:                         44
W4:                         21
W5:                         71
W6:                         17
FULL:                       3585 passed
QUALITY:                    GREEN
STAGED:                     0
```

---

## 11 — VEREDICTO

# R1-06 W6 SOL REVIEW — APROBADA

**0 Critical · 0 Moderate · 4 LOW (no bloqueantes).**

```
W6-A1:                 B
campaña_activa runtime: IGNORED
campaña_activa migration: evidencia read-only (DiagnosticoStorage.campaña_activa_legacy)
--todas:               AUTHORIZED
FB-2:                  RETIRED
FB-1:                  RETIRED
RUNTIME PRECEDENCE:    --campaña > selector > ERROR
MIGRATION PRECEDENCE:  --campaña/--todas  >  campaña_activa (sólo evidencia)
ADMIN L3 REACHABILITY: PRESERVED
CONTINUE AUTHORITY:    M.sesion_id
Sesion.ultima:         NON-AUTHORITATIVE
WRONG CAMPAIGN SESSION: BLOCKED
18 REMOVED TESTS:      JUSTIFIED
W6 FOCAL:              LOAD-BEARING
W4-A1:                 A PRESERVED
W5:                    INTACT
W5 F4:                 LOW TRACKED
PRISTINE L3:           NO FABRICATION
PLAN RISK L3:          TRACKED
REAL STORAGE:          UNTOUCHED
R1-05:                 FROZEN
W7:                    NOT IMPLEMENTED
W0: 23 · W1: 38 · W2: 39 · W3: 44 · W4: 21 · W5: 71 · W6: 17
FULL:                  3585 passed
QUALITY:               GREEN
READY TO COMMIT W6.

NO product edits.
```

**LOW registrados para seguimiento (no bloquean el commit):**
1. `test_guard_bucle_no_usa_sesion_ultima` es un tripwire nominal (evadible por `getattr` /
   indirección); la retirada sustantiva está verificada por S-FB1 + call-graph.
2. El input migratorio `campaña_activa_legacy` no está cableado desde `config/proyecto.json` en
   el entry point productivo (owner W1/W2; D3 permisivo).
3. Docstrings de `test_cli_campana.py` aún citan la vía legacy retirada (naming/docs; cobertura
   W4-A1 intacta en el test W4 reescrito).
4. Ramas defensivas inalcanzables en `continuar_ultima` (defensa en profundidad).
