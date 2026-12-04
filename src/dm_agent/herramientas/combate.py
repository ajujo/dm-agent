"""Tools de combate narrativo mínimo (F5.1, distancias revisadas en F5.1.1,
iniciativa/turnos añadidos en F5.2, ataques básicos contra CA en F5.3,
ventaja/desventaja y modificadores situacionales en F5.4, acciones de turno
y propuestas de reacción en F5.5).

`combate.iniciar`, `combate.estado`, `combate.añadir_enemigo`,
`combate.daño_enemigo`, `combate.terminar`, `combate.tirar_iniciativa`,
`combate.turno_actual`, `combate.avanzar_turno`, `combate.atacar_enemigo`,
`combate.atacar_personaje`, `combate.registrar_accion_turno`,
`combate.proponer_reaccion`, `combate.resolver_reaccion`,
`combate.listar_reacciones`.

Combate narrativo en el sentido de D17: teatro de la mente, sin grid, sin
casillas, sin economía de acciones completa. Se conserva el vocabulario de
combate de D&D (enemigo, ataque, daño, estado, distancia, iniciativa, turno)
pero se resuelve de forma conversacional, sin geometría exacta. El daño al
personaje jugador por fuera de un ataque resuelto sigue pasando por
`hp_xp.aplicar_daño`; estas tools gestionan el estado de los enemigos
simples, el orden de turnos y la resolución de ataques dentro de la escena.
Cada mutación registra un `Evento` auditable, igual que `hp_xp.*` (F3.4).

La iniciativa es clásica: 1d20 + modificador de Destreza (D-COMBATE-01). El
DM Agent tira automáticamente por los enemigos (D-COMBATE-02); el jugador
sigue resolviendo la suya. Las tiradas usan `dm_agent.herramientas.dados.tirar`
(mismo motor que `dados.tirar`); con `semilla` son deterministas para tests,
sin ella son aleatorias de verdad en runtime.

Ataques (F5.3): 1d20 + modificador de ataque contra la CA del objetivo;
natural 1 falla siempre (pifia), natural 20 impacta siempre (crítico). El
daño al personaje en `combate.atacar_personaje` se aplica directamente sobre
`Ficha` (vía `GestorEstado`) y registra solo `ataque_personaje_resuelto`
— deliberadamente **no** se llama a `hp_xp.aplicar_daño` para evitar
duplicar el evento de daño (ver ADR-0018). `combate.atacar_enemigo` no
avanza turno automáticamente: el avance sigue siendo explícito vía
`combate.avanzar_turno`.

Ventaja/desventaja (F5.4, `modo_tirada`): normal tira 1d20; ventaja/
desventaja tiran 2d20 y se quedan con el mayor/menor. Si la ficción tiene
ventaja y desventaja a la vez, se cancelan — quien llama a la tool decide el
`modo_tirada` final, no hay acumulación de múltiples ventajas/desventajas
aquí. Natural 1/20 se evalúa sobre la tirada elegida tras ventaja/
desventaja. `modificador_situacional` (-10..10) es un bonificador/
penalizador narrativo simple que se suma al total de ataque junto con
`modificador_ataque`; `motivo_modificador` es texto libre para registrar por
qué se aplicó. Sin estos campos nuevos, el comportamiento es idéntico a
F5.3.

Acciones de turno y reacciones (F5.5): `combate.registrar_accion_turno`
solo anota qué hizo un participante (sin validar economía de
acción/acción adicional/reacción/movimiento). `combate.proponer_reaccion`
crea una `PropuestaReaccion` en estado `pendiente` para una reacción o
ataque de oportunidad **narrativo** — no tira dados ni aplica daño.
`combate.resolver_reaccion` la mueve a `confirmada`/`rechazada`/`caducada`
según la decisión del jugador, pero **tampoco aplica nada**: si el DM quiere
aplicar de verdad una reacción confirmada, debe llamar explícitamente a
`combate.atacar_personaje`/`combate.atacar_enemigo` (D-COMBATE-04).
`combate.listar_reacciones` consulta las propuestas de un combate,
opcionalmente filtradas por `estado`.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any, get_args

from pydantic import ValidationError

from dm_agent.esquemas.combate import (
    AccionTurno,
    CombateNarrativo,
    Distancia,
    EnemigoCombate,
    EntradaIniciativa,
    PropuestaReaccion,
)
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.combate import ErrorCombateNoEncontrado, GestorCombateNarrativo
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import ErrorEstado, ErrorEstadoNoEncontrado, GestorEstado
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanificadorTool, PlanInvocacion
from dm_agent.estado.transicion import GestorTransiciones
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.dados import tirar as tirar_dados
from dm_agent.herramientas.equipo import catalogo_objetos_srd
from dm_agent.herramientas.hp_xp import estado_vital
from dm_agent.herramientas.planificadores_dominio import (
    plan_dominio,
    transicion_combate,
    transicion_ficha,
)
from dm_agent.nucleo.mutaciones import MutadorCombate, MutadorFicha
from dm_agent.reglas.equipo import ErrorReglasEquipo, FuenteAtaque, resolver_fuente_ataque

_ACTOR_DM = "dm"


def _evento(nombre: str, tipo: str, objetivo: str | None, motivo: str | None, datos: Any) -> Evento:
    """Evento canónico de combate (espejo puro de `_ToolCombateBase._evento`).

    `actor` y `tool` los fija la familia, no cada call site: si un evento de combate
    pudiera registrar otro actor según quién lo escribiera, el log no diría nada
    fiable. `motivo` se pasa como campo de primer nivel.
    """
    return crear_evento(
        tipo,
        actor=_ACTOR_DM,
        objetivo=objetivo,
        tool=nombre,
        motivo=motivo,
        datos=datos,
    )


def _cargar_combate(
    gestor: GestorCombateNarrativo, campaña_id: str | None, combate_id: str | None
) -> tuple[CombateNarrativo | None, ResultadoHerramienta | None]:
    """Carga pura de un combate (espejo de `_ToolCombateBase._cargar`)."""
    if not campaña_id or not combate_id:
        return None, ResultadoHerramienta(
            ok=False, errores=["faltan 'campaña_id' y/o 'combate_id'"]
        )
    try:
        return gestor.cargar(campaña_id, combate_id), None
    except ErrorCombateNoEncontrado:
        return None, ResultadoHerramienta(ok=False, errores=[f"combate no existe: {combate_id!r}"])


_PROPS_ENEMIGO: dict[str, Any] = {
    "id": {"type": "string"},
    "nombre": {"type": "string"},
    "hp_max": {"type": "integer", "minimum": 1},
    "hp_actual": {"type": "integer", "minimum": 0},
    "ca": {"type": "integer", "minimum": 1},
    "estado": {"type": "string"},
    "descripcion": {"type": "string"},
    "distancia": {
        "type": "string",
        "enum": ["cuerpo_a_cuerpo", "corta", "media", "larga", "fuera_de_alcance"],
    },
    "tags": {"type": "array", "items": {"type": "string"}},
}
_REQUERIDOS_ENEMIGO = ["id", "nombre", "hp_max", "hp_actual", "ca"]
_SCHEMA_ENEMIGO: dict[str, Any] = {
    "type": "object",
    "properties": _PROPS_ENEMIGO,
    "required": _REQUERIDOS_ENEMIGO,
    "additionalProperties": False,
}

_ESTADOS_PROPUESTA = ("pendiente", "confirmada", "rechazada", "aplicada", "caducada")
_DECISIONES_REACCION = ("confirmar", "rechazar", "caducar")
_DECISION_A_ESTADO: dict[str, tuple[str, bool]] = {
    "confirmar": ("confirmada", True),
    "rechazar": ("rechazada", False),
    "caducar": ("caducada", False),
}


def _errores_validacion(e: ValidationError) -> list[str]:
    return [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]


def _cantidad_positiva(args: dict[str, Any]) -> tuple[int | None, ResultadoHerramienta | None]:
    cantidad = args.get("cantidad")
    # bool es subclase de int: lo rechazamos explícitamente.
    if isinstance(cantidad, bool) or not isinstance(cantidad, int):
        return None, ResultadoHerramienta(ok=False, errores=["'cantidad' debe ser un entero"])
    if cantidad <= 0:
        return None, ResultadoHerramienta(ok=False, errores=["'cantidad' debe ser > 0"])
    return cantidad, None


def _estado_tras_daño(hp_actual: int, hp_max: int) -> str:
    if hp_actual <= 0:
        return "derrotado"
    if hp_actual <= hp_max * 0.25:
        return "critico"
    if hp_actual < hp_max:
        return "herido"
    return "activo"


def _enemigo_derrotado(enemigo: EnemigoCombate) -> bool:
    """F6.5-D/E: derrotado por estado explícito o por hp_actual<=0 (cubre una
    corrección manual de hp que no haya actualizado `estado` a la vez)."""
    return enemigo.estado == "derrotado" or enemigo.hp_actual <= 0


def _entrada_es_enemigo_derrotado(combate: CombateNarrativo, entrada: EntradaIniciativa) -> bool:
    """F6.5-D: True si la entrada de iniciativa es un enemigo y ese enemigo
    está derrotado. Los personajes nunca se saltan por esta vía (ver F6.5)."""
    if entrada.tipo != "enemigo":
        return False
    enemigo = next((e for e in combate.enemigos if e.id == entrada.participante_id), None)
    return enemigo is not None and _enemigo_derrotado(enemigo)


def _todos_los_enemigos_derrotados(combate: CombateNarrativo) -> bool:
    """F6.5-E: True si el combate tiene enemigos y todos están derrotados.
    Solo señaliza (no termina el combate automáticamente: D-COMBATE-04 ya
    establece que el DM/jugador decide explícitamente)."""
    return bool(combate.enemigos) and all(_enemigo_derrotado(e) for e in combate.enemigos)


def _generar_id_combate() -> str:
    return f"combate_{uuid.uuid4().hex[:8]}"


def _generar_id_accion() -> str:
    return f"accion_{uuid.uuid4().hex[:8]}"


def _generar_id_propuesta() -> str:
    return f"reaccion_{uuid.uuid4().hex[:8]}"


def _validar_mod_destreza(valor: Any) -> tuple[int | None, str | None]:
    """Valida un `mod_destreza` recibido por args (no el del esquema). None -> 0."""
    if valor is None:
        return 0, None
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None, "'mod_destreza' debe ser un entero"
    if valor < -10 or valor > 10:
        return None, "'mod_destreza' debe estar entre -10 y 10"
    return valor, None


def _tirar_d20(mod: int, semilla: int | None) -> int:
    """1d20 + mod, vía el motor de dados existente (D-COMBATE-01)."""
    expr = f"1d20{mod:+d}"
    return tirar_dados(expr, semilla=semilla).total


def _semilla_participante(semilla_base: int | None, indice: int) -> int | None:
    """Deriva una semilla distinta por participante a partir de una base (tests).

    Sin `semilla_base`, devuelve None: cada tirada usa entropía real e
    independiente (runtime).
    """
    if semilla_base is None:
        return None
    return semilla_base + indice


def _orden_iniciativa_orden(entrada: EntradaIniciativa) -> tuple[int, int, str, str]:
    """Clave de orden: iniciativa descendente; empate -> personaje gana; luego nombre/id estable."""
    return (
        -entrada.iniciativa,
        0 if entrada.es_personaje else 1,
        entrada.nombre,
        entrada.participante_id,
    )


@dataclass(slots=True)
class ResultadoAtaque:
    """Resultado de resolver un ataque contra CA (F5.3; ventaja/desventaja en F5.4).

    No se persiste tal cual; se vuelca a evento auditable y a la respuesta de la tool.
    """

    atacante_id: str
    objetivo_id: str
    modo_tirada: str
    tiradas_d20: list[int]
    tirada_d20: int
    modificador_ataque: int
    modificador_situacional: int
    total_ataque: int
    ca_objetivo: int
    impacta: bool
    critico: bool
    pifia: bool
    dano: int
    tipo_dano: str | None
    motivo: str | None
    motivo_modificador: str | None
    expresion_dano: str | None = None
    dados_dano: list[int] = field(default_factory=list)
    modificador_dano: int = 0

    def desglose_dano(self) -> dict[str, Any]:
        """Campos del desglose para el `tool_result`; vacío si no hubo tirada de daño."""
        if self.expresion_dano is None:
            return {}
        return {
            "expresion_dano": self.expresion_dano,
            "dados_dano": self.dados_dano,
            "modificador_dano": self.modificador_dano,
        }


_MODOS_TIRADA = ("normal", "ventaja", "desventaja")


def _validar_modo_tirada(valor: Any) -> tuple[str | None, str | None]:
    """None -> "normal". Valida contra D&D: ventaja/desventaja se cancelan fuera de esta tool."""
    if valor is None:
        return "normal", None
    if not isinstance(valor, str) or valor not in _MODOS_TIRADA:
        return None, f"'modo_tirada' debe ser uno de {_MODOS_TIRADA}"
    return valor, None


def _validar_modificador_ataque(valor: Any) -> tuple[int | None, str | None]:
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None, "'modificador_ataque' debe ser un entero"
    return valor, None


def _validar_modificador_situacional(valor: Any) -> tuple[int | None, str | None]:
    """None -> 0. Bonificador/penalizador narrativo simple, rango -10..10."""
    if valor is None:
        return 0, None
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None, "'modificador_situacional' debe ser un entero"
    if valor < -10 or valor > 10:
        return None, "'modificador_situacional' debe estar entre -10 y 10"
    return valor, None


def _tirar_d20_bruto(semilla: int | None) -> int:
    """1d20 puro, sin modificador (para ventaja/desventaja)."""
    return tirar_dados("1d20", semilla=semilla).dados[0]


def _tirar_tiradas_ataque(modo_tirada: str, semilla: int | None) -> list[int]:
    """Tira 1d20 (normal) o 2d20 (ventaja/desventaja); no decide cuál se usa (D-COMBATE F5.4)."""
    if modo_tirada == "normal":
        return [_tirar_d20_bruto(semilla)]
    primera = _tirar_d20_bruto(semilla)
    segunda = _tirar_d20_bruto(None if semilla is None else semilla + 1)
    return [primera, segunda]


def _elegir_tirada(modo_tirada: str, tiradas: list[int]) -> int:
    if modo_tirada == "ventaja":
        return max(tiradas)
    if modo_tirada == "desventaja":
        return min(tiradas)
    return tiradas[0]


class _Dano(int):
    """Daño aplicado (nunca negativo) que conserva la tirada para el desglose."""

    dados: list[int]
    modificador: int


def _tirar_dano(expresion: str, semilla: int | None) -> int:
    """Tira una expresión de daño (ej. '1d8+3'); nunca negativo."""
    tirada = tirar_dados(expresion, semilla=semilla)
    dano = _Dano(max(0, tirada.total))
    dano.dados = list(tirada.dados)
    dano.modificador = tirada.modificador
    return dano


_REGEX_EXPR_DANO = re.compile(r"^\s*(\d+)\s*d\s*(\d+)\s*([+-]\s*\d+)?\s*$", re.IGNORECASE)


def _duplicar_dados_critico(expresion: str) -> str:
    """Duplica el número de dados (no el modificador) para un crítico limpio.

    Si la expresión no encaja con el patrón NdM[+/-mod], se devuelve sin
    tocar (no debería ocurrir: ya se validó como expresión de dados antes).
    """
    m = _REGEX_EXPR_DANO.match(expresion)
    if not m:
        return expresion
    n = int(m.group(1))
    caras = m.group(2)
    mod = m.group(3) or ""
    return f"{n * 2}d{caras}{mod}"


def _resolver_ataque(
    *,
    atacante_id: str,
    objetivo_id: str,
    modo_tirada: str,
    modificador_ataque: int,
    modificador_situacional: int,
    ca_objetivo: int,
    dano_expr: str,
    tipo_dano: str | None,
    motivo: str | None,
    motivo_modificador: str | None,
    semilla: int | None,
) -> tuple[ResultadoAtaque | None, ResultadoHerramienta | None]:
    """1d20 (o 2d20 con ventaja/desventaja) + modificadores contra CA.

    Natural 1 (sobre la tirada elegida) falla siempre; natural 20 impacta siempre y duplica
    dados de daño. Comparte esta lógica `combate.atacar_enemigo` y `combate.atacar_personaje`.
    """
    tiradas_d20 = _tirar_tiradas_ataque(modo_tirada, semilla)
    tirada_elegida = _elegir_tirada(modo_tirada, tiradas_d20)
    pifia = tirada_elegida == 1
    critico = tirada_elegida == 20
    total_ataque = tirada_elegida + modificador_ataque + modificador_situacional
    impacta = critico or (not pifia and total_ataque >= ca_objetivo)

    dano_total = 0
    expr_dano = dano_expr
    tirada_dano: _Dano | None = None
    if impacta:
        expr_dano = _duplicar_dados_critico(dano_expr) if critico else dano_expr
        semilla_dano = None if semilla is None else semilla + 2
        try:
            dano = _tirar_dano(expr_dano, semilla_dano)
            dano_total = int(dano)
            tirada_dano = dano if isinstance(dano, _Dano) else None
        except ValueError as e:
            return None, ResultadoHerramienta(ok=False, errores=[f"'dano' inválido: {e}"])

    resultado = ResultadoAtaque(
        atacante_id=atacante_id,
        objetivo_id=objetivo_id,
        modo_tirada=modo_tirada,
        tiradas_d20=tiradas_d20,
        tirada_d20=tirada_elegida,
        modificador_ataque=modificador_ataque,
        modificador_situacional=modificador_situacional,
        total_ataque=total_ataque,
        ca_objetivo=ca_objetivo,
        impacta=impacta,
        critico=critico,
        pifia=pifia,
        dano=dano_total,
        tipo_dano=tipo_dano,
        motivo=motivo,
        motivo_modificador=motivo_modificador,
    )
    if tirada_dano is not None:
        resultado.expresion_dano = expr_dano.replace(" ", "")
        resultado.dados_dano = tirada_dano.dados
        resultado.modificador_dano = tirada_dano.modificador
    return resultado, None


class _ToolCombateBase:
    requiere: list[str] = []
    modifica: list[str] = []
    # Declarados en la base porque el contrato de `Herramienta` los exige y los
    # adaptadores del conmutador los leen (`self.nombre` va al campo `tool` del
    # pendiente). Cada subclase los redefine; sin la declaracion, mypy no puede ver
    # desde la base que un ataque de personaje tiene gestor de ficha.
    nombre: str
    # `gestor_estado` **no** se declara aqui. Se declaro un momento y fue un error:
    # hace que mypy crea que las once tools que no escriben fichas lo tienen, y un
    # atributo declarado en la base pero solo asignado en una subclase es la forma mas
    # corta de cambiar un `AttributeError` honesto por un objeto equivocado en runtime.
    # `_ToolAtacarPersonaje` lo declara en su propio cuerpo, que es donde existe.

    def __init__(
        self,
        gestor: GestorCombateNarrativo,
        registro_eventos: RegistroEventosEstado,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        self.gestor = gestor
        self.eventos = registro_eventos
        # El conmutador es opcional: sin él el adaptador escribe `guardar` + `append`
        # en el mismo orden, que es exactamente lo que hacía esta familia antes de
        # R0-03. Lo que se pierde al no cablearlo es el pendiente, no la coherencia.
        self._conmutador = transiciones

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def _mutar(self, gestor_estado: GestorEstado | GestorCombateNarrativo) -> MutadorCombate:
        """Adaptador de la familia de combate.

        El gestor de combates es siempre `self.gestor`. El primer argumento del
        adaptador es el gestor de **fichas**: `atacar_personaje` pasa el suyo, y las
        once tools que solo tocan `combates/*.json` pasan el de combates porque no
        tienen otro. Esa es la razon de la union: el camino directo de una mutacion de
        combate escribe por `combate_gestor` y jamas usa el primero, mientras que la
        unica mutacion de ficha si lo usa (y alli va angostado a `GestorEstado`).
        """
        return MutadorCombate(
            gestor_estado,
            self.eventos,
            combate_gestor=self.gestor,
            transiciones=self._conmutador,
        )

    def _evento(self, tipo: str, objetivo: str | None, motivo: str | None, datos) -> Evento:
        """Evento canónico de combate.

        `actor` y `tool` los fija el conmutador de familia y no cada call site: si un
        evento de combate pudiera registrar otro actor según quién lo escribiera, el
        log no diría nada fiable. `motivo` se pasa como posicional porque el esquema
        de evento lo trata como campo de primer nivel, no como dato del payload.
        """
        return crear_evento(
            tipo,
            actor=_ACTOR_DM,
            objetivo=objetivo,
            tool=self.nombre,
            motivo=motivo,
            datos=datos,
        )

    def _cargar(
        self, campaña_id: str | None, combate_id: str | None
    ) -> tuple[CombateNarrativo | None, ResultadoHerramienta | None]:
        if not campaña_id or not combate_id:
            return None, ResultadoHerramienta(
                ok=False, errores=["faltan 'campaña_id' y/o 'combate_id'"]
            )
        try:
            return self.gestor.cargar(campaña_id, combate_id), None
        except ErrorCombateNoEncontrado:
            return None, ResultadoHerramienta(
                ok=False, errores=[f"combate no existe: {combate_id!r}"]
            )


def _calcular_iniciar(
    gestor: GestorCombateNarrativo, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, CombateNarrativo | None, list[Evento], dict[str, Any] | None]:
    """Cálculo PURO de `combate.iniciar` (PLAN; no escribe)."""
    campaña_id = args.get("campaña_id")
    personaje_id = args.get("personaje_id")
    if not campaña_id or not personaje_id:
        return (
            ResultadoHerramienta(ok=False, errores=["faltan 'campaña_id' y/o 'personaje_id'"]),
            None,
            [],
            None,
        )

    activo = gestor.cargar_activo(campaña_id)
    if activo is not None and activo.estado not in ("terminado", "cancelado"):
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[
                    f"ya hay un combate activo en {campaña_id!r}: {activo.id!r} "
                    f"(estado={activo.estado!r}); termínalo antes de iniciar otro"
                ],
            ),
            None,
            [],
            None,
        )

    try:
        enemigos = [EnemigoCombate.model_validate(e) for e in args.get("enemigos", [])]
        combate = CombateNarrativo(
            id=_generar_id_combate(),
            campaña_id=campaña_id,
            sesion_id=args.get("sesion_id"),
            personaje_id=personaje_id,
            estado="activo",
            descripcion_escena=args.get("descripcion_escena", ""),
            enemigos=enemigos,
        )
    except ValidationError as e:
        return ResultadoHerramienta(ok=False, errores=_errores_validacion(e)), None, [], None

    evento = _evento(
        nombre,
        "combate_iniciado",
        combate.id,
        None,
        {
            "campaña_id": campaña_id,
            "combate_id": combate.id,
            "personaje_id": personaje_id,
            "num_enemigos": len(combate.enemigos),
        },
    )
    resultado = ResultadoHerramienta(ok=True, datos={"combate": combate.model_dump(mode="json")})
    # `marcar` se aplica antes del append y la reparación lo replaya incondicional.
    referencia = {"accion": "marcar", "combate_id": combate.id}
    return resultado, combate, [evento], referencia


class _ToolIniciar(_ToolCombateBase):
    nombre = "combate.iniciar"
    descripcion = (
        "Inicia una escena de combate narrativo: registra enemigos simples y la marca como "
        "combate activo de la campaña. Falla si ya hay un combate activo sin terminar/cancelar."
    )
    modifica = ["combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "sesion_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "descripcion_escena": {"type": "string"},
            "enemigos": {"type": "array", "items": _SCHEMA_ENEMIGO},
        },
        "required": ["campaña_id", "personaje_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, combate, eventos, referencia = _calcular_iniciar(
            self.gestor, args, nombre=self.nombre
        )
        if combate is not None:
            self._mutar(self.gestor).combate(
                args["campaña_id"], combate, eventos, referencia=referencia
            )
        return resultado


class _ToolEstado(_ToolCombateBase):
    nombre = "combate.estado"
    descripcion = (
        "Consulta el estado de un combate (por combate_id, o el combate activo de la campaña "
        "si se omite). No modifica nada ni registra evento."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
        },
        "required": ["campaña_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id = args.get("campaña_id")
        if not campaña_id:
            return ResultadoHerramienta(ok=False, errores=["falta 'campaña_id'"])
        combate_id = args.get("combate_id")
        if combate_id:
            combate, err = self._cargar(campaña_id, combate_id)
            if err:
                return err
        else:
            combate = self.gestor.cargar_activo(campaña_id)
            if combate is None:
                return ResultadoHerramienta(
                    ok=False, errores=[f"no hay combate activo en {campaña_id!r}"]
                )
        assert combate is not None
        return ResultadoHerramienta(ok=True, datos={"combate": combate.model_dump(mode="json")})


def _calcular_anadir_enemigo(
    gestor: GestorCombateNarrativo, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, CombateNarrativo | None, list[Evento], dict[str, Any] | None]:
    """Cálculo PURO de `combate.añadir_enemigo` (PLAN; no escribe)."""
    campaña_id = args.get("campaña_id")
    combate, err = _cargar_combate(gestor, campaña_id, args.get("combate_id"))
    if err:
        return err, None, [], None
    assert combate is not None

    try:
        enemigo = EnemigoCombate.model_validate(args.get("enemigo") or {})
    except ValidationError as e:
        return ResultadoHerramienta(ok=False, errores=_errores_validacion(e)), None, [], None

    if any(e.id == enemigo.id for e in combate.enemigos):
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"ya existe un enemigo con id {enemigo.id!r} en este combate"]
            ),
            None,
            [],
            None,
        )

    combate_actualizado = combate.model_copy(update={"enemigos": [*combate.enemigos, enemigo]})
    evento = _evento(
        nombre,
        "enemigo_añadido",
        enemigo.id,
        None,
        {
            "campaña_id": campaña_id,
            "combate_id": combate.id,
            "enemigo_id": enemigo.id,
            "nombre": enemigo.nombre,
        },
    )
    return (
        ResultadoHerramienta(
            ok=True, datos={"combate": combate_actualizado.model_dump(mode="json")}
        ),
        combate_actualizado,
        [evento],
        None,
    )


class _ToolAñadirEnemigo(_ToolCombateBase):
    nombre = "combate.añadir_enemigo"
    descripcion = "Añade un enemigo simple a un combate existente. Rechaza id de enemigo duplicado."
    modifica = ["combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "enemigo": _SCHEMA_ENEMIGO,
        },
        "required": ["campaña_id", "combate_id", "enemigo"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, combate, eventos, _referencia = _calcular_anadir_enemigo(
            self.gestor, args, nombre=self.nombre
        )
        if combate is not None:
            self._mutar(self.gestor).combate(args["campaña_id"], combate, eventos)
        return resultado


def _calcular_dano_enemigo(
    gestor: GestorCombateNarrativo, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, CombateNarrativo | None, list[Evento], dict[str, Any] | None]:
    """Cálculo PURO de `combate.daño_enemigo` (PLAN; no escribe)."""
    cantidad, err = _cantidad_positiva(args)
    if err:
        return err, None, [], None
    campaña_id = args.get("campaña_id")
    combate, error_carga = _cargar_combate(gestor, campaña_id, args.get("combate_id"))
    if error_carga:
        return error_carga, None, [], None
    assert combate is not None and cantidad is not None

    enemigo_id = args.get("enemigo_id")
    enemigo = next((e for e in combate.enemigos if e.id == enemigo_id), None)
    if enemigo is None:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"enemigo no existe en este combate: {enemigo_id!r}"]
            ),
            None,
            [],
            None,
        )

    hp_antes = enemigo.hp_actual
    hp_despues = max(0, hp_antes - cantidad)
    nuevo_estado = _estado_tras_daño(hp_despues, enemigo.hp_max)
    enemigo_actualizado = enemigo.model_copy(
        update={"hp_actual": hp_despues, "estado": nuevo_estado}
    )
    nuevos_enemigos = [enemigo_actualizado if e.id == enemigo_id else e for e in combate.enemigos]
    combate_actualizado = combate.model_copy(update={"enemigos": nuevos_enemigos})
    motivo = args.get("motivo")
    evento = _evento(
        nombre,
        "daño_enemigo",
        enemigo_id,
        motivo,
        {
            "campaña_id": campaña_id,
            "combate_id": combate.id,
            "enemigo_id": enemigo_id,
            "cantidad": cantidad,
            "hp_antes": hp_antes,
            "hp_despues": hp_despues,
            "estado": nuevo_estado,
            "motivo": motivo,
        },
    )
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            "combate_id": combate.id,
            "enemigo_id": enemigo_id,
            "hp_antes": hp_antes,
            "hp_despues": hp_despues,
            "estado": nuevo_estado,
            "combate": combate_actualizado.model_dump(mode="json"),
        },
    )
    return resultado, combate_actualizado, [evento], None


class _ToolDañoEnemigo(_ToolCombateBase):
    nombre = "combate.daño_enemigo"
    descripcion = (
        "Aplica daño a un enemigo del combate: baja hp_actual (mínimo 0), actualiza su estado "
        "narrativo y registra evento. No aplica resistencia/vulnerabilidad."
    )
    modifica = ["combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "enemigo_id": {"type": "string"},
            "cantidad": {"type": "integer", "description": "Puntos de daño (> 0)."},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "combate_id", "enemigo_id", "cantidad"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, combate, eventos, _referencia = _calcular_dano_enemigo(
            self.gestor, args, nombre=self.nombre
        )
        if combate is not None:
            self._mutar(self.gestor).combate(args["campaña_id"], combate, eventos)
        return resultado


def _calcular_terminar(
    gestor: GestorCombateNarrativo, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, CombateNarrativo | None, list[Evento], dict[str, Any] | None]:
    """Cálculo PURO de `combate.terminar` (PLAN; no escribe)."""
    campaña_id = args.get("campaña_id")
    combate, err = _cargar_combate(gestor, campaña_id, args.get("combate_id"))
    if err:
        return err, None, [], None
    assert combate is not None

    combate_actualizado = combate.model_copy(update={"estado": "terminado"})
    resultado = args.get("resultado")
    motivo = args.get("motivo")
    evento = _evento(
        nombre,
        "combate_terminado",
        combate.id,
        motivo,
        {
            "campaña_id": campaña_id,
            "combate_id": combate.id,
            "resultado": resultado,
            "motivo": motivo,
        },
    )
    salida = ResultadoHerramienta(
        ok=True, datos={"combate": combate_actualizado.model_dump(mode="json")}
    )
    # `limpiar` como referencia: el conmutador solo la aplica si el combate activo
    # **es** este combate, y en la reparación se replaya condicionada al `combate_id`.
    referencia = {"accion": "limpiar", "combate_id": combate.id}
    return salida, combate_actualizado, [evento], referencia


class _ToolTerminar(_ToolCombateBase):
    nombre = "combate.terminar"
    descripcion = (
        "Marca un combate como terminado y libera el combate activo de la campaña. "
        "No otorga XP automáticamente (usa hp_xp.otorgar_xp aparte)."
    )
    modifica = ["combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "resultado": {"type": "string"},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "combate_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, combate, eventos, referencia = _calcular_terminar(
            self.gestor, args, nombre=self.nombre
        )
        if combate is not None:
            self._mutar(self.gestor).combate(
                args["campaña_id"], combate, eventos, referencia=referencia
            )
        return resultado


def _calcular_tirar_iniciativa(
    gestor: GestorCombateNarrativo, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, CombateNarrativo | None, list[Evento], dict[str, Any] | None]:
    """Cálculo PURO de `combate.tirar_iniciativa` (PLAN; RNG se consume aquí)."""
    campaña_id = args.get("campaña_id")
    combate, err = _cargar_combate(gestor, campaña_id, args.get("combate_id"))
    if err:
        return err, None, [], None
    assert combate is not None

    personaje = args.get("personaje")
    if not isinstance(personaje, dict) or not personaje.get("id"):
        return ResultadoHerramienta(ok=False, errores=["falta 'personaje.id'"]), None, [], None
    personaje_id = personaje["id"]
    if personaje_id != combate.personaje_id:
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[
                    f"'personaje.id' ({personaje_id!r}) no coincide con el personaje del "
                    f"combate ({combate.personaje_id!r})"
                ],
            ),
            None,
            [],
            None,
        )
    mod_pj, error_mod = _validar_mod_destreza(personaje.get("mod_destreza"))
    if error_mod:
        return ResultadoHerramienta(ok=False, errores=[error_mod]), None, [], None
    assert mod_pj is not None

    overrides_raw = args.get("enemigos", [])
    overrides: dict[str, Any] = {}
    for o in overrides_raw:
        if not isinstance(o, dict) or not o.get("id"):
            return (
                ResultadoHerramienta(
                    ok=False, errores=["cada entrada de 'enemigos' requiere 'id'"]
                ),
                None,
                [],
                None,
            )
        overrides[o["id"]] = o

    semilla = args.get("semilla")
    idx_semilla = 0

    iniciativa_pj = _tirar_d20(mod_pj, _semilla_participante(semilla, idx_semilla))
    idx_semilla += 1
    entradas = [
        EntradaIniciativa(
            participante_id=personaje_id,
            nombre=personaje.get("nombre", str(personaje_id)),
            tipo="personaje",
            iniciativa=iniciativa_pj,
            es_personaje=True,
        )
    ]

    nuevos_enemigos = []
    for enemigo in combate.enemigos:
        override = overrides.get(enemigo.id)
        if override is not None and "mod_destreza" in override:
            mod_en, error_mod_en = _validar_mod_destreza(override["mod_destreza"])
            if error_mod_en:
                return ResultadoHerramienta(ok=False, errores=[error_mod_en]), None, [], None
        else:
            mod_en = enemigo.mod_destreza if enemigo.mod_destreza is not None else 0
        assert mod_en is not None

        iniciativa_en = _tirar_d20(mod_en, _semilla_participante(semilla, idx_semilla))
        idx_semilla += 1

        nuevos_enemigos.append(
            enemigo.model_copy(update={"mod_destreza": mod_en, "iniciativa": iniciativa_en})
        )
        entradas.append(
            EntradaIniciativa(
                participante_id=enemigo.id,
                nombre=enemigo.nombre,
                tipo="enemigo",
                iniciativa=iniciativa_en,
                es_personaje=False,
            )
        )

    entradas.sort(key=_orden_iniciativa_orden)

    combate_actualizado = combate.model_copy(
        update={
            "enemigos": nuevos_enemigos,
            "orden_iniciativa": entradas,
            "indice_turno_actual": 0,
            "ronda": 1,
        }
    )
    evento = _evento(
        nombre,
        "iniciativa_tirada",
        combate.id,
        None,
        {
            "campaña_id": campaña_id,
            "combate_id": combate.id,
            "orden_iniciativa": [e.model_dump(mode="json") for e in entradas],
            "ronda": 1,
        },
    )
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            "combate_id": combate.id,
            "orden_iniciativa": [e.model_dump(mode="json") for e in entradas],
            "indice_turno_actual": 0,
            "ronda": 1,
            "combate": combate_actualizado.model_dump(mode="json"),
        },
    )
    return resultado, combate_actualizado, [evento], None


class _ToolTirarIniciativa(_ToolCombateBase):
    nombre = "combate.tirar_iniciativa"
    descripcion = (
        "Tira iniciativa clásica (1d20 + mod. Destreza) para el personaje y, automáticamente, "
        "para cada enemigo del combate (D-COMBATE-01/02). Guarda el orden, pone ronda=1 e "
        "indice_turno_actual=0. No implementa sorpresa."
    )
    modifica = ["combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "personaje": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "nombre": {"type": "string"},
                    "mod_destreza": {"type": "integer", "minimum": -10, "maximum": 10},
                },
                "required": ["id"],
                "additionalProperties": False,
            },
            "enemigos": {
                "type": "array",
                "description": "Modificadores de Destreza por enemigo_id; si falta, se usa 0.",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "mod_destreza": {"type": "integer", "minimum": -10, "maximum": 10},
                    },
                    "required": ["id"],
                    "additionalProperties": False,
                },
            },
            "semilla": {
                "type": "integer",
                "description": "Semilla opcional para tiradas reproducibles (tests/depuración).",
            },
        },
        "required": ["campaña_id", "combate_id", "personaje"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, combate, eventos, _referencia = _calcular_tirar_iniciativa(
            self.gestor, args, nombre=self.nombre
        )
        if combate is not None:
            self._mutar(self.gestor).combate(args["campaña_id"], combate, eventos)
        return resultado


class _ToolTurnoActual(_ToolCombateBase):
    nombre = "combate.turno_actual"
    descripcion = (
        "Consulta la entrada actual del orden de iniciativa y la ronda. "
        "No modifica nada ni registra evento."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
        },
        "required": ["campaña_id", "combate_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id = args.get("campaña_id")
        combate, err = self._cargar(campaña_id, args.get("combate_id"))
        if err:
            return err
        assert combate is not None

        if not combate.orden_iniciativa:
            return ResultadoHerramienta(
                ok=False, errores=[f"no se ha tirado iniciativa en {combate.id!r}"]
            )
        entrada = combate.orden_iniciativa[combate.indice_turno_actual]
        return ResultadoHerramienta(
            ok=True,
            datos={
                "combate_id": combate.id,
                "turno_actual": entrada.model_dump(mode="json"),
                "indice_turno_actual": combate.indice_turno_actual,
                "ronda": combate.ronda,
            },
        )


def _calcular_avanzar_turno(
    gestor: GestorCombateNarrativo, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, CombateNarrativo | None, list[Evento], dict[str, Any] | None]:
    """Cálculo PURO de `combate.avanzar_turno` (PLAN; no escribe)."""
    campaña_id = args.get("campaña_id")
    combate, err = _cargar_combate(gestor, campaña_id, args.get("combate_id"))
    if err:
        return err, None, [], None
    assert combate is not None

    if not combate.orden_iniciativa:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"no se ha tirado iniciativa en {combate.id!r}"]
            ),
            None,
            [],
            None,
        )

    entrada_anterior = combate.orden_iniciativa[combate.indice_turno_actual]
    total_entradas = len(combate.orden_iniciativa)
    nuevo_indice = combate.indice_turno_actual
    nueva_ronda = combate.ronda
    entrada_actual = entrada_anterior
    saltados: list[str] = []
    # F6.5-D: avanza al menos una vez, y sigue saltando enemigos derrotados
    # (nunca personajes) hasta encontrar uno activo o agotar la vuelta
    # completa al orden de iniciativa (todos los enemigos derrotados).
    for _ in range(total_entradas):
        nuevo_indice += 1
        if nuevo_indice >= total_entradas:
            nuevo_indice = 0
            nueva_ronda += 1
        entrada_actual = combate.orden_iniciativa[nuevo_indice]
        if not _entrada_es_enemigo_derrotado(combate, entrada_actual):
            break
        saltados.append(entrada_actual.participante_id)

    combate_actualizado = combate.model_copy(
        update={"indice_turno_actual": nuevo_indice, "ronda": nueva_ronda}
    )
    motivo = args.get("motivo")
    evento = _evento(
        nombre,
        "turno_avanzado",
        entrada_actual.participante_id,
        motivo,
        {
            "campaña_id": campaña_id,
            "combate_id": combate.id,
            "turno_anterior": entrada_anterior.participante_id,
            "turno_actual": entrada_actual.participante_id,
            "ronda": nueva_ronda,
            "motivo": motivo,
            "enemigos_derrotados_saltados": saltados,
        },
    )
    todos_derrotados = _todos_los_enemigos_derrotados(combate_actualizado)
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            "combate_id": combate.id,
            "turno_actual": entrada_actual.model_dump(mode="json"),
            "indice_turno_actual": nuevo_indice,
            "ronda": nueva_ronda,
            "enemigos_derrotados_saltados": saltados,
            "todos_los_enemigos_derrotados": todos_derrotados,
            "deberia_terminar_combate": todos_derrotados,
            "combate": combate_actualizado.model_dump(mode="json"),
        },
    )
    return resultado, combate_actualizado, [evento], None


class _ToolAvanzarTurno(_ToolCombateBase):
    nombre = "combate.avanzar_turno"
    descripcion = (
        "Avanza al siguiente turno del orden de iniciativa, saltando enemigos derrotados. Si "
        "llega al final, vuelve al primero y aumenta la ronda. Registra evento turno_avanzado."
    )
    modifica = ["combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "combate_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, combate, eventos, _referencia = _calcular_avanzar_turno(
            self.gestor, args, nombre=self.nombre
        )
        if combate is not None:
            self._mutar(self.gestor).combate(args["campaña_id"], combate, eventos)
        return resultado


def _resolver_arma_atacante(
    gestor_estado: GestorEstado | None,
    campaña_id: str | None,
    atacante_id: str,
    arma_id: str | None,
) -> tuple[FuenteAtaque | None, ResultadoHerramienta | None]:
    """Deriva la fuente de ataque desde la ficha del atacante (D-COMBATE-08).

    Si ``arma_id`` se solicita explícitamente, exige encontrarla en la ficha.
    Si se omite, intenta resolver el arma equipada y devuelve ``(None, None)``
    cuando no hay ficha o no hay arma equipada (compatibilidad legacy).
    """
    if gestor_estado is None or not campaña_id:
        if arma_id is not None:
            return None, ResultadoHerramienta(
                ok=False, errores=["no se puede resolver 'arma_id' sin gestor de estado"]
            )
        return None, None
    if not gestor_estado.existe_campaña(campaña_id):
        if arma_id is not None:
            return None, ResultadoHerramienta(
                ok=False, errores=[f"campaña no existe: {campaña_id!r}"]
            )
        return None, None
    try:
        ficha = gestor_estado.cargar_ficha(campaña_id, atacante_id)
    except (ErrorEstadoNoEncontrado, ErrorEstado):
        if arma_id is not None:
            return None, ResultadoHerramienta(
                ok=False, errores=[f"ficha no existe para atacante: {atacante_id!r}"]
            )
        return None, None
    try:
        fuente = resolver_fuente_ataque(
            ficha, arma_id=arma_id, catalogo_objetos=catalogo_objetos_srd()
        )
        return fuente, None
    except ErrorReglasEquipo as e:
        if arma_id is None and e.codigo == "SIN_ARMA_EQUIPADA":
            return None, None
        return None, ResultadoHerramienta(ok=False, errores=[str(e)])


def _calcular_atacar_enemigo(
    gestor: GestorCombateNarrativo,
    args: dict[str, Any],
    *,
    nombre: str,
    gestor_estado: GestorEstado | None = None,
) -> tuple[ResultadoHerramienta, CombateNarrativo | None, list[Evento], dict[str, Any] | None]:
    """Cálculo PURO de `combate.atacar_enemigo` (PLAN; RNG se consume aquí).

    Un **fallo** (pifia o CA no superada) no muta el combate: devuelve `combate=None`
    con el resultado `ok=True`, igual que la tool no llama al conmutador en ese caso.
    """
    campaña_id = args.get("campaña_id")
    combate, err = _cargar_combate(gestor, campaña_id, args.get("combate_id"))
    if err:
        return err, None, [], None
    assert combate is not None

    atacante_id = args.get("atacante_id")
    enemigo_id = args.get("enemigo_id")
    if not atacante_id or not enemigo_id:
        return (
            ResultadoHerramienta(ok=False, errores=["faltan 'atacante_id' y/o 'enemigo_id'"]),
            None,
            [],
            None,
        )

    enemigo = next((e for e in combate.enemigos if e.id == enemigo_id), None)
    if enemigo is None:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"enemigo no existe en este combate: {enemigo_id!r}"]
            ),
            None,
            [],
            None,
        )

    # F6.5.2c: avisos no bloqueantes para ataques fuera del flujo normal.
    avisos: list[str] = []

    if not combate.orden_iniciativa:
        avisos.append("no se ha tirado iniciativa")
    elif combate.orden_iniciativa:
        entrada_actual = combate.orden_iniciativa[
            combate.indice_turno_actual % len(combate.orden_iniciativa)
        ]
        if entrada_actual.participante_id != atacante_id:
            avisos.append(
                f"el atacante '{atacante_id}' no coincide con el turno actual "
                f"'{entrada_actual.participante_id}'"
            )

    if _enemigo_derrotado(enemigo):
        avisos.append(f"el enemigo objetivo '{enemigo_id}' ya está derrotado")

    if _todos_los_enemigos_derrotados(combate):
        avisos.append("todos los enemigos están derrotados; debería terminar el combate")

    arma_id_arg = args.get("arma_id")
    if arma_id_arg is not None and (not isinstance(arma_id_arg, str) or not arma_id_arg.strip()):
        return (
            ResultadoHerramienta(ok=False, errores=["'arma_id' debe ser una cadena no vacía"]),
            None,
            [],
            None,
        )

    fuente, error_arma = _resolver_arma_atacante(
        gestor_estado, campaña_id, atacante_id, arma_id_arg
    )
    if error_arma:
        return error_arma, None, [], None

    modificador_arg = args.get("modificador_ataque")
    if modificador_arg is None and fuente is not None:
        modificador_arg = fuente.modificador_ataque
    modificador, error_mod = _validar_modificador_ataque(modificador_arg)
    if error_mod:
        return ResultadoHerramienta(ok=False, errores=[error_mod]), None, [], None
    assert modificador is not None

    modo_tirada, error_modo = _validar_modo_tirada(args.get("modo_tirada"))
    if error_modo:
        return ResultadoHerramienta(ok=False, errores=[error_modo]), None, [], None
    assert modo_tirada is not None

    mod_situacional, error_sit = _validar_modificador_situacional(
        args.get("modificador_situacional")
    )
    if error_sit:
        return ResultadoHerramienta(ok=False, errores=[error_sit]), None, [], None
    assert mod_situacional is not None

    dano_expr = fuente.dano if fuente is not None else args.get("dano")
    if not isinstance(dano_expr, str) or not dano_expr.strip():
        return (
            ResultadoHerramienta(
                ok=False, errores=["'dano' debe ser una expresión de dados no vacía (ej. '1d8+3')"]
            ),
            None,
            [],
            None,
        )

    tipo_dano = fuente.tipo_dano if fuente is not None else args.get("tipo_dano")
    motivo = args.get("motivo")
    motivo_modificador = args.get("motivo_modificador")
    ataque, error_dado = _resolver_ataque(
        atacante_id=atacante_id,
        objetivo_id=enemigo_id,
        modo_tirada=modo_tirada,
        modificador_ataque=modificador,
        modificador_situacional=mod_situacional,
        ca_objetivo=enemigo.ca,
        dano_expr=dano_expr,
        tipo_dano=tipo_dano,
        motivo=motivo,
        motivo_modificador=motivo_modificador,
        semilla=args.get("semilla"),
    )
    if error_dado:
        return error_dado, None, [], None
    assert ataque is not None

    hp_antes = enemigo.hp_actual
    hp_despues = hp_antes
    nuevo_estado = enemigo.estado
    combate_actualizado = combate
    eventos: list[Evento] = []
    # DM-18g: para golpear cuerpo a cuerpo hay que haber cerrado la distancia, acierte o no.
    cierra_distancia = enemigo.distancia == "media" and not (fuente and fuente.a_distancia)
    cambios_enemigo: dict[str, Any] = {"distancia": "corta"} if cierra_distancia else {}
    datos_distancia = (
        {"distancia_anterior": enemigo.distancia, "distancia": "corta"} if cierra_distancia else {}
    )
    if ataque.impacta:
        hp_despues = max(0, hp_antes - ataque.dano)
        nuevo_estado = _estado_tras_daño(hp_despues, enemigo.hp_max)
        cambios_enemigo.update(hp_actual=hp_despues, estado=nuevo_estado)
    if cambios_enemigo:
        enemigo_actualizado = enemigo.model_copy(update=cambios_enemigo)
        nuevos_enemigos = [
            enemigo_actualizado if e.id == enemigo_id else e for e in combate.enemigos
        ]
        combate_actualizado = combate.model_copy(update={"enemigos": nuevos_enemigos})
    if ataque.impacta:
        eventos = [
            _evento(
                nombre,
                "ataque_enemigo_resuelto",
                enemigo_id,
                motivo,
                {
                    "campaña_id": campaña_id,
                    "combate_id": combate.id,
                    "atacante_id": atacante_id,
                    "objetivo_id": enemigo_id,
                    "modo_tirada": ataque.modo_tirada,
                    "tiradas_d20": ataque.tiradas_d20,
                    "tirada_d20": ataque.tirada_d20,
                    "modificador_ataque": modificador,
                    "modificador_situacional": mod_situacional,
                    "total_ataque": ataque.total_ataque,
                    "ca_objetivo": enemigo.ca,
                    "impacta": ataque.impacta,
                    "critico": ataque.critico,
                    "pifia": ataque.pifia,
                    "dano": ataque.dano,
                    "tipo_dano": tipo_dano,
                    "hp_antes": hp_antes,
                    "hp_despues": hp_despues,
                    "motivo": motivo,
                    "motivo_modificador": motivo_modificador,
                    **datos_distancia,
                },
            )
        ]
    elif cierra_distancia:
        eventos = [
            _evento(
                nombre,
                "distancia_enemigo_actualizada",
                enemigo_id,
                motivo,
                {"campaña_id": campaña_id, "combate_id": combate.id, **datos_distancia},
            )
        ]
    todos_derrotados = _todos_los_enemigos_derrotados(combate_actualizado)
    if todos_derrotados and not any("todos los enemigos están derrotados" in a for a in avisos):
        avisos.append("todos los enemigos están derrotados; debería terminar el combate")
    datos_resultado: dict[str, Any] = {
        "combate_id": combate.id,
        "atacante_id": atacante_id,
        "enemigo_id": enemigo_id,
        "modo_tirada": ataque.modo_tirada,
        "tiradas_d20": ataque.tiradas_d20,
        "tirada_d20": ataque.tirada_d20,
        "modificador_ataque": modificador,
        "modificador_situacional": mod_situacional,
        "total_ataque": ataque.total_ataque,
        "ca_objetivo": enemigo.ca,
        "impacta": ataque.impacta,
        "critico": ataque.critico,
        "pifia": ataque.pifia,
        "dano": ataque.dano,
        **ataque.desglose_dano(),
        "tipo_dano": tipo_dano,
        "hp_antes": hp_antes,
        "hp_despues": hp_despues,
        "estado": nuevo_estado,
        "motivo_modificador": motivo_modificador,
        "todos_los_enemigos_derrotados": todos_derrotados,
        "deberia_terminar_combate": todos_derrotados,
        "avisos": avisos,
        "combate": combate_actualizado.model_dump(mode="json"),
    }
    if fuente is not None:
        datos_resultado["arma_id"] = fuente.objeto_id
        datos_resultado["arma_nombre"] = fuente.nombre
    atacante_nombre = next(
        (e.nombre for e in combate.orden_iniciativa if e.participante_id == atacante_id), None
    )
    if atacante_nombre is not None:
        datos_resultado["atacante_nombre"] = atacante_nombre
    resultado = ResultadoHerramienta(ok=True, datos=datos_resultado)
    return resultado, combate_actualizado if eventos else None, eventos, None


class _ToolAtacarEnemigo(_ToolCombateBase):
    nombre = "combate.atacar_enemigo"
    descripcion = (
        "Resuelve un ataque contra un enemigo: 1d20 (o 2d20 con ventaja/desventaja) + "
        "modificador_ataque + modificador_situacional contra su CA. Natural 1 (sobre la tirada "
        "elegida) falla siempre (pifia); natural 20 impacta siempre (crítico, daño duplicado). "
        "Si el atacante tiene arma equipada (o se indica arma_id), deriva daño, tipo_dano y "
        "modificador desde su ficha. Si impacta, aplica daño al enemigo. Un ataque cuerpo a "
        "cuerpo contra un enemigo a distancia media lo deja en corta. No avanza turno."
    )
    modifica = ["combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "atacante_id": {"type": "string"},
            "enemigo_id": {"type": "string"},
            "arma_id": {
                "type": "string",
                "description": "ID del arma a usar (opcional; deduce el arma equipada si se omite).",
            },
            "modificador_ataque": {"type": "integer"},
            "dano": {"type": "string", "description": "Expresión de dados, ej. '1d8+3'."},
            "tipo_dano": {"type": "string"},
            "motivo": {"type": "string"},
            "modo_tirada": {
                "type": "string",
                "enum": list(_MODOS_TIRADA),
                "default": "normal",
                "description": "normal (1d20), ventaja o desventaja (2d20, mayor/menor).",
            },
            "modificador_situacional": {
                "type": "integer",
                "minimum": -10,
                "maximum": 10,
                "default": 0,
                "description": "Bonificador/penalizador narrativo simple.",
            },
            "motivo_modificador": {
                "type": "string",
                "description": "Motivo narrativo del modo_tirada/modificador_situacional.",
            },
            "semilla": {
                "type": "integer",
                "description": "Semilla opcional para tiradas reproducibles (tests/depuración).",
            },
        },
        "required": [
            "campaña_id",
            "combate_id",
            "atacante_id",
            "enemigo_id",
        ],
        "additionalProperties": False,
    }

    def __init__(
        self,
        gestor: GestorCombateNarrativo,
        registro_eventos: RegistroEventosEstado,
        transiciones: GestorTransiciones | None = None,
        *,
        gestor_estado: GestorEstado | None = None,
    ) -> None:
        super().__init__(gestor, registro_eventos, transiciones)
        self._gestor_estado = gestor_estado

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, combate, eventos, _referencia = _calcular_atacar_enemigo(
            self.gestor,
            args,
            nombre=self.nombre,
            gestor_estado=self._gestor_estado,
        )
        if combate is not None:
            self._mutar(self.gestor).combate(args["campaña_id"], combate, eventos)
        return resultado


def _calcular_atacar_personaje(
    gestor: GestorCombateNarrativo,
    gestor_estado: GestorEstado,
    args: dict[str, Any],
    *,
    nombre: str,
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo PURO de `combate.atacar_personaje` (PLAN; RNG se consume aquí).

    Devuelve `(resultado, ficha_candidata | None, eventos)`. Un impacto muta la `Ficha`
    (candidata != None) con el evento dentro de su transición; un fallo NO muta estado y
    devuelve solo el evento (event-only), igual que la tool usa `registrar_evento`.
    """
    campaña_id = args.get("campaña_id")
    combate, err = _cargar_combate(gestor, campaña_id, args.get("combate_id"))
    if err:
        return err, None, []
    assert combate is not None

    enemigo_id = args.get("enemigo_id")
    personaje_id = args.get("personaje_id")
    if not enemigo_id or not personaje_id:
        return (
            ResultadoHerramienta(ok=False, errores=["faltan 'enemigo_id' y/o 'personaje_id'"]),
            None,
            [],
        )

    enemigo = next((e for e in combate.enemigos if e.id == enemigo_id), None)
    if enemigo is None:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"enemigo no existe en este combate: {enemigo_id!r}"]
            ),
            None,
            [],
        )
    if personaje_id != combate.personaje_id:
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[
                    f"'personaje_id' ({personaje_id!r}) no coincide con el personaje del "
                    f"combate ({combate.personaje_id!r})"
                ],
            ),
            None,
            [],
        )

    # F6.5.3a: avisos no bloqueantes para ataques fuera del flujo normal.
    avisos: list[str] = []

    if not combate.orden_iniciativa:
        avisos.append("no se ha tirado iniciativa")
    elif combate.orden_iniciativa:
        entrada_actual = combate.orden_iniciativa[
            combate.indice_turno_actual % len(combate.orden_iniciativa)
        ]
        if entrada_actual.participante_id != enemigo_id:
            avisos.append(
                f"el atacante '{enemigo_id}' no coincide con el turno actual "
                f"'{entrada_actual.participante_id}'"
            )

    campana_id_str = str(campaña_id)
    if not gestor_estado.existe_campaña(campana_id_str):
        return (
            ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"]),
            None,
            [],
        )
    try:
        ficha = gestor_estado.cargar_ficha(campana_id_str, personaje_id)
    except ErrorEstadoNoEncontrado:
        return (
            ResultadoHerramienta(ok=False, errores=[f"ficha no existe: {personaje_id!r}"]),
            None,
            [],
        )
    except ErrorEstado as e:
        return ResultadoHerramienta(ok=False, errores=[f"ficha inválida: {e}"]), None, []

    modificador, error_mod = _validar_modificador_ataque(args.get("modificador_ataque"))
    if error_mod:
        return ResultadoHerramienta(ok=False, errores=[error_mod]), None, []
    assert modificador is not None

    modo_tirada, error_modo = _validar_modo_tirada(args.get("modo_tirada"))
    if error_modo:
        return ResultadoHerramienta(ok=False, errores=[error_modo]), None, []
    assert modo_tirada is not None

    mod_situacional, error_sit = _validar_modificador_situacional(
        args.get("modificador_situacional")
    )
    if error_sit:
        return ResultadoHerramienta(ok=False, errores=[error_sit]), None, []
    assert mod_situacional is not None

    dano_expr = args.get("dano")
    if not isinstance(dano_expr, str) or not dano_expr.strip():
        return (
            ResultadoHerramienta(
                ok=False, errores=["'dano' debe ser una expresión de dados no vacía (ej. '1d6+2')"]
            ),
            None,
            [],
        )

    tipo_dano = args.get("tipo_dano")
    motivo = args.get("motivo")
    motivo_modificador = args.get("motivo_modificador")
    ataque, error_dado = _resolver_ataque(
        atacante_id=enemigo_id,
        objetivo_id=personaje_id,
        modo_tirada=modo_tirada,
        modificador_ataque=modificador,
        modificador_situacional=mod_situacional,
        ca_objetivo=ficha.ca,
        dano_expr=dano_expr,
        tipo_dano=tipo_dano,
        motivo=motivo,
        motivo_modificador=motivo_modificador,
        semilla=args.get("semilla"),
    )
    if error_dado:
        return error_dado, None, []
    assert ataque is not None

    hp_antes = ficha.hp_actual
    hp_despues = hp_antes
    ficha_actualizada: Ficha | None = None
    if ataque.impacta:
        hp_despues = max(0, hp_antes - ataque.dano)
        ficha_actualizada = Ficha.model_validate({**ficha.model_dump(), "hp_actual": hp_despues})

    evento = _evento(
        nombre,
        "ataque_personaje_resuelto",
        personaje_id,
        motivo,
        {
            "campaña_id": campaña_id,
            "combate_id": combate.id,
            "atacante_id": enemigo_id,
            "objetivo_id": personaje_id,
            "modo_tirada": ataque.modo_tirada,
            "tiradas_d20": ataque.tiradas_d20,
            "tirada_d20": ataque.tirada_d20,
            "modificador_ataque": modificador,
            "modificador_situacional": mod_situacional,
            "total_ataque": ataque.total_ataque,
            "ca_objetivo": ficha.ca,
            "impacta": ataque.impacta,
            "critico": ataque.critico,
            "pifia": ataque.pifia,
            "dano": ataque.dano,
            "tipo_dano": tipo_dano,
            "hp_antes": hp_antes,
            "hp_despues": hp_despues,
            "motivo": motivo,
            "motivo_modificador": motivo_modificador,
        },
    )
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            "combate_id": combate.id,
            "enemigo_id": enemigo_id,
            "personaje_id": personaje_id,
            "personaje_nombre": ficha.nombre,
            "modo_tirada": ataque.modo_tirada,
            "tiradas_d20": ataque.tiradas_d20,
            "tirada_d20": ataque.tirada_d20,
            "modificador_ataque": modificador,
            "modificador_situacional": mod_situacional,
            "total_ataque": ataque.total_ataque,
            "ca_objetivo": ficha.ca,
            "impacta": ataque.impacta,
            "critico": ataque.critico,
            "pifia": ataque.pifia,
            "dano": ataque.dano,
            **ataque.desglose_dano(),
            "tipo_dano": tipo_dano,
            "hp_antes": hp_antes,
            "hp_despues": hp_despues,
            "estado_vital": estado_vital(
                hp_despues, ficha.hp_max, 0, 0, getattr(ficha, "estabilizado", False)
            ),
            "motivo_modificador": motivo_modificador,
            "avisos": avisos,
        },
    )
    return resultado, ficha_actualizada, [evento]


class _ToolAtacarPersonaje(_ToolCombateBase):
    nombre = "combate.atacar_personaje"
    descripcion = (
        "Resuelve un ataque de un enemigo contra el personaje jugador: 1d20 (o 2d20 con "
        "ventaja/desventaja) + modificador_ataque + modificador_situacional contra ficha.ca. "
        "Natural 1 (sobre la tirada elegida) falla siempre (pifia); natural 20 impacta siempre "
        "(crítico, daño duplicado). Si impacta, aplica daño directamente a la Ficha (no llama a "
        "hp_xp.aplicar_daño, para no duplicar evento). No avanza turno."
    )
    modifica = ["combate", "ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "enemigo_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "modificador_ataque": {"type": "integer"},
            "dano": {"type": "string", "description": "Expresión de dados, ej. '1d6+2'."},
            "tipo_dano": {"type": "string"},
            "motivo": {"type": "string"},
            "modo_tirada": {
                "type": "string",
                "enum": list(_MODOS_TIRADA),
                "default": "normal",
                "description": "normal (1d20), ventaja o desventaja (2d20, mayor/menor).",
            },
            "modificador_situacional": {
                "type": "integer",
                "minimum": -10,
                "maximum": 10,
                "default": 0,
                "description": "Bonificador/penalizador narrativo simple.",
            },
            "motivo_modificador": {
                "type": "string",
                "description": "Motivo narrativo del modo_tirada/modificador_situacional.",
            },
            "semilla": {
                "type": "integer",
                "description": "Semilla opcional para tiradas reproducibles (tests/depuración).",
            },
        },
        "required": [
            "campaña_id",
            "combate_id",
            "enemigo_id",
            "personaje_id",
            "modificador_ataque",
            "dano",
        ],
        "additionalProperties": False,
    }

    # Unico sitio donde existe un `GestorEstado`: es la unica tool de combate que
    # escribe una `Ficha`, y por eso el atributo se declara aqui y no en la base
    # (`_ToolCombateBase` lo dejaria visible para once tools que no lo reciben).
    # Va al `MutadorCombate` como gestor de fichas y al `MutadorFicha` como dueno de
    # `fichas/*.json`: el mismo objeto en los dos, porque las dos escrituras de un
    # mismo ataque tienen que pasar por el mismo escritor o el evento no describiria
    # la ficha que quedo en disco.
    def __init__(
        self,
        gestor: GestorCombateNarrativo,
        registro_eventos: RegistroEventosEstado,
        gestor_estado: GestorEstado,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        super().__init__(gestor, registro_eventos, transiciones)
        self.gestor_estado = gestor_estado

    def _mutar_ficha(self) -> MutadorFicha:
        """Adaptador de ficha: el unico sitio donde hay un `GestorEstado` que pasar.

        Vive en esta clase y no en `_ToolCombateBase` porque `gestor_estado` solo se
        asigna aqui; declararlo en la base lo daria disponible para las otras doce
        tools, que nunca lo reciben, y convertia un `AttributeError` honesto en un
        atributo que mypy cree garantizado y runtime no. Reutiliza el mismo
        conmutador: con dos conmutadores en la misma llamada, el paso 0 de uno no
        veria el pendiente abierto por el otro y la campana tendria dos transiciones
        concurrentes sobre el mismo evento (I-8).
        """
        return MutadorFicha(self.gestor_estado, self.eventos, transiciones=self._conmutador)

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, ficha_actualizada, eventos = _calcular_atacar_personaje(
            self.gestor, self.gestor_estado, args, nombre=self.nombre
        )
        if ficha_actualizada is not None and eventos:
            self._mutar_ficha().ficha(args["campaña_id"], ficha_actualizada, eventos)
        elif eventos:
            self._mutar(self.gestor_estado).registrar_evento(args["campaña_id"], eventos[0])
        return resultado


def _calcular_registrar_accion_turno(
    gestor: GestorCombateNarrativo, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, CombateNarrativo | None, list[Evento], dict[str, Any] | None]:
    """Cálculo PURO de `combate.registrar_accion_turno` (PLAN; no escribe)."""
    campaña_id = args.get("campaña_id")
    combate, err = _cargar_combate(gestor, campaña_id, args.get("combate_id"))
    if err:
        return err, None, [], None
    assert combate is not None

    turno_participante_id = args.get("turno_participante_id")
    tipo = args.get("tipo")
    if not turno_participante_id or not tipo:
        return (
            ResultadoHerramienta(ok=False, errores=["faltan 'turno_participante_id' y/o 'tipo'"]),
            None,
            [],
            None,
        )

    descripcion = args.get("descripcion", "")
    consumida = args.get("consumida", False)
    if not isinstance(consumida, bool):
        return (
            ResultadoHerramienta(ok=False, errores=["'consumida' debe ser booleano"]),
            None,
            [],
            None,
        )

    try:
        accion = AccionTurno(
            id=_generar_id_accion(),
            turno_participante_id=turno_participante_id,
            tipo=tipo,
            descripcion=descripcion,
            consumida=consumida,
        )
    except ValidationError as e:
        return ResultadoHerramienta(ok=False, errores=_errores_validacion(e)), None, [], None

    aviso = None
    if combate.orden_iniciativa:
        entrada_actual = combate.orden_iniciativa[combate.indice_turno_actual]
        if entrada_actual.participante_id != turno_participante_id:
            aviso = (
                f"'turno_participante_id' ({turno_participante_id!r}) no coincide con el "
                f"turno actual ({entrada_actual.participante_id!r}); se registra igualmente"
            )

    cambios: dict[str, Any] = {"acciones_turno": [*combate.acciones_turno, accion]}
    datos_distancia: dict[str, Any] = {}
    distancia = args.get("distancia")
    if distancia is not None:
        enemigo = next((e for e in combate.enemigos if e.id == turno_participante_id), None)
        if enemigo is None or distancia not in get_args(Distancia):
            return (
                ResultadoHerramienta(
                    ok=False,
                    errores=["'distancia' exige un enemigo del combate y un valor válido"],
                ),
                None,
                [],
                None,
            )
        cambios["enemigos"] = [
            e.model_copy(update={"distancia": distancia}) if e.id == enemigo.id else e
            for e in combate.enemigos
        ]
        datos_distancia = {"distancia_anterior": enemigo.distancia, "distancia": distancia}
    combate_actualizado = combate.model_copy(update=cambios)
    evento = _evento(
        nombre,
        "accion_turno_registrada",
        turno_participante_id,
        None,
        {
            "campaña_id": campaña_id,
            "combate_id": combate.id,
            "turno_participante_id": turno_participante_id,
            "tipo": tipo,
            "descripcion": descripcion,
            "consumida": consumida,
            **datos_distancia,
        },
    )
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            "combate_id": combate.id,
            "accion": accion.model_dump(mode="json"),
            "aviso": aviso,
            "combate": combate_actualizado.model_dump(mode="json"),
        },
    )
    return resultado, combate_actualizado, [evento], None


class _ToolRegistrarAccionTurno(_ToolCombateBase):
    nombre = "combate.registrar_accion_turno"
    descripcion = (
        "Registra una acción narrativa de un participante en su turno (sin validar economía "
        "de acción/acción adicional/reacción/movimiento). No avanza turno por sí sola."
    )
    modifica = ["combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "turno_participante_id": {"type": "string"},
            "tipo": {
                "type": "string",
                "description": (
                    "Texto libre; sugeridos: accion, movimiento, accion_adicional, reaccion, "
                    "interaccion, narrativa."
                ),
            },
            "descripcion": {"type": "string"},
            "consumida": {"type": "boolean", "default": False},
            "distancia": {
                "type": "string",
                "enum": list(get_args(Distancia)),
                "description": "Nueva distancia del enemigo que actúa, si se ha movido.",
            },
        },
        "required": ["campaña_id", "combate_id", "turno_participante_id", "tipo"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, combate, eventos, _referencia = _calcular_registrar_accion_turno(
            self.gestor, args, nombre=self.nombre
        )
        if combate is not None:
            self._mutar(self.gestor).combate(args["campaña_id"], combate, eventos)
        return resultado


def _calcular_proponer_reaccion(
    gestor: GestorCombateNarrativo, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, CombateNarrativo | None, list[Evento], dict[str, Any] | None]:
    """Cálculo PURO de `combate.proponer_reaccion` (PLAN; no escribe)."""
    campaña_id = args.get("campaña_id")
    combate, err = _cargar_combate(gestor, campaña_id, args.get("combate_id"))
    if err:
        return err, None, [], None
    assert combate is not None

    tipo = args.get("tipo")
    quien_reacciona_id = args.get("quien_reacciona_id")
    objetivo_id = args.get("objetivo_id")
    if not tipo or not quien_reacciona_id or not objetivo_id:
        return (
            ResultadoHerramienta(
                ok=False, errores=["faltan 'tipo', 'quien_reacciona_id' y/o 'objetivo_id'"]
            ),
            None,
            [],
            None,
        )

    turno_participante_id = (
        combate.orden_iniciativa[combate.indice_turno_actual].participante_id
        if combate.orden_iniciativa
        else None
    )
    motivo = args.get("motivo")

    try:
        propuesta = PropuestaReaccion(
            id=_generar_id_propuesta(),
            combate_id=combate.id,
            ronda=combate.ronda,
            turno_participante_id=turno_participante_id,
            tipo=tipo,
            quien_reacciona_id=quien_reacciona_id,
            objetivo_id=objetivo_id,
            descripcion=args.get("descripcion", ""),
            motivo=motivo,
        )
    except ValidationError as e:
        return ResultadoHerramienta(ok=False, errores=_errores_validacion(e)), None, [], None

    combate_actualizado = combate.model_copy(
        update={"propuestas_reaccion": [*combate.propuestas_reaccion, propuesta]}
    )
    evento = _evento(
        nombre,
        "reaccion_propuesta",
        objetivo_id,
        motivo,
        {
            "campaña_id": campaña_id,
            "combate_id": combate.id,
            "propuesta_id": propuesta.id,
            "tipo": tipo,
            "quien_reacciona_id": quien_reacciona_id,
            "objetivo_id": objetivo_id,
            "motivo": motivo,
            "estado": propuesta.estado,
        },
    )
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            "combate_id": combate.id,
            "propuesta": propuesta.model_dump(mode="json"),
            "combate": combate_actualizado.model_dump(mode="json"),
        },
    )
    return resultado, combate_actualizado, [evento], None


class _ToolProponerReaccion(_ToolCombateBase):
    nombre = "combate.proponer_reaccion"
    descripcion = (
        "Propone una reacción o ataque de oportunidad narrativo (D-COMBATE-04): crea una "
        "PropuestaReaccion en estado 'pendiente'. No tira dados ni aplica daño; solo propone."
    )
    modifica = ["combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "tipo": {
                "type": "string",
                "description": (
                    "Texto libre; sugeridos: ataque_oportunidad, reaccion, ventaja_narrativa, "
                    "desventaja_narrativa, flanqueo_narrativo, cobertura_narrativa."
                ),
            },
            "quien_reacciona_id": {"type": "string"},
            "objetivo_id": {"type": "string"},
            "descripcion": {"type": "string"},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "combate_id", "tipo", "quien_reacciona_id", "objetivo_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, combate, eventos, _referencia = _calcular_proponer_reaccion(
            self.gestor, args, nombre=self.nombre
        )
        if combate is not None:
            self._mutar(self.gestor).combate(args["campaña_id"], combate, eventos)
        return resultado


def _calcular_resolver_reaccion(
    gestor: GestorCombateNarrativo, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, CombateNarrativo | None, list[Evento], dict[str, Any] | None]:
    """Cálculo PURO de `combate.resolver_reaccion` (PLAN; no escribe)."""
    campaña_id = args.get("campaña_id")
    combate, err = _cargar_combate(gestor, campaña_id, args.get("combate_id"))
    if err:
        return err, None, [], None
    assert combate is not None

    propuesta_id = args.get("propuesta_id")
    decision = args.get("decision")
    if not propuesta_id:
        return ResultadoHerramienta(ok=False, errores=["falta 'propuesta_id'"]), None, [], None
    if decision not in _DECISION_A_ESTADO:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"'decision' debe ser una de {_DECISIONES_REACCION}"]
            ),
            None,
            [],
            None,
        )

    propuesta = next((p for p in combate.propuestas_reaccion if p.id == propuesta_id), None)
    if propuesta is None:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"propuesta no existe en este combate: {propuesta_id!r}"]
            ),
            None,
            [],
            None,
        )

    estado_anterior = propuesta.estado
    estado_nuevo, confirmada_nueva = _DECISION_A_ESTADO[decision]
    propuesta_actualizada = propuesta.model_copy(
        update={"estado": estado_nuevo, "confirmada": confirmada_nueva}
    )
    nuevas_propuestas = [
        propuesta_actualizada if p.id == propuesta_id else p for p in combate.propuestas_reaccion
    ]
    combate_actualizado = combate.model_copy(update={"propuestas_reaccion": nuevas_propuestas})
    motivo = args.get("motivo")
    evento = _evento(
        nombre,
        "reaccion_resuelta",
        propuesta.objetivo_id,
        motivo,
        {
            "campaña_id": campaña_id,
            "combate_id": combate.id,
            "propuesta_id": propuesta_id,
            "decision": decision,
            "estado_anterior": estado_anterior,
            "estado_nuevo": estado_nuevo,
            "motivo": motivo,
        },
    )
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            "combate_id": combate.id,
            "propuesta": propuesta_actualizada.model_dump(mode="json"),
            "combate": combate_actualizado.model_dump(mode="json"),
        },
    )
    return resultado, combate_actualizado, [evento], None


class _ToolResolverReaccion(_ToolCombateBase):
    nombre = "combate.resolver_reaccion"
    descripcion = (
        "Resuelve una PropuestaReaccion pendiente: confirmar/rechazar/caducar. No aplica el "
        "ataque/reacción por sí misma: para aplicarla de verdad hay que llamar explícitamente "
        "a combate.atacar_personaje/combate.atacar_enemigo (D-COMBATE-04)."
    )
    modifica = ["combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "propuesta_id": {"type": "string"},
            "decision": {"type": "string", "enum": list(_DECISIONES_REACCION)},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "combate_id", "propuesta_id", "decision"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, combate, eventos, _referencia = _calcular_resolver_reaccion(
            self.gestor, args, nombre=self.nombre
        )
        if combate is not None:
            self._mutar(self.gestor).combate(args["campaña_id"], combate, eventos)
        return resultado


class _ToolListarReacciones(_ToolCombateBase):
    nombre = "combate.listar_reacciones"
    descripcion = (
        "Lista las propuestas de reacción de un combate, opcionalmente filtradas por estado. "
        "No modifica nada ni registra evento."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "estado": {"type": "string", "enum": list(_ESTADOS_PROPUESTA)},
        },
        "required": ["campaña_id", "combate_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        campaña_id = args.get("campaña_id")
        combate, err = self._cargar(campaña_id, args.get("combate_id"))
        if err:
            return err
        assert combate is not None

        estado_filtro = args.get("estado")
        if estado_filtro is not None and estado_filtro not in _ESTADOS_PROPUESTA:
            return ResultadoHerramienta(
                ok=False, errores=[f"'estado' debe ser una de {_ESTADOS_PROPUESTA}"]
            )

        propuestas = combate.propuestas_reaccion
        if estado_filtro is not None:
            propuestas = [p for p in propuestas if p.estado == estado_filtro]

        return ResultadoHerramienta(
            ok=True,
            datos={
                "combate_id": combate.id,
                "propuestas": [p.model_dump(mode="json") for p in propuestas],
                "total": len(propuestas),
            },
        )


def _plan_combate(
    inv: Invocacion,
    ctx: ContextoPlanificacion,
    resultado: ResultadoHerramienta,
    combate: CombateNarrativo | None,
    eventos: list[Evento],
    referencia: dict[str, Any] | None,
    nombre: str,
) -> PlanInvocacion:
    """Ensambla el `PlanInvocacion` puro de una tool que muta el combate.

    `combate is None` con `resultado.ok` es un desenlace sin mutación (p. ej. un ataque
    que falla): plan `mutante=False`, cero efectos.
    """
    if not resultado.ok:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
        )
    if combate is None:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=True,
            datos=resultado.datos,
            errores=resultado.errores,
        )
    dominio = transicion_combate(
        inv.args_canonicos["campaña_id"],
        combate,
        tuple(eventos),
        nombre=nombre,
        referencia=referencia,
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


def planificar_iniciar(
    gestor: GestorCombateNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, combate, eventos, referencia = _calcular_iniciar(
        gestor, inv.args_canonicos, nombre="combate.iniciar"
    )
    return _plan_combate(inv, ctx, resultado, combate, eventos, referencia, "combate.iniciar")


def planificar_anadir_enemigo(
    gestor: GestorCombateNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, combate, eventos, referencia = _calcular_anadir_enemigo(
        gestor, inv.args_canonicos, nombre="combate.añadir_enemigo"
    )
    return _plan_combate(
        inv, ctx, resultado, combate, eventos, referencia, "combate.añadir_enemigo"
    )


def planificar_dano_enemigo(
    gestor: GestorCombateNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, combate, eventos, referencia = _calcular_dano_enemigo(
        gestor, inv.args_canonicos, nombre="combate.daño_enemigo"
    )
    return _plan_combate(inv, ctx, resultado, combate, eventos, referencia, "combate.daño_enemigo")


def planificar_terminar(
    gestor: GestorCombateNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, combate, eventos, referencia = _calcular_terminar(
        gestor, inv.args_canonicos, nombre="combate.terminar"
    )
    return _plan_combate(inv, ctx, resultado, combate, eventos, referencia, "combate.terminar")


def planificar_tirar_iniciativa(
    gestor: GestorCombateNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, combate, eventos, referencia = _calcular_tirar_iniciativa(
        gestor, inv.args_canonicos, nombre="combate.tirar_iniciativa"
    )
    return _plan_combate(
        inv, ctx, resultado, combate, eventos, referencia, "combate.tirar_iniciativa"
    )


def planificar_avanzar_turno(
    gestor: GestorCombateNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, combate, eventos, referencia = _calcular_avanzar_turno(
        gestor, inv.args_canonicos, nombre="combate.avanzar_turno"
    )
    return _plan_combate(inv, ctx, resultado, combate, eventos, referencia, "combate.avanzar_turno")


def planificar_atacar_enemigo(
    gestor: GestorCombateNarrativo,
    ctx: ContextoPlanificacion,
    inv: Invocacion,
    *,
    gestor_estado: GestorEstado | None = None,
) -> PlanInvocacion:
    resultado, combate, eventos, referencia = _calcular_atacar_enemigo(
        gestor,
        inv.args_canonicos,
        nombre="combate.atacar_enemigo",
        gestor_estado=gestor_estado,
    )
    return _plan_combate(
        inv, ctx, resultado, combate, eventos, referencia, "combate.atacar_enemigo"
    )


def planificar_atacar_personaje(
    gestor: GestorCombateNarrativo,
    gestor_estado: GestorEstado,
    ctx: ContextoPlanificacion,
    inv: Invocacion,
) -> PlanInvocacion:
    """Planificador PURO de `combate.atacar_personaje`.

    Impacto ⇒ transición de `Ficha` (el evento va dentro de su transición). Fallo ⇒
    evento suelto (EVENT_SET), sin mutación de estado.
    """
    resultado, ficha, eventos = _calcular_atacar_personaje(
        gestor, gestor_estado, inv.args_canonicos, nombre="combate.atacar_personaje"
    )
    if not resultado.ok:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
        )
    if ficha is not None:
        dominio = transicion_ficha(
            inv.args_canonicos["campaña_id"],
            ficha,
            tuple(eventos),
            nombre="combate.atacar_personaje",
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
    return plan_dominio(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=True,
        datos=resultado.datos,
        errores=resultado.errores,
        eventos=tuple(eventos),
    )


def planificar_registrar_accion_turno(
    gestor: GestorCombateNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, combate, eventos, referencia = _calcular_registrar_accion_turno(
        gestor, inv.args_canonicos, nombre="combate.registrar_accion_turno"
    )
    return _plan_combate(
        inv, ctx, resultado, combate, eventos, referencia, "combate.registrar_accion_turno"
    )


def planificar_proponer_reaccion(
    gestor: GestorCombateNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, combate, eventos, referencia = _calcular_proponer_reaccion(
        gestor, inv.args_canonicos, nombre="combate.proponer_reaccion"
    )
    return _plan_combate(
        inv, ctx, resultado, combate, eventos, referencia, "combate.proponer_reaccion"
    )


def planificar_resolver_reaccion(
    gestor: GestorCombateNarrativo, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    resultado, combate, eventos, referencia = _calcular_resolver_reaccion(
        gestor, inv.args_canonicos, nombre="combate.resolver_reaccion"
    )
    return _plan_combate(
        inv, ctx, resultado, combate, eventos, referencia, "combate.resolver_reaccion"
    )


def crear_planificador_combate_iniciar(gestor: GestorCombateNarrativo) -> PlanificadorTool:
    return lambda ctx, inv: planificar_iniciar(gestor, ctx, inv)


def crear_planificador_combate_anadir_enemigo(
    gestor: GestorCombateNarrativo,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_anadir_enemigo(gestor, ctx, inv)


def crear_planificador_combate_dano_enemigo(
    gestor: GestorCombateNarrativo,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_dano_enemigo(gestor, ctx, inv)


def crear_planificador_combate_terminar(gestor: GestorCombateNarrativo) -> PlanificadorTool:
    return lambda ctx, inv: planificar_terminar(gestor, ctx, inv)


def crear_planificador_combate_tirar_iniciativa(
    gestor: GestorCombateNarrativo,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_tirar_iniciativa(gestor, ctx, inv)


def crear_planificador_combate_avanzar_turno(
    gestor: GestorCombateNarrativo,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_avanzar_turno(gestor, ctx, inv)


def crear_planificador_combate_atacar_enemigo(
    gestor: GestorCombateNarrativo,
    gestor_estado: GestorEstado | None = None,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_atacar_enemigo(gestor, ctx, inv, gestor_estado=gestor_estado)


def crear_planificador_combate_atacar_personaje(
    gestor: GestorCombateNarrativo, gestor_estado: GestorEstado
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_atacar_personaje(gestor, gestor_estado, ctx, inv)


def crear_planificador_combate_registrar_accion_turno(
    gestor: GestorCombateNarrativo,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_registrar_accion_turno(gestor, ctx, inv)


def crear_planificador_combate_proponer_reaccion(
    gestor: GestorCombateNarrativo,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_proponer_reaccion(gestor, ctx, inv)


def crear_planificador_combate_resolver_reaccion(
    gestor: GestorCombateNarrativo,
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_resolver_reaccion(gestor, ctx, inv)


def crear_planificadores_combate(
    gestor: GestorCombateNarrativo, gestor_estado: GestorEstado
) -> dict[str, PlanificadorTool]:
    """Planificadores puros de las 11 tools mutantes de combate (W9).

    Devuelve un dict `tool_name interna -> PlanificadorTool` para que el registro
    combinado los cablee sin una lista paralela de nombres. Las tres tools read-only
    (`combate.estado`, `combate.turno_actual`, `combate.listar_reacciones`) no están.
    """
    return {
        "combate.iniciar": crear_planificador_combate_iniciar(gestor),
        "combate.añadir_enemigo": crear_planificador_combate_anadir_enemigo(gestor),
        "combate.daño_enemigo": crear_planificador_combate_dano_enemigo(gestor),
        "combate.terminar": crear_planificador_combate_terminar(gestor),
        "combate.tirar_iniciativa": crear_planificador_combate_tirar_iniciativa(gestor),
        "combate.avanzar_turno": crear_planificador_combate_avanzar_turno(gestor),
        "combate.atacar_enemigo": crear_planificador_combate_atacar_enemigo(gestor, gestor_estado),
        "combate.atacar_personaje": crear_planificador_combate_atacar_personaje(
            gestor, gestor_estado
        ),
        "combate.registrar_accion_turno": crear_planificador_combate_registrar_accion_turno(gestor),
        "combate.proponer_reaccion": crear_planificador_combate_proponer_reaccion(gestor),
        "combate.resolver_reaccion": crear_planificador_combate_resolver_reaccion(gestor),
    }


def crear_tools_combate(
    gestor: GestorCombateNarrativo,
    registro_eventos: RegistroEventosEstado,
    gestor_estado: GestorEstado,
    transiciones: GestorTransiciones | None = None,
) -> list[Any]:
    """Crea las catorce tools de combate enlazadas a los gestores y al registro de eventos.

    `transiciones` es el conmutador opcional (ver `nucleo/mutaciones.py`): con él, las
    once tools que mutan comitan estado + puntero + evento en una sola transición. Las
    tres de lectura (`estado`, `turno_actual`, `listar_reacciones`) lo reciben y lo
    ignoran: se reparte a la familia entera para que no haya que clasificarlas.
    """
    return [
        _ToolIniciar(gestor, registro_eventos, transiciones),
        _ToolEstado(gestor, registro_eventos, transiciones),
        _ToolAñadirEnemigo(gestor, registro_eventos, transiciones),
        _ToolDañoEnemigo(gestor, registro_eventos, transiciones),
        _ToolTerminar(gestor, registro_eventos, transiciones),
        _ToolTirarIniciativa(gestor, registro_eventos, transiciones),
        _ToolTurnoActual(gestor, registro_eventos, transiciones),
        _ToolAvanzarTurno(gestor, registro_eventos, transiciones),
        _ToolAtacarEnemigo(gestor, registro_eventos, transiciones, gestor_estado=gestor_estado),
        _ToolAtacarPersonaje(gestor, registro_eventos, gestor_estado, transiciones),
        _ToolRegistrarAccionTurno(gestor, registro_eventos, transiciones),
        _ToolProponerReaccion(gestor, registro_eventos, transiciones),
        _ToolResolverReaccion(gestor, registro_eventos, transiciones),
        _ToolListarReacciones(gestor, registro_eventos, transiciones),
    ]
