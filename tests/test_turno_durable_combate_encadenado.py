"""Regresión DM-18d: `combate_iniciar` + `combate_tirar_iniciativa` en la misma unidad."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from tests.test_runtime_r45_combate import CAMPAÑA, PJ, _montar_sesion


def _tool_call(id_: str, nombre: str, args: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": id_,
        "type": "function",
        "function": {"name": nombre, "arguments": json.dumps(args, ensure_ascii=False)},
    }


def _respuesta(*, content: str | None = None, tool_calls: list[Any] | None = None) -> Any:
    mensaje: dict[str, Any] = {"role": "assistant", "content": content}
    if tool_calls:
        mensaje["tool_calls"] = tool_calls
    return httpx.Response(
        200,
        json={
            "model": "m",
            "choices": [
                {"message": mensaje, "finish_reason": "tool_calls" if tool_calls else "stop"}
            ],
        },
    )


def _combate_id_de(peticion: dict[str, Any]) -> str:
    for msg in reversed(peticion["messages"]):
        if msg.get("role") == "tool" and msg.get("name") == "combate_iniciar":
            return json.loads(msg["content"])["combate"]["id"]
    raise AssertionError("sin resultado de combate_iniciar en el historial")


def test_combate_iniciar_y_tirar_iniciativa_en_el_mismo_turno_commitea(tmp_path: Path) -> None:
    llamadas: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        peticion = json.loads(request.content)
        llamadas.append(peticion)
        if len(llamadas) == 1:
            return _respuesta(
                tool_calls=[
                    _tool_call(
                        "c1",
                        "combate_iniciar",
                        {
                            "campaña_id": CAMPAÑA,
                            "personaje_id": PJ,
                            "enemigos": [
                                {
                                    "id": "guardian",
                                    "nombre": "Guardián",
                                    "hp_max": 11,
                                    "hp_actual": 11,
                                    "ca": 13,
                                }
                            ],
                        },
                    )
                ]
            )
        if len(llamadas) == 2:
            return _respuesta(
                tool_calls=[
                    _tool_call(
                        "c2",
                        "combate_tirar_iniciativa",
                        {
                            "campaña_id": CAMPAÑA,
                            "combate_id": _combate_id_de(peticion),
                            "personaje": {"id": PJ, "nombre": "Tyr", "mod_destreza": 1},
                            "semilla": 7,
                        },
                    )
                ]
            )
        return _respuesta(content="El guardián alza su lanza; la iniciativa está echada.")

    si = _montar_sesion(tmp_path, handler=handler)
    lineas: list[str] = []
    si.salida_mecanica = lineas.append

    respuesta = si.procesar("Ataco al guardián con la espada")

    assert not respuesta.startswith("[error de unidad recuperable]"), respuesta
    assert "iniciativa está echada" in respuesta
    combate = si.combate.cargar_activo(CAMPAÑA)
    assert combate is not None and combate.orden_iniciativa
    assert any(linea.startswith("[mecánica] Combate iniciado") for linea in lineas)
    assert any(linea.startswith("[mecánica] Iniciativa") for linea in lineas)

    siguiente = si.procesar("Miro a mi alrededor")
    assert not siguiente.startswith("[error de unidad recuperable]"), siguiente


def test_anadir_y_equipar_el_mismo_objeto_en_el_mismo_turno_commitea(tmp_path: Path) -> None:
    llamadas: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        llamadas.append(json.loads(request.content))
        if len(llamadas) == 1:
            return _respuesta(
                tool_calls=[
                    _tool_call(
                        "i1",
                        "inventario_anadir",
                        {
                            "campaña_id": CAMPAÑA,
                            "personaje_id": PJ,
                            "objeto": {
                                "id": "espada_corta",
                                "nombre": "Espada corta",
                                "cantidad": 1,
                            },
                        },
                    ),
                    _tool_call(
                        "i2",
                        "inventario_equipar",
                        {"campaña_id": CAMPAÑA, "personaje_id": PJ, "objeto_id": "espada_corta"},
                    ),
                ]
            )
        return _respuesta(content="Empuñas la espada corta.")

    si = _montar_sesion(tmp_path, handler=handler)
    respuesta = si.procesar("Cojo la espada corta")

    assert not respuesta.startswith("[error de unidad recuperable]"), respuesta
    ficha = si.gestor.cargar_ficha(CAMPAÑA, PJ)
    espada = next(o for o in ficha.inventario if o.id == "espada_corta")
    assert espada.equipado


def test_cross_check_sigue_fail_closed_si_el_disco_no_casa_con_ningun_escritor(
    tmp_path: Path,
) -> None:
    from dm_agent.esquemas.unidad import AfterStateDomainTransition
    from dm_agent.estado.clasificadores import Clasificacion
    from dm_agent.estado.coordinador import _cross_check_dominio

    (tmp_path / "c.json").write_text("ajeno", encoding="utf-8")
    after = AfterStateDomainTransition(
        writer_family="GestorTransiciones",
        identidad="x",
        valor_esperado_canonico="primero",
        ruta="c.json",
    )
    aplicado = Clasificacion.APPLIED

    assert _cross_check_dominio(aplicado, after, tmp_path, sucesores=("segundo",)) is (
        Clasificacion.INTEGRITY_ERROR
    )
    assert _cross_check_dominio(aplicado, after, tmp_path, sucesores=("ajeno",)) is aplicado
