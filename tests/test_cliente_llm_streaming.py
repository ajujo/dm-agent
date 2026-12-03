"""Tests offline de `ClienteLLM.chat_stream` con `httpx.MockTransport` y fixtures SSE (DM-13)."""

from __future__ import annotations

import ast
import json
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

import dm_agent.llm as llm_pkg
from dm_agent.llm.cliente import (
    ClienteLLM,
    EndpointLLM,
    ErrorConexionLLM,
    ErrorRespuestaLLM,
    PerfilLLM,
)
from dm_agent.llm.streaming import (
    ChunkTexto,
    FinRespuesta,
    FragmentoToolCall,
    ToolCallCompleta,
)

_FIXTURES = Path(__file__).parent / "fixtures" / "sse"


class _StreamTroceado(httpx.SyncByteStream):
    """Emite bytes en trozos fijos o fallando tras `fallar_tras_trozos` entregas."""

    def __init__(
        self,
        contenido: bytes,
        *,
        tamano_trozo: int = 13,
        fallar_tras_trozos: int | None = None,
        error_en_stream: Exception | None = None,
    ) -> None:
        self._contenido = contenido
        self._tamano_trozo = tamano_trozo
        self._fallar_tras_trozos = fallar_tras_trozos
        self._error_en_stream = error_en_stream

    def __iter__(self) -> Iterator[bytes]:
        for entregados, inicio in enumerate(range(0, len(self._contenido), self._tamano_trozo)):
            if self._fallar_tras_trozos is not None and entregados >= self._fallar_tras_trozos:
                assert self._error_en_stream is not None
                raise self._error_en_stream
            yield self._contenido[inicio : inicio + self._tamano_trozo]


def _leer_fixture(nombre: str) -> bytes:
    return (_FIXTURES / nombre).read_bytes()


def _cliente_local(handler) -> ClienteLLM:
    perfil = PerfilLLM(
        nombre="local_test",
        endpoint="local",
        modelo="modelo-local",
        max_tokens=256,
        temperatura=0.4,
        top_p=0.9,
    )
    endpoint = EndpointLLM(nombre="local", base_url="http://localhost:8000/v1")
    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    return ClienteLLM(perfil, endpoint, http_client=http_client)


def test_chat_stream_texto_simple_y_payload_stream_true() -> None:
    capturado: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        capturado["url"] = str(request.url)
        capturado["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamTroceado(_leer_fixture("texto_simple.sse"), tamano_trozo=19),
        )

    cliente = _cliente_local(handler)
    eventos = list(cliente.chat_stream([{"role": "user", "content": "Saluda"}]))

    assert capturado["url"] == "http://localhost:8000/v1/chat/completions"
    body = capturado["body"]
    assert isinstance(body, dict)
    assert body["stream"] is True
    assert body["model"] == "modelo-local"

    chunks = [ev for ev in eventos if isinstance(ev, ChunkTexto)]
    assert [c.delta for c in chunks] == ["Hola", " mundo", "."]
    assert isinstance(eventos[-1], FinRespuesta)
    resp = eventos[-1].respuesta
    assert resp.content == "Hola mundo."
    assert resp.finish_reason == "stop"
    assert resp.modelo == "modelo-local"
    assert resp.uso == {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}


def test_chat_stream_soporta_fragmentacion_arbitraria_y_utf8() -> None:
    sse_utf8 = (
        'data: {"model":"m","choices":[{"delta":{"content":"¡Ábrete, "},"finish_reason":null}]}\n\n'
        'data: {"model":"m","choices":[{"delta":{"content":"cripta!"},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n"
    ).encode()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamTroceado(sse_utf8, tamano_trozo=7),
        )

    cliente = _cliente_local(handler)
    eventos = list(cliente.chat_stream([{"role": "user", "content": "Abre"}]))
    deltas = [ev.delta for ev in eventos if isinstance(ev, ChunkTexto)]
    assert deltas == ["¡Ábrete, ", "cripta!"]
    assert isinstance(eventos[-1], FinRespuesta)
    assert eventos[-1].respuesta.content == "¡Ábrete, cripta!"


def test_chat_stream_tool_call_partida_solo_completa_al_cierre() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamTroceado(_leer_fixture("tool_call_partida.sse"), tamano_trozo=11),
        )

    cliente = _cliente_local(handler)
    eventos = list(cliente.chat_stream([{"role": "user", "content": "Tira 1d20+3"}]))

    fragmentos = [ev for ev in eventos if isinstance(ev, FragmentoToolCall)]
    completas = [ev for ev in eventos if isinstance(ev, ToolCallCompleta)]
    assert len(fragmentos) == 4
    assert len(completas) == 1
    assert eventos.index(completas[0]) > eventos.index(fragmentos[-1])
    tc = completas[0].tool_call
    assert tc.id == "call_abc"
    assert tc.nombre_api == "dados_tirar"
    assert tc.argumentos == {"expresion": "1d20+3"}

    assert isinstance(eventos[-1], FinRespuesta)
    assert eventos[-1].respuesta.tiene_tool_calls is True
    assert eventos[-1].respuesta.finish_reason == "tool_calls"


def test_chat_stream_dos_tool_calls_y_keepalive() -> None:
    def handler_dos(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamTroceado(_leer_fixture("dos_tool_calls.sse"), tamano_trozo=17),
        )

    eventos_dos = list(_cliente_local(handler_dos).chat_stream([{"role": "user", "content": "x"}]))
    completas = [ev.tool_call for ev in eventos_dos if isinstance(ev, ToolCallCompleta)]
    assert [(tc.id, tc.nombre_api, tc.argumentos) for tc in completas] == [
        ("call_a", "dados_tirar", {"expresion": "1d6"}),
        ("call_b", "ficha_ver", {"id": "pj-1"}),
    ]

    def handler_keep(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamTroceado(_leer_fixture("keepalive_usage.sse"), tamano_trozo=9),
        )

    eventos_keep = list(
        _cliente_local(handler_keep).chat_stream([{"role": "user", "content": "x"}])
    )
    assert [ev.delta for ev in eventos_keep if isinstance(ev, ChunkTexto)] == ["Uno ", "dos"]
    assert isinstance(eventos_keep[-1], FinRespuesta)
    assert eventos_keep[-1].respuesta.uso == {
        "prompt_tokens": 7,
        "completion_tokens": 2,
        "total_tokens": 9,
    }


def test_chat_stream_opencode_envia_bearer_y_sanea_api_key_en_errores(
    raiz_proyecto: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secreto = "opencode-secreto-stream-777"
    monkeypatch.setenv("OPENCODE_API_KEY", secreto)

    capturado: dict[str, object] = {}

    def handler_ok(request: httpx.Request) -> httpx.Response:
        capturado["url"] = str(request.url)
        capturado["auth"] = request.headers.get("Authorization")
        capturado["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamTroceado(_leer_fixture("texto_simple.sse"), tamano_trozo=23),
        )

    cliente_ok = ClienteLLM.desde_config(
        "opencode_deepseek_flash",
        config_dir=raiz_proyecto / "config",
        ruta_env=tmp_path / ".env",
        http_client=httpx.Client(transport=httpx.MockTransport(handler_ok)),
    )
    eventos = list(cliente_ok.chat_stream([{"role": "user", "content": "Hola"}]))
    assert capturado["url"] == "https://opencode.ai/zen/go/v1/chat/completions"
    assert capturado["auth"] == f"Bearer {secreto}"
    assert isinstance(capturado["body"], dict)
    assert capturado["body"]["stream"] is True
    assert isinstance(eventos[-1], FinRespuesta)
    assert eventos[-1].respuesta.content == "Hola mundo."

    def handler_401(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "unauthorized"})

    cliente_401 = ClienteLLM.desde_config(
        "opencode_deepseek_flash",
        config_dir=raiz_proyecto / "config",
        ruta_env=tmp_path / ".env",
        http_client=httpx.Client(transport=httpx.MockTransport(handler_401)),
    )
    with pytest.raises(ErrorConexionLLM) as exc_http:
        list(cliente_401.chat_stream([{"role": "user", "content": "Hola"}]))
    assert "HTTP 401" in str(exc_http.value)
    assert secreto not in str(exc_http.value)

    def handler_connect(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"fallo de red con token {secreto}", request=request)

    cliente_connect = ClienteLLM.desde_config(
        "opencode_deepseek_flash",
        config_dir=raiz_proyecto / "config",
        ruta_env=tmp_path / ".env",
        http_client=httpx.Client(transport=httpx.MockTransport(handler_connect)),
    )
    with pytest.raises(ErrorConexionLLM) as exc_conn:
        list(cliente_connect.chat_stream([{"role": "user", "content": "Hola"}]))
    assert secreto not in str(exc_conn.value)
    assert "***" in str(exc_conn.value)

    def handler_corte_mid_stream(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamTroceado(
                _leer_fixture("texto_simple.sse"),
                tamano_trozo=25,
                fallar_tras_trozos=1,
                error_en_stream=httpx.ReadError(
                    f"corte mid-stream con clave {secreto}", request=request
                ),
            ),
        )

    cliente_mid = ClienteLLM.desde_config(
        "opencode_deepseek_flash",
        config_dir=raiz_proyecto / "config",
        ruta_env=tmp_path / ".env",
        http_client=httpx.Client(transport=httpx.MockTransport(handler_corte_mid_stream)),
    )
    with pytest.raises(ErrorConexionLLM) as exc_mid:
        list(cliente_mid.chat_stream([{"role": "user", "content": "Hola"}]))
    assert secreto not in str(exc_mid.value)
    assert "***" in str(exc_mid.value)


def test_chat_stream_errores_sse_devuelven_error_respuesta() -> None:
    def handler_mal_json(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamTroceado(b'data: {"choices":\n\n', tamano_trozo=8),
        )

    with pytest.raises(ErrorRespuestaLLM):
        list(_cliente_local(handler_mal_json).chat_stream([{"role": "user", "content": "x"}]))

    sse_args_rotos = (
        b'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"c1",'
        b'"function":{"name":"dados_tirar","arguments":"{rota"}}]},"finish_reason":"tool_calls"}]}\n\n'
        b"data: [DONE]\n"
    )

    def handler_args_rotos(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamTroceado(sse_args_rotos, tamano_trozo=12),
        )

    with pytest.raises(ErrorRespuestaLLM):
        list(_cliente_local(handler_args_rotos).chat_stream([{"role": "user", "content": "x"}]))


def test_llm_init_no_importa_httpx_y_reexporta_perezoso() -> None:
    assert llm_pkg.__file__ is not None
    fuente = Path(llm_pkg.__file__).read_text(encoding="utf-8")
    arbol = ast.parse(fuente)

    directos: set[str] = set()
    for nodo in arbol.body:
        if isinstance(nodo, ast.Import):
            directos.update(alias.name.split(".")[0] for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            directos.add(nodo.module.split(".")[0])

    assert "httpx" not in directos
    assert "dm_agent" not in directos
    assert "import httpx" not in fuente
    assert llm_pkg.ChunkTexto is ChunkTexto
    assert llm_pkg.ClienteLLM is ClienteLLM


def test_chat_stream_opencode_session_header_y_detalle_http_saneado() -> None:
    secreto = "clave-stream-secreta"
    vistos: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        vistos.append(request.headers.get("x-opencode-session"))
        return httpx.Response(400, text=f"MissingSessionID {secreto}")

    cliente = ClienteLLM(
        PerfilLLM(nombre="p", endpoint="opencode_go", modelo="m"),
        EndpointLLM(
            nombre="opencode_go",
            base_url="https://opencode.ai/zen/go/v1",
            backend="opencode-go",
        ),
        api_key=secreto,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    for _ in range(2):
        with pytest.raises(ErrorConexionLLM) as exc:
            list(cliente.chat_stream([{"role": "user", "content": "Hola"}]))
        assert "MissingSessionID" in str(exc.value)
        assert secreto not in str(exc.value)
    assert vistos[0] and vistos[0] == vistos[1]


def test_local_no_envia_x_opencode_session() -> None:
    vistos: list[bool] = []

    def handler(request: httpx.Request) -> httpx.Response:
        vistos.append("x-opencode-session" in request.headers)
        return httpx.Response(500)

    cliente = _cliente_local(handler)
    with pytest.raises(ErrorConexionLLM):
        cliente.chat([{"role": "user", "content": "Hola"}])
    assert vistos == [False]
