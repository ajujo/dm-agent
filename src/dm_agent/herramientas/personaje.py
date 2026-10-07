"""Tools read-only del generador de personajes (R3 W5).

Cuatro tools PUBLIC **sin efecto de dominio**:

- `personaje.catalogo`: expone la superficie del catálogo H2 (fuente a nivel de catálogo).
- `personaje.proponer`: devuelve un `BorradorPersonaje` rellenado desde el catálogo,
  delegando en el servicio puro de W4 (`construir_borrador`).
- `personaje.validar`: valida unas `EleccionesPersonaje` contra el catálogo y el contrato
  canónico de W3/W4 (sin persistir nada).
- `personaje.obtener_activo`: lee, dentro de la campaña indicada, el personaje activo
  **confirmado** en `M.personaje_activo_id`. Sin selección confirmada devuelve
  `{"activo": None}`: no calcula ninguna selección efectiva (la precedencia
  combate/predecesor/única ficha es W7).

La mutación (`personaje.seleccionar`) es W7 y la creación efectiva (`personaje.crear`) es
W6: aquí no se escribe estado, no se emiten eventos y no se crean ficheros. El registro de
planificadores read-only vive en `herramientas/planificadores_lectura.py`.

Límites R3/R4. No hay competencias (R4-01), hechizos (R4/H3), motor de equipo/armadura ni
progresión. El catálogo H2 (4+4+4) es la única fuente de identidad y de datos de creación.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.catalogo import Catalogo
from dm_agent.esquemas.personaje import EleccionesPersonaje
from dm_agent.estado.gestor import (
    ErrorEstado,
    ErrorEstadoNoEncontrado,
    GestorEstado,
)
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.personaje.catalogo import ErrorCatalogo, cargar_catalogo
from dm_agent.personaje.creacion import (
    construir_borrador,
    resolver_personaje_id,
    validar_elecciones,
)
from dm_agent.personaje.identidad import NombreNoDerivable, PersonajeIdInvalido

__all__ = ["crear_herramientas_personaje_lectura"]

#: Las cuatro tools read-only de W5, en el orden que fija el PLAN.
NOMBRES_TOOLS_PERSONAJE_LECTURA: tuple[str, ...] = (
    "personaje.catalogo",
    "personaje.proponer",
    "personaje.validar",
    "personaje.obtener_activo",
)

_SCHEMA_SIN_ARGS: dict[str, Any] = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}

_SCHEMA_ELECCIONES: dict[str, Any] = {
    "type": "object",
    "properties": {
        "elecciones": {
            "type": "object",
            "description": (
                "Selecciones de creación: campaña_id, nombre, clase_id/especie_id/"
                "trasfondo_id (pueden faltar en un borrador) y, opcionalmente, "
                "personaje_id, nivel, atributos, equipo_inicial e historia."
            ),
        }
    },
    "required": ["elecciones"],
    "additionalProperties": False,
}

_SCHEMA_CAMPAÑA: dict[str, Any] = {
    "type": "object",
    "properties": {"campaña_id": {"type": "string"}},
    "required": ["campaña_id"],
    "additionalProperties": False,
}


class _ToolPersonajeBase:
    """Base de las tools read-only de personaje: sin requisitos ni modificaciones."""

    requiere: list[str] = []
    modifica: list[str] = []

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""


def _error_validacion(e: ValidationError) -> ResultadoHerramienta:
    errores = [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]
    return ResultadoHerramienta(ok=False, errores=errores or [str(e)])


def _cargar_catalogo() -> tuple[Catalogo | None, ResultadoHerramienta | None]:
    """Carga el catálogo por ruta por defecto, traduciendo el fallo a resultado."""
    try:
        return cargar_catalogo(), None
    except ErrorCatalogo as e:
        return None, ResultadoHerramienta(ok=False, errores=[f"catálogo no disponible: {e}"])


def _parsear_elecciones(
    args: dict[str, Any],
) -> tuple[EleccionesPersonaje | None, ResultadoHerramienta | None]:
    crudo = args.get("elecciones")
    if not isinstance(crudo, dict):
        return None, ResultadoHerramienta(ok=False, errores=["'elecciones' debe ser un objeto"])
    try:
        return EleccionesPersonaje.model_validate(crudo), None
    except ValidationError as e:
        return None, _error_validacion(e)


class _ToolPersonajeCatalogo(_ToolPersonajeBase):
    nombre = "personaje.catalogo"
    descripcion = (
        "Devuelve el catálogo SRD-lite H2 (4 clases, 4 especies, 4 trasfondos) con su "
        "fuente a nivel de catálogo. No escribe nada."
    )
    schema = _SCHEMA_SIN_ARGS

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        catalogo, error = _cargar_catalogo()
        if error is not None:
            return error
        assert catalogo is not None
        return ResultadoHerramienta(ok=True, datos={"catalogo": catalogo.model_dump(mode="json")})


class _ToolPersonajeProponer(_ToolPersonajeBase):
    nombre = "personaje.proponer"
    descripcion = (
        "Propone un borrador de personaje rellenando atributos y equipo desde el catálogo. "
        "Es determinista y no persiste ni escribe ningún borrador."
    )
    schema = _SCHEMA_ELECCIONES

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        elecciones, error = _parsear_elecciones(args)
        if error is not None:
            return error
        assert elecciones is not None
        catalogo, error = _cargar_catalogo()
        if error is not None:
            return error
        assert catalogo is not None
        borrador = construir_borrador(elecciones, catalogo)
        if not borrador.valido:
            return ResultadoHerramienta(ok=False, errores=list(borrador.faltantes))
        return ResultadoHerramienta(ok=True, datos={"borrador": borrador.model_dump(mode="json")})


class _ToolPersonajeValidar(_ToolPersonajeBase):
    nombre = "personaje.validar"
    descripcion = (
        "Valida unas elecciones de personaje contra el catálogo y las reglas de creación. "
        "No persiste ni normaliza nada."
    )
    schema = _SCHEMA_ELECCIONES

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        elecciones, error = _parsear_elecciones(args)
        if error is not None:
            return error
        assert elecciones is not None
        catalogo, error = _cargar_catalogo()
        if error is not None:
            return error
        assert catalogo is not None
        errores = list(validar_elecciones(elecciones, catalogo))
        if not errores:
            try:
                resolver_personaje_id(elecciones)
            except (NombreNoDerivable, PersonajeIdInvalido) as e:
                errores.append(str(e))
        if errores:
            return ResultadoHerramienta(ok=False, errores=errores)
        return ResultadoHerramienta(ok=True)


class _ToolPersonajeObtenerActivo(_ToolPersonajeBase):
    nombre = "personaje.obtener_activo"
    descripcion = (
        "Lee el personaje activo confirmado de una campaña (`M.personaje_activo_id`). "
        "Sin selección confirmada devuelve activo=None; no selecciona ni escribe."
    )
    schema = _SCHEMA_CAMPAÑA

    def __init__(self, gestor: GestorEstado) -> None:
        self.gestor = gestor

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id = args.get("campaña_id")
        if not campaña_id:
            return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"])
        if not self.gestor.existe_campaña(campaña_id):
            return ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"])

        try:
            estado = self.gestor.cargar_estado_partida(campaña_id)
        except ErrorEstadoNoEncontrado:
            activo_id: str | None = None
        except ErrorEstado as e:
            return ResultadoHerramienta(ok=False, errores=[f"estado inválido: {e}"])
        else:
            activo_id = estado.personaje_activo_id

        fichas = self.gestor.listar_fichas(campaña_id)

        if activo_id is not None:
            if activo_id not in fichas:
                return ResultadoHerramienta(
                    ok=False,
                    errores=[
                        f"personaje activo inconsistente: {activo_id!r} no pertenece a la "
                        f"campaña {campaña_id!r}"
                    ],
                )
            return self._ficha_activa(campaña_id, activo_id, fuente="seleccion_confirmada")

        return ResultadoHerramienta(ok=True, datos={"activo": None, "fuente": None})

    def _ficha_activa(
        self, campaña_id: str, personaje_id: str, *, fuente: str
    ) -> ResultadoHerramienta:
        try:
            ficha = self.gestor.cargar_ficha(campaña_id, personaje_id)
        except ErrorEstadoNoEncontrado:
            return ResultadoHerramienta(ok=False, errores=[f"ficha no existe: {personaje_id!r}"])
        except ErrorEstado as e:
            return ResultadoHerramienta(ok=False, errores=[f"ficha inválida: {e}"])
        return ResultadoHerramienta(
            ok=True, datos={"activo": ficha.model_dump(mode="json"), "fuente": fuente}
        )


def crear_herramientas_personaje_lectura(gestor: GestorEstado) -> list[Any]:
    """Crea las cuatro tools read-only de personaje (W5).

    Es una factory **sin** `registro_eventos` ni `transiciones`: no muta estado y no debe
    confundirse con la familia mutante `crear_tools_personaje` de W6. W6 reutilizará estas
    cuatro tools y añadirá la creación efectiva.
    """
    return [
        _ToolPersonajeCatalogo(),
        _ToolPersonajeProponer(),
        _ToolPersonajeValidar(),
        _ToolPersonajeObtenerActivo(gestor),
    ]
