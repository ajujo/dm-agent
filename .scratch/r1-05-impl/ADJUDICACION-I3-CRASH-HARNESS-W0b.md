# ADJUDICACIÓN — I-3 ↔ crash harness (errata pre-W0b del PLAN R1-05)

> **Documento NO normativo.** Registra la resolución del conflicto entre el contrato de regresión
> **I-3** del repo y el **crash testing con procesos reales** que el PLAN R1-05 exige en **W0b** y
> **W13**.
> Autoridad semántica ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (intacta).
> PLAN modificado: `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (solo W0b/W13/§5/§8/§3).
> Árbol en HEAD `574716709ad2bf777bd9d0a3cd2ab7bbd25de698` (W0a committeada).
>
> **NO** se toca el kernel. **NO** se toca la SPEC. **NO** se toca C2-LITE. **NO** se implementa W0b.

---

## 1. Conflicto reproducido

Durante **W0a**, la primera versión de `tests/test_r1_05_baseline.py` localizaba símbolos con
`subprocess.run(...)`. La suite pasó de 2035 a **3 fallos**:

- `tests/test_auditoria_supresion.py::TestArbolRealVerde::test_arbol_real_sin_supresion`
- `tests/test_check_linea_base.py::TestVerde::test_arbol_real_verde`
- `tests/test_check_linea_base.py::TestCondicionI3::test_arbol_real_verde_i3`

Mensaje común: `I-3: supresión en test_r1_05_baseline.py:70 (subproceso: subprocess.run)`.

Se verificó que la baseline **preexistente estaba verde** (retirando el fichero nuevo, los 3 pasan):
el fallo era **exclusivamente** del artefacto nuevo. W0a se cerró reescribiendo el test para escanear
**in-process** con `pathlib` (sin `subprocess`); suite de nuevo verde (2051 passed).

El conflicto de fondo: el **PLAN aprobado** especificaba que **W0b** (test harness) y **W13** (E2E
crash matrix) usaran **crash por subprocess** con `sys.executable`. I-3 lo prohíbe dentro de
`tests/**`.

## 2. Regla I-3 real (leída, no inferida)

`scripts/_regreso/supresion.py`, familia 4 ("subproceso"):

- Prohíbe `subprocess.run/Popen/check_output/call`, `os.system`, `os.popen`, `os.spawn*`, `os.exec*`,
  `pty.spawn`, `asyncio.create_subprocess*`.
- **Universo auditado: `tests/**` únicamente** (`raiz / "tests"` → `rglob("*.py")`). La detección es
  **estructural por AST**; no hay lista humana.
- Gate: `scripts/check_linea_base.py` → `_condicion_i3` (condición del contrato de regresión R0-04).
- Razón declarada por el propio módulo: "los tests deben ser deterministas e in-process"; hoy hay
  **0 ocurrencias** en `tests/**`, así que el coste de prohibirlo es cero.

**Precedente sancionado.** `scripts/_regreso/noqa.py` y `scripts/_regreso/paridad.py` **ya usan
`subprocess`**: la convención del repo es que la **lógica de soporte** vive bajo `scripts/` y los
tests de `tests/**` la **importan** (p. ej. `from scripts._regreso.supresion import auditar_supresion`),
sin llamar `subprocess` ellos mismos.

**Zonas de `# noqa`** (`scripts/_regreso/noqa.py`): **Zona A** = `tests/**` + `scripts/_regreso/**`
(cero `# noqa`); **Zona B** = resto, `# noqa` sólo si está en el inventario congelado
`NOQA_ZONA_B`. Cualquier módulo nuevo fuera de esas dos rutas es Zona B ⇒ no debe añadir `# noqa`.

## 3. Decisión: harness externo

**I-3 permanece EXACTAMENTE como estaba.** No se añade excepción, supresión, ni re-ancla la línea
base. El crash testing con procesos reales **se conserva**, pero la orquestación de procesos vive
**fuera de `tests/**`**:

- **Ruta elegida:** `scripts/r1_05/crash_harness.py` (+ `scripts/r1_05/__init__.py`).
  - Es **Zona B** (no bajo `tests/` ni bajo `scripts/_regreso/`): I-3 no la audita y no añade `# noqa`.
  - Es hermana de `scripts/_regreso/`, la sede ya sancionada de la lógica de soporte del repo.
  - Importable desde `tests/**` sin `sys.path` manual: `pyproject.toml` fija `pythonpath = ["."]`
    (confirmado en `scripts/_regreso/config.py`), y `tests/_regreso/__init__.py` ya añade la raíz del
    repo; el patrón `from scripts.r1_05.crash_harness import ...` sigue el precedente existente.
  - **No** se coloca bajo `src/dm_agent/` (no hay convención de test-support dentro del paquete
    productivo, y sería código productivo).

## 4. Por qué NO allowlist

- La allowlist del auditor pertenece al **inventario congelado** del contrato R0-04
  (`NOQA_ZONA_B`) y a las tablas de configuración con **anti-ampliación** explícita (§9 pieza 5 de
  R0-04): "ninguna entrada nueva de R0-04 en ninguna tabla". Añadir una entrada para R1-05
  **ampliaría** un contrato de regresión congelado para satisfacer una fase de producto.
- Una excepción a I-3 debilitaría un contrato que existe precisamente para que los tests no puedan
  silenciarse/omitirse; el propio módulo declara el coste de la prohibición como **cero** en el árbol
  actual. Debilitarlo es un coste neto.
- La regla ya **resuelve el caso** sin cambios: la lógica va bajo `scripts/`, los tests consumen.
  La solución correcta es **ubicación**, no **permiso**.

## 5. Efecto sobre el PLAN (W0b/W13)

Ediciones al PLAN (solo semántica de ubicación/factoring de test-support; **0 semántica R1-05**):

- **W0b:** la orquestación de procesos se mueve de `tests/_r1_05_harness/crash.py` a
  **`scripts/r1_05/crash_harness.py`** (fuera de `tests/**`). Se documenta la restricción I-3 y que
  I-3 se mantiene. `tests/**` conserva `storage.py`, `faults.py`, `asserts.py` (sin `subprocess`) y
  `test_r1_05_harness_selfcheck.py` (que **consume** el harness externo). Se añaden los **tests
  mínimos A–F** (child normal; hard-kill con cleanup no ejecutado; bytes pre-kill sobreviven; bytes
  post-crash no aparecen; fallo antes de readiness diagnóstico; dos ejecuciones sin estado
  compartido). Gate de W0b incluye `python scripts/check_linea_base.py` (prueba de I-3 verde).
- **W13:** reutiliza **el MISMO** harness externo de W0b; **no** se crea un segundo harness; tests
  consumen por import. Gate añade `python scripts/check_linea_base.py`.
- **Waves con crash tests** (W2a `test_io_durable_crash`, W4 `test_coordinador_crash_boundaries`,
  W5 `test_commit_crash`, W6 `test_producer_crash`, W7 `test_tool_plan_crash`, W9
  `test_bucle_crash_stages`, W10 `test_bitacora_crash`, W11 `test_arranque_crash`): anotación
  reescrita a "vía el harness externo de W0b, sin `subprocess` directo".
- **§5** (mapa SPEC→código): fila nueva para el harness (`scripts/r1_05/crash_harness.py`, W0b).
- **§8** (crash strategy): el nivel 4 ("subprocess crash") pasa a "proceso real / hard-kill" y
  declara que la orquestación vive en `scripts/r1_05/crash_harness.py`, fuera de `tests/**`.
- **§3** (estado del árbol): se anota la restricción I-3 que moldea W0b.
- **§7** (gates): "crash subprocess" → "crash vía harness externo (W0b)".

**Contrato del harness (lo que W0b debe implementar):** (1) arrancar proceso hijo real; (2) ejecutar
escenario determinista sobre storage temporal pasado por el test; (3) señalizar al padre que alcanzó
un crash point; (4) terminar abruptamente sin cleanup cooperativo; (5) esperar/recoger; (6) permitir
al padre inspeccionar bytes físicos; (7) no esconder excepciones de setup; (8) no depender de sleeps
arbitrarios como sincronización primaria (handshake explícito por descriptor/pipe).

**W0b sigue sin tocar producto:** no `EstadoPartida` v2, no `TurnoPendiente`, no writers R1-05, no
recovery R1-05 productivo. Solo infraestructura de test.

## 6. I-3 sigue siendo gate

Tras W0b debe seguir pasando `python scripts/check_linea_base.py` **sin re-anclar**, sin modificar
I-3 y sin allowlist nueva. Búsqueda conceptual en `tests/**` tras W0b: **sin** uso directo nuevo de
`subprocess`.

## 7. Impacto SPEC

**0.** La SPEC canónica R1-05 no se toca. Ninguna cláusula del kernel habla del mecanismo de test;
esto es factoring de test-support del PLAN. C2-LITE intacta.

## 8. Verdict

**ERRATA I-3 DEL PLAN R1-05 CERRADA.**
I-3 **intacta**; crash harness real **fuera de `tests/**`**; PLAN W0b/W13 **alineado**; 0 impacto SPEC.
