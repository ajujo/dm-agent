# Inventario productivo de tools (W9, post-F-08)

Generado desde el registro REAL (`_crear_registro`) + registro combinado de
planificadores W7 + read-only W9 + admisión de respuesta W9.

`TOTAL=62 PUBLIC=61 INTERNAL=1 read-only=16 con_planner=61 fail_closed_sin_routing=0`

| tool (interno) | nombre API | capacidad | lectura/mutante | planner | routing W9 |
|---|---|---|---|---|---|
| aventura.archivar | aventura_archivar | PUBLIC | mutating | yes | W9 mutating planner |
| aventura.crear | aventura_crear | PUBLIC | mutating | yes | W9 mutating planner |
| aventura.listar | aventura_listar | PUBLIC | read-only | yes | W9 read-only planner |
| aventura.pausar | aventura_pausar | PUBLIC | mutating | yes | W9 mutating planner |
| aventura.seleccionar | aventura_seleccionar | PUBLIC | mutating | yes | W9 mutating planner |
| combate.atacar_enemigo | combate_atacar_enemigo | PUBLIC | mutating | yes | W9 mutating planner |
| combate.atacar_personaje | combate_atacar_personaje | PUBLIC | mutating | yes | W9 mutating planner |
| combate.avanzar_turno | combate_avanzar_turno | PUBLIC | mutating | yes | W9 mutating planner |
| combate.añadir_enemigo | combate_anadir_enemigo | PUBLIC | mutating | yes | W9 mutating planner |
| combate.daño_enemigo | combate_dano_enemigo | PUBLIC | mutating | yes | W9 mutating planner |
| combate.estado | combate_estado | PUBLIC | read-only | yes | W9 read-only planner |
| combate.iniciar | combate_iniciar | PUBLIC | mutating | yes | W9 mutating planner |
| combate.listar_reacciones | combate_listar_reacciones | PUBLIC | read-only | yes | W9 read-only planner |
| combate.proponer_reaccion | combate_proponer_reaccion | PUBLIC | mutating | yes | W9 mutating planner |
| combate.registrar_accion_turno | combate_registrar_accion_turno | PUBLIC | mutating | yes | W9 mutating planner |
| combate.resolver_reaccion | combate_resolver_reaccion | PUBLIC | mutating | yes | W9 mutating planner |
| combate.terminar | combate_terminar | PUBLIC | mutating | yes | W9 mutating planner |
| combate.tirar_iniciativa | combate_tirar_iniciativa | PUBLIC | mutating | yes | W9 mutating planner |
| combate.turno_actual | combate_turno_actual | PUBLIC | read-only | yes | W9 read-only planner |
| condiciones.aplicar_condicion | condiciones_aplicar_condicion | PUBLIC | mutating | yes | W9 mutating planner |
| condiciones.listar_condiciones | condiciones_listar_condiciones | PUBLIC | read-only | yes | W9 read-only planner |
| condiciones.retirar_condicion | condiciones_retirar_condicion | PUBLIC | mutating | yes | W9 mutating planner |
| consecuencia.resolver_caida | consecuencia_resolver_caida | PUBLIC | mutating | yes | W9-W7 planner |
| dados.tirar | dados_tirar | PUBLIC | mutating | yes | W9 mutating planner |
| entidad.guardar_frente | entidad_guardar_frente | PUBLIC | mutating | yes | W9 mutating planner |
| entidad.guardar_lugar | entidad_guardar_lugar | PUBLIC | mutating | yes | W9 mutating planner |
| entidad.guardar_objetivo | entidad_guardar_objetivo | PUBLIC | mutating | yes | W9 mutating planner |
| entidad.guardar_pista | entidad_guardar_pista | PUBLIC | mutating | yes | W9 mutating planner |
| entidad.guardar_pnj | entidad_guardar_pnj | PUBLIC | mutating | yes | W9 mutating planner |
| entidad.listar_frentes | entidad_listar_frentes | PUBLIC | read-only | yes | W9 read-only planner |
| entidad.listar_lugares | entidad_listar_lugares | PUBLIC | read-only | yes | W9 read-only planner |
| entidad.listar_objetivos | entidad_listar_objetivos | PUBLIC | read-only | yes | W9 read-only planner |
| entidad.listar_pistas | entidad_listar_pistas | PUBLIC | read-only | yes | W9 read-only planner |
| entidad.listar_pnj | entidad_listar_pnj | PUBLIC | read-only | yes | W9 read-only planner |
| escena.transicionar | escena_transicionar | PUBLIC | mutating | yes | W9-W7 planner |
| exploracion.resolver_accion | exploracion_resolver_accion | PUBLIC | mutating | yes | W9-W7 planner |
| exploracion.tirada_habilidad | exploracion_tirada_habilidad | PUBLIC | mutating | yes | W9-W7 planner |
| ficha.actualizar | ficha_actualizar | PUBLIC | mutating | yes | W9 mutating planner |
| ficha.guardar | ficha_guardar | PUBLIC | mutating | yes | W9 mutating planner |
| ficha.leer | ficha_leer | PUBLIC | read-only | yes | W9 read-only planner |
| ficha.listar | ficha_listar | PUBLIC | read-only | yes | W9 read-only planner |
| ficha.validar | ficha_validar | PUBLIC | read-only | yes | W9 read-only planner |
| hp_xp.aplicar_curacion | hp_xp_aplicar_curacion | PUBLIC | mutating | yes | W9 mutating planner |
| hp_xp.aplicar_daño | hp_xp_aplicar_dano | PUBLIC | mutating | yes | W9 mutating planner |
| hp_xp.aplicar_descanso | hp_xp_aplicar_descanso | PUBLIC | mutating | yes | W9 mutating planner |
| hp_xp.consultar_estado_vital | hp_xp_consultar_estado_vital | PUBLIC | read-only | yes | W9 read-only planner |
| hp_xp.estabilizar_personaje | hp_xp_estabilizar_personaje | PUBLIC | mutating | yes | W9 mutating planner |
| hp_xp.otorgar_xp | hp_xp_otorgar_xp | PUBLIC | mutating | yes | W9 mutating planner |
| hp_xp.tirar_salvacion_muerte | hp_xp_tirar_salvacion_muerte | PUBLIC | mutating | yes | W9 mutating planner |
| inventario.añadir | inventario_anadir | PUBLIC | mutating | yes | W9 mutating planner |
| inventario.desequipar | inventario_desequipar | PUBLIC | mutating | yes | W9 mutating planner |
| inventario.equipar | inventario_equipar | PUBLIC | mutating | yes | W9 mutating planner |
| inventario.listar | inventario_listar | PUBLIC | read-only | yes | W9 read-only planner |
| inventario.quitar | inventario_quitar | PUBLIC | mutating | yes | W9 mutating planner |
| inventario.usar_consumible_curacion | inventario_usar_consumible_curacion | PUBLIC | mutating | yes | W9 mutating planner |
| narrativa.reciente | narrativa_reciente | PUBLIC | read-only | yes | W9 read-only planner |
| narrativa.registrar | narrativa_registrar | PUBLIC | mutating | yes | W9 mutating planner |
| resumen.entradas | resumen_entradas | PUBLIC | mutating | yes | W9 mutating planner |
| resumen.texto | resumen_texto | PUBLIC | mutating | yes | W9 mutating planner |
| sesion.cerrar | sesion_cerrar | PUBLIC | mutating | yes | W9 mutating planner |
| sesion.cerrar_texto | sesion_cerrar_texto | PUBLIC | mutating | yes | W9 mutating planner |
| turno.confirmar | turno_confirmar | INTERNAL | mutating | no | INTERNAL (commit W5) |

## Cierre D-W9-03 (IMPLEMENTATION BACKFILL)

| métrica | valor real |
|---|---|
| TOTAL tools | 62 |
| PUBLIC | 61 |
| INTERNAL | 1 (`turno.confirmar`, vía seam INTERNAL) |
| PUBLIC read-only routed | 16 |
| PUBLIC mutating routed | 45 (ficha 2, hp_xp 6, inventario 5, condiciones 2, entidades 5, aventura 4, combate 11, narrativa 1, resumen 2, sesión 2, dados 1, + los 4 de W7) |
| PUBLIC unsupported | **0** |
| legacy mutating fallback | **0** (el camino `M` v2 nunca usa `tool.ejecutar()` como APPLY) |
| future owner / W9-bis | **0** |

Los 41 mutantes antes «sin routing — fail-closed» pasaron a **W9 mutating planner**;
los 11 de combate añaden además `referencia` (`activo.json`) sellada en
`argumentos_normalizados` y RNG sellado en PLAN. `_batch_completo` (F-08) ya era general.
