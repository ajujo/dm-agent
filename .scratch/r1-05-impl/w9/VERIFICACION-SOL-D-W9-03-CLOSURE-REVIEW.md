# VERIFICACIÓN — R1-05 D-W9-03 — CLOSURE REVIEW (SOL)

> Rol: **reviewer adversarial final**, READ-ONLY.
> Modelo solicitado: GPT-5.6 Sol (thinking high, contexto fresco, sin fallback).
> HEAD verificado: `9c68eee909dadd4765f325e657ff3f1604eadb29`.
> Este documento **no** edita producto/tests/kernel/PLAN, **no** corrige findings, **no**
> commitea, **no** continúa W9/W10. Responde sólo a: *¿puede cerrarse D-W9-03 de verdad?*
> Autoridad previa leída íntegra: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md`,
> PLAN `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`, y
> `.scratch/r1-05-impl/w9/VERIFICACION-SOL-D-W9-03-DOMAIN-TRANSITION-ARCH-REVIEW.md`
> (+ `MAPA-D-W9-03-IMPLEMENTATION-BACKFILL.md`, `HOTFIX-W6-DOMAIN-TRANSITION.md`,
> `GENERALIZACION-W7-EFECTOS-TOOL.md`, `SENSIBILIDAD-D-W9-03.md`, `CIERRE-D-W9-03.md`,
> `INVENTARIO-TOOLS-W9.md`).

---

## 0. RAW VERDICT

```
R1-05 D-W9-03 CLOSURE REVIEW: NO APROBADO — ROJO

0 Critical
1 Moderate  (D-W9-03-F1: `appends_diferidos`, representación durable nueva fuera de
             `validar_U` y fuera del contrato normativo kernel/PLAN)

DOMAIN_TRANSITION_STATE ejecutable/recoverable ......... SÍ
GestorTransiciones único writer ........................ SÍ
EVENT+AFTER_STATE adjudicación ......................... SÍ
multi-event ............................................ SÍ
0..N efectos ........................................... SÍ
no-future-prefix preservado ............................ SÍ
appends_diferidos adjudicado ........................... PARCIAL — campo durable no validado
validar_U cubre toda nueva representación durable ...... NO  ← bloqueo de cierre
_mismo_plan_semantico completo ......................... SÍ (con matiz)
_batch_completo completo ............................... SÍ (depende de `efectos_previstos`)
recovery completo ...................................... SÍ
PUBLIC unsupported = 0 ................................. SÍ
planner purity ......................................... SÍ (con matiz de alcance AST)
RNG no reroll .......................................... SÍ
secondary LLM no recall ................................ SÍ
legacy mutating fallback = 0 ........................... SÍ
F-08 intacta ........................................... SÍ
19 waves / 0 W9-bis .................................... SÍ
```

La aprobación exige **0 Critical y 0 Moderate**. Con 1 Moderate reproducible, D-W9-03 **no
puede cerrarse** tal cual. No es una corrección de producto: es adjudicación de contrato
durable + `validar_U`.

---

## 1. PREFLIGHT (evidencia cruda)

```
git rev-parse HEAD            → 9c68eee909dadd4765f325e657ff3f1604eadb29   ✓ exacto
git diff --cached --stat      → vacío (0 staged)                           ✓
git diff --check              → limpio (sin whitespace errors)              ✓
git status --short            → 31 M tracked + untracked (W9/F-08/.scratch) ✓
```

Clasificación de paths modificados (`git diff --stat`):

| bloque | paths | layer |
|---|---|---|
| F-08 | `src/dm_agent/esquemas/unidad.py` (`tool_batches`, `version_schema=2`), `estado/validador_u.py` (`_validar_tool_plans`, versión), `doc/specs/2026-09-2{1,2}-*.md`, `doc/plans/2026-09-23-*` (F-08) | F-08 (congelada) |
| HOTFIX-W6 | `src/dm_agent/estado/coordinador.py` (`_FAMILIAS_FISICAS`, `_transiciones_fisicas`, `_ejecutar_transicion_dominio`, `_cross_check_dominio`, `recover_effect` 0.a), `doc/specs/…kernel…` (nota NK5.1 dominio) | D-W9-03 |
| GENERALIZACIÓN-W7 | `esquemas/unidad.py` (`appends_diferidos`), `estado/planificacion.py` (`TransicionDominio`/`dominios`), `estado/coordinador.py` (publicación 0..N, `_mismo_plan_semantico`, `inscribir_entrada_diferida`) | D-W9-03 |
| PLANNERS-W9 | `herramientas/{ficha,hp_xp,inventario,condiciones,entidades,aventura,combate,dados,narrativa,resumen,sesion,planificadores}.py`, `herramientas/planificadores_dominio.py` (untracked), `planificadores_lectura.py` (untracked) | D-W9-03 |
| W9 loop | `nucleo/bucle.py`, `nucleo/turno_durable.py` (untracked), `memoria/cierre_sesion.py`, `persistencia/sesion.py`, `herramientas/planificadores.py` | D-W9-03 |
| tests | `tests/test_w6_domain_transition.py`, `test_w9_*`, `test_auditoria_writers_directos.py`, `test_kernel_f08_consistency.py`, `test_tool_multi_batch.py`, adaptaciones de `test_tool_*`/`test_turno_pendiente_schema.py` | D-W9-03/F-08 |
| evidence | `.scratch/r1-05-impl/w9/*` (untracked) | reviewer |

**No hay frontera de commit** entre F-08 y D-W9-03 (todo está en un único working tree sin
`git add`). La separación por layer es la que declaran los documentos; el reviewer no puede
auditarla por `git` y la toma como hipótesis de trabajo, no como hecho verificado.

Paths inesperados / ajenos al ticket (ver **Minor M1**): `.claude/`, `.qwen/`, `context.md`,
`gauntlet-overrides.md`, `review-spec.md`, `review-standards.md` en la raíz. No son producto
ni tests; no interfieren con la suite.

---

## 2. DIFF COMPLETO

`git diff` leído íntegro para los 19 ficheros de producto + los tests listados. Además se
leyeron las funciones nuevas completas (`_ejecutar_transicion_dominio`, `construir_efecto_*`,
`publicar_invocacion_planificada`, `inscribir_entrada_diferida`, `reanudar_invocaciones`,
`_batch_completo`, `_mismo_plan_semantico`, `_cross_check_dominio`, `_validar_tool_plans`) y
los planners reales. No se revisaron sólo los ficheros reportados.

---

## 3. HARD FOCUS: `appends_diferidos` — ¿CAMBIO DE SCHEMA DURABLE?

**SÍ.**

`ToolInvocationPlan.appends_diferidos: list[EfectoPersistido]`
(`src/dm_agent/esquemas/unidad.py:771`) vive dentro de `TurnoPendiente.tool_plans`, que se
serializa a `campañas/<c>/turno_pendiente.json` (durable). No es un campo efímero ni de
`PlanInvocacion` (que sí es efímero). Es, literalmente, **estado durable nuevo**. La
formulación «solo campo aditivo» describe la compatibilidad de deserialización, **no**
sustituye la adjudicación: el modelo `U` v2 persistentemente puede portar recetas de append
que antes no existían.

## 4. CONTRATO ARQUITECTÓNICO PREVIO

El arch review previo declaró **DURABLE MODEL SUFFICIENT** y enumeró la remediación mínima
(`§40`) **sin** `appends_diferidos`: carrier `TransicionDominio` + publicación 0..N +
`efectos_previstos` = todos los efectos + `_mismo_plan_semantico` por contenido. El kernel
NK4.7-bis fija el `ToolInvocationPlan` **sin** `appends_diferidos` (kernel:1620-1632). Por
tanto:

- **no** usa una capacidad ya prevista del modelo normativo;
- **añade** capacidad durable que el arch review no listó.

Adjudicación de las tres opciones del prompt:

- **A (legítima dentro del v2 aún no committeado):** *parcialmente*. El patrón de “receta
  pre-sellada no inscribible” ya existe para `append_tool_result` (`after_state=None`), y el
  campo tiene default `[]`. Pero el kernel no lo nombra.
- **B (contradice el veredicto A y exige nueva adjudicación):** *sí, en la parte de contrato*:
  el veredicto «DURABLE MODEL SUFFICIENT» no cubría esta pluralidad de recetas; se ha
  introducido sin actualizar kernel/PLAN ni `validar_U`.
- **C (redundante):** **no**. `sesion.cerrar`/`sesion.cerrar_texto` producen **2** entradas `N`
  (`herramientas/sesion.py:199,229`), luego la representación es necesaria; no puede
  derivarse de `efectos_previstos` (solo lleva `effect_seq`, no bytes) ni del primer `N`.

Conclusión: la necesidad es real, la representación **no** está contratada.

## 5. VERSION_SCHEMA

`TurnoPendiente.version_schema` ya es `2` en este working tree (F-08, sin commit) y
`_validar_version_y_campos` exige `== 2` (`validador_u.py:553`). `appends_diferidos` tiene
default `[]`, `extra="forbid"`, y un `U` v2 sin el campo deserializa a `[]`. No procede exigir
un tercer bump por formalismo: **el contrato v2 debe absorberlo**. Pero absorberlo obliga a
(a) definirlo en el schema normativo del kernel/PLAN y (b) validarlo en `validar_U`. Hoy no
ocurre ninguna de las dos. Eso es un cambio durable **sin contrato ni validación**, aunque no
requiera bump.

## 6. SINGLE AUTHORITY

En estado diferido la autoridad es `appends_diferidos` (receta: `entrada_canonica` + bytes +
`effect_seq`). Una vez inscrito, la autoridad pasa a la `Suboperacion`/`EfectoPersistido`, y
la receta solo sirve de origen idempotente (`inscribir_entrada_diferida` exige
`bytes_canonicos_hex` coincidentes; `_mismo_plan_semantico` compara receta vs plan).
No se observan dos recetas divergentes para el mismo `effect_seq` en el camino no corrompido.
**Una autoridad por fase: OK** (condicionado a la validación ausente).

## 7. DEFERRED APPEND IDENTITY

Cada receta porta `effect_seq` (anticipado), `writer_family`, artefacto, `bytes_canonicos_hex`,
prueba `PruebaAppendReplayable` y `entrada_canonica`. El retry mismo plan es idempotente
(verificado: `test_w7_multi_n_diferido_sin_prefijo_virtual`). Cambio de contenido del 2.º `N`
en el mismo `invocation_id` ⇒ `_mismo_plan_semantico` lo detecta (probe S13, ver §11).

## 8. DEFERRED APPEND ORDER / NO FUTURE PREFIX

Solo el primer `N` se inscribe `INTENT` en `publicar_invocacion_planificada`; los posteriores
quedan como receta y se inscriben en orden tras el `APPLIED` del anterior en
`ejecutar_invocacion` (`coordinador.py:2630-2637`) y en `reanudar_invocaciones`
(`:2693-2699`). `inscribir_entrada_diferida` sella el offset contra el prefijo físico real
(`construir_efecto_n` / `_calcular_append`). **No synthetic prefix. OK.**

## 9. CRASH DEFERRED APPEND

Ventanas trazadas por código: plan durable antes de N2 INTENT → N2 la inscribe en recovery;
N2 INTENT antes de físico → `recover_effect`/`_producir_por_seq` replaya y re-adjudica;
N2 físico antes de APPLIED → idem; N2 APPLIED antes de N3 INTENT → recovery inscribe N3.
`inscribir_entrada_diferida` exige `base.effects_enrolled == receta.effect_seq` (fail-closed).
No se observa duplicación de bytes ni salto de orden. **OK** (sin test dedicado de ventana;
ver Minor M2).

## 10. `validar_U` — HALLAZGO PRINCIPAL (MODERATE)

`_validar_tool_plans` (`src/dm_agent/estado/validador_u.py:453-522`) **no menciona**
`appends_diferidos`, ni `efectos_previstos`, ni `append_tool_call`/`append_tool_result`.
`grep -n "appends_diferidos\|efectos_previstos" validador_u.py` → **0 ocurrencias**.

Reproducción (probe read-only, copia en `/tmp`, storage en `tmp_path`, ningún byte del repo
tocado). `U` real con plan de 2 `N`; se corrompe el durable y se llama
`validar_U(ContextoValidacion(campaña_id=…))`:

```
BASELINE                                            validar_U: True  CLASE_A
TAMPER1  recipe duplicada (effect_seq duplicado)    validar_U: True  CLASE_A
TAMPER2  recipe effect_seq=9999 (fuera de rango)    validar_U: True  CLASE_A
TAMPER3  recipe target_fisico → otra campaña        validar_U: True  CLASE_A
TAMPER4  efectos_previstos sin el seq diferido      validar_U: True  CLASE_A
```

El kernel exige en f-quater (líneas 4195-4202) que «los `effect_seq` de sus effects son
**únicos y GLOBALES a `U`**», y que «un plan está **publicado antes** de sus effects».
`validar_U` sólo comprueba colisiones de `effect_seq` de los efectos **ya inscritos**
(`_validar_efectos_enum_y_contenedor`, `validador_u.py:543-546`); las recetas diferidas —y
los `efectos_previstos` en general— quedan **fuera del gate**. Es exactamente el supuesto que
el propio prompt marca como **MODERATE mínimo**:

> «Si el field durable queda fuera de validar_U: MODERATE mínimo.»

Consecuencias concretas reproducibles:

1. Un `U` corrompido puede declarar una receta `N` con `effect_seq` inexistente / cruzado con
   otro plan y `validar_U` lo acepta (TAMPER1/2).
2. Un `U` corrompido puede apuntar la receta a otra campaña; `validar_U` lo acepta (TAMPER3),
   aunque `inscribir_entrada_diferida` re-derive el artefacto de `self.campaña_id`, por lo que
   no se materializa escritura cross-campaign (no Critical), pero el oráculo de forma no lo
   detecta.
3. `_batch_completo` deriva de `efectos_previstos`; si el seq diferido falta de esa lista
   (TAMPER4), el batch puede considerarse COMPLETO con la receta diferida aún sin
   materializar. `Validar_U` tampoco lo detecta.
4. La receta diferida no tiene oráculo independiente de su contenido (bytes + `entrada_canonica`
   viven en la propia receta); una corrupción consistente produciría bytes distintos sin
   detección por el gate.

**No es Critical** porque no se ha demostrado un camino **no corrompido** que produzca estado
físico incorrecto: el flujo normal/publicado es idempotente y fail-closed, y la materialización
re-deriva la campaña. Es **Moderate** por la regla explícita del prompt y porque
`validar_U` es el gate normativo de COMMIT/admisión.

## 11. `_mismo_plan_semantico`

Compara `tool`/`args`/`mutante`/`ok`/`resultado`/`timestamp`, el `S.tool_call` byte a byte, la
cardinalidad de efectos (`len(existente.efectos_previstos) == plan.n_efectos_dominio`), el
contenido de cada efecto de dominio (`ruta`, `valor_esperado_canonico`, eventos), el de cada
evento sin estado y el de cada `N`. Las recetas diferidas se comparan contra
`existente.appends_diferidos` por bytes (`coordinador.py:3437-3449`). Probe S13: un retry con
el 2.º `N` cambiado ⇒ `ErrorPlanificacionUnidad` (fail-closed). **OK.**
Matiz: no compara `target`/`artefacto`/`writer` de la receta por separado; los cubre
indirectamente vía bytes de la entrada (que es la materia física). Se acepta.

## 12. `_batch_completo`

`coordinador.py:3350-3373`: `seqs = {effect_seq_base, *efectos_previstos, tool_result_effect_seq}`;
exige `APPLIED` en todos. Como `efectos_previstos` incluye **todos** los `effect_seq` `N`
(`_construir_tool_invocation_plan` → `n_dominio = dominios + eventos + entradas_n`), cubre
también las recetas diferidas. **OK** en `U` no corrompido. La debilidad es que depende de
`efectos_previstos` y `validar_U` no fuerza que las recetas diferidas estén en esa lista
(§10 TAMPER4).

## 13. REANUDAR

`reanudar_invocaciones` (`coordinador.py:2654-2720`) re-adjudica efectos, inscribe `tool_result`
y recetas diferidas, y continúa invocaciones sin plan **sin** llamar al LLM. El adaptador
`_recovery_planificadores` resuelve API→interno. **OK.** `TurnoDurable._recovery_planificadores`
no re-invoca LLM/planner si el plan durable existe (`_aplicar_invocacion` hace skip-on-existing).
**OK.**

## 14. NO FUTURE PREFIX REGRESSION

`pytest -q -k "prefijo or prefix or futuro or diferid"` → **21 passed**. W6-m-02 y W7
preservados. Mutación de sensibilidad S14 (preparar N2 sobre prefijo futuro) no aplicada por el
review (read-only), pero la inscripción exige `effects_enrolled == effect_seq`; un prefijo
futuro no casaría. **OK.**

## 15. HOTFIX W6 — FAMILIA DE DOMINIO

`_FAMILIAS_FISICAS` incluye `"GestorTransiciones"` (`coordinador.py:241-243`).
`ejecutar_efecto_fisico` deriva a `_ejecutar_transicion_dominio` cuando la familia es esa
(`:303-306`). `_es_transicion_dominio` = `EVENT_BACKED` + `AfterStateDomainTransition`.
`_cross_check_dominio` consume `after_state`. `recover_effect` ejecuta `reparar_r0_03()` (0.a)
antes de adjudicar. **OK.**

## 16. NO TOOL BUSINESS EXECUTION

`_ejecutar_transicion_dominio` no llama `tool.ejecutar()` ni a planners: sólo
`GestorTransiciones.guardar_*`/`cambiar_estado_aventura` desde el sobre durable. **OK.**

## 17. R0-03 REUSE

`_transiciones_fisicas` construye `GestorTransiciones` (R0-03) con `combate_gestor` y
`entidades_gestor`; `_ejecutar_transicion_dominio` delega íntegra. `estado/transicion.py` no
fue modificado (`git diff` no lo lista). **Único writer preservado. OK.**

## 18. WRITER MAPPING

`_operacion_de_ruta` cubre ficha/combate/entidad; `operacion` viaja sellada en
`argumentos_normalizados` para aventura y para el resto. `_tipo_entidad_de_ruta` usa
`FICHEROS_ENTIDAD`. Mapping exacto, sin heurística no sellada. **OK.**

## 19. `argumentos_normalizados`

Se sellan `operacion`, `tool`, `modelo_canonico` (solo si difiere del oráculo), `referencia`
(activo.json: `marcar`/`limpiar`) y `tipo_entidad`. No se deduce del disco en recovery. Test
`test_w9_combate_iniciar_referencia_sellada`. **OK.**

## 20. EVENT + AFTER_STATE

`_cross_check_dominio` (`coordinador.py:3568-3595`):

| observación | resultado |
|---|---|
| evento APPLIED + estado exacto | `APPLIED` |
| evento APPLIED + contenido divergente | `INTEGRITY_ERROR` |
| evento APPLIED + ruta ausente/ilegible | `UNDECIDABLE` |
| evento NOT_APPLIED/UNDECIDABLE | se conserva la clase de la prueba |
| ambos ausentes | `NOT_APPLIED` |

No se declara `APPLIED` por evento solo: exige round-trip byte-exacto del `after_state`.
**Residual del arch review cerrado. OK.** No hay test explícito de `UNDECIDABLE` (ruta
ausente con eventos presentes) (ver Minor M2).

## 21. PRUEBA EVENTO / 22. MULTI-EVENT

`PruebaEvento.eventos` es lista; `evento_id = eventos[0].id`; clasificación agregada
(`clasificar_prueba_evento`). `test_w6_multi_evento_una_transicion` cubre 2 eventos = 1
escritura de estado + 2 eventos, con retry sin duplicar. `usar_consumible_curacion` produce
1 estado + 2 eventos (el planner `inventario` sella `eventos_extra`). **OK.**

## 23. R0-03 PENDING / 26. CRASH PHYSICAL DONE / U INTENT

`recover_effect` paso 0.a llama `reparar_r0_03()` (`coordinador.py:1887-1894`).
`test_w6_recovery_repara_pendiente_y_clasifica_applied` inyecta fallo en `_commit` (P vivo,
estado escrito, evento no) y verifica `APPLIED` sin segundo write. La ventana “estado+eventos
completos, sin P, U INTENT” la cubre la lógica: `reparar` no-op → prueba presentes →
`_cross_check_dominio` → `APPLIED` → `publicar_efecto_aplicado` (no replay). **OK.**

## 24. CROSS-CAMPAIGN

El ejecutor de dominio deriva la ruta del `campaña_id` del coordinador (`guardar_*`), no de
`after.ruta`. No hay escritura cross-campaign. El clasificador **lee** `raiz / after.ruta`,
que podría apuntar fuera solo con `U` corrompido (→ casilla §10 TAMPER3). Binding de campaña
en `_construir_efecto`/sobre. **No Critical.**

## 25. APPLIED PUBLICATION

`recover_effect`/`ejecutar_efecto` re-adjudican contra disco y publican `APPLIED` con la
primitiva de W3/W4; no se confía en el retorno de `GestorTransiciones`. Regla W4 preservada.
**OK.**

## 27. NOT_APPLIED

Replay exacto por `_ejecutar_replay` → mismo `ejecutar_efecto_fisico`, con la receta sellada.
No recomputa negocio. **OK.**

## 28. UNDECIDABLE

`RECOVERY_REQUIRED`, cero escrituras (`recover_effect` rama `UNDECIDABLE`). **OK.**

## 29. W7 GENERALIZATION

`TransicionDominio`, `PlanInvocacion.dominios`, publicación 0..N en orden canónico
(dominios → eventos → N), `_construir_tool_invocation_plan` con `efectos_previstos` completo,
`_mismo_plan_semantico` por contenido, `reanudar_invocaciones` multi-batch. **Soportado. OK.**

## 30. NO NEW PARALLEL PLAN MODEL

`TransicionDominio` es `@dataclass(frozen=True)` **efímera** en `estado/planificacion.py`; la
representación durable es el `EfectoPersistido` + `AfterStateDomainTransition` +
`argumentos_normalizados`. No hay segunda autoridad durable paralela. **OK.**

## 31. EFFECT_SEQ / 32. `efectos_previstos`

`effects_enrolled` global; `efectos_previstos = range(base_seq+1, base_seq+1+n_dominio)` (todos,
incluidas las `N` diferidas). Sin contador paralelo. **OK.**

## 33. PLAN IDEMPOTENCE

Retry mismo plan ⇒ idempotente; alterar dominio/evento/resultado/`N` diferido ⇒ fail-closed.
Ver `test_w7_retry_dominio_distinto_fail_closed` y probe S13. **OK.**

## 34. INVENTARIO DE TOOLS (reconstruido del registro real)

`tests/test_w9_tool_coverage.py` construye `SesionInteractiva` real y deriva el universo de
`registro._herramientas` (`capacidad_de == PUBLIC`), no de una lista hardcodeada. Cifras
declaradas: `TOTAL=62 PUBLIC=61 INTERNAL=1 read-only=16 mutating=45 unsupported=0`.
`DEUDA_DW9_03 = frozenset()` y el gate exige `sin_routing == DEUDA` ⇒ cualquier `PUBLIC`
futura sin planner pone el test RED (`test_w9_sensibilidad_cobertura_nueva_public_sin_routing`).
**No false-positive por lista stale. OK.**

## 35. COVERAGE GATE

Leído. Deriva del registry real (`_registro_productivo`). Una `PUBLIC` mutante nueva sin
planner ⇒ RED (probado por el propio test de sensibilidad). **OK.**

## 36. PLANNER REGISTRATION

`crear_registro_planificadores` registra por **nombre interno exacto**, sin fallback genérico ni
`lambda tool.ejecutar`. `RegistroPlanificadores.obtener` es fail-closed para desconocidos.
**OK.**

## 37. PLANNER PURITY

Auditoría AST (`test_auditoria_writers_directos.py`) sobre funciones `_calcular*`/`planificar*`
de los 11 módulos de dominio + `planificacion.py` + W7. Prohibidos
`guardar_*`/`registrar_*`/`publicar_*`/`write_*`/`open`/`uuid4`/etc. Las llamadas
`registrar_entrada` encontradas en `narrativa.py`, `resumen.py`, `sesion.py` están en
`ejecutar()` (legacy), no en los planners. `test_resumen_texto_llm_en_plan_y_pureza` y
`test_sesion_cerrar_texto_dos_entradas` confirman hash de árbol sin cambios. **OK.**
Matiz (Minor M3): el audit sólo cubre funciones con prefijo `_calcular`/`planificar`; un helper
con otro nombre no sería auditado. No se halló violación real.

## 38. PURE ≠ NO-READ

Los planners leen `GestorEstado`/snapshot; no escriben. El LLM/RNG se sella en PLAN.
`ContextoPlanificacion.timestamp` es determinista. **OK.**

## 39–45. EQUIVALENCIA FUNCIONAL POR FAMILIA

Suite completa verde (legacy incluido) ⇒ no hay cambio de `ResultadoHerramienta`/eventos/
errores/clamps observable. Cubiertos por test: ficha (`test_w6_domain_transition`,
`test_bucle_producto_e2e`), combate (`test_w9_combate_iniciar_referencia_sellada`), multi-event
(`test_w6_multi_evento_una_transicion`), RNG (`test_w9_rng_sellado_no_reroll_en_apply`), no-op
condiciones (legacy tests), entidades/aventura (planner tests + legacy). **Verde.** Matiz
(Minor M2): no hay E2E durable por coordinador para hp_xp/inventario/condiciones/entidades/
aventura con la misma densidad que ficha/combate.

## 46. COMBATE

`pytest -k combate` verde (154). E2E de `combate.iniciar` con `activo.json` `marcar` sellada y
retry sin duplicar (`test_w9_combate_iniciar_referencia_sellada`). RNG sellado. **OK.**

## 47–49. RNG

Tools con azar (reportadas 7): `dados.tirar`, `hp_xp.tirar_salvacion_muerte`,
`combate.atacar_enemigo`, `combate.atacar_personaje`, `combate.daño_enemigo`,
`combate.tirar_iniciativa`, `inventario.usar_consumible_curacion` (verificado por grep de
`tirar(`/`_tirar_d20`). El sample ocurre en PLAN y el resultado se sella en el evento/receta.
`test_w9_rng_sellado_no_reroll_en_apply` monkeypatchea `dados.tirar` tras el plan y exige 0
llamadas en APPLY/retry. **Retry estable. OK.**

## 50–53. SECONDARY LLM

Tools con inferencia secundaria (reportadas 4): `resumen.entradas`, `resumen.texto`,
`sesion.cerrar`, `sesion.cerrar_texto` (grep `ResumidorNarrativo`/`CierreSesionNarrativa`).
El planner invoca el resumidor/cierre **en PLAN** y sella la salida en `entradas_n`; APPLY
escribe bytes sellados. `test_w9_planificadores_append_llm.py` verifica 1 llamada en PLAN y 0
escrituras. `_aplicar_invocacion` hace skip-on-existing-plan ⇒ 0 recall en retry/recovery.
Ventana “LLM respondió, plan no durable”: no hay mutación física previa (planner puro), y el
kernel no promete recuperar una respuesta no durable. **OK.**

## 54. `resumen.*`

Mutantes reales, planners puros con LLM sellado en PLAN; sin narrativa write antes del plan
(verificado por hash). **OK.**

## 55. EVENT-ONLY

`dados.tirar` → `construir_efecto_evento` (`RegistroEventosEstado`, `EVENT_SET`), sin
`GestorTransiciones` innecesario. `test_dados_planner_event_only_sellado`. **OK.**

## 56. APPEND-N

`narrativa.registrar` + `resumen.*` + `sesion.cerrar*` usan `entradas_n`; `sesion.*` produce 2
y activa `appends_diferidos`. No se convierten en domain transition. **OK.**

## 57–60. `/tool`, LLM NORMAL, multi-tool, multi-round

`TurnoDurable.ejecutar_tool` (unidad `TOOL`), `ejecutar_normal`/`_bucle_llm` (unidad `NORMAL`
con `tool_batches` multi-round), `_admitir_respuesta` (rechazo atómico sin mutación),
`_join_fase_0` (registro+capacidad+schema+binding reales). Tests `test_bucle_*` verdes.
**OK.**

## 61. WRITER AUDIT

`test_turno_durable_no_llama_writers_directos` (AST) exige que `turno_durable.py` no llame a
writers legacy y sí use `producir_efecto`/`preparar_s_*`. Verificado que `narrativa.py`,
`resumen.py`, `sesion.py` sólo escriben en `ejecutar()` legacy. **OK.**

## 62. LEGACY FALLBACK

`PUBLIC` mutante fallback = 0: `_admitir_respuesta`/`_aplicar_invocacion` fail-closed sin
planner; `ErrorImpactoArquitecturaPlan` retirado de facto por cobertura total. **OK.** (El
texto de `ErrorImpactoArquitecturaPlan` y comentarios «D-W9-03 OPEN» quedan obsoletos — Minor M1.)

## 63. R0-03 WRITER OWNERSHIP

`GestorTransiciones` sigue único escritor de Ficha/Combate/Entidad/Aventura; W9 no introduce
otro. **OK.**

## 64. FRONTIERS

Las transiciones de dominio publican `APPLIED`+frontera vía W3/W4; no se inventa fold. **OK.**

## 65. COMMIT

`turno.confirmar` INTERNAL por seam (`_despachar_confirmar`); una vez. Tests
`test_bucle_turno_confirmar_interno` verdes. **OK.**

## 66–69. REGRESSION W6/W7/F-08/W8

Suite completa: **3027 passed**. Focales: `test_w6_domain_transition` 15, `test_w9_tool_coverage`
3, `test_w9_planificadores_append_llm` 8, `test_auditoria_writers_directos` 8,
`test_kernel_f08_consistency` 3, `test_tool_multi_batch` 27, `test_bucle_crash_w9_harness` 1,
`test_w9_cierre_final` 4. **Verde.**

## 70. 19 WAVES

PLAN: W0a…W14 = **19 waves exactas**; `grep "W9.bis\|W9 bis\|W9bis"` en `doc/ src/ tests/
scripts/` → **0**. W8b → W9 → W10 intacto. **OK.**

## 71. NO FUTURE OWNER

`DEUDA_DW9_03 = frozenset()`; PUBLIC unsupported = 0; cierre no depende de W10/W11/R1-06.
**OK.**

## 72. SENSIBILIDAD

El documento `SENSIBILIDAD-D-W9-03.md` reporta S1–S12; de esos, 6 se ejecutaron mecánicamente y
el resto se apoya en gates estructurales. El review **no** re-ejecutó mutaciones (READ-ONLY),
pero verificó los gates que soportan S5–S9/S12. Añadidos del prompt:

- **S13** (mutar receta `appends_diferidos` con la misma invocación): **RED confirmado** por probe
  (`_mismo_plan_semantico` detecta).
- **S14** (dejar append diferido pendiente y marcar batch completo): el gate **no lo cubre** si
  `efectos_previstos` no incluye el seq diferido (TAMPER4, `validar_U` válido); bajo `U` no
  corrompido sí lo cubre.
- **S15** (eliminar receta diferida en recovery): no hay test específico; el flujo
  `ejecutar_invocacion` iteraría el seq huérfano y fallaría cerrado, pero no hay prueba.

Cobertura de sensibilidad **parcial** (Minor M4).

## 73–74. CRASH HARNESS

`test_bucle_crash_w9_harness.py` usa SIGKILL real (harness W0b) para la ventana
plan-durable-antes-de-APPLY (escenario `consecuencia.resolver_caida`, APPEND). La ventana
**domain transition física completa antes de U APPLIED** con W0b **no** tiene escenario
dedicado; se cubre por fault injection R0-03
(`test_w6_recovery_repara_pendiente_y_clasifica_applied`), que es la alternativa autorizada por
el prompt §74. **Aceptable, no W13.**

## 75. TEST COUNTS REALES

| conjunto | passed |
|---|---|
| suite completa | **3027** |
| `test_w6_domain_transition.py` | 15 |
| `test_w9_tool_coverage.py` | 3 |
| `test_w9_planificadores_append_llm.py` | 8 |
| `test_auditoria_writers_directos.py` | 8 |
| `test_kernel_f08_consistency.py` | 3 |
| `test_tool_multi_batch.py` | 27 |
| `test_bucle_crash_w9_harness.py` | 1 |
| `test_w9_cierre_final.py` | 4 |

## 76. QUALITY GATES (reales)

```
ruff check src tests scripts           → All checks passed!
ruff format --check src tests scripts  → 282 files already formatted
mypy src/dm_agent                      → Success: no issues found in 88 source files
python scripts/check_linea_base.py     → ✓ contrato de regresión válido
python scripts/check_perfil.py         → ✓ configuración válida
pytest -q                              → 3027 passed in 198.57s
```

## 77. FINDINGS

| ID | severidad | cláusula | path/línea |
|---|---|---|---|
| D-W9-03-F1 | **Moderate** | kernel f-quater (validez de efecto únicos/globales); prompt §10/§79 | `esquemas/unidad.py:771`, `estado/validador_u.py:453-522`, kernel:1620-1632 |
| D-W9-03-M1 | Minor | higiene de árbol / docs obsoletas | `nucleo/turno_durable.py` (textos), raíz (`.claude/`, `.qwen/`, `context.md`, `gauntlet-overrides.md`, `review-*.md`) |
| D-W9-03-M2 | Minor | cobertura E2E/casos de clasificador | `tests/test_w6_domain_transition.py`, familias hp_xp/inventario/condiciones/entidades/aventura; UNDECIDABLE de dominio sin test |
| D-W9-03-M3 | Minor | alcance de auditoría AST de pureza | `tests/test_auditoria_writers_directos.py` (sólo `_calcular*`/`planificar*`) |
| D-W9-03-M4 | Minor | sensibilidad no ejecutada (S14/S15) | `SENSIBILIDAD-D-W9-03.md` |

---

## 78–79. FINDINGS DETALLADOS

### D-W9-03-F1 — Moderate — `appends_diferidos` durable fuera de `validar_U` y del contrato normativo

- **Severidad:** Moderate (mínimo exigido por prompt §10/§79: “Si el field durable queda fuera
  de validar_U: MODERATE mínimo”; además “appends_diferidos es cambio durable sin
  contrato/versionado válido” y “kernel/PLAN siguen describiendo N-only donde ya no
  corresponde”).
- **Cláusula:** kernel NK4.7-bis (`ToolInvocationPlan` sin `appends_diferidos`, líneas
  1620-1632) y NK12.2 f-quater (líneas 4182-4202: “los `effect_seq` de sus effects son únicos y
  GLOBALES a `U`; un plan está publicado antes de sus effects”).
- **Path/línea:**
  - `src/dm_agent/esquemas/unidad.py:771` — campo durable nuevo.
  - `src/dm_agent/estado/validador_u.py:453-522` — `_validar_tool_plans` no lo valida.
  - `src/dm_agent/estado/coordinador.py:3350-3373` — `_batch_completo` depende de
    `efectos_previstos`.
  - `src/dm_agent/estado/coordinador.py:3437-3449` — `_mismo_plan_semantico` sí lo compara.
  - `doc/specs/2026-09-22-r1-05-kernel-normativo.md:1620-1632` — schema sin el campo.
- **Reproducción (read-only, `/tmp`):** publicar un plan real con 2 `N`, corromper el `U`
  durable y llamar `validar_U(ContextoValidacion(campaña_id=…))`. Resultado:
  `TAMPER1` recipe duplicada → `True CLASE_A`; `TAMPER2` `effect_seq=9999` → `True CLASE_A`;
  `TAMPER3` target → otra campaña → `True CLASE_A`; `TAMPER4` `efectos_previstos` sin el seq
  diferido → `True CLASE_A`. `grep appends_diferidos doc/` → 0 menciones.
- **Consecuencia:** (`validar_U` es el gate de admisión/COMMIT) un `U` v2 puede portar recetas
  diferidas con `effect_seq` duplicado/fuera de rango, target cruzado o contenido sin oráculo
  independiente sin que el gate lo detecte; y `_batch_completo` puede ignorar una receta
  diferida si no está en `efectos_previstos`. No se ha demostrado un camino no corrompido que
  produzca estado físico incorrecto (por eso no es Critical).
- **Corrección mínima (no aplicada):** extender `_validar_tool_plans` para validar
  `appends_diferidos` (unicidad y rango de `effect_seq`, pertenencia a `efectos_previstos`,
  writer/target coherentes con el plan y la campaña de la `U`, sin receta contradictoria con un
  efecto ya inscrito) **y** documentar el campo en el schema de `ToolInvocationPlan` del kernel
  y en el PLAN (o, alternativamente, demostrar que puede derivarse sin estado durable nuevo).
  Sin esto, D-W9-03 no cierra.

### D-W9-03-M1 — Minor — higiene y textos obsoletos

`ErrorImpactoArquitecturaPlan` y comentarios de `_admitir_respuesta` siguen diciendo «W7 sólo
migró cuatro tools»/«D-W9-03 OPEN», cuando la deuda es 0. `.claude/`, `.qwen/`, `context.md`,
`gauntlet-overrides.md`, `review-spec.md`, `review-standards.md` en la raíz son ajenos al
ticket. No afectan a la suite; se listan por trazabilidad.

### D-W9-03-M2 — Minor — cobertura E2E y casos de clasificador

No hay E2E durable por coordinador para hp_xp/inventario/condiciones/entidades/aventura con la
densidad de ficha/combate, ni test de `UNDECIDABLE` de dominio (evento presente + ruta
ausente/ilegible). El harness W0b cubre plan-antes-de-apply, no la ventana dominio-físico-completo.

### D-W9-03-M3 — Minor — alcance de la auditoría AST de pureza

`test_planificadores_dominio_no_escriben_ni_ejecutan_apply` sólo inspecciona funciones
`_calcular*`/`planificar*`; un helper con otro nombre no sería auditado. No se encontró
violación real (los `registrar_entrada` están en `ejecutar()` legacy).

### D-W9-03-M4 — Minor — sensibilidad no ejecutada

S14 y S15 no tienen test que los ponga RED de forma directa; S14 bajo `U` corrompido no está
cubierto.

---

## 80. OUTPUT / CIERRE

```
D-W9-03 CLOSURE REVIEW: NO APROBADO — ROJO

0 Critical
1 Moderate  (D-W9-03-F1)
4 Minor     (M1..M4)

DOMAIN_TRANSITION_STATE ejecutable/recoverable ......... SÍ
GestorTransiciones único writer ........................ SÍ
EVENT+AFTER_STATE ...................................... SÍ
MULTI-EVENT ............................................ SÍ
W7 GENERIC EFFECTS ..................................... SÍ
NO FUTURE PREFIX ....................................... SÍ
DEFERRED APPEND MODEL .................................. NECESARIO PERO NO CONTRATADO
SCHEMA/VERSION ......................................... v2 lo absorbe; falta contrato+validación
PLAN IDEMPOTENCE ....................................... SÍ
BATCH COMPLETENESS ..................................... SÍ (U no corrompido)
RECOVERY ............................................... SÍ
PUBLIC UNSUPPORTED = 0 ................................. SÍ
PLANNER PURITY ......................................... SÍ
RNG RETRY-STABLE ....................................... SÍ
SECONDARY LLM RECOVERY-STABLE .......................... SÍ
LEGACY MUTATING FALLBACK = 0 ........................... SÍ
F-08 INTACTA ........................................... SÍ
19 WAVES / 0 W9-bis .................................... SÍ

F-08 CONGELADA · sin commit · sin W10 · sin W9-bis · sin correcciones aplicadas
```

**Bloqueo de cierre:** D-W9-03-F1 (`validar_U` no cubre `appends_diferidos`; kernel/PLAN no
contratan el campo). No se aprueba el cierre ni se avanza a W9 FINAL CLOSURE REVIEW.

Y PARA.
