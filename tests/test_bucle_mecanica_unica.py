"""DM-18d: una sola línea `[mecánica]` por mutación real en el camino durable."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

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
