# VERIFICACIÓN-SOL-W11-STARTUP-CLOSURE

> R1-05 W11 — Startup / Recovery Precedence / Bootstrap / Bitácora / W10→W11→W12 boundary.
> Reviewer adversarial final. READ-ONLY. Modelo declarado: GPT-5.x Sol, thinking high, contexto fresco.
> Autoridad primaria: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK11.2, NK11.2-bis, NK11.3,
> NK11.4-bis, NK11.4-ter, NK13, NK14) y `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`
> (W10, W11, W12). El `MAPA-NORMATIVO-W11.md` y `VERIFICACION-W11-STARTUP-BOOTSTRAP.md` del implementer
> se usaron **solo como contraste**, nunca como autoridad.

---

## 0. RESULTADO

**ROJO. R1-05 W11 NO PUEDE CERRARSE.**

- **1 Critical** (BLOCKER DE PRODUCTO W11).
- **2 Moderate** (1 de producto, 1 de evidencia de test/durabilidad).

No se modifica producto ni tests. No se corrige ningún finding. No hay commit ni staging.

---

## 1. PREFLIGHT (real)

```
git rev-parse HEAD        -> 626cae53e10d62ceca3e32a379c88517ef9b0069
git status --short        -> 3 M tracked (coordinador.py, bucle.py, turno_durable.py,
                             test_bitacora_proyeccion.py) + 4 ?? nuevos W11
                             (arranque.py, test_arranque_precedencia.py, test_bootstrap.py,
                              test_bootstrap_abort.py) + untracked pre-existentes
git diff --stat           -> 4 files changed, 241 insertions(+), 9 deletions(-)
git diff --check          -> limpio
git diff --cached --stat  -> vacío (0 staged)
```

`HEAD == 626cae5`, **0 staged**, `git diff --check` limpio. Reviewer: **0 mutaciones en el repo** (todas
las sondas y mutaciones de sensibilidad se ejecutaron en `/tmp`).

---

## 2. DIFF COMPLETO — CLASIFICACIÓN DE HUNKS

| path | hunks | clasificación |
|---|---|---|
| `src/dm_agent/estado/coordinador.py` | +120 | startup owner / bootstrap (`ErrorBootstrap`, `ResultadoBootstrap`, `_bootstrap_exigir_contrato`, `bootstrap_clase_a`, `recuperar_bootstrap_clase_a`) — aditivo |
| `src/dm_agent/nucleo/bucle.py` | +64 | productive wiring (`_arranque_normativo` sustituye a `_reparar_arranque`) + gate `Sesion.ultima` |
| `src/dm_agent/nucleo/turno_durable.py` | +42 | recovery seam + esc. 8 (`bootstrap_campaña`, `_proyectar_tras_recovery`) |
| `tests/test_bitacora_proyeccion.py` | +24 | W10 test boundary (`test_sin_wiring_startup_w11` → `test_wiring_startup_w11_owner_unico`) |
| `src/dm_agent/nucleo/arranque.py` (nuevo) | 550 | startup owner |
| `tests/test_arranque_precedencia.py` (nuevo) | 201 / 11 tests | tests |
| `tests/test_bootstrap.py` (nuevo) | 174 / 8 tests | tests |
| `tests/test_bootstrap_abort.py` (nuevo) | 95 / 3 tests | tests |

**Scope creep W12/R1-06: 0.** No hay migración de storage, ni conversión de schemas, ni guards de producto,
ni escaneo global de campañas, ni retirada de fallback legacy. `admitir_unidad` para `M` v1 devuelve
`RECOVERY_REQUIRED` sin migrar; para `M` ausente clase B devuelve `DELEGADO_R1_06` sin tocar nada
(verificado por lectura y por los tests `test_m_v1_recovery_required`,
`test_m_ausente_clase_b_delegado`, `test_clase_b_no_bootstrapea`).

---

## 3. LOS 10 ESCALONES DE NK11.2-bis — RECONSTRUIDOS DE KERNEL/PLAN

Extraídos literalmente de `kernel:3458-3510` (NK11.2-bis):

| # | operación | reader/validator | writer posible | error / fail-closed | depende de |
|---|---|---|---|---|---|
| 1 | REPARACIÓN R0-03 (sanear cola E + cerrar P) | `reparar_transiciones` | P, E | `TransicionPendienteNoResolvible` → RECOVERY_REQUIRED | — |
| 2 | VALIDACIÓN ESTRUCTURAL a EOF (E/S/N) | `validar_estructura_fisica` / validadores estrictos | — | ROTO → RECOVERY_REQUIRED, 0 writes | 1 |
| 3 | VERIFICAR PREFIJO CONFIRMADO (S/N/**E** + ancla de commit) | `verificar_prefijo_confirmado` + `verificar_commit_event_confirmado` | — | mismatch igual tamaño → FAIL CLOSED (C-1/C-2) | 2 |
| 4 | RECONCILIAR CREATE/targets | clasificador CREATE (NK11.4-ter) | target | parcial/divergente/colisión → RECOVERY_REQUIRED | 3 |
| 5 | ATRIBUIR TAILS | `atribuir_tail` (única autoridad) | — | no explicable → UNDECIDABLE / fail-closed | 3 |
| 6 | ADJUDICAR EFFECTS | `RECOVER_EFFECT` | U | UNDECIDABLE → RECOVERY_REQUIRED | 4,5 |
| 7 | CONTINUAR fase / PREPARE/COMMIT | NK8.3bis / NK6.4 | U, M | no terminal → fail-closed | 6 |
| 8 | REPARAR PROYECCIONES (`bitacora.md`) | W10 `regenerar_bitacora` | bitacora.md | N inválido → fail-closed | 1-7 |
| 9 | FASE 0 petición nueva | NK11.1 | — | inválido → 0 writes de la petición | 8 |
| 10 | BEGIN unidad nueva | NK8.2 | U | — | 9 |

Contraste con `MAPA-NORMATIVO-W11.md`: **MATCH** en numeración, orden y semántica (el mapa reproduce la
misma secuencia; no reordena ningún escalón load-bearing).

**Pero la implementación productiva NO ejecuta el escalón 3 cuando existe `U`.** `admitir_unidad` entra
en la rama `ruta_pendiente.exists()` (`arranque.py:319`) y retorna en `arranque.py:342-344` **sin invocar
`verificar_prefijos_confirmados`** (que solo aparece en la rama sin `U`, `arranque.py:380`). Ver F1.

---

## 4. PRODUCTIVE CALL GRAPH (reconstruido y verificado)

```
CLI/entrypoint
  -> SesionInteractiva.__init__
       -> resolver_campaña (R1-04, autoridad de selección)
       -> _arranque_normativo()            [bucle.py:428]
            -> _reparar_arranque()         [escalón 1, R0-03]
            -> arranque.admitir_unidad()   [escalones 2-3]
                 BOOTSTRAP_REQUERIDO -> bootstrap_campaña() -> bootstrap_clase_a() [esc. 4] -> reparar_proyeccion() [esc. 8]
                 RECOVERY_REQUIRED   -> ErrorResolucionCampaña (fatal, 0 REPL)
                 RECUPERAR           -> return (recovery deferido)
                 DELEGADO_R1_06      -> return (preserva legacy)
                 ADMITIDO            -> reparar_proyeccion() [esc. 8]
  -> (REPL) sesión/agente
  -> procesar(texto)
       -> TurnoDurable.ejecutar_normal()
            -> _recuperar_pendiente()      [escalones 4-7]
                 -> co.reparar_r0_03()
                 -> co.recover_effect(...)  [4,5,6]
                 -> (batch) co.reanudar_invocaciones()
                 -> commit + _proyectar_tras_recovery() [7 + 8]
            -> co.begin_unidad("NORMAL")   [escalón 10]
```

El camino existe y es productivo (probe en §9). **No hay un segundo startup paralelo**: `grep` de
`arranque.*`/`regenerar_bitacora` en `src/` muestra como único consumidor de producto `nucleo/arranque.py`
(más `bucle.py` y `turno_durable.py` que lo consumen). El test W10 `test_wiring_startup_w11_owner_unico`
lo verifica.

**Observación (no finding por sí misma):** `arranque.arrancar()` **no tiene ningún llamador de producto**
(solo los tests de W11). El borde productivo compone la precedencia a mano. La composición está permitida
por el prompt (§6) siempre que preserve el orden observable; el problema es que la composición
**omite el escalón 3 con `U` presente** (F1), y que la función orquestadora que sí lo respeta es la que
no se usa en producto.

---

## 5. HALLAZGOS

### F1 — CRITICAL (BLOCKER DE PRODUCTO W11): el prefijo confirmado NO se verifica cuando hay `U`; el recovery lo “blanquea” y commitea

- **Cláusula:** NK11.2-bis escalón 3 (`kernel:3470-3476`): «VERIFICAR EL PREFIJO CONFIRMADO de cada
  artifact ya confirmado (S, N **y E**) … Mismatch de igual tamaño -> FAIL CLOSED (C-1/C-2)»; regla dura 6
  (`kernel:3504`); NK1.3 r.1-bis. NK12.2/C-1/C-2.
- **Path/línea:**
  - `src/dm_agent/nucleo/arranque.py:319-344` — rama `ruta_pendiente.exists()` retorna
    `EstadoAdmision.RECUPERAR` sin `verificar_prefijos_confirmados` (que solo se llama en
    `arranque.py:380`, rama sin `U`).
  - `src/dm_agent/nucleo/turno_durable.py:659-725` — `_recuperar_pendiente` adjudica
    (`co.recover_effect`) y, si `fase == COMPLETA`, `commit_unidad` + `_proyectar_tras_recovery` **sin**
    verificar prefijos confirmados.
  - `src/dm_agent/estado/coordinador.py` `recover_effect` — no consulta `prefix_sha256` del prefijo
    confirmado de `S`/`N` antes de declarar `APPLIED`.
- **Reproducción independiente** (`/tmp/solw11/probe_prefix_u4.py`, no en el repo): bootstrap clase A;
  abrir `U NORMAL`, `preparar_s_user` + `preparar_s_assistant`; sustituir un dígito **dentro de los 92
  bytes confirmados** de `S` (JSON válido, misma longitud) — `sha256` cambia. Resultado real:

  ```
  admitir: RECUPERAR                      # debía ser RECOVERY_REQUIRED (C-1/C-2)
  recover: 0 APPLIED ; recover: 1 APPLIED # sin verificar el prefijo
  COMMIT OK. U existe: False
  prefijo S M: fd1a083555353bce -> a16ca82f505f1d53   # M adopta el hash SUSTITUIDO
  post-commit prefijo valido: True                    # la sustitución queda confirmada
  ```

  Control negativo: el mismo byte mutado **sin `U`** sí produce `RECOVERY_REQUIRED`
  («S: prefijo confirmado sustituido/no casa (NK1.3, C-1/C-2)», `/tmp/solw11/probe_prefix_u2.py`).
  Es decir, `verificar_prefijos_confirmados` es correcto pero **no se invoca en el caso con `U`**.
- **Consecuencia:** con una `U` pendiente, una sustitución de igual longitud del prefijo confirmado de
  `S`/`N` (o de `E`, salvo el ancla de commit que sí se comprueba para `E`) pasa la admisión, se adjudica
  `APPLIED` y se **commitea**: `U` se retira, `M` avanza y `sesion_prefix_sha256` pasa a valer el hash
  corrupto. Tras el commit la corrupción es indetectable. Es exactamente el defecto que C-1/C-2 y
  NK1.3 r.1-bis existen para impedir («incluso tras `unlink U`»).
- **Corrección mínima:** invocar `verificar_prefijos_confirmados(raiz, campaña_id, m=m)` en
  `admitir_unidad` **antes** de devolver `RECUPERAR` (o resolver el prefijo en el propio recovery, antes
  de `recover_effect`), y fallar cerrado con `RECOVERY_REQUIRED` en mismatch de igual tamaño. No es una
  corrección que este reviewer aplique.

### F2 — MODERATE (producto): el bootstrap deja de ser “por campaña objetivo” en el borde productivo

- **Cláusula:** NK11.3 (`kernel:3691-3710`, «Alcance del bootstrap: POR CAMPAÑA OBJETIVO, no global
  (SK-8, F-12) … Otras campañas legítimas y otras sesiones **NO** bloquean crear una campaña nueva») y
  NK12.3 P6′. **No** en la lista de Moderates de §64 por su redacción («más amplia que kernel»), pero es
  una desviación funcional del objetivo literal de W11 y del propio test del implementer.
- **Path/línea:** `src/dm_agent/nucleo/bucle.py:448-455`. Con
  `admision.estado is BOOTSTRAP_REQUERIDO`, el borde hace:
  `if Sesion.ultima(self.dir_sesiones) is not None: return`. `Sesion.ultima` (`persistencia/sesion.py:456`)
  elige por **mtime** sobre el directorio **global** `storage/sesiones` y es exactamente la heurística
  legacy que §37 prohíbe usar en el arranque para decidir.
- **Reproducción** (`/tmp/solw11/probe_prod.py`): campaña `solo_fresh` sin sesiones → `M=True`, sesión
  creada (bootstrap OK). Campaña `campana_B` fresca con una sesión **de otra campaña** (`campana_A`) →
  `M=False`, bootstrap **omitido**. En cambio `test_bootstrap_por_campana_otra_sesion_no_bloquea`
  (que solo llama `admitir_unidad`) pasa, dando falsa cobertura: el borde productivo no está cubierto.
- **Consecuencia:** en cualquier instalación con historial de sesiones, una campaña nueva no se
  bootstrapea y el borde cae silenciosamente al camino legacy (sin `M`), contra la regla explícita del
  kernel. No corrompe datos (es más restrictivo, no más amplio) y por eso no es Critical, pero deja W11
  sin cumplir su entregable central en ese escenario.
- **Corrección mínima:** sustituir el gate global por el predicado por campaña ya existente
  (`es_storage_nuevo_bootstrapeable` / admisión) y, si se quiere preservar `--continuar` (T-CLI-9),
  resolverlo en el borde de selección de sesión, no bloqueando el bootstrap.

### F3 — MODERATE (BLOCKER DE TEST/DURABILITY EVIDENCE): falta `test_arranque_crash.py` (W0b), el borde productivo no tiene E2E y S8 no está cubierto

- **Cláusulas:** PLAN W11, `Cambios de tests` y `Tests exactos` (`plan:1299`, `:1305`): «`tests/
  test_arranque_crash.py` (nuevo, vía el harness externo de W0b, sin `subprocess` directo): crash en cada
  escalón». DoD/§27: si el PLAN exige el crash test como gate y no hay cobertura equivalente literal, es
  como mínimo Moderate.
- **Hechos medidos:**
  1. `tests/test_arranque_crash.py` **no existe** (residual admitido por el implementer). No hay
     `scripts/r1_05/escenarios_w11.py` ni test permanente de hard-kill del bootstrap.
  2. Los 22 tests nuevos **no construyen `SesionInteractiva`**: `grep` de
     `SesionInteractiva`/`_arranque_normativo` en los tres ficheros nuevos da **0**. Solo se prueba
     `arranque.arrancar()` (que **ningún llamador de producto usa**) y helpers directos. No hay el E2E
     productivo Bucle → startup → READY → turno W9 que pide §56.
  3. Sensibilidad **S8** (permitir main loop antes de startup success) **NO detectada**: mutación en
     `bucle.py` (`RECOVERY_REQUIRED` → `pass`) sobre
     `test_bucle_producto_e2e.py test_arranque_precedencia.py test_bootstrap.py test_bootstrap_abort.py`
     → **GREEN**. Es decir, el gate fatal de arranque del borde productivo no tiene ningún test que lo
     ejerza. (§48 y §32 quedan sin evidencia; el implementer ya declaró S6-S10 no instrumentadas.)
  4. S6 (saltar recovery de `TurnoPendiente`) **sí** se detecta (RED en W9 suite) y S1-S5 se
     reprodujeron RED (ver §8).
  5. El hard-kill real **sí** funciona: probe independiente con el harness W0b
     (`/tmp/solw11/probe_hardkill.py`, escenario `esc_w11:crash_bootstrap_precommit`) mata con `SIGKILL`
     justo antes del COMMIT del bootstrap; en disco quedan `S`:1 sesión + `U` pendiente + `M` ausente; un
     proceso nuevo recupera con `recuperar_bootstrap_clase_a` y converge con **una sola** sesión, sin
     duplicado. La durabilidad subyacente está, pero no hay test permanente que la fije.
- **Consecuencia:** W11 se cierra con 3133 verdes pero sin cobertura del borde que realmente integra
  (bootstrap productivo, gate fatal, crash del bootstrap). Una regresión futura en `_arranque_normativo`
  no sería detectada. **PERMANENT W0b TEST REQUIRED: YES. CURRENT COVERAGE SUFFICIENT: NO.**

---

## 6. TABLA DE FINDINGS (resultado por propiedad)

| propiedad | veredicto | nota |
|---|---|---|
| STARTUP OWNER | **PASS** | `nucleo/arranque.py` único owner; sin segundo startup |
| 10-STEP PRECEDENCE | **FAIL (F1)** | escalón 3 omitido con `U` presente |
| ESCALONES 4–7 COMPOSITION | **PASS** | `_recuperar_pendiente` respeta orden R0-03→recover→commit (salvo prefijo, F1) |
| R0-03 RECOVERY | **PASS** | `reparar_r0_03` primero; idempotente |
| TurnoPendiente RECOVERY | **PASS** | recupera `U`; no abre nueva antes |
| M→C RECONCILIATION | **PASS** | W5/W9; cubierto por W9 tests |
| W10 ESCALÓN 8 | **PASS** | `reparar_proyeccion` después del recovery; solo owner |
| BOOTSTRAP ELIGIBILITY | **FAIL (F2)** | borde global mtime bloquea bootstrap por campaña |
| LEGACY ≠ FRESH | **PASS** | clase B → `DELEGADO_R1_06`, 0 bootstrap, 0 writes |
| CONTROL_BOOTSTRAP DURABLE | **PASS** | `begin`+effect+`commit`; testigo O1-O8 |
| NO CLEAN-ABORT | **PASS** | `TIPOS_ABORTO_LIMPIO={TOOL,CONTROL_CIERRE}`; S3 RED |
| BOOTSTRAP EXACTLY-ONCE | **PASS** | guarda de segunda U; retry converge 1 sesión; hard-kill confirmado |
| CRASH RECOVERY | **PASS (producto) / FAIL (evidencia, F3)** | probe real OK; sin test permanente |
| MAIN LOOP GATE | **FAIL (evidencia, F3)** | código correcto; S8 GREEN, sin test |
| NO LLM REPLAY | **PASS** | arranque no llama LLM; known batch vía `reanudar_invocaciones`; S10 no instrumentada |
| CAMPAIGN BINDING | **PASS** | O2 + `validar_U`; cross-campaign no recupera |
| W10 FREEZE | **PASS** | `bitacora_proyeccion.py` intacto; solo boundary del test |
| W9 FREEZE | **PASS** | cambios aditivos/seam; no altera tool planning/routing/commit semántico |
| W12 BOUNDARY | **PASS** | 0 guards/escape hatches de W12 |
| R1-06 BOUNDARY | **PASS** | 0 migración; M v1 → RECOVERY_REQUIRED |

---

## 7. SENSIBILIDAD (mutaciones en copia aislada `/tmp`, `PYTHONPATH` explícito)

| # | mutación | test | resultado |
|---|---|---|---|
| S1 | proyección antes del recovery en `arranque.arrancar` | `test_r0_03_recovery_bitacora_orden` | **RED ✓** |
| S2 | clase B → `BOOTSTRAP_REQUERIDO` | `test_m_ausente_clase_b_delegado` | **RED ✓** |
| S3 | `CONTROL_BOOTSTRAP` al set de aborto limpio | `test_control_bootstrap_no_es_clean_abortable` | **RED ✓** |
| S4 | quitar guarda de segundo bootstrap | `test_bootstrap_interrumpido_se_recupera_no_se_abre_otro` | **RED ✓** |
| S5 | omitir `reparar_r0_03()` | `test_r0_03_recovery_bitacora_orden` | **RED ✓** |
| S6 | saltar recovery de `TurnoPendiente` | W9 suite | **RED ✓** |
| S8 | `RECOVERY_REQUIRED` → `pass` en `bucle.py` | W11+E2E suite | **GREEN ✗ (no detectada)** |
| S7/S9/S10 | no instrumentadas por el reviewer | — | ver F2/F3 |

Nota: S1-S5 validan el orquestador `arranque.arrancar`, que **no es el camino productivo**; el valor de
esas mutaciones es limitado para el borde real (F3).

## 8. HARD-KILL INDEPENDIENTE (harness W0b real)

`PYTHONPATH` + escenario `esc_w11:crash_bootstrap_precommit` en `/tmp`; `arrancar_escenario`/`matar`
(SIGKILL)/`recoger`. Resultado: `EstadoEscenario.MATADO`, `returncode=-9`; disco post-kill `M=False`,
`pending=True`, 1 sesión; nuevo proceso → `recuperar_bootstrap_clase_a` → `modo=recuperado`, `M=True`,
`pending=False`, **1 sola sesión**. Sin `sleep`, sin `subprocess` en `tests/**`.

---

## 9. CALIDAD Y REGRESIÓN (real)

```
pytest -q                          -> 3133 passed in 216.79s
ruff check src tests scripts       -> All checks passed!
ruff format --check src tests scripts -> 291 files already formatted
mypy src/dm_agent                  -> Success: no issues found in 90 source files
python scripts/check_linea_base.py -> ✓
python scripts/check_perfil.py     -> ✓
```

Coincide exactamente con lo reportado por el implementer. **3133 verdes no cubren el borde productivo**
(F3), por lo que no acreditan closure.

---

## 10. ESTADO FINAL

```
git rev-parse HEAD   -> 626cae5
0 staged
git diff --check     -> limpio
Reviewer: solo este reporte; 0 cambios en producto/tests/MAPA/VERIFICACION.
```

---

## 11. VEREDICTO

**NO APROBADO.** Existe **1 Critical** de producto (F1: escalón 3 de NK11.2-bis omitido con `U`
presente ⇒ sustitución de prefijo confirmado admitida y commiteada, luego indetectable) y **2 Moderate**
(F2: bootstrap no es por campaña objetivo en el borde productivo; F3: falta el crash test W0b de W11,
el borde productivo no tiene E2E y S8 no está cubierto).

- **BLOCKER DE PRODUCTO W11:** F1 (Critical), F2 (Moderate).
- **BLOCKER DE TEST/DURABILITY EVIDENCE:** F3 (Moderate).

No se corrige nada (READ-ONLY). Se PARA.
