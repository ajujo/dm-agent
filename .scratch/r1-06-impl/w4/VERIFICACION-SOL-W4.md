# VERIFICACIÓN SOL W4 — R1-06
## Reconciliación legacy clase B + integración de arranque

- **Rol:** Reviewer adversarial de W4.
- **Modelo:** GPT-5.6 Sol · thinking high.
- **Contexto:** fresco · sin fallback.
- **Modo:** REVIEW ONLY. 0 ediciones de producto, 0 ediciones de tests, 0 staging, 0 commits.
- **Base de implementación:** `c79b30fe25cef76de6f0b8843580a681f16734ba` (`main`, R1-06 W3 CLOSED).
- **Autoridad primaria:** PLAN R1-06 congelado `doc/plans/2026-10-01-r1-06-recuperacion-migracion-storage-legacy.md`
  (§7.2 `:402-410`, §8-W4 `:556-590`, §8-W6 `:619-638`, §5.7 `:280-320`) + `ADJUDICACION-R1-06.md` D2/D3/D6 +
  `PLAN-FREEZE-R1-06.md` + `LEGACY-MATRIX-R1-06.md` + `TEST-GAP-R1-06.md` + W4-CONTRACT + W2 Sol review +
  W3 Sol closure + autoridad heredada R1-05 (spec §4.2 `:286-302`, §20/§21 `:5100-5110`; kernel NK11.2 `:3358-3510`).

---

## 0 — PREFLIGHT

```
git rev-parse HEAD        -> c79b30fe25cef76de6f0b8843580a681f16734ba   ✅
git branch --show-current -> main                                        ✅
git diff --cached --stat  -> (vacío)                                     ✅ 0 staged
```

Diff real (tracked + untracked relevante):

```
 M src/dm_agent/nucleo/arranque.py
 M src/dm_agent/nucleo/bucle.py
?? tests/test_arranque_reconciliacion_r1_06.py
```

Sin `cli.py`, sin `migracion.py`/journal, sin `migracion_transforms.py`, sin retirada de fallbacks,
sin `persistencia/sesion.py`, sin W5/W6/W7. Sin `storage/` tocado.

---

## 1 — ADJUDICACIÓN OBLIGATORIA W4-A1

### 1.1 El conflicto, planteado en términos de autoridad

La implementación trata la clase B/L3 (los 4 storage reales) así:

```
admitir_unidad → DELEGADO_R1_06            (clase B: M ausente, storage pre-existente)
reconciliar_arranque → MIGRATION_REQUIRED  (13 campos load-bearing UNKNOWN)
arrancar(...) → EstadoArranque.READY       ← GAMEPLAY ADMITIDO
bucle._arranque_normativo → return         ← GAMEPLAY ADMITIDO
```

El implementer sostiene (W4-CONTRACT §8.1/§8.3, `VERIFICACION-W4.md` §10/§13) que **preservar FB-2 hasta
W6** obliga a preservar el **handoff de gameplay legacy completo**, y por tanto `MIGRATION_REQUIRED`
debe ser no bloqueante para la clase B.

La pregunta normativa es exactamente: ¿`MIGRATION_REQUIRED` es un diagnóstico informativo compatible con
gameplay, o un veredicto de **NO ADMISSION** hasta completar la migración/recovery?

### 1.2 Autoridad aplicable (literal)

**A. DoD específico de W4 (PLAN §8-W4 `:586-587`):**

> **DoD:** campaña clase B con todos los campos load-bearing demostrables arranca; sin ellos,
> **fail-closed**; R1-05 intacto.

La estructura es contrastiva: *con* los campos → `arranca`; *sin* ellos → `fail-closed`. El término
`arranca` (verbo de arranque del sistema) se opone a `fail-closed`, no a «no se publica M». Lo mismo en

**B. Salida de W4 (§8-W4 `:567`):**

> **Salida:** `EstadoArranque` con reconciliación o fail-closed; **nunca** un `M` vacío.

La salida es un `EstadoArranque` (`READY`/`BOOTSTRAPPED`/…), no un `DiagnosticoStorage`. El «fail-closed»
es un estado de arranque terminal, no un diagnóstico que conviva con gameplay.

**C. Invariante de orden de arranque (§8-W4 `:572-573`):**

> orden `R0-03 → admit U → recovery U (R1-05) → detección → adopción/backup/reconciliación →
> **M current o fail-closed → bitácora → bucle**

La bifurcación `M current o fail-closed` precede a `bitácora → bucle`. El camino `fail-closed` **no llega
a bitácora/bucle**: es un arranque abortado.

**D. Algoritmo (§8-W4 `:576-578`):**

> si `M` no deriva ⇒ **fail-closed accionable**.

**E. §7.2 (PLAN `:402-410`):**

> Mantiene la precedencia R1-04 (explícita > selector S1 > `campaña_activa` legacy) y `admitir_unidad`
> de R1-05. **Puede auto-reconciliar** únicamente casos inequívocos y seguros que cumplan D2. **En
> cualquier otro caso: `RECOVERY_REQUIRED`/`DELEGADO_R1_06` accionable.**

`DELEGADO_R1_06 accionable` es el resultado para los casos no-D2 (los 4 reales). «Accionable» es el
contrato de **UX de error** de arranque, no de gameplay.

**F. Autoridad R1-05 heredada (spec §20/§21 `:5104`, §12.4 `:2628-2630`; kernel NK11.2 `:3508`):**

> FATAL DE ARRANQUE | antes de que exista un REPL: … admisión de arranque | mensaje por stdout y
> `return 2`; cero escrituras; cero entrada al REPL | … `BOOTSTRAP_DELEGADO_A_R1_06` …
>
> `M` ausente: `BOOTSTRAP_REQUERIDO` (clase A storage) o `DELEGADO_R1_06` (clase B storage).
> **Nunca `NORMAL`/`TOOL`, nunca «seguir».**

Es decir: la autoridad R1-05 ya declara el veredicto de clase B como **fatal de arranque** (cero REPL),
y el veredicto `DELEGADO_R1_06` como «nunca NORMAL/TOOL/Nunca seguir». El `return` silencioso de la
baseline era precisamente la deuda que R1-06 debía resolver.

**G. DoD final R1.6 (`docs/PLAN_FASES.md:190-193`, citado en AUTORIDAD-R1-06 A0b):**

> «las campañas previas migran sin pérdida» / «siguen usables».

### 1.3 Por qué el DoD de W4 **no** exige preservar el handoff de gameplay

La regla de especificidad separa dos operaciones que la implementación confunde:

1. **FUENTE DE SELECCIÓN / resolución del campaign target** → `resolver_campaña` (R1-04). Aquí vive FB-2
   (`campaña_activa`). Su dueño de retirada es **W6** (§8-W6 `:619-638`: «`campaña_activa` ignorado»,
   «degradar `campaña_activa` a input sólo en migración»). W4 **no** la retira, y el producto, en efecto,
   la conserva (verificado: `test_legacy_fallback_campana_activa_se_preserva_hasta_w6`).

2. **ADMISIÓN del storage del target ya resuelto** → gate de arranque W4. El PLAN §8-W4 es titulado
   «integración de arranque» y su DoD es específicamente de admisión («arranca / fail-closed»).

El PLAN **no contiene ni una sola cláusula** que preserve el *handoff de gameplay* de la clase B hasta W6.
La palabra «handoff» no aparece en el PLAN; W6 sólo define la retirada de **fallbacks de selección**
(FB-1 `Sesion.ultima`, FB-2 `campaña_activa`), no de la admisión de storage. La retirada de FB-2 en W6 es,
literalmente, «sustituir el fallback por `M.sesion_id`/selector» (`:633`): selección, no admisión.

Por tanto, aplicar el DoD específico de W4 **no** es scope creep de W6: W4 sigue consumiendo FB-2 como
fuente de resolución y W6 sigue siendo el owner de su retirada. Lo único que W4 cambia es que, una vez
resuelto el target, un storage clase B/L3 sin los load-bearing fields **no es admitido a gameplay**.

La objeción del implementer («si W4 bloquea, retira FB-2») es exactamente la confusión que la regla de
especificidad prohíbe: «retirar el fallback» (selección) ≠ «bloquear gameplay de un target unsafe»
(admisión).

### 1.4 Sobre el DoD final y la bisectabilidad

- El DoD final R1.6 es obligación **del estado final de R1-06**, no de cada wave intermedia. El PLAN
  declara explícitamente «Cada wave es bisectable» (§11 `:711-715`) y permite que W5-W7 completen la
  migración. Un W4 que bloquea temporalmente la clase B insegura es un commit intermedio válido y verde,
  siempre que sus tests codifiquen la semántica correcta.
- No se usa el DoD final para forzar que W4 aislada mantenga jugabilidad. Hacerlo es precisamente el
  sesgo que el encargo prohíbe.
- Advertencia de frontera (no finding de W4, sino riesgo de PLAN): bajo la lectura A, las 4 campañas
  reales quedan bloqueadas al terminar W4 y ninguna wave W5-W7 publica `M` para L3 (§5.7: 13 `UNKNOWN`).
  El PLAN necesitará, en W5-W7 o en un acto administrativo, una vía explícita de continuidad. Eso es un
  **gap del PLAN**, no una licencia para que W4 haga pass-through violando su propio DoD.

### 1.5 Verificación de que la implementación codifica B (no A)

**Unidad (probe directo, fuera del repo, sobre fixture W0):**

```
admitir_unidad -> DELEGADO_R1_06 clase B
ARRANCAR -> READY => GAMEPLAY ADMITTED
W4 rec.estado: MIGRATION_REQUIRED bloqueantes: 13
```

**Storage real (read-only, 4 campañas):**

```
campana_bench_a  W1=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=YES bloqueantes=13
campana_demo     W1=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=YES bloqueantes=13
campana_qa_turno W1=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=YES bloqueantes=13
campana_tyr      W1=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=YES bloqueantes=13
fingerprint before == after  (49 ficheros, sha256 76a286bf…e5781)  UNTOUCHED
```

`GAMEPLAY_ADMITTED=YES` porque `arranque.arrancar` (`arranque.py:795-797`) y
`bucle._arranque_normativo` (`bucle.py:521-522`) convierten `MIGRATION_REQUIRED` en `return`.
Con 13/13 campos load-bearing UNKNOWN, el DoD manda `fail-closed`; el producto devuelve `READY`.

**Sensibilidad A (copia aislada en `/tmp`, repo intacto):** forzando que `MIGRATION_REQUIRED` falte
cerrado en ambos consumidores, se ponen **RED 6 tests** que codifican el pass-through:

```
FAILED tests/test_arranque_reconciliacion_r1_06.py::test_arrancar_l3_preserva_handoff_legacy_sin_fabricar_m
FAILED tests/test_arranque_reconciliacion_r1_06.py::test_bucle_target_registrado_sin_m_preserva_legacy_sin_m
FAILED tests/test_arranque_reconciliacion_r1_06.py::test_legacy_fallback_campana_activa_se_preserva_hasta_w6
FAILED tests/test_arranque_reconciliacion_r1_06.py::test_no_gameplay_before_gate_sin_u_sin_sesion
FAILED tests/test_arranque_reconciliacion_r1_06.py::test_selector_persistido_no_fabrica_m_ni_convierte_en_current
FAILED tests/test_arranque_precedencia.py::test_arrancar_delegado_no_escribe_m
```

Esto demuestra que los tests **fijan W4-A1=B sin autoridad de PLAN que lo respalde**. Especialmente
relevante: el propio W4-CONTRACT §17.1 (`:400-404`) **anticipaba A**: dice que en
`test_arrancar_delegado_no_escribe_m` «el veredicto pasa de `READY` silencioso a
`ErrorArranque`/`MIGRATION_REQUIRED` accionable» y ordena «Actualizar la aserción al contrato W4».
El producto no lo hizo y el contrato quedó internamente contradictorio (§8.3 dice preservar; §17.1 dice
fail-closed).

### 1.6 Semánticas exactas derivadas de autoridad

| concepto | clase física | veredicto R1-05 | W1 (base) | W3 evidence | W4 (autoridad) | comportamiento exigido |
|---|---|---|---|---|---|---|
| **clase B** | `M` ausente **y** cualquier artefacto autoritativo pre-existente (NO demostrablemente vacío) | `DELEGADO_R1_06` (nunca NORMAL/TOOL/seguir) | L3 (sin meta) / L4 / L5 según forma | 13/15 UNKNOWN ⇒ no `M` | **MIGRATION_REQUIRED** | **NO admisión a gameplay** |
| **L3** | sin `meta.json`, sin `M`, con historia | `DELEGADO_R1_06` | L3_LEGACY_SIN_META | 2/15 publicables, 13 UNKNOWN | MIGRATION_REQUIRED | fail-closed accionable |
| **MIGRATION_REQUIRED** | veredicto W4 | — | — | — | estado estructurado | **NO ADMISSION** hasta migración/recovery administrativa (con backup verificado) |
| **RECOVERY_REQUIRED** | R1-05 manda (U/recovery/prefijos) | fatal de arranque | — | — | estado estructurado | **NO ADMISSION**; recovery R1-05 primero |
| **DELEGADO_R1_06** | veredicto de `admitir_unidad` | «R1-05 no decide/migra; R1-06 es owner» | — | — | se consume en W4 | **no significa «permitir jugar»**; significa transferencia de ownership |
| **W6** | — | — | — | — | retira **FB-1/FB-2 selección** | **no** retira admisión de clase B (eso es W4) |

`MIGRATION_REQUIRED` **no** es un diagnóstico informativo: es un veredicto de no admisión. El propio
taxonomía del contrato (W4-CONTRACT §5) le asigna acción «fail-closed accionable
`migrar-storage --campaña <id>`» — que es exactamente lo que el producto **no** hace.

### 1.7 Veredicto

```
W4-A1 = A
```

**No** «ambas son razonables». La autoridad específica de W4 (DoD, Salida, Invariante, Algoritmo) y la
autoridad R1-05 heredada (fatal de arranque, «nunca seguir») mandan `fail-closed` para clase B sin
load-bearing fields. La implementación ejecuta la interpretación opuesta.

---

## 2 — FINDING

### W4-A1-M1 · MODERATE — `MIGRATION_REQUIRED` no bloquea la admisión de la clase B (semántica opuesta al PLAN)

- **Ubicación:**
  - `src/dm_agent/nucleo/arranque.py:787-797` — `arrancar()`: para `DELEGADO_R1_06`,
    `if MIGRATION_REQUIRED: return ResultadoArranque(READY, admision)`.
  - `src/dm_agent/nucleo/bucle.py:511-523` — `_arranque_normativo()`: para `DELEGADO_R1_06`,
    `if MIGRATION_REQUIRED: return` (construye la sesión y entra al bucle).
- **Contradice:** PLAN §8-W4 DoD `:586-587`, Salida `:567`, Invariante `:572-573`, Algoritmo `:576-578`;
  §7.2 `:409` (`DELEGADO_R1_06 accionable`); spec R1-05 §20/§21 `:5104` y kernel `:3508`.
- **Efecto:** las 4 campañas reales (L3, 13/13 campos UNKNOWN, `M` ausente) **entran a gameplay**,
  cuando el DoD manda fail-closed. `arrancar` devuelve `READY` y el bucle crea sesión.
- **Severidad:** MODERATE. No se demuestra corrupción/pérdida *nueva* (la ruta es el legado pre-existente,
  sin `M` que corromper, y R0-03 sigue gobernando transiciones), por lo que no escala a Critical según la
  tabla de severidad. Sí es semántica load-bearing opuesta al PLAN y un gate de seguridad que no gatea.
- **Naturaleza:** no es un bug de implementación aislado: es una **decisión de producto no adjudicada por
  el PLAN** (W4-A1) tomada por el implementer, reforzada por 6 tests que codifican la decisión sin
  autoridad.

### Corrección mínima exigida (no implementar en esta review)

1. En `arrancar()` y en `_arranque_normativo()`, tratar `EstadoReconciliacion.MIGRATION_REQUIRED` como
   **no admisión** (fatal de arranque con `motivo` accionable), igual que `RECOVERY_REQUIRED`/
   `UNDECIDABLE`/`CORRUPT`/`DELEGATE_W5`. Sólo `READY` (re-admisión física `ADMITIDO`) continúa.
2. **Preservar FB-2 como fuente de resolución**: no tocar `resolver_campaña` ni retirar
   `campaña_activa` (W6). El bloqueo es de **admisión**, no de selección.
3. **Actualizar los tests que confunden selección con admisión**: los 6 identificados en §1.5, incluido
   `tests/test_arranque_precedencia.py::test_arrancar_delegado_no_escribe_m` (ya previsto por
   W4-CONTRACT §17.1). La aserción correcta es fail-closed accionable con `M` ausente, no `READY`.
4. No adelantar W5/W6/W7 (journal, retirada de fallbacks, E2E). No es scope de W4.

---

## 3 — RESTO DE LA REVISIÓN (alcance ejecutado antes del STOP de la rama A)

Ejecutado para sustentar la adjudicación; no reabre el veredicto.

### 3.1 Diff / boundary
`arranque.py` (+269/-9), `bucle.py` (+29/-9), `tests/test_arranque_reconciliacion_r1_06.py`.
Sin W5/W6/W7, sin `cli.py`, sin journal, sin retirar fallbacks. **PASS boundary.**

### 3.2 Constructor gate / no-pre-gate-session
`reconciliar_arranque` se invoca dentro de `SesionInteractiva.__init__` → `_arranque_normativo`, antes de
`self.sesion = None` y de `nueva_sesion`/`continuar_ultima`. `reconciliar_arranque` es read-only
(0 escrituras; verificado en tests y probes de firma). **Pero** como para clase B devuelve `MIGRATION_REQUIRED`
y el bucle hace `return`, el CLI **sí** crea sesión y entra a gameplay: el gate no es load-bearing para la
clase B. Es el finding, no un PASS.

### 3.3 `U` pendiente (D6)
`reconciliar_arranque` revalida físicamente `ruta_u(...).exists() or is_symlink()` **primero**
(`arranque.py:585-593`) y devuelve `RECOVERY_REQUIRED`; para `DELEGADO_R1_06` ese estado es fatal.
W3 revalida además en el punto de mutación. **PASS** (preserva cierre W3 M-1).

### 3.4 Reutilización W2/W3
W4 consume `diagnosticar_storage` (W1) y `extraer_evidencia`/`adjudicar_campos`/`campos_bloqueantes`
(W3), sin duplicar reglas 15/15 ni publicar. No auto-invoca la adopción W2. **PASS** (no duplicación).
La no-admisión, en cambio, no se ejecuta (finding).

### 3.5 CURRENT / UNKNOWN / CONFLICT / CORRUPT / mixed
- CURRENT (`ADMITIDO`) arranca; test `test_arrancar_current_ready_byte_stable` verde.
- `unknown`/`CONFLICT` → `UNDECIDABLE` → fatal en ambos consumidores. **PASS**.
- `corrupto` → `CORRUPT` → fatal. **PASS**.
- `interrupted`/`mixed_schema` → `DELEGATE_W5` → fatal; sin journal ni matriz (W5 boundary). **PASS**.

### 3.6 D2 / no auto-reconciliación
`reconciliar_arranque` es read-only en todas las clases; no hay ruta que auto-reconcilie sin evidencia.
**PASS** (no fabrica `M`), pero el fail-closed de gameplay no se aplica (finding).

### 3.7 Target isolation / `--nueva` / `--continuar`
`test_target_explicito_a_unsafe_no_redirige_a_b_current` verde (target explícito no redirige).
`--nueva`/`--continuar` no saltan el gate para corrupt; para clase B el gate no bloquea (finding).
**Target isolation: PASS. `--nueva`/`--continuar` en clase B: FAIL (consecuencia del finding).**

### 3.8 Storage real
Sonda read-only: 4×L3, 13 bloqueantes, 0 meta/0 M/0 selector, 49 ficheros, `before == after`.
**UNTOUCHED. PASS.**

### 3.9 W5/W6/W7 boundary
Sin journal, sin matriz fase×artefacto, sin retirada de `campaña_activa`, sin conformance final.
**ABSENT. PASS.**

### 3.10 Gates (reales, árbol final)

| gate | resultado |
|---|---|
| W0 `test_backup_r1_06.py` | **23 passed** |
| W1 `test_migracion_deteccion_r1_06.py` | **38 passed** |
| W2 `test_migracion_r1_06.py` | **39 passed** |
| W3 `test_migracion_transforms_r1_06.py` | **44 passed** |
| W4 `test_arranque_reconciliacion_r1_06.py` | **21 passed** |
| guards `test_auditoria_rutas_mutacion.py` | **70 passed** |
| R1-05 crash (`test_commit_crash` + `test_e2e_crash_matrix`) | **33 passed** |
| full `pytest -q` | **3515 passed** (260.84 s) |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 312 files already formatted |
| `mypy src/dm_agent` | Success (96 files) |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |
| staged | **0** |

Verde no implica conformidad: los 21 tests W4 y el full suite pasan porque codifican W4-A1=B.

---

## 4 — CLOSURE TABLE

```
W4-A1:                          A (adjudicated)
AUTHORITY:                      RESOLVED (PLAN §8-W4 DoD/Salida/Invariante/Algoritmo + §7.2 + R1-05 §20/§21)
FB-2 RESOLUTION:                PRESERVED (resolver_campaña sigue usando campaña_activa; W6 owner)
FB-2 ADMISSION:                 NOT ENFORCED / VIOLATED (clase B/L3 sin fields pasa a gameplay)
CLASS B:                        DELEGADO_R1_06 → W4 MIGRATION_REQUIRED → REQUIRED: fail-closed; actual: READY
L3:                             REQUIRED: fail-closed (13/15 UNKNOWN); actual: READY / pass-through
MIGRATION_REQUIRED:             BLOCKING semantics (NO ADMISSION); actual: NON-BLOCKING (BUG)
RECOVERY_REQUIRED:              BLOCKING semantics; actual: BLOCKING (correct)
STARTUP GATE:                   LOAD-BEARING for CORRUPT/UNDECIDABLE/DELEGATE_W5/RECOVERY; GAP for class B
PRE-GATE WRITES:                gate in constructor before Sesion.crear (OK), but class B reaches session after gate
CURRENT:                        STARTABLE
UNKNOWN:                        FAIL-CLOSED
CONFLICT:                       FAIL-CLOSED
CORRUPT:                        FAIL-CLOSED
PENDING U:                      R1-05 FIRST (physical revalidation)
STALE DIAGNOSTIC:               SAFE (U revalidated physically; W1/W3 consumed)
W2:                             REUSED (entry point; no auto-adoption)
W3:                             REUSED (pure adjudication; no duplication)
W3-I1:                          A PRESERVED (W3 untouched)
TARGET ISOLATION:               PASS
--nueva:                        FAIL for class B (pass-through); PASS for corrupt
--continuar:                    FAIL for class B (pass-through); PASS for corrupt
REAL STORAGE:                   UNTOUCHED (49 files, fingerprint before==after)
W5:                             ABSENT
W6:                             ABSENT
W7:                             ABSENT
W0:                             23
W1:                             38
W2:                             39
W3:                             44
W4:                             21
FULL:                           3515
QUALITY:                        GREEN
STAGED:                         0
```

---

## 5 — VEREDICTO FINAL

```
R1-06 W4 SOL REVIEW
RECHAZADA

0 Critical
1 Moderate   (W4-A1-M1: MIGRATION_REQUIRED no bloquea clase B/L3 insegura)

W4-A1: A (ADJUDICATED)
FB-2 RESOLUTION: PRESERVED
FB-2 ADMISSION: VIOLATED

Corrección mínima: preservar FB-2 como target resolver
  y hacer que el gate W4 bloquee gameplay
  para clase B/L3 sin load-bearing evidence.
  Actualizar los 6 tests que confunden
  fallback selection con storage admission.

NO se corrige producto. NO se modifica tests.
NO se stagea. NO se commitea.

READY TO COMMIT W4: NO.
```

**Y PARA.**
