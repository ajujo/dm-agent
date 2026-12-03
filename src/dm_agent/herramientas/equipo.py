"""Tools deterministas de economía, equipo y consumibles (DM-08).

`equipo.comprar`, `equipo.vender`, `equipo.otorgar_oro` y `equipo.usar_consumible`.

Separan cálculo puro (`_calcular_*`, apto para planificadores `R1-05` / `DM-10`)
de la fase APPLY delegada en `AdaptadorTransicion` (`nucleo/mutaciones.py`).
"""

from __future__ import annotations

import functools
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from dm_agent.compendio import (
    NAMESPACE_SRD,
    ContextoVisibilidad,
    MontajeCapa,
    cargar_compendio,
)
from dm_agent.esquemas.catalogo import EntradaObjeto
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Ficha, ObjetoInventario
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
from dm_agent.herramientas.dados import tirar as tirar_dados
from dm_agent.herramientas.hp_xp import estado_vital
from dm_agent.herramientas.planificadores_dominio import plan_dominio, transicion_ficha
from dm_agent.nucleo.mutaciones import AdaptadorTransicion
from dm_agent.reglas.equipo import (
    ErrorReglasEquipo,
    calcular_compra,
    calcular_venta,
)

_ACTOR_DM = "dm"
_RAIZ_COMPENDIO_SRD = Path(__file__).resolve().parents[3] / "compendio" / "srd"


@functools.lru_cache(maxsize=1)
def catalogo_objetos_srd() -> dict[str, EntradaObjeto]:
    """Carga y cachea las entradas de objeto del compendio SRD."""
    if not _RAIZ_COMPENDIO_SRD.is_dir():
        return {}
    resolutor = cargar_compendio([MontajeCapa(namespace=NAMESPACE_SRD, raiz=_RAIZ_COMPENDIO_SRD)])
    entidades = resolutor.enumerar(
        namespace=NAMESPACE_SRD,
        kind="objeto",
        ctx=ContextoVisibilidad(),
    )
    catalogo: dict[str, EntradaObjeto] = {}
    for entidad in entidades:
        if isinstance(entidad.contenido, EntradaObjeto):
            catalogo[entidad.contenido.id] = entidad.contenido
    return catalogo


def _id_local(valor: str) -> str:
    return valor.rsplit(":", 1)[-1].strip().lower()


def _normalizar_texto(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in nfkd if not unicodedata.combining(c))
    return sin_tildes.strip().lower()


def _cargar_ficha(
    gestor: GestorEstado, campaña_id: str | None, personaje_id: str | None
) -> tuple[Ficha | None, ResultadoHerramienta | None]:
    if not campaña_id or not personaje_id:
        return None, ResultadoHerramienta(
            ok=False, errores=["faltan 'campaña_id' y/o 'personaje_id'"]
        )
    if not gestor.existe_campaña(campaña_id):
        return None, ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"])
    try:
        return gestor.cargar_ficha(campaña_id, personaje_id), None
    except ErrorEstadoNoEncontrado:
        return None, ResultadoHerramienta(ok=False, errores=[f"ficha no existe: {personaje_id!r}"])
    except ErrorEstado as e:
        return None, ResultadoHerramienta(ok=False, errores=[f"ficha inválida: {e}"])


def _validar_entero_positivo(
    valor: Any, campo: str, *, defecto: int | None = None
) -> tuple[int | None, ResultadoHerramienta | None]:
    if valor is None and defecto is not None:
        return defecto, None
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None, ResultadoHerramienta(ok=False, errores=[f"'{campo}' debe ser un entero"])
    if valor <= 0:
        return None, ResultadoHerramienta(ok=False, errores=[f"'{campo}' debe ser > 0"])
    return valor, None


def _buscar_entrada_catalogo(
    objeto_id: str,
    catalogo: Mapping[str, EntradaObjeto],
) -> EntradaObjeto | None:
    if objeto_id in catalogo:
        return catalogo[objeto_id]
    local = _id_local(objeto_id)
    if local in catalogo:
        return catalogo[local]
    normalizado = _normalizar_texto(objeto_id)
    for entrada in catalogo.values():
        if _id_local(entrada.id) == local or _normalizar_texto(entrada.nombre) == normalizado:
            return entrada
    return None


def _evento_equipo(nombre: str, tipo: str, objetivo: str, motivo: str | None, datos: Any) -> Evento:
    return crear_evento(
        tipo,
        actor=_ACTOR_DM,
        objetivo=objetivo,
        tool=nombre,
        motivo=motivo,
        datos=datos,
    )


def _calcular_comprar(
    gestor: GestorEstado,
    args: dict[str, Any],
    *,
    nombre: str,
    catalogo_objetos: Mapping[str, EntradaObjeto] | None = None,
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo puro de `equipo.comprar`."""
    campaña_id = args.get("campaña_id")
    personaje_id = args.get("personaje_id")
    objeto_id = args.get("objeto_id")
    if not objeto_id or not isinstance(objeto_id, str):
        return ResultadoHerramienta(ok=False, errores=["falta 'objeto_id'"]), None, []

    cantidad, err = _validar_entero_positivo(args.get("cantidad"), "cantidad", defecto=1)
    if err:
        return err, None, []
    assert cantidad is not None

    ficha, err = _cargar_ficha(gestor, campaña_id, personaje_id)
    if err:
        return err, None, []
    assert ficha is not None

    catalogo = catalogo_objetos if catalogo_objetos is not None else catalogo_objetos_srd()
    entrada = _buscar_entrada_catalogo(objeto_id, catalogo)
    if entrada is None:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"objeto no encontrado en el catálogo: {objeto_id!r}"]
            ),
            None,
            [],
        )

    try:
        actualizada, gasto = calcular_compra(ficha, entrada, cantidad=cantidad)
    except ErrorReglasEquipo as e:
        return ResultadoHerramienta(ok=False, errores=[str(e)]), None, []

    motivo = args.get("motivo")
    datos_evento = {
        "campaña_id": campaña_id,
        "personaje_id": ficha.id,
        "objeto_id": entrada.id,
        "nombre": entrada.nombre,
        "cantidad": cantidad,
        "gasto": gasto,
        "oro_antes": ficha.oro,
        "oro_despues": actualizada.oro,
    }
    evento = _evento_equipo(nombre, "objeto_comprado", ficha.id, motivo, datos_evento)
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            **datos_evento,
            "inventario": [item.model_dump(mode="json") for item in actualizada.inventario],
        },
    )
    return resultado, actualizada, [evento]


def _calcular_vender(
    gestor: GestorEstado,
    args: dict[str, Any],
    *,
    nombre: str,
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo puro de `equipo.vender`."""
    campaña_id = args.get("campaña_id")
    personaje_id = args.get("personaje_id")
    objeto_id = args.get("objeto_id")
    if not objeto_id or not isinstance(objeto_id, str):
        return ResultadoHerramienta(ok=False, errores=["falta 'objeto_id'"]), None, []

    cantidad, err = _validar_entero_positivo(args.get("cantidad"), "cantidad", defecto=1)
    if err:
        return err, None, []
    assert cantidad is not None

    ratio_raw = args.get("ratio", 0.5)
    if isinstance(ratio_raw, bool) or not isinstance(ratio_raw, (int, float)):
        return ResultadoHerramienta(ok=False, errores=["'ratio' debe ser un número"]), None, []
    ratio = float(ratio_raw)

    ficha, err = _cargar_ficha(gestor, campaña_id, personaje_id)
    if err:
        return err, None, []
    assert ficha is not None

    try:
        actualizada, ingreso = calcular_venta(ficha, objeto_id, cantidad=cantidad, ratio=ratio)
    except ErrorReglasEquipo as e:
        return ResultadoHerramienta(ok=False, errores=[str(e)]), None, []

    motivo = args.get("motivo")
    datos_evento = {
        "campaña_id": campaña_id,
        "personaje_id": ficha.id,
        "objeto_id": _id_local(objeto_id),
        "cantidad": cantidad,
        "ratio": ratio,
        "ingreso": ingreso,
        "oro_antes": ficha.oro,
        "oro_despues": actualizada.oro,
    }
    evento = _evento_equipo(nombre, "objeto_vendido", ficha.id, motivo, datos_evento)
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            **datos_evento,
            "inventario": [item.model_dump(mode="json") for item in actualizada.inventario],
        },
    )
    return resultado, actualizada, [evento]


def _calcular_otorgar_oro(
    gestor: GestorEstado,
    args: dict[str, Any],
    *,
    nombre: str,
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo puro de `equipo.otorgar_oro`."""
    campaña_id = args.get("campaña_id")
    personaje_id = args.get("personaje_id")
    cantidad, err = _validar_entero_positivo(args.get("cantidad"), "cantidad")
    if err:
        return err, None, []
    assert cantidad is not None

    ficha, err = _cargar_ficha(gestor, campaña_id, personaje_id)
    if err:
        return err, None, []
    assert ficha is not None

    oro_antes = ficha.oro
    oro_despues = oro_antes + cantidad
    actualizada = ficha.model_copy(update={"oro": oro_despues})

    motivo = args.get("motivo")
    datos_evento = {
        "campaña_id": campaña_id,
        "personaje_id": ficha.id,
        "cantidad": cantidad,
        "oro_antes": oro_antes,
        "oro_despues": oro_despues,
    }
    evento = _evento_equipo(nombre, "oro_otorgado", ficha.id, motivo, datos_evento)
    resultado = ResultadoHerramienta(ok=True, datos=datos_evento)
    return resultado, actualizada, [evento]


def _buscar_consumible_en_inventario(
    ficha: Ficha, objeto_id: str
) -> tuple[int, ObjetoInventario] | None:
    buscado_id = _id_local(objeto_id)
    buscado_nombre = _normalizar_texto(objeto_id)
    for idx, item in enumerate(ficha.inventario):
        if buscado_id in {_id_local(item.id), _id_local(item.catalogo_id or "")}:
            return idx, item
    for idx, item in enumerate(ficha.inventario):
        if _normalizar_texto(item.nombre) == buscado_nombre:
            return idx, item
    return None


def _calcular_usar_consumible(
    gestor: GestorEstado,
    args: dict[str, Any],
    *,
    nombre: str,
    catalogo_objetos: Mapping[str, EntradaObjeto] | None = None,
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo puro de `equipo.usar_consumible`."""
    campaña_id = args.get("campaña_id")
    personaje_id = args.get("personaje_id")
    objeto_id = args.get("objeto_id")
    if not objeto_id or not isinstance(objeto_id, str):
        return ResultadoHerramienta(ok=False, errores=["falta 'objeto_id'"]), None, []

    cantidad_curacion_arg = args.get("cantidad_curacion")
    if cantidad_curacion_arg is not None:
        _, err = _validar_entero_positivo(cantidad_curacion_arg, "cantidad_curacion")
        if err:
            return err, None, []

    semilla = args.get("semilla")
    if semilla is not None and (isinstance(semilla, bool) or not isinstance(semilla, int)):
        return ResultadoHerramienta(ok=False, errores=["'semilla' debe ser un entero"]), None, []

    ficha, err = _cargar_ficha(gestor, campaña_id, personaje_id)
    if err:
        return err, None, []
    assert ficha is not None

    encontrado = _buscar_consumible_en_inventario(ficha, objeto_id)
    if encontrado is None:
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[f"no se encontró el consumible {objeto_id!r} en el inventario"],
            ),
            None,
            [],
        )
    idx, item = encontrado

    catalogo = catalogo_objetos if catalogo_objetos is not None else catalogo_objetos_srd()
    entrada = _buscar_entrada_catalogo(item.catalogo_id or item.id, catalogo)
    categoria = item.categoria or (entrada.categoria if entrada else None)
    if categoria != "consumible":
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[f"el objeto {item.id!r} no es un consumible"],
            ),
            None,
            [],
        )

    cantidad_antes = item.cantidad
    cantidad_despues = cantidad_antes - 1
    inventario = list(ficha.inventario)
    if cantidad_despues <= 0:
        inventario.pop(idx)
    else:
        inventario[idx] = item.model_copy(update={"cantidad": cantidad_despues})

    curacion_formula: str | None = entrada.curacion if entrada else None
    curacion_tirada: dict[str, Any] | None = None
    curacion_solicitada: int | None = None
    if cantidad_curacion_arg is not None:
        curacion_solicitada = cantidad_curacion_arg
    elif curacion_formula is not None:
        tirada = tirar_dados(curacion_formula, semilla=semilla)
        curacion_solicitada = tirada.total
        curacion_tirada = {
            "dados": tirada.dados,
            "modificador": tirada.modificador,
            "total": tirada.total,
        }

    hp_antes = ficha.hp_actual
    hp_despues = hp_antes
    curacion_aplicada = 0
    updates: dict[str, Any] = {"inventario": inventario}
    if curacion_solicitada is not None:
        hp_despues = min(ficha.hp_max, hp_antes + curacion_solicitada)
        curacion_aplicada = hp_despues - hp_antes
        updates["hp_actual"] = hp_despues
        if hp_antes == 0 and hp_despues > 0:
            updates["salvaciones_muerte_exitos"] = 0
            updates["salvaciones_muerte_fallos"] = 0
            updates["estabilizado"] = False

    actualizada = ficha.model_copy(update=updates)
    motivo = args.get("motivo")
    datos_uso: dict[str, Any] = {
        "campaña_id": campaña_id,
        "personaje_id": ficha.id,
        "objeto_id": item.id,
        "nombre": item.nombre,
        "cantidad_antes": cantidad_antes,
        "cantidad_despues": cantidad_despues,
    }
    eventos: list[Evento] = [
        _evento_equipo(nombre, "consumible_usado", ficha.id, motivo, datos_uso)
    ]

    datos_resultado: dict[str, Any] = {
        **datos_uso,
        "hp_antes": hp_antes,
        "hp_despues": hp_despues,
        "curacion_aplicada": curacion_aplicada,
        "inventario": [obj.model_dump(mode="json") for obj in actualizada.inventario],
    }
    if curacion_formula is not None:
        datos_resultado["curacion_formula"] = curacion_formula
    if curacion_tirada is not None:
        datos_resultado["curacion_tirada"] = curacion_tirada

    if curacion_solicitada is not None:
        ev_antes = estado_vital(
            hp_antes,
            ficha.hp_max,
            ficha.salvaciones_muerte_exitos,
            ficha.salvaciones_muerte_fallos,
            ficha.estabilizado,
        )
        ev_despues = estado_vital(
            hp_despues,
            actualizada.hp_max,
            actualizada.salvaciones_muerte_exitos,
            actualizada.salvaciones_muerte_fallos,
            actualizada.estabilizado,
        )
        datos_curacion: dict[str, Any] = {
            "campaña_id": campaña_id,
            "personaje_id": ficha.id,
            "cantidad": curacion_aplicada,
            "cantidad_solicitada": curacion_solicitada,
            "hp_antes": hp_antes,
            "hp_despues": hp_despues,
            "hp_max": actualizada.hp_max,
            "estado_vital_antes": ev_antes,
            "estado_vital_despues": ev_despues,
            "fuente": item.id,
        }
        if curacion_formula is not None:
            datos_curacion["formula"] = curacion_formula
        if curacion_tirada is not None:
            datos_curacion["tirada"] = curacion_tirada
        eventos.append(
            _evento_equipo(nombre, "curacion_aplicada", ficha.id, motivo, datos_curacion)
        )

    return ResultadoHerramienta(ok=True, datos=datos_resultado), actualizada, eventos


class _ToolEquipoBase:
    requiere: list[str] = []
    modifica: list[str] = ["ficha", "eventos"]
    nombre: str

    def __init__(
        self,
        gestor: GestorEstado,
        registro_eventos: RegistroEventosEstado,
        transiciones: GestorTransiciones | None = None,
        *,
        catalogo_objetos: Mapping[str, EntradaObjeto] | None = None,
    ) -> None:
        self.gestor = gestor
        self.eventos = registro_eventos
        self._catalogo_objetos = catalogo_objetos
        self._adaptador = AdaptadorTransicion(gestor, registro_eventos, transiciones=transiciones)

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def _persistir(self, campaña_id: str, actualizada: Ficha, eventos: Sequence[Evento]) -> Ficha:
        return self._adaptador.guardar_ficha(campaña_id, actualizada, eventos, tool=self.nombre)


class _ToolEquipoComprar(_ToolEquipoBase):
    nombre = "equipo.comprar"
    descripcion = (
        "Compra un objeto del catálogo SRD descontando su valor en oro y respetando "
        "la capacidad máxima del inventario (20 objetos)."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "objeto_id": {"type": "string", "description": "ID o nombre del objeto en catálogo."},
            "cantidad": {"type": "integer", "minimum": 1, "default": 1},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "objeto_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_comprar(
            self.gestor, args, nombre=self.nombre, catalogo_objetos=self._catalogo_objetos
        )
        if actualizada is not None:
            self._persistir(args["campaña_id"], actualizada, eventos)
        return resultado


class _ToolEquipoVender(_ToolEquipoBase):
    nombre = "equipo.vender"
    descripcion = (
        "Vende una cantidad de un objeto del inventario obteniendo oro según el ratio (0.5)."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "objeto_id": {"type": "string", "description": "ID del objeto en inventario."},
            "cantidad": {"type": "integer", "minimum": 1, "default": 1},
            "ratio": {"type": "number", "exclusiveMinimum": 0, "maximum": 1, "default": 0.5},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "objeto_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_vender(self.gestor, args, nombre=self.nombre)
        if actualizada is not None:
            self._persistir(args["campaña_id"], actualizada, eventos)
        return resultado


class _ToolEquipoOtorgarOro(_ToolEquipoBase):
    nombre = "equipo.otorgar_oro"
    descripcion = "Otorga monedas de oro a un personaje (recompensa, tesoro o botín)."
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "cantidad": {"type": "integer", "minimum": 1},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "cantidad"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_otorgar_oro(
            self.gestor, args, nombre=self.nombre
        )
        if actualizada is not None:
            self._persistir(args["campaña_id"], actualizada, eventos)
        return resultado


class _ToolEquipoUsarConsumible(_ToolEquipoBase):
    nombre = "equipo.usar_consumible"
    descripcion = (
        "Consume 1 unidad de un objeto consumible del inventario y aplica su efecto "
        "(p. ej. curación tirando la fórmula del catálogo)."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "objeto_id": {"type": "string", "description": "ID o nombre del consumible."},
            "cantidad_curacion": {"type": "integer", "minimum": 1},
            "semilla": {"type": "integer"},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "objeto_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_usar_consumible(
            self.gestor, args, nombre=self.nombre, catalogo_objetos=self._catalogo_objetos
        )
        if actualizada is not None:
            self._persistir(args["campaña_id"], actualizada, eventos)
        return resultado


def _plan_equipo(
    inv: Invocacion,
    ctx: ContextoPlanificacion,
    resultado: ResultadoHerramienta,
    actualizada: Ficha | None,
    eventos: list[Evento],
    *,
    nombre: str,
) -> PlanInvocacion:
    if not resultado.ok or actualizada is None:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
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
        errores=resultado.errores,
        dominios=(dominio,),
    )


def planificar_equipo_comprar(
    gestor: GestorEstado,
    ctx: ContextoPlanificacion,
    inv: Invocacion,
    *,
    catalogo_objetos: Mapping[str, EntradaObjeto] | None = None,
) -> PlanInvocacion:
    resultado, actualizada, eventos = _calcular_comprar(
        gestor, inv.args_canonicos, nombre="equipo.comprar", catalogo_objetos=catalogo_objetos
    )
    return _plan_equipo(inv, ctx, resultado, actualizada, eventos, nombre="equipo.comprar")


def planificar_equipo_vender(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, actualizada, eventos = _calcular_vender(
        gestor, inv.args_canonicos, nombre="equipo.vender"
    )
    return _plan_equipo(inv, ctx, resultado, actualizada, eventos, nombre="equipo.vender")


def planificar_equipo_otorgar_oro(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, actualizada, eventos = _calcular_otorgar_oro(
        gestor, inv.args_canonicos, nombre="equipo.otorgar_oro"
    )
    return _plan_equipo(inv, ctx, resultado, actualizada, eventos, nombre="equipo.otorgar_oro")


def planificar_equipo_usar_consumible(
    gestor: GestorEstado,
    ctx: ContextoPlanificacion,
    inv: Invocacion,
    *,
    catalogo_objetos: Mapping[str, EntradaObjeto] | None = None,
) -> PlanInvocacion:
    resultado, actualizada, eventos = _calcular_usar_consumible(
        gestor,
        inv.args_canonicos,
        nombre="equipo.usar_consumible",
        catalogo_objetos=catalogo_objetos,
    )
    return _plan_equipo(inv, ctx, resultado, actualizada, eventos, nombre="equipo.usar_consumible")


def crear_planificadores_equipo(
    gestor: GestorEstado,
    *,
    catalogo_objetos: Mapping[str, EntradaObjeto] | None = None,
) -> dict[str, PlanificadorTool]:
    """Planificadores puros de las 4 tools de equipo (listos para R1-05 / DM-10)."""
    return {
        "equipo.comprar": lambda ctx, inv: planificar_equipo_comprar(
            gestor, ctx, inv, catalogo_objetos=catalogo_objetos
        ),
        "equipo.vender": lambda ctx, inv: planificar_equipo_vender(gestor, ctx, inv),
        "equipo.otorgar_oro": lambda ctx, inv: planificar_equipo_otorgar_oro(gestor, ctx, inv),
        "equipo.usar_consumible": lambda ctx, inv: planificar_equipo_usar_consumible(
            gestor, ctx, inv, catalogo_objetos=catalogo_objetos
        ),
    }


def crear_tools_equipo(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    transiciones: GestorTransiciones | None = None,
    *,
    catalogo_objetos: Mapping[str, EntradaObjeto] | None = None,
) -> list[Any]:
    """Crea las cuatro tools de equipo enlazadas a `GestorEstado` y al registro de eventos."""
    return [
        _ToolEquipoComprar(
            gestor, registro_eventos, transiciones, catalogo_objetos=catalogo_objetos
        ),
        _ToolEquipoVender(
            gestor, registro_eventos, transiciones, catalogo_objetos=catalogo_objetos
        ),
        _ToolEquipoOtorgarOro(
            gestor, registro_eventos, transiciones, catalogo_objetos=catalogo_objetos
        ),
        _ToolEquipoUsarConsumible(
            gestor, registro_eventos, transiciones, catalogo_objetos=catalogo_objetos
        ),
    ]
