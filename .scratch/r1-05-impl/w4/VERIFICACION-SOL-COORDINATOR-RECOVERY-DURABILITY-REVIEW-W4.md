# VERIFICACIÓN SOL — W4 COORDINATOR / RECOVERY DURABILITY REVIEW (R1-05)

Reviewer: GPT-5.6 Sol (thinking: high), contexto FRESCO, sin fallback.
HEAD revisado: `52f627340857c039f118fd59f9cfe1540d895243`.
Autoridad normativa: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`. PLAN:
`doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (W4, líneas 672-770).
Alcance: **solo W4**. NO se editó producto, NO se commiteó, NO se tocó W5.

---

## 1. RAW VERDICT

**ROJO — NO APROBADO.**

Tres defectos **Critical/Blocker** reproducidos empíricamente, todos de la familia
«stale/authority» que este review tenía que atacar:

- **C-W4-01 (Blocker)** — `publicar_efecto_aplicado(u_stale, ...)` publica un snapshot derivado
  de un `u` **obsoleto** y **pierde silenciosamente** efectos inscritos en el durable más nuevo
  (lost update). No hay relectura, ni compare-before-write, ni binding por `turno_tx_id`.
- **C-W4-02 (Blocker)** — `clean_abort(u_stale)` **borra el `turno_pendiente.json` vigente**
  (más nuevo que el `u` recibido). La función ignora el argumento (`del u`) y hace `unlink`
  incondicional. Pérdida de evidencia.
- **C-W4-03 (Blocker)** — `ContextoUnidad.marcar(identidad, "APPLIED")` **bypass** de NK7.3:
  publica `estado := APPLIED` **sin** re-adjudicación física y **sin** avanzar el fold de frontera,
  produciendo un `U` durable que la autoridad semántica W3 (`validar_U`) declara **INVALID**
  (forma N38/C-8: `APPLIED` + frontera stale).

Un **Moderate** adicional:

- **M-W4-01** — `begin_unidad(..., llamador=INTERNO)` (JOIN) no comprueba **ningún** binding:
  acepta y descarta `tipo_unidad`/`sesion_predecesora_id`/`sesion_objetivo_id` arbitrarios,
  violando NK3 («un JOIN hereda la identidad … un JOIN con `campaña_id` distinto es
  `RECHAZO_IDENTIDAD`»).

Y una observación de test-quality (Minor/Major según se pondere):

- **m-W4-01** — No existe **ningún** test de sensibilidad para stale-`u` en
  `publicar_efecto_aplicado` / `recover_effect` / `clean_abort`. Los 76 tests leen `u` y lo
  consumen sin mutación intermedia; por eso los tres Critical pasan la suite verde.

Los dos Critical previos (C-prev-1 caller-evidence, C-prev-2 begin TOCTOU) **sí** están cerrados
y tienen sensibilidad de regresión (verificado por degradación in-process, §29). El problema es
que la familia «stale-U / update-only / clean-abort sobre U vigente» quedó **sin cerrar**.

---

## 2. AUTHORITY MAP (A)

| operación W4 | estado durable que lee | autoridad física W2b | autoridad semántica W3 | snapshot que construye | primitive W2a que muta | durable ack | ¿`u` es autoridad o expectativa? |
|---|---|---|---|---|---|---|---|
| `begin_unidad` (EXTERNO) | `ruta_pending.exists()` + `M` + `E`/`S`/`N` | `inventario_productivo` (testigo) | `frontier_objetivo_esperado` | `U` CLASE-A nueva | `crear_pending_durable_exclusivo` | fsync fichero + dir | N/A (construye) |
| `begin_unidad` (INTERNO) | `ruta_pending.exists()` + `leer_unidad()` | — | — | ninguno (JOIN) | **ninguna** | — | N/A |
| `leer_unidad` | `turno_pendiente.json` | — | — | — | ninguna | — | N/A |
| `preparar_*` (todos) | **relee** `leer_unidad()` en cada llamada | — | — | `U` + nueva op/subop | `actualizar_pending_atomico_durable` | fsync+replace+fsync dir | **el durable es autoridad** (bien) |
| `marcar` | **relee** `leer_unidad()` | — | **ninguna** (no re-adjudica) | `U` con `estado` cambiado | `actualizar_pending_atomico_durable` | íd. | durable autoridad, **pero estado no adjudicado** |
| `publicar_efecto_aplicado(u, …)` | **usa `u` recibido** (no relee) | vía `clasificar_efecto` (W3) | `clasificar_efecto` + `construir_snapshot_aplicado` | snapshot desde `u` | `actualizar_pending_atomico_durable` | íd. | **`u` tratado como autoridad** ← defecto |
| `recover_effect(u, …)` | **usa `u` recibido** | vía `clasificar_efecto` | `clasificar_efecto` | según rama | `actualizar…`/`eliminar…` | íd. | **`u` tratado como autoridad** ← defecto |
| `clean_abort(u)` | **ignora `u`** (`del u`) | `verificar_testigo` (solo si pasa por `aborto_limpio_permitido`) | `clasificar_efecto` | ninguno | `eliminar_pending_durable` | unlink + fsync dir | **`u` es decorativo** ← defecto |

Conclusión estructural: los **productores** re-leen el durable (correcto), pero las tres
operaciones que **mutan o borran según un snapshot** (`publicar_efecto_aplicado`, `recover_effect`,
`clean_abort`) operan sobre el `u` recibido sin relectura ni precondición.

---

## 3. STALE-U MODEL (B/C/D)

### 3.1 El principio del scope, confirmado

> ATOMIC WRITE no implica automáticamente ATOMIC READ-MODIFY-WRITE.

W2a `actualizar_pending_atomico_durable` es atómica **por bytes** (tmp+fsync+replace+fsync dir),
pero **no** es un CAS: no compara el contenido esperado con el actual antes de publicar. Por tanto
no protege contra lost updates. `os.replace` es atómico en la publicación, no en la decisión.

### 3.2 Reproducción decisiva (probe P1 extendido)

```
estado inicial: U0 = { subops: [e0(seq=0, INTENT)] }        (B lee U0)
A inscribe e1(seq=1) → disco U1 = { subops: [e0, e1] }
A publica e0 APPLIED (desde U1) → disco U1' = { [e0 APPLIED, e1 INTENT] }
B publica e0 APPLIED (desde U0 stale)
   → disco final = { subops: [e0 APPLIED] }  , effects_enrolled = 1
```

Salida real:

```
U0.suboperaciones=1  U1.suboperaciones=2  disco.suboperaciones=1
B err=None
effect_seq en disco=[0]   effects_enrolled disco=1
RESULTADO: LOST-UPDATE CONFIRMADO — el efecto 2 desapareció del durable
```

El snapshot `nuevo = construir_snapshot_aplicado(U0, seq0, APPLIED)` se serializa **entero** y
reemplaza al durable, que contenía `e1`. `e1` (efecto inscrito, `INTENT` durable) **desaparece**
sin error, sin detección, sin log.

### 3.3 Precondition model (C)

**No existe mecanismo normativo en W4 que evite stale writes.** Verificado:

- **Relectura + igualdad completa:** no existe. `_publicar_unidad` serializa el `u` recibido.
- **`turno_tx_id` + revision/frontier:** `turno_tx_id` **no** se compara en ningún camino de
  mutación. Un `u` de otra unidad/transacción se acepta igual (D, abajo).
- **compare-before-write:** no existe.
- **serialización estricta garantizada externamente:** el kernel declara el modelo **S1
  monoproceso** (spec §NK0.3, tabla, línea 56) — pero eso describe el modelo de **fallo**
  (un solo proceso escritor), **no** una precondición de acceso único **dentro** del proceso.
  W4 expone `publicar_efecto_aplicado(u,…)`, `recover_effect(u,…)` y `clean_abort(u)` como API
  pública que recibe un `u` capturado por el llamador; nada impide que ese `u` sea obsoleto
  respecto al durable (basta leer al arranque y llamar después). Bajo S1 **no hay exclusión mutua
  intra-proceso** que haga imposible el escenario.
- **otro mecanismo del kernel:** ninguno.

El argumento «`os.replace` es atómico» **no** cierra el lost update (solo el byte híbrido).

### 3.4 turno_tx_id (D)

Auditoría: `grep` de `turno_tx_id` en `coordinador.py` → solo se usa para **derivar**
`subop_id` (`f"{tx}:{seq}"`) y para construir el sobre. **Nunca** se comprueba que el
`turno_tx_id` del `u` recibido coincida con el del `turno_pendiente.json` vigente. Por tanto:

- `publicar_efecto_aplicado(u_A)` con `u_A.turno_tx_id = A` sobre un durable con `tx = B`:
  **se acepta** (si la clasificación física da APPLIED). No hay fail-closed por binding.
- `recover_effect(u_A)`, `clean_abort(u_A)`: idem.

No basta `campaña_id` (que ni siquiera se compara aquí); el kernel exige binding por
`turno_tx_id` (NK1.5-ter regla 4: «un `U` cuyo binding no cierra no llega aquí»).

---

## 4. UPDATE-ONLY / RESURRECTION (E)

El reporte llama `_publicar_unidad = actualizar_pending_atomico_durable` **«update-only»**. Es
**falso**: `actualizar_pending_atomico_durable` usa `os.replace(tmp, ruta)`, que **publica `ruta`
aunque no exista**. No hay precondición de existencia en W4 ni en W2a.

**Probe P2 (resurrección):**

```
1. leer U; 2. unlink(turno_pendiente.json); 3. publicar_efecto_aplicado(U_stale, seq, APPLIED)
→ fichero existe tras intento: True
RESULTADO: RESURRECCION-POSIBLE
```

Un efecto físico presente + un `u` stale **resucita** una unidad terminada/abortada. El reporte
§9 afirma lo contrario («no hay código que recree el pending») — es inexacto: `os.replace`
recrea. **Potential BLOCKER confirmado como defecto real**; se agrupa con C-W4-01 (misma raíz:
snapshot stale sin precondición). No se ha construido un caso donde la resurrección dañe estado
ajeno *además* del lost update, por lo que lo adjudico como **parte de C-W4-01** y no como
Critical independiente.

---

## 5. BEGIN EXCLUSIVE (F)

**C-prev-2 CERRADO.** Verificado:

- `_crear_unidad_exclusiva` usa `crear_pending_durable_exclusivo` (W2a: `O_EXCL` + `os.link`),
  **sin** rama `exists()`. Confirmado en código (`coordinador.py:566-581`) y por la primitiva real
  (`io.py:164-215`).
- **Prueba concurrente real (2 hilos, barrera):** un ganador, un `ErrorCardinalidadUnidad`; los
  bytes del ganador intactos. Probe F: `EXCLUSIVO (1 ganador)`.
- Test de regresión `test_begin_no_sobrescribe_pending_concurrente` presente y sensible
  (degradación a `exists→replace` clobbea; verificado §29).

Correcto.

---

## 6. INTERNAL JOIN (G) — M-W4-01

`begin_unidad(tipo, *, sesion_predecesora_id, sesion_objetivo_id, llamador=INTERNO)` con `U`
presente hace JOIN **sin comprobar binding**: devuelve la tx vigente y **descarta** los argumentos.

Probe: `begin_unidad("CONTROL_NUEVA", sesion_predecesora_id="OTRA", sesion_objetivo_id="OTRA2",
llamador=INTERNO)` sobre una `U` NORMAL existente → devuelve la tx vigente, la `U` sigue
`NORMAL`/`s-j`, **sin error**.

Kernel NK3: «Un JOIN **hereda** la identidad de la unidad: no puede aportar otra campaña, otra
sesión ni otra aventura; un JOIN con `campaña_id` distinto es `RECHAZO_IDENTIDAD`». W4 no rechaza
ningún aporte divergente. **Moderate** (join accidental permitido; viola binding normativo).

---

## 7. INTERNAL SIN PENDING (H)

`U` ausente + `llamador=INTERNO` ⇒ `ErrorProgramacionUnidad` (`coordinador.py:522-525`).
Test `test_begin_interno_sin_unidad_es_error_de_programacion` verde. **0 creación accidental, 0
fallback EXTERNO.** Correcto.

---

## 8. INTENT DURABILITY (J) y STALE PREPARAR (K)

- Todos los `preparar_*` (`preparar_operacion_contenedora`, `preparar_operacion_efecto`,
  `preparar_suboperacion`, `preparar_transicion`, `preparar_transicion_create`,
  `preparar_suboperacion_append`) **re-leen** el durable (`self._leer()` → `co.leer_unidad()`) y
  publican `U` entero en **una** escritura atómica **antes** de devolver el `op_id`/`subop_id`
  (paso 9-10 de NK4.2). El INTENT queda durable antes de que el llamador ejecute el efecto.
  **Correcto** (probe K/L: `effect_seq=[0,1]`, sin colisión; no hay ventana memoria-only).
- **Stale preparar:** al re-leer, dos preparaciones no publican dos snapshots divergentes desde el
  mismo `U0`; el segundo lee el resultado del primero. **Sin defecto aquí.**

---

## 9. EFFECT_SEQ (L)

`effect_seq := u.effects_enrolled` derivado del durable releído; `effects_enrolled` se incrementa
en la **misma** escritura. Contiguo, base 0, global. Probe K/L OK. **No** se duplica por stale
preparation (porque hay relectura). Correcto **para productores**; el lost update de C-W4-01 sí
puede reutilizar/retroceder ordinales porque publica un snapshot stale entero.

---

## 10. CALLER-EVIDENCE REGRESSION (M) — C-prev-1 CERRADO

`publicar_efecto_aplicado` re-adjudica con `clasificar_efecto(...)` (W3) y exige
`real is APPLIED **and** evidencia is APPLIED`. Probe P4: evidencia `APPLIED` con disco
`NOT_APPLIED` ⇒ `ErrorPublicacionUnidad`, **cero escrituras** (bytes idénticos). El argumento
`evidencia` es **intención**, no autoridad. Test `test_publicacion_rechaza_applied_sin_efecto_fisico`
presente y sensible (degradación confirma). **C-prev-1 cerrado.** El argumento `evidencia` es
redundante (input no autoritativo) y podría eliminarse en una limpieza futura, sin finding.

---

## 11. APPLIED PUBLICATION (N/O)

- **Re-observación física:** `publicar_efecto_aplicado` llama `_clasificar_efecto` que lee el
  disco **ahora** (W3), no un observable cacheado. **Correcto.**
- **Atomic APPLIED+frontier:** `construir_snapshot_aplicado(u, effect_seq, real)` construye en
  memoria `estado := APPLIED` **y** la frontera del fold, y se publica en **una** escritura.
  Probe P1/P5/P13: una sola publicación, sin `.tmp` residual, APPLIED y `byte_offset` avanzados
  juntos. Test `test_publicacion_es_una_sola_escritura_atomica` presente. **Correcto** en el camino
  normal y en recovery.
- **Excepción:** el bypass `marcar` (§15) sí separa APPLIED de la frontera.

---

## 12. POST-REPLACE FAILURE (Q/R)

- **Q (dir-fsync EIO post-replace):** probe P13 inyecta `EIO` en el 2.º `fsync` (dir, tras
  `replace`). Tras la excepción, la relectura muestra **NEW** (`estado=APPLIED`). W4 **no** hace
  rollback, no reintenta desde `u` viejo, no afirma «no ocurrió». **Correcto.**
- **R (objeto in-memory tras fallo):** `publicar_efecto_aplicado` construye `nuevo` con
  `construir_snapshot_aplicado` (copia, no muta `u` in place) y solo entonces llama
  `_publicar_unidad(nuevo)`. Si la publicación falla, el `u` del llamador **no** queda mutado. **Correcto.**
- `_normalizar_estados(u)` **sí** muta `u` in place antes de serializar (normaliza el enum
  `estado`); es una mutación de tipo, no de estado semántico, y ocurre dentro de `_serializar`.
  No se observó efecto engañoso. Minor informativo.

---

## 13. RECOVERY APPLIED (S/T)

- `recover_effect` re-adjudica **primero** contra el disco (W3) y reutiliza **la misma**
  `publicar_efecto_aplicado` para persistir APPLIED (no hay segunda autoridad). Probe P5: disk
  APPLIED + pending INTENT → APPLIED con `escrituras=1`, sin segundo append. **Correcto.**
- **Stale recover (S):** probe S con `U0` stale donde el efecto ya está APPLIED en disco →
  resultado **idempotente** (no sobrescribe con pérdida) porque el fold es determinista y `U0`
  no difería en efectos. **Pero** la protección es **accidental**: si el `U0` stale tuviera un
  conjunto de efectos distinto (C-W4-01), la recovery también perdería. La relectura no existe.
  Se agrupa con C-W4-01.

---

## 14. REPLAY CONTRACT (U/V/W/X/Y/Z)

- **`_ejecutar_replay` (V):** W4 implementa un replay **mínimo** que escribe
  `payload_destino` en `replay_envelope.target_fisico` (`coordinador.py`, `_ejecutar_replay`).
  **No** hay interfaz de callback inyectable, **no** hay fake executor, **no** hay verificación de
  precondición de replay (Y) separada: el replay es una escritura directa del propio W4.
  - El scope V exige, para APPROVABLE: (1) interfaz explícita de ejecución del efecto; (2) tests
    con fake inyectado; (3) W4 no afirma que exista producer productivo; (4) retorno no confiado;
    (5) re-observación tras callback; (6) re-adjudicación W3; (7) publicar solo entonces; (8) W6
    conecta sin cambiar semántica.
  - W4 cumple (3)(4)(5)(6)(7). **No** cumple (1) ni (2): no hay contrato de callback; el
    «skeleton» es una **escritura física dentro de producto W4**, no una orquestación con interfaz.
  - El scope dice: «Si “skeleton” hace no-op y recovery aún así puede avanzar: BLOCKER. Si simula
    artificialmente el efecto dentro de producto W4: scope violation.» `_ejecutar_replay` **simula
    el efecto dentro de producto W4** (escribe bytes de S/N/E/CREATE desde W4). Esto es una
    **scope violation** de la frontera W4→W6, aunque **acotada** a la rama de replay.
  - Adjudicación: **SKELETON W4 BLOQUEANTE** (no conforme) — por scope violation y por ausencia de
    contrato de callback con W6. Ver C-W4-04 abajo (§33bis). No es tan grave como los lost updates
    (no corrompe estado ajeno), pero incumple el boundary exigido por el scope V/AW.
- **W (callback aplica y luego lanza):** probe P7 (parcheando `_ejecutar_replay` para escribir y
  lanzar) → la excepción se propaga, el pending queda `INTENT`, y una recovery posterior
  re-adjudica a APPLIED **sin duplicar** (bytes finales == una sola vez). **Correcto** (NK6.2).
- **X (crash durante replay):** cubierto por `test_crash_entre_efecto_y_publicacion_re_adjudica_aplicado`
  y `test_recovery_es_repetible_sin_efectos_acumulados` (crash harness real): re-adjudica sin
  segundo replay. **Correcto.**
- **Z (retorno del replay):** W4 no confía en retorno (no hay retorno). Probe P6: el callback no
  es autoridad; la clasificación física decide (`RECOVERY_REQUIRED` cuando el disco no muestra el
  efecto). **Correcto.**

---

## 15. UNDECIDABLE / INTEGRITY / RESIDUE (AA-AC)

- `UNDECIDABLE`/`INTEGRITY_ERROR`/`CORRUPTION` → `RECOVERY_REQUIRED`, `escrituras=0`. Probes P8,
  tests `test_recover_undecidable_cero_escrituras`, `test_corruption_no_degrada_a_not_applied`,
  `test_undecidable_no_muta_a_aplicado`. **Correcto** (fail-closed, sin degradar a NOT_APPLIED).
- Residuo `NOT_APPLIED` → `aborto_limpio_permitido` o `RECOVERY_REQUIRED`. **Correcto**, salvo el
  problema de autoridad stale en el `clean_abort` resultante (§16).

---

## 16. CLEAN-ABORT AUTHORITY (AD-AN)

- **AD/AF (stale clean-abort):** `clean_abort(u)` hace `del u` y `eliminar_pending_durable`.
  Probe P9b: `TOOL` con `U0` elegible (sin efectos) y disco `U1` con un efecto inscrito →
  `clean_abort(U0)` **borra el pending U1**. `pending existe tras clean_abort(U0): False`.
  **BLOCKER C-W4-02.** La cadena `recover_effect(u_stale) → _resolver_residuo(u_stale) →
  aborto_limpio_permitido(u_stale) → clean_abort(u_stale)` hace que la decisión de elegibilidad se
  tome sobre un snapshot obsoleto y el unlink se aplique al durable vigente.
- **AE (witness race):** `aborto_limpio_permitido` verifica `verificar_testigo` y luego
  `clean_abort` hace `unlink`. Es un TOCTOU verificar→unlink. Bajo S1 monoproceso sin exclusión
  intra-proceso, no está garantizado que el storage no cambie entre ambos. El scope pide
  documentarlo si el kernel garantiza serialización; **el kernel no la garantiza explícitamente**
  para el intervalo verificar→unlink. Se subsume en C-W4-02.
- **AG (matriz de tipos):** set cerrado `{TOOL, CONTROL_CIERRE}` (`aborto.py:44`), correcto.
  `CONTROL_BOOTSTRAP` **nunca** abortable: probe P11 con testigo idéntico → `False`. Test
  `test_control_bootstrap_nunca_elegible_aunque_testigo_identico` verde. **Correcto.**
- **AH (condiciones):** (0)-(5) implementadas (`aborto.py:92-136`). (4) usa `verificar_testigo`
  (W2b). (3-bis) `_es_replayable`. **Correcto** en la parte evaluada; la cláusula (5) `M ==
  U.prueba_manifest` **no** compara `M` byte a byte (se declara en §14.4 del informe como
  diferida a W11) — **Minor/Major**, ver m-W4-02.
- **AI (commit ausente):** `_commit_ausente` = `all(clave not in u.model_fields_set ...)`. Usa
  la **presencia de las claves de preparación** en el payload (evidencia de forma durable
  normativa), **no** «W5 aún no existe». Correcto: si W5 publicara `commit_event`, la clave
  estaría presente y `_commit_ausente` daría `False`. **No** es un shortcut tautológico.
- **AJ (testigo authority):** `storage_limpio_respecto_al_begin` consume `verificar_testigo` (W2b);
  W4 no reimplementa size/hash/inventario. **Correcto.**
- **AK (same-size):** probe P10 → `False`. Test presente. **Correcto.**
- **AL (formas no autoritativas):** `verificar_testigo` (W2b) es la autoridad; W4 no las ignora por
  intuición. **Correcto.**
- **AM/AN (durable delete):** `eliminar_pending_durable` = `unlink + fsync(dir)` (W2a). Probe P12:
  unlink OK + `fsync(dir)` EIO → **propaga** `FalloInyectado`, no declara éxito; pending físicamente
  ausente. Test `test_clean_abort_propaga_fallo_de_fsync_dir`. **Correcto.**
- **AO (retry):** tras P12, segunda llamada encuentra pending ausente; `eliminar_pending_durable`
  hace `suppress(FileNotFoundError)` y luego `fsync(dir)` → **éxito silencioso**. El kernel no
  define idempotencia explícita de clean-abort; no se marca finding (fuera de contrato explícito).

---

## 17. PENDING CORRUPTION (AP)

Probe AP: `invalid_json`, `wrong_campaign`, `empty` → `ValidationError`; **no** borra ni repara;
no hay lectura tolerante. `leer_unidad` usa `TurnoPendiente.model_validate_json` (estricto).
**Correcto (fail-closed).**

---

## 18. SERIALIZATION (AQ)

- CLASE-A: las tres claves `commit_event*` **ausentes** (probe: `"commit_event" in JSON = False`).
  Tests `test_begin_normal_no_escribe_claves_de_preparacion`, `test_pending_roundtrip_es_lossless`.
  **Correcto.**
- **Desviación declarada (§14.1 del informe):** `_normalizar_estados` muta `estado` a enum antes de
  serializar porque `construir_snapshot_aplicado` (W3) asigna un `str`. Esto es un borde de
  serialización de W4 y no rompe el contrato; **Minor** documental.

---

## 19. `marcar` BYPASS (AR/AS/AT) — C-W4-03

`ContextoUnidad.marcar(identidad, estado)` (`coordinador.py:394-406`) localiza el dueño por
identidad y hace `dueno.efecto.estado = estado`, luego `_publicar(u)`. **No** re-adjudica, **no**
calcula el fold, **no** valida transición legal. Acepta cualquier string (incluido `"APPLIED"`).

Probe P14: `marcar(identidad, "APPLIED")` con efecto físico **ausente** → disco `estado=APPLIED`,
frontera **sin avanzar** (`64` vs offset esperado `63` → en el caso probado la frontera quedó
por detrás del fold requerido).

Validación con la autoridad W3:

```
validar_U ok: False  clase: None
motivos: ('fold objetivo no computable: bytes_objetivo=60 < offset_final=63 (NK7.4)',)
```

Es decir: W4 puede publicar durablemente un `U` que **W3 declara INVALID** — exactamente la forma
`APPLIED` + frontera stale que N38/C-8 prohíben y que NK7.3 regla 1 cierra.

Búsqueda de bypass directo (AS): única asignación de `estado` en W4 fuera de `marcar` es
`_normalizar_estados` (enum, no semántica). `marcar` es el **único** camino de bypass. No hay
tests de `marcar` (BD): el método es **dead code** sin cobertura, por lo que el bypass pasa verde.

**BLOCKER C-W4-03.**

---

## 20. W5/W6 BOUNDARY (AW/AX/AV/AU)

- **AW (0 commit event W5):** `grep` de `commit_event`/`commit_target_sha256`/`commit_event_orden`
  en W4 solo aparece en docstrings/comentarios y en la **lectura** `_commit_ausente`. **0
  escrituras.** Correcto.
- **AX (0 startup):** `grep` de `estado.coordinador|estado.aborto|CoordinadorUnidad|recover_effect|
  aborto_limpio` en `main.py`/`cli.py`/`nucleo/`/`herramientas/`/`__main__.py`/`__init__.py` → **0
  coincidencias.** Correcto.
- **AU (producer API):** `preparar_*` devuelven `op_id`/`subop_id` tras publicación durable;
  `test_coordinador_producers.py` cubre el contrato. Correcto.
- **AV (skeleton W6):** ver §14 — **SKELETON W4 BLOQUEANTE** (scope violation + sin contrato de
  callback). Ver C-W4-04.
- **AY (dependency direction):** `grep` de `coordinador|aborto` en `io.py`/`testigo.py`/
  `clasificadores.py`/`fronteras.py`/`validador_u.py` → **0** (no hay dependencia inversa
  W2/W3→W4). Correcto.

---

## 21. CRASH HARNESS (AZ/BA/BB/BC)

- **AZ:** `git diff HEAD` sobre `scripts/r1_05/crash_harness.py` y
  `scripts/r1_05/scenario_runner.py` → **sin cambios**; `tests/_r1_05_harness/faults.py` → **sin
  cambios**. Los escenarios W4 viven en fichero separado `escenarios_coordinador.py` (correcto).
- **BA:** `escenarios_coordinador.py` envuelve `os.link`/`os.replace` reales y llama
  `ctx.ready()` en la frontera, bloqueando; **sin `sleep`**, sin simulación tautológica; llama
  producto real (`begin_unidad`, `publicar_efecto_aplicado`). Correcto.
- **BB:** tras ejecutar `test_coordinador_crash_boundaries.py` (8 passed), **0** procesos
  `scenario_runner`/`crash_harness` vivos. Correcto.
- **BC:** `fallar_en` restaura los parches; dos casos consecutivos no contaminan (`os.fsync`
  vuelve a `posix`). Correcto.

---

## 22. TEST QUALITY (BD)

76 tests W4 focal, todos verdes. Mapeo a propiedades:

| propiedad | test | sensible a la degradación? |
|---|---|---|
| begin durable/exclusive | `test_begin_no_sobrescribe_pending_concurrente` | **sí** (C-prev-2) |
| caller evidence no autoritativa | `test_publicacion_rechaza_applied_sin_efecto_fisico` | **sí** (C-prev-1) |
| APPLIED+frontier atómica | `test_publicacion_es_una_sola_escritura_atomica` | parcial |
| tx mismatch | **ninguno** | — |
| **stale U** | **ninguno** | — |
| **update missing / resurrección** | **ninguno** | — |
| post-replace fsync failure | `test_clean_abort_propaga_fallo_de_fsync_dir` (solo unlink) | sí (unlink) |
| **post-replace fsync failure en PUBLICAR** | **ninguno** (probe P13 lo cubre) | — |
| replay callback lies | **ninguno** (no hay callback) | — |
| replay applies+throws | **ninguno** (probe P7) | — |
| crash during replay | `test_crash_entre_efecto_y_publicacion_...` | sí |
| **clean-abort stale U** | **ninguno** | — |
| clean-abort witness mismatch | `test_storage_no_limpio_misma_longitud...` | sí |
| bootstrap | `test_control_bootstrap_nunca_elegible...` | sí |
| unlink fsync failure | `test_clean_abort_propaga_fallo_de_fsync_dir` | sí |
| **`marcar` APPLIED bypass** | **ninguno** | — |

Faltan casos negativos reales para: stale U, tx mismatch, resurrección, post-replace en publicar,
replay callback, clean-abort stale, `marcar` bypass. **m-W4-01.**

---

## 23. EMPIRICAL PROBES (BE) — RESULTADOS CRUDOS

Ejecutados fuera de `tests/**` (`.scratch/r1-05-impl/w4/probes/`), sin editar producto.

| # | probe | resultado |
|---|---|---|
| P1 | stale U lost-update | **LOST-UPDATE CONFIRMADO** (efecto 2 desaparece) → C-W4-01 |
| P2 | update tras pending eliminado | **RESURRECCION-POSIBLE** (parte de C-W4-01) |
| P3 | begin concurrente (secuencial) | EXCLUSIVO |
| P3b | begin concurrente real (hilos) | EXCLUSIVO (1 ganador) |
| P4 | caller evidence APPLIED, disco NOT_APPLIED | FAIL-CLOSED (cero escrituras) |
| P5 | disk APPLIED + pending INTENT | APPLIED sin replay |
| P6 | replay retorno no autoridad | OK (RECOVERY_REQUIRED si disco no aplica) |
| P7 | replay aplica y luego lanza | OK (no duplica) |
| P8 | UNDECIDABLE cero escrituras | OK |
| P9b | clean_abort stale U | **BORRA-EVIDENCIA-NUEVA** → C-W4-02 |
| P10 | same-size witness mutation | OK (no limpio) |
| P11 | BOOTSTRAP same witness | OK (no abortable) |
| P12 | unlink OK + dir-fsync EIO | OK (propaga) |
| P13 | APPLIED post-replace dir-fsync EIO | OK (NEW visible, sin rollback) |
| P14 | `marcar(..., APPLIED)` bypass | **BYPASS-POSIBLE** (W3 declara INVALID) → C-W4-03 |
| S | recover stale U | NO-SOBRESCRIBE (idempotente accidental; subsumido en C-W4-01) |
| K/L | effect_seq contiguo con relectura | OK |
| AP | leer_unidad corruption | FAIL-CLOSED |
| AW/AX | boundary W5/W6 | 0 escrituras / 0 startup |

---

## 24. REGRESSION SENSITIVITY (BF)

- **C-prev-1:** degradación in-process de `publicar_efecto_aplicado` a «confiar en evidencia» →
  los bytes de `U` cambian; el test de regresión **detecta** la degradación. **Sensible.**
- **C-prev-2:** degradación de `_crear_unidad_exclusiva` a `exists→replace` → el pending
  concurrente se clobbea; el test `test_begin_no_sobrescribe_pending_concurrente` lo detecta.
  **Sensible.**
- **Nuevos Critical (C-W4-01/02/03):** **sin** test sensible (no existen casos stale). **m-W4-01.**

---

## 25. GATES (BG)

| gate | reportado | medido | nota |
|---|---|---|---|
| W4 focal (7 ficheros) | 76 | **76 passed** | ✓ |
| W3 | 182 | 134 (subset elegido) | subset-dependente; no exigible |
| W2b | 169 | **169 passed** | ✓ |
| W2a | 41 | **41 passed** | ✓ |
| W0b selfcheck | 15 | **15 passed** | ✓ |
| W1 | 22 | 24 (subset elegido) | subset-dependente |
| `ruff check .` | All passed | **All passed** (excluyendo mis probes en `.scratch/`) | ✓ producto limpio |
| `mypy src/dm_agent` | Success | **Success: no issues found in 78 source files** | ✓ |
| `check_linea_base.py` | ✓ | ✓ | ✓ |
| `check_perfil.py` | ✓ | ✓ | ✓ |
| `pytest -q` | 2582 | **2582 passed** | ✓ |

Nota: `ruff check .` da 9 errores **solo** en mis ficheros de sonda (`.scratch/r1-05-impl/w4/probes/`),
creados por este review. El producto W4 (`src/`, `scripts/r1_05/`, tests W4) está limpio.

---

## 26. FORMAT (BH) y BASELINE (BI)

- `ruff format --check` sobre paths W4: sin cambios pendientes (reporte); el conteo global no crece
  por W4 (verificado por el reporte; no se re-ejecutó `format` para no editar).
- `tests/test_r1_05_baseline.py`: solo queda `validar_argumentos_herramienta` (W8a) en el inventario
  de símbolos ausentes; **no** referencia símbolos W4. **Sin discrepancia.**

---

## 27. FALSE POSITIVES DESCARTADOS

- «`os.replace` es atómico ⇒ sin lost update»: **falso**, ver §3.
- «S1 monoproceso ⇒ stale-U imposible»: **falso** como garantía; S1 describe el modelo de fallo
  (un proceso escritor), no exclusión mutua intra-proceso de las APIs que reciben `u`.
- «`_publicar_unidad` es update-only»: **falso**, `os.replace` crea; ver §4.
- «No hay código que recree el pending» (informe §9): **inexacto**; ver §4.
- «`marcar` es inofensivo porque el kernel lo nombra»: **falso**; el kernel lo nombra como accesor
  de estado **sin** autoridad de frontera, y NK7.3/N38 exigen que APPLIED pase por la publicación
  atómica. W4 lo expone sin guarda → INVALID.
- W5/W6/startup leaks: **descartados** (0 hallazgos).
- Crash harness intacto / orfandad / contaminación de fallos: **descartados** (OK).

---

## 28. FINDINGS

### C-W4-01 — BLOCKER — stale `u` publica un snapshot que pierde estado durable más nuevo (lost update) y puede resucitar el pending

- **Clause:** NK7.3 («publicar ESE U en UNA sola escritura atómica durable»), NK7.4 regla 1
  («es una función del U observado»), NK8.3 (recovery lee `U` del durable), NK1.5-ter regla 4
  (binding por `turno_tx_id`), NK0.5 (la autoridad es el `turno_pendiente.json` durable).
- **file:line:** `src/dm_agent/estado/coordinador.py:583-591` (`_publicar_unidad`),
  `:593-628` (`publicar_efecto_aplicado`), `:631-681` (`recover_effect`).
- **durable starting state (OLD/CURRENT):**
  ```
  OLD (U0, en manos de B)   = { subops: [e0(seq=0, INTENT)], effects_enrolled: 1 }
  CURRENT (disco, U1)       = { subops: [e0(seq=0, INTENT), e1(seq=1, INTENT)], effects_enrolled: 2 }
  ATTEMPTED (desde U0)      = { subops: [e0(seq=0, APPLIED)], effects_enrolled: 1 }
  ```
- **concurrent/stale action:** B publica `publicar_efecto_aplicado(U0, 0, APPLIED)` tras A haber
  inscrito `e1` y publicado desde `U1`.
- **physical observable:** `turno_pendiente.json` tras la llamada = `subops=[e0 APPLIED]`,
  `effects_enrolled=1`; `e1` ha desaparecido.
- **actual semantic result:** lost update silencioso (sin excepción, sin log).
- **expected result:** fail-closed o relectura+merge; `e1` nunca debe desaparecer.
- **consequence:** pérdida de un efecto `INTENT` durable; posible reutilización de `effect_seq`;
  corrupción de la coherencia del fold; riesgo de doble ejecución o pérdida de evidencia.
- **minimal correction:** en `_publicar_unidad` (o antes de construir el snapshot en
  `publicar_efecto_aplicado`/`recover_effect`), **releer** el durable y (a) comparar
  `turno_tx_id` y exigir que el `u` recibido sea la revisión vigente (compare-before-write por
  `turno_tx_id` + estado/frontier), o (b) recomponer el snapshot **desde el durable vigente**
  aplicando solo el cambio del `effect_seq` pedido. Si no coincide ⇒ fail-closed
  (`RECOVERY_REQUIRED`), **cero escrituras**. No basta «el kernel es monoproceso»: la API recibe un
  `u` del llamador y debe tratar el durable como autoridad.

### C-W4-02 — BLOCKER — `clean_abort(u_stale)` borra el `turno_pendiente.json` vigente

- **Clause:** NK13 (el aborto limpio es «una sola acción por disco» sobre la unidad **abierta**
  vigente; (4.a) igualdad exacta; (5) `commit_event` ausente), NK0.5.
- **file:line:** `src/dm_agent/estado/coordinador.py:694-698` (`clean_abort`),
  `:683-692` (`_resolver_residuo`), `src/dm_agent/estado/aborto.py:92-136`.
- **durable starting state:**
  ```
  OLD (U0, en manos del caller) = { tipo: TOOL, subops: [], ops: [] }        (elegible)
  CURRENT (disco, U1)           = { tipo: TOOL, subops: [e0 INTENT] }       (NO elegible)
  ATTEMPTED                     = unlink(U) sobre el disco
  ```
- **concurrent/stale action:** `clean_abort(U0)` (o `recover_effect(U0, seq)` que llega a
  `_resolver_residuo` → `clean_abort(U0)`).
- **physical observable:** `turno_pendiente.json` **ausente** tras la llamada.
- **actual semantic result:** se borra una unidad con un efecto inscrito; evidencia perdida.
- **expected result:** la elegibilidad debe decidirse sobre el durable vigente; si el durable
  cambió, **no** abortar (fail-closed).
- **consequence:** pérdida de evidencia; la unidad nueva queda abandonada sin adjudicar; posible
  re-BEGIN sobre storage inconsistente.
- **minimal correction:** `clean_abort` debe **releer** el durable y verificar que el `u` recibido
  coincide (mismo `turno_tx_id` y mismo contenido relevante) **antes** del `unlink`; si no
  coincide ⇒ no borrar y fallar cerrado. Alternativamente, `clean_abort` no debe recibir `u`:
  debe leer el durable vigente, recomputar `aborto_limpio_permitido` sobre él y solo entonces
  unlink.

### C-W4-03 — BLOCKER — `marcar(identidad, "APPLIED")` bypassa NK7.3 y publica un `U` INVALID

- **Clause:** NK7.3 regla 1 (APPLIED y frontera se publican juntos), NK7.4 regla 2 / N38 / C-8
  (`APPLIED` con frontera obsoleta ⇒ INVALID), NK5 (transiciones legales de estado).
- **file:line:** `src/dm_agent/estado/coordinador.py:394-406` (`marcar`).
- **durable starting state:** `U` con `e0(seq=0, INTENT)`, frontera objetivo `F`.
- **action:** `ctx.marcar(identidad_e0, "APPLIED")` sin efecto físico.
- **physical observable:** `turno_pendiente.json` con `efecto.estado = "APPLIED"` y
  `sesion_objetivo_frontier` sin avanzar.
- **actual semantic result:** `validar_U` (W3) → `ok=False`, motivo «fold objetivo no computable:
  bytes_objetivo=60 < offset_final=63 (NK7.4)». `U` durable **INVALID**.
- **expected result:** `marcar` no debe poder establecer `APPLIED`; APPLIED debe pasar por
  `publicar_efecto_aplicado` (re-adjudicación + fold atómico).
- **consequence:** forma `APPLIED`+frontera stale persistida; el recovery posterior puede
  re-adjudicar y «corregir», pero el estado intermedio es inválido y cualquier consumidor que lo
  lea (gate, validar_U, arranque) falla cerrado o toma decisión errónea.
- **minimal correction:** en `marcar`, rechazar `estado == "APPLIED"` (derivar a
  `publicar_efecto_aplicado`) y validar la legalidad de la transición según NK5
  (`INTENT→{NOT_APPLIED,UNDECIDABLE}`, terminal `APPLIED`); o retirar `marcar` de la superficie
  pública de W4 hasta que exista el productor que lo use con la frontera.

### C-W4-04 — MODERATE-MAJOR (boundary) — replay skeleton W4 viola la frontera W6

- **Clause:** PLAN W4 («No hay producer físico productivo (eso llega en W5/W6/W9)»), scope V/AW.
- **file:line:** `src/dm_agent/estado/coordinador.py` (`_ejecutar_replay`, `:1000+`).
- **action:** la rama `NOT_APPLIED` + `REPLAYABLE` escribe físicamente `payload_destino` en
  `target_fisico` **desde producto W4**, sin interfaz de callback ni fake inyectable.
- **actual:** replay = escritura directa W4 (simula el efecto dentro de producto).
- **expected (scope V):** interfaz explícita de ejecución del efecto + tests con fake inyectado;
  W6 conecta sin cambiar semántica.
- **consequence:** acoplamiento prematuro; W6 no tiene contrato de inyección; el «skeleton» hace
  trabajo de producer, no de orquestación.
- **minimal correction:** extraer un `Protocol`/callable `EjecutorDeEfecto` inyectable (por
  constructor del coordinador), dejar `_ejecutar_replay` como orquestación (precondición durable
  → invocar ejecutor → re-observar → W3 → publicar), y tests con fake. Adjudicación: **SKELETON
  W4 BLOQUEANTE** según el criterio del scope V; no bloquea por corrupción, pero incumple el
  boundary exigido.

### M-W4-01 — MODERATE — JOIN interno sin comprobación de binding

- **Clause:** NK3 («un JOIN hereda la identidad … un JOIN con `campaña_id` distinto es
  `RECHAZO_IDENTIDAD`»).
- **file:line:** `src/dm_agent/estado/coordinador.py:510-518`.
- **action:** `begin_unidad(tipo, *, sesion_predecesora_id, sesion_objetivo_id, llamador=INTERNO)`
  con `U` presente → JOIN que **descarta** los argumentos.
- **actual:** acepta `tipo_unidad`/sesiones arbitrarios; no valida contra la `U` vigente.
- **expected:** rechazar aportes divergentes (`RECHAZO_IDENTIDAD`).
- **consequence:** un JOIN accidental podría creer que pertenece a otra sesión/campaña.
- **minimal correction:** comparar los argumentos no nulos del JOIN con la `U` vigente y fallar
  cerrado si divergen.

### m-W4-01 — MINOR/MAJOR (test quality) — sin casos stale/tx-mismatch/resurrección/bypass

- **file:line:** `tests/test_coordinador_publicar_aplicado.py`, `test_coordinador_recover_effect.py`,
  `test_aborto_limpio.py`, `test_coordinador_producers.py`.
- **actual:** ningún test ejerce un `u` obsoleto, un `turno_tx_id` divergente, resurrección,
  post-replace en publicar, callback de replay, clean-abort stale, ni `marcar` APPLIED.
- **consequence:** los tres Critical pasan la suite verde.
- **minimal correction:** añadir 1 caso negativo por propiedad (§22), rojo antes del fix.

### m-W4-02 — MINOR — cláusula (5) de NK13 (`M == U.prueba_manifest`) no compara byte a byte

- **file:line:** `src/dm_agent/estado/aborto.py:133-136`.
- **actual:** se apoya en la coherencia estructural + `_commit_ausente`; la comparación byte a byte
  se difiere a W11 (declarado en el informe §14.4). Aceptable como diferido, pero conviene
  registrarlo como deuda explícita del predicado.

---

## 29. ADJUDICATED VERDICT

**ROJO.** W4 **no** cumple la condición de aprobación del scope:

- ❌ «no lost updates normativamente posibles» — **falso** (C-W4-01).
- ❌ «stale U no puede publicar/delete incorrectamente» — **falso** (C-W4-01, C-W4-02).
- ❌ «no pending resurrection» — **falso** (C-W4-01/P2).
- ❌ «marcar no bypass APPLIED» — **falso** (C-W4-03).
- ❌ «replay skeleton W4 conforme al boundary W6» — **falso** (C-W4-04).
- ❌ «0 Moderate» — M-W4-01.
- ✅ begin exclusivo real, tx presente en productores, intent durable antes de efectos,
  APPLIED+frontier atómica en el camino normal/recovery, caller-evidence no autoritativa
  (C-prev-1 cerrado), post-replace uncertainty handled, recovery re-observa, replay return no
  autoridad, crash durante replay no duplica, UNDECIDABLE/integrity cero escrituras, witness
  exacto, BOOTSTRAP nunca abortable, durable unlink correcto, 0 W5, 0 writers, 0 startup.

**NO se declara el HARD STOP verde.** No se edita, no se commitea, no se avanza a W5.

### Corrección mínima agregada (para una fix wave W4)

1. **Autoridad del durable en las tres APIs con `u`:** `publicar_efecto_aplicado`, `recover_effect`
   y `clean_abort` deben **releer** el `turno_pendiente.json` vigente y exigir coincidencia con el
   `u` recibido (al menos `turno_tx_id` + contenido relevante) antes de mutar/borrar; si no
   coincide ⇒ fail-closed, cero escrituras. Preferible: recomponer el snapshot desde el durable
   vigente en vez de desde el `u` del llamador.
2. **`clean_abort` sin `u`:** recomputar `aborto_limpio_permitido` sobre el durable vigente.
3. **`marcar`:** prohibir `APPLIED` (derivar a `publicar_efecto_aplicado`) y validar transiciones.
4. **Replay:** interfaz inyectable `EjecutorDeEfecto` + tests con fake (C-W4-04).
5. **JOIN:** binding check (M-W4-01).
6. **Tests:** un caso negativo rojo por propiedad (m-W4-01).

Con (1)-(3) cerrados y sus tests de sensibilidad, W4 podría re-adjudicarse a verde; (4)-(6) deben
resolverse o diferirse **por escrito** con aprobación explícita antes de aprobar W4.

**PARA.**
