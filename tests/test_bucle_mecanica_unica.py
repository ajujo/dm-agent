"""DM-18d: una sola línea `[mecánica]` por mutación real en el camino durable."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from dm_agent.nucleo.telemetria import formatear_mecanica
from tests.test_runtime_r45_combate import CAMPAÑA, PJ, _montar_sesion
from tests.test_turno_durable_combate_encadenado import _respuesta, _tool_call


def test_tool_fallida_no_emite_mecanica_y_la_exitosa_emite_una_sola(tmp_path: Path) -> None:
    llamadas: list[dict[str, Any]] = []
    objeto = {"id": "obj:llave_bronce", "nombre": "llave de bronce"}

    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append(json.loads(request.content))
        if len(llamadas) == 1:
            return _respuesta(
                tool_calls=[
                    _tool_call(
                        "a1",
                        "inventario_anadir",
                        {"campaña_id": CAMPAÑA, "personaje_id": PJ, "objeto": objeto},
                    )
                ]
            )
        if len(llamadas) == 2:
            return _respuesta(
                tool_calls=[
                    _tool_call(
                        "a2",
                        "inventario_anadir",
                        {
                            "campaña_id": CAMPAÑA,
                            "personaje_id": PJ,
                            "objeto": {**objeto, "cantidad": 1},
                        },
                    )
                ]
            )
        return _respuesta(content="Guardas la llave de bronce.")

    si = _montar_sesion(tmp_path, handler=handler)
    lineas: list[str] = []
    si.salida_mecanica = lineas.append

    respuesta = si.procesar("Cojo la llave")

    assert not respuesta.startswith("[error"), respuesta
    tool_fallida = next(
        m for m in llamadas[1]["messages"] if m.get("role") == "tool" and m.get("name")
    )
    assert "errores" in json.loads(tool_fallida["content"])
    assert lineas == ["[mecánica] +1 llave de bronce"]


def test_mecanica_distingue_la_direccion_del_ataque() -> None:
    comun = {"total_ataque": 15, "ca_objetivo": 16, "impacta": False}

    enemigo = formatear_mecanica(
        "combate_atacar_personaje",
        {},
        {**comun, "enemigo_id": "enc:guardian_osario", "personaje_id": "pj_heroe"},
    )
    jugador = formatear_mecanica(
        "combate_atacar_enemigo",
        {},
        {**comun, "enemigo_id": "enc:guardian_osario", "personaje_id": "pj_heroe"},
    )

    assert enemigo == (
        "[mecánica] Ataque enemigo (enc:guardian_osario -> pj_heroe): 15 vs CA 16 -> fallo"
    )
    assert jugador == ("[mecánica] Ataque (personaje -> enc:guardian_osario): 15 vs CA 16 -> fallo")


def test_pocion_recogida_del_suelo_se_puede_beber_en_el_mismo_turno(tmp_path: Path) -> None:
    llamadas: list[dict[str, Any]] = []
    base = {"campaña_id": CAMPAÑA, "personaje_id": PJ}
    pocion = {"id": "obj:pocion_de_curacion", "nombre": "Poción de curación", "cantidad": 1}

    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append(json.loads(request.content))
        if len(llamadas) == 1:
            return _respuesta(
                tool_calls=[_tool_call("p1", "inventario_anadir", {**base, "objeto": pocion})]
            )
        if len(llamadas) == 2:
            return _respuesta(
                tool_calls=[
                    _tool_call("p2", "equipo_usar_consumible", {**base, "objeto_id": pocion["id"]})
                ]
            )
        return _respuesta(content="Bebes la poción.")

    si = _montar_sesion(tmp_path, handler=handler)
    lineas: list[str] = []
    si.salida_mecanica = lineas.append

    respuesta = si.procesar("Cojo la poción y me la bebo")

    assert not respuesta.startswith("[error"), respuesta
    assert lineas == [
        "[mecánica] +1 Poción de curación",
        "[mecánica] Usado: obj:pocion_de_curacion",
    ]
    assert pocion["id"] not in {i.id for i in si.gestor.cargar_ficha(CAMPAÑA, PJ).inventario}
