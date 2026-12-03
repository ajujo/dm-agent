"""Tests puros de reglas/equipo.py (DM-04)."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any

import pytest

from dm_agent.esquemas.catalogo import EntradaObjeto
from dm_agent.esquemas.ficha import Atributos, Ficha, ObjetoInventario
from dm_agent.reglas.equipo import (
    CAPACIDAD_MAX_OBJETOS,
    ErrorReglasEquipo,
    FuenteAtaque,
    calcular_ca_efectiva,
    calcular_compra,
    calcular_venta,
    capacidad_disponible,
    puede_anadir,
    resolver_fuente_ataque,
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
        "clase": "fighter",
        "clase_id": "fighter",
        "nivel": 1,
        "raza": "humano",
        "atributos": _atributos(),
        "hp_max": 10,
        "hp_actual": 10,
        "ca": 10,
        "bonificador_competencia": 2,
    }
    datos.update(overrides)
    return Ficha(**datos)


def _item(objeto_id: str = "espada_corta", **overrides: Any) -> ObjetoInventario:
    datos: dict[str, Any] = {
        "id": objeto_id,
        "nombre": objeto_id.replace("_", " ").title(),
        "cantidad": 1,
        "equipado": False,
        "categoria": "arma",
        "dano": "1d6",
        "tipo_dano": "perforante",
        "propiedades": [],
        "valor_oro": 10,
    }
    datos.update(overrides)
    return ObjetoInventario(**datos)


def _entrada(objeto_id: str = "espada_corta", **overrides: Any) -> EntradaObjeto:
    datos: dict[str, Any] = {
        "id": objeto_id,
        "nombre": objeto_id.replace("_", " ").title(),
        "categoria": "arma",
        "descripcion": "Objeto de catálogo.",
        "dano": "1d6",
        "tipo_dano": "perforante",
        "propiedades": [],
        "valor_oro": 10,
    }
    datos.update(overrides)
    return EntradaObjeto(**datos)


class TestCapacidad:
    def test_inventario_vacio(self):
        ficha = _ficha()
        assert CAPACIDAD_MAX_OBJETOS == 20
        assert capacidad_disponible(ficha) == 20
        assert puede_anadir(ficha, 20) is True
        assert puede_anadir(ficha, 21) is False

    def test_cuenta_la_suma_de_cantidades(self):
        ficha = _ficha(inventario=[_item("a", cantidad=3), _item("b", cantidad=5)])
        assert capacidad_disponible(ficha) == 12

    def test_cantidad_negativa_no_es_anadible(self):
        assert puede_anadir(_ficha(), -1) is False

    def test_capacidad_nunca_negativa(self):
        ficha = _ficha(inventario=[_item("a", cantidad=CAPACIDAD_MAX_OBJETOS + 5)])
        assert capacidad_disponible(ficha) == 0


class TestFuenteAtaque:
    def test_arma_equipada_sutil_usa_destreza_y_competencia(self):
        ficha = _ficha(
            atributos=_atributos(destreza=16),
            inventario=[_item("daga", propiedades=["sutil", "ligera"], dano="1d4", equipado=True)],
        )
        fuente = resolver_fuente_ataque(ficha)
        assert isinstance(fuente, FuenteAtaque)
        assert fuente.objeto_id == "daga"
        assert fuente.atributo_usado == "destreza"
        assert fuente.modificador_ataque == 5  # +3 DES +2 competencia fighter
        assert fuente.dano == "1d4+3"
        assert fuente.tipo_dano == "perforante"
        assert fuente.competente is True

    def test_arma_a_distancia_usa_destreza(self):
        ficha = _ficha(
            atributos=_atributos(destreza=14, fuerza=18),
            inventario=[
                _item("arco_corto", propiedades=["a_distancia"], dano="1d6", equipado=True)
            ],
        )
        fuente = resolver_fuente_ataque(ficha)
        assert fuente.atributo_usado == "destreza"
        assert fuente.dano == "1d6+2"

    def test_arma_marcial_usa_fuerza(self):
        ficha = _ficha(
            atributos=_atributos(fuerza=16, destreza=18),
            inventario=[
                _item(
                    "espadon",
                    propiedades=["a_dos_manos"],
                    dano="2d6",
                    tipo_dano="cortante",
                    equipado=True,
                )
            ],
        )
        fuente = resolver_fuente_ataque(ficha)
        assert fuente.atributo_usado == "fuerza"
        assert fuente.dano == "2d6+3"

    def test_arma_id_prevalece_sobre_la_equipada(self):
        ficha = _ficha(
            atributos=_atributos(fuerza=16, destreza=14),
            inventario=[
                _item("espadon", propiedades=["a_dos_manos"], dano="2d6", equipado=True),
                _item("daga", propiedades=["sutil"], dano="1d4"),
            ],
        )
        fuente = resolver_fuente_ataque(ficha, arma_id="daga")
        assert fuente.objeto_id == "daga"
        assert fuente.atributo_usado == "destreza"

    def test_arma_id_por_catalogo_id(self):
        ficha = _ficha(
            inventario=[
                _item("daga", catalogo_id="srd:objeto:daga", propiedades=["sutil"], equipado=True)
            ]
        )
        fuente = resolver_fuente_ataque(ficha, arma_id="srd:objeto:daga")
        assert fuente.objeto_id == "daga"

    def test_competencia_fighter_vs_wizard(self):
        espadon = _item("espadon", propiedades=["a_dos_manos"], dano="2d6", equipado=True)
        fighter = resolver_fuente_ataque(
            _ficha(clase_id="fighter", atributos=_atributos(fuerza=16), inventario=[espadon])
        )
        wizard = resolver_fuente_ataque(
            _ficha(clase_id="wizard", atributos=_atributos(fuerza=16), inventario=[espadon])
        )
        assert fighter.competente is True
        assert fighter.modificador_ataque == 5
        assert wizard.competente is False
        assert wizard.modificador_ataque == 3

    def test_rogue_competente_con_espada_corta_pero_no_con_espadon(self):
        corta = resolver_fuente_ataque(
            _ficha(clase_id="rogue", inventario=[_item("espada_corta", equipado=True)])
        )
        espadon = resolver_fuente_ataque(
            _ficha(clase_id="rogue", inventario=[_item("espadon", dano="2d6", equipado=True)])
        )
        assert corta.competente is True
        assert espadon.competente is False

    def test_clase_desconocida_no_lanza_y_no_es_competente(self):
        fuente = resolver_fuente_ataque(
            _ficha(clase_id="paladin", inventario=[_item("espada_corta", equipado=True)])
        )
        assert fuente.competente is False

    def test_fallback_a_ficha_clase_normalizada(self):
        fuente = resolver_fuente_ataque(
            _ficha(
                clase_id=None,
                clase="WIZARD",
                inventario=[_item("espadon", dano="2d6", equipado=True)],
            )
        )
        assert fuente.competente is False

    def test_expresion_de_dano_con_modificador_positivo_cero_y_negativo(self):
        arma = _item("maza", dano="1d8", tipo_dano="contundente", equipado=True)
        con_mas = resolver_fuente_ataque(_ficha(atributos=_atributos(fuerza=16), inventario=[arma]))
        con_cero = resolver_fuente_ataque(
            _ficha(atributos=_atributos(fuerza=10), inventario=[arma])
        )
        con_menos = resolver_fuente_ataque(
            _ficha(atributos=_atributos(fuerza=8), inventario=[arma])
        )
        assert con_mas.dano == "1d8+3"
        assert con_cero.dano == "1d8"
        assert con_menos.dano == "1d8-1"

    def test_fallback_al_catalogo_si_falta_dano_o_tipo(self):
        ficha = _ficha(
            atributos=_atributos(destreza=16),
            inventario=[
                _item("espada_corta", dano=None, tipo_dano=None, propiedades=[], equipado=True)
            ],
        )
        catalogo = {
            "espada_corta": _entrada(
                "espada_corta", propiedades=["sutil"], dano="1d6", tipo_dano="perforante"
            )
        }
        fuente = resolver_fuente_ataque(ficha, catalogo_objetos=catalogo)
        assert fuente.dano == "1d6+3"
        assert fuente.tipo_dano == "perforante"
        assert fuente.atributo_usado == "destreza"

    def test_sin_datos_de_dano_lanza_error_sin_inventar(self):
        ficha = _ficha(inventario=[_item("espada_corta", dano=None, tipo_dano=None, equipado=True)])
        with pytest.raises(ErrorReglasEquipo) as excinfo:
            resolver_fuente_ataque(ficha)
        assert excinfo.value.codigo == "SIN_DANO"

    def test_sin_tipo_de_dano_lanza_error(self):
        ficha = _ficha(inventario=[_item("espada_corta", tipo_dano=None, equipado=True)])
        with pytest.raises(ErrorReglasEquipo) as excinfo:
            resolver_fuente_ataque(ficha)
        assert excinfo.value.codigo == "SIN_TIPO_DANO"

    def test_sin_arma_equipada_lanza_error(self):
        ficha = _ficha(
            inventario=[
                _item(
                    "armadura_de_cuero",
                    categoria="armadura",
                    dano=None,
                    tipo_dano=None,
                    equipado=True,
                )
            ]
        )
        with pytest.raises(ErrorReglasEquipo) as excinfo:
            resolver_fuente_ataque(ficha)
        assert excinfo.value.codigo == "SIN_ARMA_EQUIPADA"

    def test_arma_id_inexistente_lanza_error(self):
        with pytest.raises(ErrorReglasEquipo) as excinfo:
            resolver_fuente_ataque(
                _ficha(inventario=[_item("daga", equipado=True)]), arma_id="espadon"
            )
        assert excinfo.value.codigo == "ARMA_NO_ENCONTRADA"

    def test_fuente_es_inmutable(self):
        fuente = resolver_fuente_ataque(_ficha(inventario=[_item("daga", equipado=True)]))
        with pytest.raises(FrozenInstanceError):
            fuente.dano = "1d4+9"


class TestCaEfectiva:
    def test_sin_armadura_10_mas_destreza(self):
        assert calcular_ca_efectiva(_ficha(atributos=_atributos(destreza=14))) == 12

    def test_con_armadura_ligera(self):
        ficha = _ficha(
            atributos=_atributos(destreza=16),
            inventario=[
                _item(
                    "armadura_de_cuero",
                    categoria="armadura",
                    ca_base=11,
                    dano=None,
                    tipo_dano=None,
                    equipado=True,
                )
            ],
        )
        assert calcular_ca_efectiva(ficha) == 14

    def test_tope_de_destreza_en_armadura_media(self):
        ficha = _ficha(
            atributos=_atributos(destreza=18),
            inventario=[
                _item(
                    "camisa_de_malla",
                    categoria="armadura",
                    ca_base=13,
                    tope_destreza=2,
                    dano=None,
                    tipo_dano=None,
                    equipado=True,
                )
            ],
        )
        assert calcular_ca_efectiva(ficha) == 15

    def test_armadura_pesada_con_tope_cero(self):
        ficha = _ficha(
            atributos=_atributos(destreza=18),
            inventario=[
                _item(
                    "cota_de_malla",
                    categoria="armadura",
                    ca_base=16,
                    tope_destreza=0,
                    dano=None,
                    tipo_dano=None,
                    equipado=True,
                )
            ],
        )
        assert calcular_ca_efectiva(ficha) == 16

    def test_escudo_suma_bono_ca(self):
        ficha = _ficha(
            atributos=_atributos(destreza=14),
            inventario=[
                _item(
                    "escudo",
                    categoria="escudo",
                    bono_ca=2,
                    dano=None,
                    tipo_dano=None,
                    equipado=True,
                )
            ],
        )
        assert calcular_ca_efectiva(ficha) == 14

    def test_escudo_no_equipado_se_ignora(self):
        ficha = _ficha(
            atributos=_atributos(destreza=14),
            inventario=[
                _item(
                    "escudo",
                    categoria="escudo",
                    bono_ca=2,
                    dano=None,
                    tipo_dano=None,
                    equipado=False,
                )
            ],
        )
        assert calcular_ca_efectiva(ficha) == 12

    def test_estilo_defensa_solo_suma_con_armadura(self):
        armadura = _item(
            "armadura_de_cuero",
            categoria="armadura",
            ca_base=11,
            dano=None,
            tipo_dano=None,
            equipado=True,
        )
        con_armadura = _ficha(
            atributos=_atributos(destreza=14), rasgos=["estilo_defensa"], inventario=[armadura]
        )
        sin_armadura = _ficha(atributos=_atributos(destreza=14), rasgos=["estilo_defensa"])
        assert calcular_ca_efectiva(con_armadura) == 14
        assert calcular_ca_efectiva(sin_armadura) == 12

    def test_armadura_no_equipada_se_ignora(self):
        ficha = _ficha(
            atributos=_atributos(destreza=16),
            inventario=[
                _item(
                    "armadura_de_cuero",
                    categoria="armadura",
                    ca_base=11,
                    dano=None,
                    tipo_dano=None,
                    equipado=False,
                )
            ],
        )
        assert calcular_ca_efectiva(ficha) == 13


class TestCompra:
    def test_compra_con_oro_justo(self):
        ficha = _ficha(oro=15)
        nueva, gasto = calcular_compra(ficha, _entrada("daga", valor_oro=15))
        assert gasto == 15
        assert nueva.oro == 0
        assert [item.id for item in nueva.inventario] == ["daga"]
        assert nueva.inventario[0].cantidad == 1
        assert ficha.oro == 15  # sin mutación

    def test_compra_incrementa_cantidad_existente(self):
        ficha = _ficha(oro=20, inventario=[_item("daga", valor_oro=5)])
        nueva, gasto = calcular_compra(ficha, _entrada("daga", valor_oro=5))
        assert gasto == 5
        assert nueva.oro == 15
        assert len(nueva.inventario) == 1
        assert nueva.inventario[0].cantidad == 2

    def test_oro_insuficiente(self):
        with pytest.raises(ErrorReglasEquipo) as excinfo:
            calcular_compra(_ficha(oro=14), _entrada("daga", valor_oro=15))
        assert excinfo.value.codigo == "ORO_INSUFICIENTE"

    def test_capacidad_excedida(self):
        ficha = _ficha(oro=100, inventario=[_item("flecha", cantidad=19, valor_oro=1)])
        with pytest.raises(ErrorReglasEquipo) as excinfo:
            calcular_compra(ficha, _entrada("flecha", valor_oro=1), cantidad=2)
        assert excinfo.value.codigo == "CAPACIDAD_EXCEDIDA"

    def test_cantidad_invalida(self):
        with pytest.raises(ErrorReglasEquipo) as excinfo:
            calcular_compra(_ficha(oro=100), _entrada("daga"), cantidad=0)
        assert excinfo.value.codigo == "CANTIDAD_INVALIDA"

    def test_no_muta_la_ficha(self):
        ficha = _ficha(oro=20)
        antes = ficha.model_dump()
        calcular_compra(ficha, _entrada("daga", valor_oro=5))
        assert ficha.model_dump() == antes


class TestVenta:
    def test_venta_con_ratio_por_defecto(self):
        ficha = _ficha(inventario=[_item("daga", valor_oro=10, cantidad=2)])
        nueva, ingreso = calcular_venta(ficha, "daga", cantidad=2)
        assert ingreso == 10
        assert nueva.oro == 10
        assert nueva.inventario == []
        assert ficha.inventario[0].cantidad == 2  # sin mutación

    def test_venta_parcial_reduce_cantidad(self):
        ficha = _ficha(inventario=[_item("flecha", valor_oro=1, cantidad=3)])
        nueva, ingreso = calcular_venta(ficha, "flecha", cantidad=2)
        assert ingreso == 1
        assert nueva.inventario[0].cantidad == 1

    def test_venta_con_ratio_personalizado(self):
        ficha = _ficha(inventario=[_item("daga", valor_oro=10, cantidad=2)])
        _, ingreso = calcular_venta(ficha, "daga", cantidad=2, ratio=0.25)
        assert ingreso == 5

    def test_stock_insuficiente(self):
        with pytest.raises(ErrorReglasEquipo) as excinfo:
            calcular_venta(_ficha(inventario=[_item("daga")]), "daga", cantidad=2)
        assert excinfo.value.codigo == "STOCK_INSUFICIENTE"

    def test_objeto_no_encontrado(self):
        with pytest.raises(ErrorReglasEquipo) as excinfo:
            calcular_venta(_ficha(), "daga")
        assert excinfo.value.codigo == "OBJETO_NO_ENCONTRADO"

    @pytest.mark.parametrize("ratio", [0.0, -0.5, 1.5])
    def test_ratio_invalido(self, ratio: float):
        with pytest.raises(ErrorReglasEquipo) as excinfo:
            calcular_venta(_ficha(inventario=[_item("daga")]), "daga", ratio=ratio)
        assert excinfo.value.codigo == "RATIO_INVALIDO"

    def test_no_muta_la_ficha(self):
        ficha = _ficha(inventario=[_item("daga", cantidad=2)])
        antes = ficha.model_dump()
        calcular_venta(ficha, "daga")
        assert ficha.model_dump() == antes
