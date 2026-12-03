"""Parser SSE puro y acumulador de eventos LLM (DM-11).

El módulo no importa ``httpx`` ni pydantic: solo ``json`` y dataclasses. Los
tipos ``ToolCall``/``RespuestaLLM`` se importan dentro de los métodos que los
construyen (``finalizar``), y solo bajo ``TYPE_CHECKING`` para las anotaciones.

Eventos de la unión ``EventoStreamLLM``:
- ``ChunkTexto``: un delta de texto.
- ``FragmentoToolCall``: un trozo de ``tool_call`` (id/nombre/argumentos pueden
  llegar partidos entre fragmentos).
- ``ToolCallCompleta``: se emite al cerrar la respuesta (línea con
  ``finish_reason`` o en ``finalizar``), nunca con fragmentos parciales.
- ``FinRespuesta``: cierre con la ``RespuestaLLM`` reconstruida.

Los argumentos JSON de cada ``tool_call`` se concatenan y se validan una sola
vez al cerrar; un fragmento parcial jamás se interpreta ni se ejecuta.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from dm_agent.llm.cliente import RespuestaLLM, ToolCall


class ErrorSSE(Exception):
    """Error propio del parser/acumulador SSE."""


@dataclass(frozen=True, slots=True)
class ChunkTexto:
    """Delta de texto del asistente."""

    delta: str


@dataclass(frozen=True, slots=True)
class FragmentoToolCall:
    """Fragmento de una ``tool_call`` (puede llegar partido en varios eventos)."""

    index: int
    id: str | None
    nombre_api: str | None
    argumentos_delta: str


@dataclass(frozen=True, slots=True)
class ToolCallCompleta:
    """``tool_call`` reconstruida y validada; nunca se emite con fragmentos."""

    tool_call: ToolCall


@dataclass(frozen=True, slots=True)
class FinRespuesta:
    """Cierre del flujo con la respuesta LLM reconstruida."""

    respuesta: RespuestaLLM


EventoStreamLLM = ChunkTexto | FragmentoToolCall | ToolCallCompleta | FinRespuesta


@dataclass(frozen=True, slots=True)
class _DatosSSE:
    eventos: tuple[EventoStreamLLM, ...] = ()
    finish_reason: str | None = None
    uso: dict[str, Any] | None = None
    modelo: str | None = None


def _leer_payload(linea: str) -> str | None:
    """Devuelve el payload de una línea ``data:`` o ``None`` si no lo es.

    Ignora líneas vacías, comentarios ``: ...`` y otros campos SSE. La marca
    ``[DONE]`` también devuelve ``None``: no inventa eventos de cierre.
    """
    texto = linea.strip()
    if not texto.startswith("data:"):
        return None
    payload = texto[len("data:") :].strip()
    if not payload or payload == "[DONE]":
        return None
    return payload


def _analizar_payload(payload: str) -> _DatosSSE:
    try:
        datos = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise ErrorSSE(f"payload SSE con JSON inválido: {exc}") from exc
    if not isinstance(datos, dict):
        raise ErrorSSE("payload SSE sin objeto JSON")

    eventos: list[EventoStreamLLM] = []
    finish_reason: str | None = None
    uso: dict[str, Any] | None = None
    modelo = datos.get("model")
    if not isinstance(modelo, str):
        modelo = None
    uso_bruto = datos.get("usage")
    if isinstance(uso_bruto, dict):
        uso = uso_bruto

    elecciones = datos.get("choices")
    if isinstance(elecciones, list) and elecciones:
        eleccion = elecciones[0]
        if isinstance(eleccion, dict):
            razon = eleccion.get("finish_reason")
            if isinstance(razon, str):
                finish_reason = razon
            delta = eleccion.get("delta")
            if isinstance(delta, dict):
                contenido = delta.get("content")
                if isinstance(contenido, str) and contenido:
                    eventos.append(ChunkTexto(contenido))
                fragmentos = delta.get("tool_calls")
                if isinstance(fragmentos, list):
                    for fragmento in fragmentos:
                        if not isinstance(fragmento, dict):
                            continue
                        indice = fragmento.get("index")
                        if not isinstance(indice, int) or isinstance(indice, bool):
                            continue
                        funcion = fragmento.get("function")
                        if not isinstance(funcion, dict):
                            funcion = {}
                        identificador = fragmento.get("id")
                        nombre = funcion.get("name")
                        argumentos = funcion.get("arguments")
                        eventos.append(
                            FragmentoToolCall(
                                index=indice,
                                id=identificador if isinstance(identificador, str) else None,
                                nombre_api=nombre if isinstance(nombre, str) else None,
                                argumentos_delta=argumentos if isinstance(argumentos, str) else "",
                            )
                        )
    return _DatosSSE(
        eventos=tuple(eventos),
        finish_reason=finish_reason,
        uso=uso,
        modelo=modelo,
    )


def parsear_linea_sse(linea: str) -> list[EventoStreamLLM]:
    """Traduce una línea SSE a eventos; tolera keep-alives, vacías y ``[DONE]``.

    Lanza ``ErrorSSE`` si una línea ``data:`` trae JSON inválido.
    """
    payload = _leer_payload(linea)
    if payload is None:
        return []
    return list(_analizar_payload(payload).eventos)


@dataclass
class _AcumuladorToolCall:
    ids: list[str] = field(default_factory=list)
    nombres: list[str] = field(default_factory=list)
    argumentos: list[str] = field(default_factory=list)


class AcumuladorStreamLLM:
    """Reconstruye texto y ``tool_calls`` fragmentadas de un flujo SSE."""

    def __init__(self) -> None:
        self._contenido: list[str] = []
        self._fragmentos: dict[int, _AcumuladorToolCall] = {}
        self._finish_reason: str | None = None
        self._uso: dict[str, Any] | None = None
        self._modelo: str | None = None
        self._tool_calls: list[ToolCall] | None = None
        self._finalizado = False

    def alimentar_linea(self, linea: str) -> list[EventoStreamLLM]:
        """Procesa una línea SSE y devuelve los eventos que produce.

        Al llegar la línea de cierre (``finish_reason``), valida los argumentos
        acumulados y emite una ``ToolCallCompleta`` por índice.
        """
        if self._finalizado:
            raise ErrorSSE("el acumulador ya está finalizado")
        payload = _leer_payload(linea)
        if payload is None:
            return []
        datos = _analizar_payload(payload)
        if datos.finish_reason is not None:
            self._finish_reason = datos.finish_reason
        if datos.uso is not None:
            self._uso = datos.uso
        if datos.modelo is not None:
            self._modelo = datos.modelo
        for evento in datos.eventos:
            if isinstance(evento, ChunkTexto):
                self._contenido.append(evento.delta)
            elif isinstance(evento, FragmentoToolCall):
                acumulado = self._fragmentos.setdefault(evento.index, _AcumuladorToolCall())
                if evento.id:
                    acumulado.ids.append(evento.id)
                if evento.nombre_api:
                    acumulado.nombres.append(evento.nombre_api)
                acumulado.argumentos.append(evento.argumentos_delta)
        eventos: list[EventoStreamLLM] = list(datos.eventos)
        if datos.finish_reason is not None:
            eventos.extend(self._completar_tool_calls_eventos())
        return eventos

    def finalizar(self) -> FinRespuesta:
        """Cierra el flujo y devuelve la ``RespuestaLLM`` reconstruida.

        Es explícito con un segundo cierre (``ErrorSSE``) y valida aquí los
        argumentos si el flujo no trajo línea de ``finish_reason``.
        """
        if self._finalizado:
            raise ErrorSSE("el acumulador ya está finalizado")
        self._finalizado = True
        tool_calls = self._tool_calls
        if tool_calls is None:
            tool_calls = self._construir_tool_calls()
            self._tool_calls = tool_calls
        from dm_agent.llm.cliente import RespuestaLLM

        contenido = "".join(self._contenido)
        respuesta = RespuestaLLM(
            role="assistant",
            content=contenido or None,
            tool_calls=list(tool_calls),
            finish_reason=self._finish_reason,
            modelo=self._modelo,
            uso=self._uso,
        )
        return FinRespuesta(respuesta=respuesta)

    def _completar_tool_calls_eventos(self) -> list[EventoStreamLLM]:
        if self._tool_calls is None:
            self._tool_calls = self._construir_tool_calls()
        return [ToolCallCompleta(tool_call=tool_call) for tool_call in self._tool_calls]

    def _construir_tool_calls(self) -> list[ToolCall]:
        from dm_agent.llm.cliente import ToolCall

        tool_calls: list[ToolCall] = []
        for indice in sorted(self._fragmentos):
            acumulado = self._fragmentos[indice]
            nombre_api = "".join(acumulado.nombres)
            if not nombre_api:
                raise ErrorSSE(f"tool_call {indice} sin nombre de función")
            argumentos_json = "".join(acumulado.argumentos)
            try:
                argumentos = json.loads(argumentos_json)
            except json.JSONDecodeError as exc:
                raise ErrorSSE(f"argumentos JSON inválidos en tool_call {indice}: {exc}") from exc
            if not isinstance(argumentos, dict):
                raise ErrorSSE(f"argumentos de tool_call {indice} sin objeto JSON")
            tool_calls.append(
                ToolCall(
                    id="".join(acumulado.ids) or f"call_{indice}",
                    nombre_api=nombre_api,
                    argumentos=argumentos,
                    argumentos_json=argumentos_json,
                )
            )
        return tool_calls
