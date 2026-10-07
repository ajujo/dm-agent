"""W9 — turno `NORMAL` durable (integración del bucle sobre el coordinador).

Autoridad: kernel R1-05 NK3/NK3-ter/NK8.4/NK4.7-bis/NK9; PLAN §W9.
Cubre: NORMAL sin tools (S.user+S.assistant+COMMIT, `turno+1`), NORMAL con una tool
planificada (FASE 0 → BEGIN → batch durable → plan → APPLY → result → assistant →
cierre → COMMIT), BEGIN externo único y orden/cardinalidad.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dm_agent.estado.coordinador import CoordinadorUnidad
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    LlamadaLLM,
    construir_llm_tool_batch,
)
from dm_agent.herramientas.planificadores import crear_registro_planificadores
from dm_agent.llm.cliente import RespuestaLLM, ToolCall
from dm_agent.memoria.contexto import ConstructorContextoMemoria
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.turno_durable import TurnoDurable
from dm_agent.persistencia.sesion import Sesion
from tests._escena_runtime_w5 import montar_guion_estructurado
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


# --------------------------------------------------------------------------- #
# A34 (NK15 / NK7.2 regla 2): una escena `APPLIED` aparece en el contexto      #
# --------------------------------------------------------------------------- #

_TS_A34 = "2026-01-01T00:00:00+00:00"


class _ClienteCaptura:
    """Cliente LLM falso que conserva los `messages` reales enviados al modelo."""

    def __init__(self, respuestas: list[RespuestaLLM]) -> None:
        self.respuestas = list(respuestas)
        self.mensajes_por_llamada: list[list[dict[str, Any]]] = []

    def chat(self, messages: list[dict[str, Any]], **kwargs: Any) -> RespuestaLLM:
        self.mensajes_por_llamada.append([dict(m) for m in messages])
        return self.respuestas.pop(0)


def _levantar_con_memoria(
    tmp_path: Path, respuestas: list[RespuestaLLM]
) -> tuple[TurnoDurable, _ClienteCaptura]:
    """`TurnoDurable` productivo con el bloque de memoria narrativa activo."""
    w6.montar_campaña(tmp_path)
    montar_guion_estructurado(tmp_path, CAMPAÑA, ["cripta_a34", "cripta_b"])
    gestor = GestorEstado(tmp_path)
    gestor.guardar_ficha(CAMPAÑA, _ficha())
    memoria = GestorMemoriaNarrativa(tmp_path)
    sesion = Sesion(w6.ruta_s(tmp_path))
    cliente = _ClienteCaptura(respuestas)
    agente = AgenteDM(
        cliente,  # type: ignore[arg-type]
        _registro_vacio(),
        sesion,
        system_prompt="sys",
        max_iter_turno=4,
        campaña_id=CAMPAÑA,
        constructor_memoria=ConstructorContextoMemoria(memoria),
    )
    turno = TurnoDurable(raiz_storage=tmp_path, campaña_id=CAMPAÑA, gestor=gestor, agente=agente)
    return turno, cliente


def _contenido(msgs: list[dict[str, Any]]) -> str:
    return "\n".join(str(m.get("content", "")) for m in msgs)


def _args_escena(destino: str) -> dict[str, Any]:
    return {"campaña_id": CAMPAÑA, "personaje_id": "pj:tyr", "destino": destino}


def test_a34_escena_aplicada_aparece_en_contexto(tmp_path: Path) -> None:
    """Una transición `escena.transicionar` APPLIED llega al contexto del modelo (NK7.2 regla 2).

    Camino productivo real (`TurnoDurable.ejecutar_normal` + tool/planner reales + bloque de
    memoria narrativa). Se inspeccionan los `messages` **reales** enviados al LLM: el destino
    no está antes de aplicar la escena y sí en el turno siguiente, ya confirmada.
    """
    args = _args_escena("cripta_a34")
    tc = ToolCall(
        id="c1", nombre_api="escena_transicionar", argumentos=args, argumentos_json=json.dumps(args)
    )
    turno, cliente = _levantar_con_memoria(
        tmp_path,
        [
            RespuestaLLM(content=None, tool_calls=[tc]),
            RespuestaLLM(content="Te adentras en la cripta."),
            RespuestaLLM(content="Sigues explorando."),
        ],
    )
    turno.ejecutar_normal("voy a la cripta")
    turno.ejecutar_normal("miro alrededor")

    # Turno 1, primer envío al modelo: la escena AÚN no se ha aplicado ⇒ no está en el contexto.
    assert "Cripta A34" not in _contenido(cliente.mensajes_por_llamada[0])
    # Turno 2: la ventana de `N` de la escena APPLIED ya está en el contexto consumible.
    assert "Cripta A34" in _contenido(cliente.mensajes_por_llamada[2])
    # La ventana quedó sellada en `N` con el destino estructurado `tags[1]` (R1-05-K1.10).
    n = w6.ruta_n(tmp_path).read_text(encoding="utf-8")
    assert "transicion_escena" in n
    assert "cripta_a34" in n


def test_a34_escena_intent_only_no_aparece_en_contexto(tmp_path: Path) -> None:
    """Con la escena sólo en `INTENT` (sin aplicar) el contexto NO la toma como escena efectiva.

    Mismo disco, misma subop y mismo destino sellado: el contexto sólo incluye la ventana de
    `N` cuando el efecto pasa a `APPLIED`; la mera intención no se inyecta (NK7.2 regla 5).
    """
    w6.montar_campaña(tmp_path)
    montar_guion_estructurado(tmp_path, CAMPAÑA, ["cripta_a34", "cripta_b"])
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha())
    memoria = GestorMemoriaNarrativa(tmp_path)
    co = w6.abrir(tmp_path)
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="r0",
        llamadas=[
            LlamadaLLM(
                "escena.transicionar",
                _args_escena("cripta_a34"),
            )
        ],
    )
    co.publicar_tool_batch(batch)
    inv = batch.invocaciones[0]
    registro = crear_registro_planificadores(GestorEstado(tmp_path))
    plan = registro.planificar(
        ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, w6.SID, timestamp=_TS_A34),
        inv,
    )
    # El plan es válido y el destino estructurado (R1-05-K1.10) sale sellado en `tags[1]`.
    assert plan.ok is True
    assert plan.entradas_n[0].tags[1] == "cripta_a34"
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)

    # Efecto INTENT: la ventana de `N` NO existe ⇒ el contexto no contiene la escena.
    subop = next(s for s in co.leer_unidad().suboperaciones if s.nombre == "escena.transicionar")
    assert subop.efecto is not None and subop.efecto.estado == "INTENT"
    constructor = ConstructorContextoMemoria(memoria)
    assert "Cripta A34" not in constructor.construir_bloque_memoria(CAMPAÑA)

    # APPLY: el efecto pasa a APPLIED y su ventana de `N` entra en el contexto.
    co.ejecutar_invocacion(inv)
    subop = next(s for s in co.leer_unidad().suboperaciones if s.nombre == "escena.transicionar")
    assert subop.efecto is not None and subop.efecto.estado == "APPLIED"
    assert "Cripta A34" in constructor.construir_bloque_memoria(CAMPAÑA)
