"""DM-18g: la distancia de combate se persiste y es coherente para ambos bandos."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from dm_agent.esquemas.ficha import ObjetoInventario
from dm_agent.nucleo.bucle import SesionInteractiva
from tests.test_runtime_r45_combate import CAMPAÑA, PJ, _montar_sesion

ENEMIGO = "enc:guardian_osario"


def _iniciar(si: SesionInteractiva, *, distancia: str, ca: int = 12) -> str:
    datos = si.ejecutar_tool_runtime(
        "combate_iniciar",
        {
            "campaña_id": CAMPAÑA,
            "personaje_id": PJ,
            "enemigos": [
                {
                    "id": ENEMIGO,
                    "nombre": "Guardián",
                    "hp_max": 200,
                    "hp_actual": 200,
                    "ca": ca,
                    "distancia": distancia,
                }
            ],
        },
    )
    combate_id = str(datos["combate"]["id"])
    si.ejecutar_tool_runtime(
        "combate_tirar_iniciativa",
        {
            "campaña_id": CAMPAÑA,
            "combate_id": combate_id,
            "personaje": {"id": PJ, "nombre": "Tyr", "mod_destreza": 10},
            "enemigos": [{"id": ENEMIGO, "mod_destreza": -10}],
            "semilla": 10,
        },
    )
    return combate_id


def _distancia(si: SesionInteractiva, combate_id: str) -> str | None:
    return si.combate.cargar(CAMPAÑA, combate_id).enemigos[0].distancia


@pytest.mark.parametrize("distancia", ["media", "larga", "fuera_de_alcance"])
def test_enemigo_que_se_acerca_ataca_en_su_siguiente_turno(tmp_path: Path, distancia: str) -> None:
    si = _montar_sesion(tmp_path)
    combate_id = _iniciar(si, distancia=distancia)

    primero = si.runtime_combate.encadenar_turnos_enemigos(
        combate_id, avanzar_desde_jugador=True, semilla=3
    )

    assert [p.decision.accion for p in primero.pasos_enemigos] == ["acercarse"]
    assert _distancia(si, combate_id) == "corta"

    segundo = si.runtime_combate.encadenar_turnos_enemigos(
        combate_id, avanzar_desde_jugador=True, semilla=4
    )

    assert [p.decision.accion for p in segundo.pasos_enemigos] == ["atacar"]
    ataque = segundo.pasos_enemigos[0].resultado_ataque
    assert ataque is not None
    assert ataque["personaje_id"] == PJ
    assert ataque["personaje_nombre"] == "Tyr"


def _atacar(si: SesionInteractiva, combate_id: str, **extra: Any) -> dict[str, Any]:
    datos = si.ejecutar_tool_runtime(
        "combate_atacar_enemigo",
        {
            "campaña_id": CAMPAÑA,
            "combate_id": combate_id,
            "atacante_id": PJ,
            "enemigo_id": ENEMIGO,
            "semilla": 3,
            **extra,
        },
    )
    assert "error" not in datos, datos
    return datos


@pytest.mark.parametrize(("ca", "impacta"), [(1, True), (40, False)])
def test_ataque_cuerpo_a_cuerpo_del_jugador_deja_al_enemigo_en_corta(
    tmp_path: Path, ca: int, impacta: bool
) -> None:
    si = _montar_sesion(tmp_path)
    combate_id = _iniciar(si, distancia="media", ca=ca)

    datos = _atacar(si, combate_id)

    assert datos["impacta"] is impacta
    assert datos["atacante_nombre"] == "Tyr"
    assert datos["combate"]["enemigos"][0]["distancia"] == "corta"
    assert _distancia(si, combate_id) == "corta"
    avance = si.runtime_combate.encadenar_turnos_enemigos(
        combate_id, avanzar_desde_jugador=True, semilla=4
    )
    assert [p.decision.accion for p in avance.pasos_enemigos] == ["atacar"]


def test_ataque_con_arma_a_distancia_no_cambia_la_distancia(tmp_path: Path) -> None:
    si = _montar_sesion(tmp_path)
    ficha = si.gestor.cargar_ficha(CAMPAÑA, PJ)
    arco = ObjetoInventario(
        id="arco_corto",
        nombre="Arco corto",
        cantidad=1,
        equipado=True,
        categoria="arma",
        dano="1d6",
        tipo_dano="perforante",
        propiedades=["a_distancia"],
    )
    si.gestor.guardar_ficha(CAMPAÑA, ficha.model_copy(update={"inventario": [arco]}))
    combate_id = _iniciar(si, distancia="media", ca=40)

    _atacar(si, combate_id)

    assert _distancia(si, combate_id) == "media"
