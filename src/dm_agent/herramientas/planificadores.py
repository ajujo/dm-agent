"""Registro interno de planificadores puros reales (W7).

Conecta las tres tools reales (consecuencia / exploracion / escena) al seam puro
`RegistroPlanificadores` de W7. **No** es un registry público de tools ni un
capability gate (W8b): es un mapa interno `tool_name → PlanificadorTool` que produce
`PlanInvocacion` **sin** ejecutar APPLY ni escribir. La aplicación productiva
(ctx.tx/JOIN, routing por coordinator, writers legacy) es de W9.

Autoridad: kernel R1-05 NK4.7-bis/NK4.7-quater y PLAN §W7 (split W7/W9).
"""

from __future__ import annotations

from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import RegistroPlanificadores
from dm_agent.herramientas.consecuencia import crear_planificador_consecuencia
from dm_agent.herramientas.escena import crear_planificador_escena
from dm_agent.herramientas.exploracion import (
    crear_planificador_exploracion,
    crear_planificador_tirada_habilidad,
)

__all__ = ["crear_registro_planificadores"]


def crear_registro_planificadores(gestor_estado: GestorEstado) -> RegistroPlanificadores:
    """Registra los planificadores puros de las tools reales (W7).

    El `gestor_estado` se usa **sólo para leer** estado (ficha) en el cálculo puro; los
    planificadores no escriben ni ejecutan la tool. Un `tool_name` no registrado sigue
    siendo fail-closed en `RegistroPlanificadores.obtener`.
    """
    registro = RegistroPlanificadores()
    registro.registrar(
        "consecuencia.resolver_caida", crear_planificador_consecuencia(gestor_estado)
    )
    registro.registrar("exploracion.resolver_accion", crear_planificador_exploracion(gestor_estado))
    registro.registrar(
        "exploracion.tirada_habilidad", crear_planificador_tirada_habilidad(gestor_estado)
    )
    registro.registrar("escena.transicionar", crear_planificador_escena(gestor_estado))
    return registro
