# VERIFICACION-SOL-W0 — R2 W0 implementation review (schemas + writer guards)

> **REVIEW ONLY.** No modifica producto/tests/evidencia, no stagea, no commitea. Crea
> únicamente este documento.
> Rol: REVIEWER ADVERSARIAL DE IMPLEMENTACIÓN (Sol, contexto fresco, sin fallback).
> **BASE:** `f9fe0fc7be6321d3776109b08a1e8595e1f420a2`.
> **WORKTREE:** `~/Lab/Workspace/dm-agent-r2-w0`, branch `r2-w0`.

---

## 0 — Preflight

```
git rev-parse HEAD        -> f9fe0fc7be6321d3776109b08a1e8595e1f420a2   OK
git branch --show-current -> r2-w0                                      OK
git diff --cached         -> vacío (0 staged)                           OK
```

Diff real (independiente del reporte Pi):

| ruta | estado | Δ |
|---|---|---|
| `src/dm_agent/esquemas/guion.py` | nuevo | 377 líneas |
| `src/dm_agent/esquemas/__init__.py` | modificado | +38 |
| `tests/test_guion_esquema.py` | nuevo | 436 líneas |
| `.scratch/r2-impl/w0/{W0-CONTRACT,VERIFICACION-W0}.md` | nuevos (evidencia) | untracked |

`src/dm_agent/herramientas/escena.py`, `esquemas/estado.py`, `esquemas/unidad.py` y el resto
del árbol **no** cambian. 0 tests existentes modificados.

---

## 1 — Veredicto

**R2-W0 SOL REVIEW: APPROVED. 0 Critical, 0 Moderate.**

W0 entrega exactamente los esquemas estructurados versionados y la guarda de writer
productivo declarados por el PLAN W0, sin consumidor de runtime, sin writer productivo y sin
tocar `ESCENAS` ni R1-05/R1-06. Se documentan 4 observaciones LOW no bloqueantes.

---

## 2 — Boundary de ficheros

- Solo los 3 ficheros de producto/test declarados. 0 ediciones colaterales.
- Sin `loader`, `validar_guion`, `render`, `fixture`, `proyectar`, `resolver_destino`,
  `M` v3/`002`: scope W0 respetado.
- `escribir_guion_por_texto` **no** existe (W1-owned); `test_auditoria_rutas_mutacion.py`
  **no** se tocó (su modificación exige el writer de W1).

## 3 — Grafo de importación / autoridad

- Ningún consumidor de `GuionAventura`/`esquemas.guion` en `src/` ni en runtime; solo el
  reexport de `esquemas/__init__.py`. **No hay cambio de autoridad.**
- `ESCENAS` sigue en `herramientas/escena.py:34` y sigue siendo la verdad de runtime
  (`normalizar_destino`/`_seleccionar_escena`). Correcto hasta W5.
- Sin import circular: `esquemas/__init__.py` importa `guion`, que no importa el paquete.

## 4 — Auditoría de esquemas (vs PLAN §4.2, literal)

Campos cotejados uno a uno con el bloque congelado: `Requisito` (tipo/ref/descripcion/
mensaje_fallo), `Cerradura` (requisito/estado_inicial), `Acceso` (id/nombre/tipo/
destino_escena_id/requisito/cerradura/visibilidad/bidireccional/alias), `ObjetoEscena`,
`EfectosEntrada`, `Iluminacion`, `Escena`, `Capitulo`, `NpcGuion`, `Encuentro`, `Tesoro`,
`Hito`, `Final`, `GuionAventura`. **Sin campos extra ni future-looking**; ningún campo de
estado mutable de escena.

- **`extra="forbid"`**: los **14** modelos `BaseModel` lo declaran (verificado por AST, no
  solo por muestreo). Los anidados (`Requisito`→`Cerradura`→`Acceso`, `EfectosEntrada`,
  `Iluminacion`) también.
- **Versión**: `VERSION_ESQUEMA_GUION=1`; gate `@model_validator(mode="after")` en
  `GuionAventura` que rechaza `0/2/3/-1` con mensaje que contiene «migración». Espejo de
  `Aventura`. **SOUND.**
- **IDs**: escena = slug (`^[a-z][a-z0-9_]*$`); resto con prefijo `cap:`/`acc:`/`obj:`/
  `npj:`/`enc:`/`tes:`/`hit:`/`fin:`. Validación de **forma** (W0). Unicidad/existencia NO
  se validan aquí (W1) — correcto.
- **Script/runtime**: ningún campo de `Escena` es estado mutable de juego; no existe tipo
  `EscenaActual`. `ObjetoEscena.recogible` es hecho de script (¿puede recogerse?), no
  «recogido». `flag`/`flags` son declaraciones canónicas, no efectos legacy.
- **R4**: NPC/encuentro/tesoro sin stats/economía/HP/economía; `extra="forbid"` los bloquea.

## 5 — Compatibilidad legacy (45 propiedades futuras)

- **`riesgos`**: `list[str]`, sin normalización → preserva orden/texto/cardinalidad. ✓
- **`EfectosEntrada`**: universo real del oráculo (`herramientas/escena.py`) medido
  independientemente = **exactamente 4 claves** (`cambia_hp`, `requiere_llave`,
  `pierde_tiempo`, `revela_peligro`); ni una quinta ni una de menos. `extra="forbid"`
  rechaza una quinta. ✓
- **`None` vs `False`**: `a_dict()` filtra `is not None` (no truthiness); `False` sobrevive,
  `None` se omite (nunca `null`). `{}` para los 5 legacy vacíos. ✓
- **Ownership de `a_dict()`**: el PLAN §4.2 lo define **dentro del esquema** W0 y exige
  `test_efectos_entrada_dict_vacio_y_exacto`; no es proyección completa de W3/W5. ✓
- **`opciones_sugeridas`**: `list[str]`; no es `list[Acceso]` ni topología; no hay rotación
  md5 (correcto: W5). ✓
- **`iluminacion`**: `Iluminacion | None = None`; `None` = NOT SPECIFIED, sin default de
  oscuridad/brillo. ✓
- **Alias**: `GuionAventura.aliases_destino: dict[str,str]` (global) y `Acceso.alias: list[str]`
  (local); sin algoritmo de resolución en W0 (W5). Sin normalización de aliases que altere
  valores legacy. ✓
- **Visibilidad**: `jugador/oculto/dm`; `OCULTO` presente; sin `revelar_requisito` (LOW-1). ✓
- **Requisitos**: `TipoRequisito` cerrado (4), `CONDICION` exige `ref` no vacío, sin
  evaluador/DSL. ✓

## 6 — Guarda de writer (R2-A4 / G20)

Guarda implementada: `test_writer_guard_sin_writer_productivo` (AST sobre todo `src/`;
`^(guardar|escribir|save|actualizar)_guion\w*$`) + `test_guion_py_no_usa_primitivos_de_escritura`.

- R2-A4: **no existe** writer productivo de guion en `src/` (verificado por grep/AST). ✓
- **Alcance vs PLAN**: el PLAN W0 pide registrar `escribir_guion_por_texto` como permiso de
  owner en `test_auditoria_rutas_mutacion.py`, pero ese writer es **W1** y el auditor rechaza
  permisos huérfanos (GB2). El PLAN W0 paso 5 lo autoriza explícitamente: *«si no puede
  volver verde en W0, se difiere a W1»*. **W1 DEFERRAL = AUTHORIZED.**
- **Evaluación adversarial**: la guarda AST captura el nombre canónico de W1 y cualquier
  variante `guardar/escribir/save/actualizar_guion*`; un writer con nombre ajeno
  (p. ej. `persistir_guion`) evadiría, pero la guarda autoritativa por forma
  (`_por_texto` + vocabulario de permiso) es la de W1, que ya está asignada. No se exige un
  analizador semántico. **Adecuada para W0** (defensa en profundidad: LOW-C).
- No introduce imposibilidad para R5: es una aserción de ausencia durante R2, no una
  arquitectura «prohibido para siempre» (LOW-8 respetado). ✓

## 7 — Calidad de tests (34)

Revisados todos, no solo contados. Cubren: happy path, reexport, gate de versión,
`extra="forbid"`, ids slug/prefijo/destino, script-runtime (campos + AST de imports),
`CONDICION`, `Cerradura.estado_inicial`, efectos exactos `{}`/3 dicts, `None` vs `False`,
riesgos, opciones≠acceso, iluminación `None`, alias global/local, visibilidad, mecánica R4
bloqueada, writer guard y primitivos atómicos.

Negativos significativos: versión ≠1 (×4), extra (×3 modelos), ids inválidos (×6),
destino no-slug, `CONDICION` vacía, `Cerradura` inválida, quinta clave de efectos, visibilidad
inválida, NPC/encuentro/tesoro con mecánica, writer productivo.

Debilidades (LOW, no bloquean):
- **L-A**: `test_efectos_entrada_dict_vacio_y_exacto` repite 5× el mismo `EfectosEntrada()`
  en vez de representar las 5 escenas legacy distintas (la correspondencia 5/3 es W3).
- **L-B**: `test_extra_field_rechazado` muestrea 3 de 14 modelos; iterar sobre
  `BaseModel.__subclasses__()` del módulo sería más fuerte (los 14 ya declaran `forbid`).
  **L-C**: patrón de nombre del writer guard limitado a `*_guion*` (ver §6).
  **L-D**: `CAMPOS_RUNTIME_PROHIBIDOS` es lista hardcodeada; un campo con nombre no listado
  (p. ej. `estado`) evadiría. Defensa en profundidad.

## 8 — Sensitivities (reproducidas independientemente)

Copia aislada `/tmp/solw0` (borrada), restauración verificada (`diff -q` idéntico):

| # | mutación | test objetivo | resultado |
|---|---|---|---|
| S1 | quitar `extra="forbid"` de `Escena` | `test_extra_field_rechazado` | **RED** |
| S2 | `a_dict()` con filtro truthy | `test_efectos_entrada_dict_vacio_y_exacto`, `test_efectos_entrada_false_no_colapsa_a_ausente` | **2 RED** |
| S3 | `iluminacion` default `oscuridad` | `test_iluminacion_none_no_es_oscuridad` | **RED** |
| S4 | `opciones_sugeridas: list[Acceso]` | `test_opciones_sugeridas_no_es_acceso` | **RED** |
| S5 | inyectar `escribir_guion_por_texto` | `test_writer_guard_sin_writer_productivo` | **RED** |

S5 es una función con firma plausible (`texto: str`) suficiente para probar que la guarda es
mecánicamente sensible; no es un keyword-match trivial (el nombre coincide con el writer
canónico de W1). Árbol del worktree intacto tras la reproducción.

## 9 — Gates

| gate | resultado |
|---|---|
| focal `tests/test_guion_esquema.py` | **34 passed** |
| full `PYTHONPATH=src pytest -q` | **3666 passed** (292.78 s) |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 321 files already formatted |
| `mypy src/dm_agent` | Success: no issues in 98 source files |
| `check_perfil` | ✓ rc=0 |
| `check_linea_base` | ✓ rc=0 |

3666 = 3632 heredados + 34 W0, delta exacto, sin retirar/debilitar tests existentes.

## 10 — Gaps y LOWs de plan

- **G7** (mitad W0): vocabulario de visibilidad + `OCULTO` sin `revelar_requisito`. ✓
- **G17** (mitad W0): `test_script_sin_runtime` + R-09. ✓
- **G20** (mitad W0): guarda AST de ausencia de writer; permiso de owner = W1. ✓
- No se reclama ningún gap W1+.
- L-01/L-02/L-03 del freeze: no tocados (tracked; waves posteriores).

---

## 11 — Closure table

| campo | valor |
|---|---|
| BASE | **PASS** (`f9fe0fc`, `r2-w0`) |
| FILES | SOUND |
| SCHEMAS | SOUND |
| VERSION | SOUND |
| EXTRA FORBID | SOUND |
| SCRIPT/RUNTIME | SEPARATED |
| RISKS | SOUND |
| ENTRY EFFECTS | SOUND (4 claves exactas) |
| OPTIONS | SOUND |
| LIGHTING | SOUND |
| ALIASES | SOUND |
| VISIBILITY | SOUND |
| REQUIREMENTS | SOUND |
| R4 LEAK | NONE |
| PRODUCTIVE WRITER | NONE |
| WRITER GUARD | SOUND |
| W1 DEFERRAL | AUTHORIZED (PLAN W0 paso 5) |
| PROPERTY FUTURE | REPRESENTABLE |
| W0 TESTS | 34 |
| FULL | 3666 |
| QUALITY | GREEN |
| STAGED | 0 |

---

## 12 — Declaración

**R2-W0 SOL REVIEW APPROVED.**

- 0 Critical. 0 Moderate.
- W0: SCHEMAS + WRITER GUARDS CLOSED.
- PRODUCTIVE WRITER: NONE.
- LEGACY RUNTIME: UNCHANGED.
- ESCENAS: AUTHORITATIVE UNTIL W5.
- W0 GAPS: G7 (schema half), G17, G20 (W0 half).
- FOCAL: 34. FULL: 3666. QUALITY: GREEN.
- LOW observados: L-A, L-B, L-C, L-D (non-blocking, defensa en profundidad/test quality).
- READY TO COMMIT R2-W0.
- No product corrections made by reviewer.

**Y PARA.**
