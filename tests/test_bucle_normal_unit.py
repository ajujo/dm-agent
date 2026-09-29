"""W9 — turno `NORMAL` durable (integración del bucle sobre el coordinador).

Autoridad: kernel R1-05 NK3/NK3-ter/NK8.4/NK4.7-bis/NK9; PLAN §W9.
Cubre: NORMAL sin tools (S.user+S.assistant+COMMIT, `turno+1`), NORMAL con una tool
planificada (FASE 0 → BEGIN → batch durable → plan → APPLY → result → assistant →
cierre → COMMIT), BEGIN externo único y orden/cardinalidad.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dm_agent.estado.coordinador import CoordinadorUnidad
from dm_agent.estado.gestor import GestorEstado
from dm_agent.llm.cliente import RespuestaLLM, ToolCall
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.turno_durable import TurnoDurable
from dm_agent.persistencia.sesion import Sesion
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
SID = w6.SID


def _ficha(*, hp_actual: int = 12) -> Any:
    from dm_agent.esquemas.ficha import Atributos, Ficha

    return Ficha(
        id="pj:tyr",
        nombre="Tyr",
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16, destreza=12, constitucion=14, inteligencia=10, sabiduria=12, carisma=10
        ),
        hp_max=20,
        hp_actual=hp_actual,
        ca=16,
        bonificador_competencia=2,
        xp=0,
        condiciones=[],
        inventario=[],
        notas="",
    )


class _ClienteSecuencia:
    def __init__(self, respuestas: list[RespuestaLLM]) -> None:
        self.respuestas = list(respuestas)
        self.llamadas = 0

    def chat(self, messages: list[dict[str, Any]], **kwargs: Any) -> RespuestaLLM:
        self.llamadas += 1
        return self.respuestas.pop(0)


def _levantar(tmp_path: Path, respuestas: list[RespuestaLLM]) -> tuple[TurnoDurable, Any]:
    w6.montar_campaña(tmp_path)
    gestor = GestorEstado(tmp_path)
    sesion = Sesion(w6.ruta_s(tmp_path))
    cliente = _ClienteSecuencia(respuestas)
    agente = AgenteDM(
        cliente,  # type: ignore[arg-type]
        _registro_vacio(),
        sesion,
        system_prompt="sys",
        max_iter_turno=4,
        campaña_id=CAMPAÑA,
    )
    turno = TurnoDurable(raiz_storage=tmp_path, campaña_id=CAMPAÑA, gestor=gestor, agente=agente)
    return turno, cliente


def _registro_vacio() -> Any:
    from dm_agent.herramientas.registro import RegistroHerramientas

    reg = RegistroHerramientas()
    reg.campaña_autoridad = CAMPAÑA
    # Stubs de las cuatro tools planificadas (W7): la FASE 0/JOIN resuelve contra el
    # registro real por nombre; el APPLY durable NO ejecuta `h.ejecutar` (materializa el
    # plan puro), así que un stub con schema permisivo es suficiente para el test.
    for nombre in (
        "consecuencia.resolver_caida",
        "exploracion.resolver_accion",
        "exploracion.tirada_habilidad",
        "escena.transicionar",
    ):
        reg.registrar(_HerramientaStub(nombre))
    return reg


class _HerramientaStub:
    def __init__(self, nombre: str) -> None:
        self.nombre = nombre
        self.descripcion = f"stub {nombre}"
        self.schema = {"type": "object"}
        self.requiere: list[str] = []
        self.modifica: list[str] = []

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: Any, **args: Any) -> Any:
        raise AssertionError("el APPLY durable no ejecuta la tool real (materializa el plan)")


def test_normal_sin_tools_commitea_y_avanza_turno(tmp_path: Path) -> None:
    turno, cliente = _levantar(tmp_path, [RespuestaLLM(content="El DM responde.")])
    assert turno.disponible()
    texto = turno.ejecutar_normal("hola")
    assert texto == "El DM responde."
    assert cliente.llamadas == 1
    # M avanza el turno conversacional y NO queda unidad pendiente.
    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.turno == 1
    assert m.sesion_id == SID
    assert not w6.ruta_pending(tmp_path).exists()
    # S contiene user + assistant (append por productor, no por writer legacy).
    s = w6.ruta_s(tmp_path).read_bytes()
    assert b'"user"' in s and b"hola" in s
    assert b'"assistant"' in s and b"El DM responde." in s
    # Sin tool calls: no hay batch ni efecto de dominio N (narrativa intacta).
    assert b"tool_call" not in s and b"tool_result" not in s


def test_normal_cero_batches_si_no_hay_tool_calls(tmp_path: Path) -> None:
    turno, _ = _levantar(tmp_path, [RespuestaLLM(content="ok")])
    turno.ejecutar_normal("hola")
    # La unidad ya está commiteada (U retirada); no hay batch durable residual.
    assert not w6.ruta_pending(tmp_path).exists()


def test_normal_una_tool_planificada(tmp_path: Path) -> None:
    GestorEstado(tmp_path)  # noop; se monta en _levantar
    w6.montar_campaña(tmp_path)
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha(hp_actual=0))
    tc = ToolCall(
        id="call_1",
        nombre_api="consecuencia_resolver_caida",
        argumentos={
            "campaña_id": CAMPAÑA,
            "personaje_id": "pj:tyr",
            "tipo_preferido": "captura",
        },
        argumentos_json="{}",
    )
    respuestas = [
        RespuestaLLM(content=None, tool_calls=[tc]),
        RespuestaLLM(content="El DM narra la consecuencia."),
    ]
    gestor = GestorEstado(tmp_path)
    sesion = Sesion(w6.ruta_s(tmp_path))
    cliente = _ClienteSecuencia(respuestas)
    agente = AgenteDM(
        cliente,  # type: ignore[arg-type]
        _registro_vacio(),
        sesion,
        system_prompt="sys",
        max_iter_turno=4,
        campaña_id=CAMPAÑA,
    )
    turno = TurnoDurable(raiz_storage=tmp_path, campaña_id=CAMPAÑA, gestor=gestor, agente=agente)
    texto = turno.ejecutar_normal("resuelve la caída")
    assert texto == "El DM narra la consecuencia."
    assert cliente.llamadas == 2
    m = gestor.cargar_estado_partida(CAMPAÑA)
    assert m.turno == 1
    assert not w6.ruta_pending(tmp_path).exists()
    s = w6.ruta_s(tmp_path).read_bytes()
    assert b'"tool_call"' in s
    assert b'"tool_result"' in s
    n = w6.ruta_n(tmp_path).read_bytes()
    assert b"consecuencia" in n
    assert s.count(b'"tool_call"') == 1
    assert s.count(b'"tool_result"') == 1


def test_begin_externo_unico_por_turno(tmp_path: Path) -> None:
    turno, _ = _levantar(
        tmp_path,
        [
            RespuestaLLM(
                content=None,
                tool_calls=[
                    ToolCall(
                        id="c1",
                        nombre_api="consecuencia_resolver_caida",
                        argumentos={
                            "campaña_id": CAMPAÑA,
                            "personaje_id": "pj:tyr",
                            "tipo_preferido": "captura",
                        },
                        argumentos_json="{}",
                    )
                ],
            ),
            RespuestaLLM(content="fin"),
        ],
    )
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha(hp_actual=0))
    inicios: list[str] = []
    original = CoordinadorUnidad.begin_unidad

    def _contar(self: CoordinadorUnidad, tipo: str, **kw: Any) -> str:
        inicios.append(tipo)
        return original(self, tipo, **kw)

    CoordinadorUnidad.begin_unidad = _contar  # type: ignore[method-assign]
    try:
        turno.ejecutar_normal("resuelve")
    finally:
        CoordinadorUnidad.begin_unidad = original  # type: ignore[method-assign]
    assert inicios == ["NORMAL"]


def test_procesar_rutea_a_turno_durable_cuando_disponible() -> None:
    """El bucle productivo usa el turno durable (W9) y no el camino legacy (S1)."""
    from dm_agent.nucleo.bucle import SesionInteractiva

    class _Durable:
        visto: str | None = None

        def disponible(self) -> bool:
            return True

        def ejecutar_normal(self, texto: str) -> str:
            self.visto = texto
            return "DURABLE"

    class _Agente:
        def responder(self, texto: str) -> str:
            raise AssertionError("no debe usarse el camino legacy con turno durable disponible")

    class _Ctx:
        procesar = SesionInteractiva.procesar
        _turno_durable = SesionInteractiva._turno_durable
        agente = _Agente()
        _turno_durable_cache = _Durable()

    ctx = _Ctx()
    assert ctx.procesar("hola") == "DURABLE"
    assert ctx._turno_durable_cache.visto == "hola"
