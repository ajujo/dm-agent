# VERIFICACIÓN — D-W9-03 — DOMAIN TRANSITION / MUTATING TOOL REPRESENTABILITY / W6-W7 BRIDGE ARCHITECTURE REVIEW

> Rol: **reviewer arquitectónico adversarial**, READ-ONLY.
> Modelo solicitado: GPT-5.6 Sol (high, contexto fresco, sin fallback).
> HEAD verificado: `9c68eee909dadd4765f325e657ff3f1604eadb29`.
> Este documento **no** cierra W9, **no** implementa, **no** edita producto/tests/kernel/PLAN.
> Responde **una sola** pregunta: *¿qué es realmente D-W9-03 y cuál es la corrección
> arquitectónicamente válida?*

---

## 0. Preflight (evidencia cruda)

```
git rev-parse HEAD            → 9c68eee909dadd4765f325e657ff3f1604eadb29   ✓ exacto
git status --short            → W9 + F-08 en working tree (M), untracked de .scratch   ✓
git diff --stat               → 19 ficheros, +724/-165                                  ✓
git diff --check              → limpio (sin whitespace errors)                          ✓
git diff --cached --stat      → vacío (nada staged)                                     ✓
```

No se mutó el working tree. Toda sonda de este review es **read-only** (esquemas en memoria,
`/tmp`, lectura de árbol). No hay `git add`, `commit`, `reset`, `clean`, `stash`.

Confirmaciones de encuadre:

- PLAN con **19 waves** exactas: W0a, W0b, W1a, W1b, W2a, W2b, W3, W4, W5, W6, W7,
  W8a, W8b, W9, W10, W11, W12, W13, W14.
- `grep -rn "W9-bis" doc/ src/ tests/ scripts/` → **0** ocurrencias.
- `F-08` congelada (no se toca `tool_batches`/identidad/`effect_seq`/`validar_U`/`version_schema`).
- Inventario reportado a verificar: TOTAL 62 / PUBLIC 61 / INTERNAL 1 / read-only 16 /
  routed 20 / mutantes sin routing 41 / future owner 0.

---

## 1. Raw verdict

```
D-W9-03 ARCH REVIEW: IMPLEMENTATION BACKFILL

KERNEL SUFFICIENT
DURABLE MODEL SUFFICIENT
DOMAIN_TRANSITION_STATE YA ES REPRESENTABLE
R0-03 WRITER REUSABLE
W6 HOTFIX REQUIRED
W7 GENERALIZATION REQUIRED
W9 TOOL PLANNERS REQUIRED
NO NEW WAVE
NO W9-bis
F-08 INTACT
LISTO PARA PROMPT DE IMPLEMENTACIÓN DIRIGIDA
```

Acompañado de **cláusulas de clarificación mínimas** (PLAN-level, no conceptos durables
nuevos) listadas en §27/§28. Si un revisor decide que esas clarificaciones son *semántica
nueva de kernel*, el veredicto colinda con `C` acotado; no es `B`, porque el **concepto
durable** (writer family, after-state tipado, clase, journal) **ya existe**.

---

## 2. A/B/C

**A.** La implementación actual **no materializa un contrato que el kernel y el esquema ya
definen**. No falta ningún concepto durable:

- el writer family `GestorTransiciones` está en el vocabulario cerrado
  (`esquemas/unidad.py:40`);
- el `discriminator` `DOMAIN_TRANSITION_STATE` está en el vocabulario cerrado
  (`esquemas/unidad.py:50`);
- `AfterStateDomainTransition` existe y valida (`esquemas/unidad.py:282-296`);
- `EffectKind` incluye `transicion_de_dominio` (`esquemas/unidad.py:391`);
- el kernel dice que **una transición de dominio es una subop `EVENT_BACKED`**
  (kernel:2543) y que R0-03 se **reutiliza byte a byte** (NK0.5/NK0.6).

Lo que falta es **puente productivo**: W6 no ejecuta `GestorTransiciones`, W7 no transporta
el efecto de dominio, W9 no enruta las 41 tools. Todo eso es implementación, no arquitectura.

---

## 3. Normative map (concepto → cláusula → ¿schema? → ¿código?)

| concepto | cláusula kernel | schema | código productivo |
|---|---|---|---|
| domain transition writer family = `GestorTransiciones` | NK1.7-bis tabla | ✅ `FamiliaEscritor` | ⚠️ no en `_FAMILIAS_FISICAS` |
| `ExpectedAfterState` `DOMAIN_TRANSITION_STATE` | NK1.7-bis | ✅ `AfterStateDomainTransition` | ⚠️ schema-only; nunca construido productivamente |
| `effect_kind = "transicion_de_dominio"` | NK1.7 | ✅ `EffectKind` | ⚠️ `_transition_kind` lo emite para E por defecto, no para dominio real |
| transición de dominio = subop `EVENT_BACKED` | kernel:2543 | ✅ | ⚠️ `publicar_invocacion_planificada` **rechaza** `plan.eventos` |
| R0-03 (`P`) reused byte a byte | NK0.5, NK0.6 | ✅ | ✅ `GestorTransiciones` intacto; ⚠️ no invocado por el productor físico R1-05 |
| `R0-03` first, siempre | NK9.1, NK11.2-bis | — | ✅ `CoordinadorUnidad.reparar_r0_03` (W5) |
| física del efecto | NK4.7-bis paso 3 | — | ⚠️ W6 sólo S/N/E/CREATE |
| adjudicación | NK5.1 (`EVENT_BACKED`: sólo eventos) | ✅ | ⚠️ `clasificar_efecto` no consulta `after_state` de dominio |
| replay | NK6.1 2a, NK6.3 | ✅ `replay_envelope` | ⚠️ `ejecutar_efecto_fisico` rechaza la familia |
| representación en el plan | NK4.7-bis | ✅ `ToolInvocationPlan.efectos_previstos: list[int]` | ⚠️ `PlanInvocacion` sólo `entradas_n`/`eventos`; publicación rechaza `eventos` y >1 |
| igualdad semántica del plan | NK4.7-bis | — | ⚠️ `_mismo_plan_semantico` compara `len(efectos_previstos) == len(entradas_n)` |
| completitud del batch | NK4.7-bis, F-08 | — | ✅ `_batch_completo` es genérico sobre `efectos_previstos` |

---

## 4. R0-03 writer map (contrato real, reconstruido del árbol)

Fichero: `src/dm_agent/estado/transicion.py` (1568 líneas, R0-03 congelado).

**Journal.** `_FICHERO_PENDIENTE = "transicion_pendiente.json"`. El pendiente `P` porta
`{tool, target:{ruta_rel, huella, eventos[]}, referencia?, solo_evento?}`. La huella es
`_huella(texto)` de `model_dump_json(indent=2)` del estado candidato (`_texto_de`).

**Secuencia por transición** (`guardar_ficha`, `guardar_combate`, `guardar_entidad`,
`guardar_aventura`, `cambiar_estado_aventura`, `guardar_campaña`, `guardar_estado_confirmado`):

```
1. _preparar: ≥1 evento obligatorio, ids únicos, cero divergencia con el log  (ANTES de escribir)
2. _validar: modelo + texto canónico
3. _abrir P: escribe {tool, ruta_rel, huella, eventos, [referencia]}
4. paso 3: escribir ESTADO (tmp + fsync + replace / primitivo del dueño)
5. paso 4: escribir REFERENCIA si aplica (activo.json: marcar incondicional / limpiar condicionada)
6. _commit: apenda eventos con dedupe por id + unlink P
```

**Writers por dominio.**

| dominio | método | estado | referencia | eventos |
|---|---|---|---|---|
| `Ficha` | `guardar_ficha` | `fichas/<id>.json` | — | ≥1 |
| `CombateNarrativo` | `guardar_combate` | `combates/<id>.json` | `combates/activo.json` (`marcar`/`limpiar`) | ≥1 |
| entidad (PNJ/lugar/pista/objetivo/frente) | `guardar_entidad` | `entidades/<tipo>.json` | — | ≥1 |
| `Aventura` | `guardar_aventura`, `cambiar_estado_aventura` | `aventuras/<id>/meta.json` | — | ≥1 |
| `Campaña` | `guardar_campaña` | `meta.json` | — | ≥1 |
| `EstadoPartida` (`M`) | `guardar_estado_confirmado` | `estado_partida.json` | — | ≥1 (commit event) |
| evento suelto | `registrar_evento` | — | — | 1 (`solo_evento`, huella `null`) |
| montaje / sin P | `guardar_estado` | cualquiera de `ESCRITORES_ESTADO` | — | **0** (no audita mutación) |

**Repair** (`_reparar`): `sanear_cola(E)` → leer `P` → si no `solo_evento`, comparar la
**huella del disco** contra la del pendiente:
- huella coincide ⇒ apenda los eventos que falten (dedupe por `id`), replaya la referencia,
  `unlink P` ⇒ `recuperada`.
- huella NO coincide (fichero ausente / a medias / escrito por otra cosa) ⇒ **descarta
  todo** (ni evento ni referencia), `unlink P` ⇒ `descartada`. El estado viejo es la verdad,
  sin evento fantasma.

**Idempotencia:** `reparar` sin pendiente es no-op; con pendiente resuelto libera. `_abrir`
falla si ya hay un pendiente (`_asegurar_libre`). **Multi-evento:** soportado (lista +
dedupe por `id` + `afirmar_evento`). **P ilegible:** `TransicionPendienteNoResolvible`, cero
escrituras (fail-closed).

**Conclusión R0-03:** es **reusable tal cual** como writer físico de un efecto de dominio
R1-05. No necesita cambios de protocolo (coherente con NK0.6).

---

## 5. Durable representation — ¿puede el modelo actual describir HP 10→7 + `daño_aplicado`?

**Sí.** Representación exacta, toda schema-valid:

```
Suboperacion {
  subop_id = "tx:0", subop_seq = 0, op_padre = <contenedora>,
  nombre   = "hp_xp.aplicar_daño",
  efecto   = EfectoPersistido {
     clase = "EVENT_BACKED", estado = "INTENT", effect_seq = k,
     prueba = PruebaEvento { eventos = [<envolvente completa daño_aplicado>] },
     replay_envelope = ReplayEnvelope {
        modo_replay = "REPLAYABLE",
        dueño_escritor = DueñoEscritor { writer_family:"GestorTransiciones", schema_version:1 },
        effect_kind = "transicion_de_dominio",
        transition_kind = "hp_xp.aplicar_daño",
        clase = "EVENT_BACKED",
        campaña_id, turno_tx_id, identidad = "tx:0",
        target_logico = "pj:thalindra",
        target_fisico = "campañas/A/fichas/thalindra.json",
        argumentos_normalizados = {..., "referencia": null},
        evento_id = <id del primer evento>,
        after_state_esperado = AfterStateDomainTransition {
            discriminator:"DOMAIN_TRANSITION_STATE", writer_family:"GestorTransiciones",
            identidad:"tx:0", ruta:"campañas/A/fichas/thalindra.json",
            valor_esperado_canonico = <Ficha hp=7 canónica>,
        },
     },
  },
}
```

**Prueba empírica (read-only).** Construido en memoria y validado:

```
EFECTO OK; clase= EVENT_BACKED writer= GestorTransiciones after= DOMAIN_TRANSITION_STATE
```

Campos load-bearing y su dueño: writer (sobre), target (sobre + prueba), before/precondition
⇒ **ver §32** (no representado, no load-bearing bajo S1), after_state exacto (sobre), eventos
(prueba), args normalizados (sobre), identidad (`identidad == subop_id`, N18), replay
(`modo_replay` + payload/after_state), adjudicación (NK5.1 + after_state), recovery (R0-03 `P`
+ `reparar`).

**No falta ningún dato load-bearing para sellar/ejecutar/replayar.** El único dato *no*
representado es el **before-state**; ver por qué no es load-bearing (§32).

---

## 6. `AfterStateDomainTransition` — ¿suficiente para verificar APPLIED/NOT_APPLIED/UNDECIDABLE?

El schema real: `{discriminator, writer_family, schema_version, identidad, ruta,
valor_esperado_canonico: str}`.

**No responde por sí solo** a las tres clasificaciones de estado de dominio: no porta el
predecessor, luego no puede distinguir «aún no aplicado» de «estado ajeno». **Pero** el
efecto **no es un efecto de estado puro**: es `EVENT_BACKED` y su clase se clasifica por
**eventos** (NK5.1). Con R0-03 como writer atómico (estado+evento por `P`), la existencia del
evento **es** prueba concluyente de la mutación de estado, y la ausencia es prueba de no
mutación (tras `reparar`). El after-state es el **oráculo de integridad**, no el juez.

Demostración por familia:

- **Ficha** — `aplicar_daño` (evento `daño_aplicado`): evento presente ⇒ APPLIED; la Ficha en
  disco debe round-trippear a `valor_esperado_canonico`; divergencia ⇒ INTEGRITY_ERROR.
  Evento ausente y `P` reparado/inexistente ⇒ NOT_APPLIED.
- **Combate** — `iniciar` (estado + `activo.json` + evento): evento presente ⇒ APPLIED;
  `ruta` + `referencia` (en `argumentos_normalizados`) reconstruyen el estado y la
  referencia. La referencia se replaya desde R0-03.
- **Entidad** — `guardar_pnj`: `ruta = entidades/pnj.json` es un **agregado**; el efecto es
  reescritura del agregado. El evento prueba la mutación; el after-state prueba el agregado.
- **Aventura** — `cambiar_estado_aventura`: igual, `aventuras/<id>/meta.json`.

**Veredicto §6:** el par **(clase `EVENT_BACKED` prueba + `after_state` oráculo + R0-03
atomicidad)** es suficiente. El schema no decide por sí solo; la **semántica combinada**
sí, y el kernel la provee (NK5.1 + NK1.7-bis + NK0.6). Ver §7.

---

## 7. EVENT_BACKED semantics (resolver la ambigüedad)

**Semántica que aplica el kernel: (C) el evento y el `after_state` de dominio se adjudican
conjuntamente, con el evento como prueba de EXISTENCIA y el `after_state` como oráculo de
INTEGRIDAD; la clasificación agregada la decide `clasificar_prueba_evento`.**

Cita exacta:

- NK1.7: *«`after_state_esperado` es el oráculo de **estado** del sobre; `prueba` es el
  oráculo de **existencia**. Ambos describen el **mismo** efecto, así que deben concordar»*.
- NK1.5-quater: *«Si `after_state_esperado` es un estado de **dominio** (ficha/entidad,
  `EVENT_BACKED`), no hay ruta que comparar: se le aplica el punto 1-bis de f.3-bis de
  NK12.2»*.
- NK5.1 `EVENT_BACKED`: *«La lista de eventos esperados se clasifica **agregada y una sola
  vez**… No existe una clasificación por evento: el efecto tiene **un** estado»*.
- NK1.7-bis tabla: para `GestorTransiciones` el *validator/adjudicator* es *«round-trip del
  modelo (`GestorEstado`) + `sha256`»*.

Interpretación normativa única: **A** (solo el evento) es insuficiente y **B** (transición
completa) exagera: la lectura correcta es **C** — el `estado` durable agregado se compone de
la prueba de evento (existencia) **y** del after-state (integridad). La única ambigüedad
residual del kernel es que NK5.1 no *nombra* el consumo del after-state; ver §27
(clarificación mínima, no gap de concepto).

---

## 8. Atomic effect (estado + 1 evento / estado + 2 eventos)

`usar_consumible_curacion` = **una escritura de ficha + 2 eventos** (`consumible_usado` +
`curacion_aplicada`; `inventario.py:153,178` con `eventos_extra`).

Es **UN** efecto `DOMAIN_TRANSITION_STATE` con **varios eventos**:

- `clase = EVENT_BACKED`; `prueba = PruebaEvento(eventos=[e1, e2])` — el kernel la define
  explícitamente como lista, no vacía, ids únicos (NK1.5-bis);
- `replay_envelope.evento_id == prueba.eventos[0].id` (NK1.5-bis regla 2);
- el replay re-despacha **el lote entero en orden** (NK6.1 2a);
- la clasificación es **agregada**: todos presentes ⇒ APPLIED; todos ausentes ⇒ NOT_APPLIED;
  subconjunto propio ⇒ UNDECIDABLE (sin replay parcial, NK1.5-bis regla 5).

**No** son «varios efectos» ni «una transición + EVENT separados»: el estado y sus N eventos
son **un solo hecho durable** (una subop, un `effect_seq`, un `P`). Se evita estado parcial
porque R0-03 escribe estado + referencia + eventos **con su `P`**, y `reparar` cierra por
huella. **No se inventa nada**: es exactamente NK1.5-bis + NK4.7 + R0-03.

---

## 9. Nested journal (R1-05 `U` exterior, R0-03 `P` interior)

**R1-05 debe llamar a `GestorTransiciones` como writer físico autorizado.** El kernel lo
manda: NK0.5/NK0.6 + kernel:2543 (subop `EVENT_BACKED`) + NK4.7 (*«una por llamada al
conmutador»*). El coordinador **no** debe reimplementar el append del evento por su cuenta
para una transición de dominio: eso rompería la atomicidad estado+evento.

Compatibilidad del journal interno con la `U` exterior: **sí**, porque son **capas
disjuntas** (`U` no participa de `_abrir`/`_commit`/`_cerrar`; NK0.5). R1-05 ejecuta
`reparar_transiciones` **antes** de adjudicar (NK8.3 paso 0.a, NK11.2-bis escalón 1) y sólo
después clasifica.

Ventanas de crash y acción R1-05:

| ventana | disco | `reparar` (0.a) | clasificación → acción |
|---|---|---|---|
| **A. tras `U` INTENT, antes de `P`** | sin estado, sin evento, sin `P` | no-op | evento ausente ⇒ `NOT_APPLIED` ⇒ **replay** exacto (crea `P`, escribe estado+eventos, `unlink`) |
| **B. tras `P`, antes de estado** | `P` con huella, estado viejo | huella no coincide ⇒ **descarta** `P`, cero evento | evento ausente ⇒ `NOT_APPLIED` ⇒ replay |
| **C. tras estado, antes de eventos** | `P`, estado nuevo | huella coincide ⇒ **apenda** eventos, replaya referencia, `unlink P` | evento presente ⇒ `APPLIED`, sin replay |
| **D. tras eventos, antes de `unlink P`** | `P`, estado, eventos | dedupe por `id`, `unlink P` | `APPLIED`, sin replay |
| **E. tras `unlink P`, antes de `U` APPLIED** | estado+eventos, sin `P` | no-op | `APPLIED` (prueba manda; `estado` durable es caché) ⇒ `PUBLICAR_EFECTO_APLICADO` |
| **F. `P` ilegible** | `P` corrupto | `TransicionPendienteNoResolvible` ⇒ `RECOVERY_REQUIRED`, cero escrituras | no se adjudica |

`clasificar_efecto` **puede** adjudicar sin reparación no autorizada porque `reparar`
pertenece a R0-03 (autorizado, NK9.1) y corre **antes**; el clasificador no escribe. La
única obligación es que el ejecutor físico de dominio **abra su propio `P`** (vía
`GestorTransiciones`), que es exactamente lo que W6 hoy no hace.

---

## 10. No doble autoridad

Usar `GestorTransiciones` **mantiene una única autoridad física** (el `P` de R0-03) **si** el
productor W6 lo invoca y no escribe el estado/evento por su cuenta:

- `U` es autoridad de **orquestación** (qué efecto, en qué orden, con qué prueba).
- `P` es autoridad de **atomicidad física** de la mutación de dominio (estado+referencia+eventos).
- No compiten porque operan en planos distintos y en **secuencia obligatoria**: `reparar P`
  (0.a) → adjudicar → `APPLY` (abre `P`) → `APPLIED`.
- **Riesgo de doble coordinador** solo si W6 escribiera el estado por un primitivo propio y
  el evento por otro: exactamente el defecto que R0-03 corrige. Por eso el ejecutor debe
  delegar **completo** en `GestorTransiciones` y no duplicar pasos.
- Recovery demostrado: la matriz §9/§35 da **una** acción por ventana. No se acepta «funciona»
  sin recovery: la recuperación es `reparar` (R0-03) + `RECOVER_EFFECT` (R1-05).

---

## 11. Replay

Para `DOMAIN_TRANSITION_STATE`, si clasifica `NOT_APPLIED` y es replayable:

- **Función:** `RECOVER_EFFECT` (NK6.1 paso 2a) → `_ejecutar_replay` → `ejecutar_efecto_fisico`
  (W6, la misma función del camino normal). Para dominio, esa función debe delegar en
  `GestorTransiciones`.
- **Argumentos sellados:** `after_state_esperado.valor_esperado_canonico` (estado exacto),
  `prueba.eventos` (envolventes exactas, ids preasignados), `target_fisico`,
  `argumentos_normalizados` (incl. `referencia` para `activo.json`), `writer_family`.
- **Evita recalcular:**
  - **RNG:** se sella en PLAN (`ejecutar_invocacion`/planificador) ⇒ recovery reusa; no re-tira.
  - **event ids:** preasignados por el productor y persistidos en `PruebaEvento` ⇒ no se regeneran.
  - **timestamps:** sellados en el modelo/evento antes del `INTENT` ⇒ no se regeneran.
  - **business decisions:** el plan puro ya decidió rama (impacta/no impacta, no-op/mutación) y
    selló el efecto ⇒ recovery no re-decide.

El kernel lo exige en NK6.1/NK6.2/NK6.3; el mecanismo ya existe y sólo le falta la rama de
dominio en el ejecutor.

---

## 12. Classifier

**El kernel NO especifica un classifier de dominio separado.** Especifica:

- el **discriminador** `after_state_esperado == DOMAIN_TRANSITION_STATE` (NK1.7-bis);
- su **validator/adjudicator** = *«round-trip del modelo (`GestorEstado`) + `sha256`»*;
- la clasificación de la **clase** `EVENT_BACKED` = `clasificar_prueba_evento` (NK5.1/NK1.5-bis);
- el principio *«un observable durable ⇒ una acción»* (N10).

Es decir: **está especificado el material del classifier** (prueba de evento + after-state),
**pero no la combinación exacta** en una cláusula única. Clasificación correcta:

```
clasificar_dominio(e, E, disco):
  prueba := clasificar_prueba_evento(e.prueba, E_estricto)     # APPLIED / NOT_APPLIED / UNDECIDABLE
  si prueba == UNDECIDABLE               -> UNDECIDABLE
  si prueba == NOT_APPLIED               -> NOT_APPLIED       # el estado NO se tocó (R0-03 atómico)
  # prueba == APPLIED: cross-check de integridad del estado
  si ruta ausente / ilegible             -> UNDECIDABLE
  si round-trip(disco) sha256 != after    -> INTEGRITY_ERROR -> RECOVERY_REQUIRED
  -> APPLIED
```

Esto es **backfill de implementación** de un contrato especificado por piezas, **no** un
concepto durable ausente. La única acción de kernel recomendada es **nombrar** la
combinación (ver §27), no crear un tipo/estado nuevo.

---

## 13. Physical executor

**El kernel NO da el algoritmo exacto** del ejecutor de dominio, pero **sí** el contrato:

- writer family `GestorTransiciones` (NK1.7-bis) ⇒ *«¿kernel ya dice cómo ejecutar?»*: dice
  **quién** escribe y que **R0-03 se reutiliza**; la forma de la API la fija el PLAN
  (kernel, banner: *«la forma exacta de las APIs… la fija el PLAN»*).
- el replay *«ejecuta EXACTAMENTE el `replay_envelope`»* (NK6.1 2a) ⇒ el sobre ya porta el
  estado (`valor_esperado_canonico`) y los eventos (`prueba.eventos`).

Por tanto: **W6 underimplementation**, no kernel gap. El hotfix debe añadir
`GestorTransiciones` a `_FAMILIAS_FISICAS` y una rama `EVENT_BACKED`/`DOMAIN_TRANSITION_STATE`
que resuelva el modelo por `ruta` y llame `guardar_ficha`/`guardar_combate`/`guardar_entidad`/
`cambiar_estado_aventura`/`guardar_aventura`, pasando los eventos y la `referencia`.

---

## 14. W6 ownership

PLAN §W6 = **S / N / E / CREATE producers** (ficheros: `persistencia/sesion.py`,
`memoria/narrativa.py`, `estado/coordinador.py`, `estado/eventos.py`). **No** incluye
`GestorTransiciones` ni el productor de dominio. La tabla del mapa W6 enumera exactamente
S/N/E/CREATE.

¿Debía `DOMAIN_TRANSITION_STATE` formar parte de W6? **Sí, por kernel**: NK4.1 productor B
(*«el adaptador de una tool mutante (`nucleo/mutaciones.py`) por cada llamada al
conmutador»*) y NK4.7 (*«N suboperaciones, una por llamada»*) lo exigen. El PLAN de W6 lo
omitió (ficheros previstos). Por la regla de precedentes (§15), eso es **una corrección
retroactiva de W6 descubierta en W9 = HOTFIX W6 dentro de R1-05**, no una wave nueva.

---

## 15. Precedente hotfix

Procede el mismo patrón que el hotfix de W3 durante W6/M-02 (`w6/ADJUDICACION-CORRECCION-W6-M-02.md`,
`w5/VERIFICACION-W5-COMMIT-R0-03-ANCHOR.md`): una capa cerrada se corrige de forma **aditiva**
cuando un consumidor posterior demuestra un defecto. Requisitos: (i) prueba de defecto
reproducida; (ii) corrección acotada; (iii) review específico; (iv) suite verde. **No** se usa
como excusa: aquí la arquitectura **no falta** (§2/§40), sólo falta el puente.

---

## 16. W7 representation — `PlanInvocacion` / `ToolInvocationPlan`

**SCHEMA CAPACITY:** general.

- `ToolInvocationPlan.efectos_previstos: list[int]` — cualquier nº de `effect_seq`, heterogéneos
  (el tipo no restringe a N).
- `ToolInvocationPlan.append_tool_call`/`append_tool_result: EfectoPersistido` — sin límite de clase.
- `PruebaEvento.eventos: list[Evento]` — 0..N eventos.
- `ExpectedAfterState` — unión discriminada con `DOMAIN_TRANSITION_STATE`.

**IMPLEMENTATION CAPACITY:** N-only.

- `PlanInvocacion` (PLAN, no kernel) sólo `entradas_n: tuple[EntradaNarrativa,...]` + `eventos:
  tuple[Evento,...]`; no hay carrier de estado de dominio ni de `referencia`.
- `publicar_invocacion_planificada` **rechaza** `plan.eventos` y limita `len(plan.entradas_n) ≤ 1`.
- `_construir_tool_invocation_plan` inscribe sólo N.

**Respuesta:** el schema admite **0..N efectos heterogéneos**; la implementación **no**.
Generalizar es W7.

---

## 17. W7 known D-W7-02

Sí. `w7/MAPA-NORMATIVO-W7.md §3` y `w7/ADJUDICACION-RESCOPE-F-W7-02-W9.md` congelan:
*«a lo sumo **un** efecto de dominio `APPEND_BACKED` (N) por invocación… Más de uno, o un
`Evento` de dominio, exigiría sellar offsets encadenados y se difiere a W8/W9.»*

**D-W9-03 es la materialización tardía de esa limitación conocida**: lo que W7 difirió
explícitamente. No es un descubrimiento nuevo; es una deuda declarada que W9 no pudo cerrar
por no existir el puente W6. La adjudicación correcta es **HOTFIX W6 + GENERALIZACIÓN W7**,
no reescritura arquitectónica.

---

## 18. `publicar_invocacion_planificada` — guard temporal, no requisito

El código:

```python
if plan.eventos:
    raise ErrorPlanificacionUnidad("W7 sólo planifica efectos de dominio APPEND_BACKED sobre N…")
if len(plan.entradas_n) > 1:
    raise ErrorPlanificacionUnidad("W7 soporta a lo sumo UN efecto de dominio APPEND_BACKED…")
```

**Es guard temporal de implementación**, no requisito normativo: el kernel exige lo
contrario (NK4.7-bis: *«TODOS sus effects determinables»*; kernel:2543: dominio =
`EVENT_BACKED`). Extensión mínima: aceptar `plan.dominios` (0..N) + `plan.eventos` y construir,
por cada uno, una subop/efecto con su `effect_seq`, prueba y sobre; conservar la guarda de
**prefijo futuro** sólo para `S` (no para streams distintos).

---

## 19. `_mismo_plan_semantico` — semántica necesaria para idempotencia

Debe comparar, para un plan de dominio general:

- `tool`, `args_canonicos`, `mutante`, `ok`, `resultado`, `timestamp`, `model_tool_call_id`;
- **el contenido de los efectos ya enclavados**, no su cardinalidad N:
  - `S.tool_call` bytes canónicos (ya se hace);
  - **cada efecto de dominio por clase**: para `DOMAIN_TRANSITION_STATE`, comparar
    `ruta`, `writer_family`, `valor_esperado_canonico` (o su sha256) y los **eventos**
    (ids + carga) contra `PruebaEvento`; para `APPEND_BACKED` N, bytes (ya se hace); para
    `EVENT_BACKED` de sólo evento, eventos.
- El filtro actual `len(existente.efectos_previstos) == len(plan.entradas_n)` es **N-only** y
  debe pasar a comparar la **lista completa de efectos previstos**.

---

## 20. `_batch_completo`

**Ya es general.** Deriva la completitud de:

```python
seqs = {plan.effect_seq_base, *plan.efectos_previstos, plan.tool_result_effect_seq}
if any(estados.get(seq) != "APPLIED" for seq in seqs): return False
```

No asume N. Con un plan de dominio que ponga los `effect_seq` de sus efectos en
`efectos_previstos`, `_batch_completo` funciona **sin cambios**. El modelo actual **sí lo
permite**; el único cambio es que la construcción del plan llene `efectos_previstos` con
todos los efectos (N + dominio + evento).

---

## 21. Tool inventory real — 41 mutantes por semántica (counts exactos)

Verificado contra el registro productivo (`INVENTARIO-TOOLS-W9.md`, 61 PUBLIC: 45 mutating +
16 read-only; 4 con planner W7). Categorías **disjuntas** de las 41 sin routing:

| categoría | descripción | tools | count |
|---|---|---|---|
| **A. sólo EVENT, sin estado** | RNG + evento sin mutación de estado | `dados.tirar` | **1** |
| **B. DOMAIN_TRANSITION_STATE** | escritura de estado de dominio + eventos, vía `GestorTransiciones` | `ficha.actualizar`, `ficha.guardar`; `hp_xp.aplicar_curacion`, `hp_xp.aplicar_daño`, `hp_xp.aplicar_descanso`, `hp_xp.estabilizar_personaje`, `hp_xp.otorgar_xp`, `hp_xp.tirar_salvacion_muerte`; `inventario.añadir`, `inventario.desequipar`, `inventario.equipar`, `inventario.quitar`, `inventario.usar_consumible_curacion`; `condiciones.aplicar_condicion`, `condiciones.retirar_condicion`; `entidad.guardar_pnj`, `entidad.guardar_lugar`, `entidad.guardar_pista`, `entidad.guardar_objetivo`, `entidad.guardar_frente`; `combate.atacar_enemigo`, `combate.atacar_personaje`, `combate.avanzar_turno`, `combate.añadir_enemigo`, `combate.daño_enemigo`, `combate.iniciar`, `combate.proponer_reaccion`, `combate.registrar_accion_turno`, `combate.resolver_reaccion`, `combate.terminar`, `combate.tirar_iniciativa`; `aventura.archivar`, `aventura.crear`, `aventura.pausar`, `aventura.seleccionar` | **35** |
| **C. APPEND narrativa/session** | append a `N` (sin estado de dominio) | `narrativa.registrar`, `resumen.entradas`, `resumen.texto`, `sesion.cerrar`, `sesion.cerrar_texto` | **5** |
| **D. CREATE** | creación de artefacto nuevo (`CREATE_BACKED`) | — (la creación de sesión ya es W6) | **0** |
| **E. combinación** | dentro de B, con `referencia` y/o multi-evento | `combate.iniciar`, `combate.terminar` (referencia `activo.json`), `inventario.usar_consumible_curacion` (2 eventos) | (⊂ B) |
| **F. RNG** | atributo transversal, no categoría disjunta | `dados.tirar`, `hp_xp.tirar_salvacion_muerte`, `combate.atacar_enemigo`, `combate.atacar_personaje`, `combate.daño_enemigo`, `combate.tirar_iniciativa`, `inventario.usar_consumible_curacion` | **7 (⊂ A∪B)** |
| **G. secondary LLM** | invoca `ResumidorNarrativo` | `resumen.entradas`, `resumen.texto`, `sesion.cerrar`, `sesion.cerrar_texto` | **4 (⊂ C)** |
| **H. otras** | — | — | **0** |

**Totales:** A 1 + B 35 + C 5 = **41** (disjunto). RNG 7 y LLM 4 son atributos solapados.
**Conclusión §21:** las 41 **no** necesitan lo mismo: 35 necesitan `DOMAIN_TRANSITION_STATE`,
5 necesitan `APPEND_BACKED` a `N`, 1 necesita `EVENT_BACKED` sin estado. Las 4 con LLM y las 7
con RNG requieren sellado en PLAN (§28/§29).

---

## 22. Familia ficha

`ficha.actualizar`/`ficha.guardar`: input (id + campos), estado leído (Ficha), cálculo puro
(aplicar cambios → nueva Ficha), writer final `MutadorFicha` → `GestorTransiciones.guardar_ficha`,
evento (`ficha_actualizada`/`ficha_guardada`), result (`ficha.model_dump()`).

**Planner puro viable sin cambio de comportamiento:** sí. Leer la Ficha (snapshot), construir
la Ficha nueva y el `Evento` con `id`/`timestamp` derivados del plan, sellar
`valor_esperado_canonico` y `bytes` del evento; la aplicación delega en `GestorTransiciones`.
No hay RNG ni LLM en `ficha.*`.

---

## 23. HP / XP

`hp_xp.*` escriben la `Ficha` con 1..N eventos. Casos:

- **multi-evento:** daño letal puede narrar `daño_aplicado` + `personaje_caido` (varios);
  descanso puede registrar evento suelto sin mutación (`registrar_evento`, §hp_xp.py:734);
- **clamps:** `max(0, hp - daño)`; `min(hp_max, hp + curación)` — cálculo puro;
- **nivel/XP:** `otorgar_xp` recalcula y puede subir nivel (eventos múltiples);
- **descanso:** mutación (HP) + posible evento sin mutación; bifurcación conservable;
- **RNG:** `tirar_salvacion_muerte` (`tirar("1d20", semilla=…)`) — sellar el resultado en PLAN.

**Planner puro viable:** sí; el RNG de `tirar_salvacion_muerte` se consume en PLAN y se sella
(como ya hace W7 con `tirada_habilidad`), recovery no re-tira.

---

## 24. Inventario

`usar_consumible_curacion`: **1 state write (Ficha) + 2 eventos** (`eventos_extra`). Debe ser
representable **exactamente**:

- una subop `EVENT_BACKED` con `after_state = DOMAIN_TRANSITION_STATE` (Ficha nueva) y
  `prueba = PruebaEvento(eventos=[e1, e2])`;
- `evento_id = e1.id` (NK1.5-bis regla 2);
- replay = `GestorTransiciones.guardar_ficha(ficha_nueva, [e1,e2])`.

**Sí es representable.** El blocker preciso **no es el schema**, es doble:
(i) `publicar_invocacion_planificada` **rechaza** `plan.eventos` (y no tiene carrier de
estado de dominio); (ii) `ejecutar_efecto_fisico` **rechaza** `GestorTransiciones`. Ambos son
W7/W6, no arquitectura.

---

## 25. Condiciones

`condiciones.aplicar_condicion`/`retirar_condicion`: si ya existe el equivalente ⇒ **no-op
idempotente sin evento** (`condiciones.py:283,356`, *«no-op idempotente… no persisten ni
generan eventos»*); si muta ⇒ Ficha + evento.

**Planner debe preservar la bifurcación:** para el no-op, `PlanInvocacion.mutante == False`
(`entradas_n == () and eventos == ()`), sin efecto durable; para la mutación, un efecto de
dominio con su evento. La bifurcación ya está en la lógica pura (comparar equivalentes), así
que se conserva sin cambio de comportamiento.

---

## 26. Combate (mayor riesgo)

Inventario por tool (una invocación puede tocar 1–2 estados):

| tool | estado combate | ficha | referencia `activo.json` | eventos | RNG |
|---|---|---|---|---|---|
| `combate.iniciar` | ✅ | — | `marcar` | ≥1 | — |
| `combate.terminar` | ✅ | — | `limpiar` | ≥1 | — |
| `combate.añadir_enemigo` | ✅ | — | — | ≥1 | — |
| `combate.avanzar_turno` | ✅ | — | — | ≥1 | — |
| `combate.registrar_accion_turno` | ✅ | — | — | ≥1 | — |
| `combate.daño_enemigo` | ✅ | — | — | ≥1 | ✅ (daño) |
| `combate.tirar_iniciativa` | ✅ | — | — | ≥1 | ✅ |
| `combate.atacar_enemigo` | ✅ (si procede) | ✅ (si procede) | — | ≥1 | ✅ |
| `combate.atacar_personaje` | — | ✅ si impacta / sólo evento si falla | — | ≥1 | ✅ |
| `combate.proponer_reaccion` | ✅ | — | — | ≥1 | — |
| `combate.resolver_reaccion` | ✅ | — | — | ≥1 | ✅ |

**Efectos por tool:** típicamente **1** subop (combate o ficha), con `referencia` en
`iniciar`/`terminar` y multi-evento posible. El caso `atacar_*` demuestra la **bifurcación
hit/miss** y el **RNG**, ambos sellables en PLAN.

**No simplificar:** un combate real puede, en el futuro, tocar combate **y** ficha en la
misma invocación. El schema lo permite (`efectos_previstos: list[int]`); la implementación
debe generalizarse a **0..N** efectos por invocación (§37).

---

## 27. Entidades

`entidad.guardar_pnj/lugar/pista/objetivo/frente` → `MutadorEntidad` → `GuardarEntidad`
(`METODO_DE_ENTIDAD`) → `GestorTransiciones.guardar_entidad(campaña, tipo, ruta, eventos, entidad)`.

- **writer físico:** `GestorTransiciones.guardar_entidad`.
- **after_state:** el agregado `entidades/<tipo>.json` canónico (lista de entidades).
- **target:** `agregado` dentro de `campañas/<c>/`.
- Representable como subop `EVENT_BACKED` + `DOMAIN_TRANSITION_STATE`.

---

## 28. Resumen / secondary LLM (tratamiento explícito, no escondido)

`resumen.entradas`/`resumen.texto` y `sesion.cerrar`/`sesion.cerrar_texto` invocan
`ResumidorNarrativo` (`memoria/resumen.py`) y escriben entradas `N`. Son **mutantes** y su
resultado depende de un **LLM secundario**.

Preguntas:

- **¿la llamada LLM es parte del efecto externo?** No: la inferencia es cómputo, no mutación.
  La mutación es el append a `N`.
- **¿el resultado debe sellarse antes del plan durable?** Sí: el `tool_result_canonico` y los
  **bytes canónicos de la entrada `N`** deben conocerse antes del `INTENT` (NK4.7-bis regla 4/5).
  Eso obliga a invocar el resumidor **al planificar**.
- **¿existe autoridad normativa para una inferencia secundaria durante planificación?**
  **Parcial.** NK4.7-bis regla 5 dice *«PURA (PLAN ≠ APPLY)… sin aplicar la mutación»*; el
  paréntesis equipara «pura» con «no aplica mutación». Consumir un LLM y sellar su salida **no
  aplica** la mutación; es análogo a consumir RNG, que W7 ya sella en PLAN. La regla 8 exige
  **STOP** sólo si la tool **no puede separarse** en PLAN→APPLY **sin cambiar comportamiento**:
  aquí **sí puede** (inferencia + sellado; la aplicación escribe los bytes sellados).
- **¿puede moverse fuera del planner sin cambiar semántica?** Sí, con una frontera explícita:
  el resumidor se ejecuta en PLAN y su salida entra en `tool_result_canonico` y en
  `entradas_n`; APPLY/recovery no vuelven a llamarlo.

**Conclusión:** **no es un gap arquitectónico de representación** (la entrada `N` es
`APPEND_BACKED` REPLAYABLE, ya soportada). Es una **clarificación** de que el PLAN puede
consumir una inferencia y debe sellarla (y un caso de test que pruebe «0 llamadas LLM en
replay»). Si el revisor exige que «pura» signifique estrictamente determinista, entonces la
cláusula debe enmendarse; hoy el texto admite la lectura «compute + seal, no apply», que es
la que ya se aplicó a RNG.

---

## 29. RNG

Para tools mutantes con azar (`dados.tirar`, `hp_xp.tirar_salvacion_muerte`,
`combate.atacar_*`, `combate.tirar_iniciativa`, `inventario.usar_consumible_curacion`):

- El kernel permite **sellar el resultado aleatorio antes del plan durable**: `PlanInvocacion`
  ya lleva `tool_result_canonico` y W7 sella `tirada_habilidad` (verificado en W9
  `test_bu…`/`test_tool_planning`). El punto exacto: **PLAN puro consume el RNG y sella
  `dados`/`total`/semilla en el evento y el resultado; APPLY/recovery reusan**.
- **Owner:** el planificador puro de la tool (W7), que recibe `ContextoPlanificacion` y
  produce `PlanInvocacion`; la semilla/resultado se persisten en `PruebaEvento`/argumentos.
- No hay gap: el kernel no exige RNG determinista, exige que la **re-ejecución** sea
  determinista, y el sellado lo garantiza.

---

## 30. Pure plan

Adjudicación de lecturas permitidas (no confundir *pure planner* con *business computation
que lee un snapshot*):

| lectura | ¿permitida en PLAN? | cita |
|---|---|---|
| estado in-memory / snapshot del gestor | **sí** (lectura) | NK4.7-bis regla 5 (*«extraer/refactorizar la lógica existente»*); W7 lee `GestorEstado` para la ficha |
| snapshot durable (`M`/`U`) | **sí** (lectura) | el plan es JOIN de la unidad vigente; `ContextoPlanificacion` es read-only |
| filesystem read | **sí** (lectura determinista, p. ej. ficha) | íd.; el planner de W7 lee la Ficha |
| LLM secundario | **sí, si se sella** (cómputo, no mutación) | NK4.7-bis reglas 5/8; análogo a RNG (§28/§29) |
| RNG | **sí, si se sella** | íd.; W7 lo hace |
| clock | **no** para identidad; el `timestamp` se deriva del contexto, no del reloj | NK4.7-ter (`invocation_id`/`batch_id` = `uuid5`); `ContextoPlanificacion.timestamp` determinista |

**Prohibido:** aplicar la mutación, escribir disco, usar reloj para identidad, o dejar el
resultado sin sellar (rompería recovery determinista).

---

## 31. Target physical

Para cada familia de dominio, `ReplayEnvelope.target_fisico` **ya identifica el fichero
correcto** resolviendo por el layout real (NK1.5-ter):

- ficha: `campañas/<c>/fichas/<id>.json` (`kind: fichero_por_id`);
- combate: `campañas/<c>/combates/<id>.json` (`fichero_por_id`) + referencia
  `campañas/<c>/combates/activo.json` en `artefactos`/`argumentos_normalizados`;
- entidad: `campañas/<c>/entidades/<tipo>.json` (`agregado`);
- aventura: `campañas/<c>/aventuras/<id>/meta.json`.

**Es suficiente para adjudicar sin heurística** *si* el `after_state`/`ruta` y el target
coinciden (binding prueba↔sobre, NK1.5-ter). El **modelo/writer-method** se resuelve por
`ruta` (determinista, no heurística de adjudicación). El `referencia` debe viajar en
`argumentos_normalizados` (representable, no hoy construido).

---

## 32. Before state

¿Existe prueba de que la transición se aplica sobre el predecessor correcto? **No en el
schema**: ni `EfectoPersistido` ni `ExpectedAfterState` portan el estado *antes*. Pero:

- el modelo de fallo de R1-05 es **S1 (monoproceso)** (NK0.3); no hay escritor ajeno
  concurrente entre PLAN y APPLY;
- el estado antes **es** el leído por la tool al planificar (snapshot), y el after se computa
  de él;
- ante un disco inesperado tras crash, la secuencia es `reparar P` (0.a) → adjudicar por
  evento (R0-03 asegura coherencia estado+evento) → `APPLIED`/`NOT_APPLIED`; **no** hay
  sobrescritura silenciosa de un estado ajeno porque R0-03 no re-escribe si la huella no casa
  (§4/§9) y el `APPLIED` decide por la prueba.

**Kernel:** sí cubre la propiedad **bajo S1** vía R0-03 (`P` + huella) + event proof. **No**
representa un `before_state` explícito, y **no es load-bearing** mientras no haya
multi-proceso (fuera de R1-05). Si en el futuro se habilita concurrencia, haría falta una
precondición; hoy no.

---

## 33. After state / event coherence

**¿`ExpectedAfterState` permite verificar el estado físico exacto?** Sí:
`valor_esperado_canonico` es el contenido exacto (mismo serializer del conmutador,
`model_dump_json(indent=2)`) y `ruta`; el validator *«round-trip + sha256»* lo comprueba.
Para `E`/`S`/`N` el after-state es un prefijo (`SESSION_PREFIX`/`NARRATIVA_PREFIX`) con
`byte_offset` + `prefix_sha256`; para dominio es el contenido canónico.

**Coherencia evento↔estado** (transición APPLIED con evento ausente, o evento presente con
estado viejo):

- **evento ausente** (con `E` estricto y `P` reparado/inexistente) ⇒ `NOT_APPLIED` ⇒ replay;
- **evento presente + estado viejo**: sólo posible si R0-03 quedó a medias **sin `P`** (no
  ocurre: R0-03 escribe `P` antes del estado) o si un writer ajeno tocó el estado (S1 lo
  excluye) ⇒ defensa `INTEGRITY_ERROR` vía after-state;
- **puede usar el `P` de R0-03 para recovery**: sí, `reparar` es el paso 0.a.

**Respuesta determinista:** sí con la combinación de §12. La única pieza no *nombrada* por el
kernel es la combinación (evento + after-state), que se clarifica §27/§12.

---

## 34. Crash matrix mínima (sin W13; razonada, no ejecutada)

Fases del efecto de dominio (con `U` INTENT durable ya inscrito):

| # | ventana | `reparar` | observación `clasificar_efecto` | acción normativa |
|---|---|---|---|---|
| 1 | before `P` | no-op | evento ausente | `NOT_APPLIED` ⇒ replay exacto |
| 2 | `P` escrito, estado no | descarta `P` (huella) | evento ausente | `NOT_APPLIED` ⇒ replay |
| 3 | estado escrito, evento #1 no | huella OK ⇒ apenda | evento ausente | `APPLIED` (post-reparación) |
| 4 | evento #1, evento #2 no | huella OK ⇒ apenda ambos/dedupe | `PruebaEvento` parcial = `UNDECIDABLE` **antes** de reparar; tras reparar = todos presentes | `APPLIED` |
| 5 | eventos completos, `P` no | dedupe + `unlink P` | todos presentes | `APPLIED` |
| 6 | `P` borrado, `U` INTENT | no-op | todos presentes | `PUBLICAR_EFECTO_APLICADO` |
| 7 | `U` APPLIED | no-op | todos presentes | no replay (N15) |

**Subconjunto propio de eventos sin `P`** (no producido por R0-03, pero observable si un
tercero truncara): `UNDECIDABLE` (NK1.5-bis regla 5) ⇒ `RECOVERY_REQUIRED`, cero
escrituras. Cada ventana produce **una** acción (N10).

---

## 35. Domain effect identity

La identidad del efecto de dominio **es la del dueño** (`subop_id ==
replay_envelope.identidad`, N18) y el orden **es `effect_seq`** (NK1.5-bis-2). **No se
introduce una segunda identidad.** El `effect_seq` es global a `U` (operaciones +
suboperaciones), contiguo desde 0, y `effects_enrolled` lo cuenta; el evento tiene su `id`
propio (preasignado y sellado en `PruebaEvento`), pero eso es identidad **del evento**, no
del efecto. El plan referencia los efectos por `efectos_previstos: list[int]` (seqs), nunca
por una identidad paralela.

---

## 36. Multi-effect invocation

Caso real: una invocación que necesita

```
S.tool_call  +  domain transition (Ficha)  +  event(s)  +  N append  +  S.tool_result
```

**¿`ToolInvocationPlan` actual puede expresarlo?** **Sí (schema)**; **no (implementación)**.

- Schema: `efectos_previstos: list[int]` soporta N seqs; `append_tool_call`/`append_tool_result`
  son dos `EfectoPersistido`; las subops/ops portan el resto.
- Implementación: `publicar_invocacion_planificada` rechaza `plan.eventos`, limita N a 1 y no
  inscribe estados de dominio; `_construir_tool_invocation_plan` sólo N.

**Ejemplo concreto:** `combate.atacar_personaje` con impacto + `narrativa.registrar` en el
mismo turno → dos invocaciones; o una tool que muta Ficha + N. El plan debe inscribir ambos
efectos con sus `effect_seq` y clases.

---

## 37. Tool result recipe

**¿`tool_result_canonico` puede sellarse sin ejecutar físicamente la mutación?** Depende de
familia:

| familia | ¿calculable antes del efecto? | notas |
|---|---|---|
| ficha/hp_xp/inventario/condiciones/entidades/aventura | **sí** | el resultado es el modelo nuevo (`model_dump`); cálculo puro desde snapshot |
| combate | **sí** | resultado = estado del combate + tiradas selladas |
| `dados.tirar` | **sí** | resultado = tirada; RNG sellado en PLAN |
| `narrativa.registrar` | **sí** | resultado = `EntradaNarrativa` construida con id/timestamp deterministas |
| `resumen.*` / `sesion.cerrar*` | **sí, con inferencia en PLAN** | el resumidor se invoca en PLAN y su salida se sella (§28) |

Ninguna familia depende de un side effect **posterior** no calculable: en todas el resultado
es determinista dados args + snapshot + RNG/LLM sellados. No hace falta refactor puro
imposible; hace falta **extraer** el cálculo (W7/W9).

---

## 38. Ownership matrix

| concepto | kernel | schema | código | wave owner original | corrección |
|---|---|---|---|---|---|
| `DOMAIN_TRANSITION_STATE` schema | ✅ NK1.7-bis | ✅ | n/a | W1a | — |
| physical writer (`GestorTransiciones`) | ✅ NK1.7-bis/NK0.6 | ✅ | ⚠️ rechazado | **W6** | **HOTFIX W6** |
| classifier de dominio | ✅ por piezas (NK5.1 + after-state) | ✅ | ⚠️ no consume `after_state` | **W3/W6?** | **HOTFIX W6** (nombra combinación) |
| replay de dominio | ✅ NK6.1 2a | ✅ | ⚠️ rechaza familia | **W6** | **HOTFIX W6** |
| `PlanInvocacion` representation | ✅ NK4.7-bis | ✅ (`efectos_previstos`) | ⚠️ N-only | **W7** | **GENERALIZAR W7** |
| publication (`publicar_invocacion_planificada`) | ✅ NK4.7-bis | — | ⚠️ rechaza `eventos`/>1 N | **W7** | **GENERALIZAR W7** |
| `_mismo_plan_semantico` | ✅ | — | ⚠️ N-only | **W7** | **GENERALIZAR W7** |
| `_batch_completo` | ✅ F-08 | — | ✅ genérico | W9/F-08 | — |
| tool planners per family | ✅ NK4.7-bis/quater | — | ⚠️ 41 sin routing | **W9** | **PLANNERS W9** |
| RNG sealing | ✅ implícito | — | ✅ W7 (N) | W7 | extender a dominio |
| secondary LLM sealing | ⚠️ implícito (regla 5/8) | — | ⚠️ no tratado | W9 | **CLARIFICAR + planner** |

---

## 39. Exact missing pieces (enumeración precisa)

1. **W6 — familia física ausente.** `_FAMILIAS_FISICAS` (`coordinador.py:236-244`) no incluye
   `GestorTransiciones`; `ejecutar_efecto_fisico` (`:245-340`) sólo S/N/E/CREATE. Sonda
   reproducida: `REJECTED: familia de writer desconocida 'GestorTransiciones'`.
2. **W6 — rama de ejecución de dominio.** No existe el paso que reconstruye el modelo desde
   `after_state.valor_esperado_canonico` y llama `GestorTransiciones.guardar_*` con
   `prueba.eventos` + referencia.
3. **W6/W3 — adjudicación de dominio.** `clasificar_efecto` (`:3030-3096`) para `EVENT_BACKED`
   sólo llama `_clasificar_evento` (eventos); no consulta `after_state`.
4. **W7 — carrier de efecto de dominio.** `PlanInvocacion` no tiene campo de estado de dominio
   ni de `referencia`; `_construir_tool_invocation_plan` sólo N.
5. **W7 — guard temporal.** `publicar_invocacion_planificada` rechaza `plan.eventos` y
   `len(plan.entradas_n) > 1`.
6. **W7 — igualdad semántica.** `_mismo_plan_semantico` compara cardinalidad N.
7. **W9 — planificadores.** 35 mutantes de dominio sin planner/routing (fail-closed actual).
8. **W9 — LLM secundario.** `resumen.*`/`sesion.cerrar*` sin planner que selle la inferencia.
9. **Clarificación kernel (menor).** Nombrar que el `after_state` de dominio se consume en la
   adjudicación como oráculo de integridad junto a la prueba de evento.

---

## 40. Minimal remediation (SIN implementar)

**HOTFIX-W6 (`estado/coordinador.py`, `estado/eventos.py` si aplica):**

- añadir `"GestorTransiciones"` al vocabulario físico;
- rama `EVENT_BACKED`/`DOMAIN_TRANSITION_STATE` en `ejecutar_efecto_fisico`: resolver el
  modelo por `ruta`, llamar el writer R0-03 correspondiente con `prueba.eventos` y la
  `referencia` de `argumentos_normalizados` (deja su propio `P`);
- extender la adjudicación `EVENT_BACKED`: evento + cross-check `after_state`/sha256;
- **no** tocar R0-03 (`transicion.py`) salvo, si hiciera falta, un método de escritura por
  texto; preferible reutilizar `guardar_ficha`/`guardar_combate`/`guardar_entidad`/
  `cambiar_estado_aventura`/`guardar_aventura`.

**GENERALIZACIÓN-W7 (`estado/planificacion.py`, `estado/coordinador.py`):**

- añadir a `PlanInvocacion` un carrier de transición de dominio (modelo/ruta/eventos/referencia);
- `publicar_invocacion_planificada`: aceptar 0..N efectos heterogéneos; inscribir
  `DOMAIN_TRANSITION_STATE` y `EVENT_BACKED` con su `PruebaEvento`; conservar la guarda de
  prefijo futuro **sólo** para `S`;
- `_construir_tool_invocation_plan`: `efectos_previstos` = todos los efectos (call + dominio +
  result);
- `_mismo_plan_semantico`: comparar contenido de todos los efectos, no cardinalidad N;
- `_batch_completo`: sin cambio.

**W9 (planners/routing):** extraer PLAN para las 35 mutantes de dominio (por familia:
ficha/hp_xp/inventario/condiciones/entidades/combate/aventura), los 5 APPEND a `N`
(incl. `dados.tirar` EVENT), y sellar RNG/LLM; conectar al `TurnoDurable`; retirar el
`Mutador*.guardar_*` directo del path con `M` v2 (mantenerlo legacy sin `M`).

**Tests/reviews:** ver §41.

---

## 41. Files/tests affected

**Producto (previsto):** `src/dm_agent/estado/coordinador.py` (W6+W7),
`src/dm_agent/estado/planificacion.py` (W7), `src/dm_agent/herramientas/planificadores.py`
(nuevos planners), `src/dm_agent/herramientas/planificadores_lectura.py` (referencia),
`src/dm_agent/nucleo/mutaciones.py` (seam del path durable), tools de familia (extracción
pura), `src/dm_agent/nucleo/turno_durable.py` (routing).

**Tests previstos:** round-trip/schema de dominio; ejecutor+clasificador por familia
(APPLIED/NOT_APPLIED/UNDECIDABLE/INTEGRITY_ERROR); crash harness con `P` en cada ventana
(§34); multi-evento (`usar_consumible_curacion`); no-op `condiciones`; RNG sellado
(replay sin re-tirar); LLM sellado (replay con 0 llamadas); multi-efecto por invocación;
`_mismo_plan_semantico` generalizado; E2E de routing de las 45 mutantes.

**Reviews:** el hotfix W6 y la generalización W7 requieren review específico (patrón §15) +
review W9 de routing, con matriz de sensibilidad (mutar el ejecutor/clasificador/guard y
poner rojo el test correspondiente).

---

## 42. 19-wave confirmation

19 waves exactas; **0 W9-bis**; la corrección retroactiva a W6/W7 es **HOTFIX dentro de
R1-05**, no wave nueva. `W8b → W9 → W10` intacto. `F-08` intacta.

---

## 43. F-08 impact

**0 cambios necesarios.** `tool_batches`/identidad/`effect_seq`/`validar_U`/`version_schema`/
recovery multi-batch no se tocan. `_batch_completo` ya es genérico y absorbe los efectos de
dominio sin cambio. No hay finding de incompatibilidad F-08.

---

## 44. Critical / Moderate

- **Critical:** 0 nuevos. D-W9-03 es real como *bloqueo de cierre de W9*, pero su naturaleza
  es backfill, no defecto de kernel.
- **Moderate:** 1 — la **clarificación de adjudicación de dominio** (§12/§33): el kernel
  declara el `after_state` como oráculo pero NK5.1 no lo consume; el implementador debe
  fijar la combinación. No bloquea la implementación pero debe quedar por escrito.
- **Minor:** el `referencia` de `activo.json` debe viajar en `argumentos_normalizados`
  (representable hoy, no construido).

---

## 45. Final recommendation

Implementar como **HOTFIX W6 + GENERALIZACIÓN W7 + W9 planners**, con un micro-commit de
clarificación de la adjudicación de dominio (kernel o, preferible, una nota normativa en el
PLAN apoyada en NK1.7/NK1.5-quater), sin abrir wave nueva ni W9-bis.
**D-W9-03 NO es un hueco arquitectónico**: es la materialización tardía de la limitación
conocida de W7 (D-W7-02) y de la omisión de productor de dominio en W6, ambas cubiertas por
el kernel. El modelo durable **ya puede representar** la transición de dominio; falta el
puente.

```
D-W9-03 ARCH REVIEW:
IMPLEMENTATION BACKFILL

KERNEL SUFFICIENT
DURABLE MODEL SUFFICIENT
DOMAIN_TRANSITION_STATE YA ES REPRESENTABLE
R0-03 WRITER REUSABLE
W6 HOTFIX REQUIRED
W7 GENERALIZATION REQUIRED
W9 TOOL PLANNERS REQUIRED
NO NEW WAVE
NO W9-bis
F-08 INTACT
LISTO PARA PROMPT DE IMPLEMENTACIÓN DIRIGIDA

Y PARA.
```

---

## Anexo A — citas kernel load-bearing

- **NK0.5**: `P` = `transicion_pendiente.json`, *«una mutación de dominio de bajo nivel (una
  transición del conmutador)»*, dueño `GestorTransiciones (R0-03, sin cambios de protocolo)`.
- **NK0.6**: *«Cada transición de dominio sigue abriendo su propio `P` con su huella y su
  `unlink`; `U` no participa de `_abrir`/`_commit`/`_cerrar`.»*
- **NK1.7-bis**: fila `GestorTransiciones` → `fichero_por_id` → `DOMAIN_TRANSITION_STATE` →
  valor = modelo de dominio canónico → validator = *«round-trip del modelo (`GestorEstado`) +
  `sha256`»*.
- **NK4.1**: productor B = *«el adaptador de una tool mutante (`nucleo/mutaciones.py`) por
  cada llamada al conmutador»*.
- **NK4.7**: *«N `Suboperacion`, una por llamada»*; *«cada subop se publica completa… antes de
  entregar el lote al conmutador»*.
- **NK4.7-quater**: *«Toda escritura real (a `S`, `N`, `E` o estado de dominio) debe aparecer
  como `EfectoPersistido` preinscrito… Un writer directo oculto… no está permitido.»*
- **kernel:2543**: *«cada transición de dominio es subop `EVENT_BACKED`»*.
- **NK5.1**: clasificador `EVENT_BACKED` agregado (`clasificar_prueba_evento`); *«Lo que no es
  append ni crear ni evento es reescritura atómica… `combates/activo.json`… va dentro de una
  suboperación `EVENT_BACKED` por la `referencia` del pendiente»*.
- **NK1.5-bis**: `PruebaEvento` lista ≥1, ids únicos; todos/ninguno/subconjunto ⇒
  APPLIED/NOT_APPLIED/UNDECIDABLE.
- **NK6.1/NK6.3**: recovery adjudica primero, replay exacto, no replay del residuo.
- **NK8.3/NK11.2-bis**: `reparar_transiciones` **siempre primero**.

## Anexo B — sondas ejecutadas (read-only)

1. `AfterStateDomainTransition` + `EfectoPersistido(EVENT_BACKED, writer=GestorTransiciones)`
   → **valida** ⇒ `clase= EVENT_BACKED writer= GestorTransiciones after= DOMAIN_TRANSITION_STATE`.
2. `ejecutar_efecto_fisico` sobre ese efecto → **`ErrorProductorUnidad: familia de writer
   desconocida 'GestorTransiciones' (fail-closed)`**.
3. `publicar_invocacion_planificada` (lectura) → `raise` si `plan.eventos` o `len(entradas_n) > 1`.
4. `_batch_completo` (lectura) → genérico sobre `efectos_previstos`.

Ninguna sonda escribió en el repo; HEAD sin cambios.
