"""Tests offline de integración de streaming SSE en CLI/REPL (`DM-14`)."""

from __future__ import annotations

import functools
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from dm_agent import cli
from dm_agent.cli import _crear_parser
from dm_agent.esquemas import Campaña
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.nucleo.bucle import SesionInteractiva, repl
from dm_agent.nucleo.turno_durable import ErrorTurnoDurable
from dm_agent.persistencia.sesion import _bytes_apertura
from tests._r1_05_harness import w6

CAMPAÑA = "campana_cli_stream"
SID = "sesion-cli-stream"
PJ = "pj:tyr"


class _StreamBytes(httpx.SyncByteStream):
    def __init__(self, paquetes: list[bytes]) -> None:
        self._paquetes = paquetes

    def __iter__(self) -> Iterator[bytes]:
        yield from self._paquetes


def _paquetes_sse_texto(chunks: list[str], *, modelo: str = "modelo-prueba") -> list[bytes]:
    lineas = [
        f'data: {{"model":"{modelo}","choices":[{{"delta":{{"role":"assistant"}},"finish_reason":null}}]}}\n'
    ]
    for trozo in chunks:
        payload = json.dumps({"model": modelo, "choices": [{"delta": {"content": trozo}}]})
        lineas.append(f"data: {payload}\n")
    lineas.append(f'data: {{"model":"{modelo}","choices":[{{}},"finish_reason":"stop"]}}\n')
    lineas[-1] = (
        f'data: {{"model":"{modelo}","choices":[{{"delta":{{}},"finish_reason":"stop"}}]}}\n\n'
    )
    lineas.append("data: [DONE]\n")
    return [linea.encode("utf-8") for linea in lineas]


def _paquetes_sse_tool_call_fragmentada(
    nombre_api: str,
    argumentos: dict[str, Any],
    *,
    texto_previo: str = "",
    call_id: str = "call_stream_1",
    modelo: str = "modelo-prueba",
) -> list[bytes]:
    lineas = [
        f'data: {{"model":"{modelo}","choices":[{{"delta":{{"role":"assistant"}},"finish_reason":null}}]}}\n'
    ]
    if texto_previo:
        payload_txt = json.dumps(
            {"model": modelo, "choices": [{"delta": {"content": texto_previo}}]}
        )
        lineas.append(f"data: {payload_txt}\n")
    args_json = json.dumps(argumentos, ensure_ascii=False)
    mitad = max(1, len(args_json) // 2)
    parte_1 = args_json[:mitad]
    parte_2 = args_json[mitad:]
    tc_1 = {
        "model": modelo,
        "choices": [
            {
                "delta": {
                    "tool_calls": [
                        {
                            "index": 0,
                            "id": call_id,
                            "type": "function",
                            "function": {"name": nombre_api, "arguments": parte_1},
                        }
                    ]
                }
            }
        ],
    }
    tc_2 = {
        "model": modelo,
        "choices": [
            {
                "delta": {
                    "tool_calls": [
                        {
                            "index": 0,
                            "function": {"arguments": parte_2},
                        }
                    ]
                }
            }
        ],
    }
    lineas.append(f"data: {json.dumps(tc_1)}\n")
    lineas.append(f"data: {json.dumps(tc_2)}\n")
    lineas.append(
        f'data: {{"model":"{modelo}","choices":[{{"delta":{{}},"finish_reason":"tool_calls"}}]}}\n\n'
    )
    lineas.append("data: [DONE]\n")
    return [linea.encode("utf-8") for linea in lineas]


def _escribir_config(tmp_path: Path) -> Path:
    config = tmp_path / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "modelos.json").write_text(
        json.dumps(
            {
                "version": 1,
                "endpoints": {
                    "local": {
                        "base_url": "http://127.0.0.1:1/v1",
                        "tipo": "openai-compatible",
                        "backend": "vllm",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (config / "perfiles.json").write_text(
        json.dumps(
            {
                "version": 1,
                "perfiles": {
                    "rapido": {
                        "endpoint": "local",
                        "modelo": "modelo-prueba",
                        "max_tokens": 128,
                        "temperatura": 0.7,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (config / "proyecto.json").write_text(
        json.dumps(
            {
                "nombre": "p",
                "perfil_por_defecto": "rapido",
                "rutas": {"storage": str(tmp_path)},
            }
        ),
        encoding="utf-8",
    )
    return config


def _ficha() -> Ficha:
    return Ficha(
        id=PJ,
        nombre="Tyr",
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16, destreza=12, constitucion=14, inteligencia=10, sabiduria=12, carisma=10
        ),
        hp_max=20,
        hp_actual=15,
        ca=16,
        bonificador_competencia=2,
        xp=0,
        condiciones=[],
        inventario=[],
        notas="",
    )


def _montar_storage_durable(tmp_path: Path) -> None:
    w6.montar_campaña(
        tmp_path,
        campaña_id=CAMPAÑA,
        sesion_id=SID,
        cabecera=_bytes_apertura(CAMPAÑA, w6.TIMESTAMP),
    )
    gestor = GestorEstado(tmp_path)
    gestor.guardar_ficha(CAMPAÑA, _ficha())
    gestor.escribir_meta_por_texto(
        CAMPAÑA, texto_meta_persistido(Campaña(id=CAMPAÑA, nombre=CAMPAÑA))
    )


def _crear_sesion_con_mock(
    tmp_path: Path,
    handler: Any,
    *,
    stream: bool = True,
    config_dir: Path | None = None,
    perfil: str | None = None,
    ruta_env: Path | None = None,
) -> SesionInteractiva:
    _montar_storage_durable(tmp_path)
    cfg = config_dir if config_dir is not None else _escribir_config(tmp_path)
    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    si = SesionInteractiva(
        perfil=perfil,
        config_dir=cfg,
        http_client=http_client,
        storage_dir=tmp_path,
        campaña=CAMPAÑA,
        stream=stream,
    )
    if ruta_env is not None:
        from dm_agent.llm.cliente import ClienteLLM

        cliente_env = ClienteLLM.desde_config(
            si.perfil, config_dir=cfg, ruta_env=ruta_env, http_client=http_client
        )
        si.cliente = cliente_env
        si.resumidor.cliente = cliente_env
        si.cierre.cliente = cliente_env
    si.continuar_ultima()
    return si


# --- 1. Flags CLI (--stream / --no-stream) -----------------------------------


def test_parser_flags_stream_por_defecto_y_mutuamente_excluyentes() -> None:
    parser = _crear_parser()
    assert parser.parse_args([]).stream is True
    assert parser.parse_args(["--stream"]).stream is True
    assert parser.parse_args(["--no-stream"]).stream is False

    args_combo = parser.parse_args(
        [
            "--perfil",
            "opencode_deepseek_flash",
            "--campaña",
            CAMPAÑA,
            "--continuar",
            "--debug",
            "--no-stream",
        ]
    )
    assert args_combo.perfil == "opencode_deepseek_flash"
    assert args_combo.campaña == CAMPAÑA
    assert args_combo.continuar is True
    assert args_combo.debug is True
    assert args_combo.stream is False

    with pytest.raises(SystemExit):
        parser.parse_args(["--stream", "--no-stream"])


def test_cli_main_propaga_flag_stream_a_sesion_interactiva(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _montar_storage_durable(tmp_path)
    config = _escribir_config(tmp_path)
    capturado: list[SesionInteractiva] = []

    def _factory(**kwargs: Any) -> SesionInteractiva:
        si = SesionInteractiva(
            config_dir=config,
            http_client=httpx.Client(
                transport=httpx.MockTransport(lambda _req: httpx.Response(200, json={}))
            ),
            storage_dir=tmp_path,
            campaña=CAMPAÑA,
            **{k: v for k, v in kwargs.items() if k != "campaña"},
        )
        capturado.append(si)
        return si

    monkeypatch.setattr(cli, "SesionInteractiva", _factory)
    monkeypatch.setattr(cli, "repl", lambda _ctx: 0)

    assert cli.main([]) == 0
    assert cli.main(["--stream"]) == 0
    assert cli.main(["--no-stream"]) == 0
    assert [s.stream for s in capturado] == [True, True, False]


# --- 2. SesionInteractiva no-durable (AgenteDM.responder_stream vs responder) -


def test_sesion_interactiva_no_durable_respeta_stream_y_no_stream(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    peticiones: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        peticiones.append(body)
        if body.get("stream"):
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                stream=_StreamBytes(_paquetes_sse_texto(["Luz", " en la", " cripta."])),
            )
        return httpx.Response(
            200,
            json={
                "model": "modelo-prueba",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "Respuesta síncrona."},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    si_stream = _crear_sesion_con_mock(tmp_path / "s1", handler, stream=True)
    monkeypatch.setattr(si_stream, "_turno_durable", lambda: None)
    chunks: list[str] = []
    salida_stream = si_stream.procesar("Miro alrededor.", on_chunk=chunks.append)
    assert salida_stream == "Luz en la cripta."
    assert chunks == ["Luz", " en la", " cripta."]
    assert peticiones[0]["stream"] is True

    si_sync = _crear_sesion_con_mock(tmp_path / "s2", handler, stream=False)
    monkeypatch.setattr(si_sync, "_turno_durable", lambda: None)
    chunks_sync: list[str] = []
    salida_sync = si_sync.procesar("Miro alrededor.", on_chunk=chunks_sync.append)
    assert salida_sync == "Respuesta síncrona."
    assert chunks_sync == []
    assert peticiones[1]["stream"] is False


# --- 3. SesionInteractiva + TurnoDurable con barrera mecánica ----------------


def test_turno_durable_stream_barrera_no_emite_chunks_en_ronda_tool_call(tmp_path: Path) -> None:
    peticiones: list[dict[str, Any]] = []
    fases_chunk: list[tuple[int, str]] = []
    respuestas = [
        _paquetes_sse_tool_call_fragmentada(
            "ficha_leer",
            {"campaña_id": CAMPAÑA, "personaje_id": PJ},
            texto_previo="Voy a consultar la ficha antes de narrar...",
        ),
        _paquetes_sse_texto(["Tyr", " aprieta", " su espada."]),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        peticiones.append(body)
        paquetes = respuestas.pop(0)
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamBytes(paquetes),
        )

    si = _crear_sesion_con_mock(tmp_path, handler, stream=True)
    assert si.agente is not None
    cliente_original = si.agente.cliente

    def on_chunk(delta: str) -> None:
        fases_chunk.append((len(peticiones), delta))

    salida = si.procesar("Reviso cómo está Tyr.", on_chunk=on_chunk)

    assert salida == "Tyr aprieta su espada."
    assert len(peticiones) == 2
    assert all(p["stream"] is True for p in peticiones)
    # Ningún chunk se emitió durante la ronda 1 (tool call + texto previo retenido).
    assert fases_chunk == [(2, "Tyr"), (2, " aprieta"), (2, " su espada.")]
    assert all("consultar la ficha" not in delta for _, delta in fases_chunk)
    # El cliente original quedó restaurado en el agente.
    assert si.agente.cliente is cliente_original
    # Turno durable commiteado correctamente.
    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.turno == 1
    assert not w6.ruta_pending(tmp_path, CAMPAÑA).exists()
    s_bytes = w6.ruta_s(tmp_path, SID).read_bytes()
    assert s_bytes.count(b'"tool_call"') == 1
    assert s_bytes.count(b'"tool_result"') == 1


def test_turno_durable_no_stream_usa_chat_sincrono_y_commitea(tmp_path: Path) -> None:
    peticiones: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        peticiones.append(body)
        return httpx.Response(
            200,
            json={
                "model": "modelo-prueba",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "La puerta permanece sellada."},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    si = _crear_sesion_con_mock(tmp_path, handler, stream=False)
    chunks: list[str] = []
    salida = si.procesar("Examino la puerta.", on_chunk=chunks.append)

    assert salida == "La puerta permanece sellada."
    assert chunks == []
    assert len(peticiones) == 1
    assert peticiones[0]["stream"] is False
    assert GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).turno == 1


# --- 4. Efecto typing con flush inmediato y recuperación de errores en REPL ---


def test_repl_streaming_escribe_en_stdout_con_flush_inmediato(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamBytes(_paquetes_sse_texto(["Eco", " en la", " piedra."])),
        )

    si = _crear_sesion_con_mock(tmp_path, handler, stream=True)

    eventos_stdout: list[tuple[str, str]] = []

    class _StdoutEspia:
        def write(self, texto: str) -> int:
            eventos_stdout.append(("write", texto))
            return len(texto)

        def flush(self) -> None:
            eventos_stdout.append(("flush", ""))

    monkeypatch.setattr(sys, "stdout", _StdoutEspia())
    entradas = iter(["Escucho la sala.", "/salir"])
    codigo = repl(si, leer=lambda _prompt: next(entradas))

    assert codigo == 0
    idx_eco = eventos_stdout.index(("write", "Eco"))
    assert eventos_stdout[idx_eco : idx_eco + 8] == [
        ("write", "Eco"),
        ("flush", ""),
        ("write", " en la"),
        ("flush", ""),
        ("write", " piedra."),
        ("flush", ""),
        ("write", "\n"),
        ("flush", ""),
    ]
    # No se duplicó la respuesta completa después del streaming.
    texto_total = "".join(t for op, t in eventos_stdout if op == "write")
    assert texto_total.count("Eco en la piedra.") == 1


def test_repl_recupera_errores_stream_y_durable_sin_cerrar_sesion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    llamadas = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal llamadas
        llamadas += 1
        if llamadas == 1:
            return httpx.Response(503, json={"error": "temporalmente no disponible"})
        if llamadas == 2:
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                stream=_StreamBytes(_paquetes_sse_texto(["Turno 1 recuperado."])),
            )
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=_StreamBytes(_paquetes_sse_texto(["Sigues adelante."])),
        )

    si = _crear_sesion_con_mock(tmp_path, handler, stream=True)
    assert si.agente is not None
    cliente_original = si.agente.cliente

    lineas: list[str] = []
    chunks: list[str] = []
    entradas = iter(["Primer intento", "Segundo intento", "/salir"])
    codigo = repl(
        si,
        leer=lambda _prompt: next(entradas),
        escribir=lineas.append,
        escribir_chunk=chunks.append,
    )

    assert codigo == 0
    assert any("[error del modelo/endpoint]" in linea for linea in lineas)
    # El turno 2 recupera la unidad interrumpida del turno 1 y completa el turno 2.
    assert chunks == ["Turno 1 recuperado.", "Sigues adelante."]
    assert si.agente.cliente is cliente_original
    assert GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).turno == 2

    # ErrorTurnoDurable también se devuelve sin tumbar el REPL.
    turno = si._turno_durable()
    assert turno is not None

    def _falla_durable(_texto: str) -> str:
        raise ErrorTurnoDurable("unidad bloqueada")

    monkeypatch.setattr(turno, "ejecutar_normal", _falla_durable)
    lineas_err: list[str] = []
    chunks_err: list[str] = []
    entradas_err = iter(["Otro turno", "/salir"])
    codigo_err = repl(
        si,
        leer=lambda _prompt: next(entradas_err),
        escribir=lineas_err.append,
        escribir_chunk=chunks_err.append,
    )
    assert codigo_err == 0
    assert chunks_err == []
    assert any("[error de unidad recuperable] unidad bloqueada" in linea for linea in lineas_err)
    assert si.agente.cliente is cliente_original


# --- 5. Mocks de --perfil opencode_deepseek_flash ----------------------------


@pytest.mark.parametrize("stream_flag", ["--stream", "--no-stream"])
def test_cli_repl_con_perfil_opencode_deepseek_flash_stream_y_no_stream(
    raiz_proyecto: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stream_flag: str,
) -> None:
    monkeypatch.setenv("OPENCODE_API_KEY", "opencode-test-key-dm14")
    _montar_storage_durable(tmp_path)
    config_real = raiz_proyecto / "config"
    config_tmp = tmp_path / "config"
    config_tmp.mkdir(parents=True, exist_ok=True)
    for nombre_cfg in ("modelos.json", "perfiles.json"):
        (config_tmp / nombre_cfg).write_text(
            (config_real / nombre_cfg).read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    proyecto_cfg = json.loads((config_real / "proyecto.json").read_text(encoding="utf-8"))
    proyecto_cfg["rutas"]["storage"] = str(tmp_path)
    (config_tmp / "proyecto.json").write_text(
        json.dumps(proyecto_cfg, ensure_ascii=False),
        encoding="utf-8",
    )
    peticiones: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        peticiones.append(
            {
                "url": str(request.url),
                "auth": request.headers.get("Authorization"),
                "body": body,
            }
        )
        if body.get("stream"):
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                stream=_StreamBytes(
                    _paquetes_sse_texto(["La antorcha", " arde", "."], modelo="deepseek-v4.1-flash")
                ),
            )
        return httpx.Response(
            200,
            json={
                "model": "deepseek-v4.1-flash",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "La antorcha arde."},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    parcial = functools.partial(
        SesionInteractiva,
        config_dir=config_tmp,
        http_client=http_client,
        storage_dir=tmp_path,
    )
    lineas: list[str] = []
    chunks: list[str] = []
    entradas = iter(["Enciendo mi antorcha.", "/salir"])

    monkeypatch.setattr(cli, "SesionInteractiva", parcial)
    monkeypatch.setattr(
        cli,
        "repl",
        lambda ctx: repl(
            ctx,
            leer=lambda _prompt: next(entradas),
            escribir=lineas.append,
            escribir_chunk=chunks.append,
        ),
    )

    codigo = cli.main(
        [
            "--perfil",
            "opencode_deepseek_flash",
            "--campaña",
            CAMPAÑA,
            "--continuar",
            stream_flag,
        ]
    )

    assert codigo == 0
    assert len(peticiones) == 1
    assert peticiones[0]["url"] == "https://opencode.ai/zen/go/v1/chat/completions"
    assert peticiones[0]["auth"] == "Bearer opencode-test-key-dm14"
    assert peticiones[0]["body"]["model"] == "deepseek-v4.1-flash"
    espera_stream = stream_flag == "--stream"
    assert peticiones[0]["body"]["stream"] is espera_stream
    if espera_stream:
        assert chunks == ["La antorcha", " arde", "."]
        assert "La antorcha arde." not in lineas
    else:
        assert chunks == []
        assert "La antorcha arde." in lineas
    assert GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).turno == 1


def test_cli_opencode_sin_api_key_devuelve_error_accionable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    monkeypatch.setattr("dm_agent.config.entorno.leer_dotenv", lambda ruta=None: {})
    codigo = cli.main(["--perfil", "opencode_deepseek_flash"])
    out = capsys.readouterr().out
    assert codigo == 2
    assert "No se pudo iniciar" in out
    assert "Traceback" not in out
