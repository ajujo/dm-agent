"""Tests puros de reglas/conjuros.py (DM-05)."""

from __future__ import annotations

from types import MappingProxyType
from typing import Any

import pytest

from dm_agent.esquemas.catalogo import EntradaConjuro
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.herramientas.dados import tirar
from dm_agent.reglas.conjuros import (
    HUECOS_DIARIOS_POR_NIVEL,
    NIVEL_MAX_CONJURO_POR_NIVEL,
    ErrorReglasConjuros,
    atributo_lanzamiento,
    calcular_bono_ataque_conjuro,
    calcular_cd_conjuro,
    calcular_dano_conjuro,
    consumir_hueco_conjuro,
    expresion_dano_conjuro,
    huecos_diarios,
    nivel_max_conjuro,
    restaurar_huecos_descanso,
    validar_lanzamiento,
)


def _atributos(**overrides: int) -> Atributos:
    valores = {
        "fuerza": 10,
        "destreza": 10,
        "constitucion": 10,
        "inteligencia": 16,
        "sabiduria": 16,
        "carisma": 10,
    }
    valores.update(overrides)
    return Atributos(**valores)


def _ficha(**overrides: Any) -> Ficha:
    datos: dict[str, Any] = {
        "id": "pj-1",
        "nombre": "Lanzador",
        "clase": "wizard",
        "clase_id": "wizard",
        "nivel": 3,
        "raza": "humano",
        "atributos": _atributos(),
        "hp_max": 10,
        "hp_actual": 10,
        "ca": 10,
        "bonificador_competencia": 2,
        "huecos_conjuro_max": 6,
        "huecos_conjuro_actual": 6,
    }
    datos.update(overrides)
    return Ficha(**datos)


def _conjuro(conjuro_id: str = "descarga_de_fuego", **overrides: Any) -> EntradaConjuro:
    datos: dict[str, Any] = {
        "id": conjuro_id,
        "nombre": conjuro_id.replace("_", " ").title(),
        "nivel": 0,
        "coste_huecos": 0,
        "clases": ["wizard"],
        "tipo_resolucion": "ataque_conjuro",
        "dano": "1d10",
        "dano_nv5": "2d10",
        "tipo_dano": "fuego",
        "descripcion": "Conjuro de prueba.",
    }
    datos.update(overrides)
    return EntradaConjuro(**datos)


def _bola_de_fuego() -> EntradaConjuro:
    return _conjuro(
        "bola_de_fuego",
        nivel=3,
        coste_huecos=3,
        tipo_resolucion="salvacion",
        atributo_salvacion="destreza",
        mitad_en_exito=True,
        dano="6d6",
        dano_nv5=None,
    )


def _curar_heridas() -> EntradaConjuro:
    return _conjuro(
        "curar_heridas",
        nivel=1,
        coste_huecos=1,
        clases=["cleric"],
        tipo_resolucion="curacion",
        dano=None,
        dano_nv5=None,
        tipo_dano=None,
        curacion="2d8 + mod_SAB",
    )


def test_tablas_h4_completas_e_inmutables():
    assert isinstance(HUECOS_DIARIOS_POR_NIVEL, MappingProxyType)
    assert isinstance(NIVEL_MAX_CONJURO_POR_NIVEL, MappingProxyType)
    assert dict(HUECOS_DIARIOS_POR_NIVEL) == {
        1: 3,
        2: 4,
        3: 6,
        4: 7,
        5: 9,
        6: 10,
        7: 12,
        8: 13,
        9: 15,
        10: 16,
    }
    assert dict(NIVEL_MAX_CONJURO_POR_NIVEL) == {
        1: 1,
        2: 1,
        3: 2,
        4: 2,
        5: 3,
        6: 3,
        7: 3,
        8: 3,
        9: 3,
        10: 3,
    }
    assert huecos_diarios(5) == 9
    assert nivel_max_conjuro(9) == 3
    with pytest.raises(TypeError):
        HUECOS_DIARIOS_POR_NIVEL[1] = 99


@pytest.mark.parametrize("nivel", [0, 11, 20])
def test_tablas_fuera_de_rango(nivel: int):
    with pytest.raises(ErrorReglasConjuros) as excinfo:
        huecos_diarios(nivel)
    assert excinfo.value.codigo == "NIVEL_FUERA_DE_RANGO"
    with pytest.raises(ErrorReglasConjuros):
        nivel_max_conjuro(nivel)


def test_atributo_lanzamiento_por_clase():
    assert atributo_lanzamiento("wizard") == "inteligencia"
    assert atributo_lanzamiento("Wizard") == "inteligencia"
    assert atributo_lanzamiento("cleric") == "sabiduria"
    assert atributo_lanzamiento("fighter") is None
    assert atributo_lanzamiento(None) is None
    assert atributo_lanzamiento("") is None


def test_cd_y_bono_con_valores_conocidos():
    cleric = _ficha(clase="cleric", clase_id="cleric", nivel=3, atributos=_atributos(sabiduria=16))
    assert calcular_cd_conjuro(cleric) == 13
    assert calcular_bono_ataque_conjuro(cleric) == 5


def test_cd_y_bono_en_clase_no_lanzadora():
    with pytest.raises(ErrorReglasConjuros) as excinfo:
        calcular_cd_conjuro(_ficha(clase="fighter", clase_id="fighter"))
    assert excinfo.value.codigo == "CLASE_NO_LANZADORA"
    with pytest.raises(ErrorReglasConjuros):
        calcular_bono_ataque_conjuro(_ficha(clase="rogue", clase_id="rogue"))


def test_validar_falla_por_clase_incorrecta():
    ok, motivo = validar_lanzamiento(_ficha(conjuros_conocidos=["curar_heridas"]), _curar_heridas())
    assert ok is False
    assert "clase" in motivo


def test_validar_falla_por_conjuro_no_conocido():
    ok, motivo = validar_lanzamiento(_ficha(conjuros_conocidos=[]), _conjuro())
    assert ok is False
    assert "conocidos" in motivo


def test_validar_falla_por_nivel_insuficiente():
    ficha = _ficha(
        nivel=1, huecos_conjuro_max=3, huecos_conjuro_actual=3, conjuros_conocidos=["bola_de_fuego"]
    )
    ok, motivo = validar_lanzamiento(ficha, _bola_de_fuego())
    assert ok is False
    assert "nivel" in motivo


def test_validar_falla_por_sin_huecos():
    ficha = _ficha(
        nivel=5, huecos_conjuro_max=9, huecos_conjuro_actual=2, conjuros_conocidos=["bola_de_fuego"]
    )
    ok, motivo = validar_lanzamiento(ficha, _bola_de_fuego())
    assert ok is False
    assert "huecos" in motivo


def test_validar_truco_siempre_valido_sin_huecos():
    ficha = _ficha(
        nivel=1,
        huecos_conjuro_max=3,
        huecos_conjuro_actual=0,
        conjuros_conocidos=["descarga_de_fuego"],
    )
    assert validar_lanzamiento(ficha, _conjuro()) == (True, "")


def test_validar_ok_por_id_y_por_catalogo_id():
    conjuro = _conjuro()
    por_id = _ficha(conjuros_conocidos=["descarga_de_fuego"])
    por_catalogo = _ficha(conjuros_conocidos=["srd:conjuro:descarga_de_fuego"])
    assert validar_lanzamiento(por_id, conjuro) == (True, "")
    assert validar_lanzamiento(por_catalogo, conjuro) == (True, "")


def test_validar_nivel_fuera_de_tabla_falla():
    ficha = _ficha(
        nivel=11,
        huecos_conjuro_max=20,
        huecos_conjuro_actual=20,
        conjuros_conocidos=["descarga_de_fuego"],
    )
    with pytest.raises(ErrorReglasConjuros) as excinfo:
        validar_lanzamiento(ficha, _conjuro())
    assert excinfo.value.codigo == "NIVEL_FUERA_DE_RANGO"


def test_consumir_un_hueco_y_no_mutar():
    ficha = _ficha(
        nivel=5,
        huecos_conjuro_max=9,
        huecos_conjuro_actual=3,
        conjuros_conocidos=["proyectil_magico"],
    )
    conjuro = _conjuro(
        "proyectil_magico",
        nivel=1,
        coste_huecos=1,
        tipo_resolucion="impacto_auto",
        dano="3d4+3",
        dano_nv5=None,
        tipo_dano="fuerza",
    )
    nueva = consumir_hueco_conjuro(ficha, conjuro)
    assert nueva.huecos_conjuro_actual == 2
    assert nueva.huecos_conjuro_max == 9
    assert ficha.huecos_conjuro_actual == 3


def test_consumir_varios_huecos():
    ficha = _ficha(
        nivel=5, huecos_conjuro_max=9, huecos_conjuro_actual=9, conjuros_conocidos=["bola_de_fuego"]
    )
    nueva = consumir_hueco_conjuro(ficha, _bola_de_fuego())
    assert nueva.huecos_conjuro_actual == 6


def test_consumir_truco_no_gasta():
    ficha = _ficha(conjuros_conocidos=["descarga_de_fuego"], huecos_conjuro_actual=2)
    nueva = consumir_hueco_conjuro(ficha, _conjuro())
    assert nueva.huecos_conjuro_actual == 2
    assert nueva is not ficha


def test_consumir_invalido_lanza_con_motivo():
    ficha = _ficha(conjuros_conocidos=[])
    with pytest.raises(ErrorReglasConjuros) as excinfo:
        consumir_hueco_conjuro(ficha, _conjuro())
    assert excinfo.value.codigo == "LANZAMIENTO_INVALIDO"
    assert "conocidos" in str(excinfo.value)


def test_escalado_de_trucos_solo_desde_nivel_5():
    descarga = _conjuro()
    rayo = _conjuro("rayo_de_escarcha", dano="1d8", dano_nv5="2d8")
    assert expresion_dano_conjuro(descarga, 1) == "1d10"
    assert expresion_dano_conjuro(descarga, 4) == "1d10"
    assert expresion_dano_conjuro(descarga, 5) == "2d10"
    assert expresion_dano_conjuro(descarga, 10) == "2d10"
    assert expresion_dano_conjuro(rayo, 5) == "2d8"


def test_sin_escalado_en_conjuros_de_nivel_1_o_mas():
    proyectil = _conjuro(
        "proyectil_magico",
        nivel=1,
        coste_huecos=1,
        tipo_resolucion="impacto_auto",
        dano="3d4+3",
        dano_nv5=None,
        tipo_dano="fuerza",
    )
    assert expresion_dano_conjuro(proyectil, 10) == "3d4+3"
    assert expresion_dano_conjuro(_bola_de_fuego(), 10) == "6d6"


def test_sin_dano_devuelve_none():
    luz = _conjuro("luz", tipo_resolucion="utilidad", dano=None, dano_nv5=None, tipo_dano=None)
    assert expresion_dano_conjuro(luz, 10) is None
    assert calcular_dano_conjuro(luz, 10) is None
    assert expresion_dano_conjuro(_curar_heridas(), 10) is None


def test_dano_determinista_con_la_misma_semilla():
    descarga = _conjuro()
    primero = calcular_dano_conjuro(descarga, 5, semilla=123)
    segundo = calcular_dano_conjuro(descarga, 5, semilla=123)
    esperado = tirar("2d10", semilla=123)
    assert primero is not None
    assert primero == segundo
    assert primero.dados == esperado.dados
    assert primero.total == esperado.total


def test_descanso_largo_restaura_al_maximo_sin_tocar_otros_campos():
    ficha = _ficha(huecos_conjuro_max=6, huecos_conjuro_actual=2, hp_actual=4, oro=7)
    nueva = restaurar_huecos_descanso(ficha, "largo")
    assert nueva.huecos_conjuro_actual == 6
    assert nueva.hp_actual == 4
    assert nueva.oro == 7
    assert ficha.huecos_conjuro_actual == 2


def test_descanso_corto_sin_recuperacion_arcana_no_cambia():
    ficha = _ficha(huecos_conjuro_max=6, huecos_conjuro_actual=2, rasgos=[])
    nueva = restaurar_huecos_descanso(ficha, "corto")
    assert nueva.huecos_conjuro_actual == 2
    assert nueva is not ficha


def test_descanso_corto_con_recuperacion_arcana_suma_max_uno_por_dos_niveles():
    ficha = _ficha(
        nivel=3,
        huecos_conjuro_max=6,
        huecos_conjuro_actual=2,
        rasgos=["recuperacion_arcana"],
    )
    assert restaurar_huecos_descanso(ficha, "corto").huecos_conjuro_actual == 3


def test_descanso_corto_respeta_el_tope():
    ficha = _ficha(
        nivel=9,
        huecos_conjuro_max=15,
        huecos_conjuro_actual=13,
        rasgos=["recuperacion_arcana"],
    )
    assert restaurar_huecos_descanso(ficha, "corto").huecos_conjuro_actual == 15


def test_tipo_de_descanso_invalido():
    with pytest.raises(ErrorReglasConjuros) as excinfo:
        restaurar_huecos_descanso(_ficha(), "medio")
    assert excinfo.value.codigo == "TIPO_DESCANSO_INVALIDO"
