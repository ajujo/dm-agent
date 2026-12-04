"""DM-18c: anti-teatro, telemetría mecánica, streaming sin duplicados, /inventario."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

from dm_agent.esquemas.ficha import ObjetoInventario
from dm_agent.estado.gestor import GestorEstado
from dm_agent.nucleo.barrera_stream import BarreraStream
from dm_agent.nucleo.bucle import SesionInteractiva, repl
from dm_agent.nucleo.telemetria import formatear_mecanica
from tests.test_cli_streaming import (
    CAMPAÑA,
    PJ,
    _crear_sesion_con_mock,
    _ficha,
    _paquetes_sse_texto,
    _paquetes_sse_tool_call_fragmentada,
    _StreamBytes,
)

PREAMBULO = "Tyr avanza con cautela por el pasillo del osario, escuchando el goteo lejano."


def _no_pseudo(_: str) -> bool:
    return False


def _sesion_con_respuestas(tmp_path: Path, respuestas: list[list[bytes]]) -> SesionInteractiva:
    cola = list(respuestas)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, stream=_StreamBytes(cola.pop(0))
        )

    return _crear_sesion_con_mock(tmp_path, handler, stream=True)


class _StdoutEspia:
    def __init__(self) -> None:
        self.partes: list[str] = []

    def write(self, texto: str) -> int:
        self.partes.append(texto)
        return len(texto)

    def flush(self) -> None:
        return None

    @property
    def texto(self) -> str:
        return "".join(self.partes)


def test_barrera_cruza_umbral_y_cierra_sin_duplicar() -> None:
    barrera = BarreraStream(en_vivo=False, es_pseudo_call=_no_pseudo)
    salidas = [barrera.texto(PREAMBULO[i : i + 7]) for i in range(0, len(PREAMBULO), 7)]
    salidas.extend(barrera.cierre(PREAMBULO))
    assert "".join(salidas) == PREAMBULO
    assert barrera.chunks_retenidos == []


def test_barrera_texto_corto_sale_una_sola_vez_al_cerrar() -> None:
    barrera = BarreraStream(en_vivo=False, es_pseudo_call=_no_pseudo)
    assert barrera.texto("Atacas al ") == ""
    assert barrera.texto("goblin.") == ""
    assert barrera.cierre("Atacas al goblin.") == ["Atacas al ", "goblin."]
    assert barrera.cierre("Atacas al goblin.") == []


def test_barrera_suprime_repeticion_de_texto_ya_emitido_en_ronda_previa() -> None:
    barrera = BarreraStream(en_vivo=False, es_pseudo_call=_no_pseudo, previos=[PREAMBULO])
    salida = [barrera.texto(PREAMBULO[i : i + 9]) for i in range(0, len(PREAMBULO), 9)]
    salida.append(barrera.texto(" La puerta cede."))
    salida.extend(barrera.cierre(PREAMBULO + " La puerta cede."))
    assert "".join(salida).strip() == "La puerta cede."


def test_barrera_repeticion_pura_no_emite_nada() -> None:
    barrera = BarreraStream(en_vivo=False, es_pseudo_call=_no_pseudo, previos=[PREAMBULO])
    salida = [barrera.texto(PREAMBULO), *barrera.cierre(PREAMBULO)]
    assert "".join(salida) == ""


def test_barrera_texto_distinto_no_se_confunde_con_repeticion() -> None:
    barrera = BarreraStream(en_vivo=False, es_pseudo_call=_no_pseudo, previos=[PREAMBULO])
    nuevo = "El goblin gruñe y levanta su daga oxidada mientras retrocede un paso."
    salida = [barrera.texto(nuevo), *barrera.cierre(nuevo)]
    assert "".join(salida) == nuevo


def test_streaming_durable_no_imprime_dos_veces_el_preambulo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    si = _sesion_con_respuestas(
        tmp_path,
        [
            _paquetes_sse_tool_call_fragmentada(
                "ficha_leer", {"campaña_id": CAMPAÑA, "personaje_id": PJ}, texto_previo=PREAMBULO
            ),
            _paquetes_sse_texto([PREAMBULO[:30], PREAMBULO[30:], " Nada se mueve."]),
        ],
    )
    espia = _StdoutEspia()
    monkeypatch.setattr(sys, "stdout", espia)
    entradas = iter(["Avanzo por el pasillo.", "/salir"])
    repl(si, leer=lambda _p: next(entradas))
    assert espia.texto.count(PREAMBULO) == 1
    assert "Nada se mueve." in espia.texto


def test_streaming_agente_no_imprime_dos_veces_con_reintento_tras_texto_en_vivo(
    tmp_path: Path,
) -> None:
    si = _sesion_con_respuestas(
        tmp_path,
        [
            _paquetes_sse_tool_call_fragmentada(
                "ficha_leer", {"campaña_id": CAMPAÑA, "personaje_id": PJ}, texto_previo=PREAMBULO
            ),
            _paquetes_sse_texto([PREAMBULO, " Fin."]),
        ],
    )
    recibidos: list[str] = []
    si.procesar_stream("Avanzo.", on_chunk=recibidos.append)
    assert "".join(recibidos).count(PREAMBULO) == 1


def test_formatear_mecanica_prueba_combate_objeto_y_escena() -> None:
    prueba = formatear_mecanica(
        "reglas_prueba_habilidad",
        {},
        {
            "tipo": "habilidad",
            "clave": "atletismo",
            "tirada_elegida": 14,
            "modificador_total": 2,
            "total": 16,
            "cd": 13,
            "exito": True,
        },
    )
    assert prueba == "[mecánica] Prueba de Atletismo: dado 14 + mod +2 = 16 vs CD 13 -> éxito"
    assert formatear_mecanica(
        "inventario_anadir", {"objeto": {"nombre": "Llave de bronce", "cantidad": 1}}, {}
    ) == ("[mecánica] +1 Llave de bronce")
    assert formatear_mecanica(
        "escena_transicionar", {}, {"escena": {"titulo": "Sala del osario"}, "destino": "osario"}
    ) == ("[mecánica] Escena -> Sala del osario")
    iniciado = formatear_mecanica(
        "combate_iniciar",
        {},
        {"combate": {"orden_iniciativa": [{"nombre": "Tyr", "iniciativa": 17}], "enemigos": []}},
    )
    assert iniciado == "[mecánica] Combate iniciado (iniciativa: Tyr 17)"


def test_formatear_mecanica_ignora_lecturas_y_errores() -> None:
    assert formatear_mecanica("ficha_leer", {}, {"ficha": {}}) is None
    assert formatear_mecanica("inventario_anadir", {}, {"error": "fallo"}) is None


def test_turno_con_tool_real_emite_linea_mecanica_antes_de_la_narracion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    si = _sesion_con_respuestas(
        tmp_path,
        [
            _paquetes_sse_tool_call_fragmentada(
                "hp_xp_otorgar_xp",
                {"campaña_id": CAMPAÑA, "personaje_id": PJ, "cantidad": 50, "motivo": "prueba"},
            ),
            _paquetes_sse_texto(["Tyr siente que ", "ha aprendido algo nuevo."]),
        ],
    )
    espia = _StdoutEspia()
    monkeypatch.setattr(sys, "stdout", espia)
    entradas = iter(["Concedo experiencia.", "/salir"])
    repl(si, leer=lambda _p: next(entradas))
    salida = espia.texto
    assert "[mecánica] +50 XP" in salida
    assert salida.index("[mecánica] +50 XP") < salida.index("ha aprendido algo nuevo.")
    assert salida.count("ha aprendido algo nuevo.") == 1


def _sesion_con_inventario(tmp_path: Path, llamadas: list[Any]) -> SesionInteractiva:
    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append(request)
        raise AssertionError("/inventario no debe llamar al LLM")

    si = _crear_sesion_con_mock(tmp_path, handler, stream=False)
    gestor = GestorEstado(tmp_path)
    ficha = _ficha().model_copy(
        update={
            "oro": 37,
            "inventario": [
                ObjetoInventario(
                    id="obj:espada", nombre="Espada larga", cantidad=1, equipado=True, dano="1d8"
                ),
                ObjetoInventario(id="obj:llave", nombre="Llave de bronce", cantidad=1),
                ObjetoInventario(id="obj:antorcha", nombre="Antorcha", cantidad=3),
            ],
        }
    )
    gestor.guardar_ficha(CAMPAÑA, ficha)
    return si


@pytest.mark.parametrize("comando", ["/inventario", "/equipo"])
def test_comandos_inventario_y_equipo_sin_llm(tmp_path: Path, comando: str) -> None:
    llamadas: list[Any] = []
    si = _sesion_con_inventario(tmp_path, llamadas)
    salida: list[str] = []
    entradas = iter([comando, "/ayuda", "/salir"])
    repl(si, leer=lambda _p: next(entradas), escribir=salida.append)
    texto = "\n".join(salida)
    assert llamadas == []
    assert "Oro: 37" in texto
    assert "Equipado:\n  - Espada larga (1d8)" in texto
    assert "Mochila:\n  - Llave de bronce\n  - Antorcha x3" in texto
    assert "/inventario" in texto
    assert "/equipo" in texto
    assert not texto.lstrip().startswith("{")


def test_prompt_de_sistema_incluye_reglas_anti_teatro_con_guion_activo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    si = _crear_sesion_con_mock(tmp_path, lambda r: httpx.Response(500), stream=False)
    assert si.agente is not None
    monkeypatch.setattr(si.agente, "_hay_guion_activo", lambda: True)
    sistema = si.agente.plan_contexto().render_system()
    for tool in (
        "reglas_prueba_habilidad",
        "combate_iniciar",
        "combate_atacar_enemigo",
        "inventario_anadir",
        "escena_transicionar",
    ):
        assert tool in sistema
    assert "FIDELIDAD AL GUION ACTIVO" in sistema
    assert "NO actúes por el jugador ante preguntas" in sistema


def test_prompt_sin_guion_no_incluye_fidelidad_pero_si_anti_teatro(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    si = _crear_sesion_con_mock(tmp_path, lambda r: httpx.Response(500), stream=False)
    assert si.agente is not None
    monkeypatch.setattr(si.agente, "_hay_guion_activo", lambda: False)
    sistema = si.agente.plan_contexto().render_system()
    assert "ANTI-TEATRO" in sistema
    assert "FIDELIDAD AL GUION ACTIVO" not in sistema


def test_ayuda_lista_inventario_y_equipo() -> None:
    from dm_agent.nucleo.bucle import COMANDOS

    assert "/inventario" in COMANDOS
    assert "/equipo" in COMANDOS
