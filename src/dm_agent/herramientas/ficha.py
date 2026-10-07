"""Tools deterministas de ficha (F3.3).

`ficha.leer`, `ficha.guardar`, `ficha.validar`, `ficha.actualizar`, `ficha.listar`.

El LLM nunca modifica la ficha directamente: toda lectura/escritura pasa por
estas tools, que validan con el esquema `Ficha` (pydantic) y persisten mediante
`GestorEstado`. Coherente con D17 (D&D 5.5 narrativo en solitario): esto es
persistencia de ficha, NO motor de HP/XP, combate ni reglas.

Las tools reciben un `GestorEstado` inyectado en construcción (igual que la tool
de dados se crea por factory). `ctx` del contrato de herramientas no se usa aquí.

Dos de las cinco tools escriben, y lo hacen con el conmutador (`nucleo/mutaciones.py`)
en vez de con `GestorEstado.guardar_ficha` a secas: `ficha.guardar` crea o sobrescribe
una ficha y `ficha.actualizar` le cambia campos, y los dos son mutaciones de estado
crítico. Antes escribían el fichero y no dejaban rastro auditable: `eventos.jsonl`
podía no contener ningún hecho que explicara por qué la ficha cambió, y ante una
escritura interrumpida no había nada que recuperar. Ahora cada una comita su cambio
junto con un evento (`ficha_guardada` / `ficha_actualizada`), así que el pendiente,
la huella y la reparación de R0-03 cubren también esta superficie.

Los `id` de evento se construyen **antes** de escribir, dentro de `ejecutar`: si se
generaran dentro del conmutador, cada reintento tras un fallo produciría un `id`
nuevo, el dedupe por `id` no lo reconocería y el mismo hecho se duplicaría en el log.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.evento import crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import (
    ErrorEstado,
    ErrorEstadoNoEncontrado,
    GestorEstado,
)
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanificadorTool, PlanInvocacion
from dm_agent.estado.transicion import GestorTransiciones
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.planificadores_dominio import plan_dominio, transicion_ficha
from dm_agent.nucleo.mutaciones import MutadorFicha
from dm_agent.personaje.catalogo import ErrorCatalogo, cargar_catalogo
from dm_agent.personaje.identidad import (
    PARES_IDENTIDAD,
    nombre_canonico,
    validar_identidad_canonica,
)

# Campos de primer nivel que `ficha.actualizar` puede tocar: todos menos los
# inmutables. `atributos` se permite reemplazar entero (no parcial) en F3.3.
_CAMPOS_INMUTABLES = {"id", "version_schema"}
_CAMPOS_ACTUALIZABLES = set(Ficha.model_fields) - _CAMPOS_INMUTABLES

_SCHEMA_OBJETO_FICHA = {
    "type": "object",
    "description": "Ficha completa en formato JSON conforme al esquema Ficha.",
}


def _ruta_relativa(gestor: GestorEstado, ruta) -> str:
    try:
        return ruta.relative_to(gestor.raiz).as_posix()
    except ValueError:
        return ruta.name


def _error_validacion(e: ValidationError) -> ResultadoHerramienta:
    # Mensaje compacto, sin traceback.
    errores = [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]
    return ResultadoHerramienta(ok=False, errores=errores or [str(e)])


def _tiene_ids(ficha: Ficha) -> bool:
    """¿Declara la ficha al menos un ID canónico? Sin IDs es legacy (R3-A2)."""
    return any(getattr(ficha, id_field) is not None for id_field, _ in PARES_IDENTIDAD)


def _validar_identidad_ficha(ficha: Ficha) -> list[str]:
    """Valida la identidad canónica contra el catálogo por defecto (vacío si legacy).

    Una ficha legacy sin IDs no carga el catálogo: no hay identidad que validar y no
    depende de que el catálogo esté disponible. Con IDs presentes, un catálogo
    indisponible es un error tipado, no un fallo silencioso.
    """
    if not _tiene_ids(ficha):
        return []
    try:
        catalogo = cargar_catalogo()
    except ErrorCatalogo as e:
        return [f"catálogo no disponible: {e}"]
    return validar_identidad_canonica(ficha, catalogo)


def _derivar_display(datos: dict[str, Any], cambios: dict[str, Any]) -> tuple[list[str], set[str]]:
    """Deriva el display del catálogo al cambiar un `*_id` sin cambiar su display.

    Solo actúa cuando el llamador cambia el `*_id` y **no** el display: si el display
    viaja en `cambios`, no se pisa y es el validador compartido quien decide (un par
    contradictorio falla). Devuelve `(errores, campos_derivados)`.
    """
    pares = [
        (id_field, display_field)
        for id_field, display_field in PARES_IDENTIDAD
        if id_field in cambios and display_field not in cambios and cambios[id_field] is not None
    ]
    if not pares:
        return [], set()
    try:
        catalogo = cargar_catalogo()
    except ErrorCatalogo as e:
        return [f"catálogo no disponible: {e}"], set()
    errores: list[str] = []
    derivados: set[str] = set()
    for id_field, display_field in pares:
        id_valor = cambios[id_field]
        nombre = nombre_canonico(catalogo, id_field, id_valor)
        if nombre is None:
            errores.append(f"{id_field} desconocido: {id_valor!r} no está en el catálogo")
        else:
            datos[display_field] = nombre
            derivados.add(display_field)
    return errores, derivados


#: Actor que figura en los eventos de ficha: quien invoca la tool es el DM (o el
#: jugador por su boca), no un subsistema. Se deja explícito porque `actor` es
#: nullable y un `null` aquí no diría quién escribió la ficha.
_ACTOR_DM = "dm"


class _ToolFichaBase:
    requiere: list[str] = []
    modifica: list[str] = []

    def __init__(
        self,
        gestor: GestorEstado,
        registro_eventos: RegistroEventosEstado,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        self.gestor = gestor
        # Las tools de ficha no registraban eventos nunca, así que el adaptador
        # recibe el registro a través del conmutador: sin conmutador cableado
        # (`transiciones=None`) `MutadorFicha` construye el suyo, y ese conmutador
        # es quien conoce el `RegistroEventosEstado`.
        self._mutar = MutadorFicha(gestor, registro_eventos, transiciones=transiciones)

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""


class _ToolFichaLeer(_ToolFichaBase):
    nombre = "ficha.leer"
    descripcion = "Lee una ficha persistida de una campaña. No crea ni modifica nada."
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
        campaña_id = args.get("campaña_id")
        personaje_id = args.get("personaje_id")
        if not campaña_id or not personaje_id:
            return ResultadoHerramienta(
                ok=False, errores=["faltan 'campaña_id' y/o 'personaje_id'"]
            )
        if not self.gestor.existe_campaña(campaña_id):
            return ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"])
        try:
            ficha = self.gestor.cargar_ficha(campaña_id, personaje_id)
        except ErrorEstadoNoEncontrado:
            return ResultadoHerramienta(ok=False, errores=[f"ficha no existe: {personaje_id!r}"])
        except ErrorEstado as e:
            return ResultadoHerramienta(ok=False, errores=[f"ficha inválida: {e}"])
        return ResultadoHerramienta(ok=True, datos={"ficha": ficha.model_dump(mode="json")})


def _calcular_ficha_guardar(
    args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, tuple[Ficha, Any] | None]:
    """Cálculo PURO de `ficha.guardar`: valida la ficha y sella su evento (PLAN)."""
    campaña_id = args.get("campaña_id")
    datos_ficha = args.get("ficha")
    if not campaña_id:
        return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"]), None
    if not isinstance(datos_ficha, dict):
        return ResultadoHerramienta(ok=False, errores=["'ficha' debe ser un objeto"]), None
    try:
        ficha = Ficha.model_validate(datos_ficha)
    except ValidationError as e:
        return _error_validacion(e), None
    errores_identidad = _validar_identidad_ficha(ficha)
    if errores_identidad:
        return ResultadoHerramienta(ok=False, errores=errores_identidad), None
    evento = crear_evento(
        "ficha_guardada",
        actor=_ACTOR_DM,
        objetivo=ficha.id,
        tool=nombre,
        datos={
            "personaje_id": ficha.id,
            "nombre": ficha.nombre,
            "nivel": ficha.nivel,
            "hp_actual": ficha.hp_actual,
            "hp_max": ficha.hp_max,
        },
    )
    ruta_relativa = f"campañas/{campaña_id}/fichas/{ficha.id}.json"
    return (
        ResultadoHerramienta(
            ok=True, datos={"personaje_id": ficha.id, "ruta_relativa": ruta_relativa}
        ),
        (ficha, evento),
    )


class _ToolFichaGuardar(_ToolFichaBase):
    nombre = "ficha.guardar"
    descripcion = "Valida una ficha completa y la persiste en la campaña (crea o sobrescribe)."
    modifica = ["ficha"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "ficha": _SCHEMA_OBJETO_FICHA,
        },
        "required": ["campaña_id", "ficha"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, mutacion = _calcular_ficha_guardar(args, nombre=self.nombre)
        if mutacion is not None:
            ficha, evento = mutacion
            self._mutar.ficha(args["campaña_id"], ficha, [evento], tool=self.nombre)
        return resultado


class _ToolFichaValidar(_ToolFichaBase):
    nombre = "ficha.validar"
    descripcion = "Valida una ficha contra el esquema. No persiste nada."
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {"ficha": _SCHEMA_OBJETO_FICHA},
        "required": ["ficha"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        datos_ficha = args.get("ficha")
        if not isinstance(datos_ficha, dict):
            return ResultadoHerramienta(ok=False, errores=["'ficha' debe ser un objeto"])
        try:
            ficha = Ficha.model_validate(datos_ficha)
        except ValidationError as e:
            return _error_validacion(e)
        return ResultadoHerramienta(ok=True, datos={"ficha": ficha.model_dump(mode="json")})


def _calcular_ficha_actualizar(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, tuple[Ficha, Any] | None]:
    """Cálculo PURO de `ficha.actualizar`: lee la ficha, aplica y valida (PLAN)."""
    campaña_id = args.get("campaña_id")
    personaje_id = args.get("personaje_id")
    cambios = args.get("cambios")
    if not campaña_id or not personaje_id:
        return (
            ResultadoHerramienta(ok=False, errores=["faltan 'campaña_id' y/o 'personaje_id'"]),
            None,
        )
    if not isinstance(cambios, dict) or not cambios:
        return ResultadoHerramienta(
            ok=False, errores=["'cambios' debe ser un objeto no vacío"]
        ), None

    inmutables = _CAMPOS_INMUTABLES & cambios.keys()
    if inmutables:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"campos no modificables: {sorted(inmutables)}"]
            ),
            None,
        )
    desconocidos = cambios.keys() - _CAMPOS_ACTUALIZABLES
    if desconocidos:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"campos desconocidos o no permitidos: {sorted(desconocidos)}"]
            ),
            None,
        )

    if not gestor.existe_campaña(campaña_id):
        return ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"]), None
    try:
        ficha = gestor.cargar_ficha(campaña_id, personaje_id)
    except ErrorEstadoNoEncontrado:
        return ResultadoHerramienta(ok=False, errores=[f"ficha no existe: {personaje_id!r}"]), None
    except ErrorEstado as e:
        return ResultadoHerramienta(ok=False, errores=[f"ficha inválida: {e}"]), None

    datos = ficha.model_dump()
    errores_derivacion, derivados = _derivar_display(datos, cambios)
    if errores_derivacion:
        return ResultadoHerramienta(ok=False, errores=errores_derivacion), None
    datos.update(cambios)
    try:
        actualizada = Ficha.model_validate(datos)
    except ValidationError as e:
        return _error_validacion(e), None

    errores_identidad = _validar_identidad_ficha(actualizada)
    if errores_identidad:
        return ResultadoHerramienta(ok=False, errores=errores_identidad), None

    evento = crear_evento(
        "ficha_actualizada",
        actor=_ACTOR_DM,
        objetivo=personaje_id,
        tool=nombre,
        # Se listan los campos realmente escritos (incluido el display derivado del
        # catálogo), no sus valores: el evento debe decir qué cambió sin duplicar la
        # ficha en el log.
        datos={"cambios": sorted(set(cambios) | derivados)},
    )
    return (
        ResultadoHerramienta(ok=True, datos={"ficha": actualizada.model_dump(mode="json")}),
        (actualizada, evento),
    )


class _ToolFichaActualizar(_ToolFichaBase):
    nombre = "ficha.actualizar"
    descripcion = (
        "Aplica cambios de primer nivel a una ficha existente, valida el resultado y lo guarda. "
        "No permite cambiar 'id' ni 'version_schema'. 'atributos' solo se reemplaza entero."
    )
    modifica = ["ficha"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "cambios": {
                "type": "object",
                "description": (
                    "Campos de primer nivel a modificar. Permitidos: nombre, clase, nivel, raza, "
                    "trasfondo, atributos (entero), hp_max, hp_actual, ca, bonificador_competencia, "
                    "xp, condiciones, inventario, notas, clase_id, especie_id, trasfondo_id, "
                    "historia, procedencia. Al cambiar un `*_id` se deriva su display del catálogo."
                ),
            },
        },
        "required": ["campaña_id", "personaje_id", "cambios"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, mutacion = _calcular_ficha_actualizar(self.gestor, args, nombre=self.nombre)
        if mutacion is not None:
            actualizada, evento = mutacion
            self._mutar.ficha(args["campaña_id"], actualizada, [evento], tool=self.nombre)
        return resultado


class _ToolFichaListar(_ToolFichaBase):
    nombre = "ficha.listar"
    descripcion = "Lista los identificadores de personaje con ficha persistida en una campaña."
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {"campaña_id": {"type": "string"}},
        "required": ["campaña_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id = args.get("campaña_id")
        if not campaña_id:
            return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"])
        if not self.gestor.existe_campaña(campaña_id):
            return ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"])
        return ResultadoHerramienta(
            ok=True, datos={"personajes": self.gestor.listar_fichas(campaña_id)}
        )


def planificar_ficha_guardar(ctx: ContextoPlanificacion, inv: Invocacion) -> PlanInvocacion:
    """Planificador PURO de `ficha.guardar` (W9; no ejecuta APPLY ni escribe)."""
    resultado, mutacion = _calcular_ficha_guardar(inv.args_canonicos, nombre="ficha.guardar")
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
        inv.args_canonicos["campaña_id"], ficha, (evento,), nombre="ficha.guardar"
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


def planificar_ficha_actualizar(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `ficha.actualizar` (W9; sólo lee la ficha)."""
    resultado, mutacion = _calcular_ficha_actualizar(
        gestor, inv.args_canonicos, nombre="ficha.actualizar"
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
    actualizada, evento = mutacion
    dominio = transicion_ficha(
        inv.args_canonicos["campaña_id"], actualizada, (evento,), nombre="ficha.actualizar"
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


def crear_planificador_ficha_guardar() -> PlanificadorTool:
    return lambda ctx, inv: planificar_ficha_guardar(ctx, inv)


def crear_planificador_ficha_actualizar(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_ficha_actualizar(gestor, ctx, inv)


def crear_tools_ficha(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    transiciones: GestorTransiciones | None = None,
) -> list[Any]:
    """Crea las cinco tools de ficha enlazadas a un `GestorEstado` y a su log.

    `transiciones` es el conmutador opcional (ver `nucleo/mutaciones.py`): con él, las
    dos tools de escritura comitan estado y evento con pendiente; sin él, los escriben
    con el mismo orden y el mismo dedupe pero sin pendiente. Las tres de lectura
    ignoran los dos.

    `registro_eventos` es **obligatorio**, y no es un capricho de la firma: la familia
    `ficha.*` es mixta (lee y escribe) y era la unica que podia construirse sin log,
    porque el log se improvisaba por detras en `MutadorFicha.from_gestor`. Ese fallback
    es exactamente el agujero de I-2 —escribir una ficha y ningun hecho—, así que
    desaparece: la familia mixta recibe el log igual que `hp_xp`, `condiciones` e
    `inventario`, y el montaje de escenario que no quiere auditoria usa
    `GestorEstado.escribir_ficha_por_texto`, que es el escritor sin eventos que siempre
    existio para eso.
    """
    return [
        _ToolFichaLeer(gestor, registro_eventos, transiciones),
        _ToolFichaGuardar(gestor, registro_eventos, transiciones),
        _ToolFichaValidar(gestor, registro_eventos, transiciones),
        _ToolFichaActualizar(gestor, registro_eventos, transiciones),
        _ToolFichaListar(gestor, registro_eventos, transiciones),
    ]
