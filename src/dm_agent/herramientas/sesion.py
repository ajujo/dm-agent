"""Tools de cierre de sesión (F4.4).

`sesion.cerrar`, `sesion.cerrar_texto`.

Generan con el LLM un resumen de cierre + una preparación de la próxima sesión y
los guardan como `EntradaNarrativa` (`resumen` y `siguiente_sesion`) en la
bitácora. No registran evento mecánico. No fuerzan que el LLM las use.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dm_agent.esquemas.narrativa import EntradaNarrativa
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanificadorTool, PlanInvocacion
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.planificadores_dominio import plan_dominio
from dm_agent.llm.cliente import ErrorLLM
from dm_agent.memoria.cierre_sesion import CierreSesionNarrativa, ErrorCierre
from dm_agent.persistencia.sesion import Sesion


def _salida(entradas: dict[str, Any]) -> dict[str, Any]:
    return {
        "resumen": entradas["resumen"].model_dump(mode="json"),
        "preparacion": entradas["preparacion"].model_dump(mode="json"),
    }


class _ToolSesionBase:
    requiere: list[str] = []
    modifica = ["narrativa"]

    def __init__(self, cierre: CierreSesionNarrativa) -> None:
        self.cierre = cierre

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""


class _ToolSesionCerrar(_ToolSesionBase):
    nombre = "sesion.cerrar"
    descripcion = (
        "Cierra una sesión por su id: lee su transcripción, genera con el LLM un resumen de "
        "cierre y la preparación de la próxima sesión, y los guarda en la memoria narrativa."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "sesion_id": {"type": "string"},
        },
        "required": ["campaña_id", "sesion_id"],
        "additionalProperties": False,
    }

    def __init__(self, cierre: CierreSesionNarrativa, dir_sesiones: Path | str) -> None:
        super().__init__(cierre)
        self.dir_sesiones = Path(dir_sesiones)

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, entradas = _calcular_sesion_cerrar(self.cierre, self.dir_sesiones, args)
        if entradas is not None:
            self.cierre.memoria.registrar_entrada(entradas["resumen"])
            self.cierre.memoria.registrar_entrada(entradas["preparacion"])
        return resultado


class _ToolSesionCerrarTexto(_ToolSesionBase):
    nombre = "sesion.cerrar_texto"
    descripcion = (
        "Cierra una sesión a partir de un texto proporcionado: genera resumen de cierre y "
        "preparación de la próxima sesión y los guarda en la memoria narrativa."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "sesion_id": {"type": "string"},
            "texto": {"type": "string"},
        },
        "required": ["campaña_id", "sesion_id", "texto"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, entradas = _calcular_sesion_cerrar_texto(self.cierre, args)
        if entradas is not None:
            self.cierre.memoria.registrar_entrada(entradas["resumen"])
            self.cierre.memoria.registrar_entrada(entradas["preparacion"])
        return resultado


def _sellar_cierre(
    entradas: dict[str, EntradaNarrativa],
    *,
    base_id: str | None,
    timestamp: str | None,
) -> dict[str, EntradaNarrativa]:
    """Sella `id`/`timestamp` deterministas de las DOS entradas de cierre (PLAN)."""
    if base_id is None and timestamp is None:
        return entradas
    salida: dict[str, EntradaNarrativa] = {}
    for indice, clave in enumerate(("resumen", "preparacion")):
        entrada = entradas[clave]
        update: dict[str, Any] = {}
        if base_id is not None:
            update["id"] = f"{base_id}:{indice}"
        if timestamp is not None:
            update["timestamp"] = timestamp
        salida[clave] = entrada.model_copy(update=update) if update else entrada
    return salida


def _calcular_sesion_cerrar(
    cierre: CierreSesionNarrativa,
    dir_sesiones: Path | str,
    args: dict[str, Any],
    *,
    base_id: str | None = None,
    timestamp: str | None = None,
) -> tuple[ResultadoHerramienta, dict[str, EntradaNarrativa] | None]:
    """Cálculo PURO de `sesion.cerrar` (PLAN): lee la sesión y calcula sin escribir."""
    campaña_id = args.get("campaña_id")
    sesion_id = args.get("sesion_id")
    if not campaña_id or not sesion_id:
        return ResultadoHerramienta(ok=False, errores=["faltan 'campaña_id' y/o 'sesion_id'"]), None
    ruta = Path(dir_sesiones) / f"{sesion_id}.jsonl"
    try:
        sesion = Sesion.cargar(ruta)
    except FileNotFoundError:
        return ResultadoHerramienta(ok=False, errores=[f"sesión no existe: {sesion_id!r}"]), None
    texto = sesion.texto_para_resumen()
    try:
        entradas = cierre.calcular_entradas_cierre(campaña_id, sesion_id, texto)
    except ErrorCierre as e:
        return ResultadoHerramienta(ok=False, errores=[str(e)]), None
    except ErrorLLM as e:
        return ResultadoHerramienta(ok=False, errores=[f"error del modelo/endpoint: {e}"]), None
    entradas = _sellar_cierre(entradas, base_id=base_id, timestamp=timestamp)
    return ResultadoHerramienta(ok=True, datos=_salida(entradas)), entradas


def _calcular_sesion_cerrar_texto(
    cierre: CierreSesionNarrativa,
    args: dict[str, Any],
    *,
    base_id: str | None = None,
    timestamp: str | None = None,
) -> tuple[ResultadoHerramienta, dict[str, EntradaNarrativa] | None]:
    """Cálculo PURO de `sesion.cerrar_texto` (PLAN)."""
    campaña_id = args.get("campaña_id")
    sesion_id = args.get("sesion_id")
    texto = args.get("texto")
    if not campaña_id or not sesion_id:
        return ResultadoHerramienta(ok=False, errores=["faltan 'campaña_id' y/o 'sesion_id'"]), None
    try:
        entradas = cierre.calcular_entradas_cierre(campaña_id, sesion_id, texto or "")
    except ErrorCierre as e:
        return ResultadoHerramienta(ok=False, errores=[str(e)]), None
    except ErrorLLM as e:
        return ResultadoHerramienta(ok=False, errores=[f"error del modelo/endpoint: {e}"]), None
    entradas = _sellar_cierre(entradas, base_id=base_id, timestamp=timestamp)
    return ResultadoHerramienta(ok=True, datos=_salida(entradas)), entradas


def planificar_sesion_cerrar(
    cierre: CierreSesionNarrativa,
    dir_sesiones: Path | str,
    ctx: ContextoPlanificacion,
    inv: Invocacion,
) -> PlanInvocacion:
    """Planificador PURO de `sesion.cerrar` (2 × APPEND a `N`; LLM sólo en PLAN)."""
    resultado, entradas = _calcular_sesion_cerrar(
        cierre,
        dir_sesiones,
        inv.args_canonicos,
        base_id=f"n:{inv.invocation_id}",
        timestamp=ctx.timestamp,
    )
    if entradas is None:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
        )
    return plan_dominio(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=True,
        datos=resultado.datos,
        errores=[],
        entradas_n=(entradas["resumen"], entradas["preparacion"]),
    )


def planificar_sesion_cerrar_texto(
    cierre: CierreSesionNarrativa, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `sesion.cerrar_texto` (2 × APPEND a `N`; LLM sólo en PLAN)."""
    resultado, entradas = _calcular_sesion_cerrar_texto(
        cierre,
        inv.args_canonicos,
        base_id=f"n:{inv.invocation_id}",
        timestamp=ctx.timestamp,
    )
    if entradas is None:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
        )
    return plan_dominio(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=True,
        datos=resultado.datos,
        errores=[],
        entradas_n=(entradas["resumen"], entradas["preparacion"]),
    )


def crear_planificador_sesion_cerrar(
    cierre: CierreSesionNarrativa, dir_sesiones: Path | str
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_sesion_cerrar(cierre, dir_sesiones, ctx, inv)


def crear_planificador_sesion_cerrar_texto(cierre: CierreSesionNarrativa) -> PlanificadorTool:
    return lambda ctx, inv: planificar_sesion_cerrar_texto(cierre, ctx, inv)


def crear_tools_sesion(cierre: CierreSesionNarrativa, dir_sesiones: Path | str) -> list[Any]:
    """Crea las tools de cierre de sesión."""
    return [_ToolSesionCerrar(cierre, dir_sesiones), _ToolSesionCerrarTexto(cierre)]
