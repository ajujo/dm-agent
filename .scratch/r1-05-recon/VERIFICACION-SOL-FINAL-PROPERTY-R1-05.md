# Verificación Sol final de propiedades — R1-05

> Autoridad usada: `doc/specs/2026-09-22-r1-05-kernel-normativo.md`, árbol real y documentación vigente del producto, en `89228a9`. No se usó SPEC v9. No se modificó código fuente.

## 1. Raw verdict

**UNSOUND — CHANGES REQUIRED.**

El kernel mejora materialmente la revisión anterior, pero todavía no define una ejecución única y recuperable para todos los estados durables que sus productores reales pueden emitir. Resultado adversarial: **8 Critical, 1 Moderate, 0 Minor/Nit**. C2-LITE puede permanecer congelada; ninguna corrección exige `Event v2`, un coordinador adicional, un diario adicional ni un sexto `tipo_unidad`.

## 2. P1–P20

La numeración siguiente corresponde a las filas P1–P20 declaradas por el propio apéndice K-A (`:4325-4330`, filas `:4336-4355`). `PASS` sólo significa que no encontré un contraejemplo durable concreto para esa fila; no compensa los fallos globales.

| Propiedad | Veredicto adversarial | Contraejemplo o razón |
|---|---|---|
| **P1 — BEGIN NORMAL** | PASS local | La forma inicial puede emitirse y clasificarse `CLASE_A`; la ausencia de una huella durable para `E` es el fallo global C-1, no una corrupción exclusiva del BEGIN. |
| **P2 — BEGIN TOOL** | **FAIL** | `clasificacion_storage` es obligatoria en `:229`/`:2428-2434`, pero K1.3-ter dice que sólo existe para bootstrap (`:318-322`). Tras crash, la misma salida de BEGIN puede ser válida o inválida según la cláusula aplicada (M-1). |
| **P3 — BEGIN CONTROL_CIERRE** | **FAIL** | Mismo contraejemplo de testigo que P2 (M-1). |
| **P4 — BEGIN CONTROL_NUEVA** | **FAIL** | La prueba sella la cabecera real sin `sesion_id` (`:2355-2356`), pero el binding previo al replay exige un planned session id dentro de la cabecera decodificada (`:3258-3269`). Crash tras BEGIN deja una `U` que no puede pasar su propio validador (C-7). |
| **P5 — BEGIN CONTROL_BOOTSTRAP** | **FAIL** | La misma incompatibilidad de cabecera de P4 bloquea el bootstrap tras un crash pre-CREATE (C-7). |
| **P6 — NORMAL tras S.user** | PASS local | El append exacto y la fase `PRODUCIENDO` tienen representación durable; el conflicto de cola extra aparece en P12/P15 y el hash incorrecto se materializa al construir TARGET. |
| **P7 — NORMAL PRODUCIENDO** | **FAIL** | Un `tool_call` no mutante puede quedar durable antes del dispatch; tras crash no hay `ToolPlan`, se prohíbe reejecutar la tool y falta la identidad LLM necesaria para continuar (C-6). |
| **P8 — NORMAL EN_ESPERA_DE_TOOL** | **FAIL** | Para ToolCall mutante, el schema sólo permite `tool_plan` en una unidad `TOOL`; además un único plan inmutable no representa dos llamadas mutantes del mismo turno (C-4/C-5). |
| **P9 — NORMAL tras S.assistant** | PASS local | La forma `COMPLETA` pre-PREPARE es representable; el TARGET posterior omite las nuevas huellas de S/N (C-2). |
| **P10 — contenedor puro** | PASS | No encontré efecto físico ni ventana de crash atribuible a una `Operacion.efecto == null`. |
| **P11 — operación EVENT_BACKED** | PASS local | La prueba multi-evento y su after-state son tipados; la integridad histórica del stream E sigue rota globalmente (C-1). |
| **P12 — operación APPEND_BACKED** | **FAIL** | Ventana esperada seguida de bytes extra inexplicados: NK14 ordena `APPLIED` (`:4169`) y K6/N31 ordenan `UNDECIDABLE` (`:4434`, `:1127`) (C-3). |
| **P13 — operación CREATE_BACKED** | **FAIL** | Una CREATE de sesión con la cabecera real no puede cumplir simultáneamente `:2355` y `:3258-3269` (C-7). |
| **P14 — subop EVENT_BACKED** | PASS local | No apareció una acción duplicada propia de la forma de suboperación. |
| **P15 — subop APPEND_BACKED** | **FAIL** | Repite el mismo conflicto de tail de P12, incluida `escena.transicionar` sobre N (C-3). |
| **P16 — subop CREATE_BACKED** | **FAIL** | Para el CREATE real de sesión, repite la incompatibilidad de identidad de P13 (C-7). |
| **P17 — residuo 104** | **UNREACHABLE / reclass** | La allowlist normativa es vacía (`:953-969`); no existe productor real que pueda emitir esta fila. No se cuenta como finding de crash, pero la matriz debería marcarla inalcanzable en vez de “productor legítimo”. |
| **P18 — CREATE APPLIED + frontier** | **FAIL upstream** | La actualización conjunta sería suficiente, pero el CREATE que la alimenta no supera el binding de cabecera actual (C-7). |
| **P19 — APPEND APPLIED + frontier** | **FAIL al cerrar** | El frontier lleva el nuevo hash, pero `TARGET` copia el nuevo offset y omite copiar `sesion_prefix_sha256`/`narrativa_prefix_sha256`; el M resultante contradice su propia frontera (C-2). |
| **P20 — recovery stale → APPLIED** | **FAIL** | La fila `:4355` publica sólo `efecto.APPLIED`; tras append físico + crash deja el frontier viejo, aunque NK7.3 exige publicar estado y frontier juntos (`:1954-1968`) (C-8). |

## 3. Regresión F-01–F-16 y G-1–G-11

### F

| Finding histórico | Estado final | Evidencia |
|---|---|---|
| F-01 | CLOSED | Cinco clases y ciclo común están inlineados. |
| F-02 | CLOSED | El layout real distingue sesiones globales y artifacts intra-campaña. |
| F-03 | CLOSED para su contraejemplo original | La fase conserva `NORMAL` incompleto; C-6 es un contraejemplo nuevo de continuación de tool, no el antiguo `S.user → S.assistant`. |
| **F-04** | **REGRESSED** | El esquema/BEGIN exige testigo para TOOL/CIERRE, pero K1.3-ter aún afirma “sólo CONTROL_BOOTSTRAP” (`:318-322`) (M-1). |
| F-05 | CLOSED | `effect_seq` total y contiguo está definido. |
| F-06 | CLOSED | M2 restringe correctamente la unidad incompleta a `CLASE_A` (`:4389-4391`). |
| F-07 | CLOSED | Evento canónico persistido antes del dispatch. |
| F-08 | CLOSED | El id de commit es derivable antes de completar TARGET. |
| F-09 | CLOSED | `ExpectedAfterState`/`DueñoEscritor` tienen unión cerrada (`:764-811`). |
| F-10 | CLOSED | Subconjunto multi-evento es siempre `UNDECIDABLE`. |
| F-11 | CLOSED | Causa y allowlist del residuo están inlineadas; allowlist actual vacía. |
| F-12 | CLOSED | P6′ quedó acotado por campaña. |
| F-13 | CLOSED | Precedencia de arranque está declarada. |
| F-14 | CLOSED para cross-campaign | La campaña de CREATE se valida; C-7 es una incompatibilidad nueva del id de sesión. |
| F-15 | CLOSED | `bitacora.md` es proyección regenerable. |
| F-16 | CLOSED | La redacción residual histórica fue retirada. |

### G

| Finding histórico | Estado final | Evidencia |
|---|---|---|
| **G-1** | **OPEN parcial** | S/N ganaron hashes, pero E sigue teniendo sólo tail-id (C-1), y TARGET no actualiza los hashes de S/N (C-2). |
| G-2 | CLOSED | El fold de rotación inicializa `base` desde CREATE. |
| G-3 | CLOSED | Target planificado-ausente se distingue de artifact confirmado-ausente. |
| **G-4** | **REGRESSED** | NK14 conserva `size > offset_final … ⇒ APPLIED` (`:4169`) frente a N31/K6 (`:1127`, `:4434`) (C-3). |
| G-5 | CLOSED | `CLASE-B` no terminal es `INVALID`; M2 ya no lo recupera como B. |
| G-6 | CLOSED | Bootstrap es por campaña. |
| G-7 | CLOSED para binding de campaña | La cabecera se liga a campaña antes de replay. |
| **G-8** | **OPEN parcial** | Existe ToolPlan, pero es ilegal en NORMAL, singular ante múltiples calls y no cubre la ventana de tools no mutantes/direct writers (C-4/C-5/C-6). |
| G-9 | CLOSED | Inventario único e igualdad exacta sustituyen las dos listas; M-1 es una contradicción de presencia del testigo, no el antiguo doble inventario. |
| G-10 | CLOSED | Unión tipada/versionada presente. |
| G-11 | CLOSED | Criterio y allowlist presentes en el kernel. |

## 4. New findings

### C-1 — E no tiene `ConfirmedPrefix` durable — Critical

**property → durable observable → crash/action sequence → broken invariant → minimal correction**

**P1/P11/P14 + N30/A45 →** `M` persiste sólo `evento_confirmado_id` (`:91`) y `fronteras_iniciales.evento_tail` sólo un id (`:225`, `:309-311`), pese a que `ConfirmedPrefix` declara E/S/N con offset+SHA (`:161-176`) **→** después de un commit, sustituir una línea confirmada anterior de `eventos.jsonl` por JSON válido de igual longitud, conservar ids/tail, crash y reiniciar; la validación a EOF parsea y el tail-id sigue casando, pero no existe hash esperado de E contra el cual comparar **→** se acepta historia confirmada distinta, violando N9/N30 y A45 **→** persistir una frontera byte+`prefix_sha256` de E en M/U y actualizarla en TARGET, o una cadena equivalente que detecte toda sustitución del prefijo; no basta el último id.

### C-2 — TARGET omite los hashes de S y N — Critical

**property → durable observable → crash/action sequence → broken invariant → minimal correction**

**P19 + NK1.1/NK9.5 →** predecesor con `(S.offset=F, S.hash=h0)`, append `APPLIED` con frontier `(F+n,h1)`, y TARGET que sólo asigna `sesion_bytes_confirmados`/`narrativa_bytes_confirmados` (`:2744-2768`) **→** PREPARE/COMMIT escribe M con offset nuevo pero hash heredado viejo; crash tras escribir M y reinicio **→** el M productivo viola `hash == sha256(bytes[0:offset])` (`:90`, `:93`, `:103-106`) y el siguiente arranque queda fail-closed después de un commit canónico **→** asignar explícitamente `sesion_prefix_sha256 := U.sesion_objetivo_frontier.prefix_sha256` y el hash final probado de N; incluir también la frontera/hashes de E si se corrige C-1, y listar el schema v2 completo en TARGET.

### C-3 — Dos autoridades para tail extra — Critical

**property → durable observable → crash/action sequence → broken invariant → minimal correction**

**P12/P15 + N31 →** `APPEND_BACKED INTENT` en F, bytes canónicos exactos en `[F:F+n]`, seguidos por bytes `x` no atribuibles **→** append `b`, escritor ajeno añade `x`, crash antes de actualizar U, reinicio **→** NK14 clasifica `APPLIED` por ventana coincidente (`:4169`), mientras N31/K6 clasifican `UNDECIDABLE` y cero escrituras (`:1127`, `:4434`) **→** el mismo estado durable ordena dos acciones, violando N10/N31 **→** reemplazar la celda de NK14 por la autoridad única `atribuir_tail`: `APPLIED` sólo si todo el suffix se explica por effects posteriores de la misma U; extra no explicado siempre `UNDECIDABLE`.

### C-4 — El schema prohíbe ToolPlan en NORMAL — Critical

**property → durable observable → crash/action sequence → broken invariant → minimal correction**

**P8 + N35 →** NORMAL en `EN_ESPERA_DE_TOOL` con un ToolCall mutante y `U.tool_plan` durable **→** sellar el plan como exige NK4.7-bis (`:1477-1518`), crash antes del primer efecto y reiniciar **→** NK1.4 sólo admite `tool_plan` para tipo `TOOL` y exige null/ausente “en el resto” (`:236`), de modo que el productor normativo de NORMAL genera una U inválida; si omite el plan, el crash post-mutación vuelve a quedar sin resultado recuperable **→** permitir y validar ToolPlan para cualquier ToolCall mutante de `NORMAL` además de `TOOL`, con condición por invocación, no por `tipo_unidad`.

### C-5 — Un ToolPlan singular e inmutable no representa múltiples ToolCalls — Critical

**property → durable observable → crash/action sequence → broken invariant → minimal correction**

**P7/P8 + N24/N35 →** NORMAL cuya respuesta del modelo contiene dos llamadas mutantes; el árbol real las recorre en un `for tc in resp.tool_calls` (`src/dm_agent/nucleo/agente.py:420-446`) y NK3-ter permite el ciclo `[...] *` (`:1264`) **→** sellar el plan de la primera, aplicar su dominio, avanzar a la segunda y crash después del segundo dominio pero antes de su `S.tool_result` **→** `tool_plan` es singular, describe una sola `tool`, args, identidad y resultado (`:1490-1501`) y es inmutable (`:236`); no puede reemplazarse ni contener el segundo resultado, por lo que recovery debe duplicar, fabricar o detenerse **→** hacer `tool_plans` append-only, uno por identidad/tool_call, o definir un batch durable completo con una entrada y resultado por call y reglas de cardinalidad/orden.

### C-6 — Tool no mutante/direct writer queda sin receta ni identidad de reanudación — Critical

**property → durable observable → crash/action sequence → broken invariant → minimal correction**

**P7/P8 + N26 →** `S.tool_call` `APPLIED`, fase de espera/producción, sin ToolPlan porque la llamada fue clasificada no mutante; los registros reales de S guardan nombre+args pero no `tool_call_id` (`src/dm_agent/persistencia/sesion.py:376-384`) **→** crash antes del dispatch o después de un append directo a N pero antes de `S.tool_result`; al reiniciar, NK8.3 prohíbe reejecutar una tool entera (`:2308-2311`), mientras el bucle necesita el `tool_call_id` original para el mensaje tool (`src/dm_agent/nucleo/agente.py:432-455`) **→** no existe next action que produzca el resultado correcto y reanude la misma interacción; peor, `consecuencia.resolver_caida` y `exploracion.resolver_accion` declaran `modifica=[]` pero llaman directamente a `registrar_entrada` (`consecuencia.py:264-265,379-400`; `exploracion.py:906-907,1002-1025`), contradiciendo la afirmación de que todas las tools mutantes pasan por `GestorTransiciones` (`:1538-1544`) **→** persistir identidad LLM, nombre, args y resultado/receta durable para **toda** invocación antes de efectos; definir explícitamente rerun sólo para un conjunto probado read-only/idempotente, y auditar mutabilidad por efectos reales, incluyendo writers directos de N, no por `modifica` ni por el conmutador solamente.

### C-7 — La cabecera real no contiene el id que el binding exige — Critical

**property → durable observable → crash/action sequence → broken invariant → minimal correction**

**P4/P5/P13/P16/P18 →** `CREATE_BACKED INTENT` con cabecera canónica `{"tipo":"sesion","campaña_id":…,"timestamp":…}` (`:2351-2357`, coincidente con `persistencia/sesion.py`) **→** crash después de publicar BEGIN y antes de CREATE; en restart, validar binding antes de replay **→** NK11.4-ter exige que la cabecera decodificada contenga/iguale el planned session id (`:3258-3269`), campo inexistente en los bytes canónicos que el productor acaba de sellar; el productor genera una U que su consumidor rechaza **→** escoger una sola representación: conforme al producto actual, ligar id por `PruebaCreate.id_esperado == ArtifactRef.id_logico == stem(ruta)` y campaña por cabecera, eliminando el requisito de id dentro de la cabecera; alternativamente versionar explícitamente la cabecera y todos sus lectores para añadir `sesion_id`.

### C-8 — La fila P20 rompe la actualización atómica APPLIED+frontier — Critical

**property → durable observable → crash/action sequence → broken invariant → minimal correction**

**P20 + N20 →** U con APPEND de S en `INTENT`, frontier F y bytes exactos físicamente presentes hasta F+n **→** crash antes de actualizar U; recovery aplica la fila P20 `:4355` y persiste sólo `efecto.APPLIED` **→** el fold exige F+n, pero la frontier durable sigue F, así que el snapshot recién publicado es `INVALID` (`:2066-2071`), contradiciendo la publicación conjunta obligatoria de NK7.3 (`:1954-1968`) **→** en P20/M17 distinguir artifact: para append del stream objetivo publicar `APPLIED` + frontier fold en la misma escritura; para N publicar su after-state/frontera correspondiente; nunca una actualización de estado aislada cuando el efecto mueve una frontera.

### M-1 — Presencia contradictoria de TestigoStorage — Moderate

**property → durable observable → crash/action sequence → broken invariant → minimal correction**

**P2/P3 + N24 →** BEGIN TOOL/CONTROL_CIERRE emitido según K1.3-ter sin `clasificacion_storage` porque “cuando existe (sólo CONTROL_BOOTSTRAP)” (`:318-322`) **→** crash inmediatamente después del BEGIN y reinicio **→** el schema principal y NK8.5 lo exigen precisamente para TOOL/CIERRE (`:229`, `:2428-2434`), por lo que un productor conforme a una cláusula es inválido bajo la otra y el aborto limpio queda inaccesible **→** borrar “sólo CONTROL_BOOTSTRAP” y declarar en K1.3-ter el mismo set cerrado `{TOOL, CONTROL_CIERRE, CONTROL_BOOTSTRAP}` usado por NK1.4/NK8.5.

## 5. False positives / reclassifications

1. **G-2, G-3, G-5, G-6, G-7, G-9, G-10 y G-11 se reclasifican CLOSED.** Sus contraejemplos anteriores sí tienen ahora una única regla ejecutable.
2. **P17 no es un fallo de crash real en el árbol actual.** `RESIDUE104_ALLOWED_WRITERS = ∅`; por tanto no conté como Critical la fila que K-A aún presenta como productor legítimo. Es una inconsistencia editorial/test de alcance, no un estado durable alcanzable por un productor autorizado.
3. **La sustitución de igual longitud en S/N sí tiene el mecanismo correcto** (`prefix_sha256`). El finding C-2 no niega esa corrección: demuestra que el COMMIT no copia el hash avanzado al nuevo M.
4. **El cross-campaign CREATE de G-7 está cerrado.** C-7 es distinto: exige simultáneamente una cabecera sin id (productor real) y un id dentro de esa cabecera (validador).
5. No se cuentan afirmaciones puramente estilísticas, nombres de helpers ni huecos sin una secuencia durable/crash concreta.

## 6. Critical

**8 Critical:** C-1 a C-8. Todos tienen arriba la cadena obligatoria `property → durable observable → crash/action sequence → broken invariant → minimal correction`.

Los cuatro que por sí solos impiden una implementación conforme son C-2 (todo commit que avanza S/N produce un M con hash obsoleto), C-4 (NORMAL no puede portar el plan que N35 le exige), C-7 (CREATE canónico no valida) y C-8 (la matriz única produce una U inválida durante recovery). C-1 y C-3 son fallos de integridad/acción única; C-5 y C-6 son fallos de exactly-once y reanudación del bucle de tools.

## 7. Moderate

**1 Moderate:** M-1. Es fail-closed/liveness y paridad productor-validador, no aceptación silenciosa de mutación corrupta.

## 8. Minor / Nit

**0.** No se incluyen observaciones sin impacto durable.

## 9. Architecture impact

**C2-LITE permanece congelada y confirmada.** Las correcciones caben dentro de sus componentes actuales:

- mantener los cinco `tipo_unidad` existentes;
- mantener `U` como único coordinador de unidad y `P` como pendiente R0-03;
- no añadir `Event v2` ni `campaña_id` a `Evento`;
- no añadir diario/coordinador nuevo;
- representar varias invocaciones como colección append-only dentro de U;
- completar M/TARGET con fronteras hash ya requeridas por el propio kernel;
- alinear CREATE con el header/layout real.

Añadir una frontera hash para E al manifest (o un ancla equivalente) es una evolución de schema/migración, no una reapertura de C2-LITE. Si se rechazase cualquier campo adicional en M, el kernel debe aportar otra ancla durable verificable; el tail-id solo no puede demostrar integridad de prefijo.

## 10. Adjudicated verdict

# **CHANGES REQUIRED — UNSOUND**

Conteo final: **8 Critical / 1 Moderate / 0 Minor**. Regresiones: **F-04**, **G-4**; abiertos parciales: **G-1**, **G-8**. Los demás F/G históricos quedan cerrados o reclassificados según §3/§5. No se aprueba implementación hasta corregir C-1…C-8 y M-1 y volver a ejecutar esta matriz sobre los estados P1–P20.
