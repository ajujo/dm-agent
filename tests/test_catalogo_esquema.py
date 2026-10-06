"""R3 W1 — esquema `Catalogo` (forma del catálogo SRD-lite).

W1 fija la **forma**: fuente a nivel de catálogo (F-6: única en `Catalogo.fuente`;
las entradas no la duplican), gate de `version_schema` y unicidad de IDs de entrada.
No materializa el catálogo H2 (eso es W2) y no introduce mecánica de R4.

Los fixtures son **sintéticos** (`clase_x`, `especie_y`…): no son el conjunto H2 y no
viajan en el producto. El conjunto integrado 4+4+4 lo materializa W2.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.catalogo import (
    VERSION_ESQUEMA_CATALOGO,
    Catalogo,
    EntradaClase,
    EntradaEspecie,
    EntradaTrasfondo,
    FuenteCatalogo,
    ItemEquipoInicial,
    PaqueteCreacion,
)

# -- helpers de fixture sintético --------------------------------------------- #


def _fuente(**kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "sistema": "srd_test",
        "version": "5.2.1",
        "licencia": "CC-BY-4.0",
        "atribucion": "Fuente sintética de test",
        "idioma": "es",
    }
    base.update(kw)
    return base


def _atributos() -> dict[str, int]:
    return {
        "fuerza": 10,
        "destreza": 10,
        "constitucion": 10,
        "inteligencia": 10,
        "sabiduria": 10,
        "carisma": 10,
    }


def _item(objeto_id: str = "objeto_a", **kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "objeto_id": objeto_id,
        "nombre": "Objeto A",
        "cantidad": 1,
        "equipado": False,
    }
    base.update(kw)
    return base


def _paquete(**kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "equipo_inicial": [_item()],
        "ca_base_equipo": 10,
        "tope_destreza": 10,
        "escudo": 0,
        "sugerencia_atributos": _atributos(),
    }
    base.update(kw)
    return base


def _clase(id_: str = "clase_x", **kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": id_,
        "nombre": "Clase X",
        "descripcion": "Una clase de prueba.",
        "dado_golpe": 8,
        "es_lanzador": False,
        "paquete_creacion": _paquete(),
    }
    base.update(kw)
    return base


def _especie(id_: str = "especie_y", **kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": id_,
        "nombre": "Especie Y",
        "descripcion": "Una especie de prueba.",
    }
    base.update(kw)
    return base


def _trasfondo(id_: str = "trasfondo_z", **kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": id_,
        "nombre": "Trasfondo Z",
        "descripcion": "Un trasfondo de prueba.",
    }
    base.update(kw)
    return base


def _catalogo(**kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "version_schema": VERSION_ESQUEMA_CATALOGO,
        "fuente": _fuente(),
        "clases": [_clase()],
        "especies": [_especie()],
        "trasfondos": [_trasfondo()],
    }
    base.update(kw)
    return base


# -- forma válida ------------------------------------------------------------- #


def test_catalogo_valido() -> None:
    catalogo = Catalogo.model_validate(_catalogo())
    assert catalogo.version_schema == VERSION_ESQUEMA_CATALOGO
    assert catalogo.fuente.sistema == "srd_test"
    assert [e.id for e in catalogo.clases] == ["clase_x"]
    assert [e.id for e in catalogo.especies] == ["especie_y"]
    assert [e.id for e in catalogo.trasfondos] == ["trasfondo_z"]


# -- metadata de fuente: obligatoria y única ---------------------------------- #


def test_fuente_obligatoria() -> None:
    datos = _catalogo()
    del datos["fuente"]
    with pytest.raises(ValidationError):
        Catalogo.model_validate(datos)


def test_catalogo_rechaza_campo_extra() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(_catalogo(extra=1))


def test_fuente_rechaza_campo_extra() -> None:
    with pytest.raises(ValidationError):
        FuenteCatalogo.model_validate(_fuente(extra=1))


def test_entrada_clase_rechaza_fuente_por_entrada() -> None:
    """F-6: la fuente no se duplica por entrada; `extra="forbid"` la rechaza."""
    with pytest.raises(ValidationError):
        EntradaClase.model_validate(_clase(fuente=_fuente()))


def test_entrada_especie_rechaza_campo_extra() -> None:
    with pytest.raises(ValidationError):
        EntradaEspecie.model_validate(_especie(extra=1))


def test_entrada_trasfondo_rechaza_campo_extra() -> None:
    with pytest.raises(ValidationError):
        EntradaTrasfondo.model_validate(_trasfondo(extra=1))


# -- gate de versión ---------------------------------------------------------- #


def test_version_schema_uno_aceptado() -> None:
    assert Catalogo.model_validate(_catalogo()).version_schema == 1


def test_version_schema_cero_rechazado() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(_catalogo(version_schema=0))


def test_version_schema_dos_rechazado() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(_catalogo(version_schema=2))


# -- IDs estables (slug) y unicidad ------------------------------------------- #


def test_id_con_mayusculas_rechazado() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(_catalogo(clases=[_clase(id_="ClaseX")]))


def test_id_con_digito_inicial_rechazado() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(_catalogo(clases=[_clase(id_="1x")]))


def test_id_duplicado_en_clases_rechazado() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(_catalogo(clases=[_clase(id_="dup"), _clase(id_="dup")]))


def test_id_duplicado_en_especies_rechazado() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(_catalogo(especies=[_especie(id_="dup"), _especie(id_="dup")]))


def test_id_duplicado_en_trasfondos_rechazado() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(
            _catalogo(trasfondos=[_trasfondo(id_="dup"), _trasfondo(id_="dup")])
        )


# -- paquete de creación: forma y tipos --------------------------------------- #


def test_paquete_rechaza_campo_extra() -> None:
    with pytest.raises(ValidationError):
        PaqueteCreacion.model_validate(_paquete(extra=1))


def test_item_rechaza_campo_extra() -> None:
    with pytest.raises(ValidationError):
        ItemEquipoInicial.model_validate(_item(extra=1))


def test_cantidad_cero_rechazada() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(
            _catalogo(
                clases=[_clase(paquete_creacion=_paquete(equipo_inicial=[_item(cantidad=0)]))]
            )
        )


def test_dado_golpe_cero_rechazado() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(_catalogo(clases=[_clase(dado_golpe=0)]))


def test_sugerencia_atributos_obligatoria() -> None:
    with pytest.raises(ValidationError):
        PaqueteCreacion.model_validate(_paquete(sugerencia_atributos=None))


def test_descripcion_vacia_rechazada() -> None:
    with pytest.raises(ValidationError):
        Catalogo.model_validate(_catalogo(especies=[_especie(descripcion="   ")]))
