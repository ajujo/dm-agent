# VERIFICACION-SOL-PLAN-R3-CLOSURE — Revisión adversarial de cierre del PLAN R3

- **Rol:** reviewer adversarial de cierre · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco
- **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` (`main`, R1 CLOSED/FROZEN)
- **Modo:** CLOSURE REVIEW ONLY. 0 ediciones de producto, 0 tests, 0 plan, 0 staging, 0 commit.
  Único artefacto creado: este fichero.
- **Objeto:** `doc/plans/2026-10-06-r3-generador-personajes-asistido.md` (corregido) +
  `.scratch/r3-plan/PLAN-CORRECTION-R3.md`, `ACTIVE-CHARACTER-CONTRACT-R3.md`,
  `H2-FROZEN.md`, `PLAN-VERIFICATION-R3.md`, `TEST-MAP-R3.md`, `RISK-MAP-R3.md`,
  `BUG-BOUNDARY-R3-R4.md`, y el RECON R3 completo.

---

## 0. Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` ✅ |
| `git branch --show-current` | `main` ✅ |
| staged | 0 ✅ |
| tracked modificado | 0 ✅ |
| R1 | cerrado/congelado, no reabierto ✅ |
| Inspección | lectura + sondas read-only contra el código real |

No se usó web. No se reabre H2. No se corrigen hallazgos (modo revisión de cierre).

## 1. Método

Lectura íntegra del plan corregido y de los seis artefactos de corrección. Cada afirmación
load-bearing se contrastó contra el código actual:

- `src/dm_agent/esquemas/ficha.py` (`extra="forbid"`, `version_schema=1`, sin gate).
- `src/dm_agent/herramientas/ficha.py` (`_CAMPOS_ACTUALIZABLES`, `guardar`/`actualizar`).
- `src/dm_agent/herramientas/exploracion.py` (`_es_competente`, `mod_competencia`).
- `src/dm_agent/estado/commit.py` (`derivar_ejes_vivos`, `recomponer_target`,
  `resolver_target_para_preflight`).
- `src/dm_agent/estado/coordinador.py` (`preparar_commit`, `recomponer_target`,
  `commit_unidad`, representación de `M`).
- `src/dm_agent/estado/reconciliacion.py` y `src/dm_agent/nucleo/turno_durable.py`
  (ciclo de recovery y COMMIT).
- `src/dm_agent/estado/validador_u.py` (`validar_U`, contenedoras puras, efectos).
- `src/dm_agent/esquemas/unidad.py` (`Operacion`, `EfectoPersistido`, `ToolInvocationPlan`).
- `src/dm_agent/herramientas/planificadores_lectura.py` (`TOOLS_LECTURA`, pureza).
- `tests/test_auditoria_rutas_mutacion.py` (`FAMILIAS_MUTANTES`, descubrimiento
  `crear_tools_*`, tablas de permisos).
- `tests/test_exploracion_tirada.py` (competencias latentes vía `MagicMock`).
- `docs/PLAN_FASES.md`, `docs/BACKLOG.md`, `docs/esquemas/ficha.md`,
  `.scratch/r3-recon/DECISION-H2.md`, `RECON-R3.md`.

## 2. Veredicto de cada finding

### F-1 · IDs canónicos vs display — **CLOSED**
- Decisión 3 del plan: `clase_id`/`especie_id`/`trasfondo_id` son la autoridad;
  `clase`/`raza`/`trasfondo` se derivan del catálogo. El validador compartido
  `personaje/identidad.py::validar_identidad_canonica(ficha, catalogo)` se aplica en
  `ficha.guardar`, `ficha.actualizar` y `personaje.crear` (W3 Task 5 Step 3; W6 Task 9).
- La evidencia original sigue siendo válida: `_CAMPOS_ACTUALIZABLES = set(Ficha.model_fields)
  - {"id","version_schema"}` (`herramientas/ficha.py:50-51`) haría mutables los IDs. El plan
  ahora obliga a que `actualizar` **derive** el display del catálogo al cambiar un `*_id`, y
  el validador rechaza la divergencia (mismatch `clase_id="wizard"`/`clase="Guerrero"` falla).
- Negativo exigido presente: mismatch en `guardar` y en `actualizar` (W3 Step 4), y el mismo
  validador en `personaje.crear`. No se persiste contradicción.

### F-2 · `competencias` activaba mecánica R4 — **CLOSED**
- W3 Task 5 Step 2: `Ficha` **NO** declara `competencias`. G14 pasa a ser la guarda de que
  `Ficha` la rechaza (`extra="forbid"`), no de mecánica activa.
- `exploracion.py:835-845/1221-1245` sigue leyendo por `getattr`; sin campo, `competente=False`
  y `mod_competencia=0`. R3 no cambia `exploracion.tirada_habilidad`.
- B-1 íntegro en R4-01 (campo + IDs + mecánica). No queda titularidad R3.

### F-3 · Selección activa incompleta — **CLOSED**
- Plan W7 + `ACTIVE-CHARACTER-CONTRACT-R3.md`: `personaje.seleccionar` (PUBLIC effectful) →
  planner puro que valida mismo campaña → COMMIT/coordinador → `M.personaje_activo_id`.
- `derivar_ejes_vivos` gana `personaje_seleccionado` de **máxima precedencia** (contract §3):
  selección > combate > predecesor > única ficha > `None`. Coincide con la precedencia que
  exige la revisión.
- Sin writer directo de `M`: la única escritura es `turno.confirmar` /
  `GestorTransiciones.guardar_estado_confirmado`. Contrato §2 y §4.
- Wrong-campaign fail-closed en planner (antes de APPLIED, contract §5). Recovery e
  idempotencia por R1-05 (`transicion_pendiente.json`/`turno_pendiente.json`), test W7.
- Autoridad única: `M.personaje_activo_id`; `personaje_seleccionado` es **fuente de derivación**
  desde la operación APPLIED de `U`, no estado durable nuevo. No hay doble autoridad.

### F-4 · Auditoría de familias mutantes (W5) — **CLOSED**
- Plan regla 6 + W6 Task 9: se **permite** añadir `crear_tools_personaje` a `FAMILIAS_MUTANTES`.
- Firma `crear_tools_personaje(gestor, registro_eventos, transiciones=None)` satisface el
  descubrimiento por convención (`tests/test_auditoria_rutas_mutacion.py:1206-1260`) y R8
  (registro obligatorio).
- I-A-8 se mantiene para `_ESCRITORES_SIN_EVENTO`, `ESCRITORES_ESTADO_DE_CAMPAÑA` y
  `ALLOWLIST_ESCRITORES`: no se amplían (plan regla 6/F-4.2). W7 no añade writer nuevo.

### F-5 · Planificadores read-only ausentes (W5) — **CLOSED**
- W5 Task 8 añade `personaje.catalogo`, `personaje.proponer`, `personaje.validar`,
  `personaje.obtener_activo` a `TOOLS_LECTURA` y a `crear_registro_planificadores_lectura`,
  con test de pureza (fixture congelado, 0 bytes alterados, sin eventos).
- Separación de nombres correcta: `obtener_activo` (lectura) vs `seleccionar` (W7, efecto).
- `personaje.proponer` no escribe borrador ni muta `Ficha` (pureza ≥ 0 bytes).

### F-6 · Contradicción de metadata de fuente — **CLOSED**
- W1 Task 2 y W2 Task 4: `Catalogo.fuente` es la **única** autoridad
  (`FuenteCatalogo {sistema, version, licencia, atribucion, idioma}`); las entradas **no**
  la duplican. El test de W2 valida `Catalogo.fuente` y el conjunto exacto H2.
- Elimina la contradicción literal (forma W1 sin `fuente` por entrada vs test W2 que la exigía).

### F-7 · Generación de `personaje_id` — **CLOSED**
- Algoritmo exacto (§“Algoritmo de `personaje_id`”): id explícito opcional validado por
  `^[a-z0-9_]{1,64}$`; si no, slug NFKD → sin diacríticos → `lower` → no-`[a-z0-9]`→`_` →
  colapso/recorte. Vacío ⇒ `nombre_no_derivable`. Colisión ⇒ `personaje_id_ocupado`
  (exige id alternativo, sin sufijo aleatorio, sin `mtime`/timestamp).
- Idempotencia explícita: reintento de publicación interrumpida por R0-03 (huella/dedupe);
  reintento de creación ya completada ⇒ `personaje_id_ocupado`. Distingue reintento del
  mismo efecto de una creación nueva independiente (punto 25 de la revisión).

### F-8 · `ca` sin respaldo de fuente — **CLOSED (creación-only)**
- §“Tabla de valores iniciales”: `hp_max = dado_golpe(clase) + mod(constitucion)` a nivel 1;
  `bonificador_competencia = 2`; `ca = ca_base_equipo + min(mod(destreza), tope_destreza) +
  escudo` (o `10 + mod(destreza)` sin armadura). `ca_base_equipo`/`tope_destreza`/`escudo`
  son datos del `PaqueteCreacion` derivados del equipo inicial SRD 5.2.1.
- Método estrecho y determinista, de un solo uso en creación, con `procedencia` `fuente`+
  `metodo` (sin DSL de componentes). R4-04 generaliza a todo el equipo. No se crea un
  `calcular_ca(equipment, ...)` genérico.

### F-9 · G13 mal etiquetado — **CLOSED**
- G13 reetiquetado: no-bump por presencia/ausencia; **sin** test de gate inexistente.
  Compatibilidad legacy cubierta con `test_ficha_v1_legacy_sin_ids_valida`. `Ficha` sigue
  en `version_schema = 1`.

### F-10 · `ProcedenciaMecanica` con DSL — **CLOSED**
- W3 Task 5 Step 2: `ProcedenciaValor {fuente, metodo}` por valor; sin `dict componentes`.
  R3 lo consume en tests de trazabilidad (W4) y no generaliza para R4.

### F-11 · W5 sobredimensionado — **CLOSED**
- 10 waves (W0…W9): W5 lectura, W6 creación, W7 selección, W8 Markdown, W9 conformance/docs.
  Separación de superficies de recovery (W6 vs W7) y de revisión.

## 3. Búsqueda activa de findings nuevos

| Búsqueda | Resultado |
|---|---|
| Dos autoridades de personaje activo | **No.** `M.personaje_activo_id` es la única durable; `personaje_seleccionado` es fuente de derivación desde `U` (contract §3/§4). |
| Reintento de creación no idempotente | **No.** R0-03 dedupe para publicación interrumpida; `personaje_id_ocupado` para creación ya completada; sin sufijo aleatorio. |
| Efecto de selección sin recovery en la misma wave | **No.** W7 incluye recovery/idempotencia R1-05 y test de interrupción. |
| Motor de CA filtrando R4 | **No.** Aritmética de creación únicamente, con `procedencia`; R4-04 generaliza. |
| Mismatch de display por la ruta de update | **No.** Validación compartida + derivación de display al cambiar `*_id`; mismatch falla. |
| Ficha legacy rota | **No.** Campos nuevos opcionales con default; IDs ausentes ⇒ free-text legacy permitido; Tyr (sin IDs) intacto. |
| Read tools que escriben | **No.** Las 4 read tools van a `TOOLS_LECTURA` con test de pureza (0 bytes). |
| R3/R2 acoplado | **No.** Los cambios R3 tocan R1-05 (W7, autorizado por R3-A4) y dominio propio; no hay acoplamiento a R2. |
| H2 alterado | **No.** Conjunto exacto frozen; test negativo (`paladin` fuera). |

## 4. Tabla de cierre

| Punto | Veredicto |
|---|---|
| F-1 | **CLOSED** |
| R3-A1 | **A** |
| ID AUTHORITY | **SOUND** (IDs canónicos; display derivado; mismatch falla; validación compartida) |
| LEGACY | **SOUND** (sin IDs ⇒ free-text; sin inferencia; Tyr intacto) |
| F-2 | **CLOSED** |
| COMPETENCIES | **R4-01** (sin leak en R3) |
| F-3 | **CLOSED** |
| R3-A4 | **A** |
| ACTIVE SELECTION | **SOUND** |
| ACTIVE AUTHORITY | **M.personaje_activo_id ONLY** (vía R1-05 COMMIT); `personaje_seleccionado` = fuente de derivación |
| F-4 | **CLOSED** |
| MUTATION AUDIT | **SOUND** (FAMILIAS_MUTANTES actualizable; tablas de permisos intactas) |
| F-5 | **CLOSED** |
| READ PLANNERS | **COMPLETE** |
| F-6 | **CLOSED** |
| SOURCE | **CATALOG LEVEL** |
| F-7 | **CLOSED** |
| ID CREATION | **SOUND** |
| CREATE RETRY | Publicación interrumpida ⇒ R0-03 (huella/dedupe); creación completada ⇒ `personaje_id_ocupado`; sin sobrescritura ni sufijo aleatorio |
| F-8 | **CLOSED** |
| R3-A6 | Source-backed determinista, creation-only (hp = dado de golpe + CON; prof = 2; CA = base de armadura + tope DEX + escudo, o 10+DEX); R4-04 recalcula |
| R3/R4 | **SEPARATED** |
| R3-A2 | **A** (v1, sin bump; presencia/ausencia) |
| R3-A5 | **A** (caster = identidad, sin conjuros) |
| F-9 | **CLOSED** |
| F-10 | **CLOSED** |
| F-11 | **CLOSED** |
| WAVES | **10 SOUND** |
| G1-G14 | **COVERED** |
| R3/R2 | **INDEPENDENT** |

## 5. Riesgos residuales (no bloqueantes, ya trazados)

1. **Representación exacta del intento de selección en R1-05.** El contrato fija que el
   coordinador deriva `personaje_seleccionado` de la operación APPLIED de `U`; la clase de
   efecto concreta (contenedora pura vs evento) se decide en W7. Cubierto por el test de
   recovery de W7 y por N1 del RISK-MAP. No es un vacío de autoridad (no hay segunda
   autoridad durable).
2. **Bullet de `nucleo/bucle.py` en la lista de ficheros W7.** Habla de “pasar
   `personaje_seleccionado` al COMMIT”, mientras el contrato dice que el coordinador lo
   deriva de `U`. Es una inconsistencia cosmética de la lista de ficheros: la autoridad es
   el contrato (`ACTIVE-CHARACTER-CONTRACT-R3.md`). No rompe recovery ni autoridad única.
3. **Elección del paquete de equipo inicial por clase.** W2 debe fijar de forma determinista
   la opción de equipo SRD por clase (p. ej. cota de malla vs cuero+arco) para que
   `ca_base_equipo`/`tope_destreza`/`escudo` sean unívocos. El método y la fuente están
   documentados; la materialización es de W2. No es leak mecánico (sin daño/tipo/peso).
4. **Orden de la firma `crear_tools_personaje` entre W5 y W6.** Si W5 introdujera la factory
   con `transiciones` antes de tocar `FAMILIAS_MUTANTES`, W5 no quedaría verde. El plan
   introduce la firma mutante en W6; basta con que W5 no la declare con `transiciones` (o
   que W6 haga la edición de inventario). Nota de ejecución, no defecto de diseño.

## 6. Veredicto

**R3 PLAN SOL CLOSURE REVIEW — APPROVED**

- **0 Critical**
- **0 Moderate**
- **F-1: CLOSED · F-2: CLOSED · F-3: CLOSED · F-4: CLOSED · F-5: CLOSED ·
  F-6: CLOSED · F-7: CLOSED · F-8: CLOSED**
- **F-9: CLOSED · F-10: CLOSED · F-11: CLOSED**
- **R3-A1: A · R3-A2: A · R3-A3: A · R3-A4: A · R3-A5: A**
- **R3-A6:** source-backed determinista (hp = dado de golpe + CON; prof = 2; CA = base de
  armadura + tope DEX + escudo, o 10+DEX), creation-only; R4-04 recalcula.
- **ACTIVE AUTHORITY:** `M.personaje_activo_id` vía R1-05 COMMIT.
- **COMPETENCIES:** R4-01.
- **CASTER:** IDENTITY ONLY.
- **CREATE RETRY:** publicación interrumpida ⇒ R0-03 (huella/dedupe); creación completada ⇒
  `personaje_id_ocupado`; sin sobrescritura ni sufijo aleatorio; retry del mismo efecto vs
  nueva creación distinguidos.
- **WAVES:** 10 (W0…W9).
- **G1-G14:** COVERED.
- **R3/R4:** SEPARATED.
- **R3/R2:** INDEPENDENT.

**READY TO FREEZE R3 PLAN.**

NO product edits. Y PARA.
