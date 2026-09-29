"""W9 — multi-tool, duplicados y recovery de batch durable SIN nuevo LLM.

Autoridad: kernel R1-05 NK4.7-bis/NK4.7-ter/NK4.7-quater/N39/A51/A59/A60; PLAN §W9.
Cubre: orden y cardinalidad del batch, duplicados no deduplicados, `reanudar_invocaciones`
que continúa B/C sin volver a llamar al LLM, y `_recuperar_pendiente` que no reinicia el
LLM del turno.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import LlamadaLLM, construir_llm_tool_batch
from dm_agent.herramientas.planificadores import crear_registro_planificadores
from dm_agent.llm.cliente import RespuestaLLM, ToolCall
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.turno_durable import TurnoDurable
from dm_agent.persistencia.sesion import Sesion
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA


def _ficha(*, hp_actual: int = 0) -> Any:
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


class _HerramientaStub:
    def __init__(self, nombre: str) -> None:
        self.nombre = nombre
        self.descripcion = nombre
        self.schema = {"type": "object"}
        self.requiere: list[str] = []
        self.modifica: list[str] = []

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: Any, **args: Any) -> Any:
        raise AssertionError("el APPLY durable no ejecuta la tool real")


class _ClienteSecuencia:
    def __init__(self, respuestas: list[RespuestaLLM]) -> None:
        self.respuestas = list(respuestas)
        self.llamadas = 0

    def chat(self, messages: Any, **kwargs: Any) -> RespuestaLLM:
        self.llamadas += 1
        return self.respuestas.pop(0)


def _registro() -> Any:
    from dm_agent.herramientas.registro import RegistroHerramientas

    reg = RegistroHerramientas()
    reg.campaña_autoridad = CAMPAÑA
    reg.registrar(_HerramientaStub("consecuencia.resolver_caida"))
    return reg


def _args(personaje: str = "pj:tyr") -> dict[str, Any]:
    return {"campaña_id": CAMPAÑA, "personaje_id": personaje, "tipo_preferido": "captura"}


def _turno(tmp_path: Path, respuestas: list[RespuestaLLM]) -> tuple[TurnoDurable, Any]:
    w6.montar_campaña(tmp_path)
    gestor = GestorEstado(tmp_path)
    gestor.guardar_ficha(CAMPAÑA, _ficha())
    cliente = _ClienteSecuencia(respuestas)
    agente = AgenteDM(
        cliente,  # type: ignore[arg-type]
        _registro(),
        Sesion(w6.ruta_s(tmp_path)),
        system_prompt="sys",
        max_iter_turno=4,
        campaña_id=CAMPAÑA,
    )
    return (
        TurnoDurable(raiz_storage=tmp_path, campaña_id=CAMPAÑA, gestor=gestor, agente=agente),
        cliente,
    )


def test_multi_tool_orden_y_cardinalidad(tmp_path: Path) -> None:
    tcs = [
        ToolCall(
            id="c0",
            nombre_api="consecuencia_resolver_caida",
            argumentos={**_args(), "tipo_preferido": "captura"},
            argumentos_json="{}",
        ),
        ToolCall(
            id="c1",
            nombre_api="consecuencia_resolver_caida",
            argumentos={**_args(), "tipo_preferido": "heridas"},
            argumentos_json="{}",
        ),
        ToolCall(
            id="c2",
            nombre_api="consecuencia_resolver_caida",
            argumentos={**_args(), "tipo_preferido": "muerte"},
            argumentos_json="{}",
        ),
    ]
    turno, cliente = _turno(
        tmp_path,
        [RespuestaLLM(content=None, tool_calls=tcs), RespuestaLLM(content="fin")],
    )
    turno.ejecutar_normal("tres")
    assert cliente.llamadas == 2
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b'"tool_call"') == 3
    assert s.count(b'"tool_result"') == 3
    # El ORDEN emitido se preserva (no se reordena por nombre/args, NK4.7-bis).
    import json as _json

    tcs_en_s = [
        _json.loads(linea)["argumentos"]["tipo_preferido"]
        for linea in s.decode("utf-8").splitlines()
        if linea.strip() and _json.loads(linea).get("tipo") == "tool_call"
    ]
    assert tcs_en_s == ["captura", "heridas", "muerte"]
    # una sola unidad: no queda pending y el turno avanzó una vez.
    assert not w6.ruta_pending(tmp_path).exists()
    assert GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).turno == 1


def test_duplicados_identicos_no_se_deduplican(tmp_path: Path) -> None:
    tc = ToolCall(
        id="dup", nombre_api="consecuencia_resolver_caida", argumentos=_args(), argumentos_json="{}"
    )
    turno, _ = _turno(
        tmp_path,
        [RespuestaLLM(content=None, tool_calls=[tc, tc]), RespuestaLLM(content="fin")],
    )
    turno.ejecutar_normal("dos iguales")
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b'"tool_call"') == 2
    assert s.count(b'"tool_result"') == 2


def _abrir_unidad_con_batch_parcial(tmp_path: Path, n: int = 3) -> Any:
    """Abre NORMAL + batch de N invocaciones y aplica SÓLO la primera (crash parcial)."""
    from dm_agent.estado.coordinador import CoordinadorUnidad, EjecutorReplayReal, Llamador

    co = CoordinadorUnidad(tmp_path, CAMPAÑA, ejecutor_replay=EjecutorReplayReal(tmp_path, CAMPAÑA))
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=w6.SID,
        sesion_objetivo_id=w6.SID,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(co.preparar_s_user("parcial", timestamp="t", session_id=w6.SID))
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="iter-0",
        llamadas=[LlamadaLLM("consecuencia.resolver_caida", _args(), f"c{i}") for i in range(n)],
    )
    co.publicar_tool_batch(batch)
    planificadores = crear_registro_planificadores(GestorEstado(tmp_path))
    from dm_agent.estado.planificacion import ContextoPlanificacion

    inv0 = batch.invocaciones[0]
    ctx_plan = ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, w6.SID, timestamp="t")
    co.contexto.publicar_invocacion_planificada(inv0, planificadores.planificar(ctx_plan, inv0))
    co.ejecutar_invocacion(inv0)
    return co


def test_recovery_continua_tools_sin_nuevo_llm(tmp_path: Path) -> None:
    w6.montar_campaña(tmp_path)
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha())
    co = _abrir_unidad_con_batch_parcial(tmp_path, n=3)
    # Estado tras el crash parcial: 1 tool_call APPLIED, 2 invocaciones sin plan.
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b'"tool_call"') == 1
    final = co.reanudar_invocaciones(crear_registro_planificadores(GestorEstado(tmp_path)))
    # B y C planificadas + aplicadas SIN llamar al LLM.
    assert [p.ordinal for p in final.tool_plans] == [0, 1, 2]
    s2 = w6.ruta_s(tmp_path).read_bytes()
    assert s2.count(b'"tool_call"') == 3
    assert s2.count(b'"tool_result"') == 3
    # Idempotente: reanudar otra vez no duplica.
    final2 = co.reanudar_invocaciones(crear_registro_planificadores(GestorEstado(tmp_path)))
    s3 = w6.ruta_s(tmp_path).read_bytes()
    assert s3 == s2
    assert [p.ordinal for p in final2.tool_plans] == [0, 1, 2]


def test_recuperar_pendiente_no_reinicia_llm(tmp_path: Path) -> None:
    """`_recuperar_pendiente` materializa el batch durable **sin** volver a llamar al LLM;
    si solo falta el `S.assistant`, hace **una** nueva inferencia (F-10/§51) y cierra."""
    w6.montar_campaña(tmp_path)
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha())
    _abrir_unidad_con_batch_parcial(tmp_path, n=2)
    cliente = _ClienteSecuencia([RespuestaLLM(content="assistant continuado")])
    agente = AgenteDM(
        cliente,  # type: ignore[arg-type]
        _registro(),
        Sesion(w6.ruta_s(tmp_path)),
        system_prompt="sys",
        campaña_id=CAMPAÑA,
    )
    turno = TurnoDurable(
        raiz_storage=tmp_path, campaña_id=CAMPAÑA, gestor=GestorEstado(tmp_path), agente=agente
    )
    # La recuperación materializa el batch (cero LLM para reconstruirlo) y, como solo
    # falta el `S.assistant`, emite UNA nueva inferencia y commitea.
    turno._recuperar_pendiente(turno._coordinador())
    assert cliente.llamadas == 1
    assert not w6.ruta_pending(tmp_path).exists()
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b'"tool_call"') == 2
    assert s.count(b'"tool_result"') == 2
    assert b"assistant continuado" in s
