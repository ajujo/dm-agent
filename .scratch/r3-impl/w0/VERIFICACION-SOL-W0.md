# VERIFICACION-SOL-W0 — Revisión adversarial de implementación (R3 Wave 0)

- **Rol:** reviewer adversarial de implementación · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco.
- **Base:** `f9fe0fc7be6321d3776109b08a1e8595e1f420a2` (`r3-w0`, `~/Lab/Workspace/dm-agent-r3-w0`).
- **Modo:** REVIEW ONLY. 0 modificaciones, 0 staging, 0 commit. Único artefacto creado: este fichero.
- **Objeto:** W0 «licencia + source gate»: `compendio/LICENSE`, `compendio/ATTRIBUTION.md`,
  `compendio/srd_5.2.1/README.md`, `tests/test_catalogo_licencia.py`, y su evidencia.

---

## 0. Preflight

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `f9fe0fc7be6321d3776109b08a1e8595e1f420a2` ✅ |
| `git branch --show-current` | `r3-w0` ✅ |
| staged | 0 ✅ |
| tracked modificado | 0 (`git diff` vacío) ✅ |
| untracked esperado | `.scratch/r3-impl/`, `.scratch/r3-plan/evidencia/`, `compendio/{LICENSE,ATTRIBUTION.md,srd_5.2.1/}`, `tests/test_catalogo_licencia.py` ✅ |
| `src/` edits | 0 ✅ |

Diff real = solo altas untracked W0 + evidencia. Sin cambios a ficheros tracked.

## 1. Método

Lectura completa del plan R3 (§Wave 0), `H2-FROZEN.md`, `PLAN-VERIFICATION-R3.md`,
`TEST-MAP-R3.md`, `RISK-MAP-R3.md`, `PLAN-CORRECTION-R3.md`, `BUG-BOUNDARY-R3-R4.md`,
`ACTIVE-CHARACTER-CONTRACT-R3.md`, `VERIFICACION-SOL-PLAN-R3-CLOSURE.md`,
`W0-CONTRACT.md`, `VERIFICACION-W0.md`. Inspección byte a byte de los artefactos y del
test. Verificación independiente de la procedencia del texto legal (descarga fresca de
la URL canónica y comparación binaria), de la sensibilidad con copias aisladas en `/tmp`,
y de los gates.

## 2. Veredicto por punto

### 2.1 Product src — **0 edits**
`git diff --name-only -- src` vacío. W0 no toca producto.

### 2.2 Contenido — **0 entradas de catálogo**
`compendio/srd_5.2.1/` contiene **solo** `README.md`. No hay `clases.json`,
`especies.json`, `trasfondos.json` ni hechos estructurados. W2 intacto.

### 2.3 H2 — **FROZEN, sin cambio silencioso**
Artefactos declaran SRD **5.2.1**, contexto D&D **5.5e**, licencia **CC-BY-4.0**,
fuente Wizards of the Coast / D&D Beyond. `srd_5.2.1/README.md` ancla explícitamente
la versión («no se actualiza en silencio a un SRD futuro»). Sin cambio de versión ni
licencia.

### 2.4 `compendio/LICENSE` — **SOUND**
- Cuerpo canónico **verbatim** y byte-idéntico a `https://creativecommons.org/licenses/by/4.0/legalcode.txt`
  (sha256 `9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411`, 18657 B).
- Fichero completo = **670 B de encabezado factual + 18657 B de cuerpo canónico
  exacto** = 19327 B. Verificado por comparación binaria: prefijo idéntico al
  encabezado y sufijo idéntico al canónico; `body_sha == canonical_sha`.
- El encabezado está **separado** del cuerpo (línea divisoria + «follows verbatim below
  this line») y aporta nombre + SPDX `CC-BY-4.0`, que el cuerpo canónico no contiene.
- **Clasificación honesta:** el *cuerpo legal* es verbatim, el *fichero* no es
  byte-idéntico al canónico por el encabezado. La terminología usada («código legal
  canónico verbatim», «precedido de un encabezado factual») es exacta, no sobreafirma.
- Fuente/licencia sin texto inventado ni versión recortada.

### 2.5 `compendio/ATTRIBUTION.md` — **SOUND**
Registra: ruleset 5.5e; SRD v5.2.1; versión `5.2.1`; fuente oficial Wizards of the
Coast / D&D Beyond; licencia `CC-BY-4.0`; texto legal y licencia canónica; SPDX; aviso
de atribución; alcance (solo built-in R3); frontera homebrew; política de idioma;
separación código Apache-2.0 / contenido CC-BY-4.0. Documenta el conjunto 4+4+4 con
IDs H2.

### 2.6 `compendio/srd_5.2.1/README.md` — **SOUND**
Define frontera de contenido (solo SRD 5.2.1; prohibido no-SRD), anclaje de versión,
alcance (no es copia del SRD: sin texto extenso/monstruos/conjuros) y qué materializa
W1/W2. No materializa nada.

### 2.7 Code vs content license — **SEPARATED**
`ATTRIBUTION.md` distingue explícitamente el código Apache-2.0 del contenido SRD
CC-BY-4.0 y declara las licencias independientes. `compendio/LICENSE` acota su alcance
a «SRD-derived content under `compendio/`», no al repo entero.

### 2.8 No full SRD — **CONFIRMED**
No se importó el documento SRD. Lo único extenso es el código legal de CC-BY-4.0
(requerido por el plan), no contenido reglamentario.

### 2.9 Política de idioma — **SOUND**
Documentada la preferencia por la versión oficial en español al materializar (W2); W0
no traduce ni materializa catálogo.

### 2.10 Source metadata boundary — **DEFERRED W1/W2**
Ni `LICENSE`/`ATTRIBUTION.md`/`srd README` crean metadata por entrada. `ATTRIBUTION.md`
declara que `Catalogo.fuente` a nivel de catálogo (`sistema`, `version`, `licencia`,
`atribucion`, `idioma`) es de W1/W2. Sin contradicción con F-6.

### 2.11 H2 set — **documentado, no materializado**
4 clases / 4 especies / 4 trasfondos listados en `ATTRIBUTION.md`; `srd_5.2.1/README.md`
cita «4 clases, 4 especies, 4 trasfondos». Sin registros estructurados.

### 2.12 Test gate — **SOUND (equivalente exacto al plan)**
Los 3 tests reproducen literalmente los asertos del plan W0 Step 1:
- LICENSE existe, no vacío, contiene `Creative Commons Attribution 4.0` y `CC-BY-4.0`;
- ATTRIBUTION contiene `SRD 5.2.1`, `Wizards of the Coast`, `CC-BY-4.0`;
- `srd_5.2.1/README.md` contiene `5.2.1` y `CC-BY-4.0`.
Aserto de montaje (`is_file`) explícito; sin `parametrize`/`xfail`/`skip`/`# noqa`/
`subprocess`/`warnings`. Rutas derivadas de `__file__`, nunca de `cwd`.

### 2.13 Self-fulfilling — **NO material issue (LOW residual)**
Es cierto que un texto arbitrario con el string `CC-BY-4.0` pasaría el test. Pero el
**plan W0 Step 1 define exactamente esos asertos de substring**; no exige hash ni
verificación estructural del cuerpo canónico. Y el artefacto **sí** contiene el cuerpo
canónico verbatim (comprobado). Por autoridad del plan, el gate es suficiente; exigir
hash-pinning sería requisito nuevo no congelado. Se registra como residual LOW, no
bloqueante.

### 2.14 G1 — **W0 portion CLOSED, sin overclaim**
W0 cierra la parte de licencia/fuente de R3-01. W1/W2 conservan catálogo estructurado y
`Catalogo.fuente`. `ATTRIBUTION.md` y `srd_5.2.1/README.md` lo dicen sin sobreafirmar.

### 2.15 Sensibilidad — **SOUND**
Copias aisladas en `/tmp/w0-sens/{ref,m1,m2,m3}` (fuera del repo). `ref` 3 passed;
`m1` (5.2.1→5.3.0) RED en el test de versión; `m2` (CC-BY-4.0→CC-BY-3.0) RED en el de
licencia; `m3` (Wizards of the Coast ausente) RED en el de atribución. Cada mutante
tumba su guarda: no es decorativo. Worktree intacto (0 staged, 0 tracked modificado).

### 2.16 RED genuino — **CONFIRMED**
La evidencia RED (`red-licencia.txt`) muestra los 3 fallos por **ausencia** de
artefactos (`falta el artefacto ...`), no por test roto. El test pasó a verde tras
crear los artefactos.

### 2.17 No Ficha / no competencias / no tools / no selección / no R2 — **CONFIRMED**
0 cambios en `src/`; por tanto 0 cambios en `Ficha`, 0 `personaje.*`, 0 COMMIT/`M`,
0 acoplamiento R2. B-1 sigue R4-01.

### 2.18 `compendio/README.md` — **no requerido por W0**
No editado. La lista de ficheros W0 del plan no lo incluye. Nota LOW: sigue diciendo
«Estado actual. Vacío.» y menciona «SRD 5.1 ... OGL 1.0a» (desactualizado vs H2). Es
limpieza documental fuera de W0; se registrará como residual para W2/W9, sin ser
defecto de esta wave.

### 2.19 Evidencia — **CONSISTENTE**
`.scratch/r3-impl/w0/{W0-CONTRACT.md,VERIFICACION-W0.md}` (tarea) y
`.scratch/r3-plan/evidencia/wave-0/*` (regla 2 del plan). No crean autoridad
contradictoria: son evidencia, no contrato.

### 2.20 Quality — **GREEN (scope normativo)**
- `ruff check src tests scripts` → ✅
- `ruff format --check src tests scripts` (scope Makefile) → ✅ (320 files)
- `python scripts/check_linea_base.py` → ✅
- `python scripts/check_perfil.py` → ✅
- `mypy` → N/A (0 `src/` tocado)

`ruff check .` y `ruff format --check .` **fallan**, pero **en el base**: el probe
tracked `.scratch/r1-06-impl/w7/probes/sonda_f1_m_legacy.py` (import/formato). Verificado
sobre `git archive HEAD` en `/tmp/w0-base-review` (sin ficheros W0): idéntico fallo. No
lo introduce W0; el gate oficial del Makefile para formato es `src tests scripts`. No se
imputa a W0.

### 2.21 Focal / Full — **3 / 3635**
`pytest -q tests/test_catalogo_licencia.py` → **3 passed**. `pytest -q` →
**3635 passed** (3632 base + 3 W0; aritmética confirmada: 3635−3=3632).

## 3. Hallazgos

**0 Critical. 0 Moderate.**

Residuales LOW (no bloqueantes):

- **L-1 (LOW)** · El test verifica los asertos de substring del plan, no la integridad
  estructural del cuerpo legal. El artefacto sí es verbatim; exigir hash sería requisito
  nuevo no congelado. Autoridad: PLAN W0 Step 1. Impacto: regresión futura no detectada
  por el test (sí detectable por revisión). No requiere corrección en W0.
- **L-2 (LOW)** · `compendio/README.md` desactualizado («Vacío» y «SRD 5.1 … OGL 1.0a»).
  Fuera de la lista W0 del plan y de H2 (5.2.1 / CC-BY-4.0). Impacto documental; recoger
  en W2/W9. No es scope creep de W0.
- **L-3 (LOW)** · `ruff check .`/`ruff format --check .` rojos por probe tracked del base,
  ajenos a W0. No imputable.

## 4. Tabla de cierre

| Punto | Veredicto |
|---|---|
| BASE | **PASS** (`f9fe0fc7…`, `r3-w0`, 0 staged) |
| SRC EDITS | **0** |
| LICENSE FILE | **SOUND** |
| CANONICAL BODY | **SOUND** (byte-idéntico al canónico, `9ba9550a…`) |
| ATTRIBUTION | **SOUND** |
| SOURCE README | **SOUND** |
| SRD | **5.2.1** |
| LICENSE | **CC-BY-4.0** |
| LANGUAGE | **SOUND** |
| CODE/CONTENT LICENSE | **SEPARATED** |
| CATALOG CONTENT | **0** |
| CATALOG SOURCE META | **DEFERRED W1/W2** |
| TEST GATE | **SOUND** |
| SELF-FULFILLING | **NO** (residual LOW L-1) |
| G1 W0 | **CLOSED** (W0 portion) |
| R2 COUPLING | **0** |
| FOCAL | **3 passed** |
| FULL | **3635 passed** |
| QUALITY | **GREEN** (scope normativo; L-3 global preexistente) |
| STAGED | **0** |

## 5. Veredicto

**R3-W0 SOL REVIEW — APPROVED**

- **0 Critical**
- **0 Moderate**
- **W0: LICENSE + SOURCE GATE — CLOSED**
- **H2: FROZEN**
- **SRD: 5.2.1**
- **LICENSE: CC-BY-4.0**
- **CATALOG CONTENT: 0**
- **PRODUCT SRC EDITS: 0**
- **G1: W0 PORTION CLOSED**
- **FOCAL: 3 passed**
- **FULL: 3635 passed**
- **QUALITY: GREEN** (normativo `src tests scripts`; rojos globales preexistentes del base)

READY TO COMMIT R3-W0.

No corrections made by reviewer.

Y PARA.
