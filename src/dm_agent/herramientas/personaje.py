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

La creación efectiva (`personaje.crear`) es W6: valida, colisiona contra el estado durable,
persiste por la cadena de mutación aprobada (`MutadorFicha` → `GestorTransiciones`) y emite
`personaje_creado`. La selección activa (`personaje.seleccionar`) es W7: `crear` **no**
selecciona. El registro de planificadores read-only vive en
`herramientas/planificadores_lectura.py`; el planner puro de creación se registra en
`herramientas/planificadores.py`.

Límites R3/R4. No hay competencias (R4-01), hechizos (R4/H3), motor de equipo/armadura ni
progresión. El catálogo H2 (4+4+4) es la única fuente de identidad y de datos de creación.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.catalogo import Catalogo
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.personaje import EleccionesPersonaje
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import (
    ErrorEstado,
    ErrorEstadoNoEncontrado,
    GestorEstado,
)
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    PlanificadorTool,
    PlanInvocacion,
    plan_desde_calculo,
)
from dm_agent.estado.transicion import GestorTransiciones
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.planificadores_dominio import plan_dominio, transicion_ficha
from dm_agent.nucleo.mutaciones import MutadorFicha
from dm_agent.personaje.catalogo import ErrorCatalogo, cargar_catalogo
from dm_agent.personaje.creacion import (
    ErrorCreacion,
    construir_borrador,
    construir_ficha,
    resolver_personaje_id,
    validar_elecciones,
)
from dm_agent.personaje.identidad import NombreNoDerivable, PersonajeIdInvalido

__all__ = ["crear_herramientas_personaje_lectura", "crear_tools_personaje"]

#: Actor que figura en los eventos de personaje: quien invoca la tool es el DM.
_ACTOR_DM = "dm"

#: Marca del error de colisión durable de `personaje_id` (F-7).
ERROR_PERSONAJE_ID_OCUPADO = "personaje_id_ocupado"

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

_SCHEMA_SELECCIONAR: dict[str, Any] = {
    "type": "object",
    "properties": {
        "campaña_id": {"type": "string"},
        "personaje_id": {
            "type": "string",
            "description": "ID de una ficha existente de la campaña.",
        },
    },
    "required": ["campaña_id", "personaje_id"],
    "additionalProperties": False,
}

_SCHEMA_CREAR: dict[str, Any] = {
    "type": "object",
    "properties": {
        "campaña_id": {
            "type": "string",
            "description": "Campaña autorizada; debe coincidir con la de las elecciones.",
        },
        "elecciones": {
            "type": "object",
            "description": (
                "Selecciones completas de creación (mismos campos que `personaje.proponer`): "
                "campaña_id, nombre, clase_id/especie_id/trasfondo_id, y opcionalmente "
                "personaje_id, nivel, atributos, equipo_inicial e historia."
            ),
        },
    },
    "required": ["campaña_id", "elecciones"],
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


def _calcular_personaje_crear(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, tuple[Any, Evento] | None]:
    """Cálculo PURO de `personaje.crear`: valida, colisiona y sella la creación (PLAN).

    No escribe. Devuelve la `Ficha` candidata y su evento `personaje_creado` cuando todo
    es válido; `(resultado, None)` si no hay mutación. La colisión es durable (contra
    `fichas/` de la campaña) y aplica a **nuevas** peticiones: el reintento de una
    publicación interrumpida lo resuelve la recuperación R0-03, no este cálculo.
    """
    campaña_id = args.get("campaña_id")
    if not campaña_id:
        return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"]), None
    elecciones, error = _parsear_elecciones(args)
    if error is not None:
        return error, None
    assert elecciones is not None
    if elecciones.campaña_id != campaña_id:
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[
                    f"campaña_id del despacho {campaña_id!r} != campaña_id de las "
                    f"elecciones {elecciones.campaña_id!r}"
                ],
            ),
            None,
        )
    catalogo, error = _cargar_catalogo()
    if error is not None:
        return error, None
    assert catalogo is not None
    if not gestor.existe_campaña(campaña_id):
        return ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"]), None
    try:
        ficha = construir_ficha(elecciones, catalogo)
    except ErrorCreacion as e:
        return ResultadoHerramienta(ok=False, errores=list(e.errores)), None
    except (NombreNoDerivable, PersonajeIdInvalido) as e:
        return ResultadoHerramienta(ok=False, errores=[str(e)]), None
    if ficha.id in gestor.listar_fichas(campaña_id):
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[
                    f"{ERROR_PERSONAJE_ID_OCUPADO}: {ficha.id!r} ya existe en la campaña "
                    f"{campaña_id!r}"
                ],
            ),
            None,
        )
    evento = crear_evento(
        "personaje_creado",
        actor=_ACTOR_DM,
        objetivo=ficha.id,
        tool=nombre,
        datos={
            "personaje_id": ficha.id,
            "nombre": ficha.nombre,
            "clase_id": ficha.clase_id,
            "especie_id": ficha.especie_id,
            "trasfondo_id": ficha.trasfondo_id,
            "nivel": ficha.nivel,
        },
    )
    return (
        ResultadoHerramienta(
            ok=True,
            datos={"personaje_id": ficha.id, "ficha": ficha.model_dump(mode="json")},
        ),
        (ficha, evento),
    )


class _ToolPersonajeCrear(_ToolPersonajeBase):
    nombre = "personaje.crear"
    descripcion = (
        "Crea y persiste un personaje canónico en la campaña desde unas elecciones de "
        "creación. Rechaza un `personaje_id` ya ocupado: no sobrescribe ni renombra."
    )
    modifica = ["ficha"]
    schema = _SCHEMA_CREAR

    def __init__(
        self,
        gestor: GestorEstado,
        registro_eventos: RegistroEventosEstado,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        self.gestor = gestor
        self._mutar = MutadorFicha(gestor, registro_eventos, transiciones=transiciones)

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, mutacion = _calcular_personaje_crear(self.gestor, args, nombre=self.nombre)
        if mutacion is not None:
            ficha, evento = mutacion
            self._mutar.ficha(args["campaña_id"], ficha, [evento], tool=self.nombre)
        return resultado


def planificar_personaje_crear(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `personaje.crear` (no ejecuta APPLY ni escribe)."""
    resultado, mutacion = _calcular_personaje_crear(
        gestor, inv.args_canonicos, nombre="personaje.crear"
    )
    if mutacion is None:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
        )
    ficha, evento = mutacion
    dominio = transicion_ficha(
        inv.args_canonicos["campaña_id"], ficha, (evento,), nombre="personaje.crear"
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


def crear_planificador_personaje_crear(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_personaje_crear(gestor, ctx, inv)


def _calcular_personaje_seleccionar(
    gestor: GestorEstado, args: dict[str, Any]
) -> ResultadoHerramienta:
    """Cálculo PURO de `personaje.seleccionar`: valida campaña y pertenencia.

    No escribe: la selección se publica por el COMMIT (R1-05). La ficha debe existir en
    `fichas/` de la **misma** campaña; una ficha de otra campaña no se resuelve nunca.
    """
    campaña_id = args.get("campaña_id")
    personaje_id = args.get("personaje_id")
    if not campaña_id:
        return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"])
    if not personaje_id:
        return ResultadoHerramienta(ok=False, errores=["falta 'personaje_id'"])
    if not gestor.existe_campaña(campaña_id):
        return ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"])
    if personaje_id not in gestor.listar_fichas(campaña_id):
        return ResultadoHerramienta(
            ok=False,
            errores=[f"personaje no existe en la campaña {campaña_id!r}: {personaje_id!r}"],
        )
    return ResultadoHerramienta(
        ok=True, datos={"campaña_id": campaña_id, "personaje_id": personaje_id}
    )


class _ToolPersonajeSeleccionar(_ToolPersonajeBase):
    nombre = "personaje.seleccionar"
    descripcion = (
        "Selecciona el personaje activo de la campaña. La selección se confirma en el "
        "COMMIT; no escribe `M` directamente."
    )
    modifica = ["estado_partida.json"]
    schema = _SCHEMA_SELECCIONAR

    def __init__(self, gestor: GestorEstado) -> None:
        self.gestor = gestor

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        return _calcular_personaje_seleccionar(self.gestor, args)


def planificar_personaje_seleccionar(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `personaje.seleccionar`.

    Sella la intención (la selección la consume el COMMIT); no inscribe efectos de
    dominio ni escribe `M`.
    """
    resultado = _calcular_personaje_seleccionar(gestor, inv.args_canonicos)
    return plan_desde_calculo(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=resultado.ok,
        datos=resultado.datos,
        errores=resultado.errores,
        entrada=None,
        invocation_id=inv.invocation_id,
    )


def crear_planificador_personaje_seleccionar(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_personaje_seleccionar(gestor, ctx, inv)


def crear_herramientas_personaje_lectura(gestor: GestorEstado) -> list[Any]:
    """Crea las cuatro tools read-only de personaje (W5).

    Es una factory **sin** `registro_eventos` ni `transiciones`: no muta estado y no debe
    confundirse con la familia mutante `crear_tools_personaje` de W6. W6 reutiliza estas
    cuatro tools y añade la creación efectiva.
    """
    return [
        _ToolPersonajeCatalogo(),
        _ToolPersonajeProponer(),
        _ToolPersonajeValidar(),
        _ToolPersonajeObtenerActivo(gestor),
    ]


def crear_tools_personaje(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    transiciones: GestorTransiciones | None = None,
) -> list[Any]:
    """Crea la familia `personaje.*`: las cuatro read-only de W5 más `personaje.crear`.

    `personaje.crear` es la única tool mutante: persiste por `MutadorFicha` (cadena
    `GestorTransiciones.guardar_ficha`) y emite `personaje_creado`. `registro_eventos` es
    obligatorio (una mutación sin log es I-2): la firma cumple la convención de familias
    mutantes descubierta por `tests/test_auditoria_rutas_mutacion.py`.
    """
    return [
        *crear_herramientas_personaje_lectura(gestor),
        _ToolPersonajeCrear(gestor, registro_eventos, transiciones),
        _ToolPersonajeSeleccionar(gestor),
    ]
