"""Tools deterministas de condiciones (F3-04).

`condiciones.aplicar_condicion`, `condiciones.retirar_condicion`,
`condiciones.listar_condiciones`.

Operan solo sobre `Ficha.condiciones` (lista de strings), la única fuente de
verdad. Siguen el patrón de `inventario.py`: cargar con `GestorEstado`, toda
mutación efectiva reconstruye y valida una `Ficha` antes de guardarla, y
registra un `Evento` canónico directamente en `RegistroEventosEstado` (sin
pasar por el bus; la unificación queda para A3/F3-05).

Contrato de entrada: `campaña_id`/`personaje_id` deben ser `str` con
`strip()` no vacío, y se usan sin normalizar; además se rechazan rutas
absolutas, `.`/`..`, separadores de ruta (anti path traversal) y bytes NUL
embebidos (rechazo del sistema), devolviendo un error controlado antes de
cargar o persistir. Si aun así el acceso al fichero falla con `ValueError`
o `OSError` (p. ej. componente sobredimensionado, ENAMETOOLONG), la tool
lo convierte en error controlado sin guardar ni registrar evento. `motivo`, si se da, debe ser
`str` (o ausente/`None`); otro tipo produce error controlado sin guardar ni
registrar evento. La condición solicitada debe ser
`str`, se normaliza con `strip().lower()`, puede estar vacía tras `strip()`
(error) y admite nombres caseros (sin catálogo cerrado).

Solo las mutaciones efectivas (`cambio: true`) guardan y emiten exactamente un
evento; los no-op idempotentes y el listado no persisten ni generan eventos.
Los valores heredados se comparan por proyección normalizada, sin migración
retroactiva.
"""

from __future__ import annotations

from typing import Any

from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import ErrorEstado, ErrorEstadoNoEncontrado, GestorEstado
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    PlanificadorTool,
    PlanInvocacion,
)
from dm_agent.estado.transicion import GestorTransiciones
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.planificadores_dominio import plan_dominio, transicion_ficha
from dm_agent.nucleo.mutaciones import MutadorFicha, guardar_ficha_sin_conmutador

_ACTOR_DM = "dm"


def _error_id(nombre: str) -> ResultadoHerramienta:
    return ResultadoHerramienta(ok=False, errores=[f"'{nombre}' debe ser un string no vacío"])


def _error_id_ruta(nombre: str, valor: str) -> ResultadoHerramienta:
    return ResultadoHerramienta(
        ok=False,
        errores=[f"'{nombre}' no puede contener rutas ni separadores: {valor!r}"],
    )


def _error_id_nul(nombre: str, valor: str) -> ResultadoHerramienta:
    return ResultadoHerramienta(
        ok=False,
        errores=[f"'{nombre}' no puede contener bytes NUL: {valor!r}"],
    )


def _validar_ids(
    campaña_id: Any, personaje_id: Any
) -> tuple[str | None, str | None, ResultadoHerramienta | None]:
    """Valida IDs a tiempo de ejecución (str, strip() no vacío, sin rutas/NUL)."""
    for nombre, valor in (("campaña_id", campaña_id), ("personaje_id", personaje_id)):
        if not isinstance(valor, str) or not valor.strip():
            return None, None, _error_id(nombre)
        if "\x00" in valor:
            return None, None, _error_id_nul(nombre, valor)
        if valor in {".", ".."} or "/" in valor or "\\" in valor:
            return None, None, _error_id_ruta(nombre, valor)
    return campaña_id, personaje_id, None


def _validar_motivo(valor: Any) -> ResultadoHerramienta | None:
    """`motivo` es opcional; si se da, debe ser `str`."""
    if valor is None or isinstance(valor, str):
        return None
    return ResultadoHerramienta(ok=False, errores=["'motivo' debe ser un string"])


def _normalizar_condicion(valor: Any) -> tuple[str | None, ResultadoHerramienta | None]:
    """Valida y normaliza la condición solicitada (`strip().lower()`)."""
    if not isinstance(valor, str):
        return None, ResultadoHerramienta(ok=False, errores=["'condicion' debe ser un string"])
    normalizada = valor.strip().lower()
    if not normalizada:
        return None, ResultadoHerramienta(
            ok=False, errores=["'condicion' no puede quedar vacía tras strip()"]
        )
    return normalizada, None


def _cargar_condiciones(
    gestor: GestorEstado, campaña_id: str, personaje_id: str
) -> tuple[Ficha | None, ResultadoHerramienta | None]:
    try:
        existe = gestor.existe_campaña(campaña_id)
    except (ValueError, OSError) as e:
        return None, ResultadoHerramienta(ok=False, errores=[f"campaña no accesible: {e}"])
    if not existe:
        return None, ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"])
    try:
        return gestor.cargar_ficha(campaña_id, personaje_id), None
    except (ValueError, OSError) as e:
        return None, ResultadoHerramienta(ok=False, errores=[f"ficha no accesible: {e}"])
    except ErrorEstadoNoEncontrado:
        return None, ResultadoHerramienta(ok=False, errores=[f"ficha no existe: {personaje_id!r}"])
    except ErrorEstado as e:
        return None, ResultadoHerramienta(ok=False, errores=[f"ficha inválida: {e}"])


def _salida_condiciones(ficha: Ficha) -> dict[str, Any]:
    return {
        "personaje_id": ficha.id,
        "condiciones": list(ficha.condiciones),
    }


def _evento_condiciones(nombre: str, tipo: str, datos: dict[str, Any]) -> Evento:
    return crear_evento(
        tipo,
        actor=_ACTOR_DM,
        objetivo=datos.get("personaje_id"),
        tool=nombre,
        motivo=datos.get("motivo"),
        datos=datos,
    )


class _ToolCondicionesBase:
    requiere: list[str] = []
    modifica: list[str] = []
    #: Ver `_ToolHpXpBase.nombre`: el nombre de la tool viaja al pendiente y al campo
    #: `tool` de cada evento, y las dos cosas salen de aqui.
    nombre: str

    def __init__(
        self,
        gestor: GestorEstado,
        registro_eventos: RegistroEventosEstado,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        self.gestor = gestor
        self.eventos = registro_eventos
        # Toda escritura de ficha pasa por aquí. Sin conmutador (`transiciones=None`)
        # el adaptador escribe con `guardar_ficha` + `append`, que es exactamente lo
        # que hacían estas tools antes de R0-03.
        self._mutar = MutadorFicha(gestor, registro_eventos, transiciones=transiciones)
        # El conmutador **recibido**, no el que resolvió el adaptador: hay dos caminos
        # que escribir y hay que saber cuál se pisa. El adaptador no sirve para
        # averiguarlo porque `transiciones` puede ser `None` habiendo log (una fixture
        # que levanta tools sueltas), y en ese caso escribiría sin pendiente.
        self._conmutador = transiciones

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    @staticmethod
    def _validar_ids(
        campaña_id: Any, personaje_id: Any
    ) -> tuple[str | None, str | None, ResultadoHerramienta | None]:
        """Delega en `_validar_ids` (módulo); misma semántica de error."""
        return _validar_ids(campaña_id, personaje_id)

    @staticmethod
    def _validar_motivo(valor: Any) -> ResultadoHerramienta | None:
        """`motivo` es opcional; si se da, debe ser `str`."""
        return _validar_motivo(valor)

    @staticmethod
    def _normalizar_condicion(
        valor: Any,
    ) -> tuple[str | None, ResultadoHerramienta | None]:
        """Valida y normaliza la condición solicitada (`strip().lower()`)."""
        return _normalizar_condicion(valor)

    def _cargar(
        self, campaña_id: str, personaje_id: str
    ) -> tuple[Ficha | None, ResultadoHerramienta | None]:
        return _cargar_condiciones(self.gestor, campaña_id, personaje_id)

    def _persistir(self, campaña_id: str, actualizada: Ficha, eventos: list[Evento]) -> None:
        """Escribe la ficha y sus eventos ya sellados por el cálculo puro (APPLY).

        Resuelto **por atributo de instancia** y no por `self._mutar.usa_conmutador`
        para que un test pueda sustituir el camino. Sin conmutador: `guardar_ficha` +
        `append` en el primitivo central (mismo orden y dedupe por `id`); con
        conmutador: `MutadorFicha`. `TransicionInterrumpida` se propaga.
        """
        if self._conmutador is None:
            guardar_ficha_sin_conmutador(
                self.gestor, self.eventos, campaña_id, actualizada, list(eventos)
            )
            return
        self._mutar.ficha(campaña_id, actualizada, list(eventos))

    @staticmethod
    def _salida(ficha: Ficha) -> dict[str, Any]:
        return {
            "personaje_id": ficha.id,
            "condiciones": list(ficha.condiciones),
        }


def _calcular_aplicar_condicion(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo PURO de `condiciones.aplicar_condicion` (PLAN; no escribe).

    No-op idempotente (equivalente ya presente) ⇒ `actualizada=None` y cero eventos.
    """
    campaña_id, personaje_id, err = _validar_ids(args.get("campaña_id"), args.get("personaje_id"))
    if err:
        return err, None, []
    normalizada, err = _normalizar_condicion(args.get("condicion"))
    if err:
        return err, None, []
    err = _validar_motivo(args.get("motivo"))
    if err:
        return err, None, []
    assert campaña_id is not None and personaje_id is not None and normalizada is not None

    ficha, err = _cargar_condiciones(gestor, campaña_id, personaje_id)
    if err:
        return err, None, []
    assert ficha is not None
    motivo = args.get("motivo")

    condiciones_antes = list(ficha.condiciones)
    if any(v.strip().lower() == normalizada for v in condiciones_antes):
        return (
            ResultadoHerramienta(
                ok=True,
                datos={
                    **_salida_condiciones(ficha),
                    "condicion": normalizada,
                    "cambio": False,
                },
            ),
            None,
            [],
        )

    condiciones_despues = [*condiciones_antes, normalizada]
    actualizada = Ficha.model_validate({**ficha.model_dump(), "condiciones": condiciones_despues})
    evento = _evento_condiciones(
        nombre,
        "condicion_aplicada",
        {
            "personaje_id": ficha.id,
            "condicion": normalizada,
            "condiciones_antes": condiciones_antes,
            "condiciones_despues": list(actualizada.condiciones),
            "motivo": motivo,
        },
    )
    return (
        ResultadoHerramienta(
            ok=True,
            datos={**_salida_condiciones(actualizada), "condicion": normalizada, "cambio": True},
        ),
        actualizada,
        [evento],
    )


class _ToolCondicionesAplicar(_ToolCondicionesBase):
    nombre = "condiciones.aplicar_condicion"
    descripcion = (
        "Aplique una condición a un personaje. Acepta nombres caseros. Si ya existe "
        "una condición equivalente (ignorando mayúsculas y espacios), no hace cambios. "
        "Solo las mutaciones efectivas guardan y registran evento."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "condicion": {
                "type": "string",
                "description": "Nombre de la condición (p. ej. 'fatigado'); admite caseros.",
            },
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "condicion"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_aplicar_condicion(
            self.gestor, args, nombre=self.nombre
        )
        if actualizada is not None:
            self._persistir(args["campaña_id"], actualizada, eventos)
        return resultado


def _calcular_retirar_condicion(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo PURO de `condiciones.retirar_condicion` (PLAN; no escribe).

    No-op idempotente (ningún equivalente presente) ⇒ `actualizada=None` y cero eventos.
    """
    campaña_id, personaje_id, err = _validar_ids(args.get("campaña_id"), args.get("personaje_id"))
    if err:
        return err, None, []
    normalizada, err = _normalizar_condicion(args.get("condicion"))
    if err:
        return err, None, []
    err = _validar_motivo(args.get("motivo"))
    if err:
        return err, None, []
    assert campaña_id is not None and personaje_id is not None and normalizada is not None

    ficha, err = _cargar_condiciones(gestor, campaña_id, personaje_id)
    if err:
        return err, None, []
    assert ficha is not None
    motivo = args.get("motivo")

    condiciones_antes = list(ficha.condiciones)
    condiciones_despues = [v for v in condiciones_antes if v.strip().lower() != normalizada]
    if len(condiciones_despues) == len(condiciones_antes):
        return (
            ResultadoHerramienta(
                ok=True,
                datos={
                    **_salida_condiciones(ficha),
                    "condicion": normalizada,
                    "cambio": False,
                },
            ),
            None,
            [],
        )

    actualizada = Ficha.model_validate({**ficha.model_dump(), "condiciones": condiciones_despues})
    evento = _evento_condiciones(
        nombre,
        "condicion_retirada",
        {
            "personaje_id": ficha.id,
            "condicion": normalizada,
            "condiciones_antes": condiciones_antes,
            "condiciones_despues": list(actualizada.condiciones),
            "motivo": motivo,
        },
    )
    return (
        ResultadoHerramienta(
            ok=True,
            datos={**_salida_condiciones(actualizada), "condicion": normalizada, "cambio": True},
        ),
        actualizada,
        [evento],
    )


class _ToolCondicionesRetirar(_ToolCondicionesBase):
    nombre = "condiciones.retirar_condicion"
    descripcion = (
        "Retire una condición de un personaje. Si no existe ninguna equivalente, "
        "no hace cambios. Solo las mutaciones efectivas guardan y registran evento."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "condicion": {
                "type": "string",
                "description": "Nombre de la condición a retirar (p. ej. 'fatigado').",
            },
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "condicion"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_retirar_condicion(
            self.gestor, args, nombre=self.nombre
        )
        if actualizada is not None:
            self._persistir(args["campaña_id"], actualizada, eventos)
        return resultado


class _ToolCondicionesListar(_ToolCondicionesBase):
    nombre = "condiciones.listar_condiciones"
    descripcion = (
        "Lista las condiciones actuales de un personaje, tal cual están "
        "almacenadas. No modifica ni registra evento."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id, personaje_id, err = self._validar_ids(
            args.get("campaña_id"), args.get("personaje_id")
        )
        if err:
            return err
        assert campaña_id is not None and personaje_id is not None

        ficha, err = self._cargar(campaña_id, personaje_id)
        if err:
            return err
        assert ficha is not None
        return ResultadoHerramienta(ok=True, datos=self._salida(ficha))


def planificar_aplicar_condicion(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `condiciones.aplicar_condicion` (W9).

    No-op idempotente ⇒ `mutante=False` (sin dominios ni eventos).
    """
    resultado, actualizada, eventos = _calcular_aplicar_condicion(
        gestor, inv.args_canonicos, nombre="condiciones.aplicar_condicion"
    )
    return _plan_condiciones(
        inv, ctx, resultado, actualizada, eventos, nombre="condiciones.aplicar_condicion"
    )


def planificar_retirar_condicion(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `condiciones.retirar_condicion` (W9).

    No-op idempotente ⇒ `mutante=False` (sin dominios ni eventos).
    """
    resultado, actualizada, eventos = _calcular_retirar_condicion(
        gestor, inv.args_canonicos, nombre="condiciones.retirar_condicion"
    )
    return _plan_condiciones(
        inv, ctx, resultado, actualizada, eventos, nombre="condiciones.retirar_condicion"
    )


def _plan_condiciones(
    inv: Invocacion,
    ctx: ContextoPlanificacion,
    resultado: ResultadoHerramienta,
    actualizada: Ficha | None,
    eventos: list[Evento],
    *,
    nombre: str,
) -> PlanInvocacion:
    """Plan puro: error ⇒ `ok=False`; no-op ⇒ `ok=True` sin efectos; cambio ⇒ 1 dominio."""
    if not resultado.ok:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
        )
    if actualizada is None:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=True,
            datos=resultado.datos,
            errores=[],
        )
    dominio = transicion_ficha(
        inv.args_canonicos["campaña_id"],
        actualizada,
        tuple(eventos),
        nombre=nombre,
    )
    return plan_dominio(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=True,
        datos=resultado.datos,
        errores=[],
        dominios=(dominio,),
    )


def crear_planificador_aplicar_condicion(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_aplicar_condicion(gestor, ctx, inv)


def crear_planificador_retirar_condicion(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_retirar_condicion(gestor, ctx, inv)


def crear_tools_condiciones(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    transiciones: GestorTransiciones | None = None,
) -> list[Any]:
    """Crea las tres tools de condiciones enlazadas a `GestorEstado` y al registro de eventos.

    `transiciones` es el conmutador opcional: con él, `aplicar`/`retirar` comitan la
    ficha y su evento en una sola transición; sin él escriben como siempre.
    """
    return [
        _ToolCondicionesAplicar(gestor, registro_eventos, transiciones),
        _ToolCondicionesRetirar(gestor, registro_eventos, transiciones),
        _ToolCondicionesListar(gestor, registro_eventos, transiciones),
    ]
