"""Tools de memoria narrativa (F4.1).

`narrativa.registrar`, `narrativa.reciente`.

Registran y consultan la bitácora narrativa de una campaña (ficción: decisiones,
pistas, PNJ, lugares, consecuencias). NO escriben en `eventos.jsonl` (eso es
mecánica). Coherente con D17 (narrativo en solitario / teatro de la mente).
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.narrativa import EntradaNarrativa, crear_entrada
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanificadorTool, PlanInvocacion
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.planificadores_dominio import plan_dominio
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

# Campos que el LLM puede aportar; `id`/`timestamp`/`version_schema` se generan.
_CAMPOS_ENTRADA = {"sesion_id", "tipo", "titulo", "contenido", "tags", "importancia", "origen"}


class _ToolNarrativaBase:
    requiere: list[str] = []
    modifica: list[str] = []

    def __init__(self, gestor: GestorMemoriaNarrativa) -> None:
        self.gestor = gestor

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""


class _ToolNarrativaRegistrar(_ToolNarrativaBase):
    nombre = "narrativa.registrar"
    descripcion = (
        "Registra una entrada en la bitácora narrativa de la campaña (decisión, pista, PNJ, "
        "lugar, consecuencia, escena, nota…). No altera estado mecánico ni eventos."
    )
    modifica = ["narrativa"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "sesion_id": {"type": "string"},
            "tipo": {
                "type": "string",
                "description": "escena|decision|pista|pnj|lugar|consecuencia|nota|resumen",
            },
            "titulo": {"type": "string"},
            "contenido": {"type": "string"},
            "tags": {"type": "array", "items": {"type": "string"}},
            "importancia": {"type": "integer", "minimum": 1, "maximum": 5},
            "origen": {"type": "string", "enum": ["usuario", "agente", "sistema", "resumen"]},
        },
        "required": ["campaña_id", "tipo", "contenido"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, entrada = _calcular_narrativa_registrar(args)
        if entrada is not None:
            self.gestor.registrar_entrada(entrada)
        return resultado


class _ToolNarrativaReciente(_ToolNarrativaBase):
    nombre = "narrativa.reciente"
    descripcion = "Devuelve las últimas entradas de la bitácora narrativa (JSON + markdown). No modifica nada."
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "limite": {"type": "integer", "minimum": 1, "default": 10},
        },
        "required": ["campaña_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id = args.get("campaña_id")
        if not campaña_id:
            return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"])
        limite = args.get("limite", 10)
        if isinstance(limite, bool) or not isinstance(limite, int) or limite < 1:
            return ResultadoHerramienta(ok=False, errores=["'limite' debe ser un entero >= 1"])
        entradas = self.gestor.listar_entradas(campaña_id, limite=limite)
        return ResultadoHerramienta(
            ok=True,
            datos={
                "entradas": [e.model_dump(mode="json") for e in entradas],
                "markdown": self.gestor.ultimas_entradas_markdown(campaña_id, limite=limite),
            },
        )


def crear_tools_narrativa(gestor: GestorMemoriaNarrativa) -> list[Any]:
    """Crea las tools narrativas enlazadas a un `GestorMemoriaNarrativa`."""
    return [_ToolNarrativaRegistrar(gestor), _ToolNarrativaReciente(gestor)]


def _calcular_narrativa_registrar(
    args: dict[str, Any], *, entrada_id: str | None = None, timestamp: str | None = None
) -> tuple[ResultadoHerramienta, EntradaNarrativa | None]:
    """Cálculo PURO de `narrativa.registrar` (PLAN): construye la entrada sin escribir.

    `id`/`timestamp` deterministas si el PLAN los aporta (retry idempotente); en el
    camino legacy se dejan a `crear_entrada` (uuid4/reloj), como antes.
    """
    campaña_id = args.get("campaña_id")
    tipo = args.get("tipo")
    contenido = args.get("contenido")
    if not campaña_id or not tipo or not contenido:
        return (
            ResultadoHerramienta(ok=False, errores=["faltan 'campaña_id', 'tipo' y/o 'contenido'"]),
            None,
        )
    if tipo == "transicion_escena":
        # NK9.5/K1.10: `transicion_escena` es un apéndice estructurado con
        # `tags[1]` = destino normalizado; lo produce `escena.transicionar` y **no**
        # se registra por la vía narrativa genérica (perdería el binding del destino).
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[
                    "'transicion_escena' no se registra con 'narrativa.registrar': usa "
                    "'escena.transicionar' (NK9.5/K1.10)"
                ],
            ),
            None,
        )
    extra = {k: args[k] for k in _CAMPOS_ENTRADA if k in args and k not in ("tipo", "contenido")}
    try:
        entrada = crear_entrada(campaña_id, tipo, contenido, **extra)
    except ValidationError as e:
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[
                    f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()
                ],
            ),
            None,
        )
    if entrada_id is not None or timestamp is not None:
        update: dict[str, Any] = {}
        if entrada_id is not None:
            update["id"] = entrada_id
        if timestamp is not None:
            update["timestamp"] = timestamp
        entrada = entrada.model_copy(update=update)
    return (
        ResultadoHerramienta(ok=True, datos={"entrada": entrada.model_dump(mode="json")}),
        entrada,
    )


def planificar_narrativa_registrar(ctx: ContextoPlanificacion, inv: Invocacion) -> PlanInvocacion:
    """Planificador PURO de `narrativa.registrar` (APPEND a `N`, W9).

    El `id`/`timestamp` de la entrada se derivan de `ctx`+`invocation_id`: sellados
    antes del APPLY, recovery no los regenera.
    """
    resultado, entrada = _calcular_narrativa_registrar(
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


def crear_planificador_narrativa_registrar() -> PlanificadorTool:
    return lambda ctx, inv: planificar_narrativa_registrar(ctx, inv)
