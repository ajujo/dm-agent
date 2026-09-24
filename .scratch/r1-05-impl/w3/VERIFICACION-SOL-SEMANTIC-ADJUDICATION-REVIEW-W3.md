# VERIFICACIÓN SOL — W3 SEMANTIC ADJUDICATION REVIEW

Revisor: GPT-5.6 Sol (contexto fresco, sin fallback). **NO editar. NO commit. NO W4.**
Alcance: exclusivamente W3 (6 módulos producto + 9 tests/helper + baseline + evidence).
Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`; PLAN `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md`.
SPEC v9: no normativa.

HEAD verificado: `fd081270b10832ec8470838251eff840676c07b8`. 1 tracked modificado
(`tests/test_r1_05_baseline.py`). 15 ficheros nuevos. **No se editó nada.**

## 1. Veredicto RAW

```
REVIEW ROJO — 1 Critical/Blocker, 2 Moderate, 2 Minor.

CRITICAL (false APPLIED):
  F-W3-01  atribuir_tail marca APPLIED el/los efectos cuya ventana casa aunque queden
           bytes [cursor:P] NO explicados (rama final "cursor < P"). Contradice NK5.1
           (regla dura N10), K-A.2 M23, K-A.3 K6, K-A.4 H4 y el propio algoritmo de
           NK11.4-bis B ("el efecto que debería seguir -> UNDECIDABLE").

MODERATE:
  F-W3-02  frontier_objetivo_esperado devuelve DOS fronteras distintas para el mismo U
           según se aporte o no `bytes_objetivo` (after_state sellado vs bytes), sin
           cross-check ni precedencia normativa. M-2 confirmado.
  F-W3-03  e-ter NORMAL/TOOL (M-1) usa un proxy de forma (≥2 apéndices sobre S) que NO
           distingue rol user/assistant; puede aceptar `COMPLETA` sin el efecto de cierre.

MINOR:
  F-W3-04  dead code: `_BaseFold`, `_efectivo_por_seq` en fronteras.py.
  F-W3-05  conteo de format 32→33 (explicado: evidencia W2b añadida al universo .md; 0 W3).
```

## 2. Symbol map (independiente del reporte)

| función pública | fichero:línea | cláusula | success | fail-closed | test |
|---|---|---|---|---|---|
| `validar_U` | `validador_u.py:494` | NK12.2 a-h | devuelve CLASE_A/CLASE_B | lista `motivos` ⇒ INVALID | `test_validar_u.py`, `_matriz_ka` |
| `atribuir_tail` | `atribucion.py:126` | NK11.4-bis B | mapa APPLIED/NOT_APPLIED/UNDECIDABLE | P<F TRUNCADO; extra ⇒ UNDECIDABLE | `test_atribuir_tail.py` |
| `clasificar_prueba_evento` | `clasificadores.py:93` | NK1.5-bis | APPLIED | INTEGRITY_ERROR/UNDECIDABLE | `test_clasificadores.py` |
| `clasificar_append` | `clasificadores.py:157` | NK5.1 A | delega en atribuir_tail | CORRUPTION/UNDECIDABLE | íd. |
| `clasificar_residuo104` | `clasificadores.py:196` | NK5.1 B | NOT_APPLIED | UNDECIDABLE (nunca APPLIED) | íd. |
| `clasificar_create` | `clasificadores.py:239` | NK5.1/NK11.4-ter | APPLIED | UNDECIDABLE/INTEGRITY_ERROR | íd. |
| `frontier_objetivo_esperado` | `fronteras.py:128` | NK7.4 | SessionFrontier | ErrorFrontera/None | `test_frontier_objetivo_esperado.py` |
| `construir_snapshot_aplicado` | `fronteras.py:253` | NK7.3 | U nuevo APPLIED+frontera | devuelve U sin cambios | íd. |
| `verificar_prefijo_confirmado` | `fronteras.py:56` | NK1.3/N30 | OK | OFFSET_FUERA_DE_RANGO/HUELLA_NO_COINCIDE | íd. |
| `verificar_commit_event_confirmado` | `ancla_commit.py:116` | NK1.3 r.1-bis | OK (7 pasos) | ROTO | `test_ancla_commit.py` |
| `NAMESPACE_R1_05`/ids | `identidad.py` | NK1.10/NK4.7-ter | hex determinista | — | `test_identidad_r1_05.py` |

## 3. Enum de clasificación / INTEGRITY_ERROR (B y Z)

**Cita kernel literal** (línea 584):
`clasificar_prueba_evento(prueba, E) -> APPLIED | NOT_APPLIED | UNDECIDABLE | INTEGRITY_ERROR`.
Y para APPEND (líneas 1794-1795): `CORRUPTION`. Y `validar_U` f.3/f.2 usan el enum productivo de
efecto `INTENT|APPLIED|NOT_APPLIED|UNDECIDABLE` (NK1.5).

**Conclusión textual:** `INTEGRITY_ERROR` (y `CORRUPTION`) **son** valores de retorno normativos de
los **clasificadores** — el kernel los nombra explícitamente — pero **NO** son estados de efecto: el
enum de `estado` de `EfectoPersistido` sigue siendo `INTENT|APPLIED|NOT_APPLIED|UNDECIDABLE`.
W3 los modela en dos enums **separados** (`Clasificacion` para resultados de clasificador;
`EstadoEfecto` para estado productivo). `construir_snapshot_aplicado` sólo actúa con `== APPLIED`, así
que `INTEGRITY_ERROR`/`CORRUPTION` **no** se filtran como estado. **No es desviación (opción C falsa);
es opción A/B correctamente acotada.** Sin blocker por este punto.

## 4. validar_U (E)

Los 9 checks `a`-`h` (con variantes) están implementados en `validador_u.py` y mapeados en §2 y en
`MAPA-NORMATIVO-W3.md`. Autoridad única: no existe una segunda función de validación ejecutable de
`U` (`rg 'validar_U|validar_u'` en `src/` ⇒ un solo módulo). `CLASE_A/CLASE_B/INVALID` conforme NK12.
La incompletitud se acepta (N25). **Sin finding** salvo la debilidad e-ter (F-W3-03).

## 5. FALSE APPLIED audit (C)

| ataque | resultado W3 | kernel | ¿falso APPLIED? |
|---|---|---|---|
| EVENT mismo id payload distinto | INTEGRITY_ERROR | INTEGRITY_ERROR | no |
| EVENT duplicado/subconjunto | UNDECIDABLE | UNDECIDABLE | no |
| APPEND misma longitud bytes distintos | UNDECIDABLE | CORRUPTION/UNDECIDABLE | no |
| APPEND parcial | UNDECIDABLE | UNDECIDABLE | no |
| APPEND **ventana casa + tail extra inexplicado** | **APPLIED** | **UNDECIDABLE** | **SÍ — F-W3-01** |
| APPEND dos efectos casan + tail extra | **APPLIED/APPLIED** | **UNDECIDABLE** | **SÍ — F-W3-01** |
| CREATE misma ruta id ajeno | UNDECIDABLE | UNDECIDABLE/colisión | no |
| CREATE campaña ajena | INTEGRITY_ERROR | INTEGRITY_ERROR | no |
| residuo con crecimiento | UNDECIDABLE | UNDECIDABLE | no |

## 6. FALSE NOT_APPLIED audit (D)

Verificado que corrupción/ambigüedad/evidencia parcial **no** se convierten en NOT_APPLIED:
- residuo truncado/crecido ⇒ UNDECIDABLE (no NOT_APPLIED);
- APPEND ventana no casa con bytes presentes ⇒ UNDECIDABLE;
- CREATE colisión/medida irresoluble ⇒ UNDECIDABLE;
- EVENT subconjunto ⇒ UNDECIDABLE.
`NOT_APPLIED` sólo aparece en: `P==F` (sin cola), `cursor==P` antes de un efecto, residuo `size==offset`,
CREATE ausente, EVENT todos ausentes. Todos citan tabla kernel. **Sin false NOT_APPLIED peligroso.**

## 7. EVENT (NK1.5-bis)

Igualdad semántica de 9 campos con `timestamp` contra la prueba persistida; fail-stop
INTEGRITY_ERROR; subconjunto ⇒ UNDECIDABLE; todos ausentes ⇒ NOT_APPLIED. Correcto.

## 8. APPEND A (NK5.1)

Truncación ⇒ CORRUPTION; resto delega en `atribuir_tail`. Correcto **salvo** que hereda F-W3-01.

## 9. APPEND B / residuo (K)

Tabla completa de resultados posibles (kernel NK5.1 FORMA B + NK13):
- `size == offset_inicial` ⇒ **NOT_APPLIED** (habilita aborto limpio si predicado NK13 completo);
- `size < offset_inicial` ⇒ **UNDECIDABLE**;
- `size > offset_inicial` ⇒ **UNDECIDABLE**;
- medida no resoluble ⇒ **UNDECIDABLE**.
Nunca APPLIED. W3 lo implementa exactamente. La descripción del reporte "nunca APPLIED" era
insuficiente pero correcta; la tabla de arriba es la correcta. **Sin finding.**

## 10. CREATE

`NOT_APPLIED` (ausente) / `APPLIED` (bytes+sha exactos) / `UNDECIDABLE` (parcial, colisión) /
`INTEGRITY_ERROR` (divergente, campaña ajena). Identidad por `stem`/`id_esperado` (cabecera sin
`sesion_id`). Correcto.

## 11. atribuir_tail — autoridad única (G)

`rg 'atribuir.*tail|tail.*atrib'` ⇒ **una sola** función `atribuir_tail` (`atribucion.py:126`).
`clasificar_append` consume `AtribucionDeCola` (no reimplementa la cola). **Autoridad única: OK.**
La **corrección** de la autoridad falla en F-W3-01.

## 12. Atribución determinista (H)

Orden por `effect_seq` (sort explícito), no por lista/dict/filename/timestamp. Probe: reordenar
`operaciones` con `effect_seq` fijo ⇒ mismo resultado (test
`test_orden_por_effect_seq_no_por_lista`). **OK.**

## 13. Reglas P/F/cursor (I)

`P==F` ⇒ SIN_COLA/NOT_APPLIED; `P<F` ⇒ TRUNCADO; `cursor==P` en el `else` ⇒ NOT_APPLIED;
`cursor<P` ⇒ UNDECIDABLE (marcando posteriores). Off-by-one verificado con bytes concretos:
`P-1`, `P`, `P+1`, `P-1` de frontera. La **única** rama incorrecta es la final (F-W3-01).

## 14. Ambigüedad de tail (J)

Dos candidatos idénticos: el primero casa ⇒ APPLIED, el segundo (sin bytes) ⇒ NOT_APPLIED, por orden
`effect_seq` — determinista y conforme al algoritmo kernel (no greedy ambiguo). Tail posterior
legítimo no se confunde (PARCIAL si no hay efecto que lo explique). **OK** salvo F-W3-01.

## 15. M-1 e-ter NORMAL/TOOL (L)

Reconstrucción: NK3-ter exige, para `NORMAL COMPLETA`, el efecto `S.assistant`; para `TOOL`, el
`tool_result`. El esquema W1b (congelado) **no** porta un campo de rol (`prueba.artefacto` es la ruta
del stream; `after_state_esperado` es `SESSION_PREFIX`, sin rol). W3 sustituye por «≥2 apéndices sobre
`sesiones/`». Probe confirma que `user`/`assistant` son indistinguibles por esquema.
**Consecuencia:** no puede producir un falso APPLIED de efecto ni un falso NOT_APPLIED (es un gate de
`validar_U`, no un clasificador); puede **aceptar** un `NORMAL COMPLETA` sin `S.assistant` (o `TOOL`
sin `tool_result`) si hay 2 apéndices cualesquiera. Se reclasifica de Minor a **Moderate** (F-W3-03):
debilita e-ter sin aceptar corrupción. Corrección mínima: endurecer e-ter derivando el rol del
`after_state`/`transition_kind` **normado**, o diferir el check por-rol a W4/W9 con el contrato
`S.user`/`S.assistant` explícito — sin tocar esquemas congelados en W3.

## 16. Frontier fold (M)

Input `U`; base = predecesora (sin rotación) o CREATE (rotación); avanza con `APPEND_BACKED`
REPLAYABLE `APPLIED` sobre la ruta objetivo, en `effect_seq`; residuo no avanza; `EVENT_BACKED` no.
Independiente del orden de listas (sort por `effect_seq`). Correcto **salvo** F-W3-02.

## 17. M-2 after_state vs bytes (N)

Probe: mismo `U` ⇒ `byte_offset=15` en ambos, pero `prefix_sha256` = `5322fe…` (sin bytes, del
after_state) vs `6bfba1…` (con bytes) cuando difieren. **No hay precedencia ni cross-check**; dos
fronteras distintas para el mismo estado semántico. Finding **Moderate F-W3-02**. Además, `validar_U`
puede pasar `ctx.bytes_objetivo` y `construir_snapshot_aplicado` no ⇒ pueden divergir en W4.

## 18. construir_snapshot_aplicado (O)

`model_copy(deep=True)`; marca `estado` sólo si `evidencia==APPLIED`; recalcula el fold; el objeto
original no se muta (test + probe). 0 escritura. **OK** (facilita W4 sin publicar).

## 19. ConfirmedPrefix (P)

Offsets byte-exactos; `sha256(bytes[0:offset])`; sin normalización; multibyte OK. Probes: 0, mid, EOF,
>EOF, hash mismatch, same-size-different-bytes. **OK.**

## 20. ConfirmedEventAnchor (Q)

`E=P+C+T`, `O=len(P)`, `H=sha256(P)`, `C` empieza exacto en `O`, `C.datos==M` ⇒ OK; tail posterior
válido no rompe. **OK.**

## 21. Anti-autorreferencia (R)

Test `test_anti_autorreferencia_hash_excluye_c` demuestra `H == sha256(P)` **y** `H != sha256(E)`
(inclusivo). Probe: `hash inclusivo sha256(P+C)` ⇒ ROTO. **Congelado. OK.**

## 22. C empieza exactamente en O (S)

`_registro_en_offset` exige boundary (`O==0` o byte previo `\n`), decodifica en `O` exacto y exige
`\n` terminal. No escanea hacia delante. Probes: `O+1` dentro del JSON ⇒ False; `O=EOF` ⇒ framing
falla. **OK.**

## 23. C.datos == M (T)

Comparación field-by-field sobre la lista explícita de 15 campos; faltar/cambiar campo ⇒ ROTO.
Campos informativos (`timestamp`/`actor`/`objetivo`/`motivo`) no loader-bearing ⇒ su cambio no rompe
(test). **OK.**

## 24. Tail post-commit (U)

Anchor con `P+C+tail` válido ⇒ OK. Distinción anchor vs artifact-validity: el artefacto global lo
valida W2b (pregunta A); el ancla sólo juzga `P`/`C`. **OK.**

## 25. Canonical commit event (V)

`id` UUID5, `tool`, `tipo` (tabla NK1.10), `datos`==M, `version_schema==1`; duplicado/ambiguo ⇒ ROTO
(step 2 exige boundary exacto, no búsqueda). **OK.**

## 26. NAMESPACE_R1_05 / identidad (W, X)

PLAN §5 (línea 134) y §W3 (línea 614) asignan **explícitamente** `NAMESPACE_R1_05` e `identidad.py`
a **W3**. Baseline retiró `NAMESPACE_R1_05` correctamente. `identidad.py` sólo usa `uuid.uuid5` con el
literal; sin `uuid4`, sin reloj, sin cwd, sin `hash()`. **W3 en scope — CLOSED.**

## 27. Baseline (Y)

Retirados: `validar_U` (W3 ✔), `atribuir_tail` (W3 ✔), `NAMESPACE_R1_05` (W3 ✔ por PLAN).
Permanece `validar_argumentos_herramienta` (W8a). 0 debilitamiento adicional. **OK.**

## 28. Pureza / reuso W2 / W4 (AA, AB, AC)

- Purity: `rg 'open(|\\.write|replace|link|unlink|fsync|mkdir|touch'` en los 6 módulos ⇒ **0**.
- Reuso W2: sin segundo parser estricto ni inventario; `longitud_fisica` sólo citada en docstring
  (el fold NO la usa). **OK.**
- W4: 0 coordinador, 0 pending persistence, 0 recovery, 0 abort ejecución, 0 publicación atómica.
  `construir_snapshot_aplicado` es memoria pura. **OK.**

## 29. Format 32→33 (AD)

Empírico: `ruff format --check .` ⇒ **33** `.md`, **0** de ellos W3. En `git archive HEAD` (tracked)
⇒ **11**; los 22 restantes son `.md` untracked preexistentes (mtimes 2026-06…2026-09-22). Los
evidencia W3 (`MAPA-NORMATIVO-W3.md`, `VERIFICACION-W3-…`) están formateados. El «#33» es
`.scratch/r1-05-impl/w2b/VERIFICACION-SOL-CLOSURE-W2b.md`, **añadido por la evidencia de W2b en
`fd08127`**, es decir el universo `.md` cambió entre la medición de W2b (32) y HEAD (33). **W3
contribuyó 0.** Minor/cerrado.

## 30. M-3 adjudicación (AE)

M-3 («hashes independientes en tests») es una **propiedad positiva**, no un defecto. Los `expected`
se calculan con `hashlib` independiente en los tests; los fixtures de fold usan una huella local
coherente con el offset (el fold puro no exige bytes). **No se conserva como finding.** Irrelevante
para aprobación.

## 31. Empirical probes (AG)

| # | probe | resultado |
|---|---|---|
| 1 | EVENT same id/wrong payload | INTEGRITY_ERROR ✔ |
| 2 | APPEND same len/wrong bytes | UNDECIDABLE ✔ |
| 3 | APPEND partial | UNDECIDABLE ✔ |
| 4 | CREATE same basename wrong stem | UNDECIDABLE ✔ |
| 5 | ambiguous tail (2 candidatos) | APPLIED/NOT_APPLIED por effect_seq ✔ |
| 6 | listas reordenadas mismo effect_seq | mismo resultado ✔ |
| 7 | after_state vs bytes en conflicto | 2 fronteras distintas �’ **F-W3-02** |
| 8 | anchor hash inclusivo | ROTO ✔ |
| 9 | O off-by-one | ROTO ✔ |
| 10 | C.datos un campo cambiado | ROTO ✔ |
| 11 | P+C+tail válido | OK ✔ |
| 12 | NAMESPACE id determinista | estable ✔ |
| 13 | **APPEND ventana casa + tail inexplicado** | **APPLIED �’ F-W3-01** |
| 14 | **dos efectos casan + tail** | **APPLIED/APPLIED �’ F-W3-01** |

## 32. Regresiones / gates (AH)

| gate | resultado |
|---|---|
| W3 focal (8 ficheros) | 141 passed |
| W2b | 112 passed |
| W2a | 41 passed |
| `ruff check .` | verde |
| `mypy src/dm_agent` | verde (75 ficheros) |
| `check_linea_base` | verde |
| `check_perfil` | verde |
| `pytest -q` | **2465 passed** |

## 33. Findings (formato)

### F-W3-01 — CRITICAL / BLOCKER — false APPLIED en `atribuir_tail`

- **Cláusula:** NK5.1 regla dura (N10), NK11.4-bis B regla 2/4, K-A.2 M23, K-A.3 K6, K-A.4 H4.
- **file:line:** `src/dm_agent/estado/atribucion.py:181-189` (rama `if cursor == p` final).
- **Input semántico:** `U` con efectos APPEND REPLAYABLE cuyas ventanas de bytes casan
  exactamente, y `P > cursor` (bytes extra en `[cursor:P]` no explicados por ningún efecto).
- **Observable físico:** `artifact = F_prefijo + seg0 [+ seg1 …] + TAIL` (TAIL no atribuible).
- **Resultado actual:** `{effect_seq: APPLIED, …}` (todos los efectos que casaron) con
  `estado=PARCIAL`.
- **Resultado esperado (kernel):** el efecto (o el «que debería seguir») ⇒ **UNDECIDABLE**.
  «`size > offset_final_esperado` con ventana coincidente **no** es `APPLIED` cuando los bytes extra
  no se explican … es `UNDECIDABLE`» (NK5.1). K6/H4/M23 idénticos.
- **Consecuencia W4:** `PUBLICAR_EFECTO_APLICADO` publicaría `APPLIED` con frontera corta/stale
  (C-8/N20) o saltaría un `RECOVERY_REQUIRED`; un tail ajeno/parcial se trataría como confirmado.
- **Corrección mínima:** en la rama final (cursor `< P` tras procesar todos los efectos), marcar el
  último efecto procesado (el «que debería seguir») como `UNDECIDABLE` en el mapa y devolver
  `PARCIAL`; nunca dejar `APPLIED` con bytes extra inexplicados. Ajustar el test
  `test_ventana_correcta_mas_extra_inexplicado_undecidable` (hoy **codifica el bug**: aserta
  `APPLIED` contradiciendo su propio docstring).

### F-W3-02 — MODERATE — fold con doble resultado según `bytes_objetivo`

- **Cláusula:** NK7.4 (magnitud única del fold, N20) + N10 (un disco ⇒ una acción).
- **file:line:** `src/dm_agent/estado/fronteras.py:213-238` (`_huella_del_fold`).
- **Input:** `U` con un `APPEND_BACKED APPLIED` cuyo `after_state_esperado.frontera_esperada.prefix_sha256`
  difiere del `sha256(bytes_objetivo[:offset])`.
- **Resultado actual:** `frontier_objetivo_esperado(u)` y `frontier_objetivo_esperado(u, bytes_objetivo=…)`
  devuelven `prefix_sha256` distintos (probado: `5322fe…` vs `6bfba1…`).
- **Esperado:** una sola frontera por `U`, o inconsistencia detectada (fail-closed).
- **Consecuencia W4:** `validar_U` (con bytes) y `construir_snapshot_aplicado` (sin bytes) pueden
  comparar/producir fronteras divergentes ⇒ falso `INVALID` o falso `APPLIED` con frontera no
  recompuTable.
- **Corrección mínima:** cuando se aporten `bytes_objetivo`, verificar que la huella recomputada
  coincide con la sellada en el `after_state`; si difieren ⇒ `ErrorFrontera` (fail-closed). O
  documentar/normar precedencia (bytes > after_state) y usar el **mismo** camino en todos los
  llamadores.

### F-W3-03 — MODERATE — e-ter NORMAL/TOOL no discrimina el rol de cierre

- **Cláusula:** NK3-ter (N26, cierre observable) + NK12.2 e-ter.
- **file:line:** `src/dm_agent/estado/validador_u.py:376-386` (`_validar_cierre_observable`).
- **Input:** `NORMAL`/`TOOL` `COMPLETA` con 2 apéndices sobre `S` que no son `user`+`assistant` /
  `tool_call`+`tool_result` (el esquema no porta rol).
- **Resultado actual:** acepta `COMPLETA` (proxy ≥2).
- **Esperado:** exigir el efecto de cierre de la clase.
- **Consecuencia W4:** un `PREPARE` podría gobernar una unidad sin el efecto obligatorio.
- **Corrección mínima:** derivar el rol de una señal normada (`transition_kind`/`after_state`) o mover
  la verificación por-rol al productor de cierre y anotar la limitación; posible endurecimiento
  posterior sin tocar esquemas congelados en W3.

### F-W3-04 — MINOR — dead code

- `src/dm_agent/estado/fronteras.py:91` `_BaseFold` y `:241` `_efectivo_por_seq` no se usan.

### F-W3-05 — MINOR — hygiene de format 32→33 (explicado, no regresión W3)

- Ver §29. 0 ficheros W3 sin formatear.

## 34. Falsos positivos descartados

- **INTEGRITY_ERROR como «cuarta clasificación no normativa»**: descartado; el kernel lo nombra en el
  retorno de `clasificar_prueba_evento` (línea 584) y W3 lo mantiene separado del enum de estado.
- **NAMESPACE_R1_05 fuera de scope**: descartado; PLAN lo asigna a W3 (§5 línea 134).
- **M-3 como finding**: descartado; propiedad positiva.
- **OFF-by-one en P/F**: descartado; probes correctos salvo la rama F-W3-01.
- **`estado=PARCIAL` incorrecto**: la etiqueta global es correcta; el defecto es el **mapa** por efecto.

## 35. Críticos

- **F-W3-01** (1).

## 36. Moderados

- **F-W3-02**, **F-W3-03** (2).

## 37. Menores

- **F-W3-04**, **F-W3-05** (2).

## 38. Veredicto adjudicado

Se adjudica **PERSONALMENTE F-W3-01 como CRITICAL/BLOCKER**: es un **false APPLIED** en una rama
alcanzable, citado explícitamente por el kernel como prohibido (NK5.1 N10 / K6 / H4 / M23) y
**codificado como esperado** en `test_ventana_correcta_mas_extra_inexplicado_undecidable`. Ninguna
lectura alternativa del algoritmo de NK11.4-bis B («el efecto que debería seguir → UNDECIDABLE»)
permite `APPLIED` con bytes extra inexplicados. W3 **NO se aprueba** en su estado actual.

```
R1-05 W3 SEMANTIC ADJUDICATION REVIEW **NO APROBADO**

1 CRITICAL/BLOCKER (false APPLIED en atribuir_tail)
2 MODERATE (fold bytes/after_state; e-ter NORMAL/TOOL)
2 MINOR (dead code; hygiene format explicada)

CORRECCIÓN MÍNIMA OBLIGATORIA ANTES DE COMMIT:
  F-W3-01 (atribucion.py rama final) + test corregido.

NO commit.
NO W4.
```

**NO se editó ningún fichero. NO commit. NO W4.**
