# Backlog revisado

> **Autoridad de producto, en orden:** [`VISION.md`](./VISION.md), ADRs
> [`D-VISION-*`](./decisiones/README.md) y [`GLOSARIO.md`](./GLOSARIO.md).
> [`PLAN_FASES.md`](./PLAN_FASES.md) define el orden operativo. Cada issue debe
> mantener: contexto, alcance, aceptación, tests, dependencias,
> automatización/riesgo y prioridad.

## Convenciones

- **P0:** bloquea el siguiente checkpoint jugable.
- **P1:** necesario para v1, pero no bloquea el checkpoint inmediato.
- **P2:** mejora posterior o condicionada por evidencia.
- **FUTURO:** fuera de v1.
- **AUTO:** apta principalmente para automatización.
- **HUM:** requiere decisión/playtest humano.
- **RIESGO:** persistencia, anti-spoiler, LLM, copyright o irreversibilidad.

---

# Baseline implementado (no reabrir salvo regresión)

Se preservan las capacidades históricas F0–F5 y robustez F6.1–F6.5:

- paquete/config/CLI/agent loop/cliente sync;
- 56 tools registradas;
- dados, ficha, HP/XP, inventario simple, condiciones;
- memoria, resúmenes, cierre y entidades;
- combate, iniciativa, ataques, reacciones propuestas, caída y descanso;
- exploración, seis habilidades y ocho escenas fixture;
- filtrado de tools, pseudo-calls, deduplicación, contexto operativo y comandos
  de emergencia.

La suite de regresión existente es contrato: debe permanecer verde y no
reducirse sin justificación explícita. Los detalles históricos siguen en git y
en la documentación específica de cada tool/estado.

---

# D0 — Reconciliación documental (CERRADO, 2026-09-08)

Las cuatro tareas quedan preservadas como registro de la reconciliación ya
aplicada.

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| D0-01 | Reescribir `PLAN_FASES.md` | Histórico/baseline/futuro separados; roadmap R0–R10 + R4.5/R4.6 | — | AUTO | P0 |
| D0-02 | Reestructurar `BACKLOG.md` | Issues pequeños con dependencia, aceptación, riesgo y prioridad | D0-01 | AUTO | P0 |
| D0-03 | Actualizar `ARQUITECTURA.md` | Arquitectura real/objetivo diferenciadas; visión incorporada | D0-01 | AUTO | P0 |
| D0-04 | Marcar decisiones supersedidas | Historia conservada; D-VISION enlazadas | D0-01 | RIESGO | P0 |

---

# R0 — Baseline e invariantes

**Siguiente trabajo:** R1 (R0 completo: R0-01…R0-04 hechos).

### R0-01 — Reparar instalación editable

- **Contexto:** (resuelto) el editable ahora apunta al repo actual: `import dm_agent`
  resuelve a `src/dm_agent` y `pytest` corre sin `PYTHONPATH`. Se conserva como
  registro de la reparación; el contexto original era que el entorno `rpg`
  apuntaba a una worktree antigua.
- **Aceptación:** `pip install -e .[dev]`; `python -c "import dm_agent"` apunta
  al repo actual; `pytest` pasa sin `PYTHONPATH`.
- **Tests:** smoke + suite completa.
- **Dep.:** D0. **Tipo:** AUTO. **P:** P0.

### R0-02 — Cerrar deuda mypy y formato

- **Contexto:** (resuelto, 2026-09-09, HEAD `5900529`) el baseline queda con
  `mypy src/dm_agent` en 0 errores, `pytest` en 1239 passed y `ruff check .`
  verde. El contexto original era una deuda preexistente de 26 errores mypy en
  seis archivos y 49 archivos que el formatter modificaría. Se conserva como
  registro de la reparación.
- **Aceptación:** `mypy src/dm_agent` y `ruff format --check .` verdes, sin
  ignorados globales nuevos ni cambios funcionales de formato.
- **Dep.:** R0-01. **Tipo:** AUTO. **P:** P0.

### R0-03 — Mutación validada y evento coherente

**Estado:** hecha (2026-09-10, rama `feat/r0-03-mutacion-validada-evento`).

**Aclaración:** el R0-03 canónico es únicamente esta tarea (mutación validada
y evento coherente). El commit `2f1b0c9` ("normalizar el baseline de ruff
format") referencia R0-03 pero es solo la normalización de formato del gate de
R0-02; **no** cierra R0-03.

- **Tareas:** completar F3-05/F3-06; vía única de mutación; validar antes de
  persistir; coherencia/recuperación entre estado y evento. → **hecho**:
  `estado/transicion.py` (`GestorTransiciones`, intención→estado→referencia→
  evento→cierre), `estado/entidades.py` (tabla estática que sustituye a
  `getattr`), `nucleo/mutaciones.py` (adaptador de las 31 rutas migradas) y
  reparación en el arranque de `SesionInteractiva`.
- **Aceptación:** fallos inyectados no dejan estado sin evento ni evento sin
  estado recuperable; ninguna ruta no-tool muta estado crítico. → verificado con
  `OSError` inyectado en el `append` desde `combate.iniciar`/`combate.terminar`
  y con la auditoría AST R1–R8 (`tests/test_auditoria_rutas_mutacion.py`), que
  sale 0 en `grep -rn "\.eventos\.registrar(" src/dm_agent/herramientas/` y el
  único match de `grep -rn "getattr(self\.gestor" src/dm_agent/herramientas/` es el
  párrafo de `herramientas/entidades.py` que documenta el patrón ya eliminado —prosa,
  no código, y declarado como excepción en
  `test_los_greps_de_aceptacion_de_la_spec_salen_como_los_fija_la_auditoria` para que el
  gate §12.6 no vuelva a abrirse como duda.
  El review posterior a la primera pasada encontró que R1–R7 no cubrían el
  agujero más grave: `ficha.guardar`/`ficha.actualizar`/`entidad.guardar_*`
  podían escribir un estado y **ningún** hecho con `ok=True`, porque el modo
  "sin `RegistroEventosEstado`" estaba soportado por la firma de dos factories.
  Las siete reglas miran llamadas y ahí no había ninguna llamada que marcar, así
  que se añadió **R8** (audita firmas, no llamadas, sin ninguna exención) y las
  tres vías del adaptador rechazan escribir sin log. Nota para R0-04: una
  auditoría que solo sabe de llamadas no ve una firma con default.
- **Tests:** unitarios + integración con fallo entre pasos. → 1381 pasan
  (1239 baseline + 142 nuevos).
- **Dep.:** R0-02. **Tipo:** AUTO+RIESGO. **P:** P0.
- **Decisión:** [ADR-0006](decisiones/0006-mutacion-validada-evento-coherente.md).

### R0-04 — Contrato de regresión del baseline ✅

- **Aceptación:** la suite existente permanece verde; eliminar/debilitar una
  prueba exige justificación documental. No se congela el número de tests.
- **Hecho (Wave A+B+C+D+E):** suite mono-tona por construcción. Descubrimiento AST
  (`scripts/_regreso/descubrimiento.py`), línea base append-only
  (`tests/_regreso/linea_base.jsonl`) con motor diferencial
  (`diferencial.py`), legalidad `# noqa` de Zona B por re-diagnóstico de Ruff
  (DEF-1), guarda de configuración pytest mono-tona (I-4) y verificador no-pytest
  (`scripts/check_linea_base.py`, cableado en `make check` como `check-regresion`).
  Wave D: auditoría de supresión por AST (I-3, `supresion.py` +
  `test_auditoria_supresion.py`), registro estructural de reglas sin regla
  decorativa (I-8, `reglas.py` + `test_regresion_reglas.py`, K3 por
  `dataclasses.fields`), candado de paridad en `materializar` (I-1) e I-7a/I-7b
  para los cuatro universos. Wave E (segunda pasada de revisión): el verificador
  añade `_condicion_silencio` (Zona A sin `# noqa` y Zona B congelada +
  re-diagnosticada, contra el árbol real) y `_condicion_sombra` (ningún
  `tests/**` tapa un paquete); la condición 5 deriva los módulos de guarda por
  **cierre de imports AST** (borrar cualquiera de los 11 → rojo); `--co`/
  `--collect-only` salen de la whitelist de addopts (desactivaban la ejecución);
  `pytest.exit/abort/xfail` entran en la auditoría de supresión; perder
  `--strict-markers` o el `"error"` de `filterwarnings` es reducción. Universos
  derivados, sin listas manuales; cero aserciones de número total de tests
  (errata R0-04-E1).
- **Evidencia:** spec `doc/specs/2026-09-10-r0-04-contrato-regresion-baseline.md`
  (v5 + errata), ADR-0007, refutaciones negro/blanco en `tests/test_regresion_*.py`
  y `tests/test_check_linea_base.py`.
- **Cierre (revisiones de conformidad 1ª–3ª, todas con refutación en suite):**
  cuatro universos materializados (Bloqueo 1); suelo `n_comprobaciones ≥ 1` en
  defs nuevas **y** registradas con negro propio (Bloqueo 2); guardas de config
  fuera de pytest (`_condicion_config`) y auto-exenciones cerradas: `--co`,
  perder `--strict-markers`, `filterwarnings=["ignore"]`, `testpaths` reducido
  (H.10) y variables de exclusión de conftest (H.11). Huecos fixture↔helper #3/#4
  cerrados. Al mergear: `pythonpath=["."]` (guardas importables bajo `pytest`
  pelado) y `DIRS_EXCLUIDOS_WALK` (los walks no pisan worktrees/entornos). Límite
  declarado H.3: borrar el verificador entero no es detectable sin CI.
- **Dep.:** R0-03. **Tipo:** AUTO. **P:** P0.
- **Decisión:** [ADR-0007](decisiones/0007-contrato-regresion-baseline.md).

### R1-01 — Esquema y gestor `Campaña` (contenedor versionado) ✅

- **Aceptación:** `Campaña` versionado y persistido de forma atómica; ninguna vía
  lateral puede escribir `meta.json`; cero cambio observable en las cuatro campañas
  reales. **No** entra: ciclo de `Aventura` (R1-02), biblioteca (R1-03), selector
  (R1-04), checkpoint (R1-05), migración de storage (R1-06).
- **Hecho:** `esquemas/campaña.py` (4 campos, `extra="forbid"`, gate de
  `version_schema` **en el modelo**: rechaza ≠ 1 en las dos direcciones con
  "migración" en el mensaje). `estado/gestor.py` gana `texto_meta_persistido`
  (serializador único, junto al dueño del fichero), `ruta_meta`,
  `escribir_meta_por_texto` (escalón sin eventos, con snapshot **pre**-sobrescritura)
  y `cargar_campaña` (5 estados de error). `estado/transicion.py` gana el token
  `ESCRITOR_CAMPAÑA` (fuera de la tabla de rutas del conmutador, ver ADR-0008 D-5) y
  `GestorTransiciones.guardar_campaña`, **única vía productiva**: ≥ 1
  evento, orden pendiente → estado → append → unlink, no-sobrescritura.
  Recuperado con `OSError` inyectado en el `append` y un **conmutador nuevo**:
  exactamente 1 evento; `reparar` ×3 idempotente; huella alterada ⇒ `descartada`.
- **Cierre (seis guardas nuevas, cada una con blanco sobre el árbol real y negro
  por inyección):** G-B1 (vocabulario de mutadores por **diferencia**), G-B2
  (anti-fantasma), G-C1/C2 (tabla de rutas del conmutador; el homónimo del producto,
  con el import **dentro** del test), G-E1 (universo de escritores de
  `GestorEstado` `==` tabla humana — la única salida es el diff visible), G-L
  (llamada a escritor fuera de su dueño, con `AUTORIZADOS_A_ESCRIBIR` por **módulo**)
  , G-L2 (los permitidores no pueden ser tools) y G-X (el allowlist no puede contener
  rutas inexistentes; retiradas las dos entradas fantasma de `memoria/`). Cero
  extensiones de vocabulario R1/R2 (`ESCRITORES_ESTADO`, `ESCRITORES_GENERICOS`,
  `HOJAS_GESTOR_ESTADO`, `ESCRITORES_CRUDOS` sin tocar).
- **Evidencia:** spec `doc/specs/2026-09-12-r1-01-campana-contenedor-versionado.md`
  (v5), ADR-0008, `tests/test_campaña_{esquema,gestor,transicion}.py` y las guardas
  en `tests/test_auditoria_rutas_mutacion.py`.
- **Heredado por R1-04 (RATIFICADO en R1-04):** el selector itera solo
  directorios **con** `meta.json`, y `existe_campaña` queda como puerta de
  validación de escritura. R1-04 lo **adopta** (`GestorEstado.listar_campañas`
  globa directorios y usa `cargar_campaña` como autoridad de «registrada»), porque
  la resolución de la campaña necesita distinguir registrada de legacy; la regla
  deja de ser una propuesta. **Heredado por R1-06:** las cuatro campañas reales de
  `storage/` no tienen `meta.json` y hoy son ilegibles a propósito
  (`cargar_campaña` nombra "migración"); registrarlas exige backup previo
  (`AGENTS.md §16`).
- **Hallazgo del review (consignado en ADR-0008 D-5):** las dos primeras formas de
  cerrar `guardar_estado` para el contenedor quedaron **verdes** y registraban una
  campaña con **cero** eventos: la primera delegaba el rechazo en `_ruta_del_escritor`
  (que G-C1 obliga a mantener), la segunda lo ponía en un método propio y dejaba el
  token en la tabla de rutas. La forma que resiste es la que está: el token no está en
  la tabla, así que no hay permiso que revocar. Un permiso que se quita llamando a un
  guardián vuelve a existir en cuanto alguien no llama.
- **Límites declarados:** `self.transiciones.<cualquiercosa>` sigue invisible a R2
  (su hoja no está en `HOJAS_GESTOR_ESTADO`) y `GestorEstado.guardar_campaña` no
  existe; los dos huecos están enunciados con su negro ejecutado (§18 R-8, R-13,
  R-14 de la spec), no tapados.
- **Dep.:** R0. **Tipo:** AUTO+RIESGO. **P:** P0.
- **Decisión:** [ADR-0008](decisiones/0008-campana-contenedor.md).

---

# R1 — Campaña, aventura y checkpoints

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R1-01 | Esquema/gestor `Campaña` | Versionado, persistencia atómica, migración y backup | R0 | AUTO+RIESGO | P0 |
| R1-02 ✅ | Metadatos/ciclo de `Aventura` | Estados borrador→archivada validados (hecho: esquema versionado + ciclo cerrado de 11 aristas, ADR-0009; **no** entra: tools/biblioteca, R1-03) | R1-01 | AUTO | P0 |
| R1-03 ✅ | Biblioteca de aventuras | Cinco tools `aventura.*` cableadas por turno, conmutador sin camino directo (hecho: `herramientas/aventura.py` + G-M + T-A-3/T-A-4, ADR-0009 D-9; **no** entra: reparación/retiro de meta ilegible → R1-05, D-5) | R1-02 | AUTO | P0 |
| R1-04 ✅ | Selector de campaña | `campaña_activa` deja de ser mecanismo principal (hecho: selector persistente `storage/seleccion_campana.json` + resolución por precedencia + `--campaña` en `cli.py` + vínculo sesión↔campaña; `campaña_activa` degradada a fallback legacy transitorio con aviso por stderr; **no** entra: registrar campañas heredadas → R1-06, reparar `meta.json` → R1-05, UX interactiva → R9) | R1-01 | AUTO | P0 |
| R1-05 | Checkpoint/autosave coherente | Turno+escena+mecánica+capítulo+sesión recuperables | R1-02 | AUTO+RIESGO | P0 |
| R1-06 | Recuperación tras cierre abrupto | Reanuda último checkpoint sin perder/multiplicar efectos | R1-05 | AUTO+RIESGO | P0 |

**DoD R1:** crear/elegir campaña/aventura, matar el proceso tras un turno y
continuar exactamente desde el checkpoint.

---

# R2 — Script y escena como verdad

### Decisión H1 — Fuente canónica del script

- **Opciones:** Markdown canónico editable / modelo estructurado canónico +
  Markdown renderizado.
- **Recomendación:** modelo versionado canónico + `.md` legible.
- **Gate:** antes de R2-01. **Tipo:** HUM.

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R2-01 | Esquemas guión/capítulo/escena/timeline | Referencias tipadas y versionadas | H1,R1 | AUTO | P0 |
| R2-02 | Modelo físico `EscenaActual` | Puertas, ventanas, salidas, objetos, luz, visible/oculto | R2-01 | AUTO | P0 |
| R2-03 | Loader + render Markdown | Round-trip/compilación válida según H1 | R2-01 | AUTO | P0 |
| R2-04 | Progressive disclosure | Contexto jugador nunca contiene secciones futuras | R2-03 | AUTO+RIESGO | P0 |
| R2-05 | Validador estructural | Detecta IDs colgantes, alcance, timeline y requisitos imposibles | R2-03 | AUTO | P0 |
| R2-06 | Migrar ocho escenas a fixture | Regresión preservada; runtime deja de depender de `ESCENAS` | R2-02 | AUTO | P0 |

**DoD R2:** fixture cargada/renderizada; llave/ventana inexistente rechazada;
filtro anti-spoiler cubierto al 100 %.

---

# R3 — Creación de personaje

### Decisión H2 — Contenido inicial SRD-lite

- Elegir clases, razas y trasfondos iniciales; prohibido material no-SRD.
- **Gate:** R3-01. **Tipo:** HUM+RIESGO.

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R3-01 ✅ | Catálogos SRD-lite | Datos validados, licencia documentada | H2,R1 | HUM+RIESGO | P0 |
| R3-02 ✅ | Flujo rápido asistido | Propuesta→ajuste→ficha/equipo válidos en objetivo medido de 5–10 min | R3-01 | AUTO+HUM | P0 |
| R3-03 ✅ | Flujo completo | Todas las elecciones válidas editables | R3-01 | AUTO | P1 |
| R3-04 ✅ | Trasfondo y ficha Markdown | Persistidos y disponibles al DM | R3-02 | AUTO | P0 |
| R3-05 ✅ | Integración campaña | Personaje asociado y seleccionable | R3-02,R1 | AUTO | P0 |
| R3-06 ✅ | Casos integrados | Marcial, lanzador, rápido y completo | R3-03 | AUTO | P0 |

**Estado:** CERRADA (R3 W0–W9, 2026-10-06). Conformance: `tests/test_conformance_r3.py`
(G6/G9/G10/G11/G12) + `tests/test_catalogo_licencia.py`; H2 exacto 4+4+4, sin material
no-SRD, `competencias`/conjuros fuera (R4). `Ficha` v1 sin bump; autoridad activa
`M.personaje_activo_id` (COMMIT/coordinador R1-05).

---

# R4 — Reglas simplificadas

### Decisiones humanas

- **H3:** lista exacta de 12–20 hechizos y ~10 rasgos.
- **H4:** curva XP, huecos y tiers de dificultad para héroe solitario.

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R4-01 | 18 habilidades | Mapeo a atributo, competencia e inferencia testeados | R2,R3 | AUTO | P0 |
| R4-02 | Salvaciones por atributo | Tool genérica fuera/dentro de combate | R4-01 | AUTO | P0 |
| R4-03 | Resolver prueba genérica | El LLM propone; la tool valida/tira/resulta | R4-01 | AUTO | P0 |
| R4-04 | Objetos/equipo rico | Arma/armadura/consumible como fuente mecánica | R3 | AUTO+RIESGO | P0 |
| R4-05 | Oro/comercio/capacidad | Compra/venta simple, sin peso granular | R4-04 | AUTO | P1 |
| R4-06 | Daño canónico por fuente | D-COMBATE-08 cerrado; fallback LLM no prioritario | R4-04 | AUTO | P0 |
| R4-07 | Hechizos simplificados | Lista H3, cantrip, huecos y tools | H3,R4-03 | HUM+RIESGO | P0 |
| R4-08 | XP/progresión | Curva H4, tope ~10, máx. nivel/aventura | H4,R3 | HUM+AUTO | P1 |
| R4-09 | Subida entre aventuras | Nunca aplica nivel durante aventura; elecciones pendientes tipadas | R4-08 | AUTO | P1 |

---

# R4.5 — Vertical slice temprano

### R4.5-01 — Aventura fixture manual de 20–30 minutos

- **Contenido obligatorio:** 2–3 escenas; exploración/social; un combate; un
  objeto/tesoro; descanso; checkpoint/reanudación.
- **Restricciones:** contenido propio/SRD y estructura válida R2.
- **Aceptación:** fixture cargable, referencias válidas y recorrido objetivo
  documentado; todavía no exige autonomía end-to-end.
- **Tests:** schemas, loader y validador del fixture.
- **Dep.:** R1–R4. **Tipo:** AUTO+HUM. **P:** P0.

### R4.5-02 — Thin runtime autónomo mínimo

- **Alcance:** encadenar intención, viabilidad, tool, turno enemigo y narración
  solo para las rutas del fixture; R6/R7 generalizan el runtime.
- **Aceptación:** integración automatizada del slice sin `/tool`, edición manual
  ni confirmaciones administrativas; acción inválida conserva oportunidad y el
  reinicio continúa en el checkpoint.
- **Dep.:** R4.5-01. **Tipo:** AUTO+RIESGO. **P:** P0.

### R4.5-03 — Playtest y cierre de fricciones

- **Aceptación:** playtest manual completo documentado; el jugador solo toma
  decisiones de rol; incidencias que impidan "yo solo juego" se corrigen o se
  convierten en decisiones explícitas antes de R5.
- **Dep.:** R4.5-02. **Tipo:** HUM+RIESGO. **P:** P0.

---

# R4.6 — Contexto cache-friendly y streaming tool-safe

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R4.6-01 | Contrato de contexto estable | Prefijo estable + bloques dinámicos ordenados/versionados | R4.5 | AUTO | P0 |
| R4.6-02 | Contrato de eventos de stream | Texto/chunks/tool_call/resultado/final tipados | R4.6-01 | AUTO+RIESGO | P0 |
| R4.6-03 | Barrera mecánica de salida | No se emite afirmación mecánica antes de ejecutar tool | R4.6-02 | AUTO+RIESGO | P0 |
| R4.6-04 | Fixtures SSE/tool fragmentado | Argumentos parciales nunca se ejecutan | R4.6-02 | AUTO | P0 |
| R4.6-05 | Interfaces de optimización R9 | R9 no requiere rediseñar el agent loop | R4.6-03 | AUTO | P0 |

---

# R5 — Autoría de aventuras

### Decisión H5 — Material privado y script DM-only

- Formatos permitidos en `compendio_privado/`; visibilidad y edición del script.
- Nunca incluir contenido privado en repo, logs o fixtures.

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R5-01 | Acceso privado controlado | Aviso "solo con libros"; no logs/redistribución | H5,R2 | HUM+RIESGO | P0 |
| R5-02 | Propuestas de género | Elección usuario o auto | R3 | AUTO | P0 |
| R5-03 | Pipeline multietapa | Premisa→outline→timeline→escenas→contenido→finales | R2,R4,R4.6 | AUTO+RIESGO | P0 |
| R5-04 | Validación determinista | Referencias, alcance, timeline y balance básico | R5-03 | AUTO | P0 |
| R5-05 | Revisión/reparación profunda | Rúbrica humana y perfil grande | R5-04 | HUM+RIESGO | P0 |
| R5-06 | Versionado/reanudación/progreso | Generación larga recuperable, sin límite duro | R5-03 | AUTO | P0 |
| R5-07 | Biblioteca integrada | Script válido seleccionable/archivable | R5-04,R1 | AUTO | P0 |

---

# R6 — Runtime autónomo no-combate

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R6-01 | Contexto de capítulo/escena | Solo información permitida | R2,R4.6 | AUTO+RIESGO | P0 |
| R6-02 | Descripción fiel | Todas las affordances físicas declaradas/consistentes | R6-01 | AUTO+RIESGO | P0 |
| R6-03 | Orquestador de acción | Intención→viabilidad→tool→estado→narración | R4,R6-01 | AUTO+RIESGO | P0 |
| R6-04 | Re-petición no penalizante | `ok=False` no consume oportunidad | R6-03 | AUTO | P0 |
| R6-05 | Social/PNJ/facciones | Cambios persistentes y auditables | R6-03 | AUTO | P0 |
| R6-06 | Improvisación y descarrilamiento | Guía sin bloqueo; frente o regeneración futura | R6-05 | HUM+RIESGO | P0 |
| R6-07 | Skills internas | Jugador no invoca/administra skills | R6-03 | AUTO | P1 |
| R6-08 | Integración aventura generada | Flujo 30–45 min sin fuga ni comandos manuales | R5,R6-07 | HUM+RIESGO | P0 |

---

# R7 — Combate autónomo

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R7-01 | Política enemiga | Selección válida de objetivo/ataque/retirada | R4,R6 | AUTO+RIESGO | P0 |
| R7-02 | State machine de combate | Iniciativa visible; enemigos auto; pausa jugador | R7-01 | AUTO+RIESGO | P0 |
| R7-03 | Acción inválida conserva turno | Re-petición dentro del mismo turno | R7-02 | AUTO | P0 |
| R7-04 | Reacciones internas | Sin confirmación administrativa del jugador | R7-02 | AUTO | P1 |
| R7-05 | Integrar equipo/hechizos/condiciones | Toda mecánica por tools | R4,R7-02 | AUTO+RIESGO | P0 |
| R7-06 | Balance héroe solitario | Tiers H4 + playtests | H4,R7-05 | HUM+RIESGO | P0 |
| R7-07 | Refuerzos/retiradas con límites | No contradicen script ni balance | R5,R7-06 | HUM+RIESGO | P1 |
| R7-08 | Skill interna combate | Selección automática | R7-02 | AUTO | P1 |

---

# R8 — Cierre, continuidad, progresión y muerte

### Decisión H6 — Muerte irreversible

- Cerrar trigger/probabilidad exacta. Debe seguir siendo posible, rara,
  advertida y significativa. Sin esta decisión no se implementa muerte final.

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R8-01 | XP/tesoro/consecuencia al cierre | Una aplicación idempotente | R4,R7 | AUTO | P0 |
| R8-02 | Subida entre aventuras | Elecciones + cambios mecánicos auditables | R4-09,R8-01 | AUTO+HUM | P0 |
| R8-03 | Archivar script | Estado final y referencias preservados | R5,R8-01 | AUTO | P0 |
| R8-04 | Memoria reciente + biblia | Separadas; biblia bajo demanda | R1,R6 | AUTO | P0 |
| R8-05 | Relaciones/facciones/frentes | Evolución persistente | R6-05 | AUTO | P0 |
| R8-06 | Frentes→próxima aventura | Generador consume ganchos relevantes | R5,R8-05 | AUTO+RIESGO | P0 |
| R8-07 | Muerte significativa | Conforme a H6 y D-VISION-06 | H6,R7 | HUM+RIESGO | P1 |
| R8-08 | Continuidad tres aventuras | Sin pérdida clave ni contexto descontrolado | R8-06 | AUTO+RIESGO | P0 |

---

# R9 — UX, rendimiento y endpoints

### Decisiones

- **H7:** significado/integración de Codex/cloud. Siempre opcional; no gate v1.
- **H8:** métricas reales de cache disponibles por backend.

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R9-01 | Streaming SSE | Implementa contrato R4.6 sin romper tools | R4.6,R6 | AUTO+RIESGO | P0 |
| R9-02 | Efecto typing | Narración progresiva segura | R9-01 | AUTO | P1 |
| R9-03 | Optimizar/cache medir | Informe por backend; no gate universal de segundos | H8,R9-01 | AUTO+HUM | P1 |
| R9-04 | Matriz local | vLLM, llama.cpp, LM Studio, MLX | R9-01 | HUM+AUTO | P0 |
| R9-05 | Selector runtime | Cambiar perfil sin editar config | R9-04 | AUTO | P1 |
| R9-06 | TUI Rich ligera | Panel compacto; Textual solo con evidencia | R9-02 | AUTO | P2 |
| R9-07 | Recuperación runtime | Timeout/vacío/tool inválida sin corrección manual | R9-01 | AUTO+RIESGO | P0 |
| R9-08 | Codex/cloud opcional | Si se implementa, no compromete local-first | H7 | HUM | P2 |

**Nota:** `<10 s`, ideal `<5 s`, excelente `<3 s` son objetivos UX medidos,
no criterios duros universales.

---

# R10 — Hardening/release v1 local

| ID | Tarea | Aceptación | Dep. | Tipo | P |
|---|---|---|---|---|---|
| R10-01 | Playtest ~2,5 h | Transcripción/rúbrica sin administración manual | R8-08,R9-04,R9-07 | HUM+RIESGO | P0 |
| R10-02 | Pausa/reanudación | Sin pérdida/duplicación | R10-01 | AUTO | P0 |
| R10-03 | Corrupción/recuperación | Campaña recuperable desde backup/checkpoint | R1,R10-02 | AUTO+RIESGO | P0 |
| R10-04 | Anti-spoiler P0 | 100 % filtros y escenarios adversariales | R6,R10-01 | AUTO+RIESGO | P0 |
| R10-05 | Modelos locales | v1 completa sin cloud | R9-04,R10-01 | HUM+RIESGO | P0 |
| R10-06 | Auditoría privacidad/licencia | Sin secretos/contenido privado distribuido | R5,R10-01 | AUTO+RIESGO | P0 |
| R10-07 | Cobertura/migraciones/docs | Gates completos y documentación actualizada | R0–R8, P0 locales de R9, R10-01…06; excluye R9-08 | AUTO | P0 |
| R10-08 | Primera instalación/sesión | Desde entorno limpio hasta primer turno usando solo la guía | R10-05,R10-07; no R9-08 | HUM+RIESGO | P0 |

---

# P2 / FUTURO (fuera del camino crítico v1)

- Importar PDF/MD y conversión avanzada.
- FTS solo si la biblia lo necesita.
- Memoria vectorial solo con evidencia.
- Crear mundo homebrew completo.
- Textual/web/voz/imágenes/mapas.
- Críticos avanzados, grid, economía de acciones y peso granular.
- Multijugador, otros sistemas, subagentes especializados.
- Codex/cloud opcional.
