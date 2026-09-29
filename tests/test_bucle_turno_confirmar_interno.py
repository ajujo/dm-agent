"""W9 — `turno.confirmar` usada por la vía **INTERNAL** (nunca EXTERNAL).

Autoridad: kernel R1-05 NK11.8/I-W13/NK11.1; PLAN §W9.
El COMMIT de la unidad durable lo ejecuta el **coordinador** (W5) por la seam
programática INTERNAL. El bucle/LLM **nunca** invocan `turno.confirmar` por
`dispatch_api` EXTERNAL, y la tool no aparece en el vocabulario externo.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dm_agent.herramientas.registro import RegistroHerramientas
from dm_agent.llm.cliente import RespuestaLLM
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.turno_durable import TurnoDurable
from dm_agent.persistencia.sesion import Sesion
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA


def _turno(tmp_path: Path) -> TurnoDurable:
    from dm_agent.estado.gestor import GestorEstado

    w6.montar_campaña(tmp_path)
    gestor = GestorEstado(tmp_path)
    registro = RegistroHerramientas()
    registro.campaña_autoridad = CAMPAÑA
    sesion = Sesion(w6.ruta_s(tmp_path))
    agente = AgenteDM(
        _Cliente("respuesta"),  # type: ignore[arg-type]
        registro,
        sesion,
        system_prompt="sys",
        campaña_id=CAMPAÑA,
    )
    return TurnoDurable(raiz_storage=tmp_path, campaña_id=CAMPAÑA, gestor=gestor, agente=agente)


class _Cliente:
    def __init__(self, texto: str) -> None:
        self.texto = texto

    def chat(self, messages: Any, **kwargs: Any) -> RespuestaLLM:
        return RespuestaLLM(content=self.texto)


def test_commit_no_usa_dispatch_api_external(tmp_path: Path, monkeypatch: Any) -> None:
    """El COMMIT productivo NO llama a `dispatch_api("turno_confirmar")` (EXTERNAL)."""
    llamadas: list[str] = []
    original = RegistroHerramientas.dispatch_api

    def _espia(self: RegistroHerramientas, nombre: str, ctx: Any, **args: Any) -> Any:
        llamadas.append(nombre)
        return original(self, nombre, ctx, **args)

    monkeypatch.setattr(RegistroHerramientas, "dispatch_api", _espia)
    turno = _turno(tmp_path)
    turno.ejecutar_normal("hola")
    assert "turno_confirmar" not in llamadas
    assert "turno.confirmar" not in llamadas


def test_commit_produce_evento_confirmado(tmp_path: Path) -> None:
    """El COMMIT deja `M` con su ancla canónica (via INTERNAL del coordinador)."""
    turno = _turno(tmp_path)
    turno.ejecutar_normal("hola")
    from dm_agent.estado.ancla_commit import verificar_commit_event_confirmado
    from dm_agent.estado.gestor import GestorEstado

    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    e_bytes = w6.ruta_e(tmp_path).read_bytes()
    assert verificar_commit_event_confirmado(m, e_bytes).ok


def test_turno_confirmar_no_expuesta_al_llm(tmp_path: Path) -> None:
    """`turno.confirmar` no aparece en el vocabulario externo ofrecido al LLM (W8b)."""
    w6.montar_campaña(tmp_path)
    from dm_agent.estado.gestor import GestorEstado
    from dm_agent.herramientas.turno import TurnoConfirmar

    gestor = GestorEstado(tmp_path)
    from dm_agent.estado.eventos import RegistroEventosEstado
    from dm_agent.estado.transicion import GestorTransiciones

    transiciones = GestorTransiciones(gestor, RegistroEventosEstado(tmp_path))
    registro = RegistroHerramientas()
    registro.registrar(TurnoConfirmar(transiciones))
    nombres = [t["function"]["name"] for t in registro.esquemas_disponibles(ctx=None)]
    assert "turno_confirmar" not in nombres
    assert all("confirmar" not in n for n in nombres)
