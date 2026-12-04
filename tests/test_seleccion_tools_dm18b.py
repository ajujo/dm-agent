"""Router por fase en `responder_stream` con guion activo (DM-18b → DM-18d)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx

from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado
from dm_agent.herramientas.combate import crear_tools_combate
from dm_agent.herramientas.dados import crear_tool_dados
from dm_agent.herramientas.escena import crear_tool_transicionar
from dm_agent.herramientas.exploracion import crear_tool_exploracion, crear_tool_tirada_habilidad
from dm_agent.herramientas.ficha import crear_tools_ficha
from dm_agent.herramientas.hp_xp import crear_tools_hp_xp
from dm_agent.herramientas.inventario import crear_tools_inventario
from dm_agent.herramientas.narrativa import crear_tools_narrativa
from dm_agent.herramientas.personaje import crear_tools_personaje
from dm_agent.herramientas.registro import RegistroHerramientas
from dm_agent.herramientas.reglas import crear_tools_reglas
from dm_agent.llm.cliente import ClienteLLM, EndpointLLM, PerfilLLM
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.seleccion_tools import TOOLS_FASE_EXPLORACION
from dm_agent.persistencia.sesion import Sesion


class _StreamBytes(httpx.SyncByteStream):
    def __init__(self, paquetes: list[bytes]) -> None:
        self._paquetes = paquetes

    def __iter__(self) -> Iterator[bytes]:
        yield from self._paquetes


class _GuionActivoStub:
    def contexto_dm(self, campaña_id: str) -> object:
        return object()

    def construir_bloque_dm(self, contexto: Any) -> str:
        return ""


def _paquetes_texto(texto: str) -> list[bytes]:
    payload = json.dumps({"model": "m", "choices": [{"delta": {"content": texto}}]})
    return [
        f"data: {payload}\n".encode(),
        b'data: {"model":"m","choices":[{"delta":{},"finish_reason":"stop"}]}\n\n',
        b"data: [DONE]\n",
    ]


def test_router_por_fase_expone_nucleo_de_exploracion_en_responder_stream(tmp_path: Path) -> None:
    gestor = GestorEstado(tmp_path / "storage")
    camp = "camp_router"
    gestor.crear_campaña_si_no_existe(camp)

    memoria = GestorMemoriaNarrativa(tmp_path / "mem")
    eventos = RegistroEventosEstado(tmp_path / "storage")
    combate = GestorCombateNarrativo(tmp_path / "comb")
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())
    registro.registrar(crear_tool_exploracion(memoria, gestor))
    registro.registrar(crear_tool_tirada_habilidad(memoria, gestor))
    registro.registrar(crear_tool_transicionar(memoria, gestor))
    for fn in (
        crear_tools_ficha,
        crear_tools_inventario,
        crear_tools_personaje,
        crear_tools_hp_xp,
    ):
        for tool in fn(gestor, eventos):
            registro.registrar(tool)
    for tool in crear_tools_reglas(gestor):
        registro.registrar(tool)
    for tool in crear_tools_combate(combate, eventos, gestor):
        registro.registrar(tool)
    for tool in crear_tools_narrativa(memoria):
        registro.registrar(tool)

    registradas = {t["function"]["name"] for t in registro.esquemas_disponibles(ctx=None)}
    assert len(registradas) > 30

    peticiones: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        peticiones.append(json.loads(request.content))
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamBytes(_paquetes_texto("Observas el atrio en calma.")),
        )

    endpoint = EndpointLLM(nombre="local", base_url="http://127.0.0.1:1/v1")
    perfil = PerfilLLM(
        nombre="local",
        endpoint="local",
        modelo="m",
        timeout_seg=5,
    )
    cliente = ClienteLLM(
        perfil,
        endpoint=endpoint,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    sesion = Sesion.crear(tmp_path / "sesiones", id="s-router")
    agente = AgenteDM(
        cliente,
        registro,
        sesion,
        system_prompt="SYSTEM-DM",
        constructor_guion=_GuionActivoStub(),  # type: ignore[arg-type]
        campaña_id=camp,
    )

    agente.responder_stream("Miro alrededor con calma.")
    tools_narrativas = {t["function"]["name"] for t in peticiones[0]["tools"]}  # type: ignore[index]
    assert tools_narrativas == TOOLS_FASE_EXPLORACION & registradas

    agente.responder_stream("Ataca al enemigo con la espada.")
    tools_ataque = {t["function"]["name"] for t in peticiones[1]["tools"]}  # type: ignore[index]
    assert TOOLS_FASE_EXPLORACION & registradas <= tools_ataque
    assert {"combate_iniciar", "combate_atacar_enemigo", "inventario_equipar"} <= tools_ataque
