# VERIFICACION-SOL-W2 — R2 W2 implementation review (derived Markdown renderer)

> **REVIEW ONLY.** No modifica producto/tests/evidencia, no stagea, no commitea. Crea
> únicamente este documento.
> Rol: REVIEWER ADVERSARIAL DE IMPLEMENTACIÓN (Sol, contexto fresco, sin fallback).
> **BASE:** `3faa9b587a350daff346e5248fb2fd83b28d9e60`. **WORKTREE:**
> `~/Lab/Workspace/dm-agent-r2-w2`, branch `r2-w2`.

---

## 0 — Import provenance / preflight

```
PYTHONPATH=src python -c "import dm_agent; print(dm_agent.__file__)"
  -> ~/Lab/Workspace/dm-agent-r2-w2/src/dm_agent/__init__.py   OK
HEAD        -> 3faa9b587a350daff346e5248fb2fd83b28d9e60          OK
branch      -> r2-w2                                              OK
staged      -> vacío (0 staged)                                   OK
```

Diff real: nuevos `src/dm_agent/render/__init__.py`, `src/dm_agent/render/guion_md.py`,
`tests/test_render_guion.py`, `.scratch/r2-impl/w2/`. 0 ficheros existentes modificados;
`herramientas/escena.py` y R3 intactos.

---

## 1 — Veredicto

**REJECT.** 0 Critical, **1 Moderate** (`W2-01`, fuga de hechos anidados ocultos en el render
de jugador). El renderer cumple H1 y el scope W2 (sin parser, sin disclosure, sin runtime),
y es determinista; pero la función declarada superficie de jugador (AS-8) no filtra la
visibilidad de referencias anidadas y emite ids de objetos `OCULTO`/`DM`, alias y destinos.

---

## 2 — R2-W2-A1: `render_escena_jugador_md` vs W4 → **W2-LEGAL (scope)**

El PASS condition se cumple: la función **recibe una `Escena`**; **no** decide qué
capítulo/escena puede conocer el jugador; **no** carga contenido futuro; **no** recorre el
grafo; **no** inspecciona `M`; **no** implementa divulgación progresiva. Solo filtra la
escena suministrada por `Visibilidad.JUGADOR` a nivel de escena/accesos/objetos. La
divulgación progresiva por capítulo sigue siendo W4 (`proyectar`/`ContextoDM`/`ContextoJugador`).

Conclusión A1: **W2-LEGAL**, no W4-scope-creep. La ambigüedad de secuenciación del plan
(`render_escena_jugador_md` en W2 vs `ContextoJugador` en W4) está documentada en
W2-CONTRACT §3.1 y no reabre H1 ni R2-A1…A5.

---

## 3 — Finding

### W2-01 — MODERATE: el render de jugador filtra solo el nivel superior y filtra mal los hechos anidados ocultos

- **Severity:** MODERATE.
- **Authority:** `doc/plans/2026-10-06-r2-script-escena-verdad.md` W2 invariante
  «`render_escena_jugador_md` solo usa `Visibilidad.JUGADOR` (G9)» + `Visibilidad` (W0:
  `OCULTO` = no proyectable en R2; `DM` = nunca en proyección jugador); TEST-MAP-R2 §1 G9 y
  §2 AS-8 (`test_renderer_sin_futuro`).
- **File/line:** `src/dm_agent/render/guion_md.py::_acceso` (líneas ~70-92) llamado desde
  `_escena_jugador` (líneas ~159-171). Emite `destino_escena_id`, `requisito`,
  `cerradura.requisito` y `alias` sin comprobar su visibilidad (no está tipada).
- **Reproduction (read-only, guion W1-válido):**
  ```
  Escena JUGADOR con accesos[0].requisito = Requisito(OBJETO, "obj:anillo")
  y objetos = [ObjetoEscena("obj:anillo", visibilidad=OCULTO)]
  validar_guion(guion) -> []                        # W1-válido
  render_escena_jugador_md(escena)
    -> incluye "Requisito: objeto `obj:anillo` …"   # id de un objeto OCULTO en superficie jugador
  ```
  Igualmente un `cerradura.requisito` que referencie un objeto `DM` imprime su id, y se
  imprimen `Acceso.alias` (`palabra-secreta`) y `Acceso.destino_escena_id` (`cripta_futura`)
  sin autorización de visibilidad.
- **Impact:** el renderer es la superficie 3 del denominador anti-spoiler
  (`render_escena_jugador_md`). Un guion válido permite que ids de objetos `OCULTO`/`DM`, sus
  textos de requisito, alias y destinos aparezcan en el render de jugador. La invariante W2
  «solo usa `Visibilidad.JUGADOR`» no se cumple para referencias anidadas; G9 no queda
  cerrado del todo en W2. El test AS-8 actual solo comprueba visibilidad de primer nivel y no
  lo detecta.
- **Minimal correction:** en `render_escena_jugador_md`, no emitir referencias anidadas que
  no se puedan probar `JUGADOR` (omitir `requisito`/`cerradura`/`alias`/`destino_escena_id`,
  o resolverlas solo si el objeto referenciado es `JUGADOR` dentro de la escena), y añadir un
  negativo AS-8 con un objeto oculto referenciado por un acceso visible. Alternativamente,
  que la función reciba la proyección ya filtrada por W4 (`ContextoJugador`) en vez de una
  `Escena` cruda. No cambia H1 ni el scope W2.

---

## 4 — Checks que SÍ pasan

- **H1:** solo `GuionAventura → Markdown`; sin parser, sin frontmatter de reparseo, sin
  fallback MD→modelo. PASS.
- **Render completo (`render_guion_md`):** puro, determinista, cubre metadatos, flags,
  alias, capítulos/escenas, secciones (opciones/riesgos/efectos/objetos/accesos), NPCs
  (incl. `secreto`), encuentros, tesoros, timeline y finales. Es artefacto de autoría/DM, no
  runtime. PASS.
- **Determinismo:** sin timestamps/aleatoriedad; orden por listas e inserción; saltos de línea
  normalizados. PASS (S1/S2 RED).
- **None/False:** `iluminacion=None` se omite (no se fabrica oscuridad/brillo; S4 RED);
  `EfectosEntrada.a_dict()` conserva `False` y omite `None`. PASS.
- **Opciones:** solo `opciones_sugeridas` base; sin rotación md5. PASS.
- **Requisitos/alias:** solo render/display, sin evaluación ni resolución. PASS.
- **No parser / no loader:** `test_render_no_usa_el_loader`, `test_render_sin_io` (S5 RED). PASS.
- **No consumidores runtime:** guarda AST sobre todo `src/` (S6 RED); 0 imports de
  `dm_agent.render` desde runtime/tool/bucle. PASS.
- **Raw writer W1 intacto:** el renderer no llama a `escribir_guion_por_texto`. PASS.
- **Writes:** 0 (el writer opcional `escribir_guion_md_por_texto` fue omitido; el PLAN lo marca
  «opcional»). PASS.
- **R3 coupling:** 0. **ESCENAS:** intacto. **W3:** sin fixture legacy. PASS.

## 5 — Sensitivities (reproducidas en copia aislada, restaurada/borrada)

| # | mutación | test | resultado |
|---|---|---|---|
| S1 | timestamp aleatorio | `test_render_determinista` | **RED** |
| S2 | invertir orden de capítulos | `test_render_orden_semantico` | **RED** |
| S3 | eliminar sección «Accesos» | `test_render_dm_incluye_todo_el_guion` | **RED** |
| S4 | fabricar oscuridad con `None` | `test_render_iluminacion_none_no_fabricada` | **RED** |
| S5 | importar loader/fallback en renderer | `test_render_no_usa_el_loader` | **RED** |
| S6 | runtime importa el renderer | `test_render_no_es_consumido_por_runtime` | **RED** |

## 6 — Gates (con `PYTHONPATH=src`)

W0 **34**, W1 **30**, W2 **20**, auditoría **70**, R3 smoke **41**, full **3757**
(296.44 s), ruff check/format GREEN, mypy 104 files, check_perfil/check_linea_base ✓.

## 7 — Observaciones LOW

- **L-01:** `Acceso.alias` y `Acceso.destino_escena_id` se emiten en el render de jugador sin
  autorización de visibilidad (parte de W2-01).
- **L-02:** el negativo AS-8 (`test_render_jugador_excluye_dm_oculto`) solo comprueba el nivel
  superior; falta el caso anidado (objeto oculto referenciado por acceso visible).
- **L-03:** `_texto` normaliza saltos de línea pero no escapa Markdown (`#`/`*`/backticks);
  aceptable para artefacto de autoría, conviene documentarlo.
- **L-04:** sin golden/snapshot; la estabilidad byte a byte se prueba por determinismo y
  estructura, suficiente para W2.
- **L-05:** `render_guion_md` incluye `NpcGuion.secreto`/`OCULTO` — es deliberado (proyección
  de autoría H1); la guarda de no-consumidor runtime lo contiene.

## 8 — Gaps

G9 (W2): **GAP** (por W2-01: el render de jugador no filtra referencias anidadas ocultas).
G12 (W2, render): **CLOSED** (render probado). G9 no se declara cerrado; W4 sigue siendo
dueño de la divulgación progresiva.

---

## 9 — Closure table

| campo | valor |
|---|---|
| IMPORT SOURCE | `~/Lab/Workspace/dm-agent-r2-w2/src` (con `PYTHONPATH=src`) |
| BASE | PASS |
| H1 | PRESERVED |
| FULL RENDER | SOUND |
| R2-W2-A1 | W2-LEGAL (scope) |
| PLAYER RENDER | W2-LEGAL (scope) / **W2-01 leak de anidados** |
| PROGRESSIVE DISCLOSURE | W4 ONLY |
| NESTED SECRET LEAK | **GAP (W2-01)** |
| DETERMINISM | SOUND |
| ORDER | SOUND |
| NONE SEMANTICS | SOUND |
| MARKDOWN PARSER | NONE |
| MD→MODEL | NONE |
| WRITES | 0 |
| RUNTIME CONSUMERS | 0 |
| LEGACY RUNTIME | UNCHANGED |
| G9 W2 | **GAP** |
| G12 W2 | CLOSED |
| W0 | 34 |
| W1 | 30 |
| W2 | 20 |
| FULL | 3757 |
| QUALITY | GREEN |
| STAGED | 0 |

---

## 10 — Resultado

**R2-W2 SOL REVIEW: REJECT.**

- 0 Critical.
- **1 Moderate:** `W2-01` — `render_escena_jugador_md` emite referencias anidadas
  (`requisito`/`cerradura`/`alias`/`destino_escena_id`) sin visibilidad, filtrando así ids de
  objetos `OCULTO`/`DM` hacia la superficie de jugador; reproducible con un guion W1-válido.
- LOW-01…LOW-05.

No se corrige producto/test. Corregir W2-01 (omitir o filtrar por visibilidad las referencias
anidadas del render de jugador, o recibir la proyección W4 ya filtrada) y añadir el negativo
AS-8 anidado habilita el cierre.

**Y PARA.**
