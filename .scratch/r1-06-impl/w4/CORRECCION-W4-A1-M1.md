# CORRECCIÓN W4-A1-M1 — `MIGRATION_REQUIRED` es NO ADMISSION (R1-06 W4)

> Ronda de corrección 1. **Correction only.** No commit, no staging. Evidencia de la
> implementación corregida; no reabre la adjudicación `W4-A1=A` (frozen por la review Sol
> `VERIFICACION-SOL-W4.md`).

Base: `c79b30fe25cef76de6f0b8843580a681f16734ba` (`main`). R1-05 FROZEN. W5-W7 no implementadas.

---

## 1. Autoridad aplicada (W4-A1 = A, frozen)

- PLAN R1-06 §8-W4 `:586-587` — DoD: «campaña clase B con todos los campos load-bearing
  demostrables arranca; sin ellos, **fail-closed**».
- PLAN §8-W4 `:567` — Salida: «`EstadoArranque` con reconciliación o **fail-closed**; nunca un `M` vacío».
- PLAN §8-W4 `:572-573` — Invariante: «… → `M` current **o fail-closed** → bitácora → bucle».
- PLAN §8-W4 `:576-578` — Algoritmo: «si `M` no deriva ⇒ **fail-closed accionable**».
- PLAN §7.2 `:409` — «En cualquier otro caso: `RECOVERY_REQUIRED`/`DELEGADO_R1_06` **accionable**».
- R1-05 spec §20/§21 `:5104` + kernel NK11.2 `:3508` — el veredicto de clase B es **fatal de arranque**
  (mensaje + `return 2`, cero REPL); «nunca `NORMAL`/`TOOL`, nunca «seguir»».
- Sol `VERIFICACION-SOL-W4.md` §1 — `W4-A1=A`; separar **TARGET RESOLUTION** (R1-04/FB-2) de
  **STORAGE ADMISSION** (W4). M-1: MODERATE.

## 2. Root cause

Ambos consumidores convertían el veredicto en pass-through:

- `src/dm_agent/nucleo/arranque.py` (`arrancar`): `if MIGRATION_REQUIRED: return READY`.
- `src/dm_agent/nucleo/bucle.py` (`_arranque_normativo`): `if MIGRATION_REQUIRED: return`.

Resultado: `DELEGADO_R1_06 → MIGRATION_REQUIRED → GAMEPLAY ADMITTED` con 13/13 campos load-bearing
UNKNOWN (las 4 campañas reales).

## 3. Corrección (producto)

### 3.1 `arrancar()` — `src/dm_agent/nucleo/arranque.py`

`MIGRATION_REQUIRED` ya no es una rama de éxito. El gate exige `READY` para continuar y delega el
resto al mismo error de arranque accionable que `RECOVERY_REQUIRED`/`UNDECIDABLE`/`CORRUPT`/`DELEGATE_W5`:

```python
if admision.estado is EstadoAdmision.DELEGADO_R1_06:
    reconciliacion = reconciliar_arranque(raiz, campaña_id, admision)
    if reconciliacion.estado is not EstadoReconciliacion.READY:
        raise ErrorArranque(reconciliacion.motivo)
    bitacora_regenerada = reparar_proyeccion(raiz, campaña_id)
    return ResultadoArranque(EstadoArranque.READY, reconciliacion.admision, ...)
```

### 3.2 `_arranque_normativo()` — `src/dm_agent/nucleo/bucle.py`

Igual: sólo `READY` continúa; cualquier otro estado aborta el startup dentro del constructor, antes de
toda creación de sesión.

```python
reconciliacion = arranque.reconciliar_arranque(raiz, self.campaña_id, admision)
if reconciliacion.estado is not arranque.EstadoReconciliacion.READY:
    raise ErrorResolucionCampaña(...)   # motivo estructurado de reconciliación
admision = reconciliacion.admision
```

Ambos consumidores son **load-bearing**: la sensibilidad A1/A2 (§6) los pone rojos por separado.

`reconciliar_arranque` **no** cambió: sigue read-only, con precedencia física de `U` (D6) y la
adjudicación pura W1/W3. No se toca `admitir_unidad` (sigue read-only devolviendo `DELEGADO_R1_06`).

### 3.3 Motivo accionable

El fatal conserva el motivo estructurado de `reconciliar_arranque`, que incluye
`dm-agent migrar-storage --campaña <id>` y el diagnóstico (`legacy clase B sin M current …`). Sin
traceback en el borde CLI (exit 2, cubierto por tests).

### 3.4 FB-2 preservado (no se adelanta W6)

- `src/dm_agent/estado/resolucion_campana.py` **no** se modifica (diff vacío).
- `campaña_activa` sigue resolviendo el target (`via="legacy"`) hasta W6. Lo que W4 bloquea es la
  **admisión** del storage resuelto, no la **selección**.

## 4. Tests corregidos

Los 6 tests que Sol identificó:

| # | test | nuevo contrato |
|---|---|---|
| 1 | `test_arranque_reconciliacion_r1_06.py::test_arrancar_l3_fail_closed_no_fabrica_m` (era `…preserva_handoff…`) | `arrancar` ⇒ `ErrorArranque`; 0 `M`; firma intacta |
| 2 | `…::test_bucle_target_registrado_sin_m_fail_closed_sin_sesion` | constructor ⇒ `ErrorResolucionCampaña`; 0 sesión |
| 3 | `…::test_fb2_resuelve_target_pero_w4_no_admite` | TARGET RESOLVED VIA FB-2: YES + GAMEPLAY ADMITTED: NO |
| 4 | `…::test_no_gameplay_before_gate_sin_u_sin_sesion` | falla por `MIGRATION_REQUIRED`; 0 sesión |
| 5 | `…::test_selector_persistido_resuelve_pero_w4_no_admite` | selección correcta + admisión bloqueada |
| 6 | `test_arranque_precedencia.py::test_arrancar_delegado_fail_closed_no_escribe_m` | `ErrorArranque` + 0 `M` |

**Blast radius real (mayor que 6).** Aplicar A rompió además **24 tests** de R1-04/R1-05 que
asumían el pass-through legacy. Se corrigieron **sin borrar cobertura** (no xfail/skip/borrado):

| archivo | tests | cambio |
|---|---|---|
| `tests/test_legacy_campana.py` | 9 | aviso legacy se emite; admisión falla cerrado; FB-2 resuelve |
| `tests/test_sesion_campana.py` | 9 | campaña **current** (bootstrap `M`) para ejercitar el binding; se preserva el contrato |
| `tests/test_transicion_tools.py` | 3 | R0-03 repara **antes** del gate; luego fatal; se preserva el aserto de reparación |
| `tests/test_bucle_campana.py` | 1 | campaña current para el contrato de estabilidad |
| `tests/test_cli_campana.py` | 1 | vía legacy no persiste y no admite |
| `tests/test_smoke.py` | 1 | `main([])` sobre storage legacy embarcado ⇒ exit 2 sin traceback |

Total: **30 tests** (6 Sol + 24 blast radius). `check_linea_base` verde (sin debilitar aserciones; se
repuso el nombre tracked y se mantuvo el número de aserciones con un aserto nuevo sobre el fatal).

## 5. Storage real (read-only) — GAMEPLAY ADMITTED: NO

Sonda desde `/tmp` con `PYTHONPATH=src`:

```
campana_bench_a  W1=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=NO bloqueantes=13
campana_demo     W1=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=NO bloqueantes=13
campana_qa_turno W1=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=NO bloqueantes=13
campana_tyr      W1=L3 adm=DELEGADO_R1_06 W4=MIGRATION_REQUIRED GAMEPLAY_ADMITTED=NO bloqueantes=13
fingerprint before == after  (49 ficheros, sha256 76a286bf…e5781)   UNTOUCHED
0 meta · 0 M · 0 selector
```

Las 4 campañas reales quedan **bloqueadas temporalmente** en W4 (correcto según `W4-A1=A`). No se
intenta «arreglar» la jugabilidad adelantando W5-W7.

## 6. Sensibilidades (temporales, copia aislada `/tmp`, repo intacto)

| # | neutralización | test | resultado |
|---|---|---|---|
| A1 | `arrancar()` vuelve a `MIGRATION_REQUIRED → READY` | `test_arrancar_l3_fail_closed_no_fabrica_m` | **RED** |
| A2 | `_arranque_normativo()` vuelve a `MIGRATION_REQUIRED → return` | `test_bucle_target_registrado_sin_m_fail_closed_sin_sesion`, `test_no_gameplay_before_gate_sin_u_sin_sesion` | **2 RED** |
| A3 | eliminar `campaña_activa` del resolver (FB-2) | `test_fb2_resuelve_target_pero_w4_no_admite` | **RED** |

A1/A2 demuestran que **ambos** consumidores son load-bearing y que un pass-through crea sesión
(no-gameplay sensitivity). A3 demuestra que la corrección no adelantó W6 (FB-2 sigue siendo la fuente
de resolución). Restaurado byte-idéntico.

## 7. Gates (reales, árbol final)

| gate | resultado |
|---|---|
| W0 focal | **23 passed** |
| W1 focal | **38 passed** |
| W2 focal | **39 passed** |
| W3 focal | **44 passed** |
| W4 focal | **21 passed** |
| `test_arranque_precedencia.py` | **15 passed** |
| R1-05 startup/admission/binding | **38 passed** |
| guards `test_auditoria_rutas_mutacion.py` | **70 passed** |
| R1-05 crash (`test_commit_crash` + `test_e2e_crash_matrix`) | **33 passed** |
| full `pytest -q` | **3515 passed** |
| `ruff check src tests scripts` | All checks passed |
| `ruff format --check src tests scripts` | 312 files already formatted |
| `mypy src/dm_agent` | Success (96 files) |
| `check_perfil` / `check_linea_base` | ✓ / ✓ |
| staged | **0** |

## 8. Frontera (sin scope creep)

- **W5-W7:** ausentes. Sin journal, sin matriz fase×artefacto, sin resume, sin retirada de fallbacks,
  sin conformance final. La rama `interrupted`/`mixed_schema` sigue delegando (`DELEGATE_W5`).
- **W3:** no modificado. `W3-I1 = A` preservado (`FORMA_V2_NULL` = transform semantics); M-1 (physical
  `U` revalidation) y M-2 (`fsync` → replace → `fsync_dir`) intactos.
- **W2:** reutilizado (entry point `migrar-storage`), sin auto-adopción.
- **R1-05:** frozen; `admitir_unidad`, `U`/recovery y `PRIMITIVOS_ATOMICOS` sin cambios.

## 9. PLAN RISK (tracked, no se resuelve en W4)

`W4-A1=A` bloquea las 4 campañas reales al terminar W4. Ninguna wave W5-W7 publica `M` para L3
(§5.7: 13 `UNKNOWN`). El DoD final R1.6 («las campañas previas migran sin pérdida / siguen usables»)
es obligación del **estado final de R1-06**, no de W4 aislada. Si W5-W7 no generan una vía explícita
de continuidad para L3 real, el DoD final queda abierto. **PLAN GAP — LOW / documental.** No se
modifica el PLAN congelado ni se crea workaround en W4.

---

## CHECKLIST

```
W4-A1:                          A PRESERVED
FB-2 TARGET RESOLUTION:         PRESERVED
campaña_activa:                 STILL RESOLVES UNTIL W6
MIGRATION_REQUIRED:             BLOCKING
CLASS B:                        NO GAMEPLAY
L3:                             NO GAMEPLAY
arrancar():                     BLOCKS
_arranque_normativo():          BLOCKS
--nueva:                        NO SESSION (unsafe target)
--continuar:                    NO SESSION (unsafe target)
CURRENT:                        STILL STARTS
RECOVERY_REQUIRED:              STILL BLOCKS
CORRUPT:                        STILL BLOCKS
UNDECIDABLE:                    STILL BLOCKS
DELEGATE_W5:                    STILL BLOCKS
TARGET ISOLATION:               PRESERVED
REAL STORAGE:                   UNTOUCHED
REAL STORAGE GAMEPLAY:          NO
W5-W7:                          ABSENT
STAGED:                         0
COMMIT:                         NONE
```
