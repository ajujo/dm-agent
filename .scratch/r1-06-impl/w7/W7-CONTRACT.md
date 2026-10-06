# W7-CONTRACT — E2E crash matrix + conformance final (R1-06)

> **Extracción literal** del PLAN R1-06 congelado
> (`doc/plans/2026-10-01-r1-06-recuperacion-migracion-storage-legacy.md`, §8-W7:642-664,
> §5.7, §9, §10), de `PLAN-FREEZE-R1-06.md`, `ADJUDICACION-R1-06.md`, `AUTORIDAD-R1-06.md`,
> `LEGACY-MATRIX-R1-06.md`, `TEST-GAP-R1-06.md`, de `docs/PLAN_FASES.md:188-193` (DoD R1.6) y
> de los cierres Sol W0-W6. **No crea autoridad nueva.** Donde el prompt de wave y el PLAN
> difieran, **gana el PLAN** y la discrepancia se registra en §10.
>
> Base de implementación: `e389bbf6bc2410f0039503748312ddaf028fba71`
> (R1-06 W6 CLOSED AND COMMITTED, `main`). R1-05 **FROZEN**.

---

## 1. W7 scope (literal, PLAN §8-W7:642-664)

- **ID:** W7.
- **Objetivo:** matriz E2E de storage/recovery y conformidad R1-06.
- **Authority:** spec R1-05 `:5121-5125`; AGENTS §4; `scripts/r1_05/crash_harness.py`.
- **Entrada:** todos los caminos.
- **Salida:** suite E2E + `test_conformance_r1_06.py`.
- **Owner modules:** `tests/`, `scripts/r1_06/`.
- **New files:** `tests/test_e2e_r1_06.py`, `tests/test_conformance_r1_06.py`, `scripts/r1_06/`.
- **Modified files:** **ninguno productivo**.
- **Algoritmo:** N/A (tests).
- **DoD:** matriz n/n; full suite verde; quality verde.
- **Dependencies:** W0-W6.
- **Non-goals:** no implementa producto nuevo.

### 1.1 Tests E2E exigidos (literal)

> L3→current; fresh; current clean; pending U; M legacy; corrupt fail-closed; interrupted
> resume; second restart; wrong campaign; isolation; backup verified/restorable/ENOSPC;
> fallbacks retirados; startup usable; **C-1: registro legacy no añade eventos**; **M-1:
> varias campañas migradas por identidad explícita**; **M-2: campo `M` `UNKNOWN` ⇒
> fail-closed**; **M-3: contradicción de selector**; **M-4: hash/restore/ENOSPC**; **M-5:
> crash-safe M migration**; **M-6: physical write before journal update**.

### 1.2 Negative tests y sensitivity (literal)

> Negative tests: doble migración, fabricación, mtime selection, evento apendado.
> Sensitivity: por cada propiedad load-bearing.

### 1.3 Real-storage obligations

- El PLAN §8-W7 no muta storage real; W2/W3/W5 se probaron sobre fixtures y copies. R1-06 se
  cierra sin tocar `storage/` (§16 AGENTS; PLAN §6; `W6-CONTRACT §4.9`).
- Baseline real read-only: 49 ficheros, 4× **L3**, 0 `meta.json`, 0 `M`, 0 selector, 0 journal,
  0 `U` pendiente, `config/proyecto.json` con `campaña_activa="campana_demo"`.
- W7 **no** migra las 4 reales. Ninguna evidencia W7 puede afirmar que lo hizo.

### 1.4 Migration-success / fail-closed obligations

- **Success:** `meta.json` adoptado (W2), `journal DONE` (W5), `eventos.jsonl` byte-idéntico
  (C-1), backup VERIFIED retenido (D5), idempotencia multi-fichero.
- **`M`:** publicación all-or-nothing (W3-I1=A); L3 ⇒ **nunca** `M`; `M` v1 ⇒ forma v2
  (`FORMA_V2_NULL`) publicable pero `RECOVERY_REQUIRED` en admisión.
- **Fail-closed:** `U` pendiente precede a migración (D6); backup no VERIFIED ⇒ 0 mutación;
  mix/unknown/frontera `UNKNOWN` ⇒ `UNDECIDABLE`/`RECOVERY_REQUIRED`; sin reparación automática.

### 1.5 E2E matrix (mapeada a casos del §1.1)

| fila | caso PLAN | tipo |
|---|---|---|
| E-L3 | L3→current (registro) + C-1 + startup `MIGRATION_REQUIRED` | producto + CLI |
| E-FRESH | fresh bootstrap | producto |
| E-CLEAN | current clean | producto |
| E-U | pending U precede migración | producto |
| E-MLEG | M legacy v1→v2 forma | producto + CLI |
| E-CORRUPT | corrupt fail-closed | producto |
| E-RESUME | interrupted resume | hard-kill |
| E-RESTART2 | second restart | producto |
| E-WRONG | wrong campaign | producto |
| E-ISO | isolation cross-campaign | producto |
| E-BACKUP | backup verified/restorable/ENOSPC | producto |
| E-FB | fallbacks retirados | producto |
| E-STARTUP | startup usable / fail-closed accionable | producto |
| E-M2 | campo `M` UNKNOWN ⇒ fail-closed | producto |
| E-M3 | contradicción de selector S2/S3 | producto |
| E-M5 | crash-safe M migration | hard-kill |
| E-M6 | physical write before journal | hard-kill |

### 1.6 Conformance matrix (G1-G13 → owner, PLAN §9)

| gap | owner | prueba final |
|---|---|---|
| G1 registro L3 | W2 | `eventos.jsonl` inmutable + `meta.json` adoptado |
| G2 backup reusable | W0 | manifest VERIFIED + restore a temp + ENOSPC |
| G3 reconciliación L4/L5 | W3 | tabla de evidencia + fail-closed |
| G4 reconciliación clase B | W4 | `M` reconciliado o fail-closed (sin vacío) |
| G5 E2E recuperación producto | W7 | kill → continue exact |
| G6 retirada `Sesion.ultima` | W6 | sin `mtime` en current |
| G7 retirada `campaña_activa` | W6 | selector S1 gana; legacy no sobreescribe |
| G8 migración interrumpida | W5 | resume exactly once + mixed-schema |
| G9 aislamiento cross-campaña | W2/W5 | per-campaign state + selector aislado |
| G10 consumo/restore backups | W0 | verificado/restaurable |
| G11 marcador/versión migrada | W2/W5 | idempotencia multi-fichero |
| G12 `meta.json` corrupto | W3/W6 | reparación/fail-closed |
| G13 política/UX reanudación | W2/W4/W7 | entry point + mensaje + acción |

---

## 2. W7-A1 — adjudicación obligatoria (FROZEN: **B**)

### 2.1 Tensión literal

- **DoD R1.6** (`docs/PLAN_FASES.md:191-193`, AUTORIDAD A0b): «las campañas previas migran
  sin pérdida».
- **Realidad real** (`ADJUDICACION-R1-06 §0`; `LEGACY-MATRIX §2`): las 4 campañas
  (`campana_bench_a`, `campana_demo`, `campana_qa_turno`, `campana_tyr`) son **L3** (sin
  `meta.json`, sin `M`, con historia sin prueba de fronteras).
- **W3-I1=A / §5.7:** L3 ⇒ los 13 required load-bearing son `UNKNOWN`; **nunca** se crea `M`;
  `UNKNOWN required ⇒ no M`; prohibido fabricar con defaults/`null`/`mtime`/`Sesion.ultima`.
- **W4-A1=A:** `MIGRATION_REQUIRED` blocking; `0 writes` en arranque.
- **W6-A1=B:** retirada del runtime legacy; `campaña_activa` sólo evidencia.

### 2.2 Autoridad decisiva (literal)

- **PLAN §1** (`:33`): «"Migrar" = **adquirir metadata current (registro) y, cuando la
  evidencia lo permita, un `M` reconciliado**; nunca fabricar historia».
- **PLAN §5.7** (`:317-327`): «**Salida L3 (all-or-nothing).** Para las 4 campañas reales, uno
  o más campos required son `UNKNOWN` ⇒ **NO** se publica `EstadoPartida` current; la salida es
  `RECOVERY_REQUIRED`/`UNDECIDABLE` con motivo accionable. **La adopción de `meta.json` (W2) sí
  ocurre; el `M` no.** No existe tercera opción «M parcial».»
- **PLAN §8-W3**: «M PUBLICATION IS ALL-OR-NOTHING AT SEMANTIC LEVEL … Cualquier `UNKNOWN`
  required ⇒ no `M`.»
- **AUTORIDAD A5**: «**No** reconciliación automática en arranque … automatizarla sería
  "fabricar CLEAN"».
- **AUTORIDAD §4.1**: «el caso real es registro de campaña + bootstrap/reconciliación de
  historia sin `M`».
- **W3-I1=A FROZEN** (W3 closure: «W3-I1 = A PRESERVADO · `FORMA_V2_NULL` = AUTHORIZED
  TRANSFORM SEMANTICS · L3 fail-closed»).

### 2.3 Adjudicación

**W7-A1 = B.**

El DoD «las campañas previas **migran sin pérdida**» se satisface con la definición de
*migración* del propio PLAN §1: registro administrativo (`meta.json`) sin pérdida + `M`
**sólo cuando la evidencia lo permita**. Para historias load-bearing **demostrables** el
resultado puede llegar a `M`; para las L3 reales, con los 13 campos `UNKNOWN`, el resultado
conforme es **`meta.json` adoptado + fail-closed accionable** (`MIGRATION_REQUIRED`), sin
inventar historia. «Sin pérdida» = **0 pérdida de bytes** (backup VERIFIED + `eventos.jsonl`
byte-idéntico), **no** obligación de jugabilidad cuando la evidencia es insuficiente.

**Consecuencia:** no hay contradicción con W3-I1=A/W4-A1=A. R1-06 puede cerrarse. El PLAN
**anticipa** este resultado (§5.7 «Salida L3»). No procede `BLOCKER-W7-PLAN-GAP-L3.md`.
**Implementación W7 puede proceder.**

### 2.4 Qué NO implica B

- No autoriza defaults/null fabricados para «rescatarlas».
- No autoriza tocar W3/W4/W5/W6.
- No convierte el fail-closed en un fallo de R1-06; es la salida **prevista**.

---

## 3. Reglas de implementación W7

1. **Producto:** 0 cambios salvo que el PLAN asigne literalmente a W7 (no lo hace). W7 es
   tests + scripts + evidencia.
2. **Tests E2E** en `tests/test_e2e_r1_06.py`; **conformidad** en
   `tests/test_conformance_r1_06.py`; escenarios hard-kill en `scripts/r1_06/` si se necesitan.
3. **No self-attestation** (encargo §2): cada propiedad crítica mapea a comportamiento de
   producto + test/probe real; no se acepta «Wx closed» por documento.
4. **No rescate sintético** (encargo §9): una copia L3 sigue siendo L3; no se insertan
   `M`/`meta`/journal/fronteras para volverla migratable.
5. **No verdad histórica inventada** (encargo §44): ningún test puede producir una migración
   legacy «exitosa» fabricando historia.
6. **Storage real read-only**; fingerprint before/after idéntico.
7. **Sensibilidades** (encargo §69-75): W7-A1 (tratar L3 como migratable ⇒ RED), default de un
   campo W3 `UNKNOWN` ⇒ RED, FB-2 ⇒ RED, FB-1 ⇒ RED, backup bypass ⇒ RED, replay ⇒ RED,
   U bypass ⇒ RED. Sobre copia aislada, restaurada.
8. **No commit, no staging** (encargo §77): W7 queda para review Sol.

---

## 4. DoD W7

- Matriz E2E n/n; conformance R1-06 con cada criterio apuntando a un nodeid existente;
  G1-G13 mapeados; real storage untouched; full suite verde; quality verde.
- W7-A1=B registrada; disposición real L3 registrada por campaña; PLAN RISK L3 resuelto como
  **NON-BLOCKING BY AUTHORITY** (no «tracked» a secas).

---

## 5. Non-goals

- No producto nuevo; no toca `M`/`U`; no migra `storage/` real.
- No corrige F4 (W5, LOW tracked) ni los LOW de W6.
- No finaliza R2+.

---

## 6. HARD STOP check

| condición | ¿dispara? |
|---|---|
| W7 exige inventar campos `M` | **NO** (W7-A1=B) |
| W7 reabre W3-I1/W4-A1/W6-A1 | **NO** |
| W7 exige reconciliación automática | **NO** |
| W7 muta storage real | **NO** (read-only) |
| W7 requiere cambio de producto | **NO** (tests/scripts/evidencia) |

**Sin HARD STOP.** Procede implementación W7.

---

## 7. Discrepancias

| # | observación | resolución |
|---|---|---|
| D-1 | El prompt plantea W7-A1 como A/B | Se resuelve **B** por §1/§5.7/A5/AUTORIDAD §4.1; registrado. |
| D-2 | El prompt menciona `--todas` E2E | Amparado por §7.1 y ya en W2; se cubre como fila E-ISO/`--todas`. |
