# VERIFICACION-SOL-W1 — R2 W1 implementation review (loader + structural validators)

> **REVIEW ONLY.** No modifica producto/tests/evidencia, no stagea, no commitea. Crea
> únicamente este documento.
> Rol: REVIEWER ADVERSARIAL DE IMPLEMENTACIÓN (Sol, contexto fresco, sin fallback).
> **BASE:** `3e742d7cd02761723cc4ffe312fbce7d17a4e6e2`. **WORKTREE:**
> `~/Lab/Workspace/dm-agent-r2-w1`, branch `r2-w1`.

---

## 0 — Import provenance (obligatorio)

El entorno editable instalado **NO** apunta a este worktree:

```
python -c "import dm_agent; print(dm_agent.__file__)"            -> ~/Lab/Workspace/dm-agent-r3-w1/src/dm_agent/__init__.py
PYTHONPATH=src python -c "import dm_agent; print(dm_agent.__file__)" -> ~/Lab/Workspace/dm-agent-r2-w1/src/dm_agent/__init__.py
```

`dm-agent-r3-w1` **existe** y el editable apunta a él. Por tanto: **toda** la suite de esta
review se ejecutó con `PYTHONPATH=src` para garantizar este worktree. Las cifras del reporte
de Pi (que también declaró `PYTHONPATH=src`) son consistentes con lo remedido aquí.

Preflight:

```
git rev-parse HEAD        -> 3e742d7cd02761723cc4ffe312fbce7d17a4e6e2   OK
git branch --show-current -> r2-w1                                      OK
git diff --cached         -> vacío (0 staged)                           OK
```

Diff real: `gestor.py` (+90/-0), `test_auditoria_rutas_mutacion.py` (+13/-2),
`test_guion_esquema.py` (+18/-15); nuevos `guion_validacion.py`, `test_guion_loader.py`,
`test_guion_validadores.py`. `esquemas/guion.py` (W0) **sin cambios**: `git status` limpio.

---

## 1 — Veredicto

**R2-W1 SOL REVIEW: APPROVED. 0 Critical, 0 Moderate.**

W1 entrega loader canónico, validadores estructurales y la mitad W1 del vocabulario de
writer/auditoría, sin cambiar autoridad de runtime ni tocar `ESCENAS`. Se documentan 7
observaciones LOW no bloqueantes.

---

## 2 — R2-W1-A1: raw writer vs R2-A4 → **A (AUTHORIZED INFRA)**

**Decisión: A.** El escritor crudo es primitiva de almacenamiento sancionada, no autoría
productiva.

Evidencia:

- El PLAN W1 (§4.3, línea 327 y product-files línea 814) **exige literalmente**
  `GestorEstado.escribir_guion_por_texto(...)` como «escritor crudo atómico (patrón
  `escribir_meta_aventura_por_texto`)», con registro en el vocabulario G20. W1 no lo inventa:
  lo pide la autoridad congelada.
- R2-A4 (línea 338, «NO WRITER OK»): la guarda significa «R2 no tiene writer productivo
  **autorizado**», no «el guion nunca es escribible»; R5 añade su writer legítimo por esta
  misma vía. La propia adjudicación R2-A4 lo dice.
- **Call graph:** `grep` sobre `src/` no encuentra ningún consumidor de
  `escribir_guion_por_texto`/`cargar_guion`/`ruta_guion_estructurado` fuera del propio
  `gestor.py`. No hay tool, factory, CLI, `bucle` ni runtime que lo alcance.
- **Auditoría:** está en `ESCRITORES_ESTADO_DE_CAMPAÑA` (G-L) y `_ESCRITORES_SIN_EVENTO`
  (G-E1); una llamada desde un módulo no-dueño queda marcada por G-L.
- **Semántica:** no abre pendiente, no apenda evento, no serializa estado de juego; es el
  mismo patrón que `escribir_meta_aventura_por_texto` (R1-02, ya aceptado como escalón sin
  evento).

**R2-A4 PRESERVED.** El reporte «WRITES: 0 / PRODUCTIVE WRITER: NONE» es impreciso y debe
leerse como **«el loader y los validadores escriben 0 bytes; existe una primitiva cruda
auditada de almacenamiento, no un writer productivo de autoría»**. (LOW-01, wording).

## 3 — R2-W1-A2: reachability graph / aliases → **AUTHORITY SAYS EDGE (PASS)**

**Decisión: PASS, citando el PLAN §4.4 (líneas 353–356):** «toda escena alcanzable desde la
escena inicial … para la **fixture A** … la alcanzabilidad se computa sobre `accesos` ∪ los
destinos referenciados por el índice global `aliases_destino` — testigo de que la resolución
legacy era context-free. Las fixtures de capacidad usan sólo `accesos`.»

La implementación implementa exactamente esa fórmula: `_adyacencia` construye `accesos` (con
reverso si `bidireccional`) y, si `aliases_destino` no está vacío, añade sus destinos a todas
las escenas. La condición «aliases no vacío» es el proxy implementable de «fixture A»: las
fixtures de capacidad no llevan el índice legacy, así que su alcanzabilidad queda sólo por
`accesos`. **No hay topología inventada** (los destinos de alias deben existir y se validan
como referencias).

Probe read-only (PROBE-A/A′): escena B sin `accesos` desde la inicial + alias→B ⇒ válido
(reachable); sin alias ⇒ error `escena(s) inalcanzable(s)`. Reproduce la decisión congelada.

Observación LOW-07: el validador no distingue A de B por tipo de fixture (imposible: sólo ve
el modelo); usa la presencia del índice. Es equivalente en la práctica por la definición de
A/B del plan.

---

## 4 — Checks

### 4.1 Canonical path / loader
- `ruta_guion_estructurado` = `campañas/<cid>/aventuras/<aid>/guion_estructurado.json` (única
  composición; proyección pura, sin cwd ni singleton). PASS.
- `cargar_guion` exige `Aventura` registrada vía `_exigir_aventura_registrada` →
  `cargar_aventura` (mismo `meta.json` que R1-02). No hay heurística de «aventura única». PASS.
- **Canonical only:** no Markdown, no fallback, no `ESCENAS`, no escena genérica. S6 reproducido
  RED. PASS.
- **Binding:** writer y reader exigen `campaña_id`/`aventura_id` exactos; PROBE-C
  (writer wrong campaign → `ErrorGuionInvalido`). PASS.

### 4.2 Error model / ausencia
- Ausencia de Aventura o de guion ⇒ `ErrorGuionNoEncontrado`; JSON/UTF-8/esquema/versión/binding
  ⇒ `ErrorGuionInvalido`. Adjudicación §7: §4.3 dice `ErrorEstadoInvalido` y §4.4 dice
  `ErrorGuionInvalido`; **§4.4 y la lista de tests W1 gobiernan el loader** ⇒ PASS. No es
  elección de preferencia.
- PROBE-G: una `Aventura` registrada malformada propaga `ErrorEstadoInvalido` (tipo de la
  Aventura, no del guion). Determinista y tipado; aceptable (LOW-05).

### 4.3 Read purity / writer atomicity
- `cargar_guion` sólo `is_file()` + `read_text`; S5 (escritura lateral) reproducido RED. PASS.
- `escribir_guion_por_texto` termina en `_escribir_json_atomico` (primitiva sancionada del
  repo), sin snapshot ni evento, y aplica `_nombre_simple_segmento` a ambos ids. PROBE-B:
  id con `../` ⇒ `ErrorEstadoInvalido`, sin escape de escritura. PASS.

### 4.4 Validators
- **Puros:** `guion_validacion.py` no contiene `open/Path/read_/write_/os./shutil`. S3/S4
  reproducidos RED. PASS.
- **Duplicados:** capítulo, escena global, NPC, encuentro, tesoro, objeto global, hito, final;
  acceso por escena (PROBE-F: mismo `acc:p` en dos escenas OK; PROBE-F′: duplicado intra-escena
  RED). Scope acorde al plan (objeto referenciado globalmente; acceso local). PASS.
- **Orden:** capítulos y escenas únicos y contiguos desde 0; hitos únicos (sin contigüidad).
  Es exactamente lo que dice §4.4. PASS.
- **Referencias:** cubre `capitulo_inicial_id`, `Acceso.destino_escena_id`, `Escena.npcs/
  encuentro_id/tesoros`, `Tesoro.objetos`, `Hito.referencia_id`, `Final.condicion`, requisitos.
  PASS.
- **Hito.referencia_id:** validado contra la unión de namespaces («existe en algún sitio»).
  Los prefijos (`cap:`/`obj:`/`npj:`/…) evitan colisión salvo con flags (sin prefijo); el plan
  no fija el namespace. Leniente pero seguro. LOW-04.
- **Requisitos:** OBJETO→`ObjetoEscena`; FLAG→`flags_declaradas` (namespace estructural real
  del plan); ESCENA_VISITADA→escena; CONDICION→forma (W0). Sin evaluación de gameplay. PASS.

### 4.5 Audit tables / W0 guard
- `ESCRITORES_ESTADO_DE_CAMPAÑA` 6→7; `_ESCRITORES_SIN_EVENTO` con la fila del guion;
  `test_los_escalones...` y `len == 7` en G-L/G-S. Sólo este writer; sin ampliación de permisos.
  PASS.
- Guarda W0 pasa de «ninguno» a fijar el conjunto exacto `{(estado/gestor.py,
  escribir_guion_por_texto)}`; S7 (segundo writer) RED. Cambio **anticipado** por W0-CONTRACT §5
  y PLAN W0 paso 5. PASS.
- Comentario residual «sigue dando 6» en `test_gs_negro_3` (debería 7). LOW-06.

### 4.6 Scope / runtime / R3
- No hay `proyectar_escena_compatibilidad`, rotación md5, `render_guion_md`, `proyectar`,
  `resolver_destino`, `ContextoDM/Jugador` en `src/`. PASS.
- `ESCENAS`/R1-05/R1-06 intactos; ningún import de R3. PASS.

---

## 5 — Sensitivities (reproducidas de forma independiente, copia `/tmp/w1sol` borrada)

| # | mutación | test | resultado |
|---|---|---|---|
| S1 | gate de versión desactivado | `test_version_incorrecta_falla` | **RED** |
| S2 | binding no comprobado | `test_binding_y_aventura`, `test_binding_cruzado_en_disco_falla` | **2 RED** |
| S3 | `_validar_referencias` no ejecutado | `test_llave_inexistente_falla`, `test_accion_destino_desconocido_falla` | **2 RED** |
| S4 | `_validar_duplicados` no ejecutado | `test_id_duplicado_falla`, `test_escena_en_dos_capitulos_falla` | **2 RED** |
| S5 | `cargar_guion` escribe | `test_loader_es_lectura_pura` | **RED** |
| S6 | fallback a `guion.md` | `test_no_hay_fallback_markdown` | **RED** |
| S7 | writer de guion no autorizado | `test_writer_guard_sin_writer_productivo` | **RED** |

Restauración `diff -q` idéntica y copia temporal eliminada.

## 6 — Gates (con `PYTHONPATH=src`)

| gate | resultado |
|---|---|
| W0 | **34 passed** |
| W1 focal (loader+validadores) | **30 passed** |
| auditoría writers | **70 passed** |
| full | **3699 passed** (296.37 s) |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 325 files already formatted |
| `mypy src/dm_agent` | Success: no issues in 99 source files |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |

## 7 — Gaps

G1, G2, G3 (W1 half), G4 (W1 half), G12 (loader half), G13 (W1 half), G15, G16, G20 (W1 half).
Sin overclaim de W2+. L-01/L-02/L-03 del plan intactos (no tratados como cerrados).

---

## 8 — Observaciones LOW (no bloqueantes)

- **LOW-01:** reporte «WRITES: 0 / PRODUCTIVE WRITER: NONE» impreciso; leer «loader/validadores
  0 bytes; primitiva cruda auditada existe» (A1).
- **LOW-02:** `test_loader_es_lectura_pura` compara sólo **nombres** de fichero; una reescritura
  *in place* con el mismo nombre evadiría. El código sí es puro.
- **LOW-03:** `cargar_guion` no aplica `_nombre_simple_segmento` a los ids (coherente con
  todos los lectores del repo; el criterio vive en el punto de escritura). La lectura con `../`
  sólo alcanza un fichero fuera de árbol si ya existe; no hay escape de escritura.
- **LOW-04:** `Hito.referencia_id` es «existe en algún namespace»; el plan no fija el suyo.
- **LOW-05:** una `Aventura` registrada malformada propaga `ErrorEstadoInvalido` (no
  `ErrorGuionInvalido`); tipado y determinista.
- **LOW-06:** comentario «sigue dando 6» en `test_gs_negro_3` debería decir 7.
- **LOW-07:** A2: el validador usa la presencia de `aliases_destino` como proxy de fixture A
  (no puede distinguir A/B); equivalente por la definición del plan.

---

## 9 — Closure table

| campo | valor |
|---|---|
| IMPORT SOURCE | `~/Lab/Workspace/dm-agent-r2-w1/src` (con `PYTHONPATH=src`; el editable apunta a r3-w1) |
| BASE | PASS (`3e742d7`, `r2-w1`, 0 staged) |
| LOADER | SOUND |
| CANONICAL ONLY | YES |
| BINDING | SOUND |
| ERROR MODEL | SOUND |
| READ PURITY | SOUND |
| R2-W1-A1 | **A** (authorized infra) |
| RAW WRITER | AUTHORIZED INFRA |
| R2-A4 | PRESERVED |
| AUDIT TABLES | SOUND |
| VALIDATORS | SOUND |
| DUPLICATES | SOUND |
| ORDER | SOUND |
| REFERENCES | SOUND |
| REQUIREMENTS | SOUND |
| R2-W1-A2 | AUTHORITY SAYS EDGE (PLAN §4.4) |
| REACHABILITY | SOUND |
| ALIAS TARGET VALIDATION | SOUND |
| LEGACY RUNTIME | UNCHANGED |
| R3 COUPLING | 0 |
| W0 | 34 |
| W1 | 30 |
| FULL | 3699 |
| QUALITY | GREEN |
| STAGED | 0 |

---

## 10 — Declaración

**R2-W1 SOL REVIEW APPROVED.**

- 0 Critical. 0 Moderate.
- W1: LOADER + STRUCTURAL VALIDATORS CLOSED.
- R2-W1-A1: **A** (primitiva de almacenamiento cruda auditada; R2-A4 preservado).
- R2-A4: PRESERVED.
- R2-W1-A2: **AUTHORITY SAYS EDGE** (PLAN §4.4, fixture A).
- PRODUCTIVE AUTHORING: NONE.
- LEGACY RUNTIME: UNCHANGED. ESCENAS: AUTHORITATIVE UNTIL W5.
- GAPS: G1, G2, G3 (W1 half), G4 (W1 half), G12 (loader half), G13 (W1 half), G15, G16,
  G20 (W1 half).
- FOCAL: 30. FULL: 3699. QUALITY: GREEN.
- LOW: LOW-01…LOW-07 (non-blocking).
- READY TO COMMIT R2-W1.
- NO corrections made.

**Y PARA.**
