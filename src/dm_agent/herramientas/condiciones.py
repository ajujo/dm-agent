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
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import ErrorEstado, ErrorEstadoNoEncontrado, GestorEstado
from dm_agent.estado.transicion import GestorTransiciones
from dm_agent.herramientas.base import ResultadoHerramienta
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
        """Valida IDs a tiempo de ejecución (str, strip() no vacío).

        Devuelve los IDs originales sin normalizar para usarlos en la
        búsqueda; si alguno es inválido o inseguro (ruta) devuelve el error
        controlado."""
        for nombre, valor in (("campaña_id", campaña_id), ("personaje_id", personaje_id)):
            if not isinstance(valor, str) or not valor.strip():
                return None, None, _error_id(nombre)
            if "\x00" in valor:
                return None, None, _error_id_nul(nombre, valor)
            if valor in {".", ".."} or "/" in valor or "\\" in valor:
                return None, None, _error_id_ruta(nombre, valor)
        return campaña_id, personaje_id, None

    @staticmethod
    def _validar_motivo(valor: Any) -> ResultadoHerramienta | None:
        """`motivo` es opcional; si se da, debe ser `str`."""
        if valor is None or isinstance(valor, str):
            return None
        return ResultadoHerramienta(ok=False, errores=["'motivo' debe ser un string"])

    @staticmethod
    def _normalizar_condicion(
        valor: Any,
    ) -> tuple[str | None, ResultadoHerramienta | None]:
        """Valida y normaliza la condición solicitada (`strip().lower()`)."""
        if not isinstance(valor, str):
            return None, ResultadoHerramienta(ok=False, errores=["'condicion' debe ser un string"])
        normalizada = valor.strip().lower()
        if not normalizada:
            return None, ResultadoHerramienta(
                ok=False, errores=["'condicion' no puede quedar vacía tras strip()"]
            )
        return normalizada, None

    def _cargar(
        self, campaña_id: str, personaje_id: str
    ) -> tuple[Ficha | None, ResultadoHerramienta | None]:
        try:
            existe = self.gestor.existe_campaña(campaña_id)
        except (ValueError, OSError) as e:
            return None, ResultadoHerramienta(ok=False, errores=[f"campaña no accesible: {e}"])
        if not existe:
            return None, ResultadoHerramienta(
                ok=False, errores=[f"campaña no existe: {campaña_id!r}"]
            )
        try:
            return self.gestor.cargar_ficha(campaña_id, personaje_id), None
        except (ValueError, OSError) as e:
            return None, ResultadoHerramienta(ok=False, errores=[f"ficha no accesible: {e}"])
        except ErrorEstadoNoEncontrado:
            return None, ResultadoHerramienta(
                ok=False, errores=[f"ficha no existe: {personaje_id!r}"]
            )
        except ErrorEstado as e:
            return None, ResultadoHerramienta(ok=False, errores=[f"ficha inválida: {e}"])

    def _registrar(self, campaña_id: str, tipo: str, datos: dict[str, Any]) -> None:
        """Registra un evento **sin** mutar estado (un no-op idempotente).

        Va al conmutador si lo hay: un evento suelto también deja pendiente y es
        recuperable por `id`, en lugar de perderse si el proceso cae entre la
        decisión y el `append`.
        """
        self._mutar.registrar(campaña_id, self._evento(tipo, datos))

    def _comitar(
        self, campaña_id: str, actualizada: Ficha, tipo: str, datos: dict[str, Any]
    ) -> None:
        """Estado + evento en una sola transición.

        El evento se construye antes de escribir, con el mismo `tipo`/`datos` que ya
        registraba la tool, y se comita junto con la ficha: antes la tool escribía la
        ficha y después appendeaba, y un fallo entre los dos pasos dejaba una ficha
        cambiada sin ningún hecho que lo explicara.

        `TransicionInterrumpida` no se captura aquí: la propagan los dos llamadores,
        que son quienes saben convertirla en el error de tool correspondiente. El
        camino sin conmutador no la levanta nunca —escribe y apenda como siempre.
        """
        self._transicionar(campaña_id, actualizada, tipo, datos)

    def _evento(self, tipo: str, datos: dict[str, Any]) -> Evento:
        """El evento canónico de una mutación de condiciones.

        Un solo constructor para las dos vías (transición y camino directo): si cada
        una montara su `crear_evento` por separado, el `tipo`, el `actor` o el
        payload podrían divergir sin que ningún test lo notara, y el log contaría
        hechos distintos según cómo estuvo cableada la campaña.

        Lleva `tool` puesto, y el conmutador la lee para nombrar el pendiente. La
        herramienta **no** se la añade después: `MutadorFicha` exige un solo evento
        con el `tool` ya correcto, porque un evento construido sin `tool` y rotulado
        más tarde sería un evento que viajó por el sistema sin dueño.
        """
        return crear_evento(
            tipo,
            actor=_ACTOR_DM,
            objetivo=datos.get("personaje_id"),
            tool=self.nombre,
            motivo=datos.get("motivo"),
            datos=datos,
        )

    def _transicionar(
        self, campaña_id: str, actualizada: Ficha, tipo: str, datos: dict[str, Any]
    ) -> None:
        """Escribe la ficha y su evento por el camino que corresponda.

        Resuelto **por atributo de instancia** y no por `self._mutar.usa_conmutador`
        para que un test pueda sustituir el camino por la simulación de un fallo y
        comprobar que la tool devuelve `ok=False` en vez de reventar. La condición es
        el conmutador que **recibió la tool**, no el que resolvió el adaptador: si el
        adaptador pudiera improvisar uno, una fixture que levanta tools sueltas
        empezaría a escribir `transicion_pendiente.json` en campañas que nadie cableó.

        * Sin conmutador (`transiciones=None`, el caso de las fixtures de tool): la
          ruta de siempre, `guardar_ficha` + `append`, en el primitivo central.
        * Con conmutador: `MutadorFicha` comita estado y evento con pendiente.
        """
        if self._conmutador is None:
            # El evento viaja con la ficha en vez de apendarse aparte: el primitivo
            # los escribe en el mismo orden (estado, luego hechos) y con el mismo
            # dedupe por `id`. Separarlos era un `guardar_ficha` + un `registrar`, dos
            # escrituras donde el contrato pide una operación.
            guardar_ficha_sin_conmutador(
                self.gestor,
                self.eventos,
                campaña_id,
                actualizada,
                [self._evento(tipo, datos)],
            )
            return
        self._mutar.ficha(campaña_id, actualizada, [self._evento(tipo, datos)])

    @staticmethod
    def _salida(ficha: Ficha) -> dict[str, Any]:
        return {
            "personaje_id": ficha.id,
            "condiciones": list(ficha.condiciones),
        }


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
        campaña_id, personaje_id, err = self._validar_ids(
            args.get("campaña_id"), args.get("personaje_id")
        )
        if err:
            return err
        normalizada, err = self._normalizar_condicion(args.get("condicion"))
        if err:
            return err
        err = self._validar_motivo(args.get("motivo"))
        if err:
            return err
        assert campaña_id is not None and personaje_id is not None and normalizada is not None

        ficha, err = self._cargar(campaña_id, personaje_id)
        if err:
            return err
        assert ficha is not None
        motivo = args.get("motivo")

        condiciones_antes = list(ficha.condiciones)
        if any(v.strip().lower() == normalizada for v in condiciones_antes):
            # Equivalente ya presente (incluida la heredada): no-op idempotente.
            return ResultadoHerramienta(
                ok=True,
                datos={**self._salida(ficha), "condicion": normalizada, "cambio": False},
            )

        condiciones_despues = [*condiciones_antes, normalizada]
        actualizada = Ficha.model_validate(
            {**ficha.model_dump(), "condiciones": condiciones_despues}
        )
        self._comitar(
            campaña_id,
            actualizada,
            "condicion_aplicada",
            {
                "personaje_id": ficha.id,
                "condicion": normalizada,
                "condiciones_antes": condiciones_antes,
                "condiciones_despues": list(actualizada.condiciones),
                "motivo": motivo,
            },
        )
        return ResultadoHerramienta(
            ok=True,
            datos={**self._salida(actualizada), "condicion": normalizada, "cambio": True},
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
        campaña_id, personaje_id, err = self._validar_ids(
            args.get("campaña_id"), args.get("personaje_id")
        )
        if err:
            return err
        normalizada, err = self._normalizar_condicion(args.get("condicion"))
        if err:
            return err
        err = self._validar_motivo(args.get("motivo"))
        if err:
            return err
        assert campaña_id is not None and personaje_id is not None and normalizada is not None

        ficha, err = self._cargar(campaña_id, personaje_id)
        if err:
            return err
        assert ficha is not None
        motivo = args.get("motivo")

        condiciones_antes = list(ficha.condiciones)
        condiciones_despues = [v for v in condiciones_antes if v.strip().lower() != normalizada]
        if len(condiciones_despues) == len(condiciones_antes):
            # Ningún equivalente presente: no-op idempotente.
            return ResultadoHerramienta(
                ok=True,
                datos={**self._salida(ficha), "condicion": normalizada, "cambio": False},
            )

        actualizada = Ficha.model_validate(
            {**ficha.model_dump(), "condiciones": condiciones_despues}
        )
        self._comitar(
            campaña_id,
            actualizada,
            "condicion_retirada",
            {
                "personaje_id": ficha.id,
                "condicion": normalizada,
                "condiciones_antes": condiciones_antes,
                "condiciones_despues": list(actualizada.condiciones),
                "motivo": motivo,
            },
        )
        return ResultadoHerramienta(
            ok=True,
            datos={**self._salida(actualizada), "condicion": normalizada, "cambio": True},
        )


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
