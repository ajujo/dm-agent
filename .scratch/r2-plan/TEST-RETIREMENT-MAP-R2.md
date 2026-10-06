# TEST-RETIREMENT-MAP-R2 — inventario test-por-test (M3)

> **PLAN artifact.** No es un test. No modifica tests. Base `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`.
> Cierra M3 del review `.scratch/r2-plan/VERIFICACION-SOL-PLAN-R2.md`.
>
> Suites inventariadas: `tests/test_escena_transicionar_f5101.py` (68),
> `tests/test_escena_transicionar_f5102.py` (38), `tests/test_scene_durable_ownership.py` (6).
> **Total: 112 defs.**

Acciones:
- **KEEP**: la propiedad y el setup no cambian; el test entra en W5 sin edición funcional.
- **MIGRATE**: misma propiedad vigente; cambia el setup/fuente (`ESCENAS` → fixture) o la
  aserción se adapta al contrato estructurado. Mismo nodeid.
- **REPLACE**: la representación/propiedad protegida cambia (p. ej. unknown ya no crea escena
  genérica, o el test asertaba el símbolo `ESCENAS`). Se retira el def viejo con
  `retirar_prueba.py` y se añade un def nuevo que conserva la propiedad. Nunca borrado neto.
- **RETIRE**: la propiedad ha dejado de existir por autoridad y no hay reemplazo. **Ninguno.**

## Recuento

| acción | n |
|---|---|
| KEEP | **44** |
| MIGRATE | **46** |
| REPLACE | **22** |
| RETIRE | **0** |
| **total** | **112** |

Defs que usan el símbolo `ESCENAS` directamente: **20**
(`TestEscenasDefinidas` 11, `TestEscenasNuevas` 4, `TestEstructuraCampos` 2,
`test_cambia_hp_siempre_false` 1, `test_escenas_existentes_efectos_vacios` 1,
`test_no_texto_dano_en_nuevas` 1). El resto son *behavior-only*.

> **Nota M3-01:** este artefacto contabiliza **defs**; la equivalencia estricta
> (`P_before == P_after`, 0 pérdida) se contabiliza en
> `.scratch/r2-plan/PROPERTY-EQUIVALENCE-MAP-R2.md` (45 propiedades). Ambas tablas son
> complementarias; ninguna sustituye a la otra.

## Contabilidad de propiedades (M3.6)

- `properties_before` = 112 defs.
- `properties_after` = 112 defs (44 intactos + 46 migrados + 22 reemplazados).
- `retired_properties with authority` = 0.
- **Pérdida de propiedad inexplicada = 0.**
- Cambio de propiedad por autoridad: 3 defs que canonizaban el fallback de escena genérica
  (`test_destino_desconocido_ok`, `test_destino_desconocido_escena_generica`,
  `test_normalizar_destino_desconocido`, `test_destino_desconocido_tiene_ambas_claves`) pasan a
  proteger el nuevo contrato `unknown ⇒ ok=False` (DoD R2). Son REPLACE, no RETIRE.

---

## `tests/test_escena_transicionar_f5101.py` (68)

| # | nodeid (clase::test) | propiedad | usa ESCENAS | acción | destino |
|---|---|---|---|---|---|
| 1 | TestToolExiste::test_clase_tool_existe | tool existe | no | KEEP | — |
| 2 | TestToolExiste::test_fabrica_crea_tool | factory | no | KEEP | — |
| 3 | TestToolExiste::test_nombre_tool | nombre interno/API | no | KEEP | — |
| 4 | TestToolExiste::test_descripcion_tool | descripción | no | KEEP | — |
| 5 | TestToolExiste::test_schema_requeridos | required/extra | no | KEEP | — |
| 6 | TestToolExiste::test_disponible | disponibilidad | no | KEEP | — |
| 7 | TestTransicionDestinosConocidos::test_pasillo_humedo | destino conocido | no | MIGRATE | fixture A |
| 8 | TestTransicionDestinosConocidos::test_tunel_estrecho | destino conocido | no | MIGRATE | fixture A |
| 9 | TestTransicionDestinosConocidos::test_escalera_mohosa | destino conocido | no | MIGRATE | fixture A |
| 10 | TestTransicionDestinosConocidos::test_cruce_iluminado | destino conocido | no | MIGRATE | fixture A |
| 11 | TestTransicionDestinosConocidos::test_sotano | destino conocido | no | MIGRATE | fixture A |
| 12 | TestTransicionDestinosConocidos::test_con_ruta | ruta opcional | no | MIGRATE | fixture A |
| 13 | TestTransicionDestinosConocidos::test_con_origen | origen opcional | no | MIGRATE | fixture A |
| 14 | TestTransicionDestinosConocidos::test_con_enfoque | enfoque | no | MIGRATE | fixture A |
| 15 | TestTransicionDestinosConocidos::test_cambia_escena_por_defecto | cambia_escena default | no | MIGRATE | fixture A |
| 16 | TestTransicionDestinosConocidos::test_ganchos_incluidos | ganchos | no | MIGRATE | fixture A |
| 17 | TestDestinoDesconocido::test_destino_desconocido_ok | `ok` en desconocido | no | REPLACE | `unknown ⇒ ok=False` |
| 18 | TestDestinoDesconocido::test_destino_desconocido_escena_generica | escena genérica | no | REPLACE | `unknown ⇒ ok=False` |
| 19 | TestAliasDestino::test_alias_puerta | alias puerta | no | MIGRATE | `Acceso.alias` |
| 20 | TestAliasDestino::test_alias_luz | alias luz | no | MIGRATE | `Acceso.alias` |
| 21 | TestAliasDestino::test_alias_tunel | alias túnel | no | MIGRATE | `Acceso.alias` |
| 22 | TestAliasDestino::test_alias_escalera | alias escalera | no | MIGRATE | `Acceso.alias` |
| 23 | TestAliasDestino::test_alias_sotano | alias sótano | no | MIGRATE | `Acceso.alias` |
| 24 | TestAliasDestino::test_normalizar_destino_exacto | normalización exacta | no | MIGRATE | resolver por id |
| 25 | TestAliasDestino::test_normalizar_destino_alias | normalización alias | no | MIGRATE | resolver por alias |
| 26 | TestAliasDestino::test_normalizar_destino_desconocido | normalización libre | no | REPLACE | `unknown ⇒ ok=False` |
| 27 | TestRegistroNarrativo::test_registra_entrada | append narrativa | no | KEEP | — |
| 28 | TestRegistroNarrativo::test_tipo_transicion_escena | tipo `transicion_escena` | no | KEEP | — |
| 29 | TestRegistroNarrativo::test_contiene_origen_y_destino | tags[1] | no | KEEP | — |
| 30 | TestNoModificaEstado::test_no_cambia_hp | no HP | no | KEEP | — |
| 31 | TestNoModificaEstado::test_no_consumo_inventario | no inventario | no | KEEP | — |
| 32 | TestNoModificaEstado::test_no_inicia_combate | no combate | no | KEEP | — |
| 33 | TestNoModificaEstado::test_no_aplica_dano | no daño | no | KEEP | — |
| 34 | TestNoModificaEstado::test_no_texto_dano_en_escena | sin texto de daño | no | KEEP | — |
| 35 | TestValidacion::test_sin_campaña_id | falta campaña | no | KEEP | — |
| 36 | TestValidacion::test_sin_personaje_id | falta personaje | no | KEEP | — |
| 37 | TestValidacion::test_sin_destino | falta destino | no | KEEP | — |
| 38 | TestValidacion::test_hp_cero | HP 0 bloquea | no | KEEP | — |
| 39 | TestPromptTransicion::test_contiene_seccion_transiciones | prompt sección | no | MIGRATE | prompt estructurado |
| 40 | TestPromptTransicion::test_contiene_escena_transicionar | prompt tool | no | MIGRATE | prompt estructurado |
| 41 | TestPromptTransicion::test_distingue_fuerzo_cruzo | no confundir | no | MIGRATE | prompt estructurado |
| 42 | TestPromptTransicion::test_distingue_me_acerco_entro | no confundir | no | MIGRATE | prompt estructurado |
| 43 | TestPromptTransicion::test_no_inicia_combate | prompt combate | no | MIGRATE | prompt estructurado |
| 44 | TestPromptTransicion::test_ofrece_opciones | prompt opciones | no | MIGRATE | prompt estructurado |
| 45 | TestSeleccionContextualF5101::test_cruzo_la_puerta | selección | no | KEEP | — |
| 46 | TestSeleccionContextualF5101::test_entro_en_el_tunel | selección | no | KEEP | — |
| 47 | TestSeleccionContextualF5101::test_subo_la_escalera | selección | no | KEEP | — |
| 48 | TestSeleccionContextualF5101::test_avanzo_hacia_la_luz | selección | no | KEEP | — |
| 49 | TestSeleccionContextualF5101::test_tomo_el_pasillo_izquierda | selección | no | KEEP | — |
| 50 | TestSeleccionContextualF5101::test_vuelvo_al_sotano | selección | no | KEEP | — |
| 51 | TestSeleccionContextualF5101::test_no_rompe_fuerzo_la_puerta | no sobre-exponer | no | KEEP | — |
| 52 | TestSeleccionContextualF5101::test_no_rompe_me_acerco_en_silencio | no sobre-exponer | no | KEEP | — |
| 53 | TestSeleccionContextualF5101::test_no_rompe_busco_una_salida | no sobre-exponer | no | KEEP | — |
| 54 | TestSeleccionContextualF5101::test_no_rompe_escucho_atentamente | no sobre-exponer | no | KEEP | — |
| 55 | TestSeleccionContextualF5101::test_no_rompe_consumible_inventario | no sobre-exponer | no | KEEP | — |
| 56 | TestSeleccionContextualF5101::test_no_rompe_ataque | no sobre-exponer | no | KEEP | — |
| 57 | TestSeleccionContextualF5101::test_no_rompe_descanso | no sobre-exponer | no | KEEP | — |
| 58 | TestEscenasDefinidas::test_todas_escenas_tienen_id | id de escena | **sí** | REPLACE | fixture A eq. |
| 59 | TestEscenasDefinidas::test_todas_escenas_tienen_nombre | nombre | **sí** | REPLACE | fixture A eq. |
| 60 | TestEscenasDefinidas::test_todas_escenas_tienen_descripcion | descripción | **sí** | REPLACE | fixture A eq. |
| 61 | TestEscenasDefinidas::test_todas_escenas_tienen_opciones | opciones | **sí** | REPLACE | fixture A eq. |
| 62 | TestEscenasDefinidas::test_todas_escenas_tienen_riesgos | riesgos | **sí** | REPLACE | fixture A eq. |
| 63 | TestEscenasDefinidas::test_cinco_escenas | `len==8` | **sí** | REPLACE | fixture A eq. |
| 64 | TestEscenasDefinidas::test_escenas_incluyen_sotano | miembro | **sí** | REPLACE | fixture A eq. |
| 65 | TestEscenasDefinidas::test_escenas_incluyen_pasillo_humedo | miembro | **sí** | REPLACE | fixture A eq. |
| 66 | TestEscenasDefinidas::test_escenas_incluyen_tunel_estrecho | miembro | **sí** | REPLACE | fixture A eq. |
| 67 | TestEscenasDefinidas::test_escenas_incluyen_escalera_mohosa | miembro | **sí** | REPLACE | fixture A eq. |
| 68 | TestEscenasDefinidas::test_escenas_incluyen_cruce_iluminado | miembro | **sí** | REPLACE | fixture A eq. |

## `tests/test_escena_transicionar_f5102.py` (38)

| # | nodeid | propiedad | usa ESCENAS | acción | destino |
|---|---|---|---|---|---|
| 69 | TestEscenasNuevas::test_camara_sellada_existe | miembro + campos | **sí** | REPLACE | fixture A eq. |
| 70 | TestEscenasNuevas::test_pozo_seco_existe | miembro + campos | **sí** | REPLACE | fixture A eq. |
| 71 | TestEscenasNuevas::test_biblioteca_derruida_existe | miembro + campos | **sí** | REPLACE | fixture A eq. |
| 72 | TestEscenasNuevas::test_ocho_escenas | `len==8` | **sí** | REPLACE | fixture A eq. |
| 73 | TestEstructuraCampos::test_todas_tienen_condiciones_de_acceso | campo condiciones | **sí** | REPLACE | fixture A eq. |
| 74 | TestEstructuraCampos::test_todas_tienen_efectos_de_entrada | campo efectos | **sí** | REPLACE | fixture A eq. |
| 75 | TestCondicionesAcceso::test_camara_sellada_sin_llave | bloqueo sin llave | no | MIGRATE | `Cerradura.requisito` |
| 76 | TestCondicionesAcceso::test_camara_sellada_con_llave | entrada con llave | no | MIGRATE | `Cerradura.requisito` |
| 77 | TestCondicionesAcceso::test_biblioteca_derruida_con_atado | bloqueo `atado` | no | MIGRATE | `Requisito(CONDICION)` |
| 78 | TestCondicionesAcceso::test_biblioteca_derruida_sin_atado | entrada sin `atado` | no | MIGRATE | `Requisito(CONDICION)` |
| 79 | TestCondicionesAcceso::test_pozo_seco_sin_condiciones | sin condiciones | no | MIGRATE | fixture A |
| 80 | TestCondicionesAcceso::test_destino_desconocido_tiene_ambas_claves | claves en desconocido | no | REPLACE | `unknown ⇒ ok=False` |
| 81 | TestEfectosEntrada::test_camara_sellada_efectos | efectos | no | MIGRATE | fixture A |
| 82 | TestEfectosEntrada::test_pozo_seco_efectos | efectos | no | MIGRATE | fixture A |
| 83 | TestEfectosEntrada::test_biblioteca_derruida_efectos | efectos | no | MIGRATE | fixture A |
| 84 | TestEfectosEntrada::test_cambia_hp_siempre_false | no HP | **sí** | MIGRATE | fixture A |
| 85 | TestEfectosEntrada::test_escenas_existentes_efectos_vacios | efectos vacíos | **sí** | REPLACE | fixture A eq. |
| 86 | TestRegistroEfectos::test_menciona_efectos_camara | narrativa efectos | no | MIGRATE | fixture A |
| 87 | TestRegistroEfectos::test_no_menciona_efectos_si_vacios | narrativa sin efectos | no | MIGRATE | fixture A |
| 88 | TestNoRegresionF5101::test_no_cambia_hp | invariante no HP | parcial | MIGRATE | fixture A |
| 89 | TestNoRegresionF5101::test_no_consumo_inventario | invariante no inventario | parcial | MIGRATE | fixture A |
| 90 | TestNoRegresionF5101::test_no_inicia_combate | invariante no combate | parcial | MIGRATE | fixture A |
| 91 | TestNoRegresionF5101::test_no_texto_dano_en_nuevas | invariante no daño | **sí** (itera) | MIGRATE | fixture A |
| 92 | TestSeleccionContextualF5102::test_entro_en_la_camara_sellada | selección | no | KEEP | — |
| 93 | TestSeleccionContextualF5102::test_bajo_al_pozo_seco | selección | no | KEEP | — |
| 94 | TestSeleccionContextualF5102::test_reviso_la_biblioteca_derruida | selección | no | KEEP | — |
| 95 | TestSeleccionContextualF5102::test_pregunta_por_el_pozo_no_expone_transicion | no sobre-exponer | no | KEEP | — |
| 96 | TestSeleccionContextualF5102::test_investigo_la_biblioteca_no_expone_transicion | no sobre-exponer | no | KEEP | — |
| 97 | TestSeleccionContextualF5102::test_busco_trampas_en_la_biblioteca | no sobre-exponer | no | KEEP | — |
| 98 | TestSeleccionContextualF5102::test_busco_salida_del_pozo | no sobre-exponer | no | KEEP | — |
| 99 | TestPromptF5102::test_contiene_condiciones_de_acceso | prompt condiciones | no | MIGRATE | prompt estructurado |
| 100 | TestPromptF5102::test_contiene_efectos_de_entrada | prompt efectos | no | MIGRATE | prompt estructurado |
| 101 | TestPromptF5102::test_mantiene_seccion_transiciones | prompt sección | no | MIGRATE | prompt estructurado |
| 102 | TestPromptF5102::test_mantiene_escena_transicionar | prompt tool | no | MIGRATE | prompt estructurado |
| 103 | TestPromptF5102::test_mantiene_cruzo_la_puerta | prompt ejemplo | no | MIGRATE | prompt estructurado |
| 104 | TestPromptF5102::test_mantiene_me_acerco_al_tunel | prompt ejemplo | no | MIGRATE | prompt estructurado |
| 105 | TestPromptF5102::test_mantiene_no_inicies_combate | prompt combate | no | MIGRATE | prompt estructurado |
| 106 | TestPromptF5102::test_mantiene_ofrece_opciones | prompt opciones | no | MIGRATE | prompt estructurado |

## `tests/test_scene_durable_ownership.py` (6)

| # | nodeid | propiedad | usa ESCENAS | acción | destino |
|---|---|---|---|---|---|
| 107 | test_escena_transicionar_inscribe_subop_semantica | subop `APPEND_BACKED` | no | KEEP | — |
| 108 | test_escena_applied_conserva_identidad_y_destino | identidad + destino APPLIED | no | KEEP | — |
| 109 | test_escena_target_solo_avanza_con_applied | solo APPLIED avanza | no | KEEP | — |
| 110 | test_escena_target_toma_la_de_mayor_effect_seq | mayor effect_seq | no | KEEP | — |
| 111 | test_commit_materializa_m_escena_actual | `M.escena_actual` | no | KEEP | — |
| 112 | test_crash_tras_apply_antes_de_commit_recovery_m_escena | recovery escena | no | KEEP | — |

> 107–112 son el contrato durable de R1-05 y **deben permanecer verdes**; W6 añadirá sus
> análogos de capítulo (M1.13) sin modificar estas propiedades.

---

## Reglas de retirada (M3.2–M3.5)

- **REPLACE** (22): se retira el def viejo con
  `python scripts/retirar_prueba.py --id <nodeid> --ref "R2-06: unknown≠genérica / símbolo ESCENAS"`;
  se añade el def nuevo que conserva la propiedad (nodo nuevo en `linea_base.jsonl`).
- **MIGRATE** (46): mismo nodeid, cuerpo adaptado a la fixture; no cambia la fuerza del
  aserto. Si una migración debilitara una comprobación, sería `cambiado_no_debil` rojo y
  obliga a re-diagnóstico.
- **KEEP** (44): sin edición funcional.
- **RETIRE** (0).
- Prohibido `git rm`/borrado masivo de tests fuera de este mapa.
- `python scripts/check_linea_base.py` verde **sin re-anclar** como gate de W5.

---

## Resultado

- Cobertura de propiedades **sin pérdida neta**: 0 pérdida inexplicada.
- Ninguna propiedad de comportamiento no-atada a `ESCENAS` se pierde (KEEP+MIGRATE = 90).
- Las 4 propiedades que cambian por autoridad (unknown ⇒ `ok=False`) quedan cubiertas por
  REPLACE.
