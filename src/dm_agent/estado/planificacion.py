"""Planificación durable de tool calls (W7, NK4.7-bis/ter/quater).

Este módulo contiene la parte **PURA** de la planificación (PLAN ≠ APPLY): la
construcción determinista del `LLMToolBatch` a partir de una respuesta del LLM y
la representación de lo que una invocación planea (`PlanInvocacion`). **No** toca
disco, **no** inscribe efectos y **no** ejecuta herramientas.

La publicación durable (`U.tool_batch`, `U.tool_plans`) y la ejecución viven en
`estado/coordinador.py`: este módulo nunca construye un `TurnoPendiente`.

Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK4.7-bis,
NK4.7-ter, NK4.7-quater) y PLAN §W7.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.narrativa import EntradaNarrativa
from dm_agent.esquemas.unidad import Invocacion, LLMToolBatch
from dm_agent.nucleo.identidad import batch_id, invocation_id


class ErrorPlanificacionUnidad(Exception):
    """Error base de la planificación durable de tool calls (W7)."""


@dataclass(frozen=True)
class LlamadaLLM:
    """Una `tool_call` cruda de la respuesta del LLM (antes de toda validación).

    `args_canonicos` son los argumentos ya normalizados/validados que entran en el
    batch. `model_tool_call_id` es el `id` del proveedor **si lo aportó**; se
    conserva como información adicional, nunca como identidad primaria
    (NK4.7-ter).
    """

    tool_name: str
    args_canonicos: dict[str, Any]
    model_tool_call_id: str | None = None


@dataclass(frozen=True)
class ContextoPlanificacion:
    """Contexto read-only que recibe un planificador puro (W7).

    **No** da acceso a disco ni a estado mutable del coordinador: el planificador
    debe ser determinista con estos datos más `args_canonicos` (PLAN ≠ APPLY).
    `timestamp` es el sello temporal determinista del plan (recovery usa uno derivado
    del `turno_tx_id`; nunca reloj).
    """

    campaña_id: str
    turno_tx_id: str
    sesion_objetivo_id: str | None = None
    timestamp: str = ""


@dataclass(frozen=True)
class PlanInvocacion:
    """Resultado PURO de planificar UNA invocación (NK4.7-bis regla 5).

    - `entradas_n` son los efectos de DOMINIO previstos que la invocación
      inscribirá como `APPEND_BACKED` sobre `N`. Su presencia determina la
      **mutabilidad real** (NK4.7-quater), no `modifica[]`.
    - `tool_result_canonico` es el resultado EXACTO a persistir/devolver.
    - `ok` es el `ok` del `S.tool_result` pre-sellado.
    """

    tool: str
    args_canonicos: dict[str, Any]
    ok: bool
    tool_result_canonico: dict[str, Any]
    timestamp: str
    entradas_n: tuple[EntradaNarrativa, ...] = ()
    eventos: tuple[Evento, ...] = ()
    bindings: dict[str, Any] = field(default_factory=dict)

    @property
    def mutante(self) -> bool:
        """`True` ⇔ el plan real produce al menos un efecto de dominio (NK4.7-quater)."""
        return bool(self.entradas_n or self.eventos)

    @property
    def n_efectos_dominio(self) -> int:
        """Número de efectos de dominio previstos (orden de inscripción)."""
        return len(self.entradas_n) + len(self.eventos)


#: Planificador PURO por herramienta. Recibe el contexto read-only y la invocación
#: durable; devuelve el `PlanInvocacion` sin tocar disco ni ejecutar la tool.
PlanificadorTool = Callable[[ContextoPlanificacion, Invocacion], PlanInvocacion]


class RegistroPlanificadores:
    """Registro de planificadores puros por `tool_name` (W7).

    Un `tool_name` sin planificador es **fail-closed**: W7 no inventa un plan
    vacío para una tool desconocida (eso produciría un `S.tool_result` sin
    receta real).
    """

    def __init__(self) -> None:
        self._por_tool: dict[str, PlanificadorTool] = {}

    def registrar(self, tool_name: str, planificador: PlanificadorTool) -> None:
        if tool_name in self._por_tool:
            raise ErrorPlanificacionUnidad(
                f"planificador ya registrado para {tool_name!r} (fail-closed, W7)"
            )
        self._por_tool[tool_name] = planificador

    def obtener(self, tool_name: str) -> PlanificadorTool:
        try:
            return self._por_tool[tool_name]
        except KeyError as exc:
            raise ErrorPlanificacionUnidad(
                f"no hay planificador puro para {tool_name!r}: W7 no fabrica un plan "
                "sin receta real (fail-closed, NK4.7-bis regla 5)"
            ) from exc

    def contiene(self, tool_name: str) -> bool:
        return tool_name in self._por_tool

    def planificar(self, ctx: ContextoPlanificacion, inv: Invocacion) -> PlanInvocacion:
        """Planifica una invocación con el planificador puro registrado."""
        plan = self.obtener(inv.tool_name)(ctx, inv)
        if plan.tool != inv.tool_name:
            raise ErrorPlanificacionUnidad(
                f"el planificador devolvió tool={plan.tool!r} != invocación {inv.tool_name!r} "
                "(fail-closed, W7)"
            )
        if plan.args_canonicos != inv.args_canonicos:
            raise ErrorPlanificacionUnidad(
                "el planificador alteró los args canónicos de la invocación (fail-closed, W7)"
            )
        return plan


def construir_llm_tool_batch(
    *,
    campaña_id: str,
    turno_tx_id: str,
    response_identity: str,
    llamadas: Sequence[LlamadaLLM],
) -> LLMToolBatch:
    """Construye el `LLMToolBatch` determinista de UNA respuesta del LLM (NK4.7-ter).

    El **orden de la secuencia** es el orden emitido por el LLM y se preserva
    literalmente (`ordinal` base 0). `batch_id` e `invocation_id` derivan de
    `(campaña_id, turno_tx_id, response_identity, ordinal)` con el namespace
    canónico: **nunca** `uuid4`, reloj ni orden accidental de `dict`.
    """
    if not llamadas:
        raise ErrorPlanificacionUnidad(
            "un batch con 0 tool calls no se construye: la respuesta sin `tool_calls` "
            "deja `U.tool_batch` en `None` (NK4.7-bis)"
        )
    bid = batch_id(campaña_id, turno_tx_id, response_identity)
    invocaciones = [
        Invocacion(
            ordinal=ordinal,
            invocation_id=invocation_id(turno_tx_id, bid, ordinal),
            model_tool_call_id=llamada.model_tool_call_id,
            tool_name=llamada.tool_name,
            args_canonicos=dict(llamada.args_canonicos),
        )
        for ordinal, llamada in enumerate(llamadas)
    ]
    return LLMToolBatch(
        batch_id=bid,
        response_identity=response_identity,
        invocaciones=invocaciones,
    )


def plan_desde_calculo(
    *,
    tool: str,
    args_canonicos: dict[str, Any],
    ctx: ContextoPlanificacion,
    ok: bool,
    datos: dict[str, Any],
    errores: list[str],
    entrada: EntradaNarrativa | None,
    invocation_id: str,
) -> PlanInvocacion:
    """Construye el `PlanInvocacion` puro a partir del cálculo de una tool (W7).

    Determinista: la entrada narrativa recibe `id`/`timestamp`/`sesion_id` derivados del
    contexto (`invocation_id` + `ctx`), **nunca** `uuid4`/reloj. **No** escribe: es la
    frontera PLAN≠APPLY; la aplicación es de W9.
    """
    entradas: tuple[EntradaNarrativa, ...] = ()
    if entrada is not None:
        entradas = (
            entrada.model_copy(
                update={
                    "id": f"n:{invocation_id}:0",
                    "timestamp": ctx.timestamp,
                    "sesion_id": ctx.sesion_objetivo_id,
                }
            ),
        )
    return PlanInvocacion(
        tool=tool,
        args_canonicos=dict(args_canonicos),
        ok=ok,
        tool_result_canonico=dict(datos) if ok else {"errores": list(errores)},
        timestamp=ctx.timestamp,
        entradas_n=entradas,
    )
