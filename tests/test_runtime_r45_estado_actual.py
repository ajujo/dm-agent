"""HUD `[ESTADO ACTUAL - VERDAD ÚNICA]` (DM-18d)."""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.esquemas.ficha import ObjetoInventario
from dm_agent.esquemas.guion import Visibilidad
from dm_agent.nucleo.contexto_operativo import construir_bloque_estado_actual
from dm_agent.nucleo.contexto_prompt import construir_reglas_dm
from dm_agent.nucleo.disclosure import (
    ContextoGuion,
    EscenaContexto,
    ObjetoContexto,
    TesoroContexto,
)
from tests.test_runtime_r45_combate import CAMPAÑA, PJ, _montar_sesion


def _seccion(bloque: str, inicio: str, fin: str | None) -> str:
    resto = bloque[bloque.index(inicio) :]
    return resto[: resto.index(fin)] if fin else resto


def _contexto_osario() -> ContextoGuion:
    jugador = Visibilidad.JUGADOR
    return ContextoGuion(
        audiencia="dm",
        capitulo_id="cap1",
        capitulo_titulo="La cripta",
        capitulo_resumen="",
        escena_actual_id="sala_del_osario",
        escenas=[
            EscenaContexto(
                id="sala_del_osario",
                titulo="Sala del osario",
                orden=2,
                descripcion="",
                visibilidad=jugador,
                es_actual=True,
                objetos=[
                    ObjetoContexto(
                        nombre="Llave de bronce",
                        tipo="llave",
                        visibilidad=jugador,
                        id="obj:llave_bronce",
                    ),
                    ObjetoContexto(
                        nombre="Espada corta",
                        tipo="objeto",
                        visibilidad=jugador,
                        id="obj:espada_corta",
                    ),
                ],
                tesoros=[
                    TesoroContexto(
                        nombre="Ofrenda del osario",
                        visibilidad=jugador,
                        id="tes:osario",
                        objetos=["obj:espada_corta", "obj:monedas_osario"],
                    )
                ],
            )
        ],
    )


def test_hud_separa_equipado_mochila_y_escena(tmp_path: Path) -> None:
    si = _montar_sesion(tmp_path)
    ficha = si.gestor.cargar_ficha(CAMPAÑA, PJ)
    ficha.inventario.append(
        ObjetoInventario(id="obj:llave_bronce", nombre="llave de bronce", cantidad=1)
    )
    si.gestor.guardar_ficha(CAMPAÑA, ficha)

    bloque = construir_bloque_estado_actual(
        CAMPAÑA,
        gestor_estado=si.gestor,
        gestor_combate=si.combate,
        contexto_guion=_contexto_osario(),
    )

    assert bloque.startswith("[ESTADO ACTUAL - VERDAD ÚNICA]")
    assert "- Escena actual: `sala_del_osario` — Sala del osario" in bloque
    assert "- Combate: INACTIVO" in bloque
    equipado = _seccion(bloque, "- En mano / Equipado", "- Mochila")
    mochila = _seccion(bloque, "- Mochila", "- En escena")
    escena = _seccion(bloque, "- En escena", None)
    assert "`espadon` Espadón" in equipado
    assert "llave" not in equipado
    assert "`obj:llave_bronce` llave de bronce" in mochila
    assert "Espada corta" not in equipado + mochila
    assert "`obj:espada_corta` Espada corta" in escena
    assert "llave" not in escena.lower()
    assert escena.count("espada_corta") == 1
    assert "`obj:monedas_osario`" in escena


def test_hud_refleja_combate_activo_y_se_inyecta_en_el_prompt(tmp_path: Path) -> None:
    si = _montar_sesion(tmp_path)
    si.ejecutar_tool_runtime(
        "combate_iniciar",
        {
            "campaña_id": CAMPAÑA,
            "personaje_id": PJ,
            "enemigos": [
                {"id": "guardian", "nombre": "Guardián", "hp_max": 11, "hp_actual": 11, "ca": 13}
            ],
        },
    )

    assert si.agente is not None
    plan = si.agente.plan_contexto()
    assert "[ESTADO ACTUAL - VERDAD ÚNICA]" in plan.bloque_operativo
    assert "- Combate: ACTIVO" in plan.bloque_operativo
    assert "iniciativa pendiente" in plan.bloque_operativo
    assert "[VERDAD ÚNICA DEL ESTADO]" in plan.bloque_operativo


def test_regla_de_verdad_unica_prohibe_asumir_arma_de_la_escena() -> None:
    reglas = construir_reglas_dm(guion_activo=False)

    assert "única fuente de verdad" in reglas.lower()
    assert "`inventario_anadir`" in reglas and "`inventario_equipar`" in reglas


@pytest.mark.parametrize("guion_activo", [True, False])
def test_el_prompt_exige_opciones_numeradas(guion_activo: bool) -> None:
    reglas = construir_reglas_dm(guion_activo=guion_activo)

    assert "`1.`, `2.`, `3.`, `4.`" in reglas
    assert "nunca con viñetas" in reglas
    assert "(`1`, `2`, `3` o `4`)" in reglas
