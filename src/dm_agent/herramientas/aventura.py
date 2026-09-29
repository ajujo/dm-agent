"""Tools deterministas de la biblioteca de aventuras (R1-03).

`aventura.crear`, `aventura.listar`, `aventura.seleccionar`, `aventura.pausar`,
`aventura.archivar`.

Cinco verbos, cero lógica propia (I-A-2): cada tool parsea sus argumentos, construye
su lote de eventos con los constructores puros de `esquemas/aventura.py` y delega en
las primitivas de R1-02. «Seleccionar» es la arista `→ ACTIVA` y **nada más**: las tres
tools de transición son la misma llamada a `MutadorAventura.aventura` con un estado
diferente, y la unicidad por FS (A-6/A-7), el paso 2b proporcional, la guarda de arista
(A-3) y el ≥1 evento (I-2) los decide `GestorTransiciones.cambiar_estado_aventura`, que
es la única autoridad del ciclo.

La familia no tiene camino directo: sin conmutador cableado ninguna de las cuatro tools
de escritura puede mutar, y `MutadorAventura` lo denuncia con
`SinConmutadorDeTransicion` antes de tocar disco (espejo de `ficha.py`, que es la base
canónica del repo para una familia mixta). La traducción de excepciones a
`ResultadoHerramienta` vive aquí, en la única capa que traduce: el conmutador no conoce
las tools.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.aventura import (
    Aventura,
    AventuraEstado,
    es_transicion_legal,
    evento_aventura_creada,
    evento_aventura_estado_cambiado,
)
from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import ErrorEstadoInvalido, GestorEstado
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanificadorTool, PlanInvocacion
from dm_agent.estado.transicion import GestorTransiciones, TransicionInterrumpida
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.planificadores_dominio import (
    plan_dominio,
    transicion_aventura_actualizar_estado,
    transicion_aventura_crear,
)
from dm_agent.nucleo.mutaciones import MutadorAventura

#: Actor que figura en los eventos de aventura: fijo y no parametrizable, con el mismo
#: motivo que `_ACTOR_DM` de `ficha.py` —`actor` es nullable y un `null` no diría quién
#: escribió. (Los constructores puros ya lo fijan; aquí solo queda la declaración.)
_ACTOR_DM = "dm"


def disponible_aventura(ctx: Any) -> tuple[bool, str]:
    """Las cinco tools nunca se suprimen en silencio (I-A-6, SPEC §7.1).

    Un no-op deliberado: devolver `False` cuando `ctx is None` haría desaparecer las
    cinco del LLM en el camino productivo, y comprobar `existe_campaña` o
    `transiciones is not None` convertiría una pregunta de disponibilidad en una lectura
    de disco o en un error que `MutadorAventura` ya da mejor.
    """
    return True, ""


def _error_validacion(e: ValidationError) -> ResultadoHerramienta:
    # Mensaje compacto, sin traceback (espejo de `ficha.py:63-66`).
    errores = [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]
    return ResultadoHerramienta(ok=False, errores=errores or [str(e)])


def _error_sin_conmutador(aventura_id: str, campaña_id: str) -> ResultadoHerramienta:
    """El `ok=False` del gate de conmutador, sin atrapar `Exception` (SPEC §5.3).

    La comprobación explícita `self._mutar.transiciones is None` hace visible el gate
    **antes** de cualquier lectura o escritura (T-A-1a), y este helper traduce la misma
    condición al mensaje de `SinConmutadorDeTransicion` —el mismo texto que lanza
    `MutadorAventura._gate_conmutador`— para que la capa tool no tenga que atrapar la
    excepción para adivinar su origen (una tool que atrapa `Exception` convierte un bug
    en un `ok=False`, SPEC Step 4 del PLAN).
    """
    return ResultadoHerramienta(
        ok=False,
        errores=[
            f"no se puede mutar la aventura {aventura_id!r} de la campaña {campaña_id!r}: "
            "no hay conmutador de transiciones cableado, y la aventura no tiene camino "
            "directo (su escritor crudo no es alcanzable desde nucleo/ ni herramientas/). "
            "Cero escrituras; cablea `GestorTransiciones` en el bucle."
        ],
    )


def _ruta_relativa(gestor: GestorEstado, ruta: Path) -> str:
    try:
        return ruta.relative_to(gestor.raiz).as_posix()
    except ValueError:
        return ruta.name


def _sellar_eventos(
    eventos: tuple[Evento, ...], *, invocation_id: str, timestamp: str
) -> tuple[Evento, ...]:
    """Sella `id` y `timestamp` deterministas de los eventos (recovery no los regenera).

    El constructor puro de cada evento usa `uuid4`/reloj; en el camino durable la
    identidad la deriva el plan (`invocation_id`) y el sello temporal lo aporta el
    contexto de planificación, de modo que reintentar la MISMA invocación produce el
    MISMO contenido y `_mismo_plan_semantico` es idempotente (NK4.7-bis/ter).
    """
    return tuple(
        evento.model_copy(update={"id": f"{invocation_id}:ev{i}", "timestamp": timestamp})
        for i, evento in enumerate(eventos)
    )


class _ToolAventuraBase:
    """Base de la familia (espejo de `_ToolFichaBase`, `ficha.py:75-93`).

    El conmutador se reparte en el constructor, no en cada llamada: quien decide si hay
    transición es quien cablea el bucle. Sin conmutador construir funciona y mutar falla
    (T-A-1a): el gate de `MutadorAventura` lo convierte en error de negocio, no en
    `AttributeError`.
    """

    requiere: list[str] = []
    modifica: list[str] = []

    def __init__(
        self,
        gestor: GestorEstado,
        registro_eventos: RegistroEventosEstado,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        self.gestor = gestor
        self._mutar = MutadorAventura(gestor, registro_eventos, transiciones=transiciones)

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return disponible_aventura(ctx)  # un solo sitio (SPEC §7.1)

    def _requiere_campana(self, campaña_id: str) -> ResultadoHerramienta | None:
        """El único helper de campaña de la familia (SPEC §5.4).

        Vuelve `None` si la campaña existe; si no, el `ok=False` con que la tool se
        detiene. **No** vive en `MutadorAventura`: el adaptador y el conmutador son el
        único sitio del repo donde un `campaña_id` se convierte en ruta de escritura, y
        R1-02 los dejó sin esa comprobación a propósito —meterla ahí cambiaría el
        contrato de tres primitivas para resolver un problema que ya tiene dónde
        resolverse.
        """
        if not self.gestor.existe_campaña(campaña_id):
            return ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"])
        return None


def _calcular_aventura_crear(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, tuple[Aventura, Evento] | None]:
    """Cálculo PURO de `aventura.crear`: construye el candidato y sella su evento (PLAN)."""
    campaña_id = args.get("campaña_id")
    aventura_id = args.get("aventura_id")
    nombre_arg = args.get("nombre")
    if not campaña_id or not aventura_id or not nombre_arg:
        return (
            ResultadoHerramienta(
                ok=False, errores=["faltan 'campaña_id', 'aventura_id' y/o 'nombre'"]
            ),
            None,
        )
    if not gestor.existe_campaña(campaña_id):
        return ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"]), None
    try:
        aventura = Aventura(id=aventura_id, campaña_id=campaña_id, nombre=nombre_arg)
    except ValidationError as e:
        return _error_validacion(e), None
    destino = gestor.ruta_meta_aventura(campaña_id, aventura.id)
    if destino.exists():
        # Espejo de `guardar_aventura`: crear es un hecho único. Se rechaza en PLAN para
        # que el `S.tool_result` pre-sellado diga lo mismo que el camino legacy y el APPLY
        # no falle después de sellar un `ok=True`.
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[
                    f"la aventura {aventura.id!r} ya existe en {destino}; crear es un hecho "
                    "único y sus metadatos no se reescriben por esta vía"
                ],
            ),
            None,
        )
    evento = evento_aventura_creada(
        aventura.nombre,
        AventuraEstado.BORRADOR.value,
        tool=nombre,
        aventura_id=aventura.id,
    )
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            "aventura_id": aventura.id,
            "estado": aventura.estado.value,
            "ruta_relativa": _ruta_relativa(gestor, destino),
        },
    )
    return resultado, (aventura, evento)


class _ToolAventuraCrear(_ToolAventuraBase):
    nombre = "aventura.crear"
    descripcion = (
        "Crea el registro de una nueva aventura en la campaña, nacida en estado borrador. "
        "No selecciona: para jugarla hay que llamar después a `aventura.seleccionar`."
    )
    modifica = ["aventura"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "aventura_id": {
                "type": "string",
                "description": "Nombre simple de directorio (sin separadores).",
            },
            "nombre": {
                "type": "string",
                "description": "Título humano del episodio.",
            },
        },
        "required": ["campaña_id", "aventura_id", "nombre"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id = args.get("campaña_id")
        aventura_id = args.get("aventura_id")
        nombre = args.get("nombre")
        if not campaña_id or not aventura_id or not nombre:
            return ResultadoHerramienta(
                ok=False, errores=["faltan 'campaña_id', 'aventura_id' y/o 'nombre'"]
            )
        # La comprobación de conmutador va **antes** de cualquier lectura o escritura
        # (SPEC §5.4 ≈L781-783, asertada por T-A-1a): sin conmutador la aventura no
        # tiene camino directo y ninguna tool de escritura puede mutar. Espejo del
        # gate explícito de `_ToolAventuraTransicion.ejecutar`.
        if self._mutar.transiciones is None:
            return _error_sin_conmutador(aventura_id, campaña_id)
        # El cálculo puro valida la campaña, construye el modelo y sella el evento (PLAN);
        # el APPLY lo hace el conmutador (wrapper de la receta sellada).
        resultado, mutacion = _calcular_aventura_crear(self.gestor, args, nombre=self.nombre)
        if mutacion is None:
            return resultado
        aventura, evento = mutacion
        try:
            self._mutar.crear(aventura, [evento], tool=self.nombre)
        except TransicionInterrumpida as e:
            return ResultadoHerramienta(ok=False, errores=[str(e)])
        return resultado


class _ToolAventuraListar(_ToolAventuraBase):
    nombre = "aventura.listar"
    descripcion = (
        "Lista las aventuras de una campaña con su estado y cuál está activa. Lectura: "
        "no crea ni modifica nada. Las metas ilegibles no se listan; se denuncian."
    )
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
        sin_campana = self._requiere_campana(campaña_id)
        if sin_campana is not None:
            return sin_campana
        aventuras = self.gestor.listar_aventuras(campaña_id)
        activas = [a for a in aventuras if a.estado is AventuraEstado.ACTIVA]
        # «¿Cuál está activa?» se deriva en el momento por `listar_aventuras` (I-A-4):
        # no hay campo, puntero ni caché que lo guarde. Con una sola activa es su id;
        # sin activas, `None`; con varias (anomalía) la primera, sin inventar más.
        activa = activas[0].id if activas else None
        avisos: list[str] = []
        for ruta in self.gestor.aventuras_ilegibles(campaña_id):
            avisos.append(f"meta ilegible no lista: {ruta}")
        return ResultadoHerramienta(
            ok=True,
            datos={
                "aventuras": [a.model_dump(mode="json") for a in aventuras],
                "activa": activa,
            },
            avisos=avisos,
        )


def _validar_transicion_aventura(
    gestor: GestorEstado,
    campaña_id: str,
    aventura_id: str,
    previo: Aventura,
    estado: AventuraEstado,
) -> ResultadoHerramienta | None:
    """Validación PURA (lectura) de una arista del ciclo, espejo de R0-03.

    Reproduce las guardas de `GestorTransiciones.cambiar_estado_aventura` (paso 2b
    proporcional + guarda de arista) con sus **mismos mensajes**, de modo que el
    `S.tool_result` pre-sellado en PLAN coincida con el del camino legacy. **No** escribe:
    solo lee metas (unicidad A-6/A-7) y la tabla de aristas.
    """
    if estado is AventuraEstado.ACTIVA:
        propia = gestor.ruta_meta_aventura(campaña_id, aventura_id)
        ilegibles = [r for r in gestor.aventuras_ilegibles(campaña_id) if r != propia]
        sospechosas = [
            r
            for r in ilegibles
            if gestor.estado_en_crudo_aventura(r) != AventuraEstado.ARCHIVADA.value
        ]
        if sospechosas:
            return ResultadoHerramienta(
                ok=False,
                errores=[
                    f"no se puede activar {aventura_id!r}: hay metas de aventura ilegibles que "
                    "aún pueden afirmar el estado activo y por tanto no pueden descartarse "
                    f"(cero escrituras): {', '.join(str(r) for r in sospechosas)}"
                ],
            )
        activas = [
            a
            for a in gestor.listar_aventuras(campaña_id)
            if a.estado is AventuraEstado.ACTIVA and a.id != aventura_id
        ]
        if activas:
            return ResultadoHerramienta(
                ok=False,
                errores=[
                    f"no se puede activar {aventura_id!r}: la aventura {activas[0].id!r} ya está "
                    "activa y solo puede haber una (cero escrituras)"
                ],
            )
    if not es_transicion_legal(previo.estado, estado):
        return ResultadoHerramienta(
            ok=False,
            errores=[
                f"la transición de {previo.estado.value!r} a {estado.value!r} no es una arista "
                f"del ciclo de aventura para {aventura_id!r} (cero escrituras)"
            ],
        )
    return None


def _calcular_aventura_estado(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str, estado: AventuraEstado
) -> tuple[ResultadoHerramienta, tuple[Aventura, Evento] | None]:
    """Cálculo PURO de las tools de transición: candidato + evento, sin escribir (PLAN)."""
    campaña_id = args.get("campaña_id")
    aventura_id = args.get("aventura_id")
    if not campaña_id or not aventura_id:
        return (
            ResultadoHerramienta(ok=False, errores=["faltan 'campaña_id' y/o 'aventura_id'"]),
            None,
        )
    try:
        previo = gestor.cargar_aventura(campaña_id, aventura_id)
    except ErrorEstadoInvalido as e:
        # El mensaje tal cual del gestor: ya nombra la causa (T-A-18).
        return ResultadoHerramienta(ok=False, errores=[str(e)]), None
    if previo is None:
        return (
            ResultadoHerramienta(ok=False, errores=[f"aventura no registrada: {aventura_id!r}"]),
            None,
        )
    error = _validar_transicion_aventura(gestor, campaña_id, aventura_id, previo, estado)
    if error is not None:
        return error, None
    # `model_copy(update=…)` **no revalida** (espejo de `cambiar_estado_aventura`): el
    # candidato se deriva del modelo **leído de disco**, así el ciclo no rearma
    # `creado_en` ni el nombre.
    candidato = previo.model_copy(update={"estado": estado})
    evento = evento_aventura_estado_cambiado(
        previo.estado.value,
        estado.value,
        tool=nombre,
        aventura_id=aventura_id,
    )
    resultado = ResultadoHerramienta(
        ok=True,
        datos={"aventura_id": candidato.id, "estado": candidato.estado.value},
    )
    return resultado, (candidato, evento)


class _ToolAventuraTransicion(_ToolAventuraBase):
    """Las tres tools de transición: la misma delegación con un estado destino.

    «Seleccionar» es la arista `→ ACTIVA` y nada más (SPEC §5.2): unicidad por FS, paso
    2b proporcional, guarda de arista, ≥1 evento y candidato por `model_copy` los decide
    `cambiar_estado_aventura`. La tool no añade, relaja ni reimplementa ninguna regla del
    ciclo (I-A-2); si hubiera tres cuerpos distintos aquí, estaría mal.
    """

    nombre: str
    modifica = ["aventura"]
    _estado: AventuraEstado
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "aventura_id": {"type": "string"},
        },
        "required": ["campaña_id", "aventura_id"],
        "additionalProperties": False,
    }

    def _requiere_args(self, args: dict[str, Any]) -> tuple[str, str] | None:
        campaña_id = args.get("campaña_id")
        aventura_id = args.get("aventura_id")
        if not campaña_id or not aventura_id:
            return None
        return campaña_id, aventura_id

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        ids = self._requiere_args(args)
        if ids is None:
            return ResultadoHerramienta(ok=False, errores=["faltan 'campaña_id' y/o 'aventura_id'"])
        campaña_id, aventura_id = ids
        # La delegación va **antes** de cualquier lectura previa (SPEC §5.4 ≈L781-783,
        # asertada por T-A-1a): sin conmutador la aventura nunca existió, y una
        # `cargar_aventura` delante devolvería `None` y respondería «aventura no
        # registrada», tapando el gate. La comprobación explícita de que hay conmutador
        # es la forma barata de hacer visible ese gate sin atrapar `Exception` (SPEC
        # §5.3, tabla de traducción: «cualquier otra — no se captura»); si el mutador
        # lanza `SinConmutadorDeTransicion`, el `except TransicionInterrumpida` de abajo
        # lo traduce al `ok=False` con su mensaje tal cual.
        if self._mutar.transiciones is None:
            return _error_sin_conmutador(aventura_id, campaña_id)
        # El cálculo puro lee el previo, valida la arista y sella el evento (PLAN); el
        # APPLY lo hace el conmutador, que reelige la primitiva con su propia guarda.
        resultado, mutacion = _calcular_aventura_estado(
            self.gestor, args, nombre=self.nombre, estado=self._estado
        )
        if mutacion is None:
            return resultado
        _, evento = mutacion
        try:
            self._mutar.aventura(campaña_id, aventura_id, self._estado, [evento], tool=self.nombre)
        except TransicionInterrumpida as e:
            return ResultadoHerramienta(ok=False, errores=[str(e)])
        return resultado


class _ToolAventuraSeleccionar(_ToolAventuraTransicion):
    nombre = "aventura.seleccionar"
    descripcion = (
        "Selecciona una aventura para jugarla: la conmuta al estado activa. Solo es "
        "posible desde un estado del ciclo que tenga esa arista, y solo puede haber "
        "una activa a la vez."
    )
    _estado = AventuraEstado.ACTIVA


class _ToolAventuraPausar(_ToolAventuraTransicion):
    nombre = "aventura.pausar"
    descripcion = (
        "Pausa una aventura activa: la conmuta al estado pausada, de donde puede "
        "seleccionarse otra vez."
    )
    _estado = AventuraEstado.PAUSADA


class _ToolAventuraArchivar(_ToolAventuraTransicion):
    nombre = "aventura.archivar"
    descripcion = (
        "Archiva una aventura: la conmuta al estado archivada, terminal. Solo funciona "
        "sobre una meta legible; no borra ni repara nada."
    )
    _estado = AventuraEstado.ARCHIVADA


def planificar_aventura_crear(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `aventura.crear` (W9; no ejecuta APPLY ni escribe)."""
    resultado, mutacion = _calcular_aventura_crear(
        gestor, inv.args_canonicos, nombre="aventura.crear"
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
    aventura, evento = mutacion
    eventos = _sellar_eventos((evento,), invocation_id=inv.invocation_id, timestamp=ctx.timestamp)
    dominio = transicion_aventura_crear(aventura, eventos, nombre="aventura.crear")
    return plan_dominio(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=True,
        datos=resultado.datos,
        errores=resultado.errores,
        dominios=(dominio,),
    )


def _planificar_aventura_estado(
    gestor: GestorEstado,
    ctx: ContextoPlanificacion,
    inv: Invocacion,
    *,
    nombre: str,
    estado: AventuraEstado,
) -> PlanInvocacion:
    """Planificador PURO común de las tres tools de transición de aventura (W9)."""
    resultado, mutacion = _calcular_aventura_estado(
        gestor, inv.args_canonicos, nombre=nombre, estado=estado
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
    candidato, evento = mutacion
    eventos = _sellar_eventos((evento,), invocation_id=inv.invocation_id, timestamp=ctx.timestamp)
    dominio = transicion_aventura_actualizar_estado(candidato, eventos, nombre=nombre)
    return plan_dominio(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=True,
        datos=resultado.datos,
        errores=resultado.errores,
        dominios=(dominio,),
    )


def crear_planificador_aventura_crear(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_aventura_crear(gestor, ctx, inv)


def crear_planificador_aventura_seleccionar(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: _planificar_aventura_estado(
        gestor, ctx, inv, nombre="aventura.seleccionar", estado=AventuraEstado.ACTIVA
    )


def crear_planificador_aventura_pausar(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: _planificar_aventura_estado(
        gestor, ctx, inv, nombre="aventura.pausar", estado=AventuraEstado.PAUSADA
    )


def crear_planificador_aventura_archivar(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: _planificar_aventura_estado(
        gestor, ctx, inv, nombre="aventura.archivar", estado=AventuraEstado.ARCHIVADA
    )


def crear_tools_aventura(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    transiciones: GestorTransiciones | None = None,
) -> list[Any]:
    """Las cinco tools de la biblioteca de aventuras.

    `transiciones` es **efectivamente obligatorio**: la firma lo deja opcional para casar
    con `REGISTROS_DE_EVENTOS_OBLIGATORIOS` y con las otras familias (R8 mira defaults de
    `registro_eventos`, no de `transiciones`:
    `tests/test_auditoria_rutas_mutacion.py:151-154`), pero sin conmutador ninguna de las
    cuatro tools de escritura puede escribir, y `MutadorAventura` lo denuncia con
    `SinConmutadorDeTransicion` en cuanto se le pide una mutación.

    `registro_eventos` no tiene default (R8): la familia es mixta (lee y escribe), y un
    modo sin log sería escribir estado sin auditar.
    """
    return [
        _ToolAventuraCrear(gestor, registro_eventos, transiciones),
        _ToolAventuraListar(gestor, registro_eventos, transiciones),
        _ToolAventuraSeleccionar(gestor, registro_eventos, transiciones),
        _ToolAventuraPausar(gestor, registro_eventos, transiciones),
        _ToolAventuraArchivar(gestor, registro_eventos, transiciones),
    ]
