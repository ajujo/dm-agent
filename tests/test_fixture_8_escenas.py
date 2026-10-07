"""R2 W3 — fixture estricta de las 8 escenas + capacidades separadas.

La fixture A (`tests/fixtures/guion_8_escenas.json`) formaliza las 8 escenas hardcodeadas
sin hechos nuevos y debe cargar/validar/renderizar por W0/W1/W2 **sin bypass**. Es un
artefacto de regresión: el runtime legacy (`ESCENAS`) sigue siendo la autoridad hasta W5.
Las fixtures B (`guion_capacidades/*.json`) ejercitan capacidades R2 (ventanas, ocultos,
DM-only, tesoros, topologías) fuera de A.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

from dm_agent.esquemas.guion import TipoAcceso, Visibilidad
from dm_agent.esquemas.guion_validacion import validar_guion
from dm_agent.herramientas.escena import resolver_destino
from dm_agent.render import render_escena_jugador_md, render_guion_md
from tests._guion_compat_w3 import cargar_fixture, escena_por_id

FIXTURES = Path(__file__).resolve().parent / "fixtures"
ORACLE = json.loads((FIXTURES / "guion_8_escenas_oracle.json").read_text(encoding="utf-8"))
CAPACIDADES = FIXTURES / "guion_capacidades"

CAPS = ("ventanas", "ocultos", "dm_only", "tesoros", "topologias")


def test_fixture_carga_valida_renderiza() -> None:
    guion = cargar_fixture()
    assert validar_guion(guion) == []
    salida = render_guion_md(guion)
    assert salida.startswith("# Guion:")
    assert render_escena_jugador_md(guion.capitulos[0].escenas[0])


def test_fixture_8_escenas_exactas() -> None:
    guion = cargar_fixture()
    escenas = [e for c in guion.capitulos for e in c.escenas]
    assert len(escenas) == 8
    assert [e.id for e in escenas] == list(ORACLE["escenas"])
    for escena in escenas:
        viejo = ORACLE["escenas"][escena.id]
        assert escena.titulo == viejo["nombre"]
        assert escena.descripcion == viejo["descripcion"]
        assert escena.opciones_sugeridas == viejo["opciones"]
        assert escena.riesgos == viejo["riesgos"]
        assert escena.efectos_de_entrada.a_dict() == viejo["efectos_de_entrada"]


def test_fixture_orden_contiguo_y_slugs() -> None:
    guion = cargar_fixture()
    escenas = guion.capitulos[0].escenas
    assert [e.orden for e in escenas] == list(range(8))


def test_no_hechos_nuevos() -> None:
    """A no inventa ventanas, NPCs, tesoros, timeline ni topología."""
    guion = cargar_fixture()
    assert guion.npcs == []
    assert guion.encuentros == []
    assert guion.tesoros == []
    assert guion.timeline == []
    assert guion.finales == []
    for escena in guion.capitulos[0].escenas:
        tipos = {a.tipo for a in escena.accesos}
        assert TipoAcceso.VENTANA not in tipos
        assert not any(a.visibilidad is not Visibilidad.JUGADOR for a in escena.accesos)
        assert not any(o.visibilidad is not Visibilidad.JUGADOR for o in escena.objetos)
    # Solo se formalizan las dos condiciones de acceso legacy y la llave que la primera exige.
    con_objetos = {e.id: [o.id for o in e.objetos] for e in guion.capitulos[0].escenas if e.objetos}
    assert con_objetos == {"camara_sellada": ["obj:llave"]}
    con_accesos = {e.id for e in guion.capitulos[0].escenas if e.accesos}
    assert con_accesos == {"camara_sellada", "biblioteca_derruida"}


def test_no_canoniza_escena_generica() -> None:
    """Un destino desconocido no crea escena genérica: resuelve a `None` (fail closed)."""
    guion = cargar_fixture()
    assert resolver_destino(guion, "habitacion_inexistente") is None
    assert escena_por_id(guion, "habitacion_inexistente") is None


def test_capacidades_separadas() -> None:
    """Las capacidades viven en fixtures B, no contaminan la fixture A."""
    guion_a = cargar_fixture()
    ids_a = {e.id for c in guion_a.capitulos for e in c.escenas}
    for nombre in CAPS:
        guion = cargar_fixture(f"guion_capacidades/{nombre}.json")
        assert validar_guion(guion) == [], nombre
        ids = {e.id for c in guion.capitulos for e in c.escenas}
        assert not (ids & ids_a), nombre

    # ventanas / ocultos / dm_only / tesoros solo en B
    ventanas = cargar_fixture("guion_capacidades/ventanas.json")
    assert ventanas.capitulos[0].escenas[0].accesos[0].tipo is TipoAcceso.VENTANA
    ocultos = cargar_fixture("guion_capacidades/ocultos.json")
    oculto = ocultos.capitulos[0].escenas[0]
    assert oculto.accesos[0].visibilidad is Visibilidad.OCULTO
    assert oculto.objetos[0].visibilidad is Visibilidad.OCULTO
    dm_only = cargar_fixture("guion_capacidades/dm_only.json")
    assert dm_only.npcs[0].secreto
    tesoros = cargar_fixture("guion_capacidades/tesoros.json")
    assert tesoros.tesoros[0].objetos == ["obj:moneda"]
    topologias = cargar_fixture("guion_capacidades/topologias.json")
    assert topologias.capitulos[0].escenas[0].accesos[0].destino_escena_id == "b"


def test_fixture_render_jugador_sin_leaks() -> None:
    """AS-8: el render de jugador de la fixture no expone refs internas ni DM/OCULTO."""
    guion = cargar_fixture()
    for escena in guion.capitulos[0].escenas:
        salida = render_escena_jugador_md(escena)
        assert "obj:" not in salida
        assert "acc:" not in salida
        assert "`" not in salida


def test_fixture_iluminacion_no_fabricada() -> None:
    """`iluminacion=None` = NOT SPECIFIED: la fixture no infiere luz de la prosa."""
    guion = cargar_fixture()
    for escena in guion.capitulos[0].escenas:
        assert escena.iluminacion is None, escena.id


def test_fixture_no_bypass() -> None:
    """La fixture pasa por el esquema y el validador reales (sin constructor bypass)."""
    assert validar_guion(cargar_fixture()) == []
    # Ningún módulo de test W3 usa `model_construct` (no hay construcción que evite el esquema).
    for modulo in (Path(__file__), Path(__file__).with_name("_guion_compat_w3.py")):
        arbol = ast.parse(modulo.read_text(encoding="utf-8"))
        usos = [
            n
            for n in ast.walk(arbol)
            if isinstance(n, ast.Attribute) and n.attr == "model_construct"
        ]
        assert usos == [], modulo.name
