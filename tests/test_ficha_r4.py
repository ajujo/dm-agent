"""Tests de compatibilidad aditiva R4 para `Ficha` y `ObjetoInventario` (DM-03)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.ficha import Atributos, Ficha, ObjetoInventario


def _atributos() -> Atributos:
    return Atributos(
        fuerza=16,
        destreza=14,
        constitucion=14,
        inteligencia=10,
        sabiduria=12,
        carisma=8,
    )


def _ficha_base(**over: object) -> Ficha:
    base: dict[str, object] = {
        "id": "pj_r4",
        "nombre": "Kaelen",
        "clase": "Guerrero",
        "nivel": 1,
        "raza": "Humano",
        "atributos": _atributos(),
        "hp_max": 12,
        "hp_actual": 12,
        "ca": 16,
        "bonificador_competencia": 2,
    }
    base.update(over)
    return Ficha.model_validate(base)


def test_objeto_inventario_defaults_legacy_intactos() -> None:
    obj = ObjetoInventario(id="obj_daga", nombre="Daga", cantidad=1)

    assert obj.categoria is None
    assert obj.dano is None
    assert obj.tipo_dano is None
    assert obj.propiedades == []
    assert obj.ca_base is None
    assert obj.tope_destreza is None
    assert obj.bono_ca == 0
    assert obj.valor_oro == 0
    assert obj.catalogo_id is None


@pytest.mark.parametrize(
    "categoria",
    ["arma", "armadura", "escudo", "consumible", "tesoro", "utilidad"],
)
def test_objeto_inventario_acepta_categorias_r4(categoria: str) -> None:
    obj = ObjetoInventario.model_validate(
        {
            "id": f"obj_{categoria}",
            "nombre": f"Objeto {categoria}",
            "cantidad": 1,
            "categoria": categoria,
            "dano": "1d8" if categoria == "arma" else None,
            "tipo_dano": "cortante" if categoria == "arma" else None,
            "propiedades": ["versatil"] if categoria == "arma" else [],
            "ca_base": 14 if categoria == "armadura" else None,
            "tope_destreza": 2 if categoria == "armadura" else None,
            "bono_ca": 2 if categoria == "escudo" else 0,
            "valor_oro": 15,
            "catalogo_id": "srd:objeto:espada_larga",
        }
    )

    assert obj.categoria == categoria
    assert obj.valor_oro == 15
    assert obj.catalogo_id == "srd:objeto:espada_larga"


def test_objeto_inventario_rechaza_valores_invalidos() -> None:
    with pytest.raises(ValidationError):
        ObjetoInventario.model_validate(
            {"id": "x", "nombre": "X", "cantidad": 1, "categoria": "invalida"}
        )
    for campo in ("valor_oro", "ca_base", "tope_destreza"):
        with pytest.raises(ValidationError):
            ObjetoInventario.model_validate({"id": "x", "nombre": "X", "cantidad": 1, campo: -1})


def test_ficha_defaults_r4_y_version_schema_uno() -> None:
    ficha = _ficha_base()

    assert ficha.version_schema == 1
    assert ficha.oro == 0
    assert ficha.competencias_habilidades == []
    assert ficha.competencias_salvaciones == []
    assert ficha.conjuros_conocidos == []
    assert ficha.huecos_conjuro_max == 0
    assert ficha.huecos_conjuro_actual == 0
    assert ficha.rasgos == []
    assert ficha.subida_nivel_pendiente is False


def test_ficha_r4_roundtrip_json_completo() -> None:
    objeto = ObjetoInventario(
        id="obj_espada",
        nombre="Espada corta",
        cantidad=1,
        equipado=True,
        categoria="arma",
        dano="1d6",
        tipo_dano="perforante",
        propiedades=["sutil", "ligera"],
        valor_oro=10,
        catalogo_id="srd:objeto:espada_corta",
    )
    ficha = _ficha_base(
        oro=45,
        competencias_habilidades=["atletismo", "percepcion"],
        competencias_salvaciones=["fuerza", "constitucion"],
        conjuros_conocidos=["srd:conjuro:escudo"],
        huecos_conjuro_max=3,
        huecos_conjuro_actual=2,
        rasgos=["srd:rasgo:tomar_aliento"],
        subida_nivel_pendiente=True,
        inventario=[objeto],
    )

    recargada = Ficha.model_validate_json(ficha.model_dump_json())
    assert recargada == ficha
    assert recargada.version_schema == 1
    assert recargada.oro == 45
    assert recargada.huecos_conjuro_actual == 2
    assert recargada.subida_nivel_pendiente is True


def test_ficha_r4_rechaza_negativos_y_huecos_sobre_maximo() -> None:
    for campo in ("oro", "huecos_conjuro_max", "huecos_conjuro_actual"):
        with pytest.raises(ValidationError):
            _ficha_base(**{campo: -1})

    with pytest.raises(ValidationError):
        _ficha_base(huecos_conjuro_max=2, huecos_conjuro_actual=3)


def test_ficha_r4_mantiene_rechazo_campos_prohibidos_y_extra() -> None:
    for campo_prohibido in ("competencias", "conjuros", "extra_desconocido"):
        with pytest.raises(ValidationError):
            _ficha_base(**{campo_prohibido: []})
