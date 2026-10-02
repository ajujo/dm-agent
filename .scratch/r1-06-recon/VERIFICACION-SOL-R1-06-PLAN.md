# VERIFICACIÓN ADVERSARIAL — PLAN R1-06 (revisión final pre-implementación)

> Reviewer final del PLAN R1-06. **READ-ONLY** sobre producto/tests/plan/autoridades.
> Base: `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823` (`main`). R1-05 FROZEN.
> Creado por esta review: **este único fichero**. Cero correcciones, cero implementación.

---

## 1 — Preflight

| comprobación | resultado |
|---|---|
| `git rev-parse HEAD` | `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823` ✅ |
| `git branch --show-current` | `main` ✅ |
| `git diff --cached --stat` | vacío (0 staged) ✅ |
| tracked producto/tests/docs limpio | sí; draft/recon untracked según estado actual ✅ |

Storage real verificado (read-only): `storage/campañas/` = `campana_bench_a`, `campana_demo`,
`campana_qa_turno`, `campana_tyr`; `find -name "estado_partida*.json"` = **0**;
`find -name "meta.json"` = **0**; `storage/seleccion_campana.json` **ausente**.
Suite declarada 3350 collected.

---

## 2 — Veredicto

# 🔴 R1-06 PLAN REVIEW — RECHAZADA (NO APROBADA)

**1 Critical · 7 Moderate.** No se aprueba el inicio de W0.

El caso dominante (L3) está correctamente identificado, la frontera R1-05 está mayormente respetada
en prosa y las waves están razonablemente ordenadas. Pero el PLAN no puede ejecutarse como está:
la ruta de escritura del registro de campaña L3 contradice la inmutabilidad de `eventos.jsonl` y
la prohibición de fabricar historia, y el entrypoint productivo de migración no existe en la
arquitectura real. Además el destino de "bootstrap clase B" y el contrato de backup/restauración
quedan sin semántica verificable.

---

## 3 — Findings

### C-1 — La ruta de escritura de `meta.json` para L3 fabrica un evento en `eventos.jsonl` (o rompe G-L)

- **severity:** CRITICAL
- **authority:**
  - `AGENTS.md §17`: `eventos.jsonl` es **append-only, inmutable**.
  - `ADJUDICACION-R1-06.md §1 D7` y `§4` (journal administrativo **separado** de proofs gameplay).
  - `doc/specs/2026-09-22-r1-05-kernel-normativo.md:4308-4433` §16.5 / `spec:2626-2628` R1-05-144:
    no fabricar historia; `null`/UNKNOWN ≠ inventar.
  - `docs/BACKLOG.md:192` (registrar las 4 campañas exige backup) y `PLAN_FASES.md:191-193` (DoD).
  - Guarda `test_auditoria_rutas_mutacion.py` (G-L: `PERMITIDOS_GL = {"estado/gestor.py",
    "estado/transicion.py"}`).
- **plan section:** §7 **W2** ("construir `Campaña` … → publicar `meta.json`"; owner modules
  "`estado/gestor.py` (escritor `meta.json` existente)"), y §6/§5.2 (journal administrativo).
- **evidence (ejecutada):**
  - `src/dm_agent/estado/transicion.py:606` `guardar_campaña` es el **único escalón productivo** de
    registro; `_preparar` exige **≥1 `Evento`** (`transicion.py:1214-1217`, "toda mutación de estado
    exige al menos un evento (I-2)") y `_commit` apenda esos eventos en el `eventos.jsonl` de la
    campaña.
  - `src/dm_agent/estado/gestor.py:305` `escribir_meta_por_texto` existe, pero su propio docstring lo
    declara "escalón sin eventos … lo que usa el conmutador … **o un test** para montar escenario", y
    `tests/test_auditoria_rutas_mutacion.py:146-160` fija `AUTORIZADOS_A_ESCRIBIR = {"estado/gestor.py",
    "estado/transicion.py"}`. Un `estado/migracion.py` nuevo que lo llame queda marcado por G-L.
  - `tests/test_auditoria_rutas_mutacion.py:1323-1333` aserta `meta.json -> {escribir_meta_por_texto}`
    con **exactamente un** escritor.
- **failure scenario:** W2 registra `campana_demo` (que YA tiene `eventos.jsonl`). Si usa
  `guardar_campaña`, se apenda un `campaña_creada` con timestamp de migración a un log histórico
  inmutable, afirmando un hecho de juego que nunca ocurrió. Si usa `escribir_meta_por_texto` desde
  `migracion.py`, rompe G-L. El PLAN no elige ni declara ninguno.
- **expected:** una ruta de registro **history-preserving**, administrativa (journal D7), con writer
  autorizado/allowlistado explícitamente y sin append de eventos de dominio; o, si la autoridad lo
  permitiese, un evento administrativo declarado como tal (no `campaña_creada`). Debe estar escrito en
  W2 con invariante + test de que `eventos.jsonl` no cambia.
- **actual plan gap:** W2 no nombra el writer concreto ni afronta que el único writer productivo exige
  evento; nombra `gestor.py` como si fuera una vía limpia.
- **impact:** historia fabricada en log inmutable (RC-3) **y/o** violación de guarda G-L; pérdida de
  la frontera D7 (administrativo ≠ gameplay).
- **minimal correction:** especificar en W2 el mecanismo exacto (writer administrativo sin evento,
  con su allowlist G-L y su test de "E sin cambios"), o declarar y justificar el evento administrativo
  admitido por autoridad. No dejar la elección a implementación.

---

### M-1 — Entrypoint productivo de migración inexistente/incompatible con `validar_registrada`

- **severity:** MODERATE
- **authority:** encargo §44; `PLAN_FASES.md:191-193` DoD; `docs/BACKLOG.md:221`;
  `spec R1-05:286-302` §4.2; `AGENTS.md §4`.
- **plan section:** §7 W2 (registro), §7 W4 (startup integration: "en `admitir_unidad`, clase B ⇒ …
  ejecutar migración").
- **evidence (ejecutada):**
  - `src/dm_agent/cli.py:30-44` sólo ofrece `--nueva`, `--continuar`, `--campaña`; **no hay** comando
    de migración.
  - `src/dm_agent/estado/resolucion_campana.py` `resolver_campaña` pasos 1/2 llaman
    `validar_registrada`, que **rechaza** una campaña legacy con `ErrorResolucionCampaña` ("se requiere
    migración (R1-06)"). Por tanto `--campaña campana_tyr` **falla antes** de `_arranque_normativo`.
  - `src/dm_agent/nucleo/bucle.py:305-321`: `resolver_campaña` corre en `__init__`, **antes** de
    `_arranque_normativo` (`bucle.py:390`). Sólo la vía `campaña_activa` legacy (hoy `campana_demo`)
    alcanza `EstadoAdmision.DELEGADO_R1_06` (`bucle.py:554`).
- **failure scenario:** el operador quiere migrar `campana_bench_a` / `campana_qa_turno` /
  `campana_tyr`: no hay flag/comando y `--campaña` es rechazado por no estar registrada. Sólo
  `campana_demo` es alcanzable (y sólo vía el fallback legacy que W6 retira). El DoD "las campañas
  previas migran sin pérdida" (plural) no se cumple; W7 declararía verdes sobre fixtures, no sobre el
  entrypoint real.
- **expected:** el PLAN define quién llama a la migración productiva (comando/CLI, tool o bulk sobre
  storage), preconditions, y result/error contract; y reconcilia ese entrypoint con la puerta
  `validar_registrada` (p. ej. permitir selección legacy para migrar, o migrar antes de registrar).
- **actual plan gap:** no hay entrypoint ni preconditions; W4 asume start-up que la capa de resolución
  bloquea.
- **impact:** migración productiva inalcanzable para 3 de 4 campañas; scope creep silencioso a R1-04.
- **minimal correction:** declarar el entrypoint (p. ej. subcomando/tool `migracion.ejecutar` o
  `--migrar`) y su interacción con `resolver_campaña`, más el contrato de resultado.

---

### M-2 — "Bootstrap clase B" sin semántica: no puede construir `M` sin fabricar historia

- **severity:** MODERATE
- **authority:** `spec R1-05:2626-2628` R1-05-144 (clase B: **no** fabrica fronteras, **no** construye
  `M`, cero escrituras, inventario medido); `kernel:3764-3766`;
  `spec R1-05:4308-4433` §16.5; encargo §17/§21.
- **plan section:** §1, §4.3, §7 W3, §7 W4 ("bootstrap B para historia demostrable").
- **evidence (ejecutada):** `src/dm_agent/nucleo/arranque.py` `admitir_unidad` devuelve
  `DELEGADO_R1_06` para clase B y `arrancar` lo convierte en no-op (`arranque.py:554-556`). El PLAN no
  define qué artefacto produce "bootstrap B", ni qué es "historia demostrable", ni qué campos de `M`
  son derivables. El recon (`LEGACY-MATRIX §4`) dice que L3 con historia parcial es "la decisión de
  producto central" y que ningún predicado la resuelve; el PLAN no la resuelve.
- **failure scenario:** en `arranque` se decide "si procede, bootstrap B" y se construye un `M` a
  partir de `E`/`S`/`N` sin fronteras probadas ⇒ `null` inventados o fronteras `0` fabricadas = RC-3;
  o bien "bootstrap B" no produce nada y la campaña legacy no arranca y queda desatendida.
- **expected:** definición exacta de "historia demostrable", del artefacto (si alguno) que produce
  bootstrap B, y de la rama fail-closed. Si no hay `M` derivable, declarar el arranque degradado o el
  fail-closed, sin prometer un bootstrap que la autoridad prohíbe.
- **actual plan gap:** "bootstrap B" se usa como caja negra sin contrato; no hay lista de datos
  DIRECTLY PRESENT / DERIVABLE / PROVEN / UNKNOWN pese a que el encargo §21 lo exige.
- **impact:** riesgo de fabricar `M`/fronteras (RC-3) o de no cerrar el caso central L3.
- **minimal correction:** escribir el contrato de bootstrap B y la tabla de derivabilidad; fail-closed
  donde no haya prueba.

---

### M-3 — Publicación del selector current sin semántica ni aislamiento cross-campaña

- **severity:** MODERATE
- **authority:** encargo §16/§42; D3; `spec R1-05:286-302` §4.2; R1-04 (`seleccion.py` dueño único).
- **plan section:** §7 W2 ("publicar selector current"), §5.2, §7 W6.
- **evidence (ejecutada):** `src/dm_agent/estado/seleccion.py` `ruta_seleccion` fija
  `storage/seleccion_campana.json`: un artefacto **global único** de proyecto. El PLAN no define:
  qué pasa si ya existe un selector válido que apunta a **otra** campaña mientras se migra A; qué pasa
  si el selector existe corrupto/contradictorio; si la publicación es "sólo si no existe", "si es la
  propia" o siempre.
- **failure scenario:** migrar A y B publica el selector de B, o pisa la selección vigente de C;
  `resolver_campaña` (paso 2) usa el selector sin fallback (`seleccion.py`, `resolucion_campana.py`) y
  una publicación cruzada cambia la campaña activa de todos => RC-2 / RM-4.
- **expected:** regla de publicación inequívoca por estado (inexistente / current válido / legacy /
  corrupto / contradictorio) y garantía de no corromper otra campaña; test explícito.
- **actual plan gap:** "publicar selector" sin condiciones ni casuística.
- **impact:** selección de campaña incorrecta y corrupción cross-campaña.
- **minimal correction:** definir la condición de publicación y el tratamiento de selector
  corrupto/contradictorio; test de aislamiento.

---

### M-4 — Contrato de backup incompleto: RESTORABLE sin raíz/overwrite/verificación, y sin taxonomía de fallos

- **severity:** MODERATE
- **authority:** encargo §6/§8/§9/§53; `AGENTS.md §16`; `kernel NK14.1:4619-4675`; `spec §19.7:4767-4773`.
- **plan section:** §6, §5.3, §7 W0.
- **evidence:** §6 define `ManifestBackup` con `files[] {path_rel,size,sha256}` y afirma
  "restaurable: existe una operación de restauración probada (test) … `restaurar(manifest, destino)`
  reproduce bytes", pero **no** define:
  - a qué `root` restaura y con qué regla anti-overwrite (¿bajo `storage/_backups/`? ¿sobre la raíz
    de campaña? ¿sólo si no existe?);
  - cómo se verifica la restauración (re-hash? comparación completa?);
  - si restore es automático o herramienta/política;
  - fallo de ENOSPC, copia intermedia, manifest incompleto, hash mismatch, restore-verify fail;
  - `manifest_sha256` es autocontradictorio (huella del manifest que contiene la huella).
- **failure scenario:** "backup verificado" pero no restaurable de forma determinista; ante ENOSPC el
  plan no dice si el source queda intacto ni cómo reiniciar; restore escribe fuera del root.
- **expected:** significado verificable de CREATED/COMPLETE/VERIFIED/RESTORABLE con root, overwrite,
  verificación y política de restore; taxonomía de fallo con "0 mutación legacy si el backup no
  alcanza el estado requerido".
- **actual plan gap:** sólo la palabra RESTORABLE y un test genérico.
- **impact:** RC-1/RC-4: backup inútil o restauración insegura.
- **minimal correction:** formalizar el contrato de restore y los fallos; resolver la
  auto-referencia de `manifest_sha256` (p. ej. hash de contenido sin el campo, o fichero aparte).

---

### M-5 — `M` v1→v2: el path productivo no hereda durabilidad (`fsync`) ni unifica backup con W0

- **severity:** MODERATE
- **authority:** encargo §18; `spec R1-05:4265-4288` §16.4 y §18.3 (`fsync` obligatorio para `M`);
  `AGENTS.md §10/§16`; `kernel NK14.1:4619-4675`.
- **plan section:** §7 W3 ("consume `001` … sin reescribir"; "backup al inicio").
- **evidence (ejecutada):** `scripts/migraciones/001_estado_partida_v1_a_v2.py::migrar_archivo` hace
  `temporal.write_text(...)` + `temporal.replace(ruta)` **sin** `flush`/`fsync` de fichero ni
  `fsync_dir`. Además su backup es `raiz_backups/<timestamp>/<nombre>` (single-file), distinto del
  layout `ManifestBackup` de W0
  (`storage/_backups/<c>/<migracion_id>/{manifest.json, files/…}`), y del `migracion_id` del journal.
  El PLAN no dice cómo se componen W0 (backup de campaña) y el backup interno del `001`.
- **failure scenario:** migrado el `M` v1, un corte tras `replace` puede dejar una versión no durable
  (pérdida de alimentación, modelo S1/§18.3 exige `fsync` para `M`); o se generan dos backups con
  contratos distintos y el restore de W0 no cubre el `M` migrado.
- **expected:** precisar que el path productivo publica `M` con `_escribir_json_atomico`/`fsync_dir`
  (sin reescribir la función pura de payload), y unificar/referenciar el backup del `001` con el
  `ManifestBackup` de W0.
- **actual plan gap:** "consume sin reescribir" se interpreta literalmente y deja fuera la garantía de
  durabilidad.
- **impact:** pérdida del `M` migrado; backup duplicado o no restaurable.
- **minimal correction:** declarar el envoltorio de durabilidad y la relación de backups.

---

### M-6 — Publicación parcial y mixed-schema (L9): detección no definida; "imposible artefacto a artefacto" no se sostiene

- **severity:** MODERATE
- **authority:** encargo §28/§29; `spec R1-05:286-302` §4.2; `AGENTS.md §10`.
- **plan section:** §5.1-§5.2, §7 W3/W5.
- **evidence:** el PLAN afirma "¿`current` parcialmente publicado? Imposible por publicación atómica
  artefacto a artefacto". Pero la migración publica **varios** artefactos (`meta.json`, selector, `M`)
  sin una transacción conjunta: un corte entre ellos deja un estado mixto. El recon
  (`LEGACY-MATRIX §2`) declara L9 "**no definido hoy**" y W5 no define el detector ni el criterio
  reanudable vs corrupción histórica.
- **failure scenario:** tras crash queda `meta.json` current pero `M` v1 (o selector viejo); el
  arranque lo clasifica como L1/ADMITIDO o reaplica transforms y duplica datos.
- **expected:** detección determinista de mixed-schema y criterio explícito
  reanudable vs indeterminate-fail-closed (encargo §29).
- **actual plan gap:** afirmación de imposibilidad no respaldada + L9 sin algoritmo.
- **impact:** RM-1 (doble migración / árbol mixto) no mitigado de verdad.
- **minimal correction:** definir el detector de estado parcial y la decisión resume/fail-closed.

---

### M-7 — El PLAN no está cerrado: §12 mantiene OQ1/OQ2 ya resueltas; W0 propone split

- **severity:** MODERATE
- **authority:** encargo, "OPEN QUESTIONS RESUELTAS OQ1/OQ2"; `ADJUDICACION-R1-06.md §9`.
- **plan section:** §12 ("Open questions": 1 ticket vs sub-IDs; W0 partida 8→9) y §7 W0
  ("si no cabe bisectable: W0a…W0b").
- **evidence:** OQ1 y OQ2 están cerradas por el encargo (R1-06 ticket único; Wave count = 8; W0 unificada
  salvo demostración empírica durante implementación). El PLAN las sigue presentando como abiertas.
- **failure scenario:** el gate de "plan congelado" no puede pasar con preguntas abiertas en el propio
  documento; el conteo de waves queda ambiguo.
- **expected:** §12 vacío/limitado a cuestiones no resueltas por autoridad; W0 unificada.
- **actual plan gap:** texto no actualizado a las decisiones OQ1/OQ2.
- **impact:** criterio de aprobación "0 unresolved human blockers" incumplido documentalmente.
- **minimal correction:** eliminar/cerrar OQ1/OQ2 en §12 y alinear el conteo a 8.

---

## 4 — Observaciones (no bloquean por sí solas)

- **OBS-1.** `admitir_unidad` es un predicado **read-only** (`arranque.py` docstring: "No escribe
  nada"). El PLAN W4 dice "en `admitir_unidad`, clase B ⇒ … ejecutar migración"; si se lee literal,
  introduce escritura dentro del predicado de admisión. Conviene situar la migración en
  `arrancar`/`bucle` (orquestación), no en `admitir_unidad`.
- **OBS-2.** Concurrencia (encargo §54): el PLAN sólo declara "No entra: concurrencia multi-proceso";
  no fija el supuesto S1 ni un fail-closed de arranque doble de migración. LOW.
- **OBS-3.** ENOSPC/§55: no aparece explícitamente; se solapa con M-4.
- **OBS-4.** Aislamiento real/§43: el PLAN usa fixtures temporales en W0/W7, pero no declara
  explícitamente que ninguna wave test escriba las 4 campañas reales. LOW.
- **OBS-5.** Tamaño de W3 (transforms + reconciliación + meta corrupto + sesión sin cabecera) y W5
  (journal + reanudación) es grande; no hay evidencia de imposibilidad de cierre bisectable, así que no
  se exige split (coherente con encargo §47). OBSERVATION.
- **OBS-6.** `JournalMigracion`: el PLAN exige idempotencia de transforms y reaplicación en CW5; eso
  resuelve el riesgo INTENT/APPLIED **por idempotencia**, no por prueba de estado físico. Es aceptable
  sólo si todos los transforms son demostrablemente idempotentes; conviene un test por transform.
- **OBS-7.** `Campaña.nombre` y `Campaña.creado_en` (default `now`) no tienen regla de derivación en
  W2. `creado_en` sellado en la migración no es historia de juego, pero debe declararse como metadato
  administrativo para no confundirlo con un dato histórico.

---

## 5 — Cobertura de los puntos del encargo (resumen)

| # | punto | resultado |
|---|---|---|
| 3 | dominante L3 | **CORRECT** (4 campañas, 0 M, 0 meta, 0 selector) |
| 4 | 10/10 clases | owned, pero **L9 GAP** (sin detección/definición) |
| 5 | unknown fail-closed | plan lo declara (PASS de intención) |
| 6 | backup contract | **GAP** (M-4) |
| 7 | backup before mutation | **GAP** de enforcement explícito |
| 8 | backup failure | **GAP** (M-4) |
| 9 | restorable | **GAP** (M-4) |
| 10 | W0 bisectable | BISECTABLE (no hay evidencia de lo contrario) |
| 11 | W1 pure | PURE |
| 13/14 | campaign identity / wrong campaign | **GAP** (M-1, M-3) |
| 15 | W2 registration | **CRITICAL** (C-1) |
| 16 | selector publication | **GAP** (M-3) |
| 17 | missing M | **GAP** (M-2) |
| 18 | M v1→v2 | **GAP** (M-5) |
| 20/21 | session sin cabecera / reconciliación | **GAP** (M-2); sin tabla de derivabilidad |
| 23 | U pending order | SAFE (sin deadlock: U se evalúa antes que clase B) |
| 24/25 | admin journal | diseño separado; **no garantizado** por C-1 |
| 26 | crash windows | CW1-CW8 listadas; **GAP** en publicación multi-artefacto (M-6) |
| 27 | double migration | mitigado por journal + idempotencia (OBS-6) |
| 28/29 | partial publication / mixed schema | **GAP** (M-6) |
| 30 | second restart | idempotente declarado |
| 31 | startup order | orden declarado; entrypoint roto (M-1) |
| 33 | 9/9 fallbacks | 9/9 en ADJUDICACION §6 |
| 38 | G1-G13 | 13/13 con owner |
| 40 | 4 Critical | mapeados 4/4, pero RC-3 no implementado (C-1/M-2) |
| 41 | 7 Moderate | mapeados 7/7, varios sólo en prosa |
| 44 | product migration entrypoint | **GAP** (M-1) |
| 48 | R1-05 frozen | respetado en prosa; vigilar OBS-1 |
| 49 | R2+ intact | intacto |
| 57 | open questions | **GAP** (M-7) |

---

## 6 — Closure table

```
AUTHORITY CONSISTENT:            NO
DOMINANT L3:                     CORRECT
D1-D7:                           COHERENT  (pero D7 no garantizado → ver C-1)
LEGACY CLASSES:                  GAP       (10/10 owned; L9 sin detección)
UNKNOWN:                         FAIL-CLOSED (declarado)
BACKUP CONTRACT:                 GAP
BACKUP BEFORE MUTATION:          GAP
RESTORABLE:                      GAP
W0:                              BISECTABLE
W1:                              PURE
CAMPAIGN IDENTITY:               GAP
SELECTOR:                        GAP
MISSING M:                       GAP
M v1→v2:                         GAP
RECONCILIATION:                  GAP       (riesgo de fabricación si no se define)
U ORDER:                         SAFE
ADMIN JOURNAL:                   CONFLICT  (C-1: registro toca E)
CRASH WINDOWS:                   GAP       (publicación multi-artefacto)
DOUBLE MIGRATION:                PREVENTED (por idempotencia; ver OBS-6)
PARTIAL PUBLICATION:             GAP
SECOND RESTART:                  IDEMPOTENT
BOOTSTRAP B:                     GAP
FALLBACKS:                       9/9
Sesion.ultima:                   RETIRABLE
campaña_activa:                  LEGACY-ONLY
TEST GAPS:                       13/13
CRITICAL RISKS:                  GAP       (RC-3 no mitigado: C-1/M-2)
MODERATE RISKS:                  GAP       (varias mitigaciones sólo prosa)
CROSS-CAMPAIGN:                  GAP
R1-05:                           FROZEN
R2+:                             INTACT
WAVE DAG:                        VALID
WAVE COUNT:                      8
OPEN HUMAN DECISIONS:            2 (en §12 del draft; OQ1/OQ2 ya cerradas por encargo)
PRODUCT DIFF:                    0
TEST DIFF:                       0
STAGED:                          0
```

---

## 7 — Approval bar

No se cumple: **1 Critical** y **7 Moderate**. Faltan por cerrar: ruta de registro L3 sin fabricar
historia (C-1), entrypoint productivo (M-1), contrato de bootstrap B (M-2), semántica del selector
(M-3), contrato de backup/restore (M-4), path M v1→v2 (M-5), mixed-schema (M-6), cierre del PLAN
(M-7).

## 8 — Estado de la review

- PRODUCT DIFF: **0** (`git diff -- src/ tests/ docs/` vacío).
- STAGED: **0**.
- Único artefacto creado: `.scratch/r1-06-recon/VERIFICACION-SOL-R1-06-PLAN.md`.

**NO se corrige el PLAN. NO se implementa. FIN.**
