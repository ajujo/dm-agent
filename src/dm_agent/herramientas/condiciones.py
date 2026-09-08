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

from dm_agent.esquemas.evento import crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import ErrorEstado, ErrorEstadoNoEncontrado, GestorEstado
from dm_agent.herramientas.base import ResultadoHerramienta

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

    def __init__(self, gestor: GestorEstado, registro_eventos: RegistroEventosEstado) -> None:
        self.gestor = gestor
        self.eventos = registro_eventos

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

    def _registrar(self, campaña_id: str, tipo: str, tool: str, datos: dict[str, Any]) -> None:
        self.eventos.registrar(
            campaña_id,
            crear_evento(
                tipo,
                actor=_ACTOR_DM,
                objetivo=datos.get("personaje_id"),
                tool=tool,
                motivo=datos.get("motivo"),
                datos=datos,
            ),
        )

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
        self.gestor.guardar_ficha(campaña_id, actualizada)
        self._registrar(
            campaña_id,
            "condicion_aplicada",
            self.nombre,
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
        self.gestor.guardar_ficha(campaña_id, actualizada)
        self._registrar(
            campaña_id,
            "condicion_retirada",
            self.nombre,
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
    gestor: GestorEstado, registro_eventos: RegistroEventosEstado
) -> list[Any]:
    """Crea las tres tools de condiciones enlazadas a `GestorEstado` y al registro de eventos."""
    return [
        _ToolCondicionesAplicar(gestor, registro_eventos),
        _ToolCondicionesRetirar(gestor, registro_eventos),
        _ToolCondicionesListar(gestor, registro_eventos),
    ]
