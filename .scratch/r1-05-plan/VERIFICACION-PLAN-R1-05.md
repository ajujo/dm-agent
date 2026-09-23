# VERIFICACIÓN DEL PLAN R1-05 — autoreview y simulación de ejecución (actualizado tras corrección F1–F7)

> **Documento NO normativo.** Verificación interna del PLAN
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` contra el kernel canónico
> `doc/specs/2026-09-22-r1-05-kernel-normativo.md` y contra el árbol real en HEAD `b19521e`.
> Un PLAN no se declara terminado sin esta simulación (encargo, sección PLAN SELF-REVIEW).
>
> **Estado: ACTUALIZADO** para reflejar el orden de 19 waves tras la corrección dirigida (F1–F7) del
> `.scratch/r1-05-plan/VERIFICACION-SOL-PLAN-R1-05.md`. Adjudicación detallada en
> `.scratch/r1-05-plan/ADJUDICACION-CORRECCION-PLAN-R1-05.md`.

---

## 0. Orden vigente (tras corrección)

```
W0a baseline
W0b harness
W1a M v2 / frontiers schemas + migrador + test_esquemas_f3
W1b TurnoPendiente / effects schemas
W2a durable filesystem primitives
W2b strict validation / TestigoStorage
W3 validar_U / classifiers / atribuir_tail / frontiers / ancla
W4 coordinator + atomic APPLIED publication + recovery + clean-abort NK13
W5 commit / R0-03 / ConfirmedEventAnchor (+ turno.confirmar interna, SIN registro)
W6 S/N/E/CREATE producers
W7 tool planning / LLMToolBatch / ToolInvocationPlan
W8a Phase 0 read-only validation
W8b PUBLIC/INTERNAL capability + identity/campaign binding + registry gate
W9 main loop NORMAL
W10 bitacora derived projection
W11 startup + bootstrap
W12 product guards / escape hatches
W13 E2E crash matrix
W14 final conformance
```

La secuencia enumerada por la corrección dirigida tiene **19 waves** (la directiva rotula «18» por un
miscount; prima la secuencia explícita, cuya regla obliga a no cambiar el orden ni suprimir waves).

## 1. Método

Se simula la ejecución de las waves en orden y se responde, para cada una, las seis preguntas del
encargo:
1. ¿introduce un writer sin recovery?
2. ¿introduce schema writer sin reader?
3. ¿producer output pasa validator?
4. ¿crash deja estado recuperable?
5. ¿depende de código de una wave futura para ser seguro?
6. ¿commit es bisectable?

Además: 0 decisiones semánticas nuevas; frontera R1-06 explícita; baseline gates reales;
correspondencia writer→recovery y schema→reader; **y las invariantes introducidas por la corrección**:
I-W13 (ninguna tool INTERNAL expuesta en un commit intermedio) e I-W14 (ninguna publicación de
`APPLIED` con frontera stale).

## 2. Simulación wave a wave

### W0a — Baseline congelado
Test-only. Bisectable. **OK.**

### W0b — Harness
Sólo infra de test, autovalidada por `test_r1_05_harness_selfcheck.py`. **OK.**

### W1a — `M` v2 + fronteras + migrador (forma)
1. No writer productivo. 2. El schema `M` v2 tiene reader (gate + `PruebaManifest` en W1b). 3. n/a.
4. n/a. 5. No. 6. Tipos puros; se actualiza `test_esquemas_f3.py` en la misma wave (**F6 cerrado**).
**OK.**

### W1b — `U` + efectos + tool batch + testigo
Tipos puros; discriminante A/B por round-trip. **OK.**

### W2a — Primitivas durables
Funciones nuevas sin consumidor; crash-test propias. **OK.**

### W2b — Validadores estrictos + testigo + clasificación
Sólo lectura/medida; gate previo a cualquier writer de `U`; base de `storage_limpio_respecto_al_begin`.
**OK.**

### W3 — `validar_U` + clasificadores + `atribuir_tail` + frontera/ancla
Módulos puros; `validar_U` disponible antes de cualquier producer; `construir_snapshot_aplicado`
**incluye ya la coherencia `APPLIED`+frontera** (base de I-W14). **OK.**

### W4 — Coordinator + publicación atómica + recovery + clean-abort
1. Producers sí; **recovery + clean-abort EN LA MISMA WAVE**. 2. Readers/validators previos (W1-W3).
3. Sí (`validar_U` W3). 4. Sí (crash de BEGIN/inscripción/publicación se adjudica). 5. No. 6. Módulo
nuevo sin llamada productiva; **no existe estado intermedio `APPLIED`+frontera stale** (F4 cerrado).
**OK.**

**Verificación I-W14 (F4):** `publicar_efecto_aplicado` (W4) es la **única** función que publica
`APPLIED`, y publica el snapshot coherente (efecto APPLIED + frontera avanzada del fold S/N/E) en una
sola escritura. No hay una versión intermedia (la antigua W4a/W4b queda fusionada). **OK.**

**Verificación F2 (NK13):** `aborto_limpio_permitido`/`storage_limpio_respecto_al_begin` en
`estado/aborto.py`, con `test_aborto_limpio.py` (cláusulas exactas, closed set `{TOOL, CONTROL_CIERRE}`,
precedencia REPLAY vs ABORTO). **OK.**

### W5 — Commit / R0-03
1. Writer de commit + recovery (`preflight_commit`). 2. Sí. 3. Sí. 4. Sí (M-before-C → COMMIT_PENDIENTE).
5. No. 6. El commit existe pero no lo invoca el bucle; **`turno.confirmar` NO se registra** — el
coordinador la llama directamente, así que **no** entra en `esquemas_disponibles` ni es alcanzable por
`/tool`/LLM (**I-W13 satisfecha en W5**). `test_turno_confirmar_no_expuesta.py` lo verifica. **OK.**

### W6 — Producers S/N/E/CREATE
1. Writers + recovery (W3/W4). 2-4. Sí. 5. No. 6. Producers nuevos sin llamada del bucle (W9).
**OK.**

### W7 — Tool planning
1. Writer de `tool_batch`/`tool_plans` + recovery (continuación desde el plan). 2-4. Sí. 5. No.
6. Vía `ctx.tx` inyectado hasta W9. **OK.**

### W8a — FASE 0 read-only
Puro; sin writer; gate (bloque A) antes del BEGIN. **OK.**

### W8b — PUBLIC/INTERNAL + binding + registro gate
1. No writer durable; es un **gate**. 2. Sí. 3. Sí. 4. n/a. 5. No. 6. **`turno.confirmar` se registra
por primera vez aquí, ya con el gate `EXTERNAL` presente** (F1 cerrado; I-W13). **OK.**

**Verificación I-W13 (F1):** el único commit donde `turno.confirmar` entra en el registro es W8b, y lo
hace junto al gate (`esquemas_disponibles` omite INTERNAL; `dispatch_api` rechaza INTERNAL externo).
`test_capacidad_internal.py` demuestra: PUBLIC visible/invocable; INTERNAL no aparece/no invocable
externamente; `turno.confirmar` rechazado desde entrada externa; llamada interna legítima sigue
funcionando. **No hay ventana de exposición externa.** **OK.**

### W9 — Main loop
**FASE 0 (W8a) y gate (W8b) ya existen**; recovery ya existe (W4-W7). 1. Cambio de comportamiento de
producto, con recovery presente. 5. No. 6. Bisectable con justificación (test existentes actualizados
en la wave). **OK.**

### W10 — Bitácora
Proyección pura + regeneración; recovery misma wave. **OK.**

### W11 — Startup + bootstrap
**Bitácora (W10) ya existe**; el escalón 8 invoca `regenerar_bitacora` existente (F3 cerrado). Recovery
=`RECUPERAR_BOOTSTRAP_CLASE_A` + `preflight` + `regenerar_bitacora`. **OK.**

**Verificación F3:** el escalón 8 de NK11.2-bis se implementa en W11 y consume `regenerar_bitacora`
(W10). No hay referencia a helper futuro. La circularidad anterior (W10↔W12) desaparece. **OK.**

### W12 — Product guards
Se cierran escapes **después** de que el nuevo path (W9 main loop + W8b gate) sea funcional. **OK.**

### W13 — Crash matrix
Test-only. **OK.**

### W14 — Conformance/docs
Sin features. **OK.**

## 3. Correspondencia writer → recovery (regla fundamental)

| writer (wave) | recovery (wave) |
|---|---|
| `U` BEGIN/efectos (W4) | `recover_effect` + `recuperar_unidad` (W4) |
| `APPLIED`+frontera (W4) | re-adjudicación + reconstrucción coherente (W4), I-W14 |
| aborto limpio (W4) | predicado NK13 + `verificar_testigo` (W4/W2b) |
| commit `M`/`C` (W5) | `preflight_commit` (W5) |
| `S`/`N`/`E`/`CREATE` producers (W6) | clasificadores (W3) + `recover_effect` (W4) |
| `tool_batch`/`tool_plans` (W7) | continuación desde el plan (W7) |
| turno productivo (W9) | recovery de W4-W7 + continuación por fase |
| bootstrap + proyección (W11) | `RECUPERAR_BOOTSTRAP_CLASE_A` + `preflight` + `regenerar_bitacora` (W11/W10) |

**Todos** los writers tienen recovery **antes o en la misma wave**. Ninguno depende de una wave futura.
**`turno.confirmar` no empieza a ser alcanzable externamente en ningún commit**: existe internamente
desde W5 y se registra con el gate en W8b (I-W13).

## 4. Correspondencia schema → reader

| schema (wave) | reader/validator (wave) |
|---|---|
| `M` v2 (W1a) | gate de versión (W1a) + `PruebaManifest` (W1b) + `validar_U` (W3) |
| `U`/`EfectoPersistido`/etc. (W1b) | `validar_U` (W3) |
| `TestigoStorage` (W1b) | `verificar_testigo` (W2b) + `storage_limpio_respecto_al_begin` (W4) |
| `FaseEjecucion` (W1b) | `validar_U` e-ter (W3) |
| `LLMToolBatch`/`ToolInvocationPlan` (W1b) | `validar_U` f-quater (W3) |

**Ningún** schema se escribe antes de tener reader/validator.

## 5. Decisiones semánticas nuevas

Recuento: **0.** Fronteras/offset/huella citan NK1.1/NK1.3/K1.3-bis/NK7.4; orden es NK1.5-bis-2;
clean-abort/residuo es NK13/NK1.11/bis (allowlist del kernel, vacía; no se relaja). Ninguna wave
contiene «el implementador decidirá…» sobre durable schema, recovery, replay, phases, tool ordering,
clean-abort, campaign binding, commit o frontiers.

## 6. Frontera R1-06

Explícita en el PLAN §10 y en el RECON §8. **`scripts/migraciones/001_*` se mantiene exactamente en el
boundary verificado por el Sol review:** NK14.1 lo manda en R1-05 en forma (cero migración de storage
real); la migración productiva legacy es R1-06. No se "arregla" el falso positivo.

## 7. Baseline gates

`pytest -q` (2035 passed), `ruff check .` (limpio), `mypy src/dm_agent` (limpio),
`scripts/check_perfil.py` (verde), `scripts/check_linea_base.py` (verde), `make check`.
`ruff format --check` no es gate (32 ficheros preexistentes). Ningún baseline failure bloqueante.

## 8. Verificación de dependencias reales

El PLAN declara en §6 por qué la secuencia se ha reconstruido y reordenado:
- W0 partida (baseline/harness).
- W1 partida (`M` / `U`).
- W2 partida (bytes / lectura).
- **W4 = fusión de las antiguas W4a+W4b** (F4): coordinator+recovery+clean-abort+publicación atómica
  en un solo commit.
- **W8a/W8b = antiguas W9a/W9b, ANTES de W9** (F1+F5): FASE 0 y gate antes del main loop.
- **W10 (bitácora) ANTES de W11 (startup)** (F3).
- **W12 guards** tras el path funcional.

Ninguno de los ajustes introduce una dependencia hacia delante.

## 9. Riesgos residuales

- R-C1..R-C8 del RECON §7. Todos con mitigación en wave. Ninguno bloquea.
- **Critical: 0. Moderate: 0.**

## 10. Veredicto de la verificación

Todas las preguntas de self-review responden de forma no problemática. Cero decisiones semánticas
nuevas. Todos los writers con recovery anterior o simultáneo. **NK13 con propietario (W4).** **FASE 0 +
gate antes del main loop (W8a/W8b → W9).** **`PUBLICAR_EFECTO_APLICADO` + fold en W4 (I-W14).**
**Bitácora antes del startup (W10 → W11).** **`turno.confirmar` nunca expuesta externamente en un
commit intermedio (I-W13).** Waves bisectables. Crash testing explícito. Frontera R1-06 intacta.

**La verificación no encuentra ningún Critical ni Moderate. El PLAN queda LISTO PARA CLOSURE REVIEW.**

---

## Anexo — comprobaciones empíricas realizadas

| comprobación | comando | resultado |
|---|---|---|
| HEAD | `git rev-parse HEAD` | `b19521e52edaa2a6a02fac58d01e460e676c895f` |
| symbols R1-05 en `src/` | `grep -rn` (17 nombres) | 0 ocurrencias |
| baseline suite | `pytest -q` | 2035 passed |
| lint | `ruff check .` | All checks passed |
| tipos | `mypy src/dm_agent` | Success (65 ficheros) |
| perfil | `python scripts/check_perfil.py` | ✓ |
| regresión | `python scripts/check_linea_base.py` | ✓ sin re-anclar |
| formato | `ruff format --check .` | 32 ficheros (NO gate) |
| NK13 en PLAN | `grep -c` | > 0 (W4) |
| `aborto_limpio_permitido`/`storage_limpio` en PLAN | `grep -c` | > 0 (W4) |
| waves headers | `grep -c "^### W"` | 19 |
