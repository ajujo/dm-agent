# VERIFICACION-SOL-W8 — Revisión adversarial de implementación (R3 Wave 8)

- **Rol:** reviewer adversarial de implementación · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco, sin fallback.
- **Modo:** REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 correcciones, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `443ecf8b27ddd65bb1800194526d4375c86b12ba` · `~/Lab/Workspace/dm-agent-r3-w8` · rama `r3-w8`.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `443ecf8b27ddd65bb1800194526d4375c86b12ba` (== base) ✅ |
| branch | `r3-w8` ✅ |
| staged | 0 ✅ |
| commit | ninguno ✅ |
| `PYTHONPATH=src`; `dm_agent.__file__` | `.../dm-agent-r3-w8/src/dm_agent/__init__.py` ✅ |
| diff real | `src/dm_agent/personaje/markdown.py` (nuevo), `tests/test_personaje_markdown.py` (nuevo) + evidencia |

## 1 — Contrato W8 (extracción literal)

Plan Task 11: crear `personaje/markdown.py` + `tests/test_personaje_markdown.py`;
`render_ficha_markdown()` determinista; `ruta_ficha_md` = `campañas/<id>/fichas_md/<pid>.md`;
`regenerar_ficha_md` idempotente/atómico; `detectar_ficha_md_divergente`; aislamiento por
campaña; `.md` no autoridad. **La extracción del implementador es exacta**; no hay paths ni API
inventados.

## 2 — Hallazgo

### F1 · MODERATE · La proyección persistida no la produce el flujo productivo (R3-04)

**Autoridad.**
- `docs/BACKLOG.md:263` — R3-04: «Trasfondo y ficha Markdown | **Persistidos y disponibles al
  DM** | R3-02 | AUTO | P0».
- `docs/PLAN_FASES.md` §R3 DoD: «El flujo rápido produce una ficha válida y **documentada** en
  pocos pasos».
- Plan R3 (líneas 24-25): la proyección «vive en `campañas/<id>/fichas_md/<pid>.md` y es
  derivada/regenerable».

**Hecho.** `regenerar_ficha_md`/`render_ficha_markdown` **no tienen ningún llamador productivo**
(`grep` en `src/dm_agent/` fuera de `personaje/markdown.py` ⇒ ninguno). Ni `personaje.crear`
(W6), ni `ficha.guardar`, ni `ficha.actualizar` (W3) referencian Markdown ni regeneran la
proyección.

**Reproducción** (real, `PYTHONPATH=src:.`): `personaje.crear` con elecciones válidas ⇒
`ficha persistida == ["thalindra"]`, pero `campañas/c/fichas_md/thalindra.md` **ABSENTE**.
Después `ficha.actualizar(historia=…)` ⇒ `ok=True`, el `.md` sigue **ausente** y
`detectar_ficha_md_divergente == True`.

**Esperado.** R3-04 exige la proyección persistida y disponible: tras la creación (y tras una
actualización autorizada que cambie un campo renderizado) el `.md` debe existir/actualizarse en
la ruta canónica. `regenerar_ficha_md` es una primitiva sin consumidor: un helper que nada llama
no es «disponible al DM».

**Impacto.** La proyección solo se genera si un test o un operador invoca manualmente
`regenerar_ficha_md`; el flujo productivo (crear/actualizar) deja siempre la documentación
ausente o desactualizada. `Ficha`/`M` permanecen seguros (no hay corrupción), pero R3-04 queda
incumplido.

**Deferral a W9: no es de autoridad.** El implementador afirma «W9 (conformance) decide la
integración», pero la W9 congelada (Task 12, conformance G6/G10/G11/G12 y Task 13, docs) **no
menciona Markdown ni `regenerar_ficha_md`**; W9 es conformance/docs, no puede ser la wave oculta
de integración de producto. La integración productiva pertenece a W8 (R3-04).

**Sensibilidad F mal ubicada.** El mutante F (`no-refresh` → 2F) solo prueba que
`regenerar_ficha_md` manual refresca (`test_regenerar_refresca_tras_cambio_de_ficha` llama al
helper). **No** protege el refresh productivo, porque no existe.

**Corrección mínima.** Enganchar `regenerar_ficha_md` a la(s) ruta(s) autorizada(s) de creación/
actualización de `Ficha` (tras el commit de la transición, con la proyección atómica existente),
sin alterar la semántica de `MutadorFicha`/R0-03 ni la autoridad de `M`; y añadir tests de
integración que creen/actualicen por la vía productiva y verifiquen el `.md` producido/refrescado.
Si el plan congelado pretendía realmente una proyección solo on-demand, debe decirlo el plan y no
el backlog; el DoD exige «persistidos».

### LOW

- **L1** · La proyección no incluye `procedencia`/`xp`/`condiciones`/`notas`; W8 no los exige
  (Task 11: IDs/atributos/HP/CA/equipo/historia). Sin impacto.
- **L2** · El detector devuelve `bool` (no un enum ausente/current/divergente/ilegible). La
  Task 11 solo nombra `detectar_ficha_md_divergente`; aceptable.

## 3 — Resto de verificaciones

| # | Punto | Resultado |
|---|---|---|
| 3/4 | `Ficha` v1 autoridad única; sin parser MD→`Ficha`; sin lectura del `.md` para mecánica/activo | ✅ |
| 5 | Determinismo: mismo `Ficha` ⇒ mismos bytes; sin reloj/uuid/locale | ✅ |
| 6 | Superficie exacta: ID, nombre, nivel, clase/especie/trasfondo (+`*_id`), atributos, HP actual/max, CA, competencia, inventario, historia | ✅ |
| 7 | Canónico: display + `(id)`; sin fuzzy/inferencia | ✅ |
| 8 | Legacy sin IDs: renderiza display libre; sin inferencia ni mutación | ✅ |
| 9 | `historia` exacta; vacío ⇒ «Sin historia registrada.» | ✅ |
| 10-13 | Atributos/CA/HP/competencia se **leen** de `Ficha`; sin fórmulas | ✅ |
| 14/15 | Inventario persistido; sin daño/peso/precio/propiedades; sin leak R4 | ✅ |
| 16 | Caster: identidad sin conjuros | ✅ |
| 17/18 | Path exacto; `_nombre_simple` valida campaña/personaje | ✅ |
| 19 | Aislamiento por campaña (rutas y bytes distintos) | ✅ |
| 20 | `regenerar_ficha_md` determinista/idempotente (0 `replace` si ya canónico) | ✅ |
| 21/22 | Escritura atómica (`actualizar_pending_atomico_durable`) | ✅ |
| 23/24 | Divergencia por bytes; no revierte autoridad ni muta `Ficha` | ✅ |
| 25-31 | Integración productiva create/update + disponibilidad DM + deferral | ❌ F1 |
| 33 | Sin prompt bloat | ✅ |
| 34/35 | Retry de create/update con Markdown | N/A (no hay hook); **parte de F1** |
| 36/37 | `seleccionar` no toca Markdown/`Ficha`; `M` única autoridad activa | ✅ |
| 38/39 | H2 4+4+4; sin prosa no-SRD | ✅ |
| 40 | `procedencia` omitida (no requerida) | ✅ |
| 41/42 | Texto especial estable; sin `None` filtrado | ✅ |
| 43 | Salida estable ante re-render | ✅ |
| 44-48 | Sens A (CA recalculada) 3F · B (ID inferido) 1F · C (no determinista) 5F · D (MD→autoridad) 1F · E (conjuros) 1F | ✅ RED |
| 49 | Sens F | **solo regeneración manual**, no update productivo (F1) |
| 50 | Sens G (corrupción) 1F | ✅ RED |
| 60 | Guard R1-05 W11 intacto; docstring rephrase legítima (`actualizar_pending_atomico_durable`, no `regenerar_bitacora`) | ✅ |

## 4 — Corridas, calidad y sensibilidad

| Suite | Resultado |
|---|---|
| W8 focal | **20 passed** |
| W7 focal | **24 passed** |
| Selector | **111 passed** |
| W6 | **48 passed** |
| W4 focal | **50 passed** |
| R1 recovery | **101 passed** |
| R2 | **138 passed** |
| Auditoría + coverage | **73 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **4074 passed** |

| Gate | Resultado |
|---|---|
| `ruff check` / `ruff format --check` | ✅ / ✅ 360 |
| `mypy src/dm_agent` | ✅ 113 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |

## 5 — Review table

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `…/dm-agent-r3-w8/src/dm_agent/__init__.py` |
| BASE | PASS |
| W8 CONTRACT | EXACT |
| MARKDOWN MODE | DERIVED+PERSISTED |
| AUTHORITATIVE DATA | Ficha v1 ONLY |
| SECOND AUTHORITY | NO |
| MD→FICHA | ABSENT |
| RENDERER | DETERMINISTIC |
| FIELD SURFACE | EXACT |
| CANONICAL | SOUND |
| LEGACY | SOUND |
| CA / HP / PROF | READ FROM Ficha |
| R4 LEAK | 0 |
| PATH | EXACT |
| CAMPAIGN ISOLATION | SOUND |
| REGENERATE | IDEMPOTENT |
| ATOMIC | SOUND |
| DIVERGENCE DETECTION | SOUND |
| CREATE PRODUCES MD | **NO — MODERATE** (R3-04 exige persistido) |
| UPDATE REFRESHES MD | **NO — MODERATE** |
| DM AVAILABILITY | **GAP** |
| W9 DEFERRAL | **GAP** (W9 es conformance/docs, no integración) |
| ACTIVE AUTHORITY | M ONLY |
| SELECT | NO MD MUTATION |
| H2 | 4+4+4 |
| NON-SRD | 0 |
| R1 GUARD | UNCHANGED |
| SENS A/B/C/D/E/G | RED |
| SENS F | **manual regeneration only** (no productivo) |
| W7 / W6 | NO REGRESSION |
| R2 | CLOSED / NO REGRESSION |
| FOCAL | 20 |
| FULL | 4074 |
| QUALITY | GREEN |
| STAGED | 0 |

## 6 — Veredicto

**R3-W8 SOL REVIEW — REJECT.**

- **0 Critical · 1 Moderate (F1).** 2 LOW.
- **F1 (MODERATE).** R3-04 exige que ficha+trasfondo Markdown queden **persistidos y disponibles
  al DM**, pero ninguna ruta productiva (create/update) produce ni refresca la proyección;
  `regenerar_ficha_md` no tiene consumidor y W9 (conformance/docs) no la engancha. La `Ficha`
  permanece íntegra y autoritativa (no Critical). La sensibilidad F solo cubre regeneración
  manual. **Corrección mínima:** enganchar `regenerar_ficha_md` a la creación/actualización
  autorizada (atómicamente, sin alterar R0-03 ni `M`) y probarlo por la vía productiva.

El renderer, el path, el aislamiento, la atomicidad, el detector de divergencia, la no-autoridad
del `.md`, la ausencia de recálculo mecánico y de leak R4 son sólidos. 0 Critical.

NO corrections made. Y PARA.
