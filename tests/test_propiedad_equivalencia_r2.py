"""R2 W3 — equivalencia estricta de las 8 escenas (property-by-property).

Recorre `PROPERTY-EQUIVALENCE-MAP-R2.md`: para cada propiedad de datos, evalúa `old` (oráculo
vivo `ESCENAS` + `normalizar_destino` + `_seleccionar_opciones_escena`) y `new` (fixture A +
`proyectar_escena_compatibilidad` + `resolver_destino`) y asevera equivalencia.

Única excepción por autoridad: **P-18** (destino desconocido). El resto de propiedades de
runtime/tool (no testeables desde la fixture) son KEEP y no cambian en W3.
"""

from __future__ import annotations

import pytest

from dm_agent.herramientas.escena import (
    ALIAS_DESTINO,
    ESCENAS,
    _seleccionar_opciones_escena,
    normalizar_destino,
)
from tests._guion_compat_w3 import (
    cargar_fixture,
    escena_por_id,
    proyectar_escena_compatibilidad,
    resolver_destino,
)

ESCENA_IDS = list(ESCENAS)
PERSONAJES = ("pj:tyr", "pj:otro", "pj:x")
#: Contabilidad congelada (PROPERTY-EQUIVALENCE-MAP-R2.md §3).
P_BEFORE = 45
P_AFTER = 45
PRESERVED = 44
CHANGED_BY_AUTHORITY = 1
RETIRED = 0


def _legacy_datos_escena(sid: str, personaje_id: str) -> dict:
    """Forma legacy de `datos["escena"]` derivada del oráculo vivo (sin tool)."""
    e = ESCENAS[sid]
    return {
        "id": e["id"],
        "nombre": e["nombre"],
        "descripcion": e["descripcion"],
        "estado": "activa",
        "opciones": _seleccionar_opciones_escena(e, personaje_id),
        "riesgos": e["riesgos"],
        "condiciones_de_acceso": e["condiciones_de_acceso"],
        "efectos_de_entrada": e["efectos_de_entrada"],
    }


def test_equivalencia_8_escenas() -> None:
    guion = cargar_fixture()
    assert len(ESCENA_IDS) == 8
    for sid in ESCENA_IDS:
        escena = escena_por_id(guion, sid)
        assert escena is not None, sid
        viejo = ESCENAS[sid]
        # P-02/P-03: nombre y descripción.
        assert escena.titulo == viejo["nombre"]
        assert escena.descripcion == viejo["descripcion"]
        # P-04/P-05: opciones y riesgos exactos (orden y cardinalidad).
        assert escena.opciones_sugeridas == viejo["opciones"]
        assert escena.riesgos == viejo["riesgos"]
        # P-07/P-27/P-28/P-29: efectos exactos (dict objetivo o vacío).
        assert escena.efectos_de_entrada.a_dict() == viejo["efectos_de_entrada"]
        # P-09: el destino conocido resuelve al mismo id.
        assert resolver_destino(guion, sid) == sid


def test_proyeccion_compatibilidad_equivalente() -> None:
    guion = cargar_fixture()
    for sid in ESCENA_IDS:
        for personaje in PERSONAJES:
            nuevo = proyectar_escena_compatibilidad(escena_por_id(guion, sid), personaje)
            assert nuevo == _legacy_datos_escena(sid, personaje), (sid, personaje)


def test_md5_rotacion_exacta() -> None:
    guion = cargar_fixture()
    for sid in ESCENA_IDS:
        for personaje in PERSONAJES:
            assert proyectar_escena_compatibilidad(escena_por_id(guion, sid), personaje)[
                "opciones"
            ] == _seleccionar_opciones_escena(ESCENAS[sid], personaje)


def test_aliases_globales_exactos() -> None:
    guion = cargar_fixture()
    assert guion.aliases_destino == ALIAS_DESTINO
    for alias, destino in ALIAS_DESTINO.items():
        assert normalizar_destino(alias) == destino
        assert resolver_destino(guion, alias) == destino


def test_normalizacion_id_exacto_y_passthrough() -> None:
    guion = cargar_fixture()
    for sid in ESCENA_IDS:
        assert normalizar_destino(sid) == sid
        assert resolver_destino(guion, sid) == sid


def test_p18_unknown_destino_cambio_por_autoridad() -> None:
    """P-18: legacy devolvía passthrough/éxito genérico; R2 falla cerrado. CHANGED BY AUTHORITY."""
    guion = cargar_fixture()
    desconocido = "habitacion_inexistente"
    # old (legacy): passthrough textual (el tool fabricaría escena genérica).
    assert normalizar_destino(desconocido) == desconocido
    assert escena_por_id(guion, desconocido) is None
    # new (R2): fail closed.
    assert resolver_destino(guion, desconocido) is None


def test_condiciones_y_efectos_exactos() -> None:
    guion = cargar_fixture()
    for sid in ESCENA_IDS:
        nuevo = proyectar_escena_compatibilidad(escena_por_id(guion, sid), "pj:tyr")
        assert nuevo["condiciones_de_acceso"] == ESCENAS[sid]["condiciones_de_acceso"]
        # P-06/P-07: claves presentes.
        assert "condiciones_de_acceso" in nuevo
        assert "efectos_de_entrada" in nuevo


def test_ganchos_son_opciones_cabeza() -> None:
    """P-13: `ganchos = opciones[:3]` tras la rotación exacta."""
    guion = cargar_fixture()
    for sid in ESCENA_IDS:
        for personaje in PERSONAJES:
            opciones = proyectar_escena_compatibilidad(escena_por_id(guion, sid), personaje)[
                "opciones"
            ]
            assert opciones[:3] == _seleccionar_opciones_escena(ESCENAS[sid], personaje)[:3]


def test_precedencia_resolucion() -> None:
    """ID exacto → alias global → alias local → fail closed (sin escena actual)."""
    guion = cargar_fixture()
    # ID exacto gana a cualquier alias (los alias locales no existen en A).
    assert resolver_destino(guion, "sotano") == "sotano"
    # Alias global funciona sin escena actual.
    assert resolver_destino(guion, "puerta") == "pasillo_humedo"
    # Desconocido falla cerrado.
    assert resolver_destino(guion, "zzz_desconocido") is None


def test_propiedad_sin_perdida() -> None:
    """P_before == P_after; 0 pérdida inexplicada; único cambio P-18 por autoridad."""
    assert P_BEFORE == P_AFTER == PRESERVED + CHANGED_BY_AUTHORITY
    assert RETIRED == 0
    # El mapa congelado enumera P-01…P-45; la única fila con `same force = NO` es P-18.
    import re
    from pathlib import Path

    mapa = (
        Path(__file__).resolve().parents[1]
        / ".scratch"
        / "r2-plan"
        / "PROPERTY-EQUIVALENCE-MAP-R2.md"
    ).read_text(encoding="utf-8")
    filas_no = re.findall(r"^\| (P-\d+).*?\| \*\*NO\*\* \|", mapa, flags=re.MULTILINE)
    assert filas_no == ["P-18"]


@pytest.mark.parametrize("sid", ESCENA_IDS)
def test_propiedades_por_escena_minimas(sid: str) -> None:
    """P-02..P-05 y P-27 por escena (evita que el bucle oculte una escena)."""
    guion = cargar_fixture()
    escena = escena_por_id(guion, sid)
    assert escena.titulo and escena.descripcion
    assert len(escena.opciones_sugeridas) >= 2
    assert len(escena.riesgos) >= 1
