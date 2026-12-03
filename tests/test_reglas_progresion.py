"""Tests puros de reglas/progresion.py (DM-06)."""

from __future__ import annotations

from types import MappingProxyType
from typing import Any

import pytest

from dm_agent.esquemas.catalogo import EntradaConjuro, EntradaRasgo
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.reglas.progresion import (
    BONO_COMPETENCIA_POR_NIVEL,
    HUECOS_DIARIOS_POR_NIVEL,
    TABLA_XP,
    ErrorReglasProgresion,
    PlanSubidaNivel,
    aplicar_subida_nivel,
    bono_competencia,
    calcular_plan_subida,
    evaluar_balance_encuentro,
    huecos_diarios,
    puede_subir_nivel,
    xp_para_nivel,
)


def _atributos(**overrides: int) -> Atributos:
    valores = {
        "fuerza": 10,
        "destreza": 10,
        "constitucion": 14,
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
        "clase": "fighter",
        "clase_id": "fighter",
        "nivel": 2,
        "raza": "humano",
        "atributos": _atributos(),
        "hp_max": 10,
        "hp_actual": 10,
        "ca": 10,
        "bonificador_competencia": 2,
        "xp": 0,
    }
    datos.update(overrides)
    return Ficha(**datos)


def _rasgo(rasgo_id: str, clases: list[str] | None = None) -> EntradaRasgo:
    return EntradaRasgo(
        id=rasgo_id,
        nombre=rasgo_id.replace("_", " ").title(),
        clases_permitidas=clases or [],
        frecuencia="pasivo",
        descripcion="Rasgo de prueba.",
    )


def _conjuro(conjuro_id: str, nivel: int, clases: list[str]) -> EntradaConjuro:
    return EntradaConjuro(
        id=conjuro_id,
        nombre=conjuro_id.replace("_", " ").title(),
        nivel=nivel,
        coste_huecos=nivel,
        clases=clases,
        tipo_resolucion="utilidad",
        descripcion="Conjuro de prueba.",
    )


class TestTablas:
    def test_tablas_completas_e_inmutables(self):
        assert isinstance(TABLA_XP, MappingProxyType)
        assert isinstance(BONO_COMPETENCIA_POR_NIVEL, MappingProxyType)
        assert isinstance(HUECOS_DIARIOS_POR_NIVEL, MappingProxyType)
        assert dict(TABLA_XP) == {
            1: 0,
            2: 300,
            3: 750,
            4: 1350,
            5: 2100,
            6: 3000,
            7: 4100,
            8: 5400,
            9: 7000,
            10: 9000,
        }
        assert dict(BONO_COMPETENCIA_POR_NIVEL) == {
            1: 2,
            2: 2,
            3: 2,
            4: 2,
            5: 3,
            6: 3,
            7: 3,
            8: 3,
            9: 4,
            10: 4,
        }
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
        assert xp_para_nivel(3) == 750
        assert bono_competencia(9) == 4
        assert huecos_diarios(10) == 16
        with pytest.raises(TypeError):
            TABLA_XP[1] = 999

    @pytest.mark.parametrize("nivel", [0, 11, 20])
    def test_fuera_de_rango(self, nivel: int):
        with pytest.raises(ErrorReglasProgresion) as excinfo:
            xp_para_nivel(nivel)
        assert excinfo.value.codigo == "NIVEL_FUERA_DE_RANGO"
        with pytest.raises(ErrorReglasProgresion):
            bono_competencia(nivel)
        with pytest.raises(ErrorReglasProgresion):
            huecos_diarios(nivel)


class TestPuedeSubirNivel:
    def test_bloqueado_en_aventura_activa(self):
        ok, motivo = puede_subir_nivel(_ficha(xp=1000), aventura_activa=True)
        assert ok is False
        assert "aventura" in motivo

    def test_bloqueado_en_tope_10(self):
        ok, motivo = puede_subir_nivel(_ficha(nivel=10, xp=9000), aventura_activa=False)
        assert ok is False
        assert "máximo" in motivo

    @pytest.mark.parametrize(("xp", "esperado"), [(299, False), (300, True)])
    def test_frontera_xp_1_a_2(self, xp: int, esperado: bool):
        ok, _ = puede_subir_nivel(_ficha(nivel=1, xp=xp), aventura_activa=False)
        assert ok is esperado

    @pytest.mark.parametrize(("xp", "esperado"), [(8999, False), (9000, True)])
    def test_frontera_xp_9_a_10(self, xp: int, esperado: bool):
        ok, _ = puede_subir_nivel(_ficha(nivel=9, xp=xp), aventura_activa=False)
        assert ok is esperado

    def test_valido(self):
        ok, motivo = puede_subir_nivel(_ficha(nivel=2, xp=750), aventura_activa=False)
        assert (ok, motivo) == (True, "")

    def test_motivo_indica_la_xp_que_falta(self):
        _, motivo = puede_subir_nivel(_ficha(nivel=2, xp=700), aventura_activa=False)
        assert "750" in motivo


class TestCalcularPlan:
    def test_hp_con_dado_d10_y_con_14(self):
        plan = calcular_plan_subida(
            _ficha(), dado_golpe=10, catalogo_rasgos=[], catalogo_conjuros=[]
        )
        assert plan.hp_ganados == 8  # 6 + mod_CON 2
        assert plan.nuevo_hp_max == 18

    def test_duro_de_pelar_suma_dos(self):
        plan = calcular_plan_subida(
            _ficha(rasgos=["duro_de_pelar"]),
            dado_golpe=10,
            catalogo_rasgos=[],
            catalogo_conjuros=[],
        )
        assert plan.hp_ganados == 10

    def test_hp_minimo_uno(self):
        ficha = _ficha(atributos=_atributos(constitucion=1))
        plan = calcular_plan_subida(ficha, dado_golpe=4, catalogo_rasgos=[], catalogo_conjuros=[])
        assert plan.hp_ganados == 1

    def test_competencia_y_huecos_por_nivel(self):
        plan = calcular_plan_subida(
            _ficha(nivel=2), dado_golpe=10, catalogo_rasgos=[], catalogo_conjuros=[]
        )
        assert (plan.nivel_objetivo, plan.nueva_competencia, plan.nuevos_huecos_max) == (3, 2, 6)
        plan5 = calcular_plan_subida(
            _ficha(nivel=4, hp_max=20), dado_golpe=10, catalogo_rasgos=[], catalogo_conjuros=[]
        )
        assert (plan5.nueva_competencia, plan5.nuevos_huecos_max) == (3, 9)
        plan9 = calcular_plan_subida(
            _ficha(nivel=8, hp_max=20), dado_golpe=10, catalogo_rasgos=[], catalogo_conjuros=[]
        )
        assert (plan9.nueva_competencia, plan9.nuevos_huecos_max) == (4, 15)

    def test_rasgo_requerido_en_3_6_y_9(self):
        for nivel in (2, 5, 8):
            plan = calcular_plan_subida(
                _ficha(nivel=nivel), dado_golpe=10, catalogo_rasgos=[], catalogo_conjuros=[]
            )
            assert plan.requiere_elegir_rasgo is True
            assert plan.nivel_objetivo in (3, 6, 9)
        for nivel in (1, 3, 4, 6, 7, 9):
            plan = calcular_plan_subida(
                _ficha(nivel=nivel), dado_golpe=10, catalogo_rasgos=[], catalogo_conjuros=[]
            )
            assert plan.requiere_elegir_rasgo is False

    def test_candidatos_de_rasgo_por_clase_sin_repetidos(self):
        catalogo = [
            _rasgo("estilo_defensa", ["fighter"]),
            _rasgo("alerta", []),
            _rasgo("ataque_furtivo", ["rogue"]),
            _rasgo("ya_elegido", ["fighter"]),
        ]
        ficha = _ficha(rasgos=["ya_elegido"])
        plan = calcular_plan_subida(
            ficha, dado_golpe=10, catalogo_rasgos=catalogo, catalogo_conjuros=[]
        )
        assert plan.rasgos_candidatos == ("estilo_defensa", "alerta")

    def test_conjuro_requerido_solo_para_lanzadores(self):
        catalogo = [
            _conjuro("luz", 0, ["wizard", "cleric"]),
            _conjuro("bola_de_fuego", 3, ["wizard"]),
            _conjuro("curar_heridas", 1, ["cleric"]),
        ]
        wizard = calcular_plan_subida(
            _ficha(clase="wizard", clase_id="wizard", nivel=2),
            dado_golpe=6,
            catalogo_rasgos=[],
            catalogo_conjuros=catalogo,
        )
        fighter = calcular_plan_subida(
            _ficha(clase="fighter", clase_id="fighter", nivel=2),
            dado_golpe=6,
            catalogo_rasgos=[],
            catalogo_conjuros=catalogo,
        )
        assert wizard.requiere_elegir_conjuro is True
        assert "luz" in wizard.conjuros_candidatos
        assert "bola_de_fuego" not in wizard.conjuros_candidatos  # nivel 3 > máximo 2 en nv.3
        assert fighter.requiere_elegir_conjuro is False
        assert fighter.conjuros_candidatos == ()

    def test_conjuro_requerido_sin_catalogo_no(self):
        plan = calcular_plan_subida(
            _ficha(clase="wizard", clase_id="wizard"),
            dado_golpe=6,
            catalogo_rasgos=[],
            catalogo_conjuros=[],
        )
        assert plan.requiere_elegir_conjuro is False

    def test_objetivo_mayor_que_10_falla(self):
        with pytest.raises(ErrorReglasProgresion) as excinfo:
            calcular_plan_subida(
                _ficha(nivel=10), dado_golpe=10, catalogo_rasgos=[], catalogo_conjuros=[]
            )
        assert excinfo.value.codigo == "NIVEL_FUERA_DE_RANGO"


class TestAplicarSubida:
    def _plan(
        self,
        ficha: Ficha,
        catalogo_rasgos: list[EntradaRasgo] | None = None,
        catalogo_conjuros: list[EntradaConjuro] | None = None,
    ) -> PlanSubidaNivel:
        return calcular_plan_subida(
            ficha,
            dado_golpe=10,
            catalogo_rasgos=catalogo_rasgos or [],
            catalogo_conjuros=catalogo_conjuros or [],
        )

    def test_aplica_hp_competencia_huecos_rasgo_y_conjuro_sin_tocar_xp(self):
        catalogo_rasgos = [_rasgo("estilo_defensa", ["wizard"])]
        catalogo_conjuros = [_conjuro("luz", 0, ["wizard"])]
        ficha = _ficha(
            clase="wizard",
            clase_id="wizard",
            xp=750,
            hp_max=10,
            hp_actual=6,
            subida_nivel_pendiente=True,
        )
        plan = self._plan(ficha, catalogo_rasgos, catalogo_conjuros)
        nueva = aplicar_subida_nivel(
            ficha,
            plan,
            rasgo_elegido="estilo_defensa",
            conjuro_elegido="luz",
        )
        assert nueva.nivel == 3
        assert (nueva.hp_max, nueva.hp_actual) == (18, 14)
        assert nueva.bonificador_competencia == 2
        assert nueva.huecos_conjuro_max == 6
        assert nueva.rasgos == ["estilo_defensa"]
        assert nueva.conjuros_conocidos == ["luz"]
        assert nueva.subida_nivel_pendiente is False
        assert nueva.xp == 750  # no se toca
        assert ficha.nivel == 2  # no mutación
        assert ficha.rasgos == []

    def test_no_duplica_conjuro_con_catalogo_id(self):
        ficha = _ficha(
            clase="wizard",
            clase_id="wizard",
            nivel=1,
            conjuros_conocidos=["srd:conjuro:luz"],
        )
        catalogo = [_conjuro("luz", 0, ["wizard"]), _conjuro("rayo_de_escarcha", 0, ["wizard"])]
        plan = self._plan(ficha, catalogo_conjuros=catalogo)
        assert "luz" not in plan.conjuros_candidatos
        nueva = aplicar_subida_nivel(ficha, plan, conjuro_elegido="rayo_de_escarcha")
        assert nueva.conjuros_conocidos == ["srd:conjuro:luz", "rayo_de_escarcha"]

    def test_nivel_incoherente(self):
        ficha = _ficha(nivel=3)
        plan = self._plan(_ficha(nivel=2))
        with pytest.raises(ErrorReglasProgresion) as excinfo:
            aplicar_subida_nivel(ficha, plan, rasgo_elegido="alerta")
        assert excinfo.value.codigo == "NIVEL_INCOHERENTE"

    def test_rasgo_requerido_e_invalido(self):
        ficha = _ficha(rasgos=[])
        plan = self._plan(ficha, catalogo_rasgos=[_rasgo("alerta")])
        with pytest.raises(ErrorReglasProgresion) as requerido:
            aplicar_subida_nivel(ficha, plan)
        assert requerido.value.codigo == "RASGO_REQUERIDO"
        with pytest.raises(ErrorReglasProgresion) as invalido:
            aplicar_subida_nivel(ficha, plan, rasgo_elegido="otro")
        assert invalido.value.codigo == "RASGO_INVALIDO"

    def test_conjuro_requerido_e_invalido(self):
        ficha = _ficha(clase="wizard", clase_id="wizard")
        plan = self._plan(
            ficha,
            catalogo_rasgos=[_rasgo("alerta")],
            catalogo_conjuros=[_conjuro("luz", 0, ["wizard"])],
        )
        with pytest.raises(ErrorReglasProgresion) as requerido:
            aplicar_subida_nivel(ficha, plan, rasgo_elegido="alerta")
        assert requerido.value.codigo == "CONJURO_REQUERIDO"
        with pytest.raises(ErrorReglasProgresion) as invalido:
            aplicar_subida_nivel(
                ficha, plan, rasgo_elegido="alerta", conjuro_elegido="bola_de_fuego"
            )
        assert invalido.value.codigo == "CONJURO_INVALIDO"


class TestBalanceEncuentro:
    def test_facil(self):
        resultado = evaluar_balance_encuentro(3, 20, [{"hp_max": 14, "dano_turno": 5}])
        assert resultado["tier_sugerido"] == "facil"
        assert resultado["hp_ratio"] == pytest.approx(0.7)
        assert resultado["dano_ratio"] == pytest.approx(0.25)
        assert resultado["equilibrado"] is True
        assert resultado["violaciones"] == []

    def test_moderado(self):
        resultado = evaluar_balance_encuentro(3, 20, [{"hp_max": 22, "dano_turno": 7}])
        assert resultado["tier_sugerido"] == "moderado"
        assert resultado["equilibrado"] is True

    def test_dificil(self):
        resultado = evaluar_balance_encuentro(
            5, 20, [{"hp_max": 15}, {"hp_max": 15, "dano_turno": 9}]
        )
        assert resultado["tier_sugerido"] == "dificil"
        assert resultado["equilibrado"] is True

    def test_jefe(self):
        resultado = evaluar_balance_encuentro(
            5, 20, [{"hp_max": 40, "dano_turno": 10, "es_jefe": True}]
        )
        assert resultado["tier_sugerido"] == "jefe"
        assert resultado["equilibrado"] is True

    @pytest.mark.parametrize(
        ("hp", "dano", "tier"),
        [(16, 5, "facil"), (26, 7, "moderado"), (34, 9, "dificil"), (44, 10, "jefe")],
    )
    def test_fronteras_superiores_de_hp(self, hp: int, dano: int, tier: str):
        assert (
            evaluar_balance_encuentro(5, 20, [{"hp_max": hp, "dano_turno": dano}])["tier_sugerido"]
            == tier
        )

    def test_dano_excedido_rompe_el_tier(self):
        resultado = evaluar_balance_encuentro(3, 20, [{"hp_max": 14, "dano_turno": 6}])
        assert resultado["tier_sugerido"] is None
        assert resultado["equilibrado"] is False
        assert any("daño" in violacion for violacion in resultado["violaciones"])

    def test_demasiados_enemigos_para_el_tier(self):
        resultado = evaluar_balance_encuentro(
            2, 20, [{"hp_max": 7, "dano_turno": 2}, {"hp_max": 7, "dano_turno": 2}]
        )
        assert resultado["tier_sugerido"] is None
        assert any("enemigos activos" in violacion for violacion in resultado["violaciones"])

    def test_facil_permite_dos_enemigos_desde_nivel_4(self):
        resultado = evaluar_balance_encuentro(
            5, 20, [{"hp_max": 7, "dano_turno": 2}, {"hp_max": 7, "dano_turno": 2}]
        )
        assert resultado["tier_sugerido"] == "facil"

    def test_dificil_limita_a_dos_enemigos_en_nivel_bajo(self):
        resultado = evaluar_balance_encuentro(
            2, 20, [{"hp_max": 10}, {"hp_max": 10}, {"hp_max": 10}]
        )
        assert resultado["tier_sugerido"] is None
        assert any("enemigos activos" in violacion for violacion in resultado["violaciones"])

    def test_jefe_con_esbirro_valido(self):
        resultado = evaluar_balance_encuentro(
            5, 20, [{"hp_max": 30, "es_jefe": True}, {"hp_max": 10}]
        )
        assert resultado["tier_sugerido"] == "jefe"
        assert resultado["equilibrado"] is True

    def test_jefe_con_esbirro_demasiado_grande(self):
        resultado = evaluar_balance_encuentro(
            5, 20, [{"hp_max": 28, "es_jefe": True}, {"hp_max": 16}]
        )
        assert resultado["tier_sugerido"] is None
        assert any("esbirro" in violacion for violacion in resultado["violaciones"])

    def test_jefe_con_dos_esbirros(self):
        resultado = evaluar_balance_encuentro(
            5, 20, [{"hp_max": 34, "es_jefe": True}, {"hp_max": 5}, {"hp_max": 5}]
        )
        assert resultado["tier_sugerido"] is None
        assert any("esbirro" in violacion for violacion in resultado["violaciones"])

    def test_limites_por_nivel(self):
        bajo = evaluar_balance_encuentro(2, 20, [{"hp_max": 12}])
        alto = evaluar_balance_encuentro(5, 20, [{"hp_max": 20}])
        assert bajo["limites"]["facil"]["enemigos_max"] == 1
        assert bajo["limites"]["dificil"]["enemigos_max"] == 2
        assert alto["limites"]["facil"]["enemigos_max"] == 2
        assert alto["limites"]["dificil"]["enemigos_max"] == 3
        assert alto["limites"]["jefe"]["hp_min"] == 1.8

    def test_sin_enemigos(self):
        resultado = evaluar_balance_encuentro(3, 20, [])
        assert resultado["tier_sugerido"] is None
        assert resultado["equilibrado"] is False
        assert resultado["violaciones"]

    def test_enemigo_sin_hp_falla(self):
        with pytest.raises(ErrorReglasProgresion) as excinfo:
            evaluar_balance_encuentro(3, 20, [{"dano_turno": 5}])
        assert excinfo.value.codigo == "ENEMIGO_INVALIDO"

    def test_hp_max_pj_invalido(self):
        with pytest.raises(ErrorReglasProgresion) as excinfo:
            evaluar_balance_encuentro(3, 0, [{"hp_max": 10}])
        assert excinfo.value.codigo == "HP_INVALIDO"

    def test_nivel_fuera_de_rango(self):
        with pytest.raises(ErrorReglasProgresion) as excinfo:
            evaluar_balance_encuentro(11, 20, [{"hp_max": 10}])
        assert excinfo.value.codigo == "NIVEL_FUERA_DE_RANGO"
