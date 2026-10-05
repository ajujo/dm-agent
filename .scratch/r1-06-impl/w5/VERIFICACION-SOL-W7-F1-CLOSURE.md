# VERIFICACIÓN SOL — W7-F1 M LEGACY ORCHESTRATION — CLOSURE REVIEW (R1-06)

> **Review adversarial final de la corrección W7-F1.** SÓLO review: no se corrige producto, no se
> modifican tests, no se modifica evidencia, no se stagea, no se commitea. Este documento es la
> **única** creación.
>
> Modelo: GPT-5.6 Sol · thinking high · contexto fresco · sin fallback.
> Base: `e389bbf6bc2410f0039503748312ddaf028fba71` (`main`, W0-W6 CLOSED AND COMMITTED).
> W7-A1 = **B** (FROZEN). Autoridad: PLAN R1-06 §5.7/§7.1/§8-W2/§8-W3/§8-W5/§9,
> AUTORIDAD A3/A3b/A4, LEGACY-MATRIX-R1-06, TEST-GAP-R1-06 (G3), W3/W5 Sol closures,
> W6 Sol review, W7-CONTRACT, W7-FINDING-F1, CONFORMANCE-MATRIX-R1-06, VERIFICACION-W7,
> CORRECCION-W7-F1-M-LEGACY, sondas pre/post-fix.

---

## VEREDICTO

```
R1-06 W7-F1 SOL CLOSURE REVIEW
APROBADA

0 Critical
0 Moderate
2 LOW (no bloqueantes)
W7-F1: CLOSED
```

**M legacy (L4/L5) es PRODUCTIVAMENTE ALCANZABLE** por el entry point administrativo real
(`dm-agent migrar-storage`, `migrar_campaña_legacy`, `reanudar_migracion`), reutilizando el
primitive W3 sin duplicar la lógica 15/15 ni la semántica de fronteras. `W3-I1=A` preservado.
`W7-A1=B` intacto. `W6` intacto. Storage real untouched.

---

## 0 — PREFLIGHT

```
git rev-parse HEAD        -> e389bbf6bc2410f0039503748312ddaf028fba71   ✔
git branch --show-current -> main                                        ✔
git diff --cached --name-only -> (vacío)                                 ✔ 0 staged
```

Diff real inventariado (working tree vs HEAD):

```
M src/dm_agent/estado/migracion.py
M src/dm_agent/estado/adopcion_legacy.py
M tests/test_migracion_r1_06.py
M tests/test_migracion_interrumpida_r1_06.py
?? scripts/r1_06/escenarios_w7.py                      (E2E nuevo, PLAN §8-W7)
?? .scratch/r1-06-impl/w5/CORRECCION-W7-F1-M-LEGACY.md (evidencia)
?? .scratch/r1-06-impl/w7/probes/sonda_f1_m_legacy.post.out (evidencia aditiva)
```

**W3 primitive sin cambios:** `git diff HEAD -- src/dm_agent/estado/migracion_transforms.py
src/dm_agent/estado/gestor.py` = **vacío**. Ningún path fuera del diff declarado. No hay
writer físico nuevo.

---

## 1 — ROOT CAUSE (CONFIRMED)

Predicado viejo (`git show HEAD:src/dm_agent/estado/migracion.py`):

```python
estado = _estado_m_fisico(...)
if estado is not EstadoArtefacto.PHYSICALLY_ABSENT:
    return estado                                  # <-- corta ANTES del transform
diagnostico = diagnosticar_storage(...)
if diagnostico.clase not in (L4_M_V1, L5_M_V2_LEGACY):
    return EstadoArtefacto.PHYSICALLY_ABSENT
transformar_estado_legacy(...)                     # <-- dead code
```

`diagnosticar_storage` (migracion_deteccion.py:365-368) asigna `L4` sólo con `version_m == 1` y
`L5` sólo con `version_m == 2` **leyendo un `estado_partida.json` presente**. Por tanto
`PHYSICALLY_ABSENT` y `clase ∈ {L4,L5}` son mutuamente excluyentes ⇒ rama transform inalcanzable.
**ROOT CAUSE CONFIRMED.** Evidencia pre-fix preservada
(`sonda_f1_m_legacy.out`): caso1 rc=2, caso2/caso3 rc=0 con `M.version=1`.

---

## 2 — NEW PREDICATE (derivado contra W3, no aprobado por forma)

`_resolver_m` nuevo (migracion.py:908-931):

```python
estado = _estado_m_fisico(raiz, campaign_id)
if estado in (PHYSICALLY_PRESENT_INVALID, AMBIGUOUS):
    return estado                                   # corrupto/ambiguo ⇒ fail-closed
try:
    diagnostico = diagnosticar_storage(raiz, campaign_id)
except ErrorDeteccion:
    return AMBIGUOUS
if diagnostico.clase not in (L4_M_V1, L5_M_V2_LEGACY):
    return estado                                   # current/sin-M ⇒ no-op
return _transformar_m_legacy(raiz, campaign_id, diagnostico, journal)
```

La rama productiva ya es alcanzable: `L4`/`L5` exigen `M` presente ⇒ `estado` es
`PRESENT_VALID` y **no** se devuelve temprano. `_transformar_m_legacy` conduce al owner W3.
**Correcto contra W3-CONTRACT §7/§8.**

---

## 3 — STATE ≠ CURRENT

La discriminación no es «presencia física» sino **clase**:

- `L1_CURRENT_CLEAN`/`L2_CURRENT_U` (v2 admitido) ⇒ `return estado` sin tocar W3.
- `L4` = `version_schema==1`; `L5` = `version_schema==2` con **las 7 fronteras `null`**
  (`_fronteras_todas_null`). Un `M` current válido no es L4/L5.

Probe independiente (spy, `/tmp`): clase forzada `L1` ⇒ `estado=PHYSICALLY_ABSENT`,
`w3_calls=[]`. **CURRENT no se reescribe.** `PRESENT_VALID` **no** se interpreta globalmente
como current.

---

## 4 — L4 AUTHORITY

LEGACY-MATRIX §2: `L4 = M v1`, `migrate? sí (001, forma)`, `schema final M v2`. PLAN §8-W3:
«`M` v1→v2 durable». W3-CONTRACT §3: los 7 campos conservados salen verbatim del payload v1; las
7 fronteras pasan a `FORMA_V2_NULL`. **L4 es transformable.** No se asume por nombre de test.

---

## 5 — L5 AUTHORITY (decisivo)

**W3-CONTRACT §7, literal:** «**`M` v2 existente y válido (L5):** `YA_ACTUAL` no-op; **no** se
reescribe.» W3 closure (`VERIFICACION-SOL-W3-CLOSURE` §4): `FORMA_V2_NULL = AUTHORIZED TRANSFORM
SEMANTICS`; cierra G3 con el primitive W3.

**Disposición exacta:** `L5` = forma v2 schema-válida ⇒ **NO transformable**, reconocida como
forma autorizada `FORMA_V2_NULL`, **sin rewrite**. La fila LEGACY-MATRIX «recover: sí
(reconciliación histórica R1-06)» describe la aspiración de reconciliación de fronteras, que el
W3 implementado y cerrado resuelve como `YA_ACTUAL` (no se inventa una semántica de fronteras que
W3 no define). La corrección lo conduce al owner W3 y no escribe. **Conforme.**

---

## 6/7 — SI L5 TRANSFORMABLE / NO-OP

No aplica transformación: authority dice no-op autorizado. Probe `test_w7f1_l5_v2_null_no_reescribe`
(product flow) + evidencia: bytes idénticos antes/después, 0 llamada a writer. **PASS.**

---

## 8 — W3 PRIMITIVE (REUSED)

`_transformar_m_legacy` importa y llama **`migracion_transforms.transformar_estado_legacy`**. No
reimplementa 15/15, fronteras, construcción de schema ni publicación. `migracion_transforms.py`
**0 cambios**. `test_w7f1_reutiliza_owner_w3` espía y exige exactamente 1 llamada. **REUSED.**

---

## 9 — W3-I1 = A

Sin inferencia histórica, sin journal como evidencia, sin defaults para UNKNOWN. La orquestación
sólo localiza la preimagen de backup (`leer_manifest_backup`) y delega. Sensibilidad S-L3
reproducida (abajo): meter `UNKNOWN` en `CLASES_PUBLICABLES` ⇒ 2 RED. **A PRESERVADO.**

---

## 10-13 — FLUJOS L4 via PRODUCTO

| caso | ruta | resultado | evidencia |
|---|---|---|---|
| **L4 fresh** (sin meta) | `cli.main(["migrar-storage","--campaña"])` | rc 0, `M` v2, meta, journal DONE, eventos byte-idénticos | `test_w7f1_l4_fresh_cli_transforma_m_v2` |
| **L4 adopted** (meta+journal DONE) | `migrar_campaña_legacy` | `ya_registrada=True`, `M` v2 | `test_w7f1_l4_meta_ya_adoptada_transforma_m_v2` |
| **L4 resume** (journal RECONCILIANDO) | `reanudar_migracion` | `M` v2, journal DONE | `test_w7f1_l4_resume_transforma_m_v2` |

**Entry point real** confirmado: ≥1 test entra por `cli.main` (no sólo `_resolver_m`).
Sonda post-fix re-ejecutada independientemente (abajo): los 3 casos dan `M.version=2`.

---

## 11/23/24 — BACKUP FIRST / REVERIFY

Fresh: `crear_backup` → `BACKUP_VERIFICADO` → adopción → `_transformar_m_legacy` (manifest del
journal, sin segundo backup). `test_w7f1_backup_antes_de_transformar` verifica por spy que en el
momento de invocar W3 el backup es VERIFIED/RESTORABLE. W3 re-verifica físicamente
(`_exigir_backup_verificado`). El path `ya` sin journal ⇒ **no transforma** (fail-closed, sin
preimagen). **PASS.**

---

## 14-21 — `--todas` / ENUMERATION

`enumerar_legacy` (migracion.py:208-232): shadow set exacto `{L3, L4, L5}`; excluye L0-L2
(current/fresh), L6-L9 (`unknown`/`mixed`/corrupt/`interrupted`). Sólo lo consume `cli.py`
(`--todas`/dry-run); **no** leak a runtime.

Probe independiente `--todas` con **L3 A / L4 B / registrada C / corrupta D**:

```
TODAS: rc=0 A_meta=True B_v=2 C_stable=True D_stable=True D_meta=False
```

Sin cross-contamination; corrupta no enumerada ⇒ fail-closed; registrada intacta.
**ENUMERATION = EXACT** (no «todas las dirs»).

Nota: `L3` sigue eligible para registro meta, sin fabricar `M` (probe `L3: meta=True
M_created=False`). `L4` transformable. `L5` enumerada y conducida a W3 (no-op) — comportamiento
confirmado empíricamente; ver LOW-1 (el test permanente no la cubre).

---

## 22/25/28/29/32 — EVENTOS, U, CORRUPT, AMBIGUOUS, WRONG-CAMPAIGN

- **Eventos:** `test_w7f1_l4_fresh_cli_transforma_m_v2` compara `eventos.jsonl` bytes
  antes/después. **Byte-idéntico.**
- **Pending U:** probe L4+U ⇒ `rc=2`, `M` bytes estables (v1), sin meta, sin W3. **U FIRST.**
- **Corrupt M:** probe/tests ⇒ rechazado en el gate de clase / early-return; **0 W3
  publication**; bytes estables.
- **Ambiguous:** `_resolver_m` devuelve `AMBIGUOUS` y `_asegurar_reconciliacion` **aborta** con
  `ErrorMigracionNoResumible`; sin fabricación.
- **Wrong campaign M:** probe `M` de `B` bajo `A` ⇒ `rc=0`, meta A, `M.version=1` **bytes
  estables** (W3 `_adjudicar_campana_id` ⇒ `CONFLICT` ⇒ `RECOVERY_REQUIRED` ⇒ no publicación).
  **Fail-closed.**

---

## 26/27 — CURRENT M

- `test_w7f1_current_presente_no_invoca_w3` (spy): clase `L1` ⇒ 0 llamadas a W3.
- Sensibilidad **S-current** reproducida en copia `/tmp/f1rev`: incluir `L1` en la clase que
  conduce a W3 ⇒ `test_w7f1_current_presente_no_invoca_w3` **RED**. El test muerde.

---

## 30/31 — L3 NO FABRICATION + S-L3

Probe L3 ⇒ meta adoptado, `M` **no** creado. Sensibilidad **S-L3** en copia: añadir `UNKNOWN` a
`CLASES_PUBLICABLES` (W3) ⇒ `test_l3_no_m_recovery_required` + `test_default_fabrication_never_used`
**RED (2)**.

---

## 33/36/37 — IDEMPOTENCIA, E-MLEG, RESTART

- `test_w7f1_l4_idempotente_segunda_pasada`: 2ª pasada `ya_registrada`, firma estable.
- **E-MLEG PASS**: flujo producto (fresh/adopted/resume) publica v2; sonda post-fix reproducida.
- **E-M5 PASS** (abajo).

---

## 34/35 — CRASH E-M5

`test_w7f1_hardkill_publicacion_m_legacy_resume` + `scripts/r1_06/escenarios_w7.py`:
`arrancar_escenario(..., crash_point="m_legacy_pre_publicacion")` mata al hijo justo **antes** del
writer W3 (`ctx.ready()` dentro del envoltorio de `escribir_estado_partida_por_texto`).
Post-kill: `M.version_schema==1` (v1 completo, sin parcial/hybrid) y journal `RECONCILIANDO`.
Resume: v2 exactly-once, journal `DONE`, segunda pasada estable. Boundary real de publicación.
**PASS.**

---

## 38 — G3

Primitive W3 PASS (`test_migracion_transforms_r1_06.py`, 44) + integración productiva PASS
(fresh/adopted/resume). **G3 CLOSED.**

---

## 39-42/44 — SCOPE / W6 / W7-A1

- `adopcion_legacy.py`: **único** cambio = ampliar el gate de clase a `L3/L4/L5`. Sin nueva
  semántica de migración, sin writer, sin defaults. `derivar_campaña`/`crear_en` ya eran
  agnósticos de clase. **SCOPE-CORRECT (admin-only).**
- `enumerar_legacy` sólo admin (`cli.py`); no startup/gameplay. **W6 INTACT (0 diff en
  `nucleo/`, `persistencia/sesion.py`, `resolucion_campana.py`).**
- No se toca `campaña_activa` ni el target de runtime. **W7-A1 = B PRESERVED.**

---

## 43/59 — W3/W5 OWNERSHIP

`migracion_transforms.py` 0 cambios (W3 single owner). W5 `migracion.py` journal sin rediseño;
F4 LOW **no** tocado (no se modifica `_asegurar_backup`/`_adj_tras_backup`). Sin fix oportunista.

---

## 45 — REAL STORAGE (UNTOUCHED)

```
git status storage/ config/  -> limpio
storage/campañas/*: 4 campañas (campana_bench_a, campana_demo, campana_qa_turno, campana_tyr)
M / meta / selector: 0
total ficheros: 49
```

Coincide con el baseline. **No se migró ninguna real.**

---

## 46 — EVIDENCIA HISTÓRICA W7 INTACTA

`W7-CONTRACT.md`, `W7-FINDING-F1`, `CONFORMANCE-MATRIX` y `VERIFICACION-W7` conservan el veredicto
**BLOCKED** original; el pre-fix `sonda_f1_m_legacy.out`/`.repro.out` siguen mostrando `M.version=1`.
`post.out` es evidencia **aditiva**.

---

## 47/48/49/50 — TEST QUALITY Y DELTA

- Sin `skip`/`xfail`/`raises(Exception)`/ensanchado de asserts; sin edición manual de `M` v2 (el
  flujo producto publica); los spies envuelven y **ejecutan** la función real donde importa.
- **W2 39 → 50 (+11)**: 11 tests `test_w7f1_*`; `test_w2a_rejects_non_l3` →
  `test_w2a_l4_adoptable_y_no_fabrica_m_incompleto` (reemplazo, net 0);
  `test_w2b_enumerar_legacy_solo_l3` → `..._incluye_l3_l4_l5` (renombrado, net 0).
- **W5 71 → 72 (+1)**: `test_w7f1_hardkill_publicacion_m_legacy_resume`.
- **Full 3585 → 3597 (+12)**. Sin borrado neto de tests.

---

## 51-55 — SENSITIVITIES (reproducidas en copia aislada `/tmp/f1rev`, repo intacto)

| id | mutación | resultado real |
|---|---|---|
| **S-F1** | restaurar predicado imposible (`estado is not ABSENT → return`) | **7 RED** (fresh, resume, idempotencia, owner-reuse, backup-first, `--todas`, hard-kill) — coincide con lo declarado |
| **S-current** | conducir `L1` a W3 | **1 RED** (`test_w7f1_current_presente_no_invoca_w3`) |
| **S-L3** | `UNKNOWN` en `CLASES_PUBLICABLES` | **2 RED** (`test_l3_no_m_recovery_required`, `test_default_fabrication_never_used`) |
| **S-U** | neutralizar `_exigir_sin_u_pendiente` | **3 RED** (incl. `test_pending_u_blocks`) |

Copias y sondas eliminadas; el repo real no se mutó.

---

## 56-64 — GATES (reales, árbol actual)

| gate | resultado |
|---|---|
| W0 `test_backup_r1_06.py` | **23** |
| W1 `test_migracion_deteccion_r1_06.py` | **38** |
| W2 `test_migracion_r1_06.py` | **50** |
| W3 `test_migracion_transforms_r1_06.py` | **44** |
| W4 `test_arranque_reconciliacion_r1_06.py` | **21** |
| W5 `test_migracion_interrumpida_r1_06.py` | **72** |
| W6 `test_retiro_fallbacks_r1_06.py` | **17** |
| R1-05 conformance `test_conformance_r1_05.py` | **128** (FROZEN) |
| R1-05 crash `test_commit_crash.py` + `test_e2e_crash_matrix.py` | **33** (FROZEN) |
| R1-05 guards `test_auditoria_guards_r1_05.py` + `test_auditoria_rutas_mutacion.py` | **95** (FROZEN) |
| **full `pytest -q`** | **3597 passed** (273.37 s) |

## 65 — QUALITY

```
ruff check src tests scripts              -> All checks passed!
ruff format --check src tests scripts     -> 317 files already formatted
mypy src/dm_agent                         -> Success: no issues found in 97 source files
python scripts/check_perfil.py            -> ✓ (rc 0)
python scripts/check_linea_base.py        -> ✓ (rc 0)
STAGED                                    -> 0
```

---

## FINDINGS

### Critical
Ninguno.

### Moderate
Ninguno.

### LOW (no bloqueantes, no corrigen el veredicto)

- **LOW-1 — `test_w2b_enumerar_legacy_incluye_l3_l4_l5` sobre-declara cobertura.**
  `tests/test_migracion_r1_06.py:629`. El nombre promete L3/L4/L5 pero el fixture sólo crea `A`
  (L3) y `L4` (L4); no genera ninguna `L5`, y el assert es `{"A","L4"}`. La enumeración de `L5`
  **sí funciona** (verificado empíricamente en esta review), pero no queda lockeada por test
  permanente. *Corrección mínima sugerida (no aplicada):* añadir un fixture L5 al test o ajustar
  el nombre. No afecta a ninguna propiedad load-bearing (W7-F1 es L4; L5 es no-op vía W3).
- **LOW-2 — L5 no reconcilia fronteras (residuo esperado de `W3-I1=A`).** `L5` conduce a `W3`
  `YA_ACTUAL`; la admisión posterior sigue en `RECOVERY_REQUIRED`. Es la salida autorizada por el
  W3 cerrado (`FORMA_V2_NULL`), no un defecto de W7-F1. Se registra por trazabilidad.
- **LOW-3 — propagación de `OSError` de `fsync_dir`** (residuo W3 `L-2`, pre-existente): un fallo
  de durabilidad puede dejar `M` v2 físico y elevar; comportamiento contractual de M-2. Fuera de
  W7-F1.

---

## CLOSURE TABLE

```
W7-F1:                    CLOSED
ROOT CAUSE:               CONFIRMED
L4 FRESH:                 PASS
L4 ADOPTED:               PASS
L4 RESUME:                PASS
L5 AUTHORITY:             M v2 schema-válido => YA_ACTUAL no-op (no transformable; no rewrite)
L5:                       PASS
W3 PRIMITIVE:             REUSED
W3-I1:                    A
CURRENT M:                NO REWRITE
CORRUPT M:                FAIL-CLOSED
AMBIGUOUS M:              FAIL-CLOSED
L3:                       NO FABRICATION
BACKUP FIRST:             PASS
PENDING U:                FIRST
JOURNAL:                  SOUND
E-MLEG:                   PASS
E-M5:                     PASS
G3:                       CLOSED
`--todas` ENUMERATION:    EXACT ({L3,L4,L5})
adopcion_legacy.py:       SCOPE-CORRECT
W6:                       INTACT
W7-A1:                    B PRESERVED
REAL STORAGE:             UNTOUCHED
W0:                       23
W1:                       38
W2:                       50
W3:                       44
W4:                       21
W5:                       72
W6:                       17
FULL:                     3597
QUALITY:                  GREEN
STAGED:                   0
```

---

## APPROVAL BAR

| condición | estado |
|---|---|
| 0 Critical | ✔ |
| 0 Moderate | ✔ |
| L4 reachable through real product flow | ✔ (CLI/admin + resume) |
| L5 semantics match W3 authority | ✔ (YA_ACTUAL no-op) |
| W3 primitive reused | ✔ |
| current M never rewritten | ✔ |
| corrupt/ambiguous fail closed | ✔ |
| L3 never fabricated | ✔ |
| backup first | ✔ |
| pending U first | ✔ |
| journal/recovery preserved | ✔ |
| E-MLEG PASS | ✔ |
| E-M5 PASS | ✔ |
| G3 closed | ✔ |
| `--todas` enumeration exact | ✔ |
| `adopcion_legacy` diff strictly administrative | ✔ |
| W6 intact | ✔ |
| W7-A1=B intact | ✔ |
| real storage untouched | ✔ |
| full green | ✔ (3597) |
| quality green | ✔ |

**Todos los criterios satisfechos.**

---

## DECLARACIÓN

```
R1-06
W7-F1 SOL CLOSURE REVIEW
APROBADA

0 Critical
0 Moderate

W7-F1:          CLOSED
OWNER:          W2/W5
ROOT CAUSE:     CONFIRMED
L4 FRESH:       PASS
L4 ADOPTED:     PASS
L4 RESUME:      PASS
L5:             YA_ACTUAL no-op (no rewrite; no transformable per W3)
M LEGACY:       PRODUCTIVELY REACHABLE
W3 PRIMITIVE:   REUSED
W3-I1:          A PRESERVED
CURRENT M:      NO REWRITE
CORRUPT M:      FAIL-CLOSED
AMBIGUOUS M:    FAIL-CLOSED
L3:             NO FABRICATION
BACKUP:         FIRST
PENDING U:      R1-05 FIRST
E-MLEG:         PASS
E-M5:           PASS
G3:             CLOSED
--todas:        EXACT
adopcion_legacy.py: ADMIN-ONLY
W5:             INTACT
W6:             INTACT
W7-A1:          B FROZEN
REAL STORAGE:   UNTOUCHED
FULL:           3597
QUALITY:        GREEN
```

READY TO COMMIT W7-F1 OWNER CORRECTION.

NO product edits. NO test edits. NO evidence edits. NO staging. NO commit. Y PARA.
