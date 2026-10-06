# W7-RESTART — reanudación de la wave W7 desde la corrección W7-F1 (R1-06)

> **Evidencia de reanudación.** No crea autoridad nueva. Registra por qué W7 se detuvo, qué se
> corrigió y desde qué base exacta se reanuda. La evidencia histórica del primer intento
> (`W7-CONTRACT.md`, `W7-FINDING-F1-M-LEGACY-ORCHESTRATION.md`, `CONFORMANCE-MATRIX-R1-06.md`,
> `VERIFICACION-W7.md`, `probes/sonda_f1_m_legacy.py` y sus salidas pre-fix) **no se modifica**.

---

## 1. Secuencia

| hito | base/commit | estado |
|---|---|---|
| Base pre-implementación R1-06 | `fc3b16b…` | PLAN FROZEN |
| W0-W6 implementadas y commitadas | `e389bbf6bc2410f0039503748312ddaf028fba71` | CLOSED |
| Primer intento W7 (tests-only) | `e389bbf6…` | **BLOCKED por W7-F1** |
| Corrección owner W2/W5 | `038c1860869a275517bd0b03a5f9aac41f0f2b12` | CLOSED (Sol APROBADA) |
| **W7 restart (esta wave)** | **`038c186…`** | en curso |

## 2. Por qué se detuvo W7

El finding **W7-F1** (severity original MODERATE, owner W2/W5) demostró que el primitive W3
`transformar_estado_legacy` (`M` v1→v2) estaba implementado y probado, pero **ningún camino
productivo lo invocaba**: `_resolver_m` exigía `M` `PHYSICALLY_ABSENT` **y** clase `L4`/`L5`,
condiciones mutuamente excluyentes (la clase `L4`/`L5` exige que el `M` exista). Además el entry
point rechazaba `L4`/`L5` con `ErrorNoAdoptable` y `--todas` sólo enumeraba `L3`. Resultado:
E-MLEG y E-M5 **BLOCKED**; G3 con primitive PASS pero integración BLOCKED.

## 3. Corrección aplicada (no revisada aquí de nuevo)

Commit `038c1860869a275517bd0b03a5f9aac41f0f2b12`
(`fix: alcanza la migración legacy de M en R1-06`). Conduce el `M` legacy presente al owner W3
sin duplicar 15/15; current no se reescribe; corrupto/ambiguo y `U` pendiente fail-closed; `L3`
no fabrica `M`; `--todas` enumera `{L3,L4,L5}`. Sol closure:
`VERIFICACION-SOL-W7-F1-CLOSURE.md` — **APROBADA, 0 Critical / 0 Moderate**.

## 4. Rationale del restart

No se asume que la primera conformance siga válida por el mero hecho de corregir W7-F1. Se
re-ejecuta desde cero sobre `038c186…`: E2E final, conformance G1-G13, auditoría de storage real y
DoD final. La evidencia final vive en ficheros **nuevos** (`-FINAL`); la evidencia histórica se
preserva intacta como registro del primer intento bloqueado.
