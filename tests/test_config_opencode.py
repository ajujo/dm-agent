"""Tests offline para el endpoint opcional OpenCode Go (`DM-12B`).

Valida:
- Política local-first intacta (`permitir_cloud: false`, `perfil_por_defecto: "rapido"`,
  endpoint `opencode_go` con `desactivado: true` y `check_perfil` en verde).
- `.gitignore` ignora `.env`.
- Resolución segura de `OPENCODE_API_KEY` desde `os.environ` o `.env` sin mutar `os.environ`.
- Smoke test con `httpx.MockTransport`: uso explícito de `opencode_deepseek_flash` sin
  bloquearse por `desactivado: true`, cabecera `Authorization: Bearer ...` y cero fugas
  de la clave en excepciones HTTP o de red.

Smoke manual opcional (requiere `OPENCODE_API_KEY` real en entorno o `.env` local):
    dm-agent --perfil opencode_deepseek_flash
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pytest

from dm_agent.config.entorno import leer_dotenv, resolver_api_key
from dm_agent.config.validacion import validar_directorio_config
from dm_agent.llm.cliente import ClienteLLM, ErrorConexionLLM, ErrorConfiguracionLLM


def test_config_real_mantiene_local_first_y_opencode_desactivado(raiz_proyecto: Path):
    config_dir = raiz_proyecto / "config"
    proyecto = json.loads((config_dir / "proyecto.json").read_text(encoding="utf-8"))
    modelos = json.loads((config_dir / "modelos.json").read_text(encoding="utf-8"))
    perfiles = json.loads((config_dir / "perfiles.json").read_text(encoding="utf-8"))

    assert proyecto["permitir_cloud"] is False
    assert proyecto["perfil_por_defecto"] == "rapido"

    opencode_ep = modelos["endpoints"]["opencode_go"]
    assert opencode_ep["base_url"] == "https://opencode.ai/zen/go/v1"
    assert opencode_ep["tipo"] == "openai-compatible"
    assert opencode_ep["backend"] == "opencode-go"
    assert opencode_ep["api_key_env"] == "OPENCODE_API_KEY"
    assert opencode_ep["desactivado"] is True

    perfil = perfiles["perfiles"]["opencode_deepseek_flash"]
    assert perfil["endpoint"] == "opencode_go"
    assert perfil["modelo"] == "deepseek-v4.1-flash"
    assert perfil["max_tokens"] == 2048
    assert perfil["temperatura"] == 0.7
    assert perfil["top_p"] == 0.9

    assert validar_directorio_config(config_dir) == []


def test_gitignore_ignora_dotenv(raiz_proyecto: Path):
    lineas = {
        linea.strip()
        for linea in (raiz_proyecto / ".gitignore").read_text(encoding="utf-8").splitlines()
    }
    assert ".env" in lineas
    assert "!.env.example" in lineas


def test_resolver_api_key_prioriza_entorno_y_cae_a_dotenv_sin_mutar_environ(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    ruta_env = tmp_path / ".env"
    ruta_env.write_text(
        "# Comentario\nexport OPENCODE_API_KEY=\"clave-desde-dotenv\"\nOTRA='valor-simple'\n",
        encoding="utf-8",
    )

    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    assert leer_dotenv(ruta_env) == {
        "OPENCODE_API_KEY": "clave-desde-dotenv",
        "OTRA": "valor-simple",
    }
    assert resolver_api_key("OPENCODE_API_KEY", ruta_env=ruta_env) == "clave-desde-dotenv"
    assert "OPENCODE_API_KEY" not in os.environ

    monkeypatch.setenv("OPENCODE_API_KEY", "clave-desde-environ")
    assert resolver_api_key("OPENCODE_API_KEY", ruta_env=ruta_env) == "clave-desde-environ"


def test_opencode_sin_api_key_lanza_error_configuracion(
    raiz_proyecto: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    ruta_env = tmp_path / ".env"

    with pytest.raises(ErrorConfiguracionLLM) as exc_info:
        ClienteLLM.desde_config(
            "opencode_deepseek_flash",
            config_dir=raiz_proyecto / "config",
            ruta_env=ruta_env,
        )

    assert "OPENCODE_API_KEY" in str(exc_info.value)


def test_opencode_smoke_mock_desde_dotenv_y_envia_bearer(
    raiz_proyecto: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    ruta_env = tmp_path / ".env"
    ruta_env.write_text("OPENCODE_API_KEY=opencode-secreto-test-999\n", encoding="utf-8")

    capturado: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        capturado["url"] = str(request.url)
        capturado["auth"] = request.headers.get("Authorization")
        capturado["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-opencode-smoke",
                "model": "deepseek-v4.1-flash",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": "La antorcha ilumina la cripta.",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20},
            },
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    cliente = ClienteLLM.desde_config(
        "opencode_deepseek_flash",
        config_dir=raiz_proyecto / "config",
        ruta_env=ruta_env,
        http_client=http_client,
    )
    assert cliente.endpoint.desactivado is True

    resp = cliente.chat([{"role": "user", "content": "Enciendo una antorcha."}])
    assert capturado["url"] == "https://opencode.ai/zen/go/v1/chat/completions"
    assert capturado["auth"] == "Bearer opencode-secreto-test-999"
    assert capturado["body"]["model"] == "deepseek-v4.1-flash"
    assert resp.content == "La antorcha ilumina la cripta."


def test_opencode_no_filtra_api_key_en_errores_http_ni_red(
    raiz_proyecto: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    secreto = "secreto-ultrasecreto-xyz"
    monkeypatch.setenv("OPENCODE_API_KEY", secreto)

    def handler_http_error(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "unauthorized"})

    cliente_http_err = ClienteLLM.desde_config(
        "opencode_deepseek_flash",
        config_dir=raiz_proyecto / "config",
        ruta_env=tmp_path / ".env",
        http_client=httpx.Client(transport=httpx.MockTransport(handler_http_error)),
    )
    with pytest.raises(ErrorConexionLLM) as exc_http:
        cliente_http_err.chat([{"role": "user", "content": "Hola"}])
    assert secreto not in str(exc_http.value)

    def handler_red_error(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"fallo de red con token {secreto}", request=request)

    cliente_red_err = ClienteLLM.desde_config(
        "opencode_deepseek_flash",
        config_dir=raiz_proyecto / "config",
        ruta_env=tmp_path / ".env",
        http_client=httpx.Client(transport=httpx.MockTransport(handler_red_error)),
    )
    with pytest.raises(ErrorConexionLLM) as exc_red:
        cliente_red_err.chat([{"role": "user", "content": "Hola"}])
    assert secreto not in str(exc_red.value)


def test_opencode_envia_x_opencode_session_estable_y_detalle_http_saneado(
    raiz_proyecto: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    secreto = "secreto-ultrasecreto-xyz"
    monkeypatch.setenv("OPENCODE_API_KEY", secreto)
    sesiones: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sesiones.append(request.headers.get("x-opencode-session"))
        return httpx.Response(400, text=f"MissingSessionID eco {secreto} " + "x" * 500)

    cliente = ClienteLLM.desde_config(
        "opencode_deepseek_flash",
        config_dir=raiz_proyecto / "config",
        ruta_env=tmp_path / ".env",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    for _ in range(2):
        with pytest.raises(ErrorConexionLLM) as exc:
            cliente.chat([{"role": "user", "content": "Hola"}])
        assert "HTTP 400" in str(exc.value)
        assert "MissingSessionID" in str(exc.value)
        assert secreto not in str(exc.value)
        assert len(str(exc.value).rsplit(": ", 1)[-1]) <= 240 + 5

    assert sesiones[0] and sesiones[0] == sesiones[1]

    fijo = ClienteLLM(
        cliente.perfil,
        cliente.endpoint,
        session_id="sesion-fija",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(ErrorConexionLLM):
        fijo.chat([{"role": "user", "content": "Hola"}])
    assert sesiones[-1] == "sesion-fija"
