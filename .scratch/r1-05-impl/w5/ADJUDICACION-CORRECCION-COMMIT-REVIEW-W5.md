# ADJUDICACIÓN — CORRECCIÓN POST COMMIT/R0-03/ANCHOR DURABILITY REVIEW (W5)

Ticket: R1-05 W5.
HEAD de la corrección: `fe0a4c51ff242b97afb4db0d01caf12ef830f835` + árbol de trabajo W5 (comparado
contra el mismo HEAD; **0 eliminaciones**, sólo adiciones).

Review origen:
`.scratch/r1-05-impl/w5/VERIFICACION-SOL-COMMIT-R0-03-ANCHOR-DURABILITY-REVIEW-W5.md`
(2 CRITICAL, 1 MODERATE, 1 MINOR).

NO se tocó kernel/PLAN/SPEC. NO se reabrió W0-W4. NO commit. NO W6.

---

## 1. K-C1 — COBERTURA CONTIGUA (NK9.2 paso 4-bis / NK7.2) — **CLOSED**

### Diagnóstico
`cobertura_contigua_eventos(u, raiz, o=O)` estaba **implementada y exportada** pero **nunca
invocada** (código muerto). El COMMIT confirmaba sobre eventos VÁLIDOS no reclamados en `E[0:O]`.

### Corrección (aditiva)
- `preparar_commit`: tras `gate_completitud`/`_clasificar_todos_los_efectos` y **antes** de construir
  el `TARGET`, se mide `O = medir_prefijo_precommit(E)` (NK9.2 paso 4) y se ejecuta
  `cobertura_contigua_eventos(u, raiz, o=O)` (paso 4-bis). Fallo ⇒ `ErrorPrepareIlegal`
  (`"COMMIT BLOQUEADO: …"`), cero escrituras.
- `commit_unidad` (recovery): se ejecuta sobre `O = target_rec.estado.eventos_byte_offset` antes del
  despacho, para que recovery NO se salte la condición.
- Autoridad única del gate expuesta como `verificar_gates_precommit` (validar_U + cobertura).

### Evidencia
Reproducción pre-fix (PCOBERTURA): evento ajeno ⇒ `commit_unidad` = `PREDECESSOR, M.turno=1`.
Post-fix: `ErrorPrepareIlegal`, `M.turno=0`, `U` intacta, sin `C` apendado.

Matriz de regresión (`tests/test_commit_gates.py`):
- **C1-A** evento ajeno al principio ⇒ bloqueado, 0 escrituras. ✔
- **C1-B** evento ajeno entre reclamados ⇒ bloqueado. ✔
- **C1-C** evento ajeno al final de `[0:O]` ⇒ bloqueado; retry sigue bloqueado, 0 escrituras. ✔
- **C1-D** todos reclamados (predecesor confirmado con `O>0`) ⇒ gate pasa y commitea. ✔
- **C1-E** `reconciliar_unidad_existente` no lo salta ⇒ `RECHAZADO`. ✔
- **cobertura = `E[0:O]`**, no EOF: el propio `C` no cuenta. ✔

---

## 2. K-C2 — `validar_U` (NK6.4 C / NK9.3 paso 0 / N2) — **CLOSED**

### Diagnóstico
`PREPARE_LEGAL` (NK6.4) exige **(C)** `validar_U ⇒ VÁLIDO/CLASE_A`. `commit_unidad` y
`reconciliar_unidad_existente` **no la ejecutaban**: una `NORMAL COMPLETA` sin el efecto de cierre
`S.assistant` pasaba `gate_completitud` (vacuamente) y se confirmaba (N2 roto, e-ter).

### Corrección (aditiva)
- `validar_u_gate(u, campaña_id)`: delega en la autoridad **W3** `validar_U` (no reimplementa ningún
  check). No `CLASE_A`/`CLASE_B` ⇒ `(False, motivo)`.
- Se invoca en `preparar_commit` (paso 0-bis-2), en `commit_unidad` (tras `_cargar_actual_exigiendo`)
  y, por tanto, en `reconciliar_unidad_existente` (que cierra vía `commit_unidad`).
- `gate_completitud` documenta explícitamente que sólo cubre (A)/(B).

### Evidencia
Reproducción pre-fix (PE-TER): `NORMAL COMPLETA` sin cierre ⇒ `gate_completitud=True`,
`validar_U=False`, `commit_unidad` = `PREDECESSOR, M.turno=1`; `reconciliar` = `RECONCILIADO`.
Post-fix: `ErrorPrepareIlegal`, `M.turno=0`; `reconciliar` = `RECHAZADO`.

Matriz de regresión:
- **C2-A** `NORMAL COMPLETA` sin `S.assistant` ⇒ `gate_completitud True`, `validar_U False`,
  COMMIT bloqueado. ✔
- **C2-B** misma `U` por reconciliación ⇒ `RECHAZADO`. ✔
- **C2-C** `NORMAL` canónico (cierre `assistant`) ⇒ gate pasa y commitea. ✔
- **C2-D** `NORMAL COMPLETA` con rol `user` (no cierre) ⇒ bloqueado. ✔
- **C2-E** `preparar_commit` público ⇒ `validar_U` antes de TARGET, `U` sigue `CLASE-A`. ✔

Cross-gate: `validar_U` false **y** cobertura false ⇒ `ErrorPrepareIlegal`, 0 escrituras (el primer
gate corta; no se ejecuta el segundo por short-circuit del `raise`).

---

## 3. K-M1 — STRICT EOF / CORRUPT TAIL — **DEFERRED BY DESIGN**

### Adjudicación (binaria)
El gate estructural **0.b** (`validar_eventos_estricto` a EOF, NK8.3 paso 0.b / NK11.4-bis pregunta A)
pertenece a **`RECUPERAR_UNIDAD`**, que el PLAN §W11 asigna **íntegramente a W11**
(`src/dm_agent/nucleo/arranque.py::recuperar_unidad`, orden `R0-03 → validación estricta → prefijo →
reconciliación → atribución`). La ruta de COMMIT de W5 (NK9.2) **no incluye** 0.b; NK14 lo **asume**
ejecutado por el punto de entrada de recovery/arranque.

### Capas (distinción exigida)
| capa | autoridad | veredicto para `M` + `C` en `O` + cola corrupta |
|---|---|---|
| **A** Anchor | W3 `verificar_commit_event_confirmado` (NK1.3 r.1-bis) | **OK**: identifica `C` en `O`; no depende de la cola |
| **B** W2b física | `validar_eventos_estricto` (NK11.4) | **NO OK**: cola no termina en `\n` ⇒ `TRUNCADO` |
| **C** W5 cleanup | NK9.4/NK9.7 | Clasifica **TARGET** y retira `U`: el commit físico está demostrado |

NK9.4 **prohíbe** exigir `len(E)==O` y **prohíbe** tratar la cola posterior (legítima o no) como
corrupción **en el punto de commit**. El cierre del tiempo de ejecución del COMMIT no exige la
validez física a EOF; W11 la exigirá **antes** de recuperar. → **K-M1 FALSE POSITIVE / DEFERRED BY
DESIGN**.

### Congelación del boundary (test)
`tests/test_commit_gates.py::test_km1_w5_confirma_ancla_con_tail_corrupto_boundary` aserta las tres
capas simultáneamente: (B) `validar_eventos_estricto != OK`; (A) `preflight == TARGET`; (C) W5 cierra
con `despachos=0` y `unlink U`. Documenta que **W11** es responsable de rechazar/recuperar storage
corrupto en el arranque. **No** se implementó ningún gate W11 en W5.

---

## 4. K-min1 — MINOR (preservado)

`preflight_commit(u)` con `u` `CLASE-A` devuelve `INVALID` (NK9.4 dice que una `CLASE-A` no entra
aquí: se recupera por NK8.3). La ruta real (`commit_unidad`) hace `PREPARE` primero, así que no afecta
el comportamiento productivo. **No corregido** (no es necesidad directa).

---

## 5. C-W5-01 / C-W5-02 — no reabiertos

- **C-W5-01 FALSE POSITIVE:** `resolver_target_para_preflight` devuelve `M`; `preflight_commit` sigue
  distinguiendo `COMMIT_PENDIENTE` (C ausente) de `TARGET` (C presente). Intacto.
- **C-W5-02 CLOSED:** `O>0` + prefix + `C` + tail válido ⇒ `TARGET`, `0` despacho, `O`/`H` estables,
  sin duplicado. Test mantenido (`test_tail_posterior_valido_no_invalida_el_ancla`,
  `test_km1_...`).

---

## 6. GATES (post-corrección)

| gate | resultado |
|---|---|
| focal W5 (9 ficheros) | **85 passed** |
| W4 (`test_coordinador_*`, aborto) | 97 passed |
| W3 (7 ficheros) | 172 passed |
| W2b/W2a/W0b/W1 | 167 passed |
| audit rutas mutación | 63 passed |
| `ruff check` tracked (`git ls-files`) | All checks passed |
| `ruff check` paths W5 | All checks passed |
| `mypy src/dm_agent` | Success (81 files) |
| `check_linea_base` | ✓ |
| `check_perfil` | ✓ |
| `pytest -q` | **2688 passed** |

Baseline previo: 71 focal / 2674 full (baseline). Nuevos: 85 focal / 2688 full (+14 `test_commit_gates.py`).

`git diff --stat src/`: `coordinador.py +404`, `transicion.py +44` (0 eliminaciones).

---

## 7. AUTORREVIEW

1. `cobertura_contigua_eventos` invocada — **sí** (preparar_commit 4-bis + commit_unidad). ✔
2. Evento válido no reclamado bloquea commit — **sí** (C1-A/B/C/E). ✔
3. `validar_U` invocada en prepare/commit/reconciliation — **sí**. ✔
4. e-ter inválida bloquea — **sí** (C2-A/B/D/E). ✔
5. Ambos failures ⇒ 0 writes — **sí** (cross-gate). ✔
6. C-W5-01 closed — **sí**. ✔
7. C-W5-02 closed — **sí**. ✔
8. K-M1 veredicto binario — **DEFERRED BY DESIGN**. ✔
9. Success M→C intacto — **sí** (P4/P6/P7/P9/P10 + focal). ✔
10. Retry no duplicate — **sí** (P10: 1 evento). ✔
11. Timestamp/id estables — **sí** (P6: `T1` conservado). ✔
12. Anchor intacto — **sí** (P9). ✔
13. W4 current authority — **sí** (P12-style stale-U sigue fail-closed). ✔
14. 0 W6 general producers — **sí**. ✔
15. 0 startup — **sí** (0.b no implementado; frontera W11). ✔
16. 0 main-loop — **sí**. ✔

---

## 8. VEREDICTO

- **K-C1 CLOSED** (cobertura contigua ejecutada en COMMIT y recovery).
- **K-C2 CLOSED** (`validar_U` ejecutada en COMMIT/reconciliation).
- **K-M1 ADJUDICADO Y CERRADO** (DEFERRED BY DESIGN; test de boundary).
- **K-min1** preservado (MINOR).
- **C-W5-01 FALSE POSITIVE — CLOSED** (no reabierto).
- **C-W5-02 CLOSED** (no reabierto).
- 0 Critical, 0 Moderate conocidos.
