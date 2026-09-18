# R1-04 — evidencia del proceso de SPEC

Ticket: R1-04 "selector persistente de campaña". Proceso: SPEC (fases 1-11) y PLAN; sin implementación.

- SPEC: `doc/specs/2026-09-17-r1-04-selector-persistente-campana.md` (v11, CERRADA).
- `spec-review-{1..10}.md`: veredictos literales de cada ronda del `spec-reviewer` independiente.
- `SPEC-v7-backup.md`: copia de la v7 aprobada (usada por la ronda 10 para verificar el núcleo).

## Resumen de rondas

| ronda | veredicto | BLOCKING | notas |
|---|---|---|---|
| 1 | CHANGES REQUIRED | 3 (F1-F3) | +7 non-blocking (F4-F10) |
| 2 | CHANGES REQUIRED | 0 | 8 CLOSED, F7/F8 PARTIAL, N1-N8 |
| 3 | CHANGES REQUIRED | 0 | 7 |
| 4 | CHANGES REQUIRED | 0 | 7 |
| 5 | CHANGES REQUIRED | 0 | 7 |
| 6 | CHANGES REQUIRED | 0 | 4 |
| **7** | **APPROVED FOR PLANNING** | **0** | diseño aprobado |
| 8 | CHANGES REQUIRED | 0 | 12 (cola de A-1..A-8) |
| 9 | CHANGES REQUIRED | 0 | 9 (cola de la 8) |
| **10** | **APPROVED FOR PLANNING** | **0** | **CERRADA** |

## Decisiones de autor A-1..A-8 (v8..v11)

A-1 ruta ASCII `storage/seleccion_campana.json` (campo `campaña_id`).
A-2 resolver: contrato fijo, ubicación a PLAN, sin superficie pública accidental.
A-3 solo `--campaña`, sin alias `--campana`.
A-4 `--continuar` con campaña distinta ⇒ error temprano; vínculo sesión↔campaña (D-13).
A-5 aviso legacy siempre por stderr (D-14).
A-6 `--campaña` NO acepta legacy; única excepción = fallback campaña_activa.
A-7/A-8 G-S protege cinco propiedades explícitas.

## Ratificaciones del PLAN R1-04 (cerradas)

`plan_check` → **PASS (0 findings)**.

| id | decisión | estado |
|---|---|---|
| **R-PLAN-1** | Gate de formato = `python -m ruff format --check src tests scripts` (SPEC §17 acotada). Razón documentada: Markdown/untracked ajenos hacen rojo `ruff format --check .` en el árbol de trabajo (en `git archive ba66634` son **9** Markdown; en el árbol de trabajo **28** = 9 tracked + 19 untracked de `.qwen/`/`.scratch/`), ninguno de R1-04. Sin housekeeping de `.qwen/`, `.claude/` ni otros untracked. | **RATIFICADA por el autor** |
| **R-PLAN-2** | D-13 **no se relaja**. Semántica autoritativa: toda sesión nueva del flujo productivo R1-04 queda vinculada a la campaña resuelta; `campaña_id` en la primera línea/registro; `nueva_sesion`/`SesionInteractiva` lo proporcionan siempre. `Sesion.crear` mantiene `campaña_id` opcional **solo** como excepción de API interna para los **71 callers históricos de test** (único caller productivo: `nucleo/bucle.py:334`), con **guard T-CLI-14**. No se cambia la SPEC. | **CERRADA (sin desviación)** |
| **R-PLAN-3** | Variante del `try` de `cli.py` (ampliar el try para cubrir el despacho), conservando el contrato observable: captura `ErrorSeleccionInvalida`/`ErrorResolucionCampaña`, mensaje accionable, `return 2`, sin traceback, sin `except Exception`. | **ACEPTADA** |

Evidencia de callers de `Sesion.crear` (R-PLAN-2): `grep -rn 'Sesion.crear' src/ tests/`
→ productivo: `src/dm_agent/nucleo/bucle.py:334` (`nueva_sesion`); históricos: 71 en `tests/**`
(montaje de escenario). Ningún camino productivo nuevo sin `campaña_id` (guard T-CLI-14).

---

# Evidencia de implementación — W0..W7 (waves)

Ticket: R1-04. Rama: `feat/r1-04-selector-campana`. Rango: `ba66634..5ed3f1f`.
Cada wave es un commit **verde** con su rojo archivado (decisión R1-02, PLAN regla 1).
El rojo se **ejecuta y archiva antes** de la implementación.

| wave | commit | asunto | evidencia (`.scratch/r1-04/wave-N/`) |
|---|---|---|---|
| **W0** | `ae7f638` | versiona el esquema del artefacto de selección | `red-t-es.txt`, `verde-t-es.txt`, `verde-suite.txt`, `c2-ast-src.txt`, `bisectabilidad.txt`, `code-review.txt` |
| **W1** | `8b5cbe1` | añade el escritor único del artefacto y la guarda G-S | `red-t-sel.txt`, `red-g-s.txt`, `verde-t-sel.txt`, `verde-g-s.txt`, `gs-experimentos.txt`, `verde-suite.txt`, `linea-base.txt`, `v-2.txt`, `v-3.txt`, `v-5.txt`, `correccion-version-gate.txt`, `bisectabilidad.txt` |
| **W2** | `ae2b4be` | enumera las campañas registradas en `GestorEstado` | `red-t-res-1-2.txt`, `verde-t-res-1-2.txt`, `verde-suite.txt`, `negativos.txt`, `correccion-review.txt`, `bisectabilidad.txt` |
| **W3** | `3c24a7a` | resuelve la campaña con precedencia explícita | `red-t-res-3-8.txt`, `verde-t-res-3-8.txt`, `verde-suite.txt`, `mutaciones-precedencia.txt`, `correcciones-review.txt`, `bisectabilidad.txt` |
| **W4** | `849f281` | cablea `--campaña`, la persistencia y errores sin traza | `red-t-cli.txt`, `verde-t-cli.txt`, `verde-suite.txt`, `c1-proyecto-sha-before.txt`, `v-1.txt`, `report-vs-tree.txt`, `correcciones-review.txt`, `bisectabilidad.txt` |
| **W5** | `8b84a8a` | fija la campaña estable por sesión y sin default | `red-t-cli-3-5.txt`, `verde-t-cli-3-5.txt`, `verde-suite.txt`, `v-4.txt`, `mutaciones-sensibilidad.txt`, `correcciones-review.txt`, `bisectabilidad.txt` |
| **W6** | `eb30520` | vincula sesión y campaña y falla al continuar otra | `red-t-cli-9-11.txt`, `verde-t-cli-9-11.txt`, `verde-suite.txt`, `concurrencia-decision.txt`, `mutaciones.txt`, `report-vs-tree.txt`, `baseline-restored.txt`, `correccion-r3-apertura.txt`, `correcciones-review.txt`, `correcciones-review-r4.txt`, `bisectabilidad.txt`, **`recovery-orphan-run/`** (evidencia DESCARTADA, ver abajo) |
| **W7** | `5ed3f1f` | avisa la deprecación del fallback `campaña_activa` | `red-t-cli-12.txt`, `verde-t-cli-12.txt`, `verde-suite.txt`, `mutaciones.txt`, `report-vs-tree.txt`, `correcciones-review.txt`, `bisectabilidad.txt` |
| **W8** | _(cierre documental)_ | docs, gates y conformance final | `verde-suite.txt`, `bancos-focales.txt`, `c9-diff.txt`, `format-drift.txt`, `matriz-conformance.md`, `bisectabilidad.txt`, `w8-diff.patch`, `w8-manifest.txt` |
| **W8c** | `13abfba` | **micro-wave correctiva** (N1): traduce `ErrorSesionInvalida` en el borde `nueva_sesion`; corrige el docstring N2 | `red-n1.txt`, `verde-n1.txt`, `mutaciones.txt`, `verde-suite.txt`, `bisectabilidad.txt`, `w8c-diff.patch` |

**Re-verificaciones V-1…V-5 (SPEC §14)** archivadas en su wave: `v-1.txt` (W4),
`v-2/v-3/v-5.txt` (W1), `v-4.txt` (W5).

## W6 — run huérfano `8d0f5009` (DESCARTADO / FORENSE)

`.scratch/r1-04/wave-6/recovery-orphan-run/` contiene los ficheros `*.orphan` de un
**primer intento de W6 descartado**, más su `README.txt` y `diagnostico.md`. **No** es
evidencia de resultado: documenta un fallo y su recuperación.

Hechos que el marcado deja explícitos (y que **no** se maquillan ni se borran):

- **run huérfano `8d0f5009`** — dispatch de correcciones ronda 4 sobre W6; quedó wedged
  (> 600 s sin actividad) y luego desapareció («Async run not found»).
- **snapshot rechazado** — el run había editado `bucle.py`, `sesion.py` y dejado
  `tests/test_sesion_campana.py` sin commitear (HEAD seguía en `8b84a8a`); **ninguno** de
  esos cambios se conservó como base.
- **deadlock del test** — `test_f1_el_perdedor_espera_la_cabecera_y_no_puede_apendar_antes`
  colgaba pytest: el hilo perdedor lanzaba una excepción esperada sin `try/finally`, así que
  nunca liberaba al ganador y `join()` esperaba para siempre. Diagnóstico con `faulthandler`.
- **restauración a `8b84a8a`** — selectiva (`git checkout HEAD -- <paths>` + `rm` del test),
  **sin** `reset --hard` ni `clean -fd`; árbol limpio y baseline verde (1979 passed).
- **segundo intento desde baseline limpio** — W6 se repitió desde SPEC/PLAN; la W6 válida
  **no usa hilos**: la publicación de la cabecera se prueba de forma determinista
  (`concurrencia-decision.txt`).
- **ningún código del run huérfano usado como base** — la W6 válida se derivó de SPEC/PLAN y
  sus tests; el diff huérfano no se copió.

La evidencia negativa **forma parte de la trazabilidad** del ticket y se versiona
identificada como DESCARTADA, nunca como resultado verde.

---

# W8 — estado de cierre (post-W8c, sin commitear)

- **HEAD/base de cierre:** `13abfba` (`fix: traduce ErrorSesionInvalida en el borde de nueva_sesion`).
- **Rango R1-04:** `ba66634..13abfba` (W0–W7 + W8c correctivo).
- **Suite final:** **2035 passed** (2031 en W7 + 4 tests N1 de W8c). `check_linea_base.py` rc=0 sin re-anclar.
- **Conformance adversarial (GPT-5.6 Sol, contexto fresco):** ronda 1 → `GAPS` (G1..G4); rondas 3–4
  (tras W8c) → **CONFORMS / SHIP**, 0 Critical / 0 Moderate / 0 blockers.

## Disposición final de los hallazgos

| id | hallazgo | disposición final |
|---|---|---|
| **G1** | `listar_campañas`/`campañas_ilegibles` sin consumidor productivo | **DEUDA/HANDOFF ACEPTADA**: la enumeración es una superficie productiva/API de R1-04 (contrato T-RES-1/T-RES-2 cubierto); **no** se crea un consumidor artificial; el consumo/UX se difiere a R9. No se toca producto. |
| **G2** | coercición de `version_schema` | **Falsa alarma**: precedente `Campaña`/`Aventura` idéntico; SPEC §4.6 glosa «estricto» con `extra="forbid"`. |
| **G3** | «atomicidad `O_EXCL`» sobreafirmada | **Corregido** (docs): exclusividad de creación, no publicación atómica. |
| **G4** | `w8-diff.patch` incompleto | **Corregido**: el patch incluye los ficheros nuevos. |
| **G5** | doc del esquema mezclaba `list[str]`/`list[Path]` | **Corregido** (docs). |
| **N1** | `ErrorSesionInvalida` escapaba como traza por `nueva_sesion` (C-15) | **RESUELTO en W8c** (`13abfba`). |
| **N2** | docstring de `Sesion.crear` sobreafirmaba atomicidad | **RESUELTO en W8c** (solo docstring, cero cambio funcional). |

## Cómo se descubrió N1 (no borrar esta evidencia)

N1 **no** estaba en el plan: apareció durante **W8/conformance** (ronda 2 del reviewer). Se reprodujo
**end-to-end**, se **detuvo W8** y se abrió la micro-wave **W8c**, que se corrigió **antes del
cierre**. La evidencia del hallazgo previo al fix se conserva en `.scratch/r1-04/wave-8c/red-n1.txt`.
El PLAN lo registra en su nota de cierre append-only: el resultado real añade **+1 commit correctivo
extraordinario** al esquema «nueve waves / diez commits» original (que se conserva como plan original).
