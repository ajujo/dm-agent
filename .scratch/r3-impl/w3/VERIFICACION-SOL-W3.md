# VERIFICACION-SOL-W3 — R3 W3 adversarial implementation review

- **Rol:** reviewer adversarial de implementación · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** REVIEW ONLY. 0 ediciones de producto, 0 tests, 0 staging, 0 commit. Único artefacto creado: este fichero.
- **Objeto:** R3 W3 «Ficha canónica: IDs, `historia`, `procedencia` + compatibilidad legacy» sobre base `c6ac7256d35b7148ff49f128ce0331489703cd1e`.
- **Worktree:** `~/Lab/Workspace/dm-agent-r3-w3` · rama `r3-w3`.

---

## 1 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `c6ac7256d35b7148ff49f128ce0331489703cd1e` ✅ |
| `git merge-base HEAD c6ac725…` | `c6ac7256…` (HEAD == base) ✅ |
| `git branch --show-current` | `r3-w3` ✅ |
| `git diff --cached` | vacío (**0 staged**) ✅ |
| Import provenance (`PYTHONPATH=src`) | `dm_agent.__file__` = `/home/ajujo/Lab/Workspace/dm-agent-r3-w3/src/dm_agent/__init__.py` ✅ |
| Sin `PYTHONPATH=src` | resuelve a `dm-agent-r3-w1` → toda corrida se hizo con `PYTHONPATH=src` ✅ |

Diff real (independiente del reporte Pi):

| ruta | estado | Δ |
|---|---|---|
| `src/dm_agent/esquemas/ficha.py` | modificado | +40 |
| `src/dm_agent/esquemas/__init__.py` | modificado | +10 |
| `src/dm_agent/herramientas/ficha.py` | modificado | +78 |
| `src/dm_agent/personaje/identidad.py` | nuevo | 61 líneas |
| `tests/test_esquemas_f3.py` | modificado | +65 (solo adiciones) |
| `tests/test_personaje_identidad.py` | nuevo | 16 tests |
| `.scratch/r3-impl/w3/`, `.scratch/r3-plan/evidencia/wave-3/` | evidencia untracked | — |

`compendio/`, `storage/`, `commit.py`, `coordinador.py`, `validador_u.py`, `bucle.py`, R2 (`guion`/`render`) y R1-05/R1-06 **no** cambian. 0 tests existentes debilitados.

## 2 — Método

Lectura íntegra de `doc/plans/2026-10-06-…-asistido.md` y de `.scratch/r3-plan/*` (H2-FROZEN, PLAN-VERIFICATION, TEST-MAP, RISK-MAP, PLAN-CORRECTION, BUG-BOUNDARY, ACTIVE-CHARACTER-CONTRACT, VERIFICACION-SOL-PLAN-CLOSURE). Cada afirmación load-bearing se contrastó contra el código real y con **sondas read-only fuera de los tests** (script en `/tmp`, `PYTHONPATH=src`): parcialidad de IDs, remoción de ID, update solo-display, atomicidad por bytes, catálogo indisponible legacy vs canónica, round-trip `historia`/`procedencia`, payload de evento y `competencias`. No se modificó ningún test.

## 3 — Autoridad de campos (R3 W3 Task 5)

Plan, Wave 3 Task 5 Step 2 (líneas 328–333) autoriza exactamente:

- `clase_id: str | None = None`, `especie_id: str | None = None`, `trasfondo_id: str | None = None`.
- `historia: str = ""`.
- `procedencia: ProcedenciaMecanica | None = None`.
- `ProcedenciaValor {fuente, metodo}`; `ProcedenciaMecanica {fuente, hp_max, ca, bonificador_competencia}` (F-10: sin `componentes`).
- `version_schema` sigue en 1; **NO** `competencias`.

La implementación coincide campo a campo. No se introdujo ningún campo de W4/W8 (ni `competencias`, ni hechizos, ni oro, ni rasgos). **AUTHORIZED.** Sin findings de scope.

## 4 — Adjudicaciones primarias

### R3-W3-A3 · Forma de `ProcedenciaMecanica` — **PASS (fuente top-level autorizada)**

El plan lista literalmente `ProcedenciaMecanica {fuente: str, hp_max, ca, bonificador_competencia: ProcedenciaValor}` (línea 331). El `fuente` top-level **no** es invención del implementador: está en el texto congelado. El `fuente` por valor (`ProcedenciaValor.fuente`) convive con él porque el plan también lo exige. **No hay duplicación no autorizada.** PASS.

### R3-W3-A1 · IDs parciales — **AUTORIZADO POR CAMPO**

El plan Step 3 (líneas 336–338) formula la regla por campo: «si `*_id` presente ⇒ el catálogo debe contenerlo y el display debe igualar `catalogo.nombre`; si `*_id` ausente ⇒ display legacy permitido». No exige los tres IDs juntos ni un flag «ficha nueva». Por tanto la canonicalidad es **por campo**. La implementación respeta esto: `validar_identidad_canonica` itera `PARES_IDENTIDAD` y salta los `None`. Sonda: `clase_id="wizard"` con `especie_id`/`trasfondo_id` ausentes y displays legacy libres valida. **Decisión: parcialidad permitida; cada par presente valida, cada par ausente queda legacy; sin inferencia cruzada.**

### R3-W3-A2 · Remoción de ID canónico — **decisión explícita**

Sonda reproducida: `ficha.actualizar(cambios={"clase_id": None})` sobre una ficha canónica `wizard/Mago` **devuelve `ok=True`** y persiste `clase_id=None, clase="Mago"`. Idem removiendo los tres IDs.

El plan **no nombra** la operación de remoción, pero **sí fija la semántica resultante**: la regla de identidad es una función del estado de presencia/ausencia, y el plan no declara los `*_id` inmutables (`_CAMPOS_ACTUALIZABLES = set(Ficha.model_fields) − {id, version_schema}` los incluye a propósito; el propio plan llama al flujo «completo y editable»). Remover el ID deja el campo **ausente**, y con el ID ausente el texto libre legacy es legítimo (Decisión 3 / Step 3). No se produce doble autoridad: en un mismo instante, o hay ID (autoridad) o no lo hay (display libre). No hay contradicción persistida ni corrupción cross-domain.

Por tanto **no es un Moderate**: la conducta es una consecuencia directa y consistente del modelo presencia/ausencia congelado, exige acción explícita del writer, y no rebaja la autoridad del ID mientras éste existe. Queda como **observación LOW no bloqueante**: la remoción no está pinneada por test y no se nombra en el plan; se recomienda fijar su contrato en W4/W9. **Decisión: la remoción devuelve el campo a legacy; sin doble verdad; no bloquea.**

## 5 — Verificación funcional (sondas y tests)

| # | Comprobación | Resultado |
|---|---|---|
| 4 | Tipos/defaults `clase_id`/`especie_id`/`trasfondo_id` = `str \| None = None` | SOUND |
| 5 | Ficha legacy v1 sin IDs, free-text, sin catálogo, sin inferencia, sin reescritura | VALID |
| 6 | Tyr legacy: `guardar`→`leer` no añade IDs ni auto-migra | `test_guardar_legacy_tyr_sin_ids_ok_y_sin_inferencia` + sonda |
| 7 | Autoridad semántica única `validar_identidad_canonica` | SOUND (única en `personaje/identidad.py`) |
| 8 | Nombres canónicos desde catálogo H2 cargado, sin mapa hardcodeado | SOUND (grep src: 0 mapas; solo docstring los menciona) |
| 9/10/11 | Pares `clase_id↔clase`, `especie_id↔raza`, `trasfondo_id↔trasfondo` | `wizard→Mago`, `halfling→Mediano`, `sage→Erudito`; mismatch falla |
| 12 | ID desconocido presente | fail-closed; no degrada a free-text |
| 13 | Parcial: cada par presente valida, ausente legacy | SOUND |
| 14 | Update solo-display con ID canónico | **falla** (`clase_id='wizard' exige clase='Mago'`), 0 persistencia |
| 15 | Update solo-ID | deriva `clase="Mago"` antes de persistir |
| 16 | Update ID+display correcto | `ok=True` |
| 17 | Update ID+display erróneo | falla, 0 persistencia |
| 18 | Atomicidad de `actualizar` fallido | bytes del JSON **idénticos** antes/después |
| 19 | Fidelidad del evento | `ficha_actualizada.datos.cambios = ["clase","clase_id"]` (incluye el display derivado) |
| 20 | Legacy no requiere catálogo | `guardar` legacy con `cargar_catalogo` forzado a `ErrorCatalogo` → `ok=True` |
| 21 | Canónica requiere catálogo | `guardar` con ID y catálogo caído → `ok=False` (`catálogo no disponible: …`) |
| 22 | `historia: str = ""`, data-only, sin Markdown W8 | SOUND (no existe `personaje/markdown.py`) |
| 24 | Sin DSL (`componentes`/árbol/parser) | SOUND (`extra="forbid"`; 0 `componentes` en producto) |
| 25 | Procedencia solo almacena, no calcula HP/CA/prof | SOUND (0 fórmulas en W3) |
| 26 | `competencias` rechazada | `ValidationError` por `extra="forbid"` |
| 27 | Sin hechizos/conjuros/slots | SOUND (0 campos) |
| 28 | H2 byte-unchanged, 4+4+4 | `compendio/` limpio; SHA-256 estables; IDs exactos |
| 29 | Low de armadura pesada sigue en W4 | sin fórmula CA en W3 |
| 30 | Sin `personaje.crear`, borrador, IDs generados, equipo | SOUND |
| 31 | Selección activa: 0 | sin cambios en `commit.py`/`coordinador.py`/`validador_u.py` |
| 32 | R2 coupling: 0 | sin ficheros `guion`/`render` en el diff |

## 6 — Tests, sensibilidad y calidad

- **Focal W3:** `pytest -q tests/test_esquemas_f3.py tests/test_tools_ficha.py tests/test_personaje_identidad.py` → **62 passed** (41 preexistentes + 21 nuevos: 5 en `test_esquemas_f3.py`, 16 en `test_personaje_identidad.py`).
- **W0:** 3 · **W1:** 38 · **W2:** 15.
- **R2 (guion):** 34 + 11 + 19 + 24 = **88 passed**.
- **Full:** `PYTHONPATH=src pytest -q` → **3797 passed** (5:00).
- **Calidad:** `ruff check src tests scripts` ✅ · `ruff format --check` ✅ (336) · `mypy src/dm_agent` ✅ (105) · `check_perfil` ✅ · `check_linea_base` ✅.

**Sensibilidad reportada (revisada, no re-ejecutada):** m1 mismatch 6F, m2 sin guardar-validator 2F, m3 sin derive/validate en update 4F, m4 inferencia legacy 1F, m5 bump 1→2 3F, m6 `competencias` 1F. Las guardas load-bearing están cubiertas por negativos reales. **Limitación de sensibilidad (LOW):** un mapa hardcodeado `wizard→Mago` en el validador **no** sería detectado — todos los tests usan el catálogo real, cuyos valores coinciden con cualquier mapa plausible. No existe tal mapa en el código, pero no hay negativo que lo impida.

**Cobertura de bordes (LOW):** no hay test para (a) remoción de ID a `None`, ni (b) catálogo indisponible (legacy OK vs canónica fail). Ambas conductas se verificaron por sonda read-only y son correctas; se recomienda añadir los dos tests en W4/W9.

## 7 — Observaciones LOW (no bloqueantes)

- **L1** `ProcedenciaValor.fuente/metodo` y `ProcedenciaMecanica.fuente` usan `CadenaNoVacia` donde el plan escribió `str`. Refuerza la semántica no-vacía (fuente/método vacíos son significativamente inválidos), no rechaza valores que el contrato deba permitir (ningún test/probe construye vacíos). LOW documental.
- **L2** Remoción de ID no pinneada por test (ver R3-W3-A2).
- **L3** Catálogo indisponible sin test (ver §6).
- **L4** Ausencia de negativo para mapa hardcodeado de catálogo.
- **L5** `ficha.validar` permanece solo-schema (el plan asigna la validación canónica a `guardar`/`actualizar`); documentado y consistente.

No hay ningún finding que degrade el invariante primario (ID autoridad / display derivado) ni la compatibilidad legacy.

## 8 — Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `/home/ajujo/Lab/Workspace/dm-agent-r3-w3/src/dm_agent/__init__.py` |
| BASE | PASS |
| FICHA VERSION | 1 |
| W3 FIELDS | AUTHORIZED |
| CANONICAL IDS | SOUND |
| DISPLAY DERIVATION | SOUND |
| SHARED VALIDATOR | SOUND |
| UNKNOWN IDS | FAIL-CLOSED |
| R3-W3-A1 PARTIAL IDS | Per-campo permitido; cada par presente valida, ausente queda legacy; sin inferencia cruzada |
| R3-W3-A2 ID REMOVAL | Devuelve el campo a legacy (modelo presencia/ausencia); sin doble verdad; LOW por no pinneado |
| DISPLAY-ONLY UPDATE | Falla fail-closed (no re-deriva); 0 persistencia |
| ID-ONLY UPDATE | SOUND (deriva display) |
| MISMATCH GUARDAR | SOUND (0 persistencia) |
| MISMATCH ACTUALIZAR | SOUND (0 persistencia) |
| ATOMIC FAILURE | SOUND (bytes idénticos) |
| EVENT FIDELITY | SOUND (`["clase","clase_id"]`) |
| LEGACY NO-IDS | VALID |
| LEGACY AUTO-MIGRATION | NONE |
| TYR | UNCHANGED |
| HISTORIA | AUTHORIZED (data-only, sin W8) |
| R3-W3-A3 PROCEDENCIA | PASS — `fuente` top-level autorizada en plan W3 Task 5 |
| PROCEDENCIA DSL | NONE |
| COMPETENCIAS | ABSENT (R4-01) |
| SPELLS | ABSENT |
| CREATION LOGIC | 0 |
| ACTIVE SELECTION | 0 |
| H2 | UNCHANGED |
| R2 COUPLING | 0 |
| W0 | 3 |
| W1 | 38 |
| W2 | 15 |
| W3 | 62 |
| R2 REGRESSION | 88 |
| FULL | 3797 |
| QUALITY | GREEN |
| STAGED | 0 |

## 9 — Veredicto

**R3-W3 SOL REVIEW — APPROVED**

0 Critical · 0 Moderate · 5 LOW no bloqueantes (L1–L5).

W3 campos canónicos, `historia` y `procedencia` están autorizados; la identidad se resuelve por un único validador compartido contra el catálogo H2; el display se deriva del catálogo cuando hay ID y el mismatch falla fail-closed con 0 persistencia; legacy v1 (Tyr) queda intacto, sin inferencia ni auto-migración; `version_schema` sigue en 1; H2 y R2 no se tocan; sin `competencias` (R4-01), sin hechizos, sin creación, sin selección activa. Calidad verde y suite completa 3797.

- FICHA VERSION: **1**
- CANONICAL IDS: **SOUND**
- DISPLAY: **CATALOG-DERIVED WHEN ID PRESENT**
- R3-W3-A1: **IDs parciales autorizados por campo**
- R3-W3-A2: **Remoción devuelve el campo a legacy; sin doble verdad (LOW por no pinneado)**
- R3-W3-A3: **`ProcedenciaMecanica.fuente` autorizada**
- SHARED VALIDATOR: **SOUND**
- LEGACY: **PRESERVED**
- AUTO-MIGRATION: **NONE**
- COMPETENCIAS: **R4-01**
- R3/R4: **SEPARATED**
- FOCAL: **62**
- FULL: **3797**
- QUALITY: **GREEN**

**READY TO COMMIT R3-W3.**

NO corrections made. Y PARA.
