# ADJUDICACION-W11-F3-BOOTSTRAP-PRODUCTIVO

> Corrección del único finding de `.scratch/r1-05-impl/w11/VERIFICACION-SOL-W11-F1-F3-MICRO-CLOSURE.md`
> (0 Critical, 1 Moderate): `CONTROL_BOOTSTRAP` interrumpido con `M` ausente no se recuperaba desde
> el arranque productivo.
> Sesión de implementación W11. READ-ONLY sobre los reviews; se corrige SOLO F3. Sin commit, sin
> staging. `HEAD` sigue `626cae5`. No se reabre F1 ni F2, no se relaja `disponible()`, no se toca W9,
> W10, W12 ni R1-06.

---

## 1. Preflight

```
git rev-parse HEAD        -> 626cae53e10d62ceca3e32a379c88517ef9b0069
git diff --check          -> limpio
git diff --cached --stat  -> vacío (0 staged)
```

Trabajo W11 preservado (sin `reset`/`clean`/`stash`/`restore`).

---

## 2. Root cause exacta

Con `M` ausente y una `U CONTROL_BOOTSTRAP` durable pendiente:

1. `admitir_unidad` devuelve `RECUPERAR` (correcto: NK11.2 paso 2 / NK11.3 O1-O8).
2. `bucle._arranque_normativo` **difería** el recovery a `TurnoDurable` y retornaba.
3. `TurnoDurable` solo ejecuta `_recuperar_pendiente` si `disponible()`, y `disponible()`
   (`turno_durable.py:192-204`) exige `M.version_schema == 2` con `sesion_id`.
4. Como el bootstrap interrumpido **aún no ha creado `M`**, `disponible()` es `False` y el recovery
   **nunca** se ejecuta.
5. El producto cae al camino legacy (`agente.responder`), que **apenda al fichero de la sesión
   objetivo de la `CREATE_BACKED`** del bootstrap.

Repro del review (harness W0b, crash `pre_commit`, luego constructor productivo + turno):

```
bootstrap planned session: sesion-e3aa… size: 88
adm before: RECUPERAR       turno.disponible(): False
procesar -> 'hola'
U still pending: True       M exists: False
target session changed by legacy turn: True | size 88 -> 263
PROPER RECOVERY FAILED: ErrorBootstrap … INTEGRITY_ERROR (NK6.1) (NK11.3)
```

Consecuencia: pérdida permanente de recuperabilidad del bootstrap (el target deja de coincidir con su
prueba). Contraviene NK11.2-bis regla 1 (la FASE 0 de la petición nueva no precede a la recuperación
de la `U` existente) y NK11.3.

---

## 3. Seam corregido (mínimo, reutilizando el owner existente)

- `src/dm_agent/nucleo/arranque.py`: `ResultadoAdmision` gana `tipo_unidad: str | None = None`,
  poblado **solo** en el retorno `RECUPERAR` con `U` presente. La admisión no cambia de semántica ni
  se reordena ningún escalón (F1 intacto).
- `src/dm_agent/nucleo/turno_durable.py`: nueva fachada
  `recuperar_bootstrap_campaña(*, raiz_storage, campaña_id, registro, timestamp)`. Construye el
  `CoordinadorUnidad` con `EjecutorReplayReal` y la **misma seam INTERNAL** que `bootstrap_campaña`
  y delega en `recuperar_bootstrap_clase_a` (owner único: re-adjudica, cierra y commitea una vez).
  No abre una segunda `U` ni exige `M`.
- `src/dm_agent/nucleo/bucle.py` `_arranque_normativo`, rama `RECUPERAR`:
  - `M` presente ⇒ se conserva el diferido a `TurnoDurable` (escalones 4-7 antes del primer turno).
  - `M` ausente + `tipo_unidad == "CONTROL_BOOTSTRAP"` ⇒ `recuperar_bootstrap_campaña` **antes** de
    READY, seguido del escalón 8 (`reparar_proyeccion`).
  - `M` ausente + `U` `NORMAL`/`TOOL`/`CONTROL_CIERRE` ⇒ `ErrorResolucionCampaña` (fatal de arranque,
    cero REPL, cero escrituras). Esos tipos exigen `M` predecesor; no existe autoridad de recovery
    sin ancla.

No se añade ningún clasificador, replay ni lógica de bootstrap nuevos: se **enruta** la `U` al owner
autoritativo. La validación O1-O8 (tipo, campaña, testigo, `M` ausente, `commit_event` ausente, no
TARGET) la ejecuta `recuperar_bootstrap_clase_a` / `_bootstrap_exigir_contrato`.

---

## 4. Por qué NO se relajó `disponible()`

`disponible()` es el gate del camino durable general de W9: sin `M` v2 no hay ancla de commit y
`NORMAL`/`TOOL`/`CONTROL_CIERRE` no tienen autoridad de recovery. Relajarlo para «cualquier `U`»
permitiría recoveries sin su `M` y rompería invariantes previos. La excepción es **exclusiva** del
`CONTROL_BOOTSTRAP` (el único tipo que normativamente puede existir con `M` ausente, NK11.3 O4) y vive
en el **borde de arranque**, no en `disponible()`. `disponible()` queda byte-idéntica
(`git diff` sin cambios en esa función).

---

## 5. Repro antes/después

Antes (finding, §2): tras el crash, el constructor productivo dejaba `M=False`, `U=True`, sesión
88→263 y `INTEGRITY_ERROR` al recuperar después.

Después (sonda independiente `/tmp/solw11b/probe_hk_prod.py`, harness W0b real, proceso 2 =
`SesionInteractiva` productivo), las tres ventanas:

```
[pre_effect]  post-kill U=True M=False adm=RECUPERAR
    PRODUCTIVE recovery: OK out='hola'
    final: M=True U=False sessions=['sesion-…']   (1 sesión)
[post_effect] idem
[pre_commit]  idem
```

Test permanente `test_f3_productivo_recupera_bootstrap_interrumpido` asienta que, antes del recovery,
los bytes de la sesión parcial son **exactamente** los mismos (0 append de turno normal), y que el
turno W9 posterior avanza `M.turno`.

---

## 6. Hard-kill productivo

`scripts/r1_05/escenarios_w11.py::startup_productivo_recupera_bootstrap` construye `SesionInteractiva`
real (config mínima, `http_client` explosivo para que un fallo de recovery no dé falso verde). Proceso
1: `crash_bootstrap` (SIGKILL en `pre_effect`/`post_effect`/`pre_commit`). Proceso 2: el arranque
**productivo**, no el helper de recovery. `tests/test_arranque_crash.py` (+6):

- `test_bootstrap_hardkill_recupera_por_arranque_productivo[3 puntos]`: 1 sesión, `M` v2, `U`
  ausente, admisión posterior `ADMITIDO`.
- `test_bootstrap_hardkill_productivo_tercer_arranque_idempotente[3 puntos]`: tercer arranque sin
  escrituras autoritativas.

El hard-kill previo (proceso 2 = primitiva) sigue verde: la durabilidad subyacente se conserva.

---

## 7. Sensibilidad

Se añade `F3_defer_bootstrap_recovery` al conjunto externo (copia aislada, `PYTHONPATH` explícito):
en `_arranque_normativo` se fuerza de nuevo el diferido (`if m_actual is not None or True: return`),
reintroduciendo la dependencia de `TurnoDurable.disponible()`. Resultado: **RED** (11 failed:
los 2 E2E productivos, los 3 fail-closed y los 6 hard-kill productivos). Reconfirma que el test
detecta F3.

S1-S10 siguen todas RED con el árbol corregido.

---

## 8. Gates reales

```
W11 focal (5 ficheros)               -> 49 passed
tests/test_arranque_crash.py         -> 12 passed
tests/test_arranque_producto_e2e.py  -> 11 passed
W9 focal / W10 focal                 -> verde
W4-W8b focal (231 tests)             -> verde
ruff check src tests scripts         -> All checks passed!
ruff format --check src tests scripts-> 294 files already formatted
mypy src/dm_agent                    -> Success: no issues found in 90 source files
python scripts/check_linea_base.py   -> ✓
python scripts/check_perfil.py       -> ✓
pytest -q                            -> 3160 passed (baseline 3148 + 12)
```

---

## 9. Estado final

```
git rev-parse HEAD        -> 626cae5 (sin avanzar)
git diff --check          -> limpio
git diff --cached --stat  -> vacío (0 staged)
```

---

## 10. Closure

| criterio | estado |
|---|---|
| F1 | **CLOSED** (regresión verde) |
| F2 | **CLOSED** (regresión verde) |
| F3 | **CLOSED** |
| `M` ausente + `CONTROL_BOOTSTRAP` pendiente + arranque productivo | **RECOVERED** |
| `NORMAL`/`TOOL`/`CONTROL_CIERRE` + `M` ausente | **FAIL-CLOSED** |
| segundo bootstrap | **BLOCKED** (owner único; 1 sesión/1 commit) |
| turno productivo antes del bootstrap recovery | **IMPOSSIBLE** (0 append; bytes idénticos) |
| turno productivo después del recovery | **GREEN** (W9 avanza `M.turno`) |
| `disponible()` | **sin cambios** |
| S1-S10 + F3_sens | **RED** |
| W9 / W10 / W12 / R1-06 | **intactas** |

`R1-05 W11 F3 PRODUCTIVE BOOTSTRAP RECOVERY CORREGIDO Y VERDE — PENDIENTE MICRO-CLOSURE FINAL SOL`.

No commit. Y PARA.
