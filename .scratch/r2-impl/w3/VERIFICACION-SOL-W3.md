# VERIFICACION-SOL-W3 — R2-W3 adversarial review

> **REVIEW ONLY. NO corrections made.** No product/test/fixture edits. No staging. No commit.
> Created only this document.
>
> Rol: REVIEWER ADVERSARIAL (Sol, contexto fresco).
> Worktree: `~/Lab/Workspace/dm-agent-r2-w3` · branch `r2-w3` · base
> `c6ac7256d35b7148ff49f128ce0331489703cd1e`.

---

## 0 — IMPORT PROVENANCE

`PYTHONPATH=src python -c "import dm_agent; print(dm_agent.__file__)"` →

```
/home/ajujo/Lab/Workspace/dm-agent-r2-w3/src/dm_agent/__init__.py
```

Import proviene del worktree, no del editable install ambiental. `python` =
`~/miniconda3/envs/rpg/bin/python` (3.11.14). **OK.**

---

## 1 — PREFLIGHT

| comprobación | resultado |
|---|---|
| `git rev-parse HEAD` | `c6ac7256d35b7148ff49f128ce0331489703cd1e` == base | **PASS** |
| `git branch --show-current` | `r2-w3` | **PASS** |
| `git diff --cached --stat` | vacío (0 staged) | **PASS** |
| `git diff <base> --stat` (tracked) | vacío (0 tracked modificados) | **PASS** |
| `git diff <base> -- src/` | vacío → **0 product src edits** | **PASS** |
| untracked | `tests/_guion_compat_w3.py`, `tests/fixtures/`, `tests/test_fixture_8_escenas.py`, `tests/test_propiedad_equivalencia_r2.py`, `.scratch/r2-impl/w3/` |

`PRODUCT SRC EDITS: 0`. `escena.py`, `ESCENAS` y `ALIAS_DESTINO` intactos (git diff vacío).

---

## 2 — W3 PRODUCT OWNERSHIP

Frozen plan (`doc/plans/2026-10-06-r2-script-escena-verdad.md` W3, líneas ~880–930):

- **W3 Product files:** solo fixtures A/A-oracle/B y `tests/test_fixture_8_escenas.py`,
  `tests/test_propiedad_equivalencia_r2.py`. **Sin ficheros `src/`.**
- **W5 Product files:** `src/dm_agent/herramientas/escena.py` con `resolver_destino` (§4.7.2)
  y `proyectar_escena_compatibilidad` (§4.7.1) y cutover.

Conclusión: `proyectar_escena_compatibilidad` / `resolver_destino` en **test-side**
(`tests/_guion_compat_w3.py`) es la decisión correcta para W3; W5 posee las versiones de
producto. **W3 OWNERSHIP: SOUND.**

---

## 3 — NO SELF-FULFILLING ORACLE

El oráculo `guion_8_escenas_oracle.json` **no** es la única autoridad: las suites W3 comparan
contra el **oráculo vivo** `ESCENAS` + `normalizar_destino` + `_seleccionar_opciones_escena`
importados de `src/dm_agent/herramientas/escena.py`.

Comparación independiente (script contra el código real, no contra la fixture):

```
ESCENAS ids:      [sotano, pasillo_humedo, tunel_estrecho, escalera_mohosa,
                   cruce_iluminado, camara_sellada, pozo_seco, biblioteca_derruida]
fixture A ids:    idem (orden exacto)
oracle ids:       idem (orden exacto)
field-by-field fixture A vs ESCENAS / oracle vs ESCENAS: mismatches = []
```

`tests/test_equivalencia_8_escenas` y `test_proyeccion_compatibilidad_equivalente` evalúan
`old` desde `ESCENAS` vivo y `new` desde fixture A + helper; el oráculo A-oracle es sólo un
segundo punto de contraste (y coincide byte a byte con el oráculo vivo). **No self-fulfilling.**

---

## 4 — EIGHT SCENE ID SET

`set(fixture A) == set(ESCENAS)` → **True**. Orden de inserción idéntico.
**SCENE SET: 8 EXACT** (8/8, sin extras, sin faltantes).

---

## 5 — FIELD-BY-FIELD ORACLE (no sampling)

Comparación programática para las 8 escenas (`titulo/nombre`, `descripcion`,
`opciones_sugeridas/opciones`, `riesgos`, `condiciones_de_acceso`, `efectos_de_entrada`):

```
mismatches: []
```

`test_fixture_8_escenas_exactas` (vs A-oracle) y `test_equivalencia_8_escenas` (vs `ESCENAS`
vivo) cubren los 8. **EXACT.**

---

## 6 — PROSE EXACTNESS

Títulos, descripciones, opciones y riesgos comparados por **igualdad de string**, orden y
cardinalidad (`==` sobre `list[str]`), no similitud. `mismatches = []`.
**TEXT/OPTIONS/RISKS: EXACT.**

---

## 7 — RISKS

`ESCENAS[*]["riesgos"]` es `list[str]`; cardinalidad real por escena 1–2; fixture A copia
lista exacta. `test_equivalencia_8_escenas` usa `escena.riesgos == viejo["riesgos"]`.
Sensibilidad reproducida: mutar un string de riesgo rompe la equivalencia (**RED**).
**EXACT** (orden, texto, cardinalidad).

---

## 8 — OPTIONS

`opciones_sugeridas` == `ESCENAS["opciones"]` exacto (4 c/u). **No** se deriva topología de
las opciones narrativas: los `accesos` de la fixture son independientes de las opciones
(`test_no_hechos_nuevos` limita accesos a `camara_sellada`/`biblioteca_derruida`).
**EXACT.**

---

## 9 — EFFECTS

Universo medido de claves: `{cambia_hp, requiere_llave, pierde_tiempo, revela_peligro}` (4
exactas). Conteo real: **3 no vacíos** (`camara_sellada`, `pozo_seco`, `biblioteca_derruida`),
**5 `{}`**. Semántica `EfectosEntrada.a_dict()`:

```
EfectosEntrada().a_dict()                         == {}
EfectosEntrada(cambia_hp=False).a_dict()          == {"cambia_hp": False}
EfectosEntrada(cambia_hp=None).a_dict()           == {}
model_dump() mantiene las 4 claves (None) → a_dict() filtra None
```

**None ⇒ clave ausente; False ⇒ clave presente `False`.** Sensibilidad reproducida
(vaciar efectos de cámara y forzar `a_dict()` sin filtrar → **RED**). **EFFECTS: EXACT.**

---

## 10 — CONDITIONS

Oráculo legacy real:

```
camara_sellada:    [{"tipo":"objeto","objeto":"llave","descripcion":"La puerta de hierro exige una llave."}]
biblioteca_derruida:[{"tipo":"condicion","condicion":"atado","descripcion":"No se puede entrar estando atado."}]
resto:             []
```

`_proyectar_condiciones_legacy` reconstruye exactamente esos dicts desde
`Acceso.cerradura.requisito` (recortando `obj:`). Verificado por igualdad para las 8 escenas.
**CONDITIONS: EXACT** (2 condiciones).

---

## 11 — DECLARED `obj:llave`

- La condición legacy `objeto: "llave"` exige el objeto. La fixture declara
  `camara_sellada.objetos = [{"id":"obj:llave","nombre":"llave"}]` como **soporte
  estructural** para que la referencia del `Requisito` no quede colgante. El plan §6.2 lo
  autoriza explícitamente («se declara como el objeto que la condición existente ya exige,
  sin inventar dónde se obtiene»).
- **No altera ninguna propiedad legacy preservada**: `proyectar_escena_compatibilidad` no
  emite `objetos`; los tests de equivalencia no lo tocan.
- **Observación LOW**: el render W2 de jugador (`render_escena_jugador_md`) **sí** lista
  `- llave (tipo: objeto)` y `- Puerta de hierro (tipo: puerta)`, ambos `Visibilidad.JUGADOR`.
  El test `test_fixture_render_jugador_sin_leaks` sólo comprueba ausencia de refs internas
  (`obj:`/`acc:`/backticks), no de los nombres normalizados. No viola una propiedad legacy
  (el render de jugador es nuevo en W2) ni filtra DM/OCULTO, pero conviene saberlo.

No finding bloqueante.

---

## 12 — LIGHTING

8/8 escenas con `iluminacion is None`. Inspección del oráculo legacy (`ESCENAS`): **ninguna**
escena declara clave de iluminación. La prosa es de ambiente («oscuro», «luz amarillenta»,
«aire quieto»); el plan §4.7.4 prohíbe inferir nivel. `test_fixture_iluminacion_no_fabricada`
asegura `None` en las 8; sensibilidad reproducida (fabricar `"oscuridad"` → detectable).
**LIGHTING: SOUND.**

---

## 13 — GLOBAL ALIASES

`len(ALIAS_DESTINO) = 44`. Fixture A y A-oracle contienen **exactamente** el mismo mapping
(`guion.aliases_destino == ALIAS_DESTINO` → True; ambos 44). Cada alias resuelve por
`normalizar_destino` y por `resolver_destino` al mismo target. Sin claves extra/faltantes.
`test_aliases_globales_exactos` itera todos. **ALIASES: EXACT.**

---

## 14 — ALIAS RESOLUTION (independiente)

Ejecutado con fixture A + una escena sintética con `Acceso.alias=["atajo local"]`:

| caso | resultado | esperado |
|---|---|---|
| ID exacto (`sotano`) | `sotano` | exacto gana | ✓ |
| exacto vs global (alias `puerta`) | `pasillo_humedo` | global | ✓ |
| global vs local (escena actual = sotano) | `pasillo_humedo` | global precede | ✓ |
| local con escena actual | `pasillo_humedo` | local resuelve | ✓ |
| local sin escena actual | `None` | fail closed | ✓ |
| desconocido | `None` | fail closed | ✓ |
| global sin escena actual (`puerta`, `escena_actual_id=""`) | `pasillo_humedo` | context-free | ✓ |
| exacto sin escena actual | id | funciona | ✓ |

La precedencia §4.7.2 se cumple. **LOW**: no hay test W3 que ejercite `Acceso.alias`
(fixture A/B no declaran aliases locales por no inventar hechos); la lógica existe en el
helper y fue verificada aquí, y su cobertura de producto corresponde a W5
(`test_escena_estructurada.py`). Sin gap semántico.

---

## 15 — P-18

`test_p18_unknown_destino_cambio_por_autoridad` (docstring literal «CHANGED BY AUTHORITY»):

```
old: normalizar_destino("habitacion_inexistente") == "habitacion_inexistente"  (passthrough)
     el tool fabricaría escena genérica → ok=True
new: resolver_destino(guion, "habitacion_inexistente") is None                  (fail closed)
```

`test_propiedad_sin_perdida` parsea el mapa y exige que la **única** fila con `same force = NO`
sea `P-18`. Es **cambio por autoridad** (DoD R2), **no** preservado, **no** retirado.
**P-18: AUTHORITY CHANGE.**

---

## 16 — SEARCH FOR SECOND DRIFT

Comparado legacy vs nuevo en: normalización, warnings, orden de opciones, claves de efectos,
condiciones, aliases, vacíos, presencia de campos, `estado`, `ganchos`, resolución de destino.
Resultado: **0 drift adicional**; `P-18` es el único cambio. Notas:

- `normalizar_destino` (strip/lower) y `resolver_destino` (strip/lower) coinciden en pasos
  (1)+(2); la única divergencia es desconocido → `None` (= P-18).
- `condiciones_de_acceso`, `riesgos`, `efectos_de_entrada`, `opciones`, `estado="activa"`
  iguales.
- `ganchos = opciones[:3]` idéntico tras la rotación.

**OTHER SEMANTIC DRIFT: 0.**

---

## 17 — COMPATIBILITY PROJECTION

`tests/_guion_compat_w3.py::proyectar_escena_compatibilidad` emite exactamente las 8 claves
del contrato W5 §4.7.1:

```
{id, nombre, descripcion, estado="activa", opciones, riesgos,
 condiciones_de_acceso, efectos_de_entrada}
```

Sin `ContextoDM`/`ContextoJugador`, sin `npcs`/`secretos`/`tesoros`/`encuentro`/`visibilidad`.
Igualdad estricta vs `_legacy_datos_escena` para las 8 escenas × múltiples `personaje_id`
(incluyendo vacío y con mayúsculas/acentos). **COMPAT PROJECTION: EXACT.**

---

## 18 — TEST-SIDE HELPER INDEPENDENCE

El helper importa sólo `hashlib`, `pathlib`, `typing` y `dm_agent.esquemas.guion` (W0); **no**
importa ni llama a `dm_agent.herramientas.escena` en su lógica de proyección/resolución (la
suite importa `ESCENAS` por separado como oráculo `old`). No es consumido por `src/`
(`grep -rn guion_8_escenas src/` → 0). No es verdad de producto ni llama a una implementación
futura bajo prueba. **Bride test-only válido.**

---

## 19 — MD5 (multi-muestra)

Reimplementación independiente de la fórmula legacy y comparación:

```
semilla = f"{personaje_id}:{escena_id}"; .encode() (UTF-8 por defecto)
idx = int(md5(hexdigest),16) % len(opciones)
rotación = opciones[idx:] + opciones[:idx]   # izquierda
[] si lista vacía
```

Verificado para las 8 escenas × `{"", "pj:tyr", "pj:x", "ñ", "PJ:UPPER"}` = idéntico.
Dirección de rotación confirmada (`rot(["a".."e"],...) == ["e","a","b","c","d"]` con idx=4).
Sensibilidad reproducida (invertir dirección/índice → diferencias). **MD5: EXACT.**

---

## 20 — `estado`

`_calcular_transicionar` legacy fija `datos["escena"]["estado"] = "activa"`; la proyección
emite `"activa"` y la comparación full-dict lo asevera. **Exacto.**

---

## 21 — GANCHOS

`test_ganchos_son_opciones_cabeza` compara `proyección["opciones"][:3]` contra
`_seleccionar_opciones_escena(ESCENAS[sid], pj)[:3]` para las 8 × personajes. La cabeza se
toma **después** de la rotación (la proyección ya devuelve la lista rotada). Correcto.

---

## 22–23 — PROPERTY ACCOUNTING (P-01…P-45)

Mapa autoritativo `.scratch/r2-plan/PROPERTY-EQUIVALENCE-MAP-R2.md` (tracked): 45 filas
contiguas P-01…P-45, **una sola** con `same force = NO` (`P-18`). Filas con evidencia
old/new:

- **A world/script (P-01…P-08, P-24…P-29)**: representadas por campos explícitos
  (`riesgos`, `opciones_sugeridas`, `EfectosEntrada`, `Cerradura.requisito`) y aseveradas
  contra `ESCENAS` en `test_equivalencia_8_escenas` / `test_condiciones_y_efectos_exactos`.
- **B derived (P-06, P-07, P-10, P-13, P-27, P-29)**: `proyectar_escena_compatibilidad`.
- **C synthetic runtime (P-11, P-14…P-16, P-21…P-23, P-30…P-37, P-40…P-45)**: KEEP, tool
  legacy intacta; cobertura en f5101/f5102/durable (sin cambios en W3).
- **D resolution (P-09, P-18, P-19, P-20)**: `resolver_destino` / `aliases_destino`.

`P_before = 45`, `P_after = 45`, `PRESERVED = 44`, `CHANGED_BY_AUTHORITY = 1` (P-18),
`RETIRED = 0`, `UNEXPLAINED_LOSS = 0`. `test_propiedad_sin_perdida` asierta
`45 == 45 == 44+1`, `RETIRED == 0` y `filas_no == ["P-18"]`. **No prueba count-only:** el
mapeo semántico old→new está en el mapa y contrastado con `ESCENAS` vivo.

---

## 24 — TEST DEF MAP (112)

Conteo independiente:

```
f5101 = 68 defs · f5102 = 38 defs · durable = 6 defs → 112
pytest --collect-only (3 suites) → 112 tests
TEST-RETIREMENT-MAP parseado: KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0 → 112
```

Ningún def fue retirado en W3: `git diff <base> -- tests/` **vacío** (los 3 ficheros intactos);
las migraciones/reemplazos son de W5. **Sin retirada silenciosa.**

---

## 25 — DIRECT ESCENAS

Las 3 suites de runtime siguen **sin modificar** (`git diff <base> -- tests/` vacío). W3 no
tocó la dependencia de `ESCENAS`; el cutover es de W5. **PASS.**

---

## 26–27 — FIXTURE LOAD + RENDER

- `validar_guion(cargar_fixture()) == []` (sin bypass; `test_fixture_no_bypass` verifica que
  ningún test W3 usa `model_construct`).
- `render_guion_md(guion)` green; `render_escena_jugador_md(escena)` green (test DoD).
- AS-8 W2: `test_render_guion.py` → 24 passed (render de jugador excluye DM/OCULTO; sin
  fuga de refs internas en fixture A).

---

## 28–29 — CAPABILITY FIXTURES (A vs B)

`guion_capacidades/{ventanas,ocultos,dm_only,tesoros,topologias}.json`: 5 guiones válidos
(`validar_guion == []`), ids de escena **disjuntos** de fixture A (`not (ids & ids_a)`).
Roles separados:

| | fixture A | fixtures B |
|---|---|---|
| uso | equivalencia legacy de las 8 escenas | cobertura de capacidades R2 |
| contenido | sin ventanas/OCULTO/DM-only/tesoros/topología nueva | ventana, OCULTO, DM-only, tesoro, topología |
| contabilidad P | sí | **no** (no participa en P-01…P-45) |

Ninguna B enmascara información faltante de A (A se valida y compara contra `ESCENAS`
independientemente). **CAPABILITY FIXTURES: SEPARATE.**

---

## 30–32 — RUNTIME / W4 / R3

- **No runtime cutover:** `git diff <base> -- src/` vacío; `ESCENAS`/`ALIAS_DESTINO` intactos;
  `escena.transicionar` sigue legacy-backed; `grep -rn "guion_8_escenas\|guion_capacidades\|_guion_compat_w3" src/` → 0.
- **No W4:** `src/dm_agent/nucleo/disclosure.py` y `src/dm_agent/memoria/contexto_guion.py`
  no existen; sin `ContextoDM`/`ContextoJugador`/`revelar_requisito` en W3.
- **No R3 coupling:** 0 referencias R3 en ficheros W3. **LEGACY RUNTIME: UNCHANGED.**

---

## 33 — SENSITIVITY (reproducida)

Mutaciones independientes aplicadas en memoria (sin editar ficheros) y comprobadas contra la
misma comparación de equivalencia:

| # | mutante | detectado |
|---|---|---|
| S1 | string de `riesgos` cambiado | **RED** |
| S2 | `opciones_sugeridas` invertidas | **RED** |
| S3 | efectos de `camara_sellada` vaciados | **RED** |
| S4 | `a_dict()` conserva `None` (clave presente) | **RED** |
| S5 | target de alias global cambiado | **RED** (≠ `ALIAS_DESTINO`) |
| S6 | dirección de rotación MD5 alterada | **difiere** |
| S8 | `iluminacion` fabricada | **detectado** |

P-18 verificado por separado (S7 funcional). Cada mutante ataca una propiedad preservada real.

---

## 34–35 — REGRESSIONS + FULL

| gate | comando | resultado |
|---|---|---|
| W0 | `pytest tests/test_guion_esquema.py -q` | **34 passed** |
| W1 | `pytest tests/test_guion_loader.py tests/test_guion_validadores.py -q` | **30 passed** |
| W2 | `pytest tests/test_render_guion.py -q` | **24 passed** |
| W3 focal | `pytest tests/test_fixture_8_escenas.py tests/test_propiedad_equivalencia_r2.py -q` | **27 passed** |
| R3 smoke | `pytest tests/test_catalogo_{licencia,esquema,loader,contenido}.py -q` | **56 passed** |
| auditoría rutas | `pytest tests/test_auditoria_rutas_mutacion.py -q` | **70 passed** |
| **FULL** | `PYTHONPATH=src pytest -q` | **3803 passed** (301.51 s) |

Delta consistente: 3803 − 27 = 3776 (baseline integrada).

---

## 36 — QUALITY

| gate | resultado |
|---|---|
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 337 files already formatted |
| `mypy src/dm_agent` | Success: no issues in 104 source files |
| `check_perfil` | ✓ configuración válida |
| `check_linea_base` | ✓ contrato de regresión válido |

**QUALITY: GREEN.** `STAGED: 0`.

---

## HALLAZGOS

- **Critical: 0. Moderate: 0.**
- **L-01 (LOW, no bloqueante) — `obj:llave` visible en render de jugador.**
  `render_escena_jugador_md` lista `- llave (tipo: objeto)` y `- Puerta de hierro (tipo: puerta)`.
  Es consistente con `Visibilidad.JUGADOR` y con la prosa/condición legacy (hecho explícito, no
  inventado), y **no** afecta a ninguna propiedad preservada del mapa (proyección/equivalencia
  no emiten `objetos`). El test AS-8 sólo comprueba refs internas (`obj:`/`acc:`), no nombres
  normalizados. Recomendación (W4/W5): decidir si la proyección de jugador debe exponer objetos,
  no un defecto de W3.
- **L-02 (LOW, no bloqueante) — alias local sin test W3.** `Acceso.alias` está implementado en
  el helper y verificado aquí, pero ningún test W3 lo ejercita (A/B no inventan aliases
  locales). La cobertura de producto corresponde a W5. Sin gap semántico.
- **L-03 (LOW, informativo) — firma del helper.** `resolver_destino(..., escena_actual_id="")`
  admite posición, mientras §4.7.2 lo declara keyword-only (`*, escena_actual_id=""`). No
  semántico.

---

## CLOSURE TABLE

| campo | valor |
|---|---|
| IMPORT SOURCE | `/home/ajujo/Lab/Workspace/dm-agent-r2-w3/src/dm_agent/__init__.py` |
| BASE | **PASS** |
| W3 OWNERSHIP | **SOUND** |
| PRODUCT SRC EDITS | **0** |
| FIXTURE A | **SOUND** |
| SCENE SET | **8 EXACT** |
| TEXT/OPTIONS/RISKS | **EXACT** |
| EFFECTS | **EXACT** (3 no vacíos / 5 `{}`) |
| CONDITIONS | **EXACT** (2) |
| LIGHTING | **SOUND** (`None` ×8, sin fabricar) |
| ALIASES | **EXACT** (44) |
| COMPAT PROJECTION | **EXACT** |
| MD5 | **EXACT** |
| P-18 | **AUTHORITY CHANGE** |
| OTHER SEMANTIC DRIFT | **0** |
| P BEFORE | **45** |
| P AFTER | **45** |
| PRESERVED | **44** |
| CHANGED BY AUTHORITY | **1** |
| RETIRED | **0** |
| UNEXPLAINED LOSS | **0** |
| TEST MAP | **112** |
| KEEP/MIGRATE/REPLACE/RETIRE | **44/46/22/0** |
| CAPABILITY FIXTURES | **SEPARATE** |
| LEGACY RUNTIME | **UNCHANGED** |
| ESCENAS | **AUTHORITATIVE** |
| W0 | **34** |
| W1 | **30** |
| W2 | **24** |
| W3 | **27** |
| FULL | **3803** |
| QUALITY | **GREEN** |
| STAGED | **0** |

---

## DECLARACIÓN

**R2-W3 SOL REVIEW — APPROVED**

- 0 Critical · 0 Moderate
- W3: 8-SCENE STRUCTURED FIXTURE + STRICT EQUIVALENCE **CLOSED**
- FIXTURE A: EXACT LEGACY REGRESSION (oráculo vivo `ESCENAS`, no self-fulfilling)
- PROPERTY MAP: 45 → 45
- PRESERVED: 44
- P-18: CHANGED BY AUTHORITY (fail-closed, único cambio)
- UNEXPLAINED LOSS: 0
- TEST DEF MAP: 112 · 44/46/22/0
- MD5: EXACT
- ALIASES: EXACT
- CAPABILITY FIXTURES: SEPARATE
- LEGACY RUNTIME: UNCHANGED
- ESCENAS: AUTHORITATIVE UNTIL W5
- FOCAL: 27
- FULL: 3803
- QUALITY: GREEN
- READY TO COMMIT R2-W3.
- Observaciones L-01/L-02/L-03: LOW, recomendadas, no bloqueantes.

**NO corrections made.**

**Y PARA.**
