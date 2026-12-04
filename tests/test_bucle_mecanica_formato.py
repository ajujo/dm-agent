"""DM-18g: las líneas `[mecánica]` muestran dado + mod y atacante -> objetivo."""

from __future__ import annotations

import pytest

from dm_agent.nucleo.telemetria import formatear_mecanica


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
