"""Tests puros de la política de IA enemiga (DM-16)."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any

import pytest

from dm_agent.esquemas.combate import CombateNarrativo, EnemigoCombate
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.reglas.equipo import FuenteAtaque
from dm_agent.reglas.ia_enemiga import DecisionEnemigo, elegir_accion_enemigo


def _atributos() -> Atributos:
    return Atributos(
        fuerza=10,
        destreza=10,
        constitucion=10,
        inteligencia=10,
        sabiduria=10,
        carisma=10,
    )


def _ficha(**overrides: Any) -> Ficha:
    datos: dict[str, Any] = {
        "id": "pj-1",
        "nombre": "Aventurero",
        "clase": "fighter",
        "clase_id": "fighter",
        "nivel": 1,
        "raza": "humano",
        "atributos": _atributos(),
        "hp_max": 12,
        "hp_actual": 12,
        "ca": 14,
        "bonificador_competencia": 2,
    }
    datos.update(overrides)
    return Ficha(**datos)


def _enemigo(**overrides: Any) -> EnemigoCombate:
    datos: dict[str, Any] = {
        "id": "enemigo:testigo",
        "nombre": "Testigo",
        "hp_max": 8,
        "hp_actual": 8,
        "ca": 13,
        "estado": "activo",
        "distancia": "corta",
        "tags": [],
    }
    datos.update(overrides)
    return EnemigoCombate(**datos)


def _combate(enemigo: EnemigoCombate | None = None) -> CombateNarrativo:
    return CombateNarrativo(
        id="combate:1",
        campaña_id="campana_test",
        personaje_id="pj-1",
        enemigos=[enemigo or _enemigo()],
    )


def _fuente() -> FuenteAtaque:
    return FuenteAtaque(
        objeto_id="espada_corta",
        nombre="Espada corta",
        modificador_ataque=4,
        dano="1d6+2",
        tipo_dano="perforante",
        atributo_usado="fuerza",
        competente=True,
    )


@pytest.mark.parametrize("estado", ["derrotado", "huido", "inactivo"])
def test_estados_terminales_se_retiran(estado: str):
    enemigo = _enemigo(estado=estado, hp_actual=8, distancia="corta")
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "retirarse"
    assert decision.objetivo_id == "pj-1"
    assert estado in decision.motivo
    assert (decision.modificador_ataque, decision.dano, decision.tipo_dano) == (None, None, None)


@pytest.mark.parametrize("estado", ["paralizado", "aturdido", "derribado", "noqueado"])
def test_estados_incapacitantes_defienden(estado: str):
    enemigo = _enemigo(estado=estado)
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "defender"
    assert decision.objetivo_id == "pj-1"
    assert estado in decision.motivo
    assert (decision.modificador_ataque, decision.dano, decision.tipo_dano) == (None, None, None)


def test_estado_se_normaliza_antes_de_comparar():
    enemigo = _enemigo(estado="  Derrotado ")
    assert elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo).accion == "retirarse"


@pytest.mark.parametrize(
    "ficha",
    [
        _ficha(hp_actual=0),
        _ficha(condiciones=["inconsciente"]),
        _ficha(condiciones=["Derrotado"]),
    ],
)
def test_sin_objetivo_valido_se_retira_sin_objetivo(ficha: Ficha):
    enemigo = _enemigo()
    decision = elegir_accion_enemigo(_combate(enemigo), ficha, enemigo)
    assert decision.accion == "retirarse"
    assert decision.objetivo_id is None
    assert "sin objetivo válido" in decision.motivo


def test_hp_bajo_sin_sin_miedo_se_retira():
    enemigo = _enemigo(hp_max=8, hp_actual=2)  # 0.25 exacto
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "retirarse"
    assert "HP bajo" in decision.motivo


def test_hp_por_encima_del_umbral_ataca():
    enemigo = _enemigo(hp_max=8, hp_actual=3)  # 0.375
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "atacar"


def test_hp_bajo_con_sin_miedo_no_se_retira():
    enemigo = _enemigo(hp_max=8, hp_actual=2, tags=["sin_miedo"])
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "atacar"


@pytest.mark.parametrize("tag", ["sin_miedo", "no_retirada"])
def test_hp_critico_con_valentia_defiende(tag: str):
    enemigo = _enemigo(hp_max=10, hp_actual=1, tags=[tag])
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "defender"
    assert "HP crítico" in decision.motivo


def test_estado_terminal_tiene_prioridad_sobre_hp_y_distancia():
    enemigo = _enemigo(estado="huido", hp_actual=1, distancia="larga")
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "retirarse"
    assert "estado terminal" in decision.motivo


@pytest.mark.parametrize("distancia", ["media", "larga", "fuera_de_alcance"])
def test_distancias_largas_se_acercan(distancia: str):
    enemigo = _enemigo(distancia=distancia)
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "acercarse"
    assert decision.objetivo_id == "pj-1"
    assert (decision.modificador_ataque, decision.dano, decision.tipo_dano) == (None, None, None)


@pytest.mark.parametrize("distancia", ["cuerpo_a_cuerpo", "corta"])
def test_distancias_cortas_atacan(distancia: str):
    enemigo = _enemigo(distancia=distancia)
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "atacar"


def test_distancia_none_se_trata_como_corta():
    enemigo = _enemigo(distancia=None)
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "atacar"
    assert "alcance cuerpo a cuerpo/corta" in decision.motivo


def test_ataque_con_fuente_propaga_estadisticas():
    enemigo = _enemigo()
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo, fuente_ataque=_fuente())
    assert decision.accion == "atacar"
    assert decision.modificador_ataque == 4
    assert decision.dano == "1d6+2"
    assert decision.tipo_dano == "perforante"


def test_ataque_sin_fuente_no_inventa_estadisticas():
    enemigo = _enemigo()
    decision = elegir_accion_enemigo(_combate(enemigo), _ficha(), enemigo)
    assert decision.accion == "atacar"
    assert decision.modificador_ataque is None
    assert decision.dano is None
    assert decision.tipo_dano is None
    assert "no disponibles" in decision.motivo


def test_decision_es_inmutable():
    decision = elegir_accion_enemigo(_combate(), _ficha(), _enemigo())
    assert isinstance(decision, DecisionEnemigo)
    with pytest.raises(FrozenInstanceError):
        decision.accion = "defender"


def test_es_determinista():
    combate = _combate()
    ficha = _ficha()
    enemigo = _enemigo(distancia="media")
    primera = elegir_accion_enemigo(combate, ficha, enemigo)
    segunda = elegir_accion_enemigo(combate, ficha, enemigo)
    assert primera == segunda


def test_no_muta_las_entradas():
    combate = _combate()
    ficha = _ficha()
    enemigo = _enemigo(distancia="media")
    antes = (combate.model_dump(), ficha.model_dump(), enemigo.model_dump())

    elegir_accion_enemigo(combate, ficha, enemigo, fuente_ataque=_fuente())

    assert (combate.model_dump(), ficha.model_dump(), enemigo.model_dump()) == antes
