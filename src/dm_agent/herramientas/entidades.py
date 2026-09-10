"""Tools de entidades narrativas estructuradas (F4.6).

`entidad.guardar_*` / `entidad.listar_*` para PNJ, lugares, pistas, objetivos y
frentes abiertos. Complementan `narrativa.*` (F4.1): la bitácora dice qué pasó,
estas tools dicen quién/qué existe y en qué estado está *ahora*. No registran
eventos mecánicos ni entradas narrativas.

Las cinco tools de escritura comitan con el conmutador (`nucleo/mutaciones.py`).
Antes escribían la lista con `getattr(self.gestor, <nombre>)`, y eso tenía dos
agujeros: el nombre del método se resolvía en tiempo de ejecución (un typo era un
`AttributeError` en medio de una mutación de estado) y no dejaban rastro auditable,
así que un PNJ podía cambiar sin ningún hecho en `eventos.jsonl` que lo explicara.
Ahora el nombre es una clave de la tabla del conmutador (`GuardarEntidad`), se
valida al importar, y la escritura va con su evento y su pendiente.

Las de lectura no llevan conmutador: no escriben nada, y pasarles un conmutador que
no van a usar sería hacerles pagar un acoplamiento sin beneficio.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.entidades import (
    PNJ,
    EntidadBase,
    FrenteAbierto,
    Lugar,
    Objetivo,
    Pista,
)
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.estado.entidades import lector_de, lista_de
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.transicion import GestorTransiciones, GuardarEntidad, TransicionInterrumpida
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.memoria.entidades import GestorEntidadesNarrativas
from dm_agent.nucleo.mutaciones import MutadorEntidad

_PROPS_BASE: dict[str, Any] = {
    "campaña_id": {"type": "string"},
    "id": {"type": "string"},
    "nombre": {"type": "string"},
    "descripcion": {"type": "string"},
    "estado": {"type": "string"},
    "tags": {"type": "array", "items": {"type": "string"}},
    "importancia": {"type": "integer", "minimum": 1, "maximum": 5},
    "notas": {"type": "string"},
}
_REQUERIDOS_BASE = ["campaña_id", "id", "nombre"]

#: Quién figura como actor de los eventos de entidad: quien invoca la tool es el DM.
#: Se deja explícito porque `actor` es nullable y un `null` aquí no diría quién
#: escribió la entidad.
_ACTOR_DM = "dm"

_PROPS_PNJ = {
    **_PROPS_BASE,
    "rol": {"type": "string"},
    "actitud": {"type": "string"},
    "ubicacion_id": {"type": "string"},
    "relacion_con_personaje": {"type": "string"},
}
_PROPS_LUGAR = {
    **_PROPS_BASE,
    "tipo": {"type": "string"},
    "conectado_con": {"type": "array", "items": {"type": "string"}},
}
_PROPS_PISTA = {
    **_PROPS_BASE,
    "origen": {"type": "string"},
    "relacionada_con": {"type": "string"},
    "resuelta": {"type": "boolean"},
}
_PROPS_OBJETIVO = {
    **_PROPS_BASE,
    "prioridad": {"type": "integer"},
    "relacionado_con": {"type": "string"},
}
_PROPS_FRENTE = {
    **_PROPS_BASE,
    "amenaza": {"type": "string"},
    "reloj": {"type": "integer", "minimum": 0, "maximum": 6},
    "consecuencias": {"type": "string"},
    "relacionado_con": {"type": "string"},
}


def _errores_validacion(e: ValidationError) -> list[str]:
    return [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]


class _ToolEntidadGuardarBase:
    requiere: list[str] = []
    modifica: list[str] = ["entidades"]

    #: El tipo de evento que audita la escritura, por tipo de entidad. Explícito:
    #: `entidad_guardada` a secas no diría qué se guardó, y un tipo derivado del
    #: nombre del método (`guardar_pnj` → `guardar_pnj`) copiaría nombres de Python al
    #: log, que es un contrato persistido y no debe cambiar si se renombra un método.
    #: Las claves son por eso claves de dominio (`pnj`), no nombres de método: son la
    #: misma clave que se pasa al conmutador, y así no hay una cadena por cada vocabulario.
    _TIPOS_EVENTO: dict[GuardarEntidad, str] = {
        "pnj": "pnj_guardado",
        "lugar": "lugar_guardado",
        "pista": "pista_guardada",
        "objetivo": "objetivo_guardado",
        "frente": "frente_guardado",
    }

    def __init__(
        self,
        gestor: GestorEntidadesNarrativas,
        *,
        nombre: str,
        descripcion: str,
        props: dict[str, Any],
        modelo: type[EntidadBase],
        tipo_entidad: GuardarEntidad,
        clave: str,
        registro_eventos: RegistroEventosEstado | None = None,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        self.gestor = gestor
        self.nombre = nombre
        self.descripcion = descripcion
        self.schema: dict[str, Any] = {
            "type": "object",
            "properties": props,
            "required": list(_REQUERIDOS_BASE),
            "additionalProperties": False,
        }
        self._modelo = modelo
        self._tipo_entidad = tipo_entidad
        self._clave = clave
        self._conmutador = transiciones
        # `gestor` dos veces y no por descuido: el primer argumento del adaptador es el
        # dueno de `fichas/*.json`, y esta familia no lo tiene ni lo usa. Se pasa el
        # mismo gestor de entidades para que el tipo cuadre; si alguna vez una tool de
        # entidades escribiera una ficha, habria que inyectar el `GestorEstado` real y
        # no confiar en que el argumento sobrante no se toca.
        self._mutar = MutadorEntidad(
            gestor,  # type: ignore[arg-type]
            registro_eventos,
            entidades_gestor=gestor,
            transiciones=transiciones,
        )

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def _evento(self, entidad: EntidadBase) -> Evento:
        """El hecho de que esta entidad existe ahora.

        `datos` lleva lo identificativo (`id`, `nombre`, `importancia`), no la
        entidad entera: el log es un registro de hechos, no una copia de seguridad
        de `entidades/*.json`, y volcar la entidad aquí duplicaría en el log hasta
        las notas que no se quieren auditar.
        """
        return crear_evento(
            self._TIPOS_EVENTO[self._tipo_entidad],
            actor=_ACTOR_DM,
            objetivo=entidad.id,
            tool=self.nombre,
            datos={
                "id": entidad.id,
                "nombre": entidad.nombre,
                # Directo y no `getattr(entidad, "importancia", None)`: es un campo de
                # `EntidadBase`, comun a los cinco subtipos, asi que el `getattr` no
                # protegia de nada y si ocultaba un error de tipos.
                "importancia": entidad.importancia,
            },
        )

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id = args.get("campaña_id")
        if not campaña_id:
            return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"])
        resto = {k: v for k, v in args.items() if k != "campaña_id"}
        try:
            entidad = self._modelo.model_validate(resto)
        except ValidationError as e:
            return ResultadoHerramienta(ok=False, errores=_errores_validacion(e))
        try:
            guardada = self._mutar.entidad(
                campaña_id, self._tipo_entidad, entidad, [self._evento(entidad)]
            )
        except TransicionInterrumpida as e:
            return ResultadoHerramienta(ok=False, errores=[str(e)])
        return ResultadoHerramienta(ok=True, datos={self._clave: guardada.model_dump(mode="json")})


class _ToolEntidadListarBase:
    requiere: list[str] = []
    modifica: list[str] = []

    def __init__(
        self,
        gestor: GestorEntidadesNarrativas,
        *,
        nombre: str,
        descripcion: str,
        metodo_listar: str,
        clave: str,
    ) -> None:
        self.gestor = gestor
        self.nombre = nombre
        self.descripcion = descripcion
        self.schema: dict[str, Any] = {
            "type": "object",
            "properties": {"campaña_id": {"type": "string"}},
            "required": ["campaña_id"],
            "additionalProperties": False,
        }
        self._metodo_listar = metodo_listar
        self._clave = clave

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id = args.get("campaña_id")
        if not campaña_id:
            return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"])
        # La lectura pasa por la tabla de `estado/entidades.py`, no por un `getattr`
        # con el nombre del metodo: el `getattr` aceptaba cualquier string y elegia
        # metodo en funcion de un texto que nadie validaba. `lector_de` exige que el
        # nombre este declarado y `lista_de` indexa la tabla con esa clave.
        entidades = lista_de(self.gestor, campaña_id, lector_de(self._metodo_listar))
        return ResultadoHerramienta(
            ok=True, datos={self._clave: [e.model_dump(mode="json") for e in entidades]}
        )


# Cada entrada describe una familia de tools (guardar + listar). `modelo` se tipa
# `EntidadBase` en el constructor de la tool, y aqui se deja `Any` a proposito: los
# cinco modelos comparten `id`/`nombre`/`importancia` por herencia, y declarar la
# clave comun obligaria a mantener una unificacion de tipos que mypy no puede hacer
# con un `dict` heterogeneo.
_TIPOS: list[dict[str, Any]] = [
    {
        "etiqueta": "PNJ",
        "modelo": PNJ,
        "props": _PROPS_PNJ,
        "nombre_guardar": "entidad.guardar_pnj",
        "nombre_listar": "entidad.listar_pnj",
        "tipo_entidad": "pnj",
        "metodo_listar": "listar_pnj",
        "clave": "pnj",
    },
    {
        "etiqueta": "lugar",
        "modelo": Lugar,
        "props": _PROPS_LUGAR,
        "nombre_guardar": "entidad.guardar_lugar",
        "nombre_listar": "entidad.listar_lugares",
        "tipo_entidad": "lugar",
        "metodo_listar": "listar_lugares",
        "clave": "lugar",
        "clave_listar": "lugares",
    },
    {
        "etiqueta": "pista",
        "modelo": Pista,
        "props": _PROPS_PISTA,
        "nombre_guardar": "entidad.guardar_pista",
        "nombre_listar": "entidad.listar_pistas",
        "tipo_entidad": "pista",
        "metodo_listar": "listar_pistas",
        "clave": "pista",
        "clave_listar": "pistas",
    },
    {
        "etiqueta": "objetivo",
        "modelo": Objetivo,
        "props": _PROPS_OBJETIVO,
        "nombre_guardar": "entidad.guardar_objetivo",
        "nombre_listar": "entidad.listar_objetivos",
        "tipo_entidad": "objetivo",
        "metodo_listar": "listar_objetivos",
        "clave": "objetivo",
        "clave_listar": "objetivos",
    },
    {
        "etiqueta": "frente abierto",
        "modelo": FrenteAbierto,
        "props": _PROPS_FRENTE,
        "nombre_guardar": "entidad.guardar_frente",
        "nombre_listar": "entidad.listar_frentes",
        "tipo_entidad": "frente",
        "metodo_listar": "listar_frentes",
        "clave": "frente",
        "clave_listar": "frentes",
    },
]


def crear_tools_entidades(
    gestor: GestorEntidadesNarrativas,
    registro_eventos: RegistroEventosEstado,
    transiciones: GestorTransiciones | None = None,
) -> list[Any]:
    """Crea las 10 tools de entidades (guardar/listar × 5 tipos) enlazadas al gestor.

    `registro_eventos` es obligatorio y `transiciones` opcional, la misma asimetria de
    `hp_xp`, `condiciones` e `inventario`. Las cinco tools de `listar` no consumen
    ninguno de los dos —se crean sin—, así que la familia mixta no obliga a nadie a
    inventarse un registro.

    Por que exigir el registro a una familia que escribe la lista a traves del gestor
    de entidades: por I-2, no por el cableado. El escritor interno de
    `GestorEntidadesNarrativas` puede escribir `pnj.json` sin ver el log, pero eso solo
    prueba que la mutacion es posible sin auditoria, no que este permitida. Sin
    registro la tool falla con un error de tool; antes devolvia `ok=True` con el log
    vacio, que es justo el agujero que R0-03 existe para cerrar.
    """
    tools: list[Any] = []
    for t in _TIPOS:
        tools.append(
            _ToolEntidadGuardarBase(
                gestor,
                nombre=t["nombre_guardar"],
                descripcion=(
                    f"Guarda (crea o reemplaza por id) un/a {t['etiqueta']} de la campaña. "
                    "No registra eventos mecánicos ni entradas narrativas."
                ),
                props=t["props"],
                modelo=t["modelo"],
                tipo_entidad=t["tipo_entidad"],
                clave=t["clave"],
                registro_eventos=registro_eventos,
                transiciones=transiciones,
            )
        )
        tools.append(
            _ToolEntidadListarBase(
                gestor,
                nombre=t["nombre_listar"],
                descripcion=(
                    f"Lista los/las {t['etiqueta']} conocidos de la campaña, "
                    "ordenados por importancia descendente y luego nombre. No modifica nada."
                ),
                metodo_listar=t["metodo_listar"],
                clave=t.get("clave_listar", t["clave"]),
            )
        )
    return tools
