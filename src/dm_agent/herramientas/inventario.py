"""Tools deterministas de inventario simple (F3.6, F5.8.3, F5.8.3a).

`inventario.listar`, `inventario.añadir`, `inventario.quitar`,
`inventario.equipar`, `inventario.desequipar`,
`inventario.usar_consumible_curacion`.

Operan solo sobre `Ficha.inventario` (lista de `ObjetoInventario`). Toda mutación
pasa por validación con `Ficha`, se guarda de forma atómica con `GestorEstado` y
registra un `Evento` canónico en `eventos.jsonl`. Desde F3.6, los cambios
semánticos de inventario deben hacerse con estas tools, no con `ficha.actualizar`
(que es genérica/administrativa).

F5.8.3: `inventario.usar_consumible_curacion` consume una poción de curación
del inventario y aplica curación al personaje.

F5.8.3a: La poción básica de curación usa la fórmula 2d4+2 cuando no se
proporciona una cantidad explícita. Si el usuario da cantidad_curacion, se
respeta ese valor como curación manual.

Coherente con D17 (D&D 5.5 narrativo en solitario): inventario simple y narrativo
(objetos de aventura, llaves, pociones, armas…). NO hay peso/carga, oro/economía,
rareza, attunement, slots ni propiedades complejas.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Ficha, ObjetoInventario
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import ErrorEstado, ErrorEstadoNoEncontrado, GestorEstado
from dm_agent.estado.transicion import GestorTransiciones
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.dados import tirar as tirar_dados
from dm_agent.herramientas.hp_xp import estado_vital
from dm_agent.nucleo.mutaciones import MutadorFicha, guardar_ficha_sin_conmutador

_ACTOR_DM = "dm"

_SCHEMA_OBJETO = {
    "type": "object",
    "description": "Objeto de inventario conforme al esquema ObjetoInventario.",
}


def _cantidad_positiva(valor: Any) -> tuple[int | None, ResultadoHerramienta | None]:
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None, ResultadoHerramienta(ok=False, errores=["'cantidad' debe ser un entero"])
    if valor <= 0:
        return None, ResultadoHerramienta(ok=False, errores=["'cantidad' debe ser > 0"])
    return valor, None


class _ToolInventarioBase:
    requiere: list[str] = []
    modifica: list[str] = []
    #: Ver `_ToolHpXpBase.nombre`.
    nombre: str

    def __init__(
        self,
        gestor: GestorEstado,
        registro_eventos: RegistroEventosEstado,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        self.gestor = gestor
        self.eventos = registro_eventos
        # Toda escritura de ficha pasa por el adaptador. Sin conmutador
        # (`transiciones=None`) escribe con `guardar_ficha` + `append`, que es
        # exactamente lo que hacían estas tools antes de R0-03.
        self._mutar = MutadorFicha(gestor, registro_eventos, transiciones=transiciones)
        # El conmutador **recibido**, no el que resolvió el adaptador: hay dos caminhos
        # que escribir y hay que saber cuál se pisa. El adaptador no sirve para
        # averiguarlo, porque cuando no recibe conmutador construye uno propio.
        self._conmutador = transiciones

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def _cargar(
        self, campaña_id: str | None, personaje_id: str | None
    ) -> tuple[Ficha | None, ResultadoHerramienta | None]:
        if not campaña_id or not personaje_id:
            return None, ResultadoHerramienta(
                ok=False, errores=["faltan 'campaña_id' y/o 'personaje_id'"]
            )
        if not self.gestor.existe_campaña(campaña_id):
            return None, ResultadoHerramienta(
                ok=False, errores=[f"campaña no existe: {campaña_id!r}"]
            )
        try:
            return self.gestor.cargar_ficha(campaña_id, personaje_id), None
        except ErrorEstadoNoEncontrado:
            return None, ResultadoHerramienta(
                ok=False, errores=[f"ficha no existe: {personaje_id!r}"]
            )
        except ErrorEstado as e:
            return None, ResultadoHerramienta(ok=False, errores=[f"ficha inválida: {e}"])

    def _guardar_con_inventario(
        self, campaña_id: str, ficha: Ficha, inventario: list[dict[str, Any]]
    ) -> Ficha:
        """El candidato con el inventario cambiado, **sin escribirlo**.

        Devuelve el candidato y no persiste nada: quien persiste es `_comitar`, que lo
        comita junto con su evento. Separar las dos cosas es lo que permitía escribir la
        ficha y después fallar el `append`, dejando un inventario cambiado en el log de
        nadie.
        """
        return Ficha.model_validate({**ficha.model_dump(), "inventario": inventario})

    def _evento(self, tipo: str, datos: dict[str, Any]) -> Evento:
        """El evento canónico de una mutación de inventario.

        Un solo constructor para las dos vías (transición y camino directo): si cada
        una montara su `crear_evento` por separado, el `tipo`, el `actor` o el payload
        podrían divergir sin que ningún test lo notara, y el log contaría hechos
        distintos según cómo estuvo cableada la campaña.

        Lleva `tool` puesto porque el conmutador la lee para nombrar el pendiente: un
        evento construido sin `tool` y rotulado más tarde sería un evento que viajó
        por el sistema sin dueño.
        """
        return crear_evento(
            tipo,
            actor=_ACTOR_DM,
            objetivo=datos.get("personaje_id"),
            tool=self.nombre,
            motivo=datos.get("motivo"),
            datos=datos,
        )

    def _registrar(self, campaña_id: str, tipo: str, datos: dict[str, Any]) -> None:
        """Registra un evento que **no** muta estado.

        Va al conmutador si lo hay: un evento suelto también deja pendiente y es
        recuperable por `id` en lugar de perderse si el proceso cae entre la decisión
        y el `append`.
        """
        self._mutar.registrar(campaña_id, self._evento(tipo, datos))

    def _comitar(
        self,
        campaña_id: str,
        actualizada: Ficha,
        tipo: str,
        datos: dict[str, Any],
        eventos_extra: Sequence[Evento] = (),
    ) -> None:
        """Estado + evento(s) en una sola transición.

        `eventos_extra` es para la única mutación que narra dos hechos a la vez (usar
        un consumible: se consume **y** cura). Van en la misma transición porque son
        una sola escritura de la misma ficha; comitarlos por separado dejaría un
        pendiente a medias con el objeto ya consumido y la curación sin registrar.

        `TransicionInterrumpida` se propaga: quien la convierte en `ok=False` es el
        `ejecutar` de la tool, que sabe qué datos devolver. El camino sin conmutador
        no la levanta nunca —escribe y apenda como siempre.
        """
        if self._conmutador is None:
            # Sin conmutador: el primitivo central (`nucleo/mutaciones.py`), no un
            # `guardar_ficha` de esta clase. Once herramientas necesitan el mismo
            # camino directo; tenerlo copiado en cada una es la politica de I-2
            # duplicada, y la auditoria de rutas no tendria un unico sitio al que
            # exigirle cuenta. Los hechos viajan con la ficha: mismo orden (estado,
            # luego log) y mismo dedupe por `id` que aplica la reparacion.
            guardar_ficha_sin_conmutador(
                self.gestor,
                self.eventos,
                campaña_id,
                actualizada,
                [self._evento(tipo, datos), *eventos_extra],
            )
            return
        self._mutar.ficha(campaña_id, actualizada, [self._evento(tipo, datos), *eventos_extra])

    @staticmethod
    def _salida(ficha: Ficha) -> dict[str, Any]:
        return {
            "personaje_id": ficha.id,
            "inventario": [o.model_dump(mode="json") for o in ficha.inventario],
        }


class _ToolInventarioListar(_ToolInventarioBase):
    nombre = "inventario.listar"
    descripcion = "Lista el inventario de un personaje. No modifica ni registra evento."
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
        ficha, err = self._cargar(args.get("campaña_id"), args.get("personaje_id"))
        if err:
            return err
        assert ficha is not None
        return ResultadoHerramienta(ok=True, datos=self._salida(ficha))


class _ToolInventarioAñadir(_ToolInventarioBase):
    nombre = "inventario.añadir"
    descripcion = (
        "Añade un objeto al inventario. Si ya existe uno con el mismo id, suma cantidades. "
        "Valida el objeto, guarda y registra evento."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "objeto": _SCHEMA_OBJETO,
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "objeto"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        objeto = args.get("objeto")
        if not isinstance(objeto, dict):
            return ResultadoHerramienta(ok=False, errores=["'objeto' debe ser un objeto"])
        try:
            nuevo = ObjetoInventario.model_validate(objeto)
        except ValidationError as e:
            return ResultadoHerramienta(
                ok=False,
                errores=[
                    f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()
                ],
            )

        ficha, err = self._cargar(args.get("campaña_id"), args.get("personaje_id"))
        if err:
            return err
        assert ficha is not None
        campaña_id = args["campaña_id"]
        motivo = args.get("motivo")

        inventario = [o.model_dump() for o in ficha.inventario]
        existente = next((o for o in inventario if o["id"] == nuevo.id), None)
        if existente is not None:
            cantidad_antes = existente["cantidad"]
            existente["cantidad"] += nuevo.cantidad
            if nuevo.descripcion:  # actualiza descripción solo si viene no vacía
                existente["descripcion"] = nuevo.descripcion
            cantidad_despues = existente["cantidad"]
        else:
            inventario.append(nuevo.model_dump())
            cantidad_antes = 0
            cantidad_despues = nuevo.cantidad

        actualizada = self._guardar_con_inventario(campaña_id, ficha, inventario)
        self._comitar(
            campaña_id,
            actualizada,
            "objeto_añadido",
            {
                "personaje_id": ficha.id,
                "objeto_id": nuevo.id,
                "nombre": nuevo.nombre,
                "cantidad": nuevo.cantidad,
                "cantidad_antes": cantidad_antes,
                "cantidad_despues": cantidad_despues,
                "motivo": motivo,
            },
        )
        return ResultadoHerramienta(ok=True, datos=self._salida(actualizada))


class _ToolInventarioQuitar(_ToolInventarioBase):
    nombre = "inventario.quitar"
    descripcion = (
        "Quita unidades de un objeto por id. Si la cantidad llega a 0, elimina el objeto. "
        "Rechaza quitar más de lo disponible. Guarda y registra evento."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "objeto_id": {"type": "string"},
            "cantidad": {"type": "integer", "description": "Unidades a quitar (> 0)."},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "objeto_id", "cantidad"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        cantidad, err = _cantidad_positiva(args.get("cantidad"))
        if err:
            return err
        objeto_id = args.get("objeto_id")
        if not objeto_id:
            return ResultadoHerramienta(ok=False, errores=["falta 'objeto_id'"])

        ficha, err = self._cargar(args.get("campaña_id"), args.get("personaje_id"))
        if err:
            return err
        assert ficha is not None and cantidad is not None
        campaña_id = args["campaña_id"]
        motivo = args.get("motivo")

        inventario = [o.model_dump() for o in ficha.inventario]
        obj = next((o for o in inventario if o["id"] == objeto_id), None)
        if obj is None:
            return ResultadoHerramienta(ok=False, errores=[f"objeto no existe: {objeto_id!r}"])
        if cantidad > obj["cantidad"]:
            return ResultadoHerramienta(
                ok=False,
                errores=[
                    f"no se puede quitar {cantidad}: solo hay {obj['cantidad']} de {objeto_id!r}"
                ],
            )

        cantidad_antes = obj["cantidad"]
        if cantidad == obj["cantidad"]:
            inventario = [o for o in inventario if o["id"] != objeto_id]
        else:
            obj["cantidad"] -= cantidad
        cantidad_despues = cantidad_antes - cantidad

        actualizada = self._guardar_con_inventario(campaña_id, ficha, inventario)
        self._comitar(
            campaña_id,
            actualizada,
            "objeto_quitado",
            {
                "personaje_id": ficha.id,
                "objeto_id": objeto_id,
                "nombre": obj["nombre"],
                "cantidad": cantidad,
                "cantidad_antes": cantidad_antes,
                "cantidad_despues": cantidad_despues,
                "motivo": motivo,
            },
        )
        return ResultadoHerramienta(ok=True, datos=self._salida(actualizada))


class _ToolInventarioEquipar(_ToolInventarioBase):
    _equipar = True
    nombre = "inventario.equipar"
    descripcion = (
        "Marca un objeto como equipado. Guarda y registra evento. Sin slots ni exclusividad."
    )
    modifica = ["ficha", "eventos"]
    _tipo_evento = "objeto_equipado"
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "objeto_id": {"type": "string"},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "objeto_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        objeto_id = args.get("objeto_id")
        if not objeto_id:
            return ResultadoHerramienta(ok=False, errores=["falta 'objeto_id'"])
        ficha, err = self._cargar(args.get("campaña_id"), args.get("personaje_id"))
        if err:
            return err
        assert ficha is not None
        campaña_id = args["campaña_id"]
        motivo = args.get("motivo")

        inventario = [o.model_dump() for o in ficha.inventario]
        obj = next((o for o in inventario if o["id"] == objeto_id), None)
        if obj is None:
            return ResultadoHerramienta(ok=False, errores=[f"objeto no existe: {objeto_id!r}"])
        obj["equipado"] = self._equipar

        actualizada = self._guardar_con_inventario(campaña_id, ficha, inventario)
        self._comitar(
            campaña_id,
            actualizada,
            self._tipo_evento,
            {
                "personaje_id": ficha.id,
                "objeto_id": objeto_id,
                "nombre": obj["nombre"],
                "motivo": motivo,
            },
        )
        return ResultadoHerramienta(ok=True, datos=self._salida(actualizada))


class _ToolInventarioDesequipar(_ToolInventarioEquipar):
    _equipar = False
    nombre = "inventario.desequipar"
    descripcion = "Marca un objeto como no equipado. Guarda y registra evento."
    _tipo_evento = "objeto_desequipado"


def _normalizar_nombre(texto: str) -> str:
    """Translitera a ASCII y baja a minúsculas para comparación de nombres."""
    nfkd = unicodedata.normalize("NFKD", texto)
    ascii_text = "".join(c for c in nfkd if not unicodedata.combining(c))
    return ascii_text.lower().strip()


# Nombres aceptados para poción de curación (normalizados).
_POCIONES_CURACION = frozenset(
    {
        "pocion de curacion",
        "pocion",
        "pocion curativa",
    }
)


def _es_pocion_curacion(nombre: str) -> bool:
    """Devuelve True si el nombre del objeto coincide con una poción de curación."""
    return _normalizar_nombre(nombre) in _POCIONES_CURACION


class _ToolUsarConsumibleCuracion(_ToolInventarioBase):
    """F5.8.3/F5.8.3a: consume una poción de curación del inventario y aplica curación.

    Busca por nombre (insensible a mayúsculas/acentos), consume 1 unidad,
    aplica curación (2d4+2 si no se especifica cantidad_curacion), no supera hp_max,
    limpia estabilizado y resetea salvaciones si cura desde 0 HP.

    Si cantidad_curacion viene explícitamente, se respeta ese valor.
    """

    nombre = "inventario.usar_consumible_curacion"
    descripcion = (
        "Usa un consumible curativo del inventario (poción de curación). "
        "Busca el objeto por nombre, consume 1 unidad y aplica curación. "
        "Si no se especifica cantidad_curacion, tira 2d4+2. "
        "No supera hp_max. Desde 0 HP: limpia estabilización y resetea salvaciones de muerte."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "item_nombre": {
                "type": "string",
                "description": "Nombre del consumible (p. ej. 'poción de curación').",
            },
            "cantidad_curacion": {
                "type": "integer",
                "description": "Puntos de curación. Si no se proporciona, tira 2d4+2.",
            },
            "motivo": {
                "type": "string",
                "description": "Motivo narrativo del uso del consumible.",
            },
        },
        "required": ["campaña_id", "personaje_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id = args.get("campaña_id")
        personaje_id = args.get("personaje_id")
        if not campaña_id or not personaje_id:
            return ResultadoHerramienta(
                ok=False, errores=["faltan 'campaña_id' y/o 'personaje_id'"]
            )

        item_nombre = args.get("item_nombre", "poción de curación")
        cantidad_curacion = args.get("cantidad_curacion")
        motivo = args.get("motivo", "")

        # Validar cantidad_curacion si viene explícitamente
        if cantidad_curacion is not None:
            if isinstance(cantidad_curacion, bool) or not isinstance(cantidad_curacion, int):
                return ResultadoHerramienta(
                    ok=False, errores=["'cantidad_curacion' debe ser un entero"]
                )
            if cantidad_curacion <= 0:
                return ResultadoHerramienta(ok=False, errores=["'cantidad_curacion' debe ser > 0"])

        ficha, err = self._cargar(campaña_id, personaje_id)
        if err:
            return err
        assert ficha is not None

        # Buscar poción en inventario por nombre (insensible a acentos/case)
        inventario = [o.model_dump() for o in ficha.inventario]
        obj_idx = None
        nombre_busqueda = _normalizar_nombre(item_nombre)
        for i, o in enumerate(inventario):
            if _es_pocion_curacion(o["nombre"]):
                # Si se proporcionó un nombre específico, intentar coincidencia exacta primero
                if nombre_busqueda and _normalizar_nombre(o["nombre"]) == nombre_busqueda:
                    obj_idx = i
                    break
                # De lo contrario, usar la primera poción encontrada
                if obj_idx is None:
                    obj_idx = i

        if obj_idx is None:
            return ResultadoHerramienta(
                ok=False,
                errores=[f"No se encontró una poción de curación en el inventario de {ficha.id}."],
            )

        obj = inventario[obj_idx]
        cantidad_antes = obj["cantidad"]

        # Determinar curación: explícita o 2d4+2
        curacion_formula = None
        curacion_tirada = None
        if cantidad_curacion is None:
            tirada = tirar_dados("2d4+2")
            cantidad_curacion = tirada.total
            curacion_formula = "2d4+2"
            curacion_tirada = {
                "dados": tirada.dados,
                "modificador": tirada.modificador,
                "total": tirada.total,
            }

        # Consumir 1 unidad
        if cantidad_antes <= 1:
            inventario.pop(obj_idx)
        else:
            inventario[obj_idx]["cantidad"] -= 1
        cantidad_despues = cantidad_antes - 1

        # Aplicar curación
        hp_antes = ficha.hp_actual
        hp_despues = min(ficha.hp_max, hp_antes + cantidad_curacion)
        curacion_aplicada = hp_despues - hp_antes

        # Estado vital antes
        exitos_antes = getattr(ficha, "salvaciones_muerte_exitos", 0)
        fallos_antes = getattr(ficha, "salvaciones_muerte_fallos", 0)
        estabilizado_antes = getattr(ficha, "estabilizado", False)
        ev_antes = estado_vital(
            hp_antes, ficha.hp_max, exitos_antes, fallos_antes, estabilizado_antes
        )

        # Construir nueva ficha con HP e inventario actualizados
        dump = ficha.model_dump()
        dump["hp_actual"] = hp_despues
        dump["inventario"] = inventario

        # Limpiar estabilización y resetear salvaciones si cura desde 0 HP
        if hp_antes == 0 and hp_despues > 0:
            dump["salvaciones_muerte_exitos"] = 0
            dump["salvaciones_muerte_fallos"] = 0
            dump["estabilizado"] = False

        actualizada = Ficha.model_validate(dump)

        # Estado vital después
        exitos_despues = getattr(actualizada, "salvaciones_muerte_exitos", 0)
        fallos_despues = getattr(actualizada, "salvaciones_muerte_fallos", 0)
        estabilizado_despues = getattr(actualizada, "estabilizado", False)
        ev_despues = estado_vital(
            hp_despues, actualizada.hp_max, exitos_despues, fallos_despues, estabilizado_despues
        )

        # Los dos hechos de un mismo consumo (se consume el objeto y se cura el HP)
        # se comitan con la ficha en **una** transición: dos escrituras de la misma
        # ficha serían dos oportunidades de quedarse a medias.
        self._comitar(
            campaña_id,
            actualizada,
            "consumible_usado",
            {
                "personaje_id": ficha.id,
                "objeto_id": obj["id"],
                "item_nombre": obj["nombre"],
                "cantidad_consumida": 1,
                "cantidad_antes": cantidad_antes,
                "cantidad_despues": cantidad_despues,
                "motivo": motivo,
            },
            eventos_extra=[
                self._evento(
                    "curacion_aplicada",
                    {
                        "cantidad": cantidad_curacion,
                        "curacion_aplicada": curacion_aplicada,
                        "hp_antes": hp_antes,
                        "hp_despues": hp_despues,
                        "fuente": obj["nombre"],
                        "formula": curacion_formula,
                        "motivo": motivo,
                    },
                )
            ],
        )

        data: dict[str, Any] = {
            "personaje_id": ficha.id,
            "item_nombre": obj["nombre"],
            "consumido": True,
            "cantidad_consumida": 1,
            "hp_antes": hp_antes,
            "hp_despues": hp_despues,
            "hp_max": actualizada.hp_max,
            "curacion_solicitada": cantidad_curacion,
            "curacion_aplicada": curacion_aplicada,
            "fuente": obj["nombre"],
            "inventario_actualizado": True,
            "estado_vital_antes": ev_antes,
            "estado_vital_despues": ev_despues,
            "estabilizado": estabilizado_despues,
            "salvaciones_muerte": {
                "exitos": exitos_despues,
                "fallos": fallos_despues,
            },
            "motivo": motivo,
        }

        if curacion_formula is not None:
            data["curacion_formula"] = curacion_formula
            data["curacion_tirada"] = curacion_tirada

        return ResultadoHerramienta(ok=True, datos=data)


def crear_tools_inventario(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    transiciones: GestorTransiciones | None = None,
) -> list[Any]:
    """Crea las seis tools de inventario enlazadas a `GestorEstado` y al registro de eventos.

    `transiciones` es el conmutador opcional: con él, las cinco tools que mutan comitan
    ficha y eventos juntos; sin él escriben como siempre.
    """
    return [
        _ToolInventarioListar(gestor, registro_eventos, transiciones),
        _ToolInventarioAñadir(gestor, registro_eventos, transiciones),
        _ToolInventarioQuitar(gestor, registro_eventos, transiciones),
        _ToolInventarioEquipar(gestor, registro_eventos, transiciones),
        _ToolInventarioDesequipar(gestor, registro_eventos, transiciones),
        _ToolUsarConsumibleCuracion(gestor, registro_eventos, transiciones),
    ]
