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

import json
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
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.entidades import (
    FICHEROS_ENTIDAD,
    entidades_crudas_en,
    escritor_de,
    lector_de,
    lista_de,
    pnj_desde_crudo,
    proyeccion_de_lista,
    ruta_de_entidad,
    texto_lista_de,
)
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanificadorTool, PlanInvocacion
from dm_agent.estado.transicion import GestorTransiciones, GuardarEntidad, TransicionInterrumpida
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.planificadores_dominio import plan_dominio, transicion_entidad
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


def _after_state_entidad(
    gestor: GestorEntidadesNarrativas,
    campaña_id: str,
    tipo_entidad: str,
    entidad: EntidadBase,
) -> str:
    """Texto canónico del **agregado** `entidades/<fichero>` tras reemplazar por `id`.

    Reproduce en lectura pura la proyección de `GestorTransiciones._proyectar_entidad`
    reutilizando los mismos helpers del dueño del fichero (`entidades_crudas_en`,
    `pnj_desde_crudo`, `proyeccion_de_lista`, `texto_lista_de`): no reimplementa el
    reemplazo/orden/serialización, de modo que el oráculo de integridad coincide byte a
    byte con lo que el conmutador escribirá. Es una **lectura** (NK4.7-quater).
    """
    ruta = ruta_de_entidad(gestor, campaña_id, tipo_entidad)
    proyeccion = [pnj_desde_crudo(item) for item in entidades_crudas_en(ruta)]
    entidad_nueva = pnj_desde_crudo(json.loads(entidad.model_dump_json()))
    return texto_lista_de(proyeccion_de_lista(proyeccion, entidad_nueva))


def _calcular_guardar_entidad(
    gestor: GestorEntidadesNarrativas,
    args: dict[str, Any],
    *,
    nombre: str,
    modelo: type[EntidadBase],
    tipo_entidad: str,
    clave: str,
    tipo_evento: str,
    con_after_state: bool = False,
) -> tuple[ResultadoHerramienta, EntidadBase | None, list[Evento], str | None]:
    """Cálculo PURO de `entidad.guardar_*`: valida la entidad y sella su evento (PLAN).

    Devuelve `(resultado, entidad, eventos, after_state_canonico)`. El after-state es el
    **agregado** completo que quedará en disco; sólo se calcula cuando `con_after_state`
    (el planner lo necesita como oráculo; el APPLY lo recalcula el propio conmutador).
    """
    campaña_id = args.get("campaña_id")
    if not campaña_id:
        return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"]), None, [], None
    resto = {k: v for k, v in args.items() if k != "campaña_id"}
    try:
        entidad = modelo.model_validate(resto)
    except ValidationError as e:
        return ResultadoHerramienta(ok=False, errores=_errores_validacion(e)), None, [], None
    eventos = [
        crear_evento(
            tipo_evento,
            actor=_ACTOR_DM,
            objetivo=entidad.id,
            tool=nombre,
            datos={
                "id": entidad.id,
                "nombre": entidad.nombre,
                "importancia": entidad.importancia,
            },
        )
    ]
    after_state = (
        _after_state_entidad(gestor, campaña_id, tipo_entidad, entidad) if con_after_state else None
    )
    resultado = ResultadoHerramienta(ok=True, datos={clave: entidad.model_dump(mode="json")})
    return resultado, entidad, eventos, after_state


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

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, entidad, eventos, _ = _calcular_guardar_entidad(
            self.gestor,
            args,
            nombre=self.nombre,
            modelo=self._modelo,
            tipo_entidad=self._tipo_entidad,
            clave=self._clave,
            tipo_evento=self._TIPOS_EVENTO[self._tipo_entidad],
        )
        if entidad is None:
            return resultado
        try:
            self._mutar.entidad(
                campaña_id=args["campaña_id"],
                tipo_entidad=self._tipo_entidad,
                entidad=entidad,
                eventos=eventos,
            )
        except TransicionInterrumpida as e:
            return ResultadoHerramienta(ok=False, errores=[str(e)])
        return resultado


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


#: Config por tipo de entidad, indexada por clave de dominio (`pnj`, …).
_POR_TIPO: dict[str, dict[str, Any]] = {t["tipo_entidad"]: t for t in _TIPOS}


def planificar_guardar_entidad(
    tipo_entidad: str,
    gestor: GestorEntidadesNarrativas,
    ctx: ContextoPlanificacion,
    inv: Invocacion,
) -> PlanInvocacion:
    """Planificador PURO de `entidad.guardar_*` (W9; sólo lee el agregado actual)."""
    t = _POR_TIPO[tipo_entidad]
    escritor = escritor_de(tipo_entidad)
    resultado, entidad, eventos, after_state = _calcular_guardar_entidad(
        gestor,
        inv.args_canonicos,
        nombre=t["nombre_guardar"],
        modelo=t["modelo"],
        tipo_entidad=tipo_entidad,
        clave=t["clave"],
        tipo_evento=_ToolEntidadGuardarBase._TIPOS_EVENTO[escritor],
        con_after_state=True,
    )
    if entidad is None:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
        )
    dominio = transicion_entidad(
        inv.args_canonicos["campaña_id"],
        entidad,
        tuple(eventos),
        nombre=t["nombre_guardar"],
        tipo_entidad=tipo_entidad,
        fichero=FICHEROS_ENTIDAD[escritor],
        after_state_canonico=after_state or "",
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


def planificar_entidad_guardar_pnj(
    gestor: GestorEntidadesNarrativas, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    return planificar_guardar_entidad("pnj", gestor, ctx, inv)


def planificar_entidad_guardar_lugar(
    gestor: GestorEntidadesNarrativas, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    return planificar_guardar_entidad("lugar", gestor, ctx, inv)


def planificar_entidad_guardar_pista(
    gestor: GestorEntidadesNarrativas, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    return planificar_guardar_entidad("pista", gestor, ctx, inv)


def planificar_entidad_guardar_objetivo(
    gestor: GestorEntidadesNarrativas, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    return planificar_guardar_entidad("objetivo", gestor, ctx, inv)


def planificar_entidad_guardar_frente(
    gestor: GestorEntidadesNarrativas, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    return planificar_guardar_entidad("frente", gestor, ctx, inv)


def crear_planificador_entidad_guardar_pnj(gestor: GestorEntidadesNarrativas) -> PlanificadorTool:
    return lambda ctx, inv: planificar_entidad_guardar_pnj(gestor, ctx, inv)


def crear_planificador_entidad_guardar_lugar(
    gestor: GestorEntidadesNarrativas,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_entidad_guardar_lugar(gestor, ctx, inv)


def crear_planificador_entidad_guardar_pista(
    gestor: GestorEntidadesNarrativas,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_entidad_guardar_pista(gestor, ctx, inv)


def crear_planificador_entidad_guardar_objetivo(
    gestor: GestorEntidadesNarrativas,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_entidad_guardar_objetivo(gestor, ctx, inv)


def crear_planificador_entidad_guardar_frente(
    gestor: GestorEntidadesNarrativas,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_entidad_guardar_frente(gestor, ctx, inv)


def crear_planificadores_entidades(
    gestor: GestorEntidadesNarrativas,
) -> dict[str, PlanificadorTool]:
    """Planificadores puros de las cinco tools de escritura de entidades (W9).

    Devuelve un dict `tool_name interna -> PlanificadorTool` para que el registro
    combinado los cablee sin una lista paralela de nombres.
    """
    return {
        "entidad.guardar_pnj": crear_planificador_entidad_guardar_pnj(gestor),
        "entidad.guardar_lugar": crear_planificador_entidad_guardar_lugar(gestor),
        "entidad.guardar_pista": crear_planificador_entidad_guardar_pista(gestor),
        "entidad.guardar_objetivo": crear_planificador_entidad_guardar_objetivo(gestor),
        "entidad.guardar_frente": crear_planificador_entidad_guardar_frente(gestor),
    }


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
