# VERIFICACIÓN SOL W5 — CLOSURE REVIEW (R1-06)

> **Reviewer final adversarial de W5. Review only.** No se modificó producto, tests ni
> evidencia histórica. Las sensibilidades se ejecutaron sobre una copia aislada
> (`/tmp/w5closure`, `rsync` del árbol, `__pycache__`/`.pytest_cache` excluidos) con
> `PYTHONPATH=/tmp/w5closure/src` explícito, porque el entorno `rpg` tiene el paquete
> instalado en modo editable apuntando al repo real: **sin `PYTHONPATH` toda sonda mide el
> repo original, no la copia** (trampa ya conocida de la casa; ver AGENTS §13.2 de las
> specs y la sección de sondas). El repo real no se tocó.
>
> **Modelo:** GPT-5.6 Sol · thinking high · contexto fresco · sin fallback.
> **Base:** `41530f2753056b8272fb10b6071b2396c6dc1e04` (`main`, W0-W4 CLOSED, W5
> UNCOMMITTED).
>
> **Veredicto: APROBAR W5 — 0 Critical / 0 Moderate / 1 Low (F4, re-evaluado y confirmado LOW).**

---

## 0 — PREFLIGHT

```
git rev-parse HEAD        -> 41530f2753056b8272fb10b6071b2396c6dc1e04   ✔ (coincide con la base)
git branch --show-current -> main                                        ✔
git diff --cached --name-only -> (vacío)  0 staged                       ✔
git diff --name-only      -> io.py, migracion.py, arranque.py (sólo W5)
untracked W5              -> esquemas/migracion.py, tests/test_migracion_interrumpida_r1_06.py,
                             scripts/r1_06/, .scratch/r1-06-impl/w5/
storage/ real             -> git status vacío; 49 ficheros; 0 journal.json; 0 selector
```

`.scratch/r1-06-impl/w5/VERIFICACION-SOL-W5.md` **intacta** (sólo lectura; no se editó).
`CORRECCION-W5-F1-F2-F3.md`, `VERIFICACION-W5.md`, `W5-CONTRACT.md` leídos completos.
PLAN congelado `doc/plans/2026-10-01-r1-06-...md` §§5.1-5.7, §6, §8-W0/W5 leído completo.
Cierres W0-W4 y `ADJUDICACION-R1-06.md` (D5/D6/D7) consultados.

**Diff boundary:** `io.py` (+13), `migracion.py` (matriz closed-world + F2 + F3),
`arranque.py` (+58/-9, integración read-only). Sin `cli.py`/`bucle.py`/
`resolucion_campana.py`, sin retirada de fallbacks (FB-1/FB-2), sin W6/W7. ✔

---

## 1 — F1: CLOSED-WORLD MATRIX

### F1.1 Estructura (código real)

`src/dm_agent/estado/migracion.py:647-668`:

```python
_ADJUDICADORES: dict[FaseMigracion, Callable[[_Adjudicacion], AdjudicacionMigracion]] = {
    FaseMigracion.AUSENTE: _adj_ausente,
    ... 11 entradas, una por fase §5.2 ...
}
assert frozenset(_ADJUDICADORES) == frozenset(FaseMigracion), (
    "matriz de adjudicación W5 incompleta: falta una fase normativa del PLAN §5.2"
)
def fases_adjudicadas() -> frozenset[FaseMigracion]:
    return frozenset(_ADJUDICADORES)
```

Dispatch `migracion.py:720`: `return _ADJUDICADORES[journal.fase](contexto)`. **Indexación
directa, sin `default`, sin catch-all, sin `get()`.** El antiguo `_res(UNDECIDABLE,
"combinación de fase no prevista")` desapareció por completo (grep: 0 coincidencias de
`combinación de fase no prevista`). ✔

### F1.2 Phase set (reconstruido del PLAN §5.2, no de un solo assert)

Set normativo del PLAN §5.2 (literal): `AUSENTE`, `DETECTADO`, `BACKUP_PENDIENTE`,
`BACKUP_VERIFICADO`, `ADOPTANDO`, `ADOPTADO`, `RECONCILIANDO`, `APLICADO`, `PUBLICADO`,
`DONE`, `FALLIDO_UNDECIDABLE`.

- **Set enum** (`FaseMigracion`, `esquemas/migracion.py:34-46`): exactamente los 11. ✔
- **Set dispatch keys** (`_ADJUDICADORES`): exactamente los 11. ✔
- **Set normativo == enum == dispatch.** Verificado leyendo las tres fuentes; no se confió
  en el assert (el assert es una cuarta comprobación, no la única). ✔

`test_schema_fases_exactas` protege igualdad de conjunto del enum contra el literal.

### F1.3 Closed-world property

Toda fase normativa válida tiene handler explícito. Ninguna puede caer en default/UTNDECIDABLE
genérico. `AUSENTE`, que es estado lógico, también tiene adjudicador explícito
(`_adj_ausente` → UNDECIDABLE fail-closed, porque una fase `AUSENTE` persistida es inválida).
✔

### F1.4 Sondas de sensibilidad (copia aislada, `PYTHONPATH` a la copia)

| # | mutación | resultado real |
|---|---|---|
| 1 | retirar `FaseMigracion.RECONCILIANDO` del dispatch, `assert` intacto | **collection ERROR** (`AssertionError: matriz de adjudicación W5 incompleta…`) ✔ esperado |
| 2 | retirar `FaseMigracion.APLICADO` del dispatch, `assert` intacto | **collection ERROR** ✔ esperado |
| 3 | retirar `RECONCILIANDO` **y neutralizar el `assert`** | **3 failed, 68 passed**: `test_f1_fases_normativas_adjudicadas`, `test_matriz_tabla_fase_artefacto[RECONCILIANDO-…]` ×2 (`KeyError`) |
| 4 | retirar `APLICADO` **y neutralizar el `assert`** | **3 failed, 68 passed**: mismo patrón (`test_f1_fases_normativas_adjudicadas` + 2 filas) |

**Conclusión del punto crítico (task §5):** NO toda la protección es "el módulo no importa".
Con el `assert` neutralizado existe cobertura **behavioral/tabla** que se pone ROJA:
`test_f1_fases_normativas_adjudicadas` compara `fases_adjudicadas() == frozenset(FaseMigracion)`
y las filas data-driven de `test_matriz_tabla_fase_artefacto` ejercitan la adjudicación real
de `RECONCILIANDO`/`APLICADO` (KeyError). Estructura **y** comportamiento. ✔

### F1.5 Handler exactness (no membership trivial)

La tabla `test_matriz_tabla_fase_artefacto` (parametrizada) tiene filas con estado físico y
acción **exacta** por fase, incluidas:

- `(RECONCILIANDO, meta válido) → ROLL_FORWARD` y `(RECONCILIANDO, sin meta) → UNDECIDABLE`
- `(APLICADO, meta válido) → ROLL_FORWARD` y `(APLICADO, sin meta) → UNDECIDABLE`
- `(ADOPTANDO, backup+sin meta) → RESUMABLE`, `(ADOPTANDO, backup+meta) → ROLL_FORWARD`
- `(DETECTADO, ∅) → RESUMABLE`, `(BACKUP_PENDIENTE, backup válido) → ROLL_FORWARD`,
  `(BACKUP_VERIFICADO, sin meta) → RESUMABLE`, `(DONE, meta) → ALREADY_COMPLETE`, etc.

No es un assert de pertenencia. Ver complementariamente las filas F3/F2 en §2/§3.

### F1 VERDICT: **CLOSED**

Closed-world estructural (`_ADJUDICADORES` + assert) **y** behavioral (test de set + filas
con acción exacta que se ponen rojas al omitir la fase con el assert neutralizado).

---

## 2 — F2: CW2 PARTIAL BACKUP

### 2.1 PLAN/W0: qué significa CW2 (autoridad)

- **PLAN §8-W0:** «Crash windows: CW2 (backup parcial = **descartable**); reintento».
- **PLAN §5.2:** `DETECTADO ──(crear backup)──▶ BACKUP_PENDIENTE ──(copias + manifest COMPLETE
  + companion)──▶ BACKUP_VERIFICADO`.
- **PLAN §6 (publicación):** copias → `manifest.json` COMPLETE **atómica** → `manifest.sha256`
  → re-verificación → reescritura `verificado=true`.
- **W0 `crear_backup` (`backup.py:295-371`):** si `destino/manifest.json` existe ⇒ falla
  cerrado (no sobreescribe); si `destino` existe **sin** manifest ⇒ `_descartar_backup_parcial`
  y rehace.
- **W0 `clasificar_backup` (`backup.py:404-429`):** sin `manifest.json` pero con `files/` ⇒
  `CREATED` (no committed), no error.

⇒ **En el contrato W0, "publicado" == existe `manifest.json`. La ausencia de manifest
significa normativamente "nunca committed" (residuo CW2), no "publicado y dañado".** Es la
propiedad que la task §15 exige demostrar desde W0 + crash protocol, y se demuestra: la
publicación del manifest es el commit del backup; antes de ella sólo hay `files/`.

### 2.2 Implementación (código real)

`_estado_backup_fisico` (`migracion.py:337-372`):

```python
if ruta_manifest.is_symlink():            -> PHYSICALLY_PRESENT_INVALID
if not ruta_manifest.is_file():           -> PHYSICALLY_ABSENT   # residuo CW2 (descartable)
try: manifest = leer_manifest_backup(ruta)
except ErrorBackup:                       -> PHYSICALLY_PRESENT_INVALID  # publicado, tampered/ajeno
... campaign_id/migracion_id mismatch ... -> PHYSICALLY_PRESENT_INVALID
clasificar_backup -> VERIFIED/RESTORABLE  -> PHYSICALLY_PRESENT_VALID
```

La distinción es por **presencia del manifest publicado**, no por el fallo de verificación.
`_asegurar_backup` (`migracion.py:742-…`) con ABSENT cae en `crear_backup`, que descarta el
residuo no-manifest y recrea.

### 2.3 Product flow real (no sintético como única evidencia)

`scripts/r1_06/escenarios_w5.py::_crash_backup_parcial` envuelve
`backup._publicar_manifest` y llama `ctx.ready()` **antes** de publicar el primer manifest,
sobre `mig.migrar_campaña_legacy` real. `test_hardkill_cw2_backup_parcial_resume_recrea`
ejecuta SIGKILL real (harness R1-05), verifica `journal=BACKUP_PENDIENTE`, `bdir/files/`
presente, `manifest.json` **ausente**, adjudica `RESUMABLE` y reanuda con el flujo productivo
hasta `DONE` con backup committed. **PROVEN con hard-kill real**, no sólo fixture. ✔

### 2.4 Sensibilidades (copia aislada)

| # | mutación | resultado real |
|---|---|---|
| F2-a | `_estado_backup_fisico`: residuo sin manifest → `PHYSICALLY_PRESENT_INVALID` | **3 failed**: `test_f2_residuo_sin_manifest_es_resumable_no_restore`, `test_f2_f3_residuo_parcial_no_es_preimage`, `test_hardkill_cw2_backup_parcial_resume_recrea` ✔ |

### 2.5 Published-invalid (no CW2)

Backup con `manifest.json` publicado pero contenido perdido/tampered ⇒
`PHYSICALLY_PRESENT_INVALID` ⇒ `RESTORE_REQUIRED`. Tests verdes:
`test_f2_backup_publicado_fichero_perdido_sigue_invalid`,
`test_physical_outranks_stale_journal_backup_tampered`,
`test_backup_wrong_campaign_fail_closed`. Sensibilidad F2-a los mantiene. ✔

### 2.6 Manifest-deletion attack (task §13-§15) — veredicto exacto

Escenario §14 reproducido con el producto (copia aislada): backup W0 completo y publicado,
se **elimina sólo `manifest.json`**, dejando `files/` y `manifest.sha256`. Resultado por fase:

| fase del journal / estado | adjudicación real | tratamiento |
|---|---|---|
| `BACKUP_PENDIENTE`, `meta` **ausente** (pre-adopción) | `RESUMABLE` → recrea backup → `DONE` con manifest nuevo | **CW2** (retry seguro: source sin mutar) |
| `DETECTADO`, `meta` **current** (post-adopción) | `UNDECIDABLE`, resume falla, 0 mutación | fail-closed (F3) |
| `BACKUP_VERIFICADO`, `meta` current | `ROLL_FORWARD` → `DONE` (no recrea) | **F4**, no CW2 |
| `BACKUP_VERIFICADO`, `meta` ausente | adj `RESUMABLE` pero resume falla cerrado (`no hay backup VERIFIED`) | fail-closed |

**¿CW2 o published-invalid/undecidable?** Por autoridad W0: **CW2** (no-manifest =
nunca-committed; `clasificar_backup` lo llama CREATED; `crear_backup` lo descarta). No se
decidió por implementación: sale de PLAN §8-W0 y del protocolo de publicación de W0.

**¿Puede tragarse un published-invalid?** NO de forma insegura: la única fase en que se
recrea un backup a partir de un no-manifest es la **pre-adopción con `meta` ausente**, donde
el source está sin mutar y el nuevo backup es un preimage válido. Si hay `meta` current en
fase pre-adopción ⇒ F3 lo corta (UNDECIDABLE, 0 backup post-adopción). En fases post-backup
no se recrea nada (roll-forward = F4). La distinción es suficiente para cerrar F2.

**Residual honesto (no bloqueante):** el companion `manifest.sha256` superviviente se ignora;
bajo el protocolo W0, su presencia con manifest ausente es señal de "hubo publicación". No
es exigido por W0/PLAN (que clasifican por manifest) y no habilita mutación insegura; se
registra como observación, no como Moderate.

### 2.7 No arbitrary directory delete (task §16)

`_descartar_backup_parcial` (`backup.py:279`) hace `rmtree` de un directorio, pero sólo se
invoca desde `crear_backup` sobre `destino = _backups/<campaign_id>/<migracion_id>` cuando
existe y **no** tiene manifest. `migracion_id` es la identidad ligada al journal (uuid o el
del journal validado); no es un directorio arbitrario. No hay borrado de paths fuera del
namespace de backups de la propia migración. **PASS.**

### F2 VERDICT: **CLOSED**

CW2 (residuo sin manifest) inequívocamente distinguido de published-invalid por la marca de
publicación W0 (`manifest.json`), demostrado con hard-kill real y con producto; published-invalid
sigue fail-closed; retry no borra directorios arbitrarios; manifest-deletion no permite
sustituir un preimage necesario.

---

## 3 — F3: PREIMAGE BACKUP REQUIRED

### 3.1 Nueva semántica e implementación

`_adj_backup_en_curso` (`migracion.py:535-…`, usado por `DETECTADO` y `BACKUP_PENDIENTE`):

```python
if ctx.meta is PHYSICALLY_PRESENT_VALID and ctx.backup is not PHYSICALLY_PRESENT_VALID:
    -> UNDECIDABLE   # mixed-schema: no hay backup VERIFIED pre-migración
if ctx.backup is PHYSICALLY_PRESENT_VALID:
    -> ROLL_FORWARD
-> RESUMABLE
```

No usa `mtime`/`creado_en`/orden temporal; la decisión sale de journal + matriz física. ✔
En `BACKUP_VERIFICADO`/`ADOPTANDO` (`_adj_tras_backup`) y `ADOPTADO`/`RECONCILIANDO`/`APLICADO`
(`_adj_adopcion_completa`) el meta current es **coherente** con la interrupción legal
física-antes-de-journal, y no se recrea backup (la ausencia de backup se trata como F4).

### 3.2 Filas exigidas

| # | escenario | resultado real |
|---|---|---|
| §18 | sin journal + `meta` current + sin backup → `UNDECIDABLE`; resume falla; 0 mutación | `test_f3_ausente_current_meta_sin_backup_fail_closed` ✔ |
| §19 | journal `DETECTADO` + `meta` current + sin backup → `UNDECIDABLE`; **0 backup post-adopción**; 0 rewrite `meta` | `test_f3_detectado_current_meta_sin_backup_fail_closed` ✔ |
| §20 | otras fases: `BACKUP_VERIFICADO`/`ADOPTANDO` con meta current y backup ausente → roll-forward (no recrea backup); `ADOPTADO`+ sin meta → UNDECIDABLE | cubierto por la tabla y por §4 (F4) |
| §21 | `crear_backup` 0 llamadas en estado F3 inválido | el test F3-B verifica `not bdir.exists()` (0 backup post-adopción) y la sensibilidad F3 pone rojo si se vuelve RESUMABLE ✔ |
| §22 | handoff legal W2→W3: backup VERIFIED + meta (W2) + journal atrasado → `ROLL_FORWARD`/resume a DONE | `test_f3_legal_w2_w3_interruption_resumable` ✔ (no fail-close de la ruta legítima) |
| §23 | preimage bound: current meta + backup bound → ROLL_FORWARD | `test_f3_current_meta_preimage_backup_roll_forward` ✔ |
| §24 | partial (CW2 residue) ≠ verified preimage: meta current + residuo sin manifest + sin backup → UNDECIDABLE | `test_f2_f3_residuo_parcial_no_es_preimage` ✔ |

### 3.3 Sensibilidad (copia aislada)

| # | mutación | resultado real |
|---|---|---|
| F3-a | rama mixed `UNDECIDABLE` → `RESUMABLE` | **2 failed**: `test_f3_detectado_current_meta_sin_backup_fail_closed`, `test_f2_f3_residuo_parcial_no_es_preimage` ✔ |
| F3-b | reproducir AUSENTE/DETECTADO + meta current sin preimage → RESUMABLE | cubierto por F3-a (misma rama) y por los dos tests; el caso AUSENTE usa `_adjudicar_sin_journal`, no esta rama — ver nota |

**Nota adversarial (honesta):** el caso AUSENTE (`test_f3_ausente_current_meta_sin_backup_fail_closed`)
pasa por `_adjudicar_sin_journal` (`diagnostico.interrupted or mixed_schema` → UNDECIDABLE),
no por la rama F3 de `_adj_backup_en_curso`; por eso F3-a sólo pone ROJO el caso DETECTADO
(y el combinado). El caso AUSENTE tiene su propia protección (diagnóstico W1) y su propio
test; no queda sin cobertura. No es un gap.

### 3.4 No post-adoption backup (load-bearing)

En `_adj_backup_en_curso` con meta current, la rama F3 corta **antes** de cualquier
`crear_backup`, y `reanudar_migracion` no llega a `_avanzar_hasta_done` (outcome UNDECIDABLE
⇒ `ErrorMigracionNoResumible`). Verificado por el test F3-B: `bdir` no existe y `meta.json`
byte-idéntico tras el intento. ✔

### F3 VERDICT: **CLOSED**

Ningún estado pre-adopción con evidencia durable de adopción (`meta` current) continúa sin
preimage verificado. El handoff legal W2→W3 se preserva. El residuo parcial no equivale a
preimage. Las fases post-backup con meta current y backup ausente no recrean backup (su
residual es F4).

---

## 4 — F4: RE-EVALUACIÓN OBLIGATORIA

### 4.1 Reproducción exacta (copia aislada, producto real)

Escenario inicial: campaña L3 migrada a `DONE` (meta current), se **elimina el directorio de
backup**, se rebobina el journal a `BACKUP_VERIFICADO` con `backup_verificado=True`.

```
starting phase:        BACKUP_VERIFICADO
physical artifacts:    meta.json current (válido); estado_partida.json ausente (L3)
backup state:          directorio ausente (borrado)
journal before:        fase=BACKUP_VERIFICADO, backup_verificado=True, backup_dir='_backups/c/C/<mid>'
action:                reanudar_migracion(...)
journal after:         fase=DONE, backup_verificado=True, backup_dir='_backups/…/<mid>' (inexistente)
startup/admin outcome: adjudicar_final=ALREADY_COMPLETE; admitir_unidad=DELEGADO_R1_06;
                       reconciliar_arranque=MIGRATION_REQUIRED; gameplay(READY)=False
```

Variante con **sólo** `manifest.json` borrado (dejando `files/`): misma ruta → `ROLL_FORWARD`
→ `DONE`; `backup_dir` existe pero sin manifest; `files/` permanece.

### 4.2 `backup_verificado`: ¿histórico o invariante actual?

PLAN §5.2 exige que el manifest se **re-verifique en cada retry** contra los bytes copiados y
su companion (no se confía en el flag). El campo es un booleano de journal; el invariante
vigente es la **re-verificación física en cada retry**. W5 cumple ese invariante en
`_asegurar_backup`, pero **la ruta de roll-forward `_adj_tras_backup`/`_asegurar_meta` NO
re-verifica el backup** cuando `meta` ya es válido → F4 es una violación puntual de ese
invariante.

### 4.3 DONE e invariante D5

- **D5 (ADJUDICACION-R1-06.md:50-53):** backup pre-migración verificable; **sin borrado
  automático**; se conserva al menos el backup original pre-migración.
- `DONE` es una afirmación de migración completada; combinar `DONE` + `backup_verificado=True`
  + backup ausente contradice el espíritu de retención de D5.
- PERO: **W5/W0 nunca borran el backup** (grep: 0 `rmtree`/`unlink`/`remove` de backups en
  `migracion.py`; `backup.py` sólo descarta el residuo no-committed). La pérdida es un acto
  externo; W5 **no la causa**, sólo deja de señalarla.

### 4.4 ¿Roll-forward muta o sólo registra? (§31)

Para L3 (única clase que el entry point muta): roll-forward sólo escribe el journal
(`ADOPTADO`→`RECONCILIANDO`→`APLICADO`→`PUBLICADO`→`DONE`); `_resolver_m` devuelve ABSENT
para L3 ⇒ **no publica M**. Para L4/L5, una transform M exigiría `leer_manifest_backup` y
fallaría cerrado sin manifest (`ErrorMigracionNoResumible`). Luego F4 es **bookkeeping (A)**,
no mutación nueva. No hay mutación de gameplay.

### 4.5 ¿Puede F4 perder recovery / habilitar gameplay? (§32-33)

- **No causa la pérdida** de la copia: la copia ya había desaparecido por acción externa.
- **No habilita gameplay**: tras F4, `admitir_unidad=DELEGADO_R1_06`,
  `reconciliar_arranque=MIGRATION_REQUIRED`, `READY=False` (probado). El journal DONE no
  desbloquea nada porque el startup inspecciona el disco y el M sigue ausente (L3 PLAN RISK).
- **Boolean stale no consumido**: grep en `src/` (excluyendo esquema) → `backup_verificado`
  sólo se **escribe** (`migracion.py:790,816,1130`), **nunca se lee** para decidir; toda
  decisión usa inspección física (`_estado_backup_fisico`, `clasificar_backup`,
  `verificar_backup`).
- **No permite marcar complete saltándose una mutación**: la mutación ya estaba hecha antes
  del crash; el roll-forward refleja artefactos físicos ya committed.

### 4.6 Finding residual y corrección mínima (tracked)

F4 es real y persiste: `_adj_tras_backup` (`migracion.py:574-…)` y
`_adj_adopcion_completa` (`:600-…)` no exigen `backup is VALID` cuando `meta` es válido.
Corrección mínima propuesta (NO aplicada): exigir `backup is PHYSICALLY_PRESENT_VALID` en las
filas post-backup antes de `ROLL_FORWARD`, o degradar a `UNDECIDABLE`/`RESTORE_REQUIRED`.
Inconsistencia adicional LOW: `BACKUP_VERIFICADO` + `meta` ausente + backup ausente adjudica
`RESUMABLE` pero `reanudar` falla cerrado (`no hay backup VERIFIED`); la acción no coincide
con el veredicto, pero falla en el lado seguro.

### F4 DECISION: **LOW**

Justificación: no rompe el invariante de integridad física (meta current sigue siendo el
estado correcto); no habilita mutación ni gameplay; el boolean stale no es autoridad de
ninguna decisión actual; requiere borrado/tampering externo del backup; W5 no causa la
pérdida. Se registra como **TRACKED**, con la corrección mínima indicada. **No escala a
MODERATE en el código actual.**

---

## 5 — REGRESSION SPOT CHECK

| # | propiedad | evidencia | veredicto |
|---|---|---|---|
| 37 | PHYSICAL > JOURNAL | `test_physical_outranks_stale_journal_backup_tampered` (RESTORE_REQUIRED) | PASS |
| 38 | PHYSICAL AHEAD → ROLL_FORWARD sin replay | `test_physical_ahead_roll_forward_no_replay` (0 llamadas a `adoptar_campaña_legacy`) | PASS |
| 39 | JOURNAL AHEAD → UNDECIDABLE | `test_journal_ahead_of_physical_undecidable` (0 mutación) | PASS |
| 40 | PENDING U → R1-05 first | `test_pending_u_precede_a_resume`, `test_u_aparece_tras_journal_avanzado`, `test_skip_u_no_migra` | PASS |
| 41 | W2 single meta writer | guard AST; `adoptar_campaña_legacy` delega en `escribir_meta_por_texto` | PASS |
| 42 | W3 15/15, W3-I1=A | W3 focal **44 passed**; `migracion_transforms.py` no modificado | PASS |
| 43 | W4-A1=A, MIGRATION_REQUIRED blocking | W4 focal **21 passed**; startup read-only (F4 probe: MIGRATION_REQUIRED, READY=False) | PASS |
| 44 | Pristine L3 NOT interrupted | `test_l3_pristine_no_es_migracion_interrumpida` | PASS |
| 45 | EVENTOS byte-idénticos | `test_migracion_fresca_eventos_byte_identico`; sin writers de eventos en el diff | PASS |
| 46 | R1-05 FROZEN | diff sin `TurnoPendiente`/proofs/`ConfirmedEventAnchor`; conformance **128** + crash **56** verdes | PASS |
| 47 | W6/W7 ABSENT | `campaña_activa`/`Sesion.ultima` presentes; sin retirada de fallbacks; sin fichero W7 nuevo | PASS |

---

## 6 — REAL STORAGE (read-only)

```
ficheros:        49
journals:        0
selectors:       0
campañas:        4  (campana_bench_a, campana_demo, campana_qa_turno, campana_tyr)
git status storage/: vacío
fingerprint:     49 ficheros, 0 journal creado (las 4 campañas L3 ⇒ MIGRATION_REQUIRED, no gameplay)
```

UNTOUCHED. ✔

---

## 7 — TEST QUALITY

- `tests/test_migracion_interrumpida_r1_06.py`: **71 tests** recolectados.
- **Sin `skip`/`xfail`/`except Exception`/`except BaseException`.** El único
  `pragma: no cover` está en el guard AST (handler de `SyntaxError`), no en producto
  (`grep pragma: no cover migracion.py` → 0). ✔
- Los tests de F1 no pasan "porque el import aborta": con el `assert` neutralizado,
  `test_f1_fases_normativas_adjudicadas` y 2 filas de la matriz se ponen ROJAS (§1.4). ✔
- Sensibilidades F1/F2/F3 load-bearing reproducidas por este reviewer (no aceptadas por
  reporte): todas ROJAS como se especifica.
- Cobertura con flujo productivo real: migración fresca, CLI admin, y 3 crash points
  hard-kill (2 preexistentes + `cw2_backup_parcial`). No es synthetic-only.

---

## 8 — GATES (medidos en este HEAD)

| gate | resultado |
|---|---|
| W0 `test_backup_r1_06.py` | **23 passed** |
| W1 `test_migracion_deteccion_r1_06.py` | **38 passed** |
| W2 `test_migracion_r1_06.py` | **39 passed** |
| W3 `test_migracion_transforms_r1_06.py` | **44 passed** |
| W4 `test_arranque_reconciliacion_r1_06.py` | **21 passed** |
| W5 `test_migracion_interrumpida_r1_06.py` | **71 passed** |
| `test_arranque_precedencia.py` | **15 passed** |
| startup/binding + crash (`arranque_crash` 12 + `arranque_producto_e2e` 11 + `commit_crash` 11 + `e2e_crash_matrix` 22) | **56 passed** |
| guards (`auditoria_rutas_mutacion` + `auditoria_guards_r1_05`) | **95 passed** |
| R1-05 conformance | **128 passed** |
| W5 hard-kill | incluido en W5 focal (3 crash points, SIGKILL real) — PASS |
| `ruff check src tests scripts` | **All checks passed** |
| `ruff format --check src tests scripts` | **315 files already formatted** |
| `mypy src/dm_agent` | **Success (97 files)** |
| `check_perfil` / `check_linea_base` | **✓ / ✓** |
| full `pytest -q` | **3586 passed** |
| staged | **0** |

**Nota de evidencia:** `VERIFICACION-W5.md` declaraba `ruff format --check` con 316 ficheros;
el conteo real es **315**. La `CORRECCION-W5-F1-F2-F3.md` ya usa 315. Es un desfase de conteo
de ficheros, no de bytes; no afecta al veredicto.

---

## 9 — CLOSURE TABLE

```
F1:                              CLOSED
PHASE SET:                       EXACT (PLAN §5.2 == enum == dispatch keys)
DISPATCH:                        CLOSED-WORLD (dict indexado; sin default/catch-all)
REMOVE RECONCILIANDO:            RED (collection ERROR con assert; 3 failed con assert neutralizado)
REMOVE APLICADO:                 RED (idem)
ASSERT NEUTRALIZED:              BEHAVIORAL TEST RED (test_f1 + filas matriz)
F2:                              CLOSED
CW2:                             RETRYABLE (residuo sin manifest ⇒ PHYSICALLY_ABSENT)
CW2 PRODUCT FLOW:                PROVEN (hard-kill real cw2_backup_parcial)
PUBLISHED INVALID:               FAIL-CLOSED (RESTORE_REQUIRED)
MANIFEST DELETION:               pre-adopción meta ausente = CW2 (retry seguro);
                                 pre-adopción meta current = F3 UNDECIDABLE;
                                 post-backup = F4 roll-forward (no recrea)
CW2 VS PUBLISHED INVALID:        DISTINGUISHABLE (marca de publicación W0: manifest.json)
F3:                              CLOSED
AUSENTE + META CURRENT NO PREIMAGE:   FAIL-CLOSED (UNDECIDABLE)
DETECTADO + META CURRENT NO PREIMAGE: FAIL-CLOSED (UNDECIDABLE)
OTHER EQUIVALENT PHASES:         SAFE (post-backup = F4 LOW; no recrea backup)
POST-ADOPTION BACKUP:            0 (verificado)
LEGAL W2→W3:                     PRESERVED (ROLL_FORWARD)
PARTIAL BACKUP AS PREIMAGE:      REJECTED (UNDECIDABLE)
F4:                              LOW (re-evaluado; TRACKED; no escala)
F4 DONE:                         DONE + backup_verificado=True puede coexistir con backup ausente
F4 BACKUP:                       requiere borrado externo; W5 no lo causa; no es autoridad de decisión
PHYSICAL > JOURNAL:              PASS
PHYSICAL AHEAD:                  PASS (ROLL_FORWARD, 0 replay)
PENDING U:                       PASS (R1-05 first)
PRISTINE L3:                     PASS
W3-I1:                           A
W4-A1:                           A
REAL STORAGE:                    UNTOUCHED (49 files, 0 journals)
W6-W7:                           ABSENT
W0:                              23
W1:                              38
W2:                              39
W3:                              44
W4:                              21
W5:                              71
FULL:                            3586
QUALITY:                         GREEN
STAGED:                          0
```

---

## 10 — VEREDICTO

```
R1-06 W5
SOL CLOSURE REVIEW
APROBADA

0 Critical
0 Moderate
1 Low (F4, re-evaluado y confirmado LOW, TRACKED)

F1: CLOSED
MATRIX: CLOSED-WORLD
STRUCTURAL + BEHAVIORAL

F2: CLOSED
CW2: RETRYABLE
CW2 PRODUCT FLOW: PROVEN
PUBLISHED INVALID: FAIL-CLOSED
MANIFEST-DELETION: CW2 en pre-adopción (retry seguro) / F4 en post-backup; no traga
                   published-invalid de forma insegura

F3: CLOSED
NO PREIMAGE: FAIL-CLOSED
LEGAL W2→W3: PRESERVED
POST-ADOPTION BACKUP: BLOCKED

F4: LOW
Requires external backup deletion; roll-forward bookkeeping; no unsafe mutation;
no gameplay; stale boolean never read; minimal correction tracked.

PHYSICAL > JOURNAL: PROVEN
PHYSICAL AHEAD: ROLL_FORWARD
NO REPLAY
PENDING U: R1-05 FIRST
W3-I1: A PRESERVED
W4-A1: A PRESERVED
PRISTINE L3: NOT INTERRUPTED
PLAN RISK L3: TRACKED
REAL STORAGE: UNTOUCHED

W0: 23
W1: 38
W2: 39
W3: 44
W4: 21
W5: 71
FULL: 3586

QUALITY: GREEN
R1-05: FROZEN
W6-W7: NOT IMPLEMENTED

READY TO COMMIT W5.

NO product edits.
```

**No se modificó producto, tests ni evidencia histórica. No staging. No commit.**
Repo restaurado/verificado: `git status` idéntico al inicio; copia de sondas aislada en
`/tmp/w5closure` (fuera del repo).
