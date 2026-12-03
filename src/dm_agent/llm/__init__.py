"""Cliente LLM OpenAI-compatible y streaming SSE (Fase 2 / DM-11 / DM-13).

Las re-exportaciones públicas se resuelven bajo demanda (PEP 562) para que
importar ``dm_agent.llm.streaming`` no arrastre ``httpx`` ni ``pydantic``.
"""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from dm_agent.llm.cliente import (
        ClienteLLM,
        EndpointLLM,
        ErrorConexionLLM,
        ErrorConfiguracionLLM,
        ErrorLLM,
        ErrorRespuestaLLM,
        MensajeChat,
        PerfilLLM,
        RespuestaLLM,
        ToolCall,
        crear_cliente,
    )
    from dm_agent.llm.streaming import (
        AcumuladorStreamLLM,
        ChunkTexto,
        ErrorSSE,
        EventoStreamLLM,
        FinRespuesta,
        FragmentoToolCall,
        ToolCallCompleta,
        parsear_linea_sse,
    )

_EXPORTACIONES: dict[str, str] = {
    "ClienteLLM": "dm_agent.llm.cliente",
    "EndpointLLM": "dm_agent.llm.cliente",
    "ErrorConexionLLM": "dm_agent.llm.cliente",
    "ErrorConfiguracionLLM": "dm_agent.llm.cliente",
    "ErrorLLM": "dm_agent.llm.cliente",
    "ErrorRespuestaLLM": "dm_agent.llm.cliente",
    "MensajeChat": "dm_agent.llm.cliente",
    "PerfilLLM": "dm_agent.llm.cliente",
    "RespuestaLLM": "dm_agent.llm.cliente",
    "ToolCall": "dm_agent.llm.cliente",
    "crear_cliente": "dm_agent.llm.cliente",
    "AcumuladorStreamLLM": "dm_agent.llm.streaming",
    "ChunkTexto": "dm_agent.llm.streaming",
    "ErrorSSE": "dm_agent.llm.streaming",
    "EventoStreamLLM": "dm_agent.llm.streaming",
    "FinRespuesta": "dm_agent.llm.streaming",
    "FragmentoToolCall": "dm_agent.llm.streaming",
    "ToolCallCompleta": "dm_agent.llm.streaming",
    "parsear_linea_sse": "dm_agent.llm.streaming",
}

__all__ = [
    "AcumuladorStreamLLM",
    "ChunkTexto",
    "ClienteLLM",
    "EndpointLLM",
    "ErrorConexionLLM",
    "ErrorConfiguracionLLM",
    "ErrorLLM",
    "ErrorRespuestaLLM",
    "ErrorSSE",
    "EventoStreamLLM",
    "FinRespuesta",
    "FragmentoToolCall",
    "MensajeChat",
    "PerfilLLM",
    "RespuestaLLM",
    "ToolCall",
    "ToolCallCompleta",
    "crear_cliente",
    "parsear_linea_sse",
]


def __getattr__(name: str) -> Any:
    modulo_nombre = _EXPORTACIONES.get(name)
    if modulo_nombre is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    modulo = import_module(modulo_nombre)
    return getattr(modulo, name)
