"""Tests offline de `AgenteDM.responder_stream`, barrera mecánica y `PlanContextoSystem` (DM-13)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from dm_agent.esquemas.combate import CombateNarrativo
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.dados import crear_tool_dados
from dm_agent.herramientas.registro import RegistroHerramientas
from dm_agent.llm.cliente import ClienteLLM, EndpointLLM, PerfilLLM, RespuestaLLM
from dm_agent.memoria.contexto import ConstructorContextoMemoria
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.nucleo.agente import (
    _MENSAJE_RESPUESTA_VACIA,
    _MENSAJE_RESPUESTA_VACIA_CON_TOOL,
    AgenteDM,
)
from dm_agent.persistencia.sesion import Sesion

_FIXTURES = Path(__file__).parent / "fixtures" / "sse"


class _StreamConTraza(httpx.SyncByteStream):
    """Entrega paquetes de bytes registrando cada entrega en una traza compartida."""

    def __init__(self, paquetes: list[bytes], traza: list[str] | None = None) -> None:
        self._paquetes = paquetes
        self._traza = traza

    def __iter__(self) -> Iterator[bytes]:
        for idx, paquete in enumerate(self._paquetes):
            if self._traza is not None:
                self._traza.append(f"net:{idx}")
            yield paquete


def _paquetes_por_linea(nombre_fixture: str) -> list[bytes]:
    texto = (_FIXTURES / nombre_fixture).read_text(encoding="utf-8")
    return [f"{linea}\n".encode() for linea in texto.splitlines(keepends=False)]


def _paquetes_sse_texto(texto: str, *, tamano: int = 19) -> list[bytes]:
    lineas = [
        'data: {"model":"modelo-local","choices":[{"delta":{"role":"assistant"},"finish_reason":null}]}\n',
    ]
    for i in range(0, len(texto), tamano):
        trozo = texto[i : i + tamano]
        payload = json.dumps({"model": "modelo-local", "choices": [{"delta": {"content": trozo}}]})
        lineas.append(f"data: {payload}\n")
    lineas.append(
        'data: {"model":"modelo-local","choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
    )
    lineas.append("data: [DONE]\n")
    return [linea.encode("utf-8") for linea in lineas]


def _cliente_sse_secuencia(
    respuestas_paquetes: list[list[bytes]],
    *,
    traza: list[str] | None = None,
) -> tuple[ClienteLLM, list[dict[str, object]]]:
    peticiones: list[dict[str, object]] = []
    cola = list(respuestas_paquetes)

    def handler(request: httpx.Request) -> httpx.Response:
        peticiones.append(json.loads(request.content))
        paquetes = cola.pop(0)
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamConTraza(paquetes, traza=traza),
        )

    perfil = PerfilLLM(nombre="local", endpoint="local", modelo="modelo-local")
    endpoint = EndpointLLM(nombre="local", base_url="http://localhost:8000/v1")
    cliente = ClienteLLM(
        perfil,
        endpoint,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    return cliente, peticiones


class _ToolSimple:
    def __init__(self, nombre: str) -> None:
        self.nombre = nombre
        self.descripcion = f"tool {nombre}"
        self.schema = {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "additionalProperties": False,
        }
        self.requiere: list[str] = []
        self.modifica: list[str] = []
        self.ejecuciones: list[dict[str, object]] = []

    def disponible(self, ctx: object) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: object, **args: object) -> ResultadoHerramienta:
        self.ejecuciones.append(dict(args))
        return ResultadoHerramienta(ok=True, datos={"ok": True, "args": args})


def test_responder_stream_narracion_pura_emite_en_vivo_sin_tools(tmp_path: Path) -> None:
    traza: list[str] = []
    cliente, peticiones = _cliente_sse_secuencia(
        [_paquetes_por_linea("texto_simple.sse")],
        traza=traza,
    )
    sesion = Sesion.crear(tmp_path / "sesiones", id="s-vivo")
    agente = AgenteDM(cliente, RegistroHerramientas(), sesion, system_prompt="SYSTEM-DM")

    recibidos: list[str] = []

    def on_chunk(delta: str) -> None:
        recibidos.append(delta)
        traza.append(f"chunk:{delta}")

    salida = agente.responder_stream("Describe la entrada.", on_chunk=on_chunk)

    assert salida == "Hola mundo."
    assert recibidos == ["Hola", " mundo", "."]
    assert len(peticiones) == 1
    assert "tools" not in peticiones[0]
    # El primer chunk se entregó al callback antes de recibir los paquetes posteriores.
    assert traza.index("chunk:Hola") < traza.index("net:2")
    assert traza.index("chunk: mundo") < traza.index("net:4")
    assert [ev["tipo"] for ev in sesion.historial()] == ["user", "assistant"]


def test_barrera_retiene_tool_call_partida_y_emite_narracion_final(tmp_path: Path) -> None:
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())

    cliente, peticiones = _cliente_sse_secuencia(
        [
            _paquetes_por_linea("tool_call_partida.sse"),
            _paquetes_por_linea("texto_simple.sse"),
        ]
    )
    sesion = Sesion.crear(tmp_path / "sesiones", id="s-tool")
    agente = AgenteDM(cliente, registro, sesion, system_prompt="SYSTEM-DM")

    fases_callback: list[tuple[int, str]] = []

    def on_chunk(delta: str) -> None:
        fases_callback.append((len(peticiones), delta))

    salida = agente.responder_stream("Tira un dado", on_chunk=on_chunk)

    assert salida == "Hola mundo."
    assert len(peticiones) == 2
    # Ningún chunk se emitió durante la petición 1 (la de la tool call parcial).
    assert fases_callback == [(2, "Hola"), (2, " mundo"), (2, ".")]
    tipos = [ev["tipo"] for ev in sesion.historial()]
    assert tipos == ["user", "tool_call", "tool_result", "assistant"]


def test_barrera_no_filtra_texto_previo_de_iteracion_con_tool_call(tmp_path: Path) -> None:
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())

    paquetes_texto_y_tool = [
        b'data: {"model":"m","choices":[{"delta":{"content":"Voy a tirar "},"finish_reason":null}]}\n',
        b'data: {"model":"m","choices":[{"delta":{"content":"el dado..."},"finish_reason":null}]}\n',
        *_paquetes_por_linea("tool_call_partida.sse"),
    ]
    cliente, _ = _cliente_sse_secuencia(
        [paquetes_texto_y_tool, _paquetes_por_linea("texto_simple.sse")]
    )
    sesion = Sesion.crear(tmp_path / "sesiones", id="s-pre-tool")
    agente = AgenteDM(cliente, registro, sesion, system_prompt="SYSTEM-DM")

    recibidos: list[str] = []
    salida = agente.responder_stream("Tira un dado", on_chunk=recibidos.append)

    assert salida == "Hola mundo."
    assert recibidos == ["Hola", " mundo", "."]
    assert all("Voy a tirar" not in c for c in recibidos)


def test_barrera_ejecuta_dos_tool_calls_de_fixture_y_narra_al_final(tmp_path: Path) -> None:
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())
    tool_ficha = _ToolSimple("ficha.ver")
    registro.registrar(tool_ficha)

    cliente, peticiones = _cliente_sse_secuencia(
        [
            _paquetes_por_linea("dos_tool_calls.sse"),
            _paquetes_por_linea("keepalive_usage.sse"),
        ]
    )
    sesion = Sesion.crear(tmp_path / "sesiones", id="s-dos")
    agente = AgenteDM(cliente, registro, sesion, system_prompt="SYSTEM-DM")

    recibidos: list[str] = []
    salida = agente.responder_stream("Haz las dos cosas", on_chunk=recibidos.append)

    assert salida == "Uno dos"
    assert recibidos == ["Uno ", "dos"]
    assert len(peticiones) == 2
    assert tool_ficha.ejecuciones == [{"id": "pj-1"}]
    calls = [ev["nombre_api"] for ev in sesion.historial() if ev["tipo"] == "tool_call"]
    assert calls == ["dados_tirar", "ficha_ver"]


@pytest.mark.parametrize(
    "pseudo_call",
    [
        '[{"name": "ficha_ver", "arguments": {"id": "pj-1"}}]',
        '<tool_call>{"name": "ficha_ver", "arguments": {"id": "pj-1"}}</tool_call>',
        'combate_atacar(campaña_id="campana_demo", personaje_id="tyr")',
    ],
)
def test_barrera_retiene_pseudo_calls_fragmentados_y_reintenta(
    tmp_path: Path,
    pseudo_call: str,
) -> None:
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())

    cliente, peticiones = _cliente_sse_secuencia(
        [
            _paquetes_sse_texto(pseudo_call, tamano=11),
            _paquetes_por_linea("texto_simple.sse"),
        ]
    )
    sesion = Sesion.crear(tmp_path / "sesiones", id="s-pseudo")
    agente = AgenteDM(cliente, registro, sesion, system_prompt="SYSTEM-DM")

    recibidos: list[str] = []
    salida = agente.responder_stream("Tira un dado para resolverlo", on_chunk=recibidos.append)

    assert salida == "Hola mundo."
    assert recibidos == ["Hola", " mundo", "."]
    assert len(peticiones) == 2
    assert sesion.historial()[-1]["content"] == "Hola mundo."


def test_barrera_doble_pseudo_call_no_filtra_al_callback(tmp_path: Path) -> None:
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())
    pseudo = '<tool_call>{"name": "dados_tirar"}</tool_call>'

    cliente, peticiones = _cliente_sse_secuencia(
        [
            _paquetes_sse_texto(pseudo, tamano=9),
            _paquetes_sse_texto(pseudo, tamano=9),
        ]
    )
    sesion = Sesion.crear(tmp_path / "sesiones", id="s-doble-pseudo")
    agente = AgenteDM(cliente, registro, sesion, system_prompt="SYSTEM-DM")

    recibidos: list[str] = []
    salida = agente.responder_stream("Tira un dado", on_chunk=recibidos.append)

    assert salida == pseudo
    assert recibidos == []
    assert len(peticiones) == 2


def test_barrera_reintenta_tool_explicita_no_ejecutada(tmp_path: Path) -> None:
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())

    cliente, peticiones = _cliente_sse_secuencia(
        [
            _paquetes_sse_texto("Narración sin llamar a la tool.", tamano=10),
            _paquetes_por_linea("tool_call_partida.sse"),
            _paquetes_por_linea("texto_simple.sse"),
        ]
    )
    sesion = Sesion.crear(tmp_path / "sesiones", id="s-explicita")
    agente = AgenteDM(cliente, registro, sesion, system_prompt="SYSTEM-DM")

    recibidos: list[str] = []
    salida = agente.responder_stream("Usa dados_tirar ahora mismo.", on_chunk=recibidos.append)

    assert salida == "Hola mundo."
    assert recibidos == ["Hola", " mundo", "."]
    assert len(peticiones) == 3


def test_responder_stream_respuestas_vacias_y_max_iter(tmp_path: Path) -> None:
    # Respuesta vacía sin tool -> fallback estándar emitido a on_chunk.
    cliente_vacio, _ = _cliente_sse_secuencia([_paquetes_sse_texto("", tamano=5)])
    sesion_vacia = Sesion.crear(tmp_path / "sesiones", id="s-vacio")
    agente_vacio = AgenteDM(
        cliente_vacio, RegistroHerramientas(), sesion_vacia, system_prompt="SYSTEM-DM"
    )
    recibidos_vacio: list[str] = []
    salida_vacio = agente_vacio.responder_stream("¿Qué ves?", on_chunk=recibidos_vacio.append)
    assert salida_vacio == _MENSAJE_RESPUESTA_VACIA
    assert recibidos_vacio == [_MENSAJE_RESPUESTA_VACIA]

    # Respuesta vacía tras ejecutar una tool -> fallback enriquecido.
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())
    cliente_tras_tool, _ = _cliente_sse_secuencia(
        [_paquetes_por_linea("tool_call_partida.sse"), _paquetes_sse_texto("   ", tamano=2)]
    )
    sesion_tras_tool = Sesion.crear(tmp_path / "sesiones", id="s-vacio-tool")
    agente_tras_tool = AgenteDM(
        cliente_tras_tool, registro, sesion_tras_tool, system_prompt="SYSTEM-DM"
    )
    recibidos_tras_tool: list[str] = []
    salida_tras_tool = agente_tras_tool.responder_stream(
        "Tira un dado", on_chunk=recibidos_tras_tool.append
    )
    esperado_tool = _MENSAJE_RESPUESTA_VACIA_CON_TOOL.format(tool="dados_tirar")
    assert salida_tras_tool == esperado_tool
    assert recibidos_tras_tool == [esperado_tool]

    # Tope max_iter_turno -> aviso seguro emitido al callback.
    cliente_loop, _ = _cliente_sse_secuencia(
        [_paquetes_por_linea("tool_call_partida.sse"), _paquetes_por_linea("tool_call_partida.sse")]
    )
    sesion_loop = Sesion.crear(tmp_path / "sesiones", id="s-loop")
    agente_loop = AgenteDM(
        cliente_loop, registro, sesion_loop, system_prompt="SYSTEM-DM", max_iter_turno=2
    )
    recibidos_loop: list[str] = []
    salida_loop = agente_loop.responder_stream("Tira en bucle", on_chunk=recibidos_loop.append)
    assert "límite de 2 iteraciones" in salida_loop
    assert recibidos_loop == [salida_loop]


def test_agente_integra_plan_contexto_system_cache_friendly_y_f651(tmp_path: Path) -> None:
    from dm_agent.esquemas.narrativa import crear_entrada

    camp = "campana_cache"
    memoria = GestorMemoriaNarrativa(tmp_path / "mem")
    memoria.registrar_entrada(
        crear_entrada(camp, "hecho", "La antorcha ilumina la cripta.", titulo="Antorcha")
    )
    gestor_combate = GestorCombateNarrativo(tmp_path / "comb")
    combate = CombateNarrativo(id="combate_1", campaña_id=camp, personaje_id="tyr")
    gestor_combate.guardar(combate)
    gestor_combate.marcar_activo(combate)

    class _ClienteSyncYStream:
        def __init__(self) -> None:
            self.llamadas: list[list[dict[str, object]]] = []

        def chat(self, messages: list[dict[str, object]], **kwargs: object) -> RespuestaLLM:
            self.llamadas.append([dict(m) for m in messages])
            return RespuestaLLM(content="Respuesta síncrona.")

    cliente_sync = _ClienteSyncYStream()
    sesion_sync = Sesion.crear(tmp_path / "sesiones", id="s-plan-sync")
    agente_sync = AgenteDM(
        cliente_sync,
        RegistroHerramientas(),
        sesion_sync,
        system_prompt="SYSTEM-BASE",
        constructor_memoria=ConstructorContextoMemoria(memoria),
        campaña_id=camp,
        gestor_combate=gestor_combate,
        skills_activas={"zeta": "Regla Z", "alfa": "Regla A"},
    )
    agente_sync.responder("Turno 1")
    hash_t1 = agente_sync.ultimo_prefix_hash
    assert hash_t1 is not None and len(hash_t1) == 16

    msgs_t1 = cliente_sync.llamadas[0]
    assert [m["role"] for m in msgs_t1] == ["system", "user"]
    sys_t1 = str(msgs_t1[0]["content"])
    assert sys_t1.index("[SKILL:alfa]") < sys_t1.index("[SKILL:zeta]")
    assert sys_t1.index("[SKILL:zeta]") < sys_t1.index("Antorcha")
    assert sys_t1.index("Antorcha") < sys_t1.index("CONTEXTO OPERATIVO ACTUAL")

    # Mutar la memoria entre turnos cambia el bloque dinámico pero mantiene prefijo y hash.
    memoria.registrar_entrada(
        crear_entrada(camp, "decision", "Tyr abre la verja oxidada.", titulo="Verja")
    )
    cliente_stream, peticiones_stream = _cliente_sse_secuencia(
        [_paquetes_por_linea("texto_simple.sse")]
    )
    agente_stream = AgenteDM(
        cliente_stream,
        RegistroHerramientas(),
        sesion_sync,
        system_prompt="SYSTEM-BASE",
        constructor_memoria=ConstructorContextoMemoria(memoria),
        campaña_id=camp,
        gestor_combate=gestor_combate,
        skills_activas={"alfa": "Regla A", "zeta": "Regla Z"},
    )
    agente_stream.responder_stream("Turno 2")
    assert agente_stream.ultimo_prefix_hash == hash_t1

    msgs_t2 = peticiones_stream[0]["messages"]
    assert isinstance(msgs_t2, list)
    assert [m["role"] for m in msgs_t2] == ["system", "user", "assistant", "user"]
    sys_t2 = str(msgs_t2[0]["content"])
    plan = agente_stream.plan_contexto()
    assert sys_t1.startswith(plan.prefijo_estable)
    assert sys_t2.startswith(plan.prefijo_estable)
    assert "Verja" in sys_t2


def test_streaming_emite_chunks_progresivos_durante_narracion_con_tools(tmp_path: Path) -> None:
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())

    narracion = (
        "La lluvia golpea las losas del atrio mientras Bren observa las sombras "
        "junto a la puerta de bronce."
    )
    paquetes = _paquetes_sse_texto(narracion, tamano=15)
    traza: list[str] = []
    cliente, peticiones = _cliente_sse_secuencia([paquetes], traza=traza)
    sesion = Sesion.crear(tmp_path / "sesiones", id="s-progresivo")
    agente = AgenteDM(cliente, registro, sesion, system_prompt="SYSTEM-DM")

    recibidos: list[str] = []

    def on_chunk(delta: str) -> None:
        recibidos.append(delta)
        traza.append(f"chunk:{len(recibidos)}")

    salida = agente.responder_stream("Observo el atrio.", on_chunk=on_chunk)

    assert salida == narracion
    assert "".join(recibidos) == narracion
    assert len(recibidos) >= 3
    assert len(peticiones) == 1
    # El primer chunk (volcado del umbral) y los siguientes se emiten antes de terminar el stream.
    ultimo_net = f"net:{len(paquetes) - 1}"
    assert traza.index("chunk:1") < traza.index(ultimo_net)
    assert traza.index(f"chunk:{len(recibidos)}") < traza.index(ultimo_net)


def test_agente_recupera_json_mal_formado_en_tool_call_stream(tmp_path: Path) -> None:
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())

    sse_args_rotos = [
        (
            b'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"c1",'
            b'"function":{"name":"dados_tirar","arguments":"{rota"}}]},"finish_reason":"tool_calls"}]}\n'
        ),
        b"data: [DONE]\n",
    ]
    cliente, peticiones = _cliente_sse_secuencia(
        [sse_args_rotos, _paquetes_por_linea("texto_simple.sse")]
    )
    sesion = Sesion.crear(tmp_path / "sesiones", id="s-json-roto")
    agente = AgenteDM(cliente, registro, sesion, system_prompt="SYSTEM-DM")

    recibidos: list[str] = []
    salida = agente.responder_stream("Tira un dado", on_chunk=recibidos.append)

    assert salida == "Hola mundo."
    assert recibidos == ["Hola", " mundo", "."]
    assert len(peticiones) == 2
    assert [ev["tipo"] for ev in sesion.historial()] == ["user", "assistant"]
