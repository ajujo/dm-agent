"""Planificadores puros de tools read-only (W9).

El kernel exige un `ToolInvocationPlan` por **toda** invocación (NK4.7-bis reglas 3/4):
sin plan, un `ToolCall` read-only en un turno `NORMAL` dejaría su `S.tool_result` sin
pre-sellar y el batch quedaría incompleto (D-W9-03). Este módulo registra el planificador
de las tools `PUBLIC` **verificadas read-only** (`efectos_previstos == []`): el cálculo de
su resultado es una lectura pura del estado, sin APPLY que separar.

La lista `TOOLS_LECTURA` está **curada y verificada** por un test de pureza (fixture
congelado, cero bytes alterados) y **no** usa `modifica[]` como criterio (NK4.7-quater lo
prohíbe). Cualquier tool que produzca `ResultadoHerramienta.eventos` se rechaza en el
planificador: sería una mutante disfrazada.

Autoridad: kernel R1-05 NK4.7-bis/NK4.7-quater y PLAN §W9.
"""

from __future__ import annotations

from collections.abc import Callable

from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    ErrorPlanificacionUnidad,
    PlanInvocacion,
    RegistroPlanificadores,
    plan_desde_calculo,
)
from dm_agent.herramientas.registro import RegistroHerramientas

__all__ = ["TOOLS_LECTURA", "crear_registro_planificadores_lectura"]

#: Tools PUBLIC verificadas como **read-only** (sin efecto de dominio).
TOOLS_LECTURA: tuple[str, ...] = (
    "aventura.listar",
    "combate.estado",
    "combate.listar_reacciones",
    "combate.turno_actual",
    "condiciones.listar_condiciones",
    "conjuros.listar",
    "entidad.listar_frentes",
    "entidad.listar_lugares",
    "entidad.listar_objetivos",
    "entidad.listar_pistas",
    "entidad.listar_pnj",
    "ficha.leer",
    "ficha.listar",
    "ficha.validar",
    "hp_xp.consultar_estado_vital",
    "inventario.listar",
    "narrativa.reciente",
    "personaje.catalogo",
    "personaje.obtener_activo",
    "personaje.proponer",
    "personaje.validar",
    "progresion.estado",
    "reglas.prueba_generica",
    "reglas.prueba_habilidad",
    "reglas.salvacion_atributo",
)

#: Excepciones de una tool read-only que se traducen a un plan `ok=False` en vez de
#: propagarse (nunca un `except Exception` genérico: el planificador no oculta bugs).
_ERRORES_LECTURA = (TypeError, ValueError, KeyError, RuntimeError, OSError)


def _planificador_lectura(
    tool: object,
) -> Callable[[ContextoPlanificacion, Invocacion], PlanInvocacion]:
    """Planificador puro de una tool read-only: calcula el resultado **sin mutar**."""

    def plan(ctx: ContextoPlanificacion, inv: Invocacion) -> PlanInvocacion:
        try:
            resultado = tool.ejecutar(None, **inv.args_canonicos)  # type: ignore[attr-defined]
        except _ERRORES_LECTURA as exc:
            return plan_desde_calculo(
                tool=inv.tool_name,
                args_canonicos=inv.args_canonicos,
                ctx=ctx,
                ok=False,
                datos={},
                errores=[f"lectura falló: {type(exc).__name__}: {exc}"],
                entrada=None,
                invocation_id=inv.invocation_id,
            )
        if resultado.eventos:
            raise ErrorPlanificacionUnidad(
                f"la tool {inv.tool_name!r} declarada read-only produjo eventos de dominio: "
                "no es separable PLAN/APPLY (fail-closed, NK4.7-quater)"
            )
        return plan_desde_calculo(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=resultado.ok,
            datos=resultado.datos,
            errores=resultado.errores,
            entrada=None,
            invocation_id=inv.invocation_id,
        )

    return plan


def crear_registro_planificadores_lectura(
    registro: RegistroHerramientas,
) -> RegistroPlanificadores:
    """Registra el planificador read-only de cada tool de `TOOLS_LECTURA` presente.

    No registra una tool ausente y no toca el registro de tools: sólo produce planes
    `mutante=False`. W9 lo fusiona con `crear_registro_planificadores` para que **toda**
    tool `PUBLIC` tenga routing normativo o rechazo explícito (D-W9-03).
    """
    reg = RegistroPlanificadores()
    for interno in TOOLS_LECTURA:
        if interno not in registro:
            continue
        reg.registrar(interno, _planificador_lectura(registro.obtener(interno)))
    return reg
