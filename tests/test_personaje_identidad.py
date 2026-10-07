"""R3 W3 — identidad canónica de personaje: IDs ↔ display y compatibilidad legacy.

`clase_id`/`especie_id`/`trasfondo_id` son la autoridad (R3-A1) y `clase`/`raza`/
`trasfondo` se derivan del catálogo cuando el ID existe. Una ficha legacy **sin** IDs
sigue siendo válida y su display libre se conserva sin inferencia (sin fuzzy match, sin
migración automática). La proyección Markdown y la creación son W4+.
"""

from __future__ import annotations

from typing import Any

import pytest

from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado
from dm_agent.herramientas.ficha import crear_tools_ficha
from dm_agent.herramientas.registro import RegistroHerramientas
from dm_agent.personaje.catalogo import cargar_catalogo
from dm_agent.personaje.identidad import (
    nombre_canonico,
    validar_identidad_canonica,
)

CAMP = "campana_demo"


# -- helpers de ficha y registro ----------------------------------------------- #


def _ficha_kwargs(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "pj_ident",
        "nombre": "Ident",
        "clase": "Guerrero",
        "nivel": 1,
        "raza": "Humano",
        "trasfondo": "Soldado",
        "atributos": {
            "fuerza": 15,
            "destreza": 14,
            "constitucion": 13,
            "inteligencia": 8,
            "sabiduria": 10,
            "carisma": 12,
        },
        "hp_max": 10,
        "hp_actual": 10,
        "ca": 16,
        "bonificador_competencia": 2,
    }
    base.update(overrides)
    return base


def _ficha(**overrides: Any) -> Ficha:
    return Ficha(**_ficha_kwargs(**overrides))


def _ficha_dict(pid: str = "pj_ident", **overrides: Any) -> dict[str, Any]:
    return _ficha_kwargs(id=pid, **overrides)


@pytest.fixture
def registro(tmp_path):
    gestor = GestorEstado(tmp_path)
    reg = RegistroHerramientas()
    reg.campaña_autoridad = CAMP
    registro_eventos = RegistroEventosEstado(tmp_path)
    for tool in crear_tools_ficha(gestor, registro_eventos):
        reg.registrar(tool)
    return reg


# -- validador unitario (catálogo real W2) ------------------------------------- #


def test_identidad_legacy_sin_ids_valida() -> None:
    assert validar_identidad_canonica(_ficha(), cargar_catalogo()) == []


def test_identidad_canonica_valida() -> None:
    ficha = _ficha(
        clase_id="fighter",
        clase="Guerrero",
        especie_id="human",
        raza="Humano",
        trasfondo_id="soldier",
        trasfondo="Soldado",
    )
    assert validar_identidad_canonica(ficha, cargar_catalogo()) == []


def test_identidad_mismatch_clase() -> None:
    ficha = _ficha(clase_id="wizard", clase="Guerrero")
    assert validar_identidad_canonica(ficha, cargar_catalogo())


def test_identidad_mismatch_raza() -> None:
    ficha = _ficha(especie_id="elf", raza="Humano")
    assert validar_identidad_canonica(ficha, cargar_catalogo())


def test_identidad_mismatch_trasfondo() -> None:
    ficha = _ficha(trasfondo_id="sage", trasfondo="Soldado")
    assert validar_identidad_canonica(ficha, cargar_catalogo())


def test_identidad_id_desconocido() -> None:
    ficha = _ficha(clase_id="paladin", clase="Paladín")
    assert validar_identidad_canonica(ficha, cargar_catalogo())


def test_identidad_parcial_solo_clase_valida() -> None:
    ficha = _ficha(clase_id="fighter", clase="Guerrero")
    assert validar_identidad_canonica(ficha, cargar_catalogo()) == []


def test_nombre_canonico_desde_catalogo() -> None:
    catalogo = cargar_catalogo()
    assert nombre_canonico(catalogo, "clase_id", "wizard") == "Mago"
    assert nombre_canonico(catalogo, "especie_id", "halfling") == "Mediano"
    assert nombre_canonico(catalogo, "trasfondo_id", "sage") == "Erudito"
    assert nombre_canonico(catalogo, "clase_id", "nope") is None


# -- integración con ficha.guardar --------------------------------------------- #


def test_guardar_ficha_canonica_persiste(registro) -> None:
    res = registro.dispatch(
        "ficha.guardar",
        ctx=None,
        campaña_id=CAMP,
        ficha=_ficha_dict(
            clase_id="fighter",
            clase="Guerrero",
            especie_id="human",
            raza="Humano",
            trasfondo_id="soldier",
            trasfondo="Soldado",
        ),
    )
    assert res.ok
    leida = registro.dispatch("ficha.leer", ctx=None, campaña_id=CAMP, personaje_id="pj_ident")
    assert leida.datos["ficha"]["clase_id"] == "fighter"
    assert leida.datos["ficha"]["clase"] == "Guerrero"


def test_guardar_mismatch_falla_sin_persistir(registro, tmp_path) -> None:
    res = registro.dispatch(
        "ficha.guardar",
        ctx=None,
        campaña_id=CAMP,
        ficha=_ficha_dict(pid="pj_bad", clase_id="wizard", clase="Guerrero"),
    )
    assert res.ok is False
    assert res.errores
    assert not (tmp_path / "campañas" / CAMP / "fichas" / "pj_bad.json").exists()


def test_guardar_id_desconocido_falla(registro) -> None:
    res = registro.dispatch(
        "ficha.guardar",
        ctx=None,
        campaña_id=CAMP,
        ficha=_ficha_dict(pid="pj_unknown", clase_id="paladin", clase="Paladín"),
    )
    assert res.ok is False
    assert res.errores


def test_guardar_legacy_tyr_sin_ids_ok_y_sin_inferencia(registro) -> None:
    res = registro.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict())
    assert res.ok
    leida = registro.dispatch("ficha.leer", ctx=None, campaña_id=CAMP, personaje_id="pj_ident")
    datos = leida.datos["ficha"]
    assert datos["clase_id"] is None
    assert datos["especie_id"] is None
    assert datos["trasfondo_id"] is None
    assert datos["clase"] == "Guerrero"
    assert datos["raza"] == "Humano"


# -- integración con ficha.actualizar ------------------------------------------ #


def test_actualizar_solo_clase_id_deriva_display(registro) -> None:
    registro.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict())
    res = registro.dispatch(
        "ficha.actualizar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_ident",
        cambios={"clase_id": "wizard"},
    )
    assert res.ok
    assert res.datos["ficha"]["clase_id"] == "wizard"
    assert res.datos["ficha"]["clase"] == "Mago"
    leida = registro.dispatch("ficha.leer", ctx=None, campaña_id=CAMP, personaje_id="pj_ident")
    assert leida.datos["ficha"]["clase"] == "Mago"


def test_actualizar_mismatch_explicito_falla_y_no_persiste(registro) -> None:
    registro.dispatch(
        "ficha.guardar",
        ctx=None,
        campaña_id=CAMP,
        ficha=_ficha_dict(clase_id="fighter", clase="Guerrero"),
    )
    res = registro.dispatch(
        "ficha.actualizar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_ident",
        cambios={"clase_id": "wizard", "clase": "Guerrero"},
    )
    assert res.ok is False
    assert res.errores
    leida = registro.dispatch("ficha.leer", ctx=None, campaña_id=CAMP, personaje_id="pj_ident")
    assert leida.datos["ficha"]["clase_id"] == "fighter"
    assert leida.datos["ficha"]["clase"] == "Guerrero"


def test_actualizar_display_divergente_falla_y_no_persiste(registro) -> None:
    registro.dispatch(
        "ficha.guardar",
        ctx=None,
        campaña_id=CAMP,
        ficha=_ficha_dict(clase_id="fighter", clase="Guerrero"),
    )
    res = registro.dispatch(
        "ficha.actualizar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_ident",
        cambios={"clase": "Mago"},
    )
    assert res.ok is False
    leida = registro.dispatch("ficha.leer", ctx=None, campaña_id=CAMP, personaje_id="pj_ident")
    assert leida.datos["ficha"]["clase"] == "Guerrero"


def test_actualizar_id_desconocido_falla(registro) -> None:
    registro.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict())
    res = registro.dispatch(
        "ficha.actualizar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_ident",
        cambios={"clase_id": "paladin"},
    )
    assert res.ok is False
