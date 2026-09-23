# Simulación dirigida — Ancla de commit de `E` (`ConfirmedEventAnchor`)

> Escenarios resueltos por lectura del kernel corregido
> (`doc/specs/2026-09-22-r1-05-kernel-normativo.md`, 4838 líneas). Cada fila mapea un disco/observable
> a **una** acción determinista. Cierra el único Critical del closure review
> (`VERIFICACION-SOL-CLOSURE-R1-05.md`, N-1) aplicando la **opción (a)**. Repo `main` @ `89228a9`.
> Sin PLAN, sin implementación, sin commit, sin SPEC v9, sin cambio arquitectónico.

Convenciones: `P` = prefijo pre-commit confirmado (`bytes(E)[0:O]`); `O = M.eventos_byte_offset`;
`H = M.eventos_prefix_sha256 = sha256(P)`; `C` = evento de commit canónico (`C.id =
M.evento_confirmado_id`); `U` = `TurnoPendiente`.

Semántica fijada (NK1.3 regla 1-bis): `O` es el **offset de INICIO** del evento de commit confirmado
actual, **no** `len(E)`; `H` cubre **sólo** el prefijo pre-commit. El estado confirmado de `E` es
`ConfirmedEventAnchor(M, E) = (P por huella) + (C desde O por identidad/carga canónica)`.

---

## E1 — NORMAL COMMIT SIN CRASH

- **Estado inicial.** `E = P` (prefijo pre-commit ya validado en estricto). `O := len(P)`,
  `H := sha256(P)`.
- **Recorrido.** NK9.2 pasos 3-4 fijan `e_precommit_offset = len(E)` y
  `e_precommit_sha256 = sha256(bytes(E)[0:e_precommit_offset])` **antes** del commit event. Paso 5
  sella `TARGET` con `eventos_byte_offset = O` y `eventos_prefix_sha256 = H` (no se recalcula). Paso 6
  construye `C`. Paso 8 `PREDECESSOR` ⇒ un despacho `turno.confirmar` que escribe `M` y **luego** apenda
  `C`. Paso 9-10: `M == TARGET`, `verificar_commit_event_confirmado(M, E)` OK, `tail(E) == C.id`,
  `unlink U`.
- **Resultado.** `M`: `offset=O`, `hash=H`, `event_id=C.id`. `E = P || C`.
- **Clasificación.** `TARGET` (NK9.4). **Acción única.** `unlink U` + `fsync(dir)`.
- **No autorreferencia.** `H = sha256(P)` hashea bytes que existen **antes** de `C`; `C.datos` contiene
  el `TARGET` (== `M`), pero `M` **no** hashea `C`. Acíclico. ✔

## E2 — CRASH DESPUÉS DE M, ANTES DE C

- **Estado inicial.** `E = P`. `M` ya escrito como `TARGET` (orden real R0-03: estado **antes** de
  evento, `transicion.py` `guardar_ficha:356-368`/`_commit:1389-1412`). `U` presente (`CLASE-B`),
  `commit_event.id ∉ E`.
- **Recorrido.** Preflight NK9.4: `M == TARGET` ∧ `commit_event.id ∉ E` ∧ `E` termina EXACTAMENTE en
  `O` ∧ `sha256(bytes(E)[0:O]) == H` ⇒ **`COMMIT_PENDIENTE`**. R0-03 apenda el **MISMO** `C` persistido
  (`U.commit_event`); **cero** reconstrucción, **cero** nuevo `id`/`timestamp`. Reclasificar.
- **Resultado.** `E = P || C`, `M == TARGET`.
- **Clasificación.** `COMMIT_PENDIENTE` → tras el append, `TARGET`. **Acción única.**
- **No nuevo evento.** El evento se **lee** de `U.commit_event` (inmutable desde PREPARE); jamás se
  invoca el constructor. ✔

## E3 — CRASH DESPUÉS DE C

- **Estado inicial.** `E = P || C`. `M == TARGET`, `U` presente.
- **Recorrido.** Preflight NK9.4: `M == TARGET` ∧ `verificar_commit_event_confirmado(M, E)` (prefijo
  `[0:O]` intacto; registro en `O` con `id == C.id`, `tool == "turno.confirmar"`, `tipo ∈ NK1.10`,
  `datos == M`) ∧ `E[C.id] === U.commit_event` ⇒ **`TARGET`**.
- **Clasificación.** `TARGET`. **Acción única.** **Cero** re-despacho: verificar + `unlink U` +
  `fsync(dir)`. Idempotente (NK9.7).

## E4 — PREFIJO MODIFICADO MISMA LONGITUD

- **Estado inicial.** `P' != P`, `len(P') == len(P)`, `M`/`O`/`H` sin cambio.
- **Recorrido.** Escalón 0.b-0 (NK8.3) / NK11.2-bis escalón 3 / `verificar_commit_event_confirmado`
  pieza 1: `sha256(bytes(E)[0:O]) == sha256(P') != H` ⇒ mismatch.
- **Clasificación.** `FAIL CLOSED` (N37/K2/H1). **Acción única.** `RECOVERY_REQUIRED`, cero escrituras.
- **Q1 cubierto.** El ancla física del prefijo pre-commit sigue siendo el juez, no la longitud. ✔

## E5 — COMMIT EVENT MODIFICADO MISMA LONGITUD

- **Estado inicial.** `P` intacto; la línea de commit sustituida por `C' != C`, `len(C') == len(C)`,
  **mismo `id`**, `datos` alterado (p. ej. un campo del `EstadoPartida` o `turno_tx_id`).
- **Recorrido.** `verificar_commit_event_confirmado` piezas 6-7: `C'.id !=
  uuid5(NS, f"{C'.datos.campaña_id}:{C'.datos.turno_tx_id}:commit")` o `C'.datos` (EstadoPartida v2) no
  es IGUAL CAMPO A CAMPO a `M` ⇒ ROTO. Si además se altera el `id`: pieza 3 (`C.id == CID`) falla. Si
  se altera `tipo`/`tool`: piezas 4-5 fallan.
- **Clasificación.** `FAIL CLOSED`. **Acción única.** `RECOVERY_REQUIRED`, cero escrituras.
- **Tras `unlink U`.** Idéntico: el ancla es `M`, no `U` (H14). **Q2 cubierto** para toda sustitución
  que altere un campo load-bearing. ✔

## E6 — COMMIT EVENT MISMO ID, DATOS ALTERADOS

- **Estado inicial.** Caso específico de E5 con `id` y longitud conservados y **sólo** `datos` alterado
  (incluido `datos.turno_tx_id`/`datos.campaña_id` o cualquier campo del `EstadoPartida` embebido).
- **Recorrido.** Pieza 6 (liga `id` a `datos.campaña_id`/`datos.turno_tx_id`) y/o pieza 7
  (`datos`-EstadoPartida == `M`) ⇒ ROTO.
- **Clasificación.** `FAIL CLOSED`. **Acción única.** `RECOVERY_REQUIRED`, cero escrituras.
- **Límite declarado.** Una sustitución que altere **sólo** `timestamp`/`actor`/`objetivo`/`motivo`
  **no** se detecta: son campos declarados **NO load-bearing** (NK1.3 r.1-bis), y por tanto Q3 se
  cumple en su forma condicional («si esos campos son load-bearing»). **Q3 cubierto** para los campos
  que portan la confirmación. ✔

## E7 — NUEVA U POSTERIOR

- **Estado inicial.** `E = P || C || tail_nueva_U` (una `U` **posterior** con efectos `APPEND_BACKED`
  sobre `E`). `M` sigue confirmando `P || C`.
- **Recorrido.** Validación del estado confirmado por `M` (parte A): prefijo `[0:O]` por huella +
  commit event canónico en `O` contra `M` ⇒ OK. La cola posterior (parte B) **no** forma parte del
  commit anterior: se adjudica contra la `U` posterior por `atribuir_tail` (NK11.4-bis B), en orden
  `effect_seq`.
- **Clasificación.** Estado confirmado `OK`; tail `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE` por
  `atribuir_tail`. **Acción única** por efecto. **No** se declara corrupción por la mera existencia de
  bytes legítimos posteriores, y **no** se exige `len(E) == O + len(C)` de forma universal.
- **Separación A/B.** A = `[0:O]` + `C`; B = tail posterior. Sin colisión de autoridades. ✔

---

## Resultado

- **E1..E7 deterministas**: una acción por disco.
- **Cobertura:** commit normal (E1); M-antes-de-evento recuperable (E2); after-event idempotente (E3);
  prefijo corrupto (E4); commit event corrupto (E5/E6), incluso tras `unlink U`; nueva `U` posterior
  compatible (E7).
- **Sin autorreferencia** en ningún escenario: el hash del prefijo cubre solo bytes anteriores al
  commit event; el commit event se liga a `M` por igualdad de contenido, no por huella de sí mismo.
- **Sin pérdida, duplicación, corrupción silenciosa, commit parcial, falso limpio ni cross-campaign.**
