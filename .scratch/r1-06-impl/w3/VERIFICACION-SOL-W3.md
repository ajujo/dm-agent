# VERIFICACIÓN SOL W3 — Transforms + reconciliación histórica + `EstadoPartida` v2 all-or-nothing (R1-06)

> **Review adversarial de W3.** SÓLO review: no se corrige producto, no se modifican tests, no se
> stagea, no se commitea. Este documento es la **única** creación.
>
> Modelo: GPT-5.6 Sol · thinking high · contexto fresco · sin fallback.
> Base de implementación: `84e917a05a2a1c40cafab9b61388769b636e2d8b` (`R1-06 W2 CLOSED AND COMMITTED`).
> R1-05 FROZEN. W0/W1/W2 CLOSED. R1-06 PLAN APPROVED/FROZEN.

---

## VEREDICTO

**RECHAZAR W3.**

- **0 Critical.**
- **2 Moderate** (M-1 pending-U bypass; M-2 publicación de `M` sin durabilidad de directorio).
- **W3-I1: ADJUDICADO — A (CONFORME).** `FORMA_V2_NULL` es **semántica de transformación
  autorizada**, no inferencia histórica. Ver §W3-I1.
- Tal como exige el encargo, W3-I1 **no** queda «open but non-blocking». Se resuelve, y aun así el
  ticket se rechaza por los dos Moderate, que son independientes de la adjudicación.

El producto principal (adjudicación 15/15, `PROVEN_NULL ≠ UNKNOWN`, gate all-or-nothing, conflicto,
writer único, backup atado, TOCTOU, aislamiento) está **mayoritariamente conforme**. Los dos
Moderate son fallos concretos y reproducidos en rutas load-bearing.

---

## 0 — PREFLIGHT

```
git rev-parse HEAD        -> 84e917a05a2a1c40cafab9b61388769b636e2d8b   ✔
git branch --show-current -> main                                        ✔
git diff --cached --stat  -> (vacío)                                     ✔ 0 staged
```

`git status --short` en la superficie W3:

```
 M tests/test_auditoria_rutas_mutacion.py        (guard G-L, tracked)
?? src/dm_agent/estado/migracion_transforms.py   (producto nuevo, untracked)
?? tests/test_migracion_transforms_r1_06.py      (tests nuevos)
?? .scratch/r1-06-impl/w3/                       (evidencia)
```

**0 startup integration · 0 journal · 0 retirada de fallbacks · 0 W4-W7.** Confirmado por lectura de
`migracion_transforms.py` (sin `arranque`/`bucle`/`journal.json`/`_reanudar`/`st_mtime`/`datetime.now`
— grep del propio test `test_module_no_journal_no_mtime_no_now`, ejecutado y verde).

---

## 1 — DIFF BOUNDARY

| clase | path | verificado |
|---|---|---|
| Producto | `src/dm_agent/estado/migracion_transforms.py` | nueva firma; sin segundo writer físico |
| Tests | `tests/test_migracion_transforms_r1_06.py` | 37 tests |
| Guard | `tests/test_auditoria_rutas_mutacion.py` | +`estado/migracion_transforms.py` en `AUTORIZADOS_A_ESCRIBIR` y en el universal derivado |
| Evidencia | `.scratch/r1-06-impl/w3/*` | contrato + verificación del implementer |

No se modifica `estado/gestor.py`, `estado/io.py`, `nucleo/arranque.py`, `nucleo/bucle.py`; no se crea
`esquemas/migracion.py` ni journal. **Sin scope creep a W4-W7.**

---

## 2 — PLAN §5.7 EXACT TABLE (matriz por campo, 15/15)

Extraída **de nuevo** del PLAN §5.7 (no del W3-CONTRACT). `LOCAL SOURCE` = `LEGACY SOURCE` del PLAN.

| # | FIELD | REQUIRED? (PLAN) | LEGACY SOURCE | CLASE PLAN | EVIDENCE CLASS IMPL | PUBLICABLE WHEN (PLAN) | ALL-OR-NOTHING |
|---|---|---|---|---|---|---|---|
| 1 | `id` | sí (schema) | ninguno | UNKNOWN | UNKNOWN (L3) / DIRECTLY_PRESENT (v1) | nunca desde L3 | bloquea |
| 2 | `campaña_id` | sí | dir + `narrativa/entradas.jsonl` | DIRECTLY_PRESENT | DIRECTLY_PRESENT (target) / CONFLICT | si casa | bloquea si no casa |
| 3 | `personaje_activo_id` | nullable; load-bearing si turno | `fichas/<pid>.json` | UNKNOWN | UNKNOWN (L3) / PROVEN_NULL o DIRECTLY_PRESENT (v1) | nunca desde L3 | bloquea |
| 4 | `fase_actual` | sí (default `exploracion`) | ninguno | UNKNOWN | UNKNOWN (L3) / DIRECTLY_PRESENT (v1) | nunca desde L3 | bloquea |
| 5 | `escena_actual` | sí (default `""`) | ninguno | UNKNOWN | UNKNOWN (L3) / DIRECTLY_PRESENT (v1) | nunca desde L3 | bloquea |
| 6 | `turno` | sí (default `0`) | ninguno autoritativo | UNKNOWN | UNKNOWN (L3) / DIRECTLY_PRESENT (v1) | nunca desde L3 | bloquea |
| 7 | `sesion_id` | requerido-semántico | `sesiones/*.jsonl` | UNKNOWN | UNKNOWN (L3) / PROVEN_NULL o DIRECTLY_PRESENT (v1) | nunca desde L3 | bloquea |
| 8 | `sesion_bytes_confirmados` | requerido-semántico | ninguno | UNKNOWN | UNKNOWN (L3) / FORMA_V2_NULL (v1) | nunca | bloquea salvo form |
| 9 | `sesion_prefix_sha256` | requerido si offset | ninguno | UNKNOWN | UNKNOWN (L3) / FORMA_V2_NULL (v1) | nunca | bloquea salvo form |
| 10 | `evento_confirmado_id` | requerido-semántico | ninguno | UNKNOWN | UNKNOWN (L3) / FORMA_V2_NULL (v1) | nunca | bloquea salvo form |
| 11 | `eventos_byte_offset` | requerido-semántico | ninguno | UNKNOWN | UNKNOWN (L3) / FORMA_V2_NULL (v1) | nunca | bloquea salvo form |
| 12 | `eventos_prefix_sha256` | requerido si offset | ninguno | UNKNOWN | UNKNOWN (L3) / FORMA_V2_NULL (v1) | nunca | bloquea salvo form |
| 13 | `narrativa_bytes_confirmados` | requerido-semántico | ninguno | UNKNOWN | UNKNOWN (L3) / FORMA_V2_NULL (v1) | nunca | bloquea salvo form |
| 14 | `narrativa_prefix_sha256` | requerido si offset | ninguno | UNKNOWN | UNKNOWN (L3) / FORMA_V2_NULL (v1) | nunca | bloquea salvo form |
| 15 | `version_schema` | sí | constante 2 | DIRECTLY_PRESENT | DIRECTLY_PRESENT | — | estructural |

**Igualdad exacta con `EstadoPartida.model_fields`:** confirmada empíricamente (ver §3). El PLAN §5.7
está redactado **para L3** («Salida L3 (all-or-nothing)»), no para `M` v1. Esa frontera de scope es
la clave de la adjudicación W3-I1.

---

## 3 — 15/15 EXACT (sets, no `len`)

Inspección directa del schema real:

```
EstadoPartida.model_fields = {id, campaña_id, personaje_activo_id, fase_actual, escena_actual,
  turno, sesion_id, sesion_bytes_confirmados, sesion_prefix_sha256, evento_confirmado_id,
  eventos_byte_offset, eventos_prefix_sha256, narrativa_bytes_confirmados, narrativa_prefix_sha256,
  version_schema}      -> 15
```

`CAMPOS_ESTADO_PARTIDA = tuple(EstadoPartida.model_fields)` (derivado, no copiado). El test
`test_schema_parity_15_15` compara `set(model_fields) == set(_EXPECTED_15)` (literal) ⇒ añadir/quitar
un campo del schema pone el test **RED**. **15/15 EXACT.**

---

## 4 — 7/7 FRONTIERS (autoridad del schema)

`CAMPOS_FRONTERA = tuple(CAMPOS_FRONTERA_V2)`, importado de `esquemas/estado.py`. No hay tupla
manualmente duplicada de las fronteras. `CAMPOS_CONSERVADOS_V1` (7) es la lista del migrador 001 y
`conservados ∪ fronteras == 15 − {version_schema}` (test `test_required_union_is_frontiers_plus_conserved`).
**7/7 EXACT.** El drift de `CAMPOS_FRONTERA_V2` se refleja automáticamente; la unión rompe si se
elimina una frontera del tuple sin quitarla del schema. (La aserción
`test_fronteras_authority_is_schema` es tautológica — ver L-1 — pero la unión y la paridad sí son
load-bearing.)

---

## 5 — SENTINEL `AUSENTE`

`AUSENTE` es una instancia de `_Ausente`, distinta de `None`, `False`, `0`, `""`. Uso:

- `_adj(..., AUSENTE, ...)` para `UNKNOWN`/`CONFLICT`/`INVALID`;
- `_adj(..., None, ...)` para `PROVEN_NULL` y `FORMA_V2_NULL`;
- `construir_candidato` filtra `c.valor is not AUSENTE`, de modo que un valor `None` **sí** entra en el
  candidato y una ausencia no se confunde con un `null`.

`test_v1_proven_null_is_not_unknown` demuestra el pipeline completo: clave ausente ⇒ `UNKNOWN`
(bloquea); clave `null` ⇒ `PROVEN_NULL` (publicable). **PASS.**

---

## 6 — `PROVEN_NULL` vs `UNKNOWN` (pipeline distinto)

- v1 con `personaje_activo_id: null` ⇒ `PROVEN_NULL` ⇒ publicable.
- v1 con la clave **ausente** ⇒ `UNKNOWN` ⇒ `RECOVERY_REQUIRED`, v1 intacto.
- L3 (sin `M`) ⇒ todo required `UNKNOWN`.

Empíricamente reproducido (probe): v1 happy con `personaje_activo_id=None, sesion_id=None` publica y
el `M` v2 releído tiene ambos `None`; quitar `personaje_activo_id` bloquea. No hay fuga de
`UNKNOWN→None`. **PASS.**

---

## 7 — `PROVEN NULL` PUBLICABLE / `UNKNOWN` BLOQUEA

`test_7`/`test_v1_proven_null_is_publicable` y `test_v1_proven_null_is_not_unknown`: mismo campo, sólo
cambia el tipo de evidencia; resultados distintos. **PASS.**

---

## 8 — CONFLICT

`_adjudicar_campana_id` produce `CONFLICT` si el payload v1 o la narrativa declaran una campaña
distinta del target explícito. `CONFLICT` ∈ no publicables. Reproducido: payload
`campaña_id="otra"` ⇒ `RECOVERY_REQUIRED`, bloqueante `campaña_id`, v1 intacto. No hay precedencia por
orden de lectura: el target es **siempre** la campaña explícita. **PASS.**

---

## 9 — FIELD PROVENANCE

`AdjudicacionCampo.fuente` expone la procedencia: `("M v1",)`, `("form 001 v1→v2",)`, `("target",)`,
`("narrativa/entradas.jsonl","target")`, `("schema actual",)`. Los valores publicables llevan fuente;
no hay «valor conocido» sin atribución. **PASS.**

---

## 10 — DEFAULT FABRICATION

Revisado cada `model_validate` / default / `dict.get(..., default)`:

- `construir_candidato` sólo se alcanza con **15/15 publicables**; `kwargs` se llena con los valores
  adjudicados (los `None` de `PROVEN_NULL`/`FORMA_V2_NULL` **sí** entran). Ningún default del schema
  suple un `UNKNOWN`.
- `_leer_m_v2_valido` usa `EstadoPartida.model_validate(payload)` **sólo** para decidir el no-op de un
  `M` v2 **ya existente** en disco; no construye un candidato nuevo ni convierte `UNKNOWN` en current.
- `_leer_json_crudo` lee el payload v1 en crudo (no parsea v2 con defaults). El sentinel `AUSENTE`
  impide que «clave ausente» pase por `None`.

`test_default_fabrication_never_used` (quitar `escena_actual`, que tiene default `""`) ⇒
`RECOVERY_REQUIRED`, v1 intacto. **BLOQUEADO.**

---

## 11 — DEFAULT SENSITIVITY

Neutralizar el gate (`campos_bloqueantes ⇒ ()`) en copia temporal pone RED
`test_v1_missing_turno_blocks` / el gate. La verificación del implementer lo registra; la estructura
del código lo confirma (`campos_bloqueantes` es el único predictor de publicación). **PASS.**

---

## 12 — ALL-OR-NOTHING

No existe ruta de publicación parcial. `construir_candidato` devuelve `None` si **cualquier** campo
requerido no es publicable; la publicación es un único `escribir_estado_partida_por_texto` con el
texto completo. No hay escritura por campo. **PASS.**

---

## 13 — 14/15 EMPIRICAL

Reproducido: v1 sin `turno` ⇒ `RECOVERY_REQUIRED`, `campos_bloqueantes=('turno',)`,
`estado_partida.json` sigue `version_schema=1` (byte-idéntico al preimage). **0 new M. PASS.**

---

## 14 — CANDIDATE

`construir_candidato` devuelve candidato **sólo** con 15/15 publicables y valida con
`EstadoPartida.model_validate` (validadores R1-05 congelados: `_validar_version`,
`_validar_coherencia_fronteras`). **PASS.**

---

## 15 — `version_schema`

Se adjudica **por separado** como `DIRECTLY_PRESENT=2` (dato estructural del destino, constante del
programa). La implementación **no** usa esa excepción para justificar los otros 14 campos: para L3,
`campaña_id` es el único otro publicable y los 13 restantes bloquean. **PASS.**

---

## W3-I1 — ADJUDICACIÓN OBLIGATORIA (`FORMA_V2_NULL`)

### Pregunta

¿El contrato congelado autoriza normativamente `frontier := null` como **semántica de transformación**
de v1, o la ausencia de esos campos sólo demuestra `UNKNOWN`?

### Evidencia normativa (PLAN)

- **PLAN §8 W3** sitúa `"M v1 si existe"` como **entrada**, no como L3.
- **PLAN §8 W3 owner:** «Consume la **transformación pura** de `scripts/migraciones/001_*`
  **reimplementada/extraída**, nunca su writer.»
- **PLAN §8 W3, M-5:** el 001 no es writer productivo por publicar sin `fsync`/`fsync_dir`;
  «La migración productiva pasa por: backup W0 → **transform pura** → writer durable … → journal.»
- **PLAN §8 W3 DoD:** «transforms demostradas aplicadas con publicación durable; ningún `UNDECIDABLE`
  muta; 0 fabricación; **transform lógica == 001**.»
- **PLAN §5.7** está redactado para **L3** («Salida L3 (all-or-nothing)»); su tabla NO tiene fila para
  la fuente `M` v1.

### Evidencia normativa (kernel R1-05 NK14.1, FROZEN)

- La migración v1→v2 introduce a `null` (UNKNOWN) **siete** campos de frontera y sube
  `version_schema 1→2`; «el resto conservado».
- «**El migrador NO crea fronteras históricas**».
- «**No** se inventan fronteras históricas: `null` = DESCONOCIDO ≠ `0` = vacío confirmado.»
- Efecto: «el `M` v2 migrado ⇒ `RECOVERY_REQUIRED` con motivo "el manifest migrado de v1 no puede
  probar sus fronteras"».
- El docstring del schema lo repite: «`null` = **UNKNOWN** y `0` = vacío confirmado».

### Evidencia del script 001

`migrar_payload_v1_a_v2` conserva los 7 campos v1 y pone los 7 frontera a `None`; su docstring:
«fija **sólo la forma** … **No** crea fronteras históricas … `null` = DESCONOCIDO. Un `M` v2 migrado
no puede probar sus fronteras ⇒ su admisión devuelve `RECOVERY_REQUIRED`.» No es autoridad por sí solo,
pero el PLAN lo nombra explícitamente como transform de referencia y exige `transform lógica == 001`.

### Interpretación semántica

La ausencia de una frontera en v1 **no** se está reificando como «la frontera histórica era `null`».
Se está escribiendo el **encoding canónico de v2 para «no confirmado»**, que es `null = UNKNOWN`
(kernel NK1.1/NK14.1 y schema). El resultado es un `M` **de forma**, explícitamente **no current**:
la admisión (R1-05) devuelve `RECOVERY_REQUIRED`.

Por tanto **no hay error de categoría** entre «v1 no podía representar la frontera» y «sabemos que era
null»: el contrato **sí** establece la equivalencia «no representable en v1 ⇒ se materializa como
`null`-UNKNOWN en el form v2». Eso es precisamente lo que NK14.1 define como semántica del upgrade.

El código lo respeta distinguiendo tres cosas:
- `PROVEN_NULL` = `null` **explícito** en la fuente v1 (hecho);
- `UNKNOWN` = clave **ausente** o sin fuente (bloquea);
- `FORMA_V2_NULL` = frontera **introducida por el form v2** (no es valor histórico afirmado; se
  etiqueta con fuente `"form 001 v1→v2"` y motivo «no se afirma historia»).

### Resultado

**W3-I1 = A (CONFORME).** `FORMA_V2_NULL` es semántica de transformación autorizada, **no**
fabricación histórica. Se exige, sin embargo, que quede claro que el `M` publicado es **de forma y no
current**; el `motivo` lo dice y las `AdjudicacionCampo.clase` lo exponen a W4.

### Alternativa estricta (B) simulada

Si se leyera «fronteras ausentes en v1 ⇒ `UNKNOWN` ⇒ no publicar», el form v1 devolvería
`RECOVERY_REQUIRED`, no se escribiría v2 y el DoD «`M` v1→v2 durable / `transform lógica == 001`»
sería inalcanzable, contradiciendo el PLAN §8 W3 y NK14.1. Por eso B no es la lectura correcta: §5.7
es L3-scoped y la semántica del upgrade está fijada por NK14.1 + 001 (referenciado por el PLAN).

### Nota de observación (no bloqueante)

El `outcome` de la publicación del form es `PUBLICADO` (mismo valor que una publicación current lo
sería, aunque hoy W3 sólo publica el form). La distinción current/no-current vive en `campos`/`clase` y
en el `motivo`, no en el enum. W4 puede consumirlo sin rediseño (las `FORMA_V2_NULL` son
distinguibles), pero conviene que W4 **no** trate `PUBLICADO` como «reconciliado» sin releer
`clase`/admisión.

---

## HALLAZGOS

### M-1 — MODERATE — Pending-U bypass por `diagnostico` inyectado

- **ID:** M-1
- **severity:** MODERATE
- **authority:** PLAN §4.3/D6 («**No se migra por debajo de una `U` pendiente**»; si el recovery de
  `U` no converge ⇒ fail-closed); encargo §46 («No confiar en una variable booleana inyectable sin
  verificación»), §52/§53.
- **file:line:** `src/dm_agent/estado/migracion_transforms.py:471` (firma con
  `diagnostico: DiagnosticoStorage | None = None`), `:487` (sólo re-deriva si es `None`), `:489`
  (`if diagnostico.tiene_u:`).
- **reproduction:**
  1. adoptar campaña (W2) y escribir un `M` v1 válido;
  2. crear físicamente `campañas/<c>/turno_pendiente.json` (U presente);
  3. computar `diag = diagnosticar_storage(raiz, cid)` (da `tiene_u=True`) y pasar
     `diagnostico=replace(diag, tiene_u=False)` a `transformar_estado_legacy`;
  4. resultado observado en probe: `outcome=PUBLICADO`, `publicado=True`, `estado_partida.json` pasa a
     `version_schema=2`.
- **expected:** `ErrorPendienteU`, 0 mutación de `M`, U byte-idéntica (D6 fail-closed).
- **actual:** publicación de `M` con una U pendiente presente en disco.
- **impact:** la migración puede ejecutarse por debajo de una `U` pendiente si el llamador aporta un
  `DiagnosticoStorage` obsoleto/forjado. El gate es un booleano inyectable, no una comprobación
  física. Bajo el modelo S1 no hay writer concurrente, pero el llamador no está obligado a aportar un
  diagnóstico fresco y no hay re-chequeo. El test `test_pending_u_blocks` sólo cubre la ruta
  `diagnostico=None`.
- **minimal correction:** en `transformar_estado_legacy`, **re-derivar siempre** la presencia de U
  desde disco (leer `turno_pendiente.json`/`diagnosticar_storage`) y no confiar en
  `diagnostico.tiene_u` (o ignorar el booleano para el gate). Añadir un test que pase un
  `DiagnosticoStorage` con `tiene_u=False` mientras U existe ⇒ debe seguir bloqueando. (Alternativa:
  incluir `turno_pendiente.json` en el fingerprint de TOCTOU, pero el re-chequeo físico directo es lo
  mínimo.)

### M-2 — MODERATE — Publicación de `M` sin durabilidad de directorio (`fsync_dir`)

- **ID:** M-2
- **severity:** MODERATE
- **authority:** PLAN §8 W3 M-5 («writer durable (`tmp + fsync + replace + **fsync_dir**`)»);
  PLAN §8 W3 Sensitivity («quitar `fsync_dir` ⇒ rojo»); kernel R1-05 «R1-05 lo introduce **sólo** para
  `U` y `M`».
- **file:line:** `src/dm_agent/estado/migracion_transforms.py:567` →
  `src/dm_agent/estado/gestor.py:296-302` (`escribir_estado_partida_por_texto`) →
  `src/dm_agent/estado/io.py:73-83` (`_escribir_json_atomico`).
- **reproduction:** inspección de `_escribir_json_atomico`: hace `mkstemp` + `write` + `os.fsync(fd)`
  + `os.replace`, **sin** `fsync_dir`. Probe con `fsync_dir` espiado durante una transformación v1→v2:
  las únicas llamadas pertenecen a los directorios de **backup** (`_backups/C/<id>`); **ninguna** al
  directorio de campaña (`campañas/C`), que es donde se publica `estado_partida.json`. No existe en
  `tests/test_migracion_transforms_r1_06.py` ningún test que exija `fsync_dir` en la publicación de
  `M`; por tanto la sensitivity «quitar `fsync_dir` ⇒ rojo» es vacua.
- **expected:** la publicación de `M` es durable (`tmp + fsync(fichero) + replace + fsync_dir`); un
  test la pone RED si se retira el `fsync` de directorio.
- **actual:** la publicación es atómica (sin JSON parcial) pero **no** durable contra pérdida de la
  entrada de directorio.
- **impact:** tras un corte/pérdida de energía justo después del `replace`, la entrada de
  `estado_partida.json` puede no ser persistente; el árbol puede volver al preimage v1 (o quedar sin
  la publicación). El preimage está protegido por el backup W0 y la transformación es idempotente, por
  lo que no hay pérdida de datos permanente, pero se incumple un invariante explícito del PLAN y su
  sensitivity. Además, la afirmación del kernel «fsync_dir para `M`» no se cumple en el writer del
  dueño.
- **nota de justicia:** el writer es el **único** escritor físico sancionado por R1-05/NK11.8
  (`escribir_estado_partida_por_texto`) y su falta de `fsync_dir` es **preexistente**, no introducida
  por W3. Pero el PLAN R1-06 W3 lo exige de forma explícita y la implementación lo declara «publicación
  durable» sin serlo. La corrección no debe crear un segundo writer (violaría G-E1): el mínimo es
  hacer durable el writer del dueño (`fsync_dir` tras `os.replace` en el camino de `estado_partida`) y
  añadir el test de sensitivity. Si el PLAN se considera internamente inconsistente, debe registrarse
  como tal, no declararse cumplido.

### L-1 — LOW — Test tautológico de autoridad de fronteras

- **file:line:** `tests/test_migracion_transforms_r1_06.py`, `test_fronteras_authority_is_schema`.
- **detalle:** `mt.CAMPOS_FRONTERA = tuple(CAMPOS_FRONTERA_V2)` y la aserción es
  `tuple(CAMPOS_FRONTERA_V2) == mt.CAMPOS_FRONTERA`, que compara una expresión consigo misma (siempre
  verde). No es load-bearing. El drift real lo cubren `test_schema_parity_15_15` y
  `test_required_union_is_frontiers_plus_conserved`. **No requiere corrección de producto.**

### L-2 — LOW — Pureza de extracción cubierta sólo para L3

- **detalle:** `test_evidence_purity_read_only` sólo cubre el camino L3/`UNKNOWN`. El encargo §40 pide
  fingerprint before/after idéntico también para los caminos known/conflict/corrupt. `extraer_evidencia`
  es pura por construcción (sólo `read_text`/`read_bytes`), pero falta la cobertura explícita.

### L-3 — LOW — W-1/W-2/W-3 sin cambio contractual

- **W-1** (`escribir_estado_partida_por_texto` no crea snapshot propio; el backup W0 lo cubre): sigue
  sin ser load-bearing. **LOW.**
- **W-2** (reparación de `meta.json` corrupto fuera de W3): documentada como non-goal; no se amplía
  scope. **LOW.**
- **W-3** (handoff W2→W3 clasificado mixed/interrupted por W1, owner W5): no produce estado imposible
  ni ambiguo peligroso; se adjudica por campo. **LOW tracked.**

---

## 16 — W3-I1: V1 RAW SHAPE

v1 real (fixture sintética mínima, coherente con `001` y NK14.1):

```json
{
  "id": "M-1", "campaña_id": "C", "personaje_activo_id": "tyr",
  "fase_actual": "social", "escena_actual": "esc-3", "turno": 5,
  "sesion_id": "ses-9", "version_schema": 1
}
```

Campos **existentes** en v1: los 7 conservados + `version_schema`. Campos **inexistentes**: los 7 de
frontera. NO se infiere la forma desde v2: se inspecciona el raw JSON (`_leer_json_crudo`) y `origen_v1`
se decide por `version_schema == 1`.

---

## 17 — W3-I1: SCRIPT 001

`001` conserva 7, añade 7 `<campo>=None`, sube `version_schema=2`, es idempotente y no toca
`sesion_id`. Su decisión está documentada como **forma (schema upgrade semantics)**, no como
implementación histórica ad-hoc: docstring «fija **sólo la forma** … `null` = DESCONOCIDO… no puede
probar sus fronteras». El PLAN lo eleva a transform de referencia y exige `transform lógica == 001`.
No se usa como writer (M-5).

---

## 18 — W3-I1: PLAN AUTHORITY (citas exactas)

- §8 W3 entrada: «campaña adoptada (W2) + backup; `M` v1 si existe».
- §8 W3 owner: «Consume la transformación pura de `scripts/migraciones/001_*` reimplementada/extraída,
  nunca su writer.»
- §8 W3 M-5: «`001` = REFERENCE TRANSFORM / LEGACY TOOL, NO PRODUCT WRITE PATH».
- §8 W3 DoD: «transform lógica == `001`».
- §5.7: «Salida L3 (all-or-nothing)» → matriz L3.
- Kernel NK14.1: «`null` = DESCONOCIDO»; «NO se inventan fronteras históricas»; admisión
  `RECOVERY_REQUIRED`.

Ninguna de estas citas exige proof histórica por frontera en `M` v1; todas autorizan el form.

---

## 19 — W3-I1: NO CATEGORY ERROR

«v1 no podía representar la frontera» **no** se confunde con «la frontera era null» porque el contrato
**define** el significado del upgrade: `null` en v2 **es** el encoding de UNKNOWN. Por eso
`FORMA_V2_NULL` no es una aserción histórica. La equivalencia la establece NK14.1, no el implementador.

---

## 20 — W3-I1: V1 HAPPY PATH

Ejecutado: v1 válido ⇒ `PUBLICADO`; `M` v2 con las 7 fronteras `null`, clases `FORMA_V2_NULL`;
`motivo` declara «fronteras FORMA_V2_NULL; admisión posterior = RECOVERY_REQUIRED». La admisión
posterior devuelve `RECOVERY_REQUIRED` (probe). La clase `FORMA_V2_NULL` deja la transformación
distinguible de `PROVEN_NULL` y de `UNKNOWN`.

---

## 21 — W3-I1: STRICT ALTERNATIVE

Bajo la lectura estricta (fronteras ausentes ⇒ `UNKNOWN`), el form v1 quedaría en
`RECOVERY_REQUIRED`, no se escribiría v2 y el DoD/001 serían inalcanzables. Eso demuestra que §5.7 es
L3-scoped y que A es la interpretación correcta.

---

## 22 — LEGACY V1 PRESERVED FIELDS (verbatim)

| field v1 | raw | field v2 | output | transform |
|---|---|---|---|---|
| `id` | `"M-1"` | `id` | `"M-1"` | verbatim |
| `campaña_id` | `"C"` | `campaña_id` | `"C"` | verbatim (== target) |
| `personaje_activo_id` | `"tyr"` | `personaje_activo_id` | `"tyr"` | verbatim |
| `fase_actual` | `"social"` | `fase_actual` | `social` | verbatim validado por `FaseActual` |
| `escena_actual` | `"esc-3"` | `escena_actual` | `"esc-3"` | verbatim |
| `turno` | `5` | `turno` | `5` | verbatim (int ≥ 0) |
| `sesion_id` | `"ses-9"` | `sesion_id` | `"ses-9"` | verbatim |
| — | — | 7 fronteras | `null` | `FORMA_V2_NULL` |

**Valores, no sólo «7».** PASS.

---

## 23 — V1 CONFLICT

Un campo conservado en conflicto con evidencia externa autorizada se resuelve por §5.7: `campaña_id`
del payload/narrativa distinto del target ⇒ `CONFLICT` ⇒ no publicación. No gana «viene de M v1»
automáticamente. PASS.

---

## 24 — ABSENT-M L3

L3 sin `M` ⇒ las 7 fronteras `UNKNOWN` (bloquean); la excepción `FORMA_V2_NULL` está ligada
estrictamente a `origen_v1` (`payload_m is not None and version_m == 1`). L3 nunca obtiene el form.
PASS.

---

## 25 — REAL L3

Reproducido read-only sobre las 4 reales (sin `transformar`/publicación). Resultado **real**:

| campaña | clase | publicable | bloqueantes |
|---|---|---|---|
| `campana_bench_a` | L3 | `campaña_id`, `version_schema` | 13 |
| `campana_demo` | L3 | `campaña_id`, `version_schema` | 13 |
| `campana_qa_turno` | L3 | `campaña_id`, `version_schema` | 13 |
| `campana_tyr` | L3 | `campaña_id`, `version_schema` | 13 |

**2 publicables / 13 `UNKNOWN`**, igual que la afirmación del implementer. No se «mejora» en review.

---

## 26 — NO FORCED MIGRABILITY

Ninguna regla intenta hacer migrables las 4 reales. `id` y los 13 restantes bloquean; la salida es
`RECOVERY_REQUIRED`. PASS.

---

## 27-32 — ATAQUES POR CAMPO

- **`id`:** L3 ⇒ `UNKNOWN`. Sin fallback `uuid4`/campaign-id/filename/constante. PASS.
- **`personaje_activo_id`:** sólo v1; nunca inferido de `fichas/` (no se lee). PASS.
- **`fase_actual`:** L3 `UNKNOWN`; sin default. PASS.
- **`escena_actual`:** L3 `UNKNOWN`; no desde texto narrativo. PASS.
- **`turno`:** L3 `UNKNOWN`; no se cuentan eventos (no se lee `eventos.jsonl` para valor). PASS.
- **`sesion_id`:** L3 `UNKNOWN`; no `Sesion.ultima`/`mtime`. PASS.

---

## 33-35 — CAMPAIGN ID / SELECTOR / CAMPAÑA_ACTIVA

`campaña_id` = target explícito. `test_selector_campana_activa_independent` pone selector y
`campaña_activa` a B y transforma A: el candidato es A y el selector no cambia. `migracion_transforms`
no lee `config/proyecto.json` ni el selector. PASS.

---

## 36 — FRONTIER SEMANTICS

Para cada frontera: L3 ⇒ `UNKNOWN` (historical proof ausente, bloquea); v1 ⇒ `FORMA_V2_NULL`
(structural transform proof, publicable); no hay `PROVEN_NULL` de frontera ni `UNKNOWN` en v1. No se
trata como bloque indistinguible: cada `AdjudicacionCampo` lleva su clase y fuente. PASS.

---

## 37 — R1-05 VALIDATORS

El candidato se valida con `EstadoPartida.model_validate`, que ejecuta `_validar_version` y
`_validar_coherencia_fronteras` (R1-05 congelados). No basta la forma JSON. PASS.

---

## 38 — INVALID FRONTIER COMBINATION

No hay ruta que construya un candidate schema-válido pero incoherente: el form v1 produce pares
offset/huella `null ⇔ null` y `sesion_id` coherente; cualquier otra combinación sólo podría venir de un
payload v2, que no entra por el camino v1. El validador R1-05 rechaza offset entero con huella nula y
`sesion_id=null` con frontera de sesión entera. PASS.

---

## 39 — CONFIRMED HASHES

`hashlib` sólo se usa en `_huella_fuentes` (fingerprint TOCTOU). No se recalcula `sha256` de
`E`/`N`/`S` ni offsets para convertirlos en fronteras. PASS.

---

## 40-41 — EVIDENCE/CANDIDATE PURITY

`extraer_evidencia` y `adjudicar_campos` no escriben (test L3 + inspección). `construir_candidato`
opera sólo en memoria. Sin mutación de filesystem. PASS (cobertura parcial: L-2).

---

## 42-45 — WRITER OWNERSHIP / G-L

Call graph de publicación:

```
migracion_transforms.transformar_estado_legacy
  -> GestorEstado.escribir_estado_partida_por_texto     (gestor.py:296)
  -> _escribir_json_atomico                              (io.py:73)
```

Sin escritura atómica directa desde W3 (`test_no_direct_atomic_primitive`), sin `guardar_estado_partida`
ni `guardar_campaña` (`test_writer_single_no_event`). G-E1 sigue derivando **un solo** writer
(`estado_partida.json -> {escribir_estado_partida_por_texto}`). `AUTORIZADOS_A_ESCRIBIR` sólo añade
`estado/migracion_transforms.py` como caller administrativo; ningún tool ni startup. **G-L NARROW.**
PASS.

---

## 46-49 — BACKUP GATE / REQUIRED STATE / WRONG / TAMPERED

- W3 exige `ManifestBackup` **VERIFIED de la misma campaña** y lo **re-verifica físicamente**
  (`_exigir_backup_verificado`): no confía en el flag (lee manifest + companion + hashes).
- Si no se aporta manifest, crea uno W0 (`crear_backup`, que termina en `verificar_backup`).
- Backup de otra campaña ⇒ `ErrorBackupNoVerificado`; backup tampereado ⇒ `ErrorBackupNoVerificado`;
  ENOSPC simulado ⇒ 0 mutación. Tests presentes y verdes.
- El PLAN §6 exige para mutación **VERIFIED**; W3 cumple ese nivel (RESTORABLE no se exige a W3).

PASS. (El gate de U vecino está roto: M-1.)

---

## 50-51 — TOCTOU

Fingerprint capturado en `extraer_evidencia` sobre `meta.json`, `estado_partida.json`,
`narrativa/entradas.jsonl`, `eventos.jsonl` (las fuentes load-bearing de la adjudicación). Re-chequeo
tras el backup antes de publicar ⇒ `ErrorToctou` si cambia. Reproducido. **PASS** para las fuentes de
adjudicación. Nota: `turno_pendiente.json` (U) **no** está en el fingerprint; se mitiga sólo si se
corrige M-1 re-derivando U de disco.

---

## 52-53 — PENDING U

- Sin `diagnostico` inyectado: U presente ⇒ `ErrorPendienteU`, 0 mutación, U byte-idéntica. PASS.
- U inválida (`{"cualquiera": true}`): `diagnosticar_storage` la detecta por existencia ⇒ bloquea
  (fail-closed). PASS.
- **Con `diagnostico` inyectado:** bypass. **M-1 (MODERATE).**

---

## 54 — EVENTS IMMUTABLE

`test_zero_event_byte_identical` compara bytes + size + sha256; `migracion_transforms` no importa
`bus` ni apenda. PASS.

---

## 55-56 — LEGACY SOURCES / V1 SOURCE=DESTINATION

En v1→v2, `estado_partida.json` es source y destination. Política real: backup W0 pre-mutación +
`_snapshot_si_procede` del dueño + `_escribir_json_atomico` (tmp + fsync + replace) + relectura y
comparación. Los demás artefactos (sesiones, fichas, `eventos.jsonl`, narrativa) no se tocan. **V1
preimage protegido por el backup W0.** PASS (durabilidad de directorio: M-2).

---

## 57 — PUBLICATION ATOMICITY

`tmp + fsync(fichero) + os.replace`: nunca JSON parcial; fallo antes de `replace` deja el v1 intacto
(tmp eliminado). Fallo después del `replace`: el v2 es completo. Sin embargo, el `replace` **no** va
seguido de `fsync_dir` (M-2). Atomicidad PASS; durabilidad GAP.

---

## 58-60 — IDEMPOTENCE / EXISTING V2

- Segunda corrida ⇒ `YA_ACTUAL`; `M`, `meta`, `eventos`, selector byte-idénticos; sin backup nuevo
  (el no-op ocurre antes de `crear_backup`). PASS.
- v2 válido coincidente ⇒ no rewrite. PASS.
- v2 válido conflictivo ⇒ `YA_ACTUAL` (no se sobreescribe como migración). PASS.

---

## 61 — CORRUPT M

M ilegible/symlink ⇒ `UNDECIDABLE`, bytes intactos, sin overwrite. PASS.

---

## 62-65 — ATTACKS (parte del implementer, verificados por lectura/guard)

- 14/15 gate neutralizado ⇒ test RED. PASS.
- Direct write bypass ⇒ guard G-L RED. PASS (guard ejecutado).
- Heuristic session / target redirect ⇒ los tests `test_l3_all_fields_adjudicated` y
  `test_selector_campana_activa_independent` son load-bearing. PASS.

---

## 66 — SYMLINK EVIDENCE

`_leer_json_crudo` y `_campana_ids_narrativa` rechazan symlinks; `_leer_registro`/`_meta_valida`
también. `test_symlink_m_not_evidence` lo cubre. PASS.

---

## 67 — W1 PHYSICAL CLASSIFICATION

Estados producidos normalmente por W3 (pre-W3 L3/L4, post-W3 v2 de forma, M v1 intacto en bloqueo) son
clasificables por W1 (L3/L4/L5). No se exige la matriz exhaustiva de W5. PASS.

---

## 68-69 — W3/W4-W5 BOUNDARY

Sin startup integration, sin reparación de arranque, sin invocación automática, sin cambios en
`nucleo/`. Sin journal, sin `_reanudar`, sin adjudicación fase × artefacto. **W4/W5 ABSENT.** PASS.

---

## 70-71 — REAL STORAGE / REAL EVIDENCE

Fingerprint de `storage/` antes y después de toda la review:

```
before: 99179dc9ff9bacaac90ce4c4f9a18105126756c470abe743d6f29abbcb988305  (49 files)
after : 99179dc9ff9bacaac90ce4c4f9a18105126756c470abe743d6f29abbcb988305  (49 files)
```

4 campañas, 0 `meta.json`, 0 `estado_partida.json`, 0 selector; `git status storage/` vacío.
**REAL STORAGE UNTOUCHED.** Evidencia real: 2 publicables / 13 `UNKNOWN` por campaña (reportado tal
cual).

---

## 72-74 — TEST QUALITY / LOAD-BEARING

- `test_schema_parity_15_15` usa un literal `_EXPECTED_15` y compara sets ⇒ añadir un campo al schema
  lo pone RED. **15/15 load-bearing.**
- La unión conservados+fronteras+version_schema hace visible el drift de `CAMPOS_FRONTERA_V2` al
  eliminar del tuple una frontera existente. **7/7 load-bearing** (aunque
  `test_fronteras_authority_is_schema` sea tautológico: L-1).
- El test de pureza no sustituye la propiedad load-bearing. No hay mocks que reemplacen el writer real
  (`test_writer_single_no_event` espía el método real y lo ejecuta). No hay asserts de
  implementación privada sin comportamiento relevante.
- **No** hay tests tautológicos load-bearing.

---

## 75 — W3-I1 SENSITIVITY

Si se rompe la regla de transformación v1→v2 (`origen_v1` ⇒ fronteras `UNKNOWN` en vez de
`FORMA_V2_NULL`), `test_v1_fronteras_are_forma_v2_null`, `test_seven_frontiers_table` y
`test_v1_happy_publishes_form` caen RED. La semántica normativa está por tanto cubierta por tests que
fallan al retirarla. PASS.

---

## 76-78 — W-1/W-2/W-3

Ver L-3. Siguen sin efecto contractual.

---

## 79 — IMPLEMENTER DELEGATION

No revisado como finding de producto. No se observa incumplimiento material de AGENTS.md que sea gate
de merge de esta review (la política de delegación es de proceso, no de producto).

---

## 80-86 — GATES (counts reales)

| gate | comando | resultado |
|---|---|---|
| W0 | `pytest -q tests/test_backup_r1_06.py` | **23 passed** |
| W1 | `pytest -q tests/test_migracion_deteccion_r1_06.py` | **38 passed** |
| W2 | `pytest -q tests/test_migracion_r1_06.py` | **39 passed** |
| W3 | `pytest -q tests/test_migracion_transforms_r1_06.py` | **37 passed** |
| guards | 6 ficheros audit | **141 passed** |
| full | `pytest -q` | **3487 passed** (261.96 s) |
| ruff | `ruff check src tests` | **All checks passed!** |
| format | `ruff format --check src tests` | **281 files already formatted** |
| mypy | `mypy src/dm_agent` | **Success: no issues found (96 files)** |
| check_perfil | `python scripts/check_perfil.py` | **✓** |
| check_linea_base | `python scripts/check_linea_base.py` | **✓** |

Guards desglosados: `test_auditoria_rutas_mutacion` 70, `test_auditoria_writers_directos` 8,
`test_auditoria_guards_r1_05` 25, `test_auditoria_supresion` 29, `test_auditoria_dialecto_schema` 7,
`test_auditoria_biblioteca_aventura` 2.

---

## 87 — DIFF HYGIENE

Sin `debug`/`print`/mutación temporal residual; sin campañas reales hardcodeadas; sin
`now()`/`datetime.now`/`st_mtime`/`ctime`; sin heurísticas latest; sin allowlists amplias; sin startup;
sin journal; sin W4+.

---

## 88 — R1-05 BOUNDARY

No se toca C2-LITE, `TurnoPendiente`, effect ownership, proofs, `ConfirmedEventAnchor` ni semantic
fronteras. W3 sólo consume el schema y el writer. PASS.

---

## 89 — W4 READINESS

W4 puede consumir W3 sin rediseñar el evidence model: `AdjudicacionCampo` expone `campo`,
`clase` (incluida `FORMA_V2_NULL` y `PROVEN_NULL`), `valor`, `fuente`, `publicable`; `Resultado`
expone `outcome`, `campos_bloqueantes`, `m_path`, `publicado`. `RECOVERY_REQUIRED` + lista de
bloqueantes, `CONFLICT`/`INVALID`, `UNDECIDABLE`, `YA_ACTUAL` y `PUBLICADO` son distinguibles.

**Riesgo de modelo (LOW):** `PUBLICADO` no distingue «form no-current» de «current» en el enum; W4 debe
leer además las clases (`FORMA_V2_NULL`) o la admisión. La estructura lo permite; el naming puede
inducir a error. **No se eleva a MODERATE.** Con M-1/M-2 corregidos, W4 no necesita rediseño.

---

## CLOSURE TABLE

```
W3 SCOPE:                 PASS
§5.7:                     EXACT (15/15, L3-scoped)
SCHEMA FIELDS:            15/15
FRONTIERS:                7/7
W3-I1:                    ADJUDICATED A
V1→V2:                    SOUND (form semantics, non-current result)
PROVEN NULL:              DISTINCT
UNKNOWN:                  FAIL-CLOSED (salvo M-1, que es el gate U)
CONFLICT:                 FAIL-CLOSED
14/15:                    BLOCKED
DEFAULT FABRICATION:      BLOCKED
HEURISTIC HISTORY:        NONE
CANDIDATE:                ALL-OR-NOTHING
R1-05 SEMANTICS:          REUSED (model_validate: version + coherencia fronteras)
M WRITER:                 SINGLE
G-L:                      NARROW
BACKUP:                   REQUIRED (VERIFIED, re-verificado)
BACKUP IDENTITY:          BOUND
TOCTOU:                   SAFE (fuentes de adjudicación; U no fingerprint)
PENDING U:                GAP   <-- M-1
EVENTS:                   BYTE-IDENTICAL
V1 PREIMAGE:              PROTECTED
IDEMPOTENCE:              SOUND
REAL STORAGE:             UNTOUCHED
PUBLICATION DURABILITY:   GAP   <-- M-2 (fsync_dir ausente)
W4-W7:                    ABSENT
W0:                       23 PASS
W1:                       38 PASS
W2:                       39 PASS
W3:                       37 PASS
FULL:                     3487 PASS
QUALITY:                  GREEN
STAGED:                   0
```

---

## APPROVAL BAR — RESULTADO

| condición | resultado |
|---|---|
| 0 Critical | ✔ |
| 0 Moderate | ✘ (M-1, M-2) |
| W3-I1 resuelto | ✔ A |
| 15/15 exact | ✔ |
| 7/7 exact | ✔ |
| PROVEN NULL ≠ UNKNOWN | ✔ |
| UNKNOWN fail-closed | parcialmente ✘ (M-1 permite bypass del gate U) |
| CONFLICT fail-closed | ✔ |
| 14/15 blocked | ✔ |
| sin defaults como historia | ✔ |
| sin heuristic latest | ✔ |
| candidate all-or-nothing | ✔ |
| R1-05 validators respetados | ✔ |
| single M writer | ✔ |
| backup gate sound | ✔ |
| backup target bound | ✔ |
| TOCTOU sound | ✔ (fuentes) |
| pending U blocks | ✘ (M-1) |
| events untouched | ✔ |
| v1 preimage protected | ✔ |
| idempotence sound | ✔ |
| real storage untouched | ✔ |
| W4-W7 absent | ✔ |
| full green | ✔ |
| quality green | ✔ |

**La barra de aprobación NO se cumple: 2 Moderate.**

---

## RESULTADO FINAL

```
R1-06 W3 SOL REVIEW
RECHAZADA

0 Critical
2 Moderate
  M-1 pending-U bypass (migracion_transforms.py:471/487/489)
  M-2 publicación de M sin fsync_dir (io.py:73-83 vía gestor.py:296)

W3-I1: ADJUDICATED — A
FORMA_V2_NULL: AUTHORIZED TRANSFORM SEMANTICS, NOT HISTORICAL FABRICATION
```

**NO se corrige. NO se stagea. NO se commitea.** Corrección mínima de M-1: re-derivar U desde disco
en `transformar_estado_legacy` + test con `diagnostico` forjado. Corrección mínima de M-2: hacer
durable (`fsync_dir` tras `os.replace`) la publicación de `estado_partida.json` en el writer del dueño
sin crear un segundo writer + test de sensitivity.

Y PARA.
