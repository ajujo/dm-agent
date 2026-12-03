"""Tests offline del parser SSE y acumulador de streaming LLM (DM-11)."""

from __future__ import annotations

import ast
import json as json_mod
from pathlib import Path

import pytest

from dm_agent.llm import streaming
from dm_agent.llm.streaming import (
    AcumuladorStreamLLM,
    ChunkTexto,
    ErrorSSE,
    FinRespuesta,
    FragmentoToolCall,
    ToolCallCompleta,
    parsear_linea_sse,
)

_FIXTURES = Path(__file__).parent / "fixtures" / "sse"
_RAIZ = Path(__file__).resolve().parents[1]


def _lineas(nombre: str) -> list[str]:
    return (_FIXTURES / nombre).read_text(encoding="utf-8").splitlines()


def _eventos_de(nombre: str) -> list[object]:
    eventos: list[object] = []
    for linea in _lineas(nombre):
        eventos.extend(parsear_linea_sse(linea))
    return eventos


def _acumular(nombre: str) -> tuple[AcumuladorStreamLLM, list[object]]:
    acumulador = AcumuladorStreamLLM()
    eventos: list[object] = []
    for linea in _lineas(nombre):
        eventos.extend(acumulador.alimentar_linea(linea))
    return acumulador, eventos


def test_parsear_emite_chunks_en_orden():
    eventos = _eventos_de("texto_simple.sse")
    assert [type(evento) for evento in eventos] == [ChunkTexto, ChunkTexto, ChunkTexto]
    assert [evento.delta for evento in eventos] == ["Hola", " mundo", "."]


def test_parsear_tolera_vacias_comentarios_y_done():
    assert parsear_linea_sse("") == []
    assert parsear_linea_sse(": keep-alive") == []
    assert parsear_linea_sse("event: ping") == []
    assert parsear_linea_sse("data: [DONE]") == []
    assert parsear_linea_sse("data:") == []
    assert parsear_linea_sse('data: {"choices":[]}') == []
    assert parsear_linea_sse('data: {"choices":[{"delta":{}}]}') == []


def test_parsear_fragmentos_de_tool_call():
    eventos = _eventos_de("tool_call_partida.sse")
    fragmentos = [evento for evento in eventos if isinstance(evento, FragmentoToolCall)]
    assert len(fragmentos) == 4
    assert [fragmento.index for fragmento in fragmentos] == [0, 0, 0, 0]
    assert fragmentos[0].id == "call_"
    assert fragmentos[0].nombre_api == "dados_"
    assert fragmentos[1].argumentos_delta == '{"expr'
    assert fragmentos[3].argumentos_delta == '+3"}'


def test_acumulador_concatena_texto_y_metadatos():
    acumulador, eventos = _acumular("texto_simple.sse")
    assert [evento.delta for evento in eventos if isinstance(evento, ChunkTexto)] == [
        "Hola",
        " mundo",
        ".",
    ]

    fin = acumulador.finalizar()

    assert isinstance(fin, FinRespuesta)
    respuesta = fin.respuesta
    assert respuesta.role == "assistant"
    assert respuesta.content == "Hola mundo."
    assert respuesta.tool_calls == []
    assert respuesta.finish_reason == "stop"
    assert respuesta.modelo == "modelo-local"
    assert respuesta.uso == {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}


def test_fragmentos_parciales_nunca_emiten_tool_call_completa():
    acumulador = AcumuladorStreamLLM()
    for linea in _lineas("tool_call_partida.sse"):
        eventos = acumulador.alimentar_linea(linea)
        if '"finish_reason":"tool_calls"' in linea:
            continue
        assert not any(isinstance(evento, ToolCallCompleta) for evento in eventos)


def test_no_intenta_parsear_argumentos_parciales(monkeypatch: pytest.MonkeyPatch):
    errores: list[str] = []
    original = json_mod.loads

    def espia(texto: str, *args: object, **kwargs: object) -> object:
        try:
            return original(texto, *args, **kwargs)
        except json_mod.JSONDecodeError:
            errores.append(texto)
            raise

    monkeypatch.setattr(streaming.json, "loads", espia)
    acumulador = AcumuladorStreamLLM()
    for linea in _lineas("tool_call_partida.sse"):
        if '"finish_reason":"tool_calls"' in linea:
            break
        acumulador.alimentar_linea(linea)

    assert errores == []


def test_cierre_emite_tool_call_completa_con_argumentos():
    acumulador, eventos = _acumular("tool_call_partida.sse")
    completas = [evento for evento in eventos if isinstance(evento, ToolCallCompleta)]
    assert len(completas) == 1
    tool_call = completas[0].tool_call
    assert tool_call.id == "call_abc"
    assert tool_call.nombre_api == "dados_tirar"
    assert tool_call.argumentos == {"expresion": "1d20+3"}
    assert tool_call.argumentos_json == '{"expresion":"1d20+3"}'

    fin = acumulador.finalizar()
    assert fin.respuesta.content is None
    assert [tc.id for tc in fin.respuesta.tool_calls] == ["call_abc"]


def test_dos_tool_calls_intercaladas_se_reconstruyen_por_indice():
    _, eventos = _acumular("dos_tool_calls.sse")
    fragmentos = [evento for evento in eventos if isinstance(evento, FragmentoToolCall)]
    assert [fragmento.index for fragmento in fragmentos] == [0, 1, 0, 1]

    completas = [evento for evento in eventos if isinstance(evento, ToolCallCompleta)]
    assert len(completas) == 2
    primera, segunda = completas
    assert primera.tool_call.id == "call_a"
    assert primera.tool_call.nombre_api == "dados_tirar"
    assert primera.tool_call.argumentos == {"expresion": "1d6"}
    assert segunda.tool_call.id == "call_b"
    assert segunda.tool_call.nombre_api == "ficha_ver"
    assert segunda.tool_call.argumentos == {"id": "pj-1"}

    fin = AcumuladorStreamLLM()
    for linea in _lineas("dos_tool_calls.sse"):
        fin.alimentar_linea(linea)
    assert [tc.argumentos for tc in fin.finalizar().respuesta.tool_calls] == [
        {"expresion": "1d6"},
        {"id": "pj-1"},
    ]


def test_keepalive_usage_y_modelo_llegan_al_cierre():
    acumulador, eventos = _acumular("keepalive_usage.sse")
    assert [evento.delta for evento in eventos if isinstance(evento, ChunkTexto)] == [
        "Uno ",
        "dos",
    ]
    respuesta = acumulador.finalizar().respuesta
    assert respuesta.content == "Uno dos"
    assert respuesta.finish_reason == "stop"
    assert respuesta.modelo == "modelo-local"
    assert respuesta.uso == {"prompt_tokens": 7, "completion_tokens": 2, "total_tokens": 9}


def test_json_invalido_en_data_da_error_propio():
    with pytest.raises(ErrorSSE):
        parsear_linea_sse('data: {"choices":')
    with pytest.raises(ErrorSSE):
        AcumuladorStreamLLM().alimentar_linea('data: {"choices":')


def test_json_invalido_al_cerrar_da_error_propio():
    acumulador = AcumuladorStreamLLM()
    acumulador.alimentar_linea(
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_1",'
        '"function":{"name":"dados_tirar","arguments":"{\\"expr"}}]},"finish_reason":null}]}'
    )
    with pytest.raises(ErrorSSE):
        acumulador.finalizar()


def test_argumentos_no_objeto_al_cerrar_da_error_propio():
    acumulador = AcumuladorStreamLLM()
    acumulador.alimentar_linea(
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_1",'
        '"function":{"name":"dados_tirar","arguments":"1d20"}}]},"finish_reason":null}]}'
    )
    with pytest.raises(ErrorSSE):
        acumulador.finalizar()


def test_tool_call_sin_nombre_da_error_propio():
    acumulador = AcumuladorStreamLLM()
    acumulador.alimentar_linea(
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_1",'
        '"function":{"arguments":"{}"}}]},"finish_reason":null}]}'
    )
    with pytest.raises(ErrorSSE):
        acumulador.finalizar()


def test_doble_cierre_falla_de_forma_explicita():
    acumulador = AcumuladorStreamLLM()
    acumulador.finalizar()
    with pytest.raises(ErrorSSE):
        acumulador.finalizar()


def test_no_se_puede_alimentar_tras_cerrar():
    acumulador = AcumuladorStreamLLM()
    acumulador.finalizar()
    with pytest.raises(ErrorSSE):
        acumulador.alimentar_linea("data: [DONE]")


def test_el_modulo_no_importa_httpx():
    """Comprobación estática: sin subprocess (I-3) y sin depender del paquete padre.

    El paquete ``dm_agent.llm`` importa ``cliente`` en su ``__init__``, así que
    cargar el módulo por la ruta del paquete arrastra ``httpx`` por el padre, no
    por este módulo. Aquí se verifica que ``streaming.py`` no lo importa ni en
    cabecera ni de forma diferida.
    """
    fuente = Path(streaming.__file__).read_text(encoding="utf-8")
    arbol = ast.parse(fuente)

    directos: set[str] = set()
    for nodo in arbol.body:
        if isinstance(nodo, ast.Import):
            directos.update(alias.name.split(".")[0] for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            directos.add(nodo.module.split(".")[0])

    assert directos - {"__future__"} == {"json", "dataclasses", "typing"}
    assert "import httpx" not in fuente
    assert "from httpx" not in fuente
