"""Tests unitarios del motor puro de habilidades SRD (DM-01)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.herramientas.dados import tirar, tirar_desventaja, tirar_ventaja
from dm_agent.reglas.habilidades import (
    ATRIBUTOS,
    HABILIDAD_A_ATRIBUTO,
    HABILIDADES_FRECUENTES,
    HABILIDADES_SRD,
    ResultadoPrueba,
    inferir_habilidad,
    modificador_atributo,
    normalizar_habilidad,
    resolver_prueba_habilidad,
    resolver_salvacion,
)


def _atributos(**overrides: int) -> Atributos:
    valores = {
        "fuerza": 10,
        "destreza": 10,
        "constitucion": 10,
        "inteligencia": 10,
        "sabiduria": 10,
        "carisma": 10,
    }
    valores.update(overrides)
    return Atributos(**valores)


def _ficha(**overrides: Any) -> Ficha:
    datos: dict[str, Any] = {
        "id": "pj-1",
        "nombre": "Aventurero",
        "clase": "guerrero",
        "nivel": 1,
        "raza": "humano",
        "atributos": _atributos(),
        "hp_max": 10,
        "hp_actual": 10,
        "ca": 15,
        "bonificador_competencia": 2,
    }
    datos.update(overrides)
    return Ficha(**datos)


def _doble(**extra: Any) -> SimpleNamespace:
    datos: dict[str, Any] = {"atributos": _atributos(), "bonificador_competencia": 3}
    datos.update(extra)
    return SimpleNamespace(**datos)


def _semilla_que_saca(cara: int) -> int:
    for semilla in range(500):
        if tirar("1d20", semilla=semilla).dados[0] == cara:
            return semilla
    raise AssertionError(f"no se encontró semilla para {cara}")


def test_catalogo_de_18_habilidades_canonicas_en_orden():
    assert len(HABILIDADES_SRD) == 18
    assert len(set(HABILIDADES_SRD)) == 18
    assert HABILIDADES_SRD == (
        "acrobacias",
        "atletismo",
        "c_arcano",
        "engano",
        "historia",
        "interpretacion",
        "intimidacion",
        "investigacion",
        "juego_de_manos",
        "medicina",
        "naturaleza",
        "percepcion",
        "perspicacia",
        "persuasion",
        "religion",
        "sigilo",
        "supervivencia",
        "trato_con_animales",
    )


def test_habilidades_frecuentes_son_diez_sin_duplicados_y_subconjunto():
    assert len(HABILIDADES_FRECUENTES) == 10
    assert len(set(HABILIDADES_FRECUENTES)) == 10
    assert set(HABILIDADES_FRECUENTES) <= set(HABILIDADES_SRD)
    assert HABILIDADES_FRECUENTES == (
        "percepcion",
        "perspicacia",
        "investigacion",
        "atletismo",
        "acrobacias",
        "sigilo",
        "persuasion",
        "engano",
        "intimidacion",
        "supervivencia",
    )


def test_mapeo_completo_a_los_seis_atributos():
    assert set(HABILIDAD_A_ATRIBUTO) == set(HABILIDADES_SRD)
    assert set(HABILIDAD_A_ATRIBUTO.values()) <= set(ATRIBUTOS)
    assert set(HABILIDAD_A_ATRIBUTO.values()) == set(ATRIBUTOS) - {"constitucion"}
    assert dict(HABILIDAD_A_ATRIBUTO) == {
        "acrobacias": "destreza",
        "atletismo": "fuerza",
        "c_arcano": "inteligencia",
        "engano": "carisma",
        "historia": "inteligencia",
        "interpretacion": "carisma",
        "intimidacion": "carisma",
        "investigacion": "inteligencia",
        "juego_de_manos": "destreza",
        "medicina": "sabiduria",
        "naturaleza": "inteligencia",
        "percepcion": "sabiduria",
        "perspicacia": "sabiduria",
        "persuasion": "carisma",
        "religion": "inteligencia",
        "sigilo": "destreza",
        "supervivencia": "sabiduria",
        "trato_con_animales": "carisma",
    }


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("Percepción", "percepcion"),
        ("PERCEPCION", "percepcion"),
        (" perception ", "percepcion"),
        ("Perception", "percepcion"),
        ("Sleight of Hand", "juego_de_manos"),
        ("sleight-of-hand", "juego_de_manos"),
        ("juego de manos", "juego_de_manos"),
        ("conocimiento_arcano", "c_arcano"),
        ("Conocimiento Arcano", "c_arcano"),
        ("Arcana", "c_arcano"),
        ("Engaño", "engano"),
        ("deception", "engano"),
        ("Animal Handling", "trato_con_animales"),
        ("trato con animales", "trato_con_animales"),
        ("Insight", "perspicacia"),
        ("stealth", "sigilo"),
        ("acrobacias", "acrobacias"),
    ],
)
def test_normalizar_habilidad_admite_es_en_tildes_y_alias(entrada: str, esperado: str):
    assert normalizar_habilidad(entrada) == esperado


@pytest.mark.parametrize("entrada", ["no_existe", "", "percepción mágica", "123"])
def test_normalizar_habilidad_desconocida_falla(entrada: str):
    with pytest.raises(ValueError):
        normalizar_habilidad(entrada)


def test_normalizar_habilidad_rechaza_no_texto():
    with pytest.raises(ValueError):
        normalizar_habilidad(None)


@pytest.mark.parametrize(
    ("descripcion", "esperado"),
    [
        ("Quiero trepar por la pared", "atletismo"),
        ("Escalar el muro del castillo", "atletismo"),
        ("Voy a saltar el foso", "atletismo"),
        ("Empujar la puerta a la fuerza", "atletismo"),
        ("Me escondo tras la columna", "sigilo"),
        ("Colarse en la sala", "sigilo"),
        ("Buscar en el escritorio", "investigacion"),
        ("Registrar la habitación", "investigacion"),
        ("Examinar el cadáver", "investigacion"),
        ("Escuchar tras la puerta", "percepcion"),
        ("Observar el horizonte", "percepcion"),
        ("Vigilar el campamento", "percepcion"),
        ("Convencer al guardia", "persuasion"),
        ("Negociar el precio", "persuasion"),
        ("Mentir al mercader", "engano"),
        ("Embaucar al noble", "engano"),
        ("Amenazar al bandido", "intimidacion"),
        ("Rastrear las huellas", "supervivencia"),
        ("Orientarse en el bosque", "supervivencia"),
        ("Curar la herida", "medicina"),
        ("Estabilizar al caído", "medicina"),
        ("Recordar la historia del reino", "historia"),
        ("Identificar la magia de la runa", "c_arcano"),
        ("Calmar al animal", "trato_con_animales"),
        ("Actuar ante la corte", "interpretacion"),
        ("Cantar una balada", "interpretacion"),
        ("Intuir sus motivos", "perspicacia"),
        ("Leer a la guardia", "perspicacia"),
        ("Abrir la cerradura", "juego_de_manos"),
        ("Forzar la puerta", "atletismo"),
    ],
)
def test_inferir_habilidad_por_intencion(descripcion: str, esperado: str):
    assert inferir_habilidad(descripcion) == esperado


@pytest.mark.parametrize("descripcion", ["", "Decirme la hora", "Preparar una poción"])
def test_inferir_habilidad_sin_coincidencia_devuelve_none(descripcion: str):
    assert inferir_habilidad(descripcion) is None


def test_inferir_habilidad_es_estable():
    texto = "Intento convencer al guardia de que nos deje pasar"
    assert inferir_habilidad(texto) == inferir_habilidad(texto) == "persuasion"


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(1, -5), (8, -1), (9, -1), (10, 0), (11, 0), (20, 5), (30, 10)],
)
def test_modificador_atributo_en_bordes(valor: int, esperado: int):
    assert modificador_atributo(valor) == esperado


def test_prueba_normal_usa_un_d20_y_es_determinista():
    ficha = _ficha(atributos=_atributos(destreza=14), bonificador_competencia=2)
    esperada = tirar("1d20", semilla=123)

    primero = resolver_prueba_habilidad(ficha, "acrobacias", 10, semilla=123)
    segundo = resolver_prueba_habilidad(ficha, "acrobacias", 10, semilla=123)

    assert primero == segundo
    assert isinstance(primero, ResultadoPrueba)
    assert primero.tipo == "habilidad"
    assert primero.clave == "acrobacias"
    assert primero.atributo == "destreza"
    assert primero.tiradas_d20 == [esperada.dados[0]]
    assert primero.tirada_elegida == esperada.dados[0]
    assert primero.modificador_atributo == 2
    assert primero.bonificador_competencia == 0
    assert primero.total == esperada.dados[0] + 2


def test_ventaja_y_desventaja_toman_el_dado_correcto():
    ficha = _ficha()
    con_ventaja = tirar_ventaja("1d20", semilla=7)
    con_desventaja = tirar_desventaja("1d20", semilla=7)

    ventaja = resolver_prueba_habilidad(ficha, "percepcion", 10, modo="ventaja", semilla=7)
    desventaja = resolver_prueba_habilidad(ficha, "percepcion", 10, modo="desventaja", semilla=7)

    assert ventaja.tirada_elegida == con_ventaja.dados[0] == max(ventaja.tiradas_d20)
    assert desventaja.tirada_elegida == con_desventaja.dados[0] == min(desventaja.tiradas_d20)
    assert len(ventaja.tiradas_d20) == len(desventaja.tiradas_d20) == 2


def test_critico_y_pifia_se_marcan_con_20_y_1_natural():
    ficha = _ficha()
    critico = resolver_prueba_habilidad(ficha, "percepcion", 10, semilla=_semilla_que_saca(20))
    pifia = resolver_prueba_habilidad(ficha, "percepcion", 10, semilla=_semilla_que_saca(1))

    assert critico.tirada_elegida == 20
    assert critico.critico is True
    assert critico.pifia is False
    assert pifia.tirada_elegida == 1
    assert pifia.pifia is True
    assert pifia.critico is False


def test_exito_en_el_limite_total_igual_a_cd():
    ficha = _ficha(atributos=_atributos(fuerza=10), bonificador_competencia=2)
    semilla = 99
    dado = tirar("1d20", semilla=semilla).dados[0]

    justo = resolver_prueba_habilidad(ficha, "atletismo", dado, semilla=semilla)
    uno_menos = resolver_prueba_habilidad(ficha, "atletismo", dado + 1, semilla=semilla)
    uno_mas = resolver_prueba_habilidad(ficha, "atletismo", dado - 1, semilla=semilla)

    assert justo.total == dado
    assert justo.exito is True
    assert uno_menos.exito is False
    assert uno_mas.exito is True


def test_competencia_de_habilidad_solo_suma_cuando_corresponde():
    ficha = _doble(competencias_habilidades=["percepcion"])
    semilla = 5
    dado = tirar("1d20", semilla=semilla).dados[0]

    con = resolver_prueba_habilidad(ficha, "percepcion", 10, semilla=semilla)
    sin = resolver_prueba_habilidad(ficha, "sigilo", 10, semilla=semilla)

    assert con.bonificador_competencia == 3
    assert con.total == dado + 3
    assert sin.bonificador_competencia == 0
    assert sin.total == dado


def test_competencia_acepta_alias_normalizado():
    ficha = _doble(competencias_habilidades=["Perception"])
    resultado = resolver_prueba_habilidad(ficha, "percepcion", 10, semilla=1)
    assert resultado.bonificador_competencia == 3


def test_salvacion_suma_competencia_del_atributo_correcto():
    ficha = _doble(
        atributos=_atributos(destreza=14, fuerza=10),
        competencias_salvaciones=["destreza"],
    )
    semilla = 11
    dado = tirar("1d20", semilla=semilla).dados[0]

    destreza = resolver_salvacion(ficha, "destreza", 10, semilla=semilla)
    fuerza = resolver_salvacion(ficha, "fuerza", 10, semilla=semilla)

    assert destreza.tipo == "salvacion"
    assert destreza.clave == "destreza"
    assert destreza.atributo == "destreza"
    assert destreza.modificador_atributo == 2
    assert destreza.bonificador_competencia == 3
    assert destreza.total == dado + 2 + 3
    assert fuerza.bonificador_competencia == 0
    assert fuerza.total == dado


def test_ficha_actual_sin_campos_de_competencia_funciona():
    ficha = _ficha(atributos=_atributos(sabiduria=12), bonificador_competencia=2)
    resultado = resolver_prueba_habilidad(ficha, "percepcion", 10, semilla=42)
    esperada = tirar("1d20", semilla=42)

    assert resultado.bonificador_competencia == 0
    assert resultado.total == esperada.dados[0] + 1


def test_modificador_situacional_se_suma():
    ficha = _ficha()
    semilla = 3
    dado = tirar("1d20", semilla=semilla).dados[0]
    resultado = resolver_prueba_habilidad(
        ficha, "percepcion", 10, mod_situacional=-2, semilla=semilla
    )
    assert resultado.modificador_situacional == -2
    assert resultado.total == dado - 2


@pytest.mark.parametrize("modo", ["raro", "", "VENTAJA"])
def test_modo_invalido_falla(modo: str):
    with pytest.raises(ValueError):
        resolver_prueba_habilidad(_ficha(), "percepcion", 10, modo=modo, semilla=1)


def test_habilidad_y_atributo_desconocidos_fallan():
    with pytest.raises(ValueError):
        resolver_prueba_habilidad(_ficha(), "volar", 10, semilla=1)
    with pytest.raises(ValueError):
        resolver_salvacion(_ficha(), "suerte", 10, semilla=1)


def test_no_muta_la_ficha():
    ficha = _ficha()
    antes = ficha.model_dump()
    resolver_prueba_habilidad(ficha, "percepcion", 10, semilla=1)
    resolver_salvacion(ficha, "destreza", 10, semilla=1)
    assert ficha.model_dump() == antes


def test_no_muta_el_doble_con_competencias():
    ficha = _doble(competencias_habilidades=["percepcion"], competencias_salvaciones=["destreza"])
    antes = dict(vars(ficha))
    resolver_prueba_habilidad(ficha, "percepcion", 10, semilla=1)
    resolver_salvacion(ficha, "destreza", 10, semilla=1)
    assert vars(ficha) == antes
