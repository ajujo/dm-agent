"""DM-18g: las líneas `[mecánica]` muestran dado + mod y atacante -> objetivo."""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.nucleo.telemetria import formatear_mecanica
from tests.test_runtime_r45_combate import CAMPAÑA, PJ, _montar_sesion


@pytest.mark.parametrize(("mod", "texto_mod", "total"), [(3, "+3", 9), (-1, "-1", 5), (0, "+0", 6)])
def test_prueba_muestra_dado_y_modificador(mod: int, texto_mod: str, total: int) -> None:
    linea = formatear_mecanica(
        "reglas_prueba_habilidad",
        {},
        {
            "tipo": "habilidad",
            "clave": "juego_de_manos",
            "tirada_elegida": 6,
            "modificador_total": mod,
            "total": total,
            "cd": 13,
            "exito": False,
        },
    )
    assert linea == (
        f"[mecánica] Prueba de Juego de manos: dado 6 + mod {texto_mod} = {total} vs CD 13 -> fallo"
    )


def test_salvacion_y_tirada_de_exploracion_usan_el_mismo_formato() -> None:
    salvacion = formatear_mecanica(
        "reglas_salvacion_atributo",
        {},
        {
            "tipo": "salvacion",
            "clave": "destreza",
            "tirada_elegida": 20,
            "modificador_total": 2,
            "total": 22,
            "cd": 15,
            "exito": True,
            "critico": True,
        },
    )
    assert salvacion == (
        "[mecánica] Salvación de Destreza: dado 20 + mod +2 = 22 vs CD 15 -> éxito (crítico)"
    )
    exploracion = formatear_mecanica(
        "exploracion_tirada_habilidad",
        {},
        {
            "habilidad": "percepcion",
            "dado_base": 4,
            "modificador_total": -1,
            "total": 3,
            "dc": 10,
            "resultado": "fallo",
        },
    )
    assert exploracion == ("[mecánica] Prueba de Percepcion: dado 4 + mod -1 = 3 vs CD 10 -> fallo")


def test_ataque_del_jugador_indica_atacante_objetivo_dado_y_mod() -> None:
    linea = formatear_mecanica(
        "combate_atacar_enemigo",
        {},
        {
            "atacante_id": "pj_heroe",
            "atacante_nombre": "Héroe",
            "enemigo_id": "enc:guardian_osario",
            "tirada_d20": 12,
            "modificador_ataque": 5,
            "modificador_situacional": -2,
            "total_ataque": 15,
            "ca_objetivo": 13,
            "impacta": True,
            "dano": 7,
            "hp_antes": 13,
            "hp_despues": 6,
        },
    )
    assert linea == (
        "[mecánica] Ataque (Héroe -> enc:guardian_osario): dado 12 + mod +3 = 15 vs CA 13 "
        "-> impacto, 7 daño (HP 13->6)"
    )


def test_ataque_enemigo_indica_atacante_objetivo_dado_y_mod() -> None:
    linea = formatear_mecanica(
        "combate_atacar_personaje",
        {},
        {
            "enemigo_id": "enc:guardian_osario",
            "personaje_id": "pj_heroe",
            "personaje_nombre": "Héroe",
            "tirada_d20": 1,
            "modificador_ataque": 2,
            "total_ataque": 3,
            "ca_objetivo": 16,
            "impacta": False,
            "pifia": True,
        },
    )
    assert linea == (
        "[mecánica] Ataque enemigo (enc:guardian_osario -> Héroe): dado 1 + mod +2 = 3 "
        "vs CA 16 -> pifia"
    )


@pytest.mark.parametrize("tool", ["combate_atacar_enemigo", "combate_atacar_personaje"])
def test_impacto_muestra_el_desglose_del_dano(tool: str) -> None:
    linea = formatear_mecanica(
        tool,
        {},
        {
            "enemigo_id": "enc:guardian_osario",
            "tirada_d20": 14,
            "modificador_ataque": 4,
            "total_ataque": 18,
            "ca_objetivo": 17,
            "impacta": True,
            "dano": 6,
            "expresion_dano": "1d6+3",
            "dados_dano": [3],
            "modificador_dano": 3,
            "hp_antes": 20,
            "hp_despues": 14,
        },
    )
    assert linea is not None
    assert linea.endswith("-> impacto, daño: 1d6(3) + mod +3 = 6 (HP 20->14)")


@pytest.mark.parametrize("tool", ["combate_atacar_enemigo", "combate_atacar_personaje"])
def test_la_tool_real_aporta_el_desglose(tmp_path: Path, tool: str) -> None:
    si = _montar_sesion(tmp_path)
    base = {"campaña_id": CAMPAÑA}
    creado = si.ejecutar_tool_runtime(
        "combate_iniciar",
        {
            **base,
            "personaje_id": PJ,
            "enemigos": [
                {"id": "enemigo:e", "nombre": "E", "hp_max": 60, "hp_actual": 60, "ca": 1}
            ],
        },
    )
    args = {**base, "combate_id": creado["combate"]["id"], "enemigo_id": "enemigo:e"}
    if tool == "combate_atacar_enemigo":
        args["atacante_id"] = PJ
    else:
        args |= {"personaje_id": PJ, "modificador_ataque": 30, "dano": "1d6+3"}

    # Semilla con la que el d20 no es 1 ni 20.
    resultado = si.ejecutar_tool_runtime(tool, {**args, "semilla": 7})

    assert resultado["impacta"]
    assert resultado["modificador_dano"] == 3
    assert sum(resultado["dados_dano"]) + 3 == resultado["dano"]
    linea = formatear_mecanica(tool, args, resultado)
    assert linea is not None
    assert f"+ mod +3 = {resultado['dano']}" in linea
