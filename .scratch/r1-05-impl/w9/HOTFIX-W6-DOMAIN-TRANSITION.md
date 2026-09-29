# HOTFIX W6 — TRANSICIONES DE DOMINIO (`DOMAIN_TRANSITION_STATE`)

> Corrección retroactiva dentro de W9, **no** wave nueva (precedente §15 del review:
> una capa cerrada se corrige de forma aditiva cuando un consumidor posterior demuestra
> un defecto). Descubierta por el consumidor W9 al intentar enrutar las mutantes de
> dominio. Sin commit, sin W10+.

## Defecto reproducido (antes)

Sonda read-only del review: un `EfectoPersistido` `EVENT_BACKED` con
`dueño_escritor.writer_family == "GestorTransiciones"` y `after_state
DOMAIN_TRANSITION_STATE` era **rechazado** por el productor físico:

```
ErrorProductorUnidad: familia de writer desconocida 'GestorTransiciones' (fail-closed)
```

`_FAMILIAS_FISICAS` no la incluía; `ejecutar_efecto_fisico` sólo mutaba `S`/`N`/`E`/CREATE;
`clasificar_efecto` no consumía el `after_state` de dominio; `publicar_invocacion_planificada`
no inscribía la transición.

## Corrección acotada (después)

En `src/dm_agent/estado/coordinador.py`, **sin** tocar `estado/transicion.py` (R0-03 intacto):

1. `_FAMILIAS_FISICAS` incluye `"GestorTransiciones"`.
2. `_transiciones_fisicas(raiz)` construye el conmutador R0-03 **con** `combate_gestor` y
   `entidades_gestor` (sin ellos `guardar_combate`/`guardar_entidad` fallan cerrado).
3. `_ejecutar_transicion_dominio(efecto, raiz, campaña_id)`: APPLY físico que deriva TODO
   del efecto durable sellado y delega **íntegro** en R0-03:
   - `after_state` → ruta + `valor_esperado_canonico` (oráculo);
   - `prueba.eventos` → lote de eventos (1..N = **una** transición atómica);
   - `argumentos_normalizados` → `operacion` + `tool` + `referencia` (activo.json) +
     `tipo_entidad` + `modelo_canonico` (candidato cuando difiere del agregado).
   Llama `guardar_ficha` / `guardar_combate` / `guardar_entidad` / `guardar_aventura` /
   `cambiar_estado_aventura`. **No** reimplementa ninguno.
4. `clasificar_efecto` → `_clasificar_evento` aplica `_cross_check_dominio`: la prueba
   agregada decide `NOT_APPLIED`/`UNDECIDABLE`/`INTEGRITY_ERROR`; si es `APPLIED`, el
   after-state se consume como integridad (`ruta` ausente/ilegible ⇒ `UNDECIDABLE`;
   contenido ≠ `valor_esperado_canonico` ⇒ `INTEGRITY_ERROR`; exacto ⇒ `APPLIED`).
5. `recover_effect` ejecuta `reparar_r0_03()` (paso 0.a) para toda transición de dominio
   **antes** de adjudicar; el replay reusa el mismo `ejecutar_efecto_fisico`.

## Qué NO se tocó

`estado/transicion.py` (R0-03 byte a byte), `tool_batches`, identidad
(`batch_id`/`invocation_id`), `effect_seq`, `validar_U`, `version_schema=2` (F-08).
Sin schema durable nuevo: se reutilizan `AfterStateDomainTransition`, `PruebaEvento`,
`DueñoEscritor` y `ReplayEnvelope.argumentos_normalizados`, ya existentes.

## Evidencia (tests reales con `tmp_path`)

`tests/test_w6_domain_transition.py`:

- `test_dominio_apply_fisico_una_vez` — APPLY una vez, retry idempotente.
- `test_dominio_classifier_after_state` — APPLIED / NOT_APPLIED / INTEGRITY_ERROR.
- `test_dominio_sensibilidad_executor` — S1: sin la rama, no escribe la ficha.
- `test_dominio_clamp_preservado` — el candidato sellado se escribe tal cual.
- `test_w6_multi_evento_una_transicion` — 2 eventos = 1 escritura de estado.
- `test_w9_combate_iniciar_referencia_sellada` — `activo.json` `marcar` sellada.
- `test_w9_rng_sellado_no_reroll_en_apply` — APPLY no re-tira.
