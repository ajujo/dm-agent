# VERIFICACION-SOL-PLAN-R3 — Revisión adversarial del PLAN R3

- **Rol:** reviewer adversarial · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco
- **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` (`main`, R1 CLOSED/FROZEN)
- **Modo:** REVIEW ONLY. 0 ediciones de producto, 0 ediciones de tests, 0 cambios al PLAN,
  0 staging, 0 commit. Único artefacto creado: este fichero.
- **Objeto:** `doc/plans/2026-10-06-r3-generador-personajes-asistido.md` + los seis artefactos
  de `.scratch/r3-recon/` y `.scratch/r3-plan/`.

---

## 0. Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` ✅ |
| `git branch --show-current` | `main` ✅ |
| staged | 0 ✅ |
| tracked modificado | 0 ✅ |
| Inspección | lectura + sondas de código read-only; sin escrituras de producto |

## 1. Método

Lectura completa del PLAN y de los artefactos; verificación de cada afirmación
load-bearing contra el código real:

- `src/dm_agent/esquemas/ficha.py` (contrato actual, gate de versión, validador).
- `src/dm_agent/herramientas/ficha.py` (`_CAMPOS_ACTUALIZABLES`, `ficha.guardar/actualizar`).
- `src/dm_agent/herramientas/exploracion.py` (`_es_competente`, `_calcular_tirada_habilidad`).
- `src/dm_agent/estado/commit.py` (`derivar_ejes_vivos`, `recomponer_target`).
- `src/dm_agent/estado/coordinador.py` (`_prueba_manifest`, representación `M`).
- `src/dm_agent/herramientas/planificadores_lectura.py` (`TOOLS_LECTURA`, pureza).
- `tests/test_auditoria_rutas_mutacion.py` (`FAMILIAS_MUTANTES`, descubrimiento `crear_tools_*`).
- `src/dm_agent/memoria/bitacora_proyeccion.py` (precedente de proyección derivada).
- `src/dm_agent/herramientas/registro.py` (binding de despacho).

No se usó web. No se reabre H2.

---

## 2. Adjudicaciones

### R3-A1 — IDs vs display · Decisión: **A**

**A.** Los IDs son canónicos para personajes R3. Las cadenas display se derivan/validan del
catálogo. El texto libre legacy es solo compatibilidad (cuando el ID está ausente).

**Evidencia de que el PLAN no cumple A (agujero real):**
`ficha.actualizar` calcula `_CAMPOS_ACTUALIZABLES = set(Ficha.model_fields) - {"id","version_schema"}`
(`herramientas/ficha.py:50-51`). Al añadir `clase_id`/`especie_id`/`trasfondo_id`, estos campos
quedan **automáticamente mutables** por `ficha.actualizar` sin ninguna comprobación de coherencia
con `clase`/`raza`/`trasfondo`. La decisión 3 del PLAN («el esquema no valida contra el catálogo,
eso es servicio») es insuficiente: `ficha.guardar` y `ficha.actualizar` son **writers públicos
independientes** del servicio `personaje.*`, y pueden dejar `clase_id="wizard"` con
`clase="Guerrero"`. Es doble verdad (opción B) de facto.

**Mínimo exigido:**
- El PLAN debe declarar `clase_id`/`especie_id`/`trasfondo_id` como **canónicos**; `clase`/`raza`/
  `trasfondo` se derivan del catálogo en creación y **no se editan por separado**.
- Debe definirse el comportamiento ante `clase_id=wizard, clase="Guerrero"`: **falla** (o se
  normaliza, pero nunca se persisten ambos divergentes).
- Debe existir validación en el punto que todos los writers comparten (esquema/model_validator
  o bloqueo de los campos ID en `_CAMPOS_ACTUALIZABLES` de `ficha.actualizar` + validación de
  catálogo en `ficha.guardar`), no solo en el servicio.
- Tests negativos: mutación divergente por `ficha.actualizar`; `personaje.crear` con mismatch.
- Legacy: ficha sin IDs sigue válida; display libre solo como compatibilidad.

### R3-A2 — Versioning · Decisión: **A**

**A.** Aditivo opcional no exige bump bajo la convención real del repo.

**Evidencia:** `docs/esquemas/ficha.md` se declara F3.1 / `version_schema = 1` y **omite**
`salvaciones_muerte_exitos`, `salvaciones_muerte_fallos`, `estabilizado`; esos campos existen
hoy en `esquemas/ficha.py:64-66`, se añadieron en F5.7 y no hay migración ni bump. `Ficha` no
tiene gate de versión. Por tanto, el precedente del repo es aditivo-opcional sin bump.

**Condición para que A siga siendo seguro:** la desambiguación debe ser por **presencia/ausencia**
(IDs ausentes ⇒ legacy; presentes ⇒ interpretación R3) y ningún consumidor debe leer un default
como valor semántico. Si R3-A3 termina en **A** (sin poblar `competencias`), no hay cambio de
interpretación de ficheros existentes. Si R3-A3 termina en **B**, el mismo campo `[]` cambia de
significado (vacío = sin competencias vs. sin datos) y A quedaría comprometido.

### R3-A3 — Competencias / B-1 · Decisión: **A**

**A.** R3 no debe activar resolución mecánica nueva; `competencias` (dato + mecánica) se difiere
a R4-01.

**Evidencia del cambio de comportamiento:** `_calcular_tirada_habilidad`
(`exploracion.py:1178-1245`) hace `competente = _es_competente(ficha, habilidad)` y
`mod_competencia = ficha.bonificador_competencia if competente else 0`, y suma a la tirada. Con
`competencias` poblado, cualquier ficha R3 cambia el resultado de `exploracion.tirada_habilidad`
para las 6 skills actuales. El PLAN lo reconoce y hasta lo testea
(`test_ficha_competencias_aplican_6_skills`), pero `BACKLOG R4-01` asigna «competencia» a R4.
No hay autoridad que asigne la aplicación de proficiency a R3.

**Mínimo exigido:** eliminar `competencias` de W3 y de la titularidad R3 de B-1; B-1 queda
íntegramente en R4-01 (campo + mecánica + IDs estables de 18 skills). Si se insistiera en B,
haría falta: IDs estables de skill (no `list[str]` libre), test de comportamiento explícito y
un argumento de no-preempción de R4-01 — ninguno presente.

### R3-A4 — Personaje activo · Decisión: **A**

**A.** R3 no puede cerrar R3.5 sin una forma sancionada de seleccionar cuál de N personajes está
activo.

**Evidencia de que no existe ese camino hoy:**
- `estado/commit.py::derivar_ejes_vivos` (`:397-422`) resuelve `personaje_activo_id` por
  precedencia: (1) combate activo; (2) representación del predecesor; (3) último combate;
  (4) única ficha; (5) `None`. No hay entrada de selección.
- `estado/coordinador.py::_prueba_manifest` (`:1979-2002`) construye la representación copiando
  `m.personaje_activo_id` del `M` vigente; no hay productor que la fije a voluntad.
- Búsqueda en `src/`: ningún tool escribe `personaje_activo_id`; solo se lee/deriva.
- El PLAN lo admite: «fijar con N>1 se difiere porque no hay writer sancionado de `M` fuera del
  COMMIT R1-05».

`BACKLOG R3-05` («Personaje asociado y seleccionable») y `PLAN_FASES §R3.5` no autorizan la
semántica débil de «seleccionable = cargar por id». El PLAN congela N fichas y a la vez no puede
seleccionar entre ellas: invariante incompleto.

**Mínimo exigido (una de las dos):**
1. Restringir R3 a **un** personaje por campaña: `personaje.crear` rechaza un segundo personaje;
   la selección es determinista por unicidad; N>1 se difiere a R4+/R9 con decisión registrada. **o**
2. Implementar la selección a través de una frontera autorizada de R1-05 (COMMIT/coordinador),
   con un productor que fije la representación. **Prohibido** un writer directo de `M`.

### R3-A5 — Caster sin hechizos · Decisión: **A**

**A.** Un caster R3 válido puede ser identidad de clase lanzadora sin conjuros, porque R4.3/H3
son dependencia explícita y `Ficha` no tiene campos de hechizo.

**Evidencia:** `PLAN_FASES R4.3 [HUM][RIESGO]` posee catálogo de 12–20 hechizos; `Ficha`
(`esquemas/ficha.py`) no tiene campos de spellcasting; el DoD R3 solo exige ficha válida. El PLAN
no añade campos de hechizo y el caso W7 `test_caso_lanzador_wizard_cleric` verifica identidad.
**Condición:** el test de caster debe afirmar el hecho observable (clase `wizard`/`cleric`
persistida, `historia`/equipo, `ficha.leer` válida) y dejar explícito que no hay conjuros. Sound.

### R3-A6 — HP / CA / proficiency · Decisión: **A con corrección**

**A.** R3 puede computar valores iniciales deterministas y trazables, **pero** solo si cada valor
está respaldado por la fuente; nada de números por LLM.

- `hp_max = dado_golpe + mod_constitucion` — consistente con SRD a nivel 1. OK.
- `bonificador_competencia = 2` a nivel 1 — consistente con SRD. OK.
- `ca = ca_inicial` de catálogo — **débil**: el SRD da equipo de inicio (armadura), no una CA por
  clase. `ca_inicial` como dato autorado no es un hecho SRD directo y no se explica su derivación.

**Mínimo exigido:** definir `ca` desde la fuente (p. ej. CA base de la armadura del equipo
inicial con método documentado y `componentes` trazables) o declarar `ca_inicial` como
simplificación de R3 con procedencia explícita y R4 la recalcula. Prohibido cualquier valor no
respaldado por catálogo/fórmula SRD documentada.

---

## 3. Hallazgos

### F-1 · MODERATE · Doble verdad IDs vs display
- **Autoridad:** `AGENTS.md §15` (evitar doble verdad), `ARQUITECTURA §3`; adjudicación R3-A1.
- **PLAN:** Decisiones 2-3; Task 5 Step 2; Task 7.
- **Evidencia:** `herramientas/ficha.py:50-51,226-238` — los campos ID nuevos entran en
  `_CAMPOS_ACTUALIZABLES`, por lo que `ficha.actualizar` puede desincronizar ID y display.
- **Impacto:** ficha con `clase_id` divergente de `clase`; R4 mapea por ID y muestra por display;
  corrupción silenciosa de identidad.
- **Corrección mínima:** R3-A1 (validación compartida + tests de mismatch + legacy solo sin ID).

### F-2 · MODERATE · `competencias` activa mecánica R4
- **Autoridad:** `PLAN_FASES §R4.1`; `BACKLOG R4-01`; adjudicación R3-A3.
- **PLAN:** Decisión 5; Task 5 Step 3; BUG-BOUNDARY B-1.
- **Evidencia:** `exploracion.py:1237-1241` (`mod_competencia` sumado a la tirada).
- **Impacto:** R3 cambia resultados de tirada y valida mecánica de skills antes de R4-01.
- **Corrección mínima:** R3-A3 (diferir `competencias` a R4-01).

### F-3 · MODERATE · R3.5 selección activa incompleta
- **Autoridad:** `BACKLOG R3-05`; `PLAN_FASES §R3.5`; adjudicación R3-A4.
- **PLAN:** Decisión 6; Task 8 (`personaje.activo`); Open Question O-1.
- **Evidencia:** `commit.py:397-422`, `coordinador.py:1979-2002`; ningún writer de
  `personaje_activo_id`; el PLAN admite el diferimiento.
- **Impacto:** con N>1 no se puede elegir personaje; el invariante «N fichas, ≤1 activa» carece
  de operación de selección.
- **Corrección mínima:** R3-A4 (restringir a 1 personaje **o** selección por frontera R1-05).

### F-4 · MODERATE · Contradicción con la auditoría de familias mutantes (W5)
- **Autoridad:** `tests/test_auditoria_rutas_mutacion.py:1206-1260`; PLAN regla 5/6.
- **PLAN:** Regla 5 («ninguna edición de `tests/test_auditoria_rutas_mutacion.py`»), Task 8.
- **Evidencia:** `test_todas_las_factories_de_tools_mutantes_exigen_registro_de_eventos`
  descubre por convención toda factory `crear_tools_*` con parámetro `transiciones` y asevera
  `set(encontradas) == FAMILIAS_MUTANTES`. Añadir `crear_tools_personaje(..., transiciones=...)`
  la descubre y **falla** salvo que se añada a `FAMILIAS_MUTANTES` (`:106`-`FAMILIAS_MUTANTES`).
  El propio repo lo documenta para R1-03 («Edición segura: … solo fallaba el inventario»).
- **Impacto:** W5 no puede ponerse verde con la prohibición vigente; contradicción interna del
  PLAN.
- **Corrección mínima:** permitir en W5 añadir `crear_tools_personaje` al inventario
  `FAMILIAS_MUTANTES`; aclarar que I-A-8 aplica a las tablas de permisos
  (`_ESCRITORES_SIN_EVENTO`, `ESCRITORES_ESTADO_DE_CAMPAÑA`, `ALLOWLIST_ESCRITORES`), no al
  inventario de familias.

### F-5 · MODERATE · Planificadores de tools read-only ausentes (W5)
- **Autoridad:** D-W9-03; `planificadores_lectura.py` (docstring NK4.7-bis/NK4.7-quater).
- **PLAN:** Task 8 (solo menciona `crear_planificador_personaje_crear`); Task 9.
- **Evidencia:** `planificadores_lectura.py:34-51` (`TOOLS_LECTURA`) y
  `crear_registro_planificadores_lectura`: toda tool PUBLIC read-only necesita planificador; sin
  él, el turno durable no la planifica. `personaje.catalogo/proponer/validar/activo` no están.
- **Impacto:** tools read-only de R3 sin plan normativo; rechazo/fallo en el turno durable.
- **Corrección mínima:** añadir las cuatro tools a `TOOLS_LECTURA` y su test de pureza
  (fixture congelado, cero bytes alterados).

### F-6 · MODERATE · Contradicción de metadata de fuente (W1/W2)
- **Autoridad:** `.scratch/r3-plan/H2-FROZEN.md`; item 3 de la revisión.
- **PLAN:** Task 2 Step 3 (`Catalogo.fuente` a nivel de catálogo) vs Task 4 Step 1 («toda
  entrada tiene `fuente`»).
- **Evidencia:** la forma declarada en W1 no tiene `fuente` por entrada; el test de W2 sí lo
  exige. Contradicción literal.
- **Impacto:** W2 no puede pasar contra el esquema de W1; riesgo de sobreingeniería duplicando
  metadata.
- **Corrección mínima:** metadata de fuente **a nivel de catálogo** (única autoridad); el test de
  W2 valida `Catalogo.fuente` y que no haya entradas fuera del conjunto H2.

### F-7 · MODERATE · Generación de `personaje_id` sin especificar
- **Autoridad:** item 18 de la revisión; `AGENTS.md §19` (IDs).
- **PLAN:** Task 6 (`EleccionesPersonaje.personaje_id`), Task 8 (rechaza existente).
- **Evidencia:** el PLAN no define quién genera el id, ni colisión, ni estabilidad; el LLM
  podría aportarlo. Colisión/`mtime` como autoridad queda abierto.
- **Impacto:** ids inestables o colisiones; R4/R4.5 con selección ambigua.
- **Corrección mínima:** generar id determinista (slug estable del nombre + desambiguación) o
  exigir id estable del llamador con rechazo de colisión; nunca timestamp como autoridad.

### F-8 · LOW/MODERATE · `ca_inicial` sin respaldo de fuente claro
- **Autoridad:** R3-A6; item 32.
- **PLAN:** Decisión 4; Task 2/Task 4 (`ca_inicial`).
- **Evidencia:** el SRD describe equipo de inicio (armadura), no una CA por clase; `ca = ca_inicial`
  es un valor autorado, no un hecho directo.
- **Impacto:** posible mecánica R4 filtrada/simplificada sin procedencia.
- **Corrección mínima:** derivar CA del equipo de inicio con método documentado o declarar la
  simplificación con procedencia y sustitución R4 explícita.

### F-9 · LOW · G13 mal etiquetado
- **Autoridad:** item 36.
- **PLAN:** TEST-MAP-R3 (G13 «gate de `version_schema`»); Decisión 2.
- **Evidencia:** `esquemas/ficha.py` no tiene gate de versión y el PLAN no añade uno.
- **Impacto:** G13 se declara «cubierto» sin test; ambigüedad de trazabilidad.
- **Corrección mínima:** reetiquetar G13 como «sin bump; gate diferido a R4» y no como test.

### F-10 · LOW · `ProcedenciaMecanica` con DSL de `componentes`
- **Autoridad:** item 12; `AGENTS.md §15` (no campos sin lector/escritor hoy).
- **PLAN:** Task 5 Step 2.
- **Evidencia:** `componentes: dict[str,int]` sin consumidor R3 distinto de tests; generaliza para
  R4.
- **Impacto:** superficie especulativa.
- **Corrección mínima:** `fuente`+`metodo` por valor, sin `componentes`, salvo que R3 lo consuma.

### F-11 · LOW · W5 sobredimensionado
- **Autoridad:** items 46-48.
- **PLAN:** W5 (tools + planner + registro + binding + selección).
- **Evidencia:** además F-3/F-5 añaden trabajo a W5.
- **Impacto:** wave no bisectable y de revisión mezclada.
- **Corrección mínima:** dividir selección activa (R3-A4) y planificadores lectura (F-5) en waves
  propias.

---

## 4. Tabla de cierre

| Punto | Veredicto |
|---|---|
| H2 | FROZEN (sin issue) |
| R3-A1 | **A**; IDs canónicos, display derivado/validado; legacy solo sin ID |
| ID AUTHORITY | IDs de catálogo; display derivado; mismatch **falla**; validación compartida por todos los writers |
| R3-A2 | **A**; aditivo-opcional sin bump (precedente F5.7); desambiguación por presencia/ausencia |
| FICHA VERSION | se mantiene `version_schema = 1`; gate diferido; G13 reetiquetado |
| R3-A3 | **A**; R3 no activa competencias; B-1 íntegro en R4-01 |
| COMPETENCIAS | owner **R4-01** (campo + mecánica + IDs estables) |
| R3-A4 | **A**; selección sancionada o restricción a 1 personaje; sin writer directo de `M` |
| ACTIVE CHARACTER | `personaje_activo_id` vía COMMIT/coordinador o unicidad de ficha |
| R3-A5 | **A**; caster = identidad de clase, sin conjuros (R4.3/H3) |
| R3-A6 | valores iniciales deterministas y respaldados; `ca` corregida |
| LICENSE | **GAP** (metadata por entrada contradice el esquema; corregir F-6) |
| FAST FLOW | **GAP** (sin planificadores read-only, F-5) |
| FULL FLOW | SOUND (expone lo que R3 soporta; sin placeholders R4) |
| MARKDOWN | DERIVED / SOUND (patrón bitácora) |
| CAMPAIGN BINDING | SOUND (dispatch binding + carpeta); selección activa = GAP (F-3) |
| CARDINALITY | **GAP** (N sin selección, F-3) |
| G1-G14 | **GAP** (G13 sin gate; G9/G14 dependen de F-2/F-3) |
| R3/R4 | SEPARATED con **LEAK potencial** por competencias (F-2) y `ca_inicial` (F-8) |
| R3/R2 | INDEPENDENT (sin acoplamiento detectado) |
| WAVES | 8 → **REWORK** (W5 y auditoría; F-4/F-5/F-11) |

---

## 5. Veredicto

**REJECT PLAN.** 0 Critical, 8 Moderate, 3 Low. Los Moderates F-1/F-2/F-3 son adjudicaciones de
frontera sin resolver; F-4/F-5/F-6/F-7 son defectos internos verificables que impiden poner las
waves verdes.

No se han aplicado correcciones (modo REVIEW ONLY). El PLAN no se ejecuta hasta corregir al
menos F-1…F-7 y decidir R3-A1/A3/A4 con la evidencia de este documento.
