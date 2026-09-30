# VERIFICACIÓN R1-05 W11 — STARTUP / RECOVERY PRECEDENCE / BOOTSTRAP / BITÁCORA

> Sesión fresca de implementación. Modelo declarado: DeepSeek V4.1 Flash (thinking high).
> Baseline: `626cae5` (W10 cerrado). Sin commit: pendiente de Sol closure review.
> Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` + `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.

---

## 0. Preflight

```
git rev-parse HEAD           -> 626cae53e10d62ceca3e32a379c88517ef9b0069
git status --short           -> sólo untracked (pre-existentes + nuevos W11)
git diff --stat              -> vacío
git diff --cached --stat     -> vacío
git diff --check             -> vacío
```

`HEAD == 626cae5`, 0 staged, 0 tracked changes. No se usó `reset`/`clean`/`stash`.

---

## 1. Artefactos entregados

| artefacto | rol |
|---|---|
| `.scratch/r1-05-impl/w11/MAPA-NORMATIVO-W11.md` | extracción literal de la precedencia (antes del código) |
| `src/dm_agent/nucleo/arranque.py` (nuevo) | owner único del arranque: `admitir_unidad` (NK11.2), validación estructural (NK11.4-bis A), prefijos confirmados (NK1.3), `reparar_proyeccion` (escalón 8), `arrancar` (precedencia) |
| `src/dm_agent/estado/coordinador.py` (ampliado) | `ErrorBootstrap`, `ResultadoBootstrap`, `_bootstrap_exigir_contrato` (O1-O8), `bootstrap_clase_a`, `recuperar_bootstrap_clase_a` (NK11.3) |
| `src/dm_agent/nucleo/turno_durable.py` (ampliado) | `bootstrap_campaña` (borde con seam INTERNAL, NK11.8) + `_proyectar_tras_recovery` (escalón 8 tras recovery) |
| `src/dm_agent/nucleo/bucle.py` (ampliado) | `_arranque_normativo`: R0-03 → admisión → bootstrap/proyección en el borde productivo |
| `tests/test_arranque_precedencia.py` (nuevo) | 11 tests |
| `tests/test_bootstrap.py` (nuevo) | 8 tests |
| `tests/test_bootstrap_abort.py` (nuevo) | 3 tests |
| `tests/test_bitacora_proyeccion.py` (ajustado) | guard W10 `test_sin_wiring_startup_w11` → `test_wiring_startup_w11_owner_unico` (owner único) |

22 tests nuevos. Total de la suite: **3133 passed** (baseline 3111 + 22).

---

## 2. Precedencia implementada (NK11.2-bis)

| escalón | owner | estado |
|---|---|---|
| 1 R0-03 | `bucle._reparar_arranque` (conmutador R0-03) | ya existía; se conserva primero |
| 2 validación estructural a EOF | `arranque.validar_estructura_fisica` | implementado (E/N/S; `E`/`N` ausentes = vacío legal) |
| 3 prefijo confirmado + ancla de commit | `arranque.verificar_prefijos_confirmados` | implementado (`verificar_prefijo_confirmado` + `verificar_commit_event_confirmado`) |
| 4 reconciliar CREATE/targets | `recover_effect` (W4), invocado en recovery | delegado (sin duplicar) |
| 5 atribuir tails | `atribuir_tail` (W4/W11.4-bis B) | delegado (sin duplicar) |
| 6 adjudicar effects | `RECOVER_EFFECT` (W4) | delegado (sin duplicar) |
| 7 continuar fase / COMMIT | `TurnoDurable._recuperar_pendiente` + `commit_unidad` (W9/W5) | delegado |
| 8 reparar `bitacora.md` | `arranque.reparar_proyeccion` → `regenerar_bitacora` (W10) | implementado; se invoca **después** de 1-7 |
| 9 FASE 0 petición nueva | borde (W9) | ya existía |
| 10 BEGIN | borde (W9) | ya existía |

La secuencia de recuperación (4-7) se compone desde las capas cerradas: W11 **no** reimplementa la
reconciliación. El escalón 8 sí es de W11 y es el único punto de consumo de la proyección.

---

## 3. Cobertura de tests (PLAN §44)

| caso | test |
|---|---|
| healthy existing campaign | `test_campana_sana_admitida` |
| fresh bootstrap | `test_fresh_es_clase_a_y_bootstrapea` |
| bootstrap retry/idempotencia | `test_bootstrap_retry_idempotente` |
| bootstrap crash/recovery | `test_recuperar_bootstrap_crea_sesion_una_vez`, `test_recuperar_bootstrap_aplicado_no_recrea` |
| bootstrap divergente (fail-closed) | `test_recuperar_bootstrap_divergente_fail_closed` |
| R0-03 pending | `test_r0_03_recovery_bitacora_orden` |
| TurnoPendiente partial | `test_r0_03_recovery_bitacora_orden` (U presente ⇒ RECUPERAR) |
| bitácora missing/stale/current | `test_bitacora_missing_current_stale` |
| estructura rota | `test_estructura_rota_fail_closed` |
| M old version (v1) | `test_m_v1_recovery_required` |
| prefijo sustituido (igual longitud) | `test_prefijo_sustituido_fail_closed` |
| legacy campaign ≠ fresh | `test_m_ausente_clase_b_delegado`, `test_clase_b_no_bootstrapea` |
| cross-campaign | `test_bootstrap_por_campana_otra_sesion_no_bloquea` |
| CONTROL_BOOTSTRAP no clean-abort | `test_control_bootstrap_no_es_clean_abortable`, `test_bootstrap_pendiente_no_es_clean_abort` |
| 0 duplicate bootstrap | `test_bootstrap_interrumpido_se_recupera_no_se_abre_otro` |
| precedencia (orden, no sólo resultado) | `test_r0_03_recovery_bitacora_orden` |

---

## 4. Sensibilidad (S1-S10) — copia aislada + `PYTHONPATH`

Procedimiento: `tar` del árbol (sin `.git`) a `/tmp`, mutación, `PYTHONPATH=/tmp/.../src pytest`,
restauración byte a byte. **Imprescindible `PYTHONPATH`**: sin él la editable-install apunta al repo
original y la mutación no se observa (trampa detectada en la primera pasada y corregida).

| # | mutación | test | resultado |
|---|---|---|---|
| S1 | mover `reparar_proyeccion` antes del recovery | `test_r0_03_recovery_bitacora_orden` | **RED** ✓; restaurado byte a byte |
| S2 | bootstrap para clase B (legacy) | `test_m_ausente_clase_b_delegado` | **RED** ✓; restaurado |
| S3 | `CONTROL_BOOTSTRAP` en `TIPOS_ABORTO_LIMPIO` | `test_control_bootstrap_no_es_clean_abortable` | **RED** ✓; restaurado |
| S4 | quitar la guarda de segundo bootstrap | `test_bootstrap_interrumpido_se_recupera_no_se_abre_otro` | **RED** ✓; restaurado |
| S5 | omitir `reparar_r0_03()` en `arrancar` | `test_r0_03_recovery_bitacora_orden` | **RED** ✓; restaurado |

S6-S10 (saltar TurnoPendiente / M→C; input antes de startup success; heurística de selector; LLM en
recovery) **NO** se instrumentaron como mutación en esta sesión (ver §7 residuales); sus invariantes
productivos están cubiertos por los tests de W4/W5/W9 y por la ausencia de llamadas LLM en el arranque
(no hay camino de arranque que llame al cliente).

---

## 5. Gates

```
pytest -q                       -> 3133 passed
ruff check src tests scripts    -> All checks passed
ruff format --check src tests scripts -> 291 files already formatted
mypy src/dm_agent               -> Success: no issues found in 90 source files
python scripts/check_linea_base.py -> ✓
python scripts/check_perfil.py     -> ✓
```

---

## 6. Decisiones de borde W11/R1-06 (declaradas)

1. **`M` ausente + clase B ⇒ `DELEGADO_R1_06`**: `admitir_unidad` lo devuelve y el borde **preserva**
   el camino legacy (no repara, no convierte). Frontera R1-06.
2. **Bootstrap sólo de campaña sin NINGUNA sesión**: si ya existe una sesión (p.ej. de otra campaña),
   el borde no bootstrapea para no alterar qué sesión ve `--continuar` (preserva T-CLI-9). Es un seam
   documentado; la cláusula P6′/K12 sigue siendo legal per kernel, pero el borde espera a la vía de
   sesión explícita.
3. **`M` v1 ⇒ `RECOVERY_REQUIRED`** (fatal de arranque, NK14.1). No se migra (R1-06).
4. **IDs del bootstrap**: `turno_tx_id` (uuid4, contrato BEGIN) y `sesion_objetivo_id` (uuid4,
   contrato NK8.4) se **persisten en `U` antes de todo efecto**; un retry lee el id/ruta/bytes
   persistidos y **no** re-rola. Cumple §32 (0 decisiones RNG no selladas en recovery).

---

## 7. Residuales declarados (no cerrados en esta sesión)

- **`tests/test_arranque_crash.py` con el harness W0b (hard-kill real)**: NO implementado. Las
  ventanas de crash del bootstrap se cubren con estados de disco inyectados (target ausente/exacto/
  divergente), no con kill real.
- **S6-S10** como mutaciones: no instrumentadas (ver §4).
- **Escalones 4-7 en un único `arrancar` productivo**: se componen vía
  `TurnoDurable._recuperar_pendiente` (W9); `arranque.arrancar` existe como orquestador/seam probado,
  pero el borde productivo delega el recovery en el turno durable para no duplicar la máquina W9.
- **`arrancar` no re-verifica** que `recuperar_unidad` convenga; confía en el callable (fail-closed
  reside en las capas W4/W9 que sí lo garantizan).
- La nota de NK8.4bis 4-bis («entre escalón (4) y (5)») se resolvió a favor de la precedencia VIVA
  NK11.2-bis, que fija la proyección en el escalón (8) y declara su primacía ("única precedencia").

## 8. HARD STOP check

No se disparó ninguno: no se cambió la arquitectura C2-LITE, ni esquemas durables, ni `O/H/C`, ni el
lifecycle de W9, ni la semántica de W10; no hay migración legacy real, ni guards de W12, ni decisión
de gameplay. W10 y W9 quedan intactos (sólo se consumen APIs).

## 9. Estado final

```
git rev-parse HEAD   -> 626cae5 (sin commit)
0 staged
Nuevos: 1 módulo src + 3 archivos de tests; modificados: 3 módulos src + 1 test W10 ajustado.
```

---

## 10. Corrección post closure review Sol (F1/F2/F3)

Revision: `.scratch/r1-05-impl/w11/VERIFICACION-SOL-W11-STARTUP-CLOSURE.md` (ROJO: 1 Critical, 2 Moderate).
Detalle completo en `.scratch/r1-05-impl/w11/ADJUDICACION-CORRECCION-W11-F1-F3.md`.

### F1 — prefijo confirmado con `U` (CRITICAL)

- `arranque.py`: la rama `ruta_pendiente.exists()` de `admitir_unidad` ahora ejecuta el escalón 3
  (`verificar_prefijos_confirmados`) antes de devolver `RECUPERAR`; `M` v1 con `U` ⇒ `RECOVERY_REQUIRED`
  (sin migración). Nueva fachada `verificar_prefijos_si_aplica` (autoridad única, sin semántica copiada).
- `turno_durable.py`: `_recuperar_pendiente` llama `verificar_prefijos_si_aplica` ANTES de cualquier
  `recover_effect`/commit (defensa en profundidad).
- Efecto: una sustitución de igual longitud en S/N (JSON válido) con `U` pendiente ya no se adjudica
  `APPLIED` ni se blanquea en `M`; fail-closed con M/U byte-idénticos.

### F2 — bootstrap por campaña objetivo (MODERATE)

- `bucle.py`: eliminado el gate `Sesion.ultima(self.dir_sesiones)` (mtime global). La elegibilidad la
  decide `admitir_unidad` con `es_storage_nuevo_bootstrapeable(campaña objetivo)`. `Sesion.ultima`
  sigue viva para `continuar_ultima` (R1-04); solo se retiró como proxy de elegibilidad de bootstrap.
- Tests R1-04 T-CLI-9: sus fixtures se aislaron inicializando el target (bootstrap previo) para que el
  nuevo arranque por campaña no confunda la selección de sesión; el contrato del desajuste no cambia.

### F3 — E2E productivo + W0b + S6-S10 (MODERATE)

- `tests/test_arranque_producto_e2e.py` (nuevo, 5 tests): `SesionInteractiva` real (no helpers), READY
  con turno W9, RECOVERY_REQUIRED fatal (0 LLM), prefijo corrupto con `U`, bootstrap por campaña.
- `tests/test_arranque_crash.py` (nuevo, 6 tests) + `scripts/r1_05/escenarios_w11.py`: SIGKILL real
  (harness W0b) en `pre_effect`/`post_effect`/`pre_commit`; proceso 2 converge con 1 sesión.
- Sensibilidad S1-S10: todas RED (detalle en el acta).

### Gates (real)

```
pytest -q                            -> 3148 passed
ruff check src tests scripts         -> All checks passed
ruff format --check src tests scripts-> 294 files already formatted
mypy src/dm_agent                    -> Success: no issues found in 90 source files
python scripts/check_linea_base.py   -> ✓
python scripts/check_perfil.py       -> ✓
```

W11 focal (5 ficheros): **37 tests**. `HEAD` sigue `626cae5`, 0 staged, sin commit.

---

## 11. Corrección post micro-closure F3 (bootstrap productivo)

Finding de `.scratch/r1-05-impl/w11/VERIFICACION-SOL-W11-F1-F3-MICRO-CLOSURE.md` (0 Critical,
1 Moderate): con `M` ausente y `U CONTROL_BOOTSTRAP` interrumpida, `_arranque_normativo` difería
`RECUPERAR` a `TurnoDurable`, que **nunca** se activa sin `M` (`disponible()` exige `M` v2); el
producto seguía por el camino legacy y apendaba al fichero de la sesión objetivo del bootstrap,
de modo que la recuperación real fallaba después con `INTEGRITY_ERROR`. Detalle completo y
evidencia en `.scratch/r1-05-impl/w11/ADJUDICACION-W11-F3-BOOTSTRAP-PRODUCTIVO.md`.

### Cambio mínimo (sin relajar `disponible()`)

- `arranque.py`: `ResultadoAdmision` gana `tipo_unidad` (poblado solo en la rama `RECUPERAR`); la
  admisión no cambia de semántica.
- `turno_durable.py`: nueva fachada `recuperar_bootstrap_campaña`, que reutiliza el **owner único**
  `recuperar_bootstrap_clase_a` con la misma seam INTERNAL del registro que `bootstrap_campaña`.
- `bucle.py` `_arranque_normativo`: en `RECUPERAR`, si hay `M` v2 se difiere a `TurnoDurable` como
  antes; si `M` está ausente y la `U` es `CONTROL_BOOTSTRAP`, se recupera **antes** de READY
  (owner único + escalón 8); si `M` está ausente y la `U` es `NORMAL`/`TOOL`/`CONTROL_CIERRE`, se
  falla cerrado (fatal de arranque). `TurnoDurable.disponible()` **no** se toca.

### Cobertura nueva

- `tests/test_arranque_producto_e2e.py` (+6): `test_f3_productivo_recupera_bootstrap_interrumpido`,
  `test_f3_productivo_bootstrap_recovery_no_duplica_sesion`,
  `test_f3_u_no_bootstrap_sin_m_es_fail_closed[NORMAL|TOOL|CONTROL_CIERRE]`,
  `test_f3_bootstrap_pendiente_de_otra_campana_no_se_recupera_como_objetivo`.
- `tests/test_arranque_crash.py` (+6) + `scripts/r1_05/escenarios_w11.py`
  (`startup_productivo_recupera_bootstrap`): hard-kill en `pre_effect`/`post_effect`/`pre_commit`
  con **proceso 2 = `SesionInteractiva` real**; exactamente 1 sesión/1 commit, tercer arranque
  idempotente.
- Sensibilidad `F3_defer_bootstrap_recovery` (diferir otra vez al camino de `disponible()`):
  **RED** (11 failed).

### Gates (real, post-corrección)

```
W11 focal (5 ficheros)               -> 49 passed
pytest -q                            -> 3160 passed
ruff check src tests scripts         -> All checks passed
ruff format --check src tests scripts-> 294 files already formatted
mypy src/dm_agent                    -> Success: no issues found in 90 source files
python scripts/check_linea_base.py   -> ✓
python scripts/check_perfil.py       -> ✓
```

`HEAD` sigue `626cae5`, 0 staged, sin commit.
