"""Router de tools por fase de estado real con guion activo (DM-18d)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from dm_agent.esquemas.combate import CombateNarrativo, EnemigoCombate
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.seleccion_tools import (
    TOOLS_CONJUROS,
    TOOLS_FASE_COMBATE,
    TOOLS_FASE_EXPLORACION,
    FaseRouter,
    seleccionar_tools_por_fase,
)
from dm_agent.persistencia.sesion import Sesion
from tests.test_runtime_r45_combate import _montar_sesion

FRASES_NATURALES = (
    "Cojo la llave",
    "Cojo la espada corta",
    "le ataco con la espada",
    "ataco al guardián",
    "Miro a mi alrededor",
)


@pytest.mark.parametrize("frase", FRASES_NATURALES)
def test_exploracion_expone_siempre_inventario_y_combate(frase: str) -> None:
    tools = seleccionar_tools_por_fase(FaseRouter.EXPLORACION, frase)

    assert tools >= TOOLS_FASE_EXPLORACION
    assert {
        "inventario_anadir",
        "inventario_equipar",
        "combate_iniciar",
        "combate_atacar_enemigo",
    } <= tools


@pytest.mark.parametrize("frase", FRASES_NATURALES)
def test_combate_expone_siempre_ataque_iniciativa_turnos_y_reacciones(frase: str) -> None:
    tools = seleccionar_tools_por_fase(FaseRouter.COMBATE, frase)

    assert tools >= TOOLS_FASE_COMBATE
    assert {
        "combate_atacar_enemigo",
        "combate_tirar_iniciativa",
        "combate_avanzar_turno",
        "combate_resolver_reaccion",
        "equipo_usar_consumible",
        "ficha_leer",
        "narrativa_registrar",
    } <= tools
    assert not tools & TOOLS_CONJUROS


def test_combate_anade_conjuros_solo_si_el_personaje_los_lanza() -> None:
    tools = seleccionar_tools_por_fase(FaseRouter.COMBATE, "ataco", lanza_conjuros=True)

    assert tools >= TOOLS_CONJUROS


def test_palabras_clave_solo_anaden_extras_al_nucleo() -> None:
    tools = seleccionar_tools_por_fase(FaseRouter.EXPLORACION, "subo de nivel")

    assert tools >= TOOLS_FASE_EXPLORACION
    assert "progresion_subir_nivel" in tools


class _Guion:
    def contexto_dm(self, campaña_id: str) -> object:
        return object()

    def construir_bloque_dm(self, contexto: Any) -> str:
        return ""


def _agente(tmp_path: Path, gestor_combate: GestorCombateNarrativo) -> AgenteDM:
    si = _montar_sesion(tmp_path)
    return AgenteDM(
        si.cliente,
        si.registro,
        Sesion.crear(tmp_path / "s", id="s-fase"),
        system_prompt="SYS",
        constructor_guion=_Guion(),  # type: ignore[arg-type]
        campaña_id="camp_fase",
        gestor_combate=gestor_combate,
    )


def _nombres(tools: list[dict[str, Any]] | None) -> set[str]:
    return {t["function"]["name"] for t in tools or []}


def test_agente_cambia_de_fase_segun_el_combate_real(tmp_path: Path) -> None:
    gestor_combate = GestorCombateNarrativo(tmp_path / "comb")
    agente = _agente(tmp_path, gestor_combate)

    exploracion = _nombres(agente._tools_para_turno("Cojo la espada corta"))
    assert exploracion >= TOOLS_FASE_EXPLORACION
    assert "combate_avanzar_turno" not in exploracion

    gestor_combate.guardar(
        CombateNarrativo(
            id="combate_x",
            campaña_id="camp_fase",
            personaje_id="pj",
            estado="activo",
            enemigos=[EnemigoCombate(id="g", nombre="Guardián", hp_max=11, hp_actual=11, ca=13)],
        )
    )
    gestor_combate.marcar_activo_por_id("camp_fase", "combate_x")

    combate = _nombres(agente._tools_para_turno("le ataco con la espada"))
    assert combate >= TOOLS_FASE_COMBATE
    assert "combate_iniciar" not in combate
