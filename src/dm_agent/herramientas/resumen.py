"""Tools de resumen narrativo (F4.2).

`resumen.entradas`, `resumen.texto`.

Generan un resumen con LLM (`ResumidorNarrativo`) y lo guardan como
`EntradaNarrativa(tipo="resumen")` en la bitácora. No registran evento mecánico.
No hay inyección automática al contexto todavía (F4.3).
"""

from __future__ import annotations

from typing import Any

from dm_agent.esquemas.narrativa import EntradaNarrativa, crear_entrada
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanificadorTool, PlanInvocacion
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.planificadores_dominio import plan_dominio
from dm_agent.llm.cliente import ErrorLLM
from dm_agent.memoria.resumen import (
    ErrorResumen,
    ResumenVacio,
    ResumidorNarrativo,
    SinEntradasParaResumir,
)


class _ToolResumenBase:
    requiere: list[str] = []
    modifica: list[str] = ["narrativa"]

    def __init__(self, resumidor: ResumidorNarrativo) -> None:
        self.resumidor = resumidor

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""


class _ToolResumenEntradas(_ToolResumenBase):
    nombre = "resumen.entradas"
    descripcion = (
        "Resume con el LLM las últimas entradas de la bitácora narrativa y guarda el "
        "resultado como una entrada de tipo 'resumen'. Útil para continuidad entre sesiones."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "limite": {"type": "integer", "minimum": 1, "default": 20},
            "sesion_id": {"type": "string"},
        },
        "required": ["campaña_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, entrada = _calcular_resumen_entradas(self.resumidor, args)
        if entrada is not None:
            self.resumidor.memoria.registrar_entrada(entrada)
        return resultado


class _ToolResumenTexto(_ToolResumenBase):
    nombre = "resumen.texto"
    descripcion = (
        "Resume con el LLM un texto de escena/sesión proporcionado y guarda el resultado "
        "como una entrada de tipo 'resumen'."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "texto": {"type": "string"},
            "sesion_id": {"type": "string"},
        },
        "required": ["campaña_id", "texto"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, entrada = _calcular_resumen_texto(self.resumidor, args)
        if entrada is not None:
            self.resumidor.memoria.registrar_entrada(entrada)
        return resultado


def _sellar_entrada(
    entrada: EntradaNarrativa, *, entrada_id: str | None, timestamp: str | None
) -> EntradaNarrativa:
    """Re-sella `id`/`timestamp` deterministas si el PLAN los aporta (retry idempotente)."""
    if entrada_id is None and timestamp is None:
        return entrada
    update: dict[str, Any] = {}
    if entrada_id is not None:
        update["id"] = entrada_id
    if timestamp is not None:
        update["timestamp"] = timestamp
    return entrada.model_copy(update=update)


def _resumir_con_llm(
    resumidor: ResumidorNarrativo,
    campaña_id: str,
    material: str,
    *,
    titulo: str,
    sesion_id: str | None,
) -> EntradaNarrativa:
    """Inferencia secundaria en PLAN: produce la entrada **sin** persistirla.

    Réplica pura de `ResumidorNarrativo._resumir_material` (que sí llama a
    `registrar_entrada`): el APPLY/recovery nunca vuelve a llamar al LLM; la entrada
    sellada aquí es la que inscribe el coordinador como APPEND a `N`.
    """
    messages = [
        {"role": "system", "content": resumidor.system_prompt},
        {"role": "user", "content": material},
    ]
    respuesta = resumidor.cliente.chat(messages, stream=False)
    contenido = (respuesta.content or "").strip()
    if not contenido:
        raise ResumenVacio("el modelo devolvió un resumen vacío")
    return crear_entrada(
        campaña_id,
        "resumen",
        contenido,
        titulo=titulo,
        tags=["resumen"],
        importancia=5,
        origen="resumen",
        sesion_id=sesion_id,
    )


def _calcular_resumen_entradas(
    resumidor: ResumidorNarrativo,
    args: dict[str, Any],
    *,
    entrada_id: str | None = None,
    timestamp: str | None = None,
) -> tuple[ResultadoHerramienta, EntradaNarrativa | None]:
    """Cálculo PURO de `resumen.entradas` (PLAN; LLM sí, escritura no)."""
    campaña_id = args.get("campaña_id")
    if not campaña_id:
        return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"]), None
    limite = args.get("limite", 20)
    if isinstance(limite, bool) or not isinstance(limite, int) or limite < 1:
        return ResultadoHerramienta(ok=False, errores=["'limite' debe ser un entero >= 1"]), None
    try:
        entradas = resumidor.memoria.listar_entradas(campaña_id, limite=limite)
        if not entradas:
            raise SinEntradasParaResumir(f"sin entradas narrativas en {campaña_id!r}")
        material = resumidor.memoria.ultimas_entradas_markdown(campaña_id, limite=limite)
        entrada = _resumir_con_llm(
            resumidor,
            campaña_id,
            material,
            titulo="Resumen de sesión",
            sesion_id=args.get("sesion_id"),
        )
    except ErrorResumen as e:
        return ResultadoHerramienta(ok=False, errores=[str(e)]), None
    except ErrorLLM as e:
        return ResultadoHerramienta(ok=False, errores=[f"error del modelo/endpoint: {e}"]), None
    entrada = _sellar_entrada(entrada, entrada_id=entrada_id, timestamp=timestamp)
    return (
        ResultadoHerramienta(ok=True, datos={"entrada": entrada.model_dump(mode="json")}),
        entrada,
    )


def _calcular_resumen_texto(
    resumidor: ResumidorNarrativo,
    args: dict[str, Any],
    *,
    entrada_id: str | None = None,
    timestamp: str | None = None,
) -> tuple[ResultadoHerramienta, EntradaNarrativa | None]:
    """Cálculo PURO de `resumen.texto` (PLAN; LLM sí, escritura no)."""
    campaña_id = args.get("campaña_id")
    texto = args.get("texto")
    if not campaña_id:
        return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"]), None
    try:
        if not texto or not texto.strip():
            from dm_agent.memoria.resumen import MaterialVacio

            raise MaterialVacio("el texto a resumir está vacío")
        entrada = _resumir_con_llm(
            resumidor,
            campaña_id,
            texto.strip(),
            titulo="Resumen de escena",
            sesion_id=args.get("sesion_id"),
        )
    except ErrorResumen as e:
        return ResultadoHerramienta(ok=False, errores=[str(e)]), None
    except ErrorLLM as e:
        return ResultadoHerramienta(ok=False, errores=[f"error del modelo/endpoint: {e}"]), None
    entrada = _sellar_entrada(entrada, entrada_id=entrada_id, timestamp=timestamp)
    return (
        ResultadoHerramienta(ok=True, datos={"entrada": entrada.model_dump(mode="json")}),
        entrada,
    )


def planificar_resumen_entradas(
    resumidor: ResumidorNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `resumen.entradas` (APPEND a `N`; LLM sólo en PLAN)."""
    resultado, entrada = _calcular_resumen_entradas(
        resumidor,
        inv.args_canonicos,
        entrada_id=f"n:{inv.invocation_id}:0",
        timestamp=ctx.timestamp,
    )
    if entrada is None:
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
        entradas_n=(entrada,),
    )


def planificar_resumen_texto(
    resumidor: ResumidorNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `resumen.texto` (APPEND a `N`; LLM sólo en PLAN)."""
    resultado, entrada = _calcular_resumen_texto(
        resumidor,
        inv.args_canonicos,
        entrada_id=f"n:{inv.invocation_id}:0",
        timestamp=ctx.timestamp,
    )
    if entrada is None:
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
        entradas_n=(entrada,),
    )


def crear_planificador_resumen_entradas(resumidor: ResumidorNarrativo) -> PlanificadorTool:
    return lambda ctx, inv: planificar_resumen_entradas(resumidor, ctx, inv)


def crear_planificador_resumen_texto(resumidor: ResumidorNarrativo) -> PlanificadorTool:
    return lambda ctx, inv: planificar_resumen_texto(resumidor, ctx, inv)


def crear_tools_resumen(resumidor: ResumidorNarrativo) -> list[Any]:
    """Crea las tools de resumen enlazadas a un `ResumidorNarrativo`."""
    return [_ToolResumenEntradas(resumidor), _ToolResumenTexto(resumidor)]
