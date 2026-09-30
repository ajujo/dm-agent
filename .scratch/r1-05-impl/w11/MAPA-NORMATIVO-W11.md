# MAPA NORMATIVO R1-05 · W11 — STARTUP / RECONCILIACIÓN / BOOTSTRAP / BITÁCORA

> Extracción **literal** del orden de arranque desde `doc/specs/2026-09-22-r1-05-kernel-normativo.md`
> (NK) y `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (W11). No se inventa ningún
> escalón: cada fila cita su cláusula. Si una fila no puede derivarse, se marca **HARD STOP**.
>
> Producido ANTES del código, según la regla principal del dispatch W11.

---

## 0. Fuentes normativas de este mapa

| asunto | cláusula |
|---|---|
| Precedencia ÚNICA de arranque (10 escalones) | NK11.2-bis |
| `admitir_unidad` (predicado exacto) | NK11.2 |
| `RECUPERAR_UNIDAD` (punto de entrada único, toda clase) | NK8.3 |
| Unidad incompleta recuperable / trabajo siguiente | NK8.3bis |
| Bootstrap `CONTROL_BOOTSTRAP CLASE-A` O1-O8 | NK11.3 |
| Clasificación de storage (A/B) P1-P8 | NK12.3 |
| FASE 0 read-only | NK11.1, NK11.5 |
| Binding de campaña | NK11.6 |
| `bitacora.md` proyección derivada + punto de detección 4-bis | NK8.4bis |
| `TestigoStorage` (única definición) | NK8.5 |
| Aborto limpio (set cerrado; bootstrap NO) | NK13 |
| Ventanas de crash | NK14 |
| Validación estructural vs adjudicación | NK11.4-bis |
| Ciclo de vida del target creado (CREATE) | NK11.4-ter |
| Matriz estado→acción | Apéndice K-A.2 (M1-M31), K-A.3 |
| Ficheros/tests/definición de hecho W11 | PLAN 2026-09-23 §W11 (líneas 1271-1328) |
| Salidas fatal vs recuperable | NK11.9 |

Ficheros previstos por el PLAN (integración, no invención):
- `src/dm_agent/nucleo/arranque.py` (nuevo): `admitir_unidad` (NK11.2), `recuperar_unidad` (NK8.3)
  con escalones 0.a-0.c y 1-6 en el orden único, **más el escalón 8** que invoca
  `regenerar_bitacora` (W10).
- `src/dm_agent/nucleo/bucle.py` (modificar): `_reparar_arranque` ampliado a la precedencia
  completa; bootstrap cuando `M` ausente y storage clase A; delegación R1-06 cuando clase B.
- `src/dm_agent/estado/coordinador.py` (ampliar): `RECUPERAR_BOOTSTRAP_CLASE_A` (NK11.3 O1-O8).

Tests previstos por el PLAN:
- `tests/test_arranque_precedencia.py`
- `tests/test_bootstrap.py`
- `tests/test_bootstrap_abort.py`
- `tests/test_arranque_crash.py` (harness externo W0b, sin `subprocess` directo)

---

## 1. Auditoría del startup actual (ANTES de W11)

Entrypoints productivos:

| entrypoint | ruta | qué hace hoy |
|---|---|---|
| CLI | `src/dm_agent/cli.py::main` → `SesionInteractiva(...)`; `--nueva`/`--continuar` | construye la sesión interactiva; errores de arranque → `return 2` |
| constructor | `src/dm_agent/nucleo/bucle.py::SesionInteractiva.__init__` | construye gestor/registro/conmutador, resuelve campaña (R1-04), y llama `self._reparar_arranque(self.campaña_id)` |
| reparación de arranque | `bucle.py::SesionInteractiva._reparar_arranque` | **sólo** `self.transiciones.reparar(campaña_id)` (R0-03). NO valida estructura, NO atribuye colas, NO recupera `U`, NO regenera bitácora, NO bootstrap |
| recuperación de turno pendiente | `nucleo/turno_durable.py::TurnoDurable._recuperar_pendiente` | si hay `U` **y** el path productivo W9 ya está disponible, recupera efectos + batches. No es el arranque normativo (no bootstrap, no pasos 2-3, no bitácora) |
| reconciliación | `estado/reconciliacion.py::reconciliar_unidad_existente` | W5: `U` existente + `M` v2 → adjudica efectos y commitea. NO es el punto de entrada de arranque |
| proyección | `memoria/bitacora_proyeccion.py::regenerar_bitacora` (W10) | autónoma; **ningún llamador productivo** (test W10 lo garantiza) |

Conclusión: hoy hay **dos caminos de arranque parciales** (`_reparar_arranque` y
`_recuperar_pendiente`) y ninguno implementa la precedencia completa. W11 debe dejar **un owner**
(`nucleo/arranque.py`) que consuma las capas cerradas y sea el único que decide el orden. No se
mantienen dos startups paralelos.

---

## 2. Precedencia ÚNICA (NK11.2-bis) — escalones literales

Secuencia normativa (cita textual de NK11.2-bis):

```
1. REPARACIÓN R0-03 de bajo nivel
2. VALIDACIÓN ESTRUCTURAL ESTRICTA a EOF
3. VERIFICAR EL PREFIJO CONFIRMADO de cada artifact ya confirmado (S, N y E)
4. RECONCILIAR el CREATE pending / los targets
5. ATRIBUIR LOS TAILS con atribuir_tail, en orden effect_seq
6. ADJUDICAR LOS EFFECTS: RECOVER_EFFECT de cada efecto + persistir estado durable
7. CONTINUAR la fase_ejecucion (NK8.3bis); PREPARE/COMMIT sólo si terminal y todos APPLIED
8. REPARAR PROYECCIONES DERIVADAS si aplica (bitacora.md, NK8.4bis)
9. SÓLO ENTONCES FASE 0 de la petición NUEVA
10. BEGIN de la unidad NUEVA
```

Tabla de escalones (escalón → precondición → operación → posible write → posible error → siguiente →
cláusula → test):

| # | precondición | operación | write | error | siguiente | cláusula | test W11 |
|---|---|---|---|---|---|---|---|
| 1 | siempre (campaña resuelta por el borde) | `reparar_transiciones(c)` R0-03: `sanear_cola` de `E` + cerrar `P` por huella | **sí**: append de evento de commit pendiente / cierre de `P` (R0-03 legítimo) | `P` no resoluble → `RECOVERY_REQUIRED`, cero escrituras R1-05 | 2 | NK11.2-bis(1), NK8.3(0.a), NK9.1 | `test_arranque_precedencia.py::test_r0_03_primero`; `test_bootstrap.py::test_r0_03_antes_de_bootstrap` |
| 2 | 1 superado | validación estructural física **a EOF** de los artefactos relevantes (`E`, `S`, `N`): parseo completo, UTF-8, records completos, JSON válido, schema físico mínimo, prefijo íntegro, cabecera legítima. **NO** exige que el target PLANIFICADO de una `CREATE_BACKED INTENT` exista | ninguna (read-only) | roto/truncado → FAIL CLOSED `RECOVERY_REQUIRED`, cero replay/append/unlink | 3 | NK11.2-bis(2), NK8.3(0.b), NK11.4-bis(A), NK11.4-ter | `test_arranque_precedencia.py::test_estructura_rota_fail_closed`; `test_bootstrap.py::test_target_planificado_ausente_no_es_error` |
| 3 | 2 superado | verificar prefijo confirmado de cada artifact ya confirmado: `sha256(bytes[0:F]) == F.prefix_sha256` para S/N/E; para `E` verificar además `verificar_commit_event_confirmado(M, E)` (commit event en `O=M.eventos_byte_offset`, `id==M.evento_confirmado_id`, `datos==M`) | ninguna | mismatch igual longitud → FAIL CLOSED | 4 | NK11.2-bis(3), NK8.3(0.b-0), NK1.3 r.1-bis | `test_arranque_precedencia.py::test_sustitucion_igual_longitud_fail_closed` |
| 4 | 3 superado | reconciliar `CREATE pending`/targets: ausente planificado → `NOT_APPLIED`; exacto → `APPLIED` + `ConfirmedPrefix`; parcial/divergente/colisión/campaña ajena → `RECOVERY_REQUIRED` | **sí** si replay de la creación (solo `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`); en W11 el bootstrap es el caso propio | cualquier desajuste → fail-closed | 5 | NK11.2-bis(4), NK11.4-ter | `test_bootstrap.py::test_create_ausente_exacto_divergente` |
| 5 | 4 superado | `atribuir_tail(U, artifact, F)` en orden `effect_seq`: `P==F` → pending `NOT_APPLIED`; `P>F` cursor por bytes canónicos exactos; `P<F` truncado | ninguna (predicado) | bytes extra inexplicados → `UNDECIDABLE`; truncado → `RECOVERY_REQUIRED` | 6 | NK11.2-bis(5), NK8.3(0.b-bis), NK11.4-bis(B) | `test_arranque_precedencia.py::test_atribucion_cola_*` |
| 6 | 5 superado | `RECOVER_EFFECT` por cada efecto (NK6.1): APPLIED no re-ejecuta; NOT_APPLIED replay exacto/re-adjudicación o aborto limpio residuo; UNDECIDABLE → parar | **sí**: replay + `PUBLICAR_EFECTO_APLICADO` (APPLIED+frontera en una escritura) | UNDECIDABLE → `RECOVERY_REQUIRED`, cero escrituras | 7 | NK11.2-bis(6), NK8.3(3), NK6.1 | `test_arranque_precedencia.py::test_recover_effects_antes_de_bitacora` |
| 7 | 6 superado; `U` presente | continuar `fase_ejecucion` (NK8.3bis): si no terminal, derivar trabajo siguiente y **continuar** (no `PREPARE`); si terminal y todos APPLIED y CLASE-B → preflight + COMMIT (NK9) | **sí**: efectos de continuación; commit (`turno.confirmar`); `unlink U` | `CLASE-B` sin conclusión → `RECOVERY_REQUIRED` | 8 | NK11.2-bis(7), NK8.3bis, NK8.3(4-5), NK9.4 | `test_arranque_precedencia.py::test_unidad_incompleta_continua`; `test_bootstrap*.py` |
| 8 | 1-7 completados (recuperación de R1-05 concluida) | reparar proyección derivada `bitacora.md` si falta o diverge; NO es entrada de recuperación (N29); se comprueba **una vez**, aquí | **sí**: `regenerar_bitacora` atómica (tmp+fsync+replace+fsync dir) | fuente `N` inválida → `ErrorProyeccionBitacora` → startup fail-closed | 9 | NK11.2-bis(8), NK8.4bis(4-bis), M30, N29 | `test_arranque_precedencia.py::test_bitacora_solo_escalon_8`; `test_bitacora_after_recovery` |
| 9 | 8 completado | SÓLO ENTONCES FASE 0 de la petición NUEVA (validación pura A/B/C/D, cero escrituras) | ninguna | inválida → cero escrituras atribuibles a la petición | 10 | NK11.2-bis(9), NK11.1, NK11.5 | `test_arranque_precedencia.py::test_valido_solo_tras_recuperar` |
| 10 | 9 (o no hay petición aún) | BEGIN de la unidad nueva | **sí**: `U` CLASE-A | cardinalidad → `RECOVERY_REQUIRED` | — | NK11.2-bis(10), NK8.2 | (W9 ya cubierto) |

### 2.1 Reglas duras de la precedencia (NK11.2-bis)

1. FASE 0 de la petición nueva **NO** precede a la recuperación de una `U` existente.
2. «Cero escrituras antes del BEGIN» = escrituras de la petición **nueva**; recuperar trabajo previo
   (reparar `P`, replay `NOT_APPLIED` probado, publicar `APPLIED`, continuar fase, regenerar
   proyección) es legítimo.
3. `bitacora.md` se comprueba en el escalón 8, **nunca antes**.
4. `M` ausente ⇒ `BOOTSTRAP_REQUERIDO` (clase A) o `DELEGADO_R1_06` (clase B). Nunca `NORMAL`/`TOOL`.
5. Un solo arranque, un solo orden; escalón 1 (R0-03) nunca se reordena.

---

## 3. `admitir_unidad` (NK11.2) — predicado exacto

Salidas: `ADMITIDO | RECOVERY_REQUIRED(motivo) | BOOTSTRAP_REQUERIDO | DELEGADO_R1_06`.

| paso | condición | salida | cláusula |
|---|---|---|---|
| 0.a | `reparar_transiciones(c)` SIEMPRE | — | NK11.2(0.a), NK9.1 |
| 0.b | validación estructural física a EOF | roto → `RECOVERY_REQUIRED` | NK11.2(0.b), NK11.4-bis A |
| 0.b-bis | adjudicar cola pendiente (delegar en 4-6) | divergente → `RECOVERY_REQUIRED` | NK11.2(0.b-bis) |
| 1 | `U` presente y `validar_U` OK | CLASE_A/CLASE_B → `RECUPERAR_UNIDAD`; si no concluye → `RECOVERY_REQUIRED` | NK11.2(2), NK8.3 |
| 2 | `U` ausente; cargar `M`: ausente → `clasificar_storage` | clase A → `BOOTSTRAP_REQUERIDO`; clase B → `DELEGADO_R1_06` | NK11.2(3), NK12.3 |
| 2b | `M` ErrorEstadoInvalido / `version_schema==1` / `!=2` | `RECOVERY_REQUIRED` | NK11.2(3), NK14.1 |
| 3 | `E` estructural a EOF | roto → `RECOVERY_REQUIRED` | NK11.2(4) |
| 4 | tail de `E` tras commit: si `tail==M.evento_confirmado_id` al día; cola posterior sólo por atribución exacta; registro en `O` no esperado/truncado → fail-closed | `RECOVERY_REQUIRED` | NK11.2(5) |
| 5 | sesión exacta estricta | `RECOVERY_REQUIRED` | NK11.2(6) |
| 6 | narrativa exacta estricta + coherencia escena | `RECOVERY_REQUIRED` | NK11.2(7) |
| 7 | identidades: `campaña_id`, `sesion_id != None`, `verificar_commit_event_confirmado`, sin `transicion_pendiente.json`, version 2 | `RECOVERY_REQUIRED` | NK11.2(8) |
| 8 | todo OK | `ADMITIDO` (NORMAL/TOOL/CONTROL_*) | NK11.2(9) |

---

## 4. `RECUPERAR_UNIDAD` (NK8.3) — punto de entrada único, toda clase

| paso | operación | write | error | cláusula |
|---|---|---|---|---|
| 0.a | `reparar_transiciones` SIEMPRE primero; `P` no resoluble → fail | R0-03 | `RECOVERY_REQUIRED` | NK8.3(0.a) |
| 0.b | validación estructural física a EOF (E, S, N relevantes); NO exige target planificado de `CREATE_BACKED INTENT` | ninguna | roto → fail-closed | NK8.3(0.b), NK11.4-bis A |
| 0.b-0 | verificar prefijo confirmado de `E` + `verificar_commit_event_confirmado(M, E)`; íd. S/N | ninguna | FAIL CLOSED | NK8.3(0.b-0), NK1.3 r.1-bis |
| 0.b-bis | `atribuir_tail` (colas) | ninguna | `P<F` truncado; bytes extra → `UNDECIDABLE` | NK8.3(0.b-bis) |
| 0.c | SÓLO con 0.b superado, adjudicar U | — | — | NK8.3(0.c) |
| 1 | `validar_U` | ninguna | cualquier violación → `RECOVERY_REQUIRED` | NK8.3(1), NK12 |
| 2 | reparar/cerrar `P` (idempotente) | R0-03 | — | NK8.3(2) |
| 3 | `RECOVER_EFFECT` por efecto | replay/publica APPLIED | `UNDECIDABLE` → parar | NK8.3(3), NK6.1 |
| 3-bis | NO publicar `COMPLETA` en recuperación | — | — | NK8.3(3-bis) |
| 4 | CLASE-A: `CONTROL_BOOTSTRAP` → reglas propias NK11.3 + PREPARE; otra clase → PREPARE sólo si todos APPLIED y fase COMPLETA; si no terminal → NK8.3bis | PREPARE | ilegal → fail | NK8.3(4), NK6.4 |
| 5 | CLASE-B → preflight (NK9.4) + COMMIT (NK9) | commit/unlink | INVALID → `RECOVERY_REQUIRED` | NK8.3(5), NK9 |
| 6 | con `U` presente, la recuperación es la ÚNICA acción admitida | — | — | NK8.3(6) |

---

## 5. Bootstrap (NK11.3) — `CONTROL_BOOTSTRAP CLASE-A` O1-O8

Predicado de storage nuevo (`es_storage_nuevo_bootstrapeable`, NK12.3) ⇒ clase A; negación ⇒ clase B.
Sólo A puede bootstrapear. Bootstrap POR CAMPAÑA OBJETIVO, no global.

```
RECUPERAR_BOOTSTRAP_CLASE_A(c, U):   # O1-O8
 1. leer U (ilegible -> INVALID_BOOTSTRAP)
 2. reconciliar las pruebas de los efectos propios (todos requeridos)
 3. localizar el PRIMER efecto con INTENT durable NO APPLIED (por operation_seq)
 4. adjudicar (RECOVER_EFFECT): NOT_APPLIED -> re-adjudicar; si sigue, ejecutar ESE efecto con su
    prueba durable, re-adjudicar, actualizar U durable, volver a (3)
    APPLIED -> no repetir; persistir APPLIED si U no lo refleja y continuar
    UNDECIDABLE -> PARAR: RECOVERY_REQUIRED, cero escrituras, cero dispatch
 5. SÓLO cuando TODOS los efectos necesarios para un TARGET válido estén APPLIED -> PREPARE + preflight
```

Operación propia del bootstrap: la `CREATE_BACKED` de la sesión inicial. Matriz de adjudicación:

| disco | clasificación | acción permitida | prohibido |
|---|---|---|---|
| fichero no existe | `NOT_APPLIED` | crear con `crear_sesion_estricta` (id/ruta/bytes persistidos) | generar otro id; usar id por defecto |
| existe y coincide | `APPLIED` | reconciliar `U`, continuar | recrear; reabrir; cambiar id |
| parcial/truncado | `UNDECIDABLE` → `RECOVERY_REQUIRED` | detener | tratarlo como `NOT_APPLIED`; recrear encima |
| divergente | `INTEGRITY_ERROR` → `RECOVERY_REQUIRED` | detener; reportar ruta y ambos hashes | `mtime` |

Condiciones O1-O8 (conjunción total; fallo ⇒ `INVALID_BOOTSTRAP`):

| # | condición | cláusula |
|---|---|---|
| O1 | `U` legible y completo; `tipo_unidad == "CONTROL_BOOTSTRAP"` | NK11.3 |
| O2 | `U.campaña_id ==` campaña resuelta por el borde (== directorio) | NK11.3 |
| O3 | `U.turno_tx_id` coherente; `U.prueba_manifest.existia == false` | NK11.3 |
| O4 | `M` NO existe | NK11.3 |
| O5 | testigo de clase A persistido en el BEGIN y VÁLIDO AHORA (`verificar_testigo`) | NK11.3, NK8.5 |
| O6 | no existe `transicion_pendiente.json` (tras reparar) | NK11.3 |
| O7 | `U.commit_event` ESTRICTAMENTE AUSENTE (las tres claves) | NK11.3 |
| O8 | la unidad NO es `TARGET` ni un reintento-de-commit | NK11.3 |

`INVALID_BOOTSTRAP` ⇒ `RECOVERY_REQUIRED`, cero despacho, cero escrituras, cero `unlink`.

**`M` ausente y cualquier artefacto autoritativo con contenido (clase B) ⇒ NO bootstrap:**
`BOOTSTRAP_DELEGADO_A_R1_06`, inventario MEDIDO, cero escrituras, cero LLM. `M` ausente sin una `U`
de `CONTROL_BOOTSTRAP` sigue siendo `INVALID` en el preflight normal.

**`CONTROL_BOOTSTRAP` NO es clean-abortable** (NK13, set cerrado): su resolución es fail-closed /
`RECOVER`; nunca `unlink U` por aborto.

---

## 6. Clasificación de storage (NK12.3) P1-P8

`A` ⇔ `es_storage_nuevo_bootstrapeable(campaña_id)`. Predicado (todo debe cumplirse):

| # | condición |
|---|---|
| P1 | no existe `M` |
| P2 | no existe `turno_pendiente.json` |
| P3 | no existe `transicion_pendiente.json` |
| P4 | `E` ausente o exactamente 0 bytes |
| P5 | `N` ausente o exactamente 0 bytes |
| P6′ | por campaña objetivo: ninguna sesión `HISTORIA` de esta campaña, `INDETERMINADA`, ni histórica sin cabecera; sesión de otra campaña NO bloquea; sesión objetivo planificada ausente = `SIN_HISTORIA` |
| P7 | ningún artefacto del inventario de entradas cae en autoritativo |
| P8 | campaña registrada con `meta.json` válido (R1-01) |

`clase_sesion`: S0 no existe → SIN_HISTORIA; S1 0 bytes → SIN_HISTORIA; S2 cabecera válida → HISTORIA;
S3 histórica legítima (primera no-`sesion`) → HISTORIA; S4 corrupta → INDETERMINADA; S5 otro →
INDETERMINADA. Sin `mtime`.

---

## 7. Escalón 8 — bitácora (W10, consumo)

`regenerar_bitacora(campaña_id, *, raiz_storage)` ya existe (W10). W11 **sólo la invoca** en el
escalón 8, después de que 1-7 hayan convergido. Casos:

| caso | fuente | acción | cláusula |
|---|---|---|---|
| `bitacora.md` falta | `N` confirmado válido | rebuild atómico | NK8.4bis(4-bis), M30 |
| `bitacora.md` stale/diverge | `N` confirmado válido | rebuild atómico | M30 |
| `bitacora.md` current | — | 0 write (idempotente) | NK8.4bis |
| fuente `N` inválida | — | `ErrorProyeccionBitacora` → startup fail-closed | NK8.4bis(4) |

Regla de precedencia: `regenerar_bitacora` se ejecuta **después** de cualquier recovery que pueda
cambiar la frontera narrativa confirmada. Mover la bitácora antes del recovery ⇒ RED (sensibilidad S1).

---

## 8. Frontera R1-06 (PROHIBIDO en W11)

W11 detecta/preserva/fail-closed; NO:
- migra storage legacy real;
- transforma `M` v1 (eso es `scripts/migraciones/001_*`, R1-06);
- repara campañas históricas sin formato R1-05;
- consume backups legacy;
- retira fallbacks legacy (`Sesion.ultima`) fuera del límite;
- convierte automáticamente artefactos antiguos.

Clase B (`M` ausente con artefactos autoritativos, o `M` v1) ⇒ `DELEGADO_R1_06` /
`BOOTSTRAP_DELEGADO_A_R1_06` / `RECOVERY_REQUIRED`, con inventario medido y **cero escrituras**.

---

## 9. Ventanas de crash del bootstrap (NK14)

Convención: `reparar_transiciones` primero y validación estructural antes de adjudicar. Cero
timestamps/mtime/heurística.

| productor/efecto | ANTES de publicar | DESPUÉS de publicar | DESPUÉS del efecto físico / antes de actualizar `U` | DESPUÉS de actualizar `U` |
|---|---|---|---|---|
| BEGIN bootstrap | no hay `U`; re-BEGIN limpio | `U CLASE-A` válida y durable | — | — |
| CREATE + frontera (`CONTROL_BOOTSTRAP`) | `U`(INTENT) + fichero ausente ⇒ `NOT_APPLIED` ⇒ crear con id/ruta/bytes persistidos | — | ruta publicada, cabecera parcial/truncada ⇒ `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED` (no recrear encima) | cabecera completa ⇒ `APPLIED` ⇒ marcar; divergente ⇒ `INTEGRITY_ERROR` ⇒ `RECOVERY_REQUIRED` |
| avance de frontera objetivo (NK7.3) | U puede mostrar efecto no-APPLIED/frontera obsoleta; recovery re-adjudica y reconstruye | `APPLIED` + frontera avanzada juntas (una escritura) | — | — |
| PREPARE | `U` publicada sigue `CLASE-A` válida | `U CLASE-B` completa | tras replace antes de fsync dir: `CLASE-B` o `CLASE-A`; ambas válidas ⇒ reclasificar | — |
| COMMIT final | `U` abierta | commit_event durable, `M` predecesor, `id ∉ E` ⇒ `PREDECESSOR` | `M==TARGET`, evento no, `E` termina en `O` ⇒ `COMMIT_PENDIENTE` (R0-03 apenda el mismo) | `TARGET` ⇒ verificar + `unlink U` |
| bitácora | — | — | `N` fsyncado, crash antes del `.md` ⇒ proyección divergente/ausente | siguiente arranque regenera; cero efecto sobre adjudicaciones |

`CONTROL_BOOTSTRAP` crash ⇒ nuevo arranque detecta `U` y la recupera; NUNCA abre un segundo bootstrap.

---

## 10. Determinación / HARD STOP

- El orden de startup **está** determinado literalmente por NK11.2-bis (10 escalones). No hay
  ambigüedad de orden. **No hay HARD STOP por indeterminación de orden.**
- El escalón 8 (bitácora) está fijado por NK11.2-bis(8) y NK8.4bis 4-bis. (La nota de la cláusula
  4-bis dice «entre el escalón (4) y el (5)» de una numeración anterior; la precedencia VIVA de
  NK11.2-bis lo sitúa en el (8), que es la que rige: NK11.2-bis dice «Esta es la única precedencia de
  arranque. Ninguna otra sección la reordena». Se implementa el escalón 8.)
- Fronteras de W12 (guards/escape hatches) y R1-06 (migración legacy) quedan FUERA.

---

## 11. Matriz de tests W11 (PLAN §44-§46 + definition of done)

| caso | test objetivo |
|---|---|
| healthy existing campaign | `test_arranque_precedencia.py` |
| fresh bootstrap | `test_bootstrap.py` |
| bootstrap retry / idempotencia | `test_bootstrap.py` |
| bootstrap crash/recovery (W0b) | `test_arranque_crash.py`, `test_bootstrap_abort.py` |
| R0-03 pending | `test_arranque_precedencia.py` |
| TurnoPendiente partial | `test_arranque_precedencia.py` |
| M→C pending | `test_arranque_precedencia.py` |
| bitácora missing/stale/current/source-invalid | `test_arranque_precedencia.py` |
| legacy campaign / M old version | `test_bootstrap.py` |
| corrupt campaign | `test_bootstrap.py`, `test_arranque_precedencia.py` |
| cross-campaign | `test_bootstrap.py` |
| restart after normal/partial turn | `test_arranque_precedencia.py` |
| precedencia (orden, no sólo resultado) | `test_arranque_precedencia.py` |
| sensibilidad S1-S10 | copia aislada (ver `VERIFICACION-W11-*`) |
