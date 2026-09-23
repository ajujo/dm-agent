# Trazabilidad — KERNEL NORMATIVO R1-05 → SPEC v9 / D14-D20 / findings

> **NO NORMATIVO.** Este documento mapea cada decisión de origen (D14-D20, R1-05-103/104, findings
> históricos PB/ST/DV/FD/SD/SE/SF/SG) a las cláusulas del kernel
> `doc/specs/2026-09-22-r1-05-kernel-normativo.md`. Sirve para auditar la extracción. **No** forma
> parte de la autoridad normativa y **no** debe copiarse al kernel.

---

## 1. Cómo leer esta tabla

- **Kernel:** sección/cláusula del kernel (NK0..NK15 + apéndice K-A).
- **SPEC v9:** sección de `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md`.
- **Origen:** decisión o finding que introdujo la regla.
- El kernel **no** conserva números de cláusula `R1-05-n` (eran historia); la trazabilidad los
  referencia aquí.

---

## 2. Cobertura por kernel K1-K6 de la SPEC v9

La SPEC v9 declara seis kernels K1-K6 (§0.1). El kernel normativo reasigna esas responsabilidades a
secciones NK:

| kernel SPEC v9 | tema | sección SPEC v9 | sección kernel |
|---|---|---|---|
| **K1** | modelos durables | §7 | **NK1** |
| **K2** | ciclo de vida de la unidad | §9.11 (+ §9.1) | **NK8** (+ **NK3**) |
| **K3** | propiedad de efecto / prueba / replay | §15 | **NK1.5-NK1.7**, **NK5.1**, **NK6** |
| **K4** | fronteras | §7.2.4 | **NK7** |
| **K5** | clasificación → acción de recuperación | §9.3 | **NK5**, **NK6**, **NK13** |
| **K6** | variaciones por tipo de unidad | §9.12 | **NK3** |

---

## 3. D14-D20 → kernel

| decisión | aporta | sección kernel |
|---|---|---|
| **D14** (C2-LITE elegida; coordinador de unidad explícito; un fichero de cardinalidad 1) | `U` como unidad de atomicidad; reutilización de R0-03 | NK0.5, NK0.6, NK1.4, NK9.1 |
| **D15** (cierre del protocolo C2; invariante maestro I-M) | I-1..I-10 de la SPEC; INTENT antes del efecto; clasificación por prueba | NK2 (N1, N3, N13), NK4.2, NK5 |
| **D16** (adenda: evento canónico, binding, log estricto, capacidad INTERNAL, suboperaciones, escena por ordinal) | commit_event persistido; `campaña_id` autoridad; `validar_eventos_estricto`; capacidad; subops; escena | NK1.10, NK9.3, NK11.6, NK11.4, NK11.1, NK4.2, NK9.5 |
| **D17** (inventario autoritativo, clases A/B, preflight, FASE 0) | predicado de storage nuevo; PREDECESSOR/TARGET/INVALID; FASE 0 pura | NK12.3 (inventario), NK11.2, NK9.4, NK11.1 |
| **D18** (clase de commit explícita, `clase_sesion`, FASE 0 con schema) | O1-O8 bootstrap; `clase_sesion`; validador de schema | NK11.3, NK12.3 (clase_sesion), NK11.5 |
| **D19** (`BOOTSTRAP_OPEN`/`COMMIT_PREPARED`, validador de schema completo) | dos fases de `U`; sin semilla | NK1.3 (`CLASE-A`/`CLASE-B`), NK11.3 |
| **D20** (operaciones propias de BOOTSTRAP_OPEN, estados de `commit_event` disjuntos) | operación `CREATE_BACKED` del bootstrap; partición disjunta | NK11.3, NK1.3 |

**Impacto arquitectónico de la extracción: NO.** El kernel **reproduce** D14-D20 sin cambiar
ninguna decisión: un solo artefacto de coordinación, un solo escritor de `M`, esquema `Evento` sin
cambios, capítulo en R2, sin segundo diario, sin sexto `tipo_unidad`, sin evento de recuperación
propio.

---

## 4. R1-05-103 / R1-05-104 → kernel

| cláusula SPEC v9 | contenido | sección kernel |
|---|---|---|
| **R1-05-103** | se **rechaza** declarar B1/B5 «no replayables»: eso eliminaría la capacidad de cerrar unidades `NORMAL`/`TOOL` con una operación pendiente; la variante no replayable queda **sólo** como la regla de R1-05-104 | NK1.6 (FORMA A obligatoria para lo replayable), NK6.3 |
| **R1-05-104** | residuo declarado no replayable: escritura `APPEND_BACKED` cuyos bytes no pueden sellarse antes del efecto; **productor obligatorio antes de todo efecto físico**; representación durable mínima; reglas estrechas; **nunca** commit parcial | **NK1.6 (FORMA B `PruebaAppendResiduo104`)**, **NK1.11**, NK6.1 (rama residuo), NK13 (precedencia), NK12.2 f.3/f.6, apéndice K-A fila 13 |

**Preservación verificada:** R1-05-103/104 **no** se amplían ni se estrechan. La FORMA B del kernel es
exactamente la «representación durable mínima» que R1-05-104 exige, y la resolución (aborto de unidad
o `RECOVERY_REQUIRED`) es la de NK13.

---

## 5. Findings históricos → kernel

Los identificadores son de rondas distintas; se listan por ronda con su cierre en el kernel.

### 5.1 Rondas 3-9 (`F*`, `M*`, `B*`, `RF-*`, `CF-*`, `DF-*`, `PF-*`, `MF-*`)

Todos cerrados en la SPEC v9 §26.3; el kernel los reproduce sin nombrarlos. Temas: creación estricta de
sesión (NK11.3, NK12.3), `fsync` de directorio (NK14), admisión estricta (NK11.2, NK11.4), cardinalidad
de `U` (NK3), FASE 0 (NK11.1), escena (NK9.5).

### 5.2 Corrección 1 — `F1..F18` (SPEC v9 §26.5)

| tema | sección kernel |
|---|---|
| `prueba_manifest` (prueba de predecesor) | NK1.2, NK9.4 |
| `ctx` al adaptador (`tx=ctx.tx`) | NK4.6, NK4.8 |
| `validar_eventos_estricto` / lectores estrictos | NK11.4 |
| cobertura contigua | NK7.2 |
| bootstrap con testigo | NK11.3 |
| FASE 0 con schema | NK11.5 |
| CLI fatal vs recuperable | NK11.9 |

### 5.3 Corrección 2 — `PB-1..PB-17` (SPEC v9 §26.6)

| tema | sección kernel |
|---|---|
| universo de entidades cerrado (PB-4) | NK12.3 (inventario) |
| testigo que no se rompe a sí mismo (PB-3) | NK11.3 |
| `exclude_none` prohibido / `null` ≠ ausente (PB-5, PB-8) | NK1.3 |
| `:commit` único (PB-14) | NK1.10 |
| `transicion_escena` con un solo productor (PB-12) | NK9.5 |
| ZERO WRITES por petición (PB-15) | NK11.1 |
| validadores fail-closed por tipo (PB-11) | NK11.4 |
| reconciliación no circular (PB-13) | NK10.1, NK10.2 |
| cross-campaña (PB-10) | NK1.7, NK11.6 |

### 5.4 Corrección 3 — `ST-1..ST-11` (SPEC v9 §26.7)

| # | finding | sección kernel |
|---|---|---|
| ST-1 | ordinales base 0 derivados; escena por `max(APPLIED)` | NK1.5, NK1.7 (`commit_event_orden`), NK9.5 |
| ST-2 | frontera del predecesor aplicada al objetivo | NK7.1, NK7.2 |
| ST-3 | sobre de replay sin dueño serializado | NK1.7 |
| ST-4 | subop siempre `EVENT_BACKED` vs escena sin evento | NK1.9 |
| ST-5 | `NOT_APPLIED` con acciones incompatibles | NK6, NK13 |
| ST-6 | `N` ausente sin rama de ausencia | NK11.4, NK7.2 |
| ST-7 | reconciliación circular | NK10.1 |
| ST-8 | `C-43` usaba `U.sesion_id=None` | NK1.2 |
| ST-9 | `transicion_escena` sin decisión única | NK9.5 |
| ST-10 | `campaña_id` por familia delegado al PLAN | NK11.6 |
| ST-11 | recuento de filas de la matriz | NK14 (no reproduce recuento histórico) |

### 5.5 Corrección 4 — `DV-1..DV-8` (SPEC v9 §26.8)

| # | finding | sección kernel |
|---|---|---|
| DV-1 | INTENT y contador en dos escrituras | NK1.5 |
| DV-2 | `SessionFrontier` objetivo opcional sin predicado | NK7.1 |
| DV-3 | sobre de replay sin campo serializado | NK1.7 |
| DV-4 | «toda subop es EVENT_BACKED» | NK1.9, NK12.2 f.5 |
| DV-5 | `op_padre` duplicaba prueba | NK1.8, NK12.2 f.4/f-ter |
| DV-6 | efecto opcional tras INTENT | NK5 |
| DV-7 | reconciliación: CONTROL_CIERRE vs in-place | NK10.2 |
| DV-8 | K3: commit es de `U`, no de subop | NK2 (N8), NK9.5 |

### 5.6 Corrección 5 — `FD-1..FD-6` (SPEC v9 §26.9)

| # | finding | sección kernel |
|---|---|---|
| FD-1 | `CREATE_BACKED` sin campo de prueba en subop | NK1.5 regla 6, NK1.9 |
| FD-2 | padre sin prueba inconstruible | NK1.8, NK4.4 |
| FD-3 | estados de sesión en conflicto | NK7.1 |
| FD-4 | `NOT_APPLIED` terminal sin transición durable | NK6.2 |
| FD-5 | «commit parcial» permitido | NK6.4, NK9.2, NK13 |
| FD-6 | reconciliación con evento propio | NK10.2 |

### 5.7 Corrección 6 — `SD-1..SD-8` (SPEC v9 §26.10)

| # | finding | sección kernel |
|---|---|---|
| SD-1 | `CREATE_BACKED` sin camino normativo | NK1.9, NK4.2 |
| SD-2 | contenedora pura inválida | NK1.8, NK12.2 f.2 |
| SD-3 | subop despachada sin prueba | NK4.7 |
| SD-4 | frontera objetivo sin dueño serializado | NK7.1, NK7.3 |
| SD-5 | replay sin re-adjudicar | NK6.1 |
| SD-6 | commit con efecto `NOT_APPLIED` | NK6.4 |
| SD-7 | clean-abort con «la política lo permite» | NK13 |
| SD-8 | reconciliación con final alternativo | NK10.2 |

### 5.8 Corrección 7 — `SE-1..SE-7` (SPEC v9, cuerpo)

| # | finding | sección kernel |
|---|---|---|
| SE-1 | espejo de prueba `U.prueba_create` | NK1.5, NK12.2 f.2 (prohibición de espejo) |
| SE-2 | productor único de subop discriminado por efecto | NK4.2 |
| SE-3 | estado productivo `"APPEND"` retirado | NK1.5 regla 3, NK12.2 f.2 |
| SE-4 | `APPLIED` + frontera en una escritura | NK7.3 |
| SE-5 | dos familias de frontera objetivo | NK7.1 |
| SE-6 | precedencia replay ≻ aborto | NK13 |
| SE-7 | reconciliación sólo muta `S`/`N` por replay original | NK10.2 |

### 5.9 Corrección 8 — `SF-1..SF-4` (SPEC v9 §26.11)

| # | finding | sección kernel |
|---|---|---|
| SF-1 | ciclo identidad ↔ sobre | NK4.2 (orden único), NK4.3, NK2 (N18), NK12.2 f.4-bis |
| SF-2 | header length universalizada | NK7.1 regla 1/3, NK12.2 c-bis |
| SF-3 | residuo por ausencia del sobre | NK1.6, NK1.11, NK6.3, NK13 |
| SF-4 | G-37 no distinguía origen de la mutación | NK10.2 |

### 5.10 Verificación Sol SF de SPEC v9 — `SG-1..SG-4`

| # | finding | sección kernel | estado |
|---|---|---|---|
| **SG-1** | firma de operación-duena reintroducía el ciclo (exigía efecto sellado antes de `op_id`) | **NK4.3** (identidad primero), **NK4.6** regla 1, NK2 (N18) | **CERRADO** |
| **SG-2** | `PruebaAppend` sin forma válida para el residuo R1-05-104 | **NK1.6** (FORMA A/B `PruebaAppendReplayable`/`PruebaAppendResiduo104`), **NK1.11**, NK12.2 f.3/f.6 | **CERRADO** |
| **SG-3** | `RECUPERAR_EFECTO` replayaba el residuo sin ramificar por `modo_replay` | **NK6.1** (rama explícita por `modo_replay`), NK6.3 | **CERRADO** |
| **SG-4** | sin productor explícito de la frontera objetivo avanzada | **NK7.3** (`PUBLICAR_APPLIED_Y_FRONTERA_OBJETIVO`) | **CERRADO** |

---

## 6. Invariantes I-1..I-23 (SPEC v9 §8) → kernel N1..N18

| SPEC v9 | kernel |
|---|---|
| I-1 | N3 |
| I-2 | N1, NK5.1 |
| I-3 | NK3 (`begin_unidad`), NK11.2 |
| I-4 | N11 |
| I-5 | N13 |
| I-6 | NK9.7 |
| I-7 | N15 |
| I-8 | N6 |
| I-9 | NK9.5 |
| I-10 | NK11.8 |
| I-11 | NK11.1 |
| I-12 | NK12.3, NK11.3 |
| I-13 | N14 |
| I-14 | NK8.3 |
| I-15 | NK1.3 |
| I-16 | NK1.2, NK9.4 |
| I-17 | N16, NK7.2 |
| I-18 | NK11.4 |
| I-19 | NK1.3 regla 5 |
| I-20 | NK1.8 |
| I-21 | NK1.7, NK6.1 |
| I-22 | N7, NK1.5 |
| I-23 | N17, NK1.6 |

---

## 7. Matrices de crash A-J (SPEC v9 §18, 91 filas) → kernel NK14

El kernel **no** reproduce las 91 filas (sería historia/duplicación); reproduce las **fronteras
atómicas** por productor. Mapeo de cobertura:

| matriz SPEC v9 | tema | cobertura kernel |
|---|---|---|
| A (10) | `EVENT_BACKED` | NK14 fila «sellado de identidad» + NK5.1 + NK6.1 (A8/A9/A9-bis en NK6.1) |
| B (14) | `APPEND_BACKED` | NK14 filas «APPEND» / «APPEND parcial» / «replay» |
| C (9) | `CREATE_BACKED` (`CONTROL_NUEVA`/bootstrap) | NK14 fila «CREATE + frontera» + NK11.3 |
| D (8) | COMMIT final | NK14 fila «COMMIT final» + NK9.7 |
| E (9) | bootstrap `CLASE-A` | NK11.3 |
| F (6) | `CLASE-A → CLASE-B` | NK14 fila «PREPARE» |
| G (9) | sesión inicial del bootstrap | NK11.3 + NK14 fila «CREATE + frontera» |
| H (11) | cobertura contigua | NK7.2 |
| I (9) | testigo de storage nuevo | NK11.3 (`verificar_testigo`) |
| J (6) | reconciliación | NK10.2 |

**N10** («un observable durable ⇒ una acción») es la propiedad que la matriz única del kernel preserva.

---

## 8. Criterios C-1..C-75 (SPEC v9 §24) → kernel NK15

El kernel **no** reproduce las 75 etiquetas históricas; consolida en A1-A24 (criterios externamente
significativos). Mapeo representativo:

| SPEC v9 | kernel |
|---|---|
| C-1, C-2 (esquema v2, `null`≠`0`) | A1, A2, NK1.1, NK1.9 |
| C-3, C-44a/b (FASE 0 cero escrituras) | A14, NK11.1 |
| C-4 (INTERNAL inalcanzable) | A15 |
| C-5 (binding de campaña) | A7, NK11.6 |
| C-6 (cardinalidad) | A16 |
| C-7, C-8 (identidad/ordinal antes del efecto) | A6, NK4.2 |
| C-11, C-12 (evento canónico, PREDECESSOR/TARGET) | A6, NK9.3, NK9.4 |
| C-13 (log estricto) | A8 |
| C-16, C-17 (escena, turno) | A24, NK9.5, NK3 |
| C-18, C-19, C-37, C-45, C-46 (bootstrap/testigo) | A5, NK12.3, NK11.3 |
| C-30, C-43 (U discriminada, round-trip) | A12, A13, NK1.3 |
| C-34 (recuperación de las 5 clases) | A6, NK8.3 |
| C-36, C-48, C-60c, C-72 (residuo, clean-abort) | A11, A22, NK1.6, NK13 |
| C-59 (frontera objetivo de CONTROL_NUEVA) | A19, NK7.1 |
| C-66, C-67 (CREATE_BACKED en subop, contenedora pura) | A17, A18, NK1.8, NK1.9 |
| C-69, C-74 (re-adjudicar antes de replayar) | A6, A9, NK6.1 |
| C-70 (PREPARE rechaza no-APPLIED) | A10, NK6.4 |
| C-71, C-75 (reconciliación vuelve al K2) | A21, NK10.2 |
| C-73 (lote publica subop completa) | A6, NK4.7 |

---

## 9. Elementos EXCLUIDOS del kernel (historia)

Lo siguiente vive en SPEC v9 y `.scratch/r1-05-recon/` y **no** entra al kernel:

- tablas de revocación y redacciones derogadas (§26.5.2, §26.7.2, §26.9, §26.10, §26.11);
- explicaciones de «por qué se corrigió» y contraejemplos de findings;
- alternativas descartadas (C4, `REWRITE_BACKED`, `estado_reconciliado`, `sesion.activar`,
  `sesion_activada` como evento, contador persistido de ordinales, `sesion_id` único);
- matrices de crash históricas (A-J, 91 filas) y las 75 etiquetas `C-*` / 41 `G-*`;
- tutoriales, ejemplos redundantes y matrices que repetían la máquina de estados;
- numeración `R1-05-n` sin semántica propia.

---

## 10. Findings de la review Sol del kernel (SK-1..SK-15) → kernel (Corrección 1)

Autoridad: `VERIFICACION-SOL-KERNEL-R1-05.md` (**5 blocker + 8 major + 2 minor**; SK-13 es el 8.º
major). Adjudicación: `ADJUDICACION-KERNEL-CORRECCION-1-R1-05.md`. Simulación: `SIMULACION-SK-KERNEL-R1-05.md`.

| finding | sev. | raíz | sección corregida en el kernel |
|---|---|---|---|
| SK-1 | blocker | A. completitud | NK1.4 (`ejecucion_completa`), **NK3-bis**, NK6.4, NK8.2/8.3/**8.3bis**, NK9.2, NK12.2 a/e |
| SK-2 | blocker | B. fold de frontera | NK7.3, **NK7.4**, NK7.2, NK8.2 6-bis, NK9.4, NK12.2 c-bis/f-bis.2 |
| SK-3 | blocker | C. binding | **NK1.5-ter**, **NK1.5-quater**, NK2 (N21), NK11.2 a-bis, NK12.2 a-bis/f.3-bis |
| SK-4 | blocker | D. residuo 104 | NK5.1, NK6.1 2c, NK6 tabla, NK13 |
| SK-5 | blocker | E. admisión/orden | NK8.3 p0, NK11.2 p0, NK11.4, NK14, NK2 (N22) |
| SK-6 | major | F. multi-evento | **NK1.5-bis**, NK5.1, NK12.2 f.3 |
| SK-7 | major | G. esquemas auxiliares | **R1-05-K1.3-bis**, NK8.2 6, NK11.4, NK12.2 a/f-bis.2 |
| SK-8 | major | G. esquemas auxiliares | **NK8.5**, **R1-05-K1.3-ter**, NK11.3, NK12.3 |
| SK-9 | major | H. contexto | NK7.2 |
| SK-10 | major | I. bitácora | **NK8.4bis**, NK8.4, NK3 |
| SK-11 | major | J. namespace | NK1.10 |
| SK-12 | major | K. campaña del evento | NK1.5-ter regla 5 |
| SK-13 | major | L. clean-abort | NK13(4.a), NK8.5 |
| SK-14 | minor | — | NK14.1 |
| SK-15 | minor | — | NK9.2/9.3/9.5 |

**Criterios nuevos (NK15):** A25-A35. **Invariantes nuevos (NK2):** N19-N24. **Matriz nueva:** K-A.2
(M1-M22, estado → `validar_U` → clasificación/recuperación).

**Impacto arquitectónico: NO.** C2-LITE intacta; `Evento` sin `campaña_id`; sin `checkpoint.json`; sin
segundo diario (el sobre vive dentro de `U`); sin segundo coordinador; R1-05-103/104 preservados;
migración productiva/arranque siguen en R1-06; capítulo en R2.

---

## 11. Findings de la review Sol del kernel (F-01..F-16) → kernel (Corrección 2)

Autoridad: `VERIFICACION-SOL-KERNEL-REVIEW-2-R1-05.md` (**6 Blocker/Critical F-01..F-06, 9
Major/Moderate F-07..F-15, 1 Minor F-16**). Adjudicación:
`ADJUDICACION-KERNEL-CORRECCION-2-R1-05.md`. Simulación: `SIMULACION-F-KERNEL-CORRECCION-2-R1-05.md`.
Verificación: `VERIFICACION-KERNEL-CORRECCION-2-R1-05.md`. Decisiones **D1..D19** del encargo:
**autoridad ratificada**, implementadas tal cual.

| finding | sev. | raíz | decisión | sección corregida en el kernel |
|---|---|---|---|---|
| **F-01** | blocker | gate estricto incompatibiliza el crash window | D3 | **NK11.4-bis**, NK8.3 (0.b/0.b-bis), NK11.2, NK14, N28, K-A M23 |
| **F-02** | blocker | namespace de sesiones fuera del árbol de campaña | D6 | **NK1.5-ter** (`ArtifactRef` + `sesion_ligada_a`), NK1.6, NK1.7, NK12.2 f.3-bis, K-A C20 |
| **F-03** | blocker | unidad válida sin recuperación posible | D1 | NK1.4, **R1-05-K1.3-quater**, **NK3-bis**, **NK3-ter**, NK4, NK6.4, NK8.2, **NK8.3bis**, NK9.2, NK12.2, N19/N25/N26 |
| **F-04** | blocker | clean-abort sin testigo / ciego a sustitución | D11 | **NK8.5**, NK1.4, NK1.3-ter, NK8.2 p.5, NK13(4.a), N23, K-A P2/P3/A42 |
| **F-05** | blocker | fold no total por dominios independientes | D2 | **NK1.5-bis-2**, NK1.4, NK1.8, NK4.2/3/4, NK7.2, NK7.4, NK9.2, NK12.2 f-bis.3, N27, K-A C17/M28 |
| **F-06** | blocker | mismo disco, dos prescripciones | D5 | **NK12.5**, NK8.3bis, NK12.2 e-bis, N25 |
| **F-07** | major | commit no canónico pasaría PREDECESSOR | D14 | NK1.10, NK9.3, NK9.4, **NK12.2 g-bis**, K-A C18/M29 |
| **F-08** | major | orden TARGET/commit_event ambiguo | D14 | NK9.2 (bloque de orden), NK9.3, NK9.4 |
| **F-09** | major | formato durable del after-state indefinido | D14 | NK9.5, NK1.5-ter, NK1.5-quater, NK1.7 |
| **F-10** | major | multi-evento parcial delegado al PLAN | D10 | NK1.5-bis r.5, NK5.1, NK12.2 f.3, K-A M12-M14, A30 |
| **F-11** | major | replayable/residuo decidido por capacidad del implementador | D8/D9 | **NK1.6**, NK1.11, NK12.2 f.3/f.6, K-A P17/C21, A41 |
| **F-12** | major | bootstrap bloqueado por directorio compartido | D12 | NK11.3, NK12.3 P6′, K-A M31/P5, A43 |
| **F-13** | major | FASE 0 vs recuperación contradictorias | D13 | NK11.2, **NK11.2-bis**, NK11.1, A44 |
| **F-14** | major | `CREATE_BACKED` sin binding sesión/campaña | D15 | NK1.5-ter B4, NK12.2 f.3-bis, NK8.4, K-A C19/M7 |
| **F-15** | major | bitácora ausente indefinidamente | D16 | NK8.4bis (4/4-bis/r.7), NK7.2, NK11.2-bis, N29, NK14, K-A M30/A35 |
| **F-16** | minor | «cuatro fronteras a null» | D19 | NK14.1 |

**Contenido nuevo de la Corrección 2:**

- **Invariantes NK2:** N5/N19/N24 reescritas; **N25-N29** nuevas (unidad incompleta recuperable;
trabajo siguiente declarado; orden total `effect_seq`; validación ≠ adjudicación; bitácora no
autoridad).
- **Criterios NK15:** A25-A35 actualizadas; **A36-A44** nuevas.
- **Matriz única K-A:** P1-P23 (productores), C1-C21 (corrupción), M1-M31 (estado → `validar_U` →
acción).
- **Secciones nuevas:** `R1-05-K1.3-quater`, `NK1.5-bis-2`, `NK3-ter`, `NK11.2-bis`, `NK11.4-bis`,
`NK12.5`.

**Impacto arquitectónico: NO.** C2-LITE intacta; `Evento` sin `campaña_id`; sin `Event v2`; sin
`checkpoint.json`; sin segundo diario (el sobre vive dentro de `U`); sin segundo coordinador; sin
capítulo R1; R1-05-103/104 **preservados** (FORMA B = representación durable mínima, ahora con
criterio objetivo D8); R1-06 dueño de migración/arranque legado; R2 dueño de capítulo.

---

## 12. Findings de la review Sol del kernel (G-1..G-11) → kernel (Corrección 3)

Autoridad: `VERIFICACION-SOL-KERNEL-REVIEW-3-R1-05.md` (**9 Blocker/Critical G-1..G-9 + 2
Major/Moderate G-10, G-11**; `lean: nothing to cut`). Adjudicación:
`ADJUDICACION-KERNEL-CORRECCION-3-R1-05.md`. Simulación:
`SIMULACION-G-KERNEL-CORRECCION-3-R1-05.md`. Verificación:
`VERIFICACION-KERNEL-CORRECCION-3-R1-05.md`. El encargo de la corrección es **consolidar** G-1..G-11
alrededor de ocho invariantes (A-H) + inlineado (I) + precedencia (J) + matriz (K).

| finding | sev. | eje | sección corregida en el kernel |
|---|---|---|---|
| **G-1** | blocker | A. integridad del prefijo | **NK1.3** (`ConfirmedPrefix`, `prefix_sha256`), NK1.1, NK1.2, NK12.2 e-bis, N30 |
| **G-2** | blocker | C. lifecycle CREATE/rotación | **NK7.4** (rama ejecutable), **NK11.4-ter**, N32 |
| **G-3** | blocker | C. lifecycle CREATE/rotación | NK8.3 0.b (gate), **NK11.4-ter**, N32 |
| **G-4** | blocker | B. atribución de tail | **NK11.4-bis B** (`atribuir_tail`), NK5.1 FORMA A, N31 |
| **G-5** | blocker | D. fase canónica recuperable | NK8 regla única, NK12.5, M2, N25 |
| **G-6** | blocker | E. bootstrap por campaña | NK12.3 P6′, NK11.3 |
| **G-7** | blocker | C. lifecycle CREATE/rotación | **NK11.4-ter** CAMPAIGN BINDING, NK1.5-ter B4 |
| **G-8** | blocker | F. ToolPlan durable | **NK4.7-bis**, NK1.4, NK3-ter, NK8.4, N35 |
| **G-9** | blocker | G. testigo, autoridad única | **NK8.5** (`inventario_productivo`), NK11.3, NK12.3, N33 |
| **G-10** | major | H. after-state tipado | NK1.7, **NK1.7-bis**, NK12.2 h, N34 |
| **G-11** | major | I. residuo104 inline | NK1.11, **NK1.11-bis** (`RESIDUE104_ALLOWED_WRITERS = ∅`), N36 |

**Contenido nuevo de la Corrección 3:**

- **Invariantes NK2:** **N30..N36** nuevas (prefijo por huella; una autoridad de tail; gate
  planificado-no-creado + rama de rotación ejecutable; una autoridad de inventario; after-state y dueño
  tipados; `ToolPlan` antes del primer efecto; residuo104 explícito con allowlist).
- **Secciones nuevas:** `ConfirmedPrefix` (dentro de NK1.3), `NK1.7-bis`, `NK1.11-bis`, `NK4.7-bis`,
  `NK11.4-ter`, y `K-A.3` (matriz de consolidación K1-K20).
- **Criterios NK15:** **A45..A54** nuevos.
- **Fase nueva:** `TOOL_PLAN` en el enum `FaseEjecucion` (NK3-ter).
- **Campos nuevos:** `M.sesion_prefix_sha256`/`M.narrativa_prefix_sha256`; `U.tool_plan`.
- **Precedencia NK11.2-bis:** 10 escalones (J).

**Impacto arquitectónico: NO.** C2-LITE congelada; `ToolPlan` es un **campo** de `TurnoPendiente`, no
un coordinador; `Evento` sin `campaña_id`; sin `Event v2`; sin `checkpoint.json`; sin segundo diario;
R1-05-103/104 **preservados** (ahora con criterio completo inline y allowlist `∅`); R1-06/R2 sin
tocar. SPEC v9 intacta.

---

## 13. Findings de la review Sol final de propiedades (C-1..C-8, M-1) → kernel (Corrección 4)

Autoridad: `VERIFICACION-SOL-FINAL-PROPERTY-R1-05.md` (**8 Critical C-1..C-8 + 1 Moderate M-1**),
adjudicación personal en `ADJUDICACION-FINAL-PROPERTY-R1-05.md` (los 9 confirmados). Adjudicación de
la corrección: `ADJUDICACION-KERNEL-CORRECCION-4-R1-05.md`. Simulación:
`SIMULACION-H-KERNEL-CORRECCION-4-R1-05.md`. Verificación: `VERIFICACION-KERNEL-CORRECCION-4-R1-05.md`.
Las correcciones se agrupan en **cinco raíces** (A-E), no nueve excepciones.

| finding | sev. | raíz | sección corregida en el kernel |
|---|---|---|---|
| **C-1** | Critical | A. anchors E/S/N | NK1.1 (`eventos_byte_offset`/`eventos_prefix_sha256`), NK1.2, NK1.3 r.1-bis, NK8.3 0.b-0, NK9.5, NK9.4, NK11.2-bis, N37 |
| **C-2** | Critical | A. anchors E/S/N | NK9.5 (coherencia offset/huella), NK9.4, NK1.1 r.3, N37 |
| **C-3** | Critical | B. una autoridad de tail | NK14 (fila APPEND → `atribuir_tail`), N31 |
| **C-4** | Critical | C. tool invocations durables | NK1.4 (`tool_batch`/`tool_plans`), NK3-ter, NK4.7-bis, NK12.2 f-quater, N39 |
| **C-5** | Critical | C. tool invocations durables | NK4.7-bis (`LLMToolBatch` + `tool_plans` append-only), NK1.4, N39 |
| **C-6** | Critical | C. tool invocations durables | NK4.7-ter (identidad), NK4.7-quater (mutabilidad por efectos reales), NK12.2 f-quater, N39 |
| **C-7** | Critical | D. CREATE header real | NK11.4-ter (campaña por header; identidad por ruta/stem) |
| **C-8** | Critical | A. anchors E/S/N | NK7.3 (`PUBLICAR_EFECTO_APLICADO`), NK6.1 paso 1, K-A P20/M17, N38 |
| **M-1** | Moderate | E. TestigoStorage | NK1.3-ter (set `{TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP}`), NK1.4, NK8.5, NK13, N33 |

**Contenido nuevo de la Corrección 4:**

- **Invariantes NK2:** **N37/N38/N39** nuevas (dos propiedades de toda frontera confirmada; APPLIED+
  frontera atómicos también en recovery; lista/orden de tool calls durables + plan por invocación +
  mutabilidad por efectos reales).
- **Secciones nuevas:** `NK4.7-ter` (identidad determinista de batch/invocación), `NK4.7-quater`
  (mutabilidad por efectos reales), `K-A.4` (matriz H1-H13).
- **Criterios NK15:** **A55..A63** nuevos.
- **Campos nuevos:** `M.eventos_byte_offset`, `M.eventos_prefix_sha256`; `U.tool_batch`,
  `U.tool_plans` (sustituyen a `U.tool_plan`).
- **Reescrituras:** NK4.7-bis (`LLMToolBatch`/`ToolInvocationPlan`), NK7.3 (`PUBLICAR_EFECTO_APLICADO`),
  NK9.5 (TARGET con hashes finales), NK11.4-ter (header real), NK14 (fila APPEND).

**Regresiones des-hechas:** F-04 (M-1), G-4 (C-3), G-1 (C-1/C-2), G-8 (C-4/C-5/C-6).

**Impacto arquitectónico: NO.** C2-LITE congelada; `LLMToolBatch`/`ToolInvocationPlan` son **campos**
de `TurnoPendiente`, no un coordinador; `Evento` sin `campaña_id`; sin `Event v2`; sin
`checkpoint.json`; sin segundo diario; R1-05-103/104 preservados; R1-06/R2 sin tocar. SPEC v9 intacta.

---

## 14. Ancla de commit de `E` (`ConfirmedEventAnchor`) — Micro-corrección final

Autoridad: `VERIFICACION-SOL-CLOSURE-R1-05.md` (**1 Critical N-1**, 0 Moderate, 0 Minor; resto CLOSED).
Adjudicación: `ADJUDICACION-E-COMMIT-ANCHOR-R1-05.md`. Simulación:
`SIMULACION-E-COMMIT-ANCHOR-R1-05.md`. Verificación: `VERIFICACION-E-COMMIT-ANCHOR-R1-05.md`.
Kernel: **4651 → 4838** líneas (delta **+187**). Opción **(a)**; orden real de R0-03 intacto.

**Finding:** N-1 (Critical) — `eventos_byte_offset`/`eventos_prefix_sha256` incoherentes en el COMMIT
canónico (offset pre-commit vs. preflight post-commit) y, en la lectura alternativa, **huella
autorreferencial** (`commit_event.datos` contiene el `TARGET`).

**Corrección — representación de dos piezas contiguas `ConfirmedEventAnchor(M, E)`:**

- `O := M.eventos_byte_offset` = **offset de INICIO** del evento de commit confirmado (NO `len(E)`).
- `H := M.eventos_prefix_sha256 = sha256(bytes(E)[0:O])` = huella del **prefijo pre-commit** (NO
  incluye `C`).
- `CID := M.evento_confirmado_id` = `id` del evento de commit canónico que empieza en `O`.
- `verificar_commit_event_confirmado(M, E)` liga `C` a `M` por igualdad de contenido (sin huella de
  `C` en `M`, sin ciclo); suficiente para Q1/Q2/Q3 incluso tras `unlink U`.

**Secciones corregidas:** NK1.1 (filas + reglas 4/4-bis), NK1.2, NK1.3 r.1-bis, N37, NK7.2, NK7.3,
NK8.1, NK8.3 (0.b-0, 5, 8), NK9.2 (pasos 3-5/8/9), NK9.3 paso 1, NK9.4 (veredicto `COMMIT_PENDIENTE`
+ bucket `TARGET`), NK9.5, NK9.7, NK11.2-bis escalón 3, NK11.4 (pasos 5, 8), NK12.2 e-bis.1, NK14
(fila estado confirmado de `E` + fila COMMIT final), K-A fila 23 / J6 / H1, **H14/H15 nuevas**,
NK15 **A55/A56** revisadas.

**Campos nuevos:** **ninguno**. Se redefine la **semántica** de `eventos_byte_offset` /
`eventos_prefix_sha256` (ya existentes desde Corrección 4). Veredicto nuevo `COMMIT_PENDIENTE` = caso
de la máquina R0-03 ya existente (estado-antes-de-evento), no un camino nuevo.

**Cierre:** C-1, C-2, G-1, PVR-2, PVR-3 **CLOSED**; C-3..C-8 y M-1 **sin regresión**.

**Impacto arquitectónico: NO.** C2-LITE congelada; sin `Event v2`, sin `checkpoint.json`, sin segundo
coordinador/diario, sin capítulo R1, sin migración productiva R1-06; orden real de R0-03 intacto; SPEC
v9 intacta.
