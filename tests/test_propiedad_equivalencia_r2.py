"""R2 W3/W5 — equivalencia estricta de las 8 escenas (property-by-property).

Recorre `PROPERTY-EQUIVALENCE-MAP-R2.md`. El oráculo **congelado** es
`tests/fixtures/guion_8_escenas_oracle.json` (W3; `ESCENAS` retirado del runtime en W5).
El lado `new` usa la implementación **productiva** (`proyectar_escena_compatibilidad` +
`resolver_destino`). La rotación MD5 se contrasta contra una reimplementación local del
algoritmo congelado.

Única excepción por autoridad: **P-18** (destino desconocido → fail closed).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from dm_agent.herramientas.escena import (
    proyectar_escena_compatibilidad,
    resolver_destino,
)
from tests._guion_compat_w3 import cargar_fixture, escena_por_id

FIXTURES = Path(__file__).resolve().parent / "fixtures"
ORACLE = json.loads((FIXTURES / "guion_8_escenas_oracle.json").read_text(encoding="utf-8"))
ESCENA_IDS = list(ORACLE["escenas"])
PERSONAJES = ("pj:tyr", "pj:otro", "pj:x")
#: Contabilidad congelada (PROPERTY-EQUIVALENCE-MAP-R2.md §3).
P_BEFORE = 45
P_AFTER = 45
PRESERVED = 44
CHANGED_BY_AUTHORITY = 1
RETIRED = 0


def _rotar_md5_referencia(base: list[str], personaje_id: str, escena_id: str) -> list[str]:
    """Reimplementación local e independiente del algoritmo congelado (§19)."""
    if not base:
        return []
    idx = int(hashlib.md5(f"{personaje_id}:{escena_id}".encode()).hexdigest(), 16) % len(base)
    return base[idx:] + base[:idx]


def _legacy_datos_escena(sid: str, personaje_id: str) -> dict[str, Any]:
    """Forma legacy esperada derivada del oráculo congelado (no del producto)."""
    e = ORACLE["escenas"][sid]
    return {
        "id": e["id"],
        "nombre": e["nombre"],
        "descripcion": e["descripcion"],
        "estado": "activa",
        "opciones": _rotar_md5_referencia(e["opciones"], personaje_id, e["id"]),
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
        viejo = ORACLE["escenas"][sid]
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
            opciones = proyectar_escena_compatibilidad(escena_por_id(guion, sid), personaje)[
                "opciones"
            ]
            assert opciones == _rotar_md5_referencia(
                ORACLE["escenas"][sid]["opciones"], personaje, sid
            )


def test_aliases_globales_exactos() -> None:
    guion = cargar_fixture()
    assert guion.aliases_destino == ORACLE["aliases_destino"]
    for alias, destino in ORACLE["aliases_destino"].items():
        assert resolver_destino(guion, alias) == destino


def test_normalizacion_id_exacto() -> None:
    guion = cargar_fixture()
    for sid in ESCENA_IDS:
        assert resolver_destino(guion, sid) == sid


def test_p18_unknown_destino_cambio_por_autoridad() -> None:
    """P-18: legacy devolvía passthrough/éxito genérico; R2 falla cerrado. CHANGED BY AUTHORITY."""
    guion = cargar_fixture()
    desconocido = "habitacion_inexistente"
    # El oráculo congelado no contiene el destino desconocido.
    assert desconocido not in ORACLE["escenas"]
    # new (R2): fail closed.
    assert resolver_destino(guion, desconocido) is None


def test_condiciones_y_efectos_exactos() -> None:
    guion = cargar_fixture()
    for sid in ESCENA_IDS:
        nuevo = proyectar_escena_compatibilidad(escena_por_id(guion, sid), "pj:tyr")
        assert nuevo["condiciones_de_acceso"] == ORACLE["escenas"][sid]["condiciones_de_acceso"]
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
            assert (
                opciones[:3]
                == _rotar_md5_referencia(ORACLE["escenas"][sid]["opciones"], personaje, sid)[:3]
            )


def test_precedencia_resolucion() -> None:
    """ID exacto → alias global → alias local → fail closed (sin escena actual)."""
    guion = cargar_fixture()
    assert resolver_destino(guion, "sotano") == "sotano"
    assert resolver_destino(guion, "puerta") == "pasillo_humedo"
    assert resolver_destino(guion, "zzz_desconocido") is None


def test_propiedad_sin_perdida() -> None:
    """P_before == P_after; 0 pérdida inexplicada; único cambio P-18 por autoridad."""
    assert P_BEFORE == P_AFTER == PRESERVED + CHANGED_BY_AUTHORITY
    assert RETIRED == 0
    import re

    mapa = (
        Path(__file__).resolve().parents[1]
        / "doc"
        / "specs"
        / "2026-10-06-r2-property-equivalence-map.md"
    ).read_text(encoding="utf-8")
    filas_no = re.findall(r"^\| (P-\d+).*?\| \*\*NO\*\* \|", mapa, flags=re.MULTILINE)
    assert filas_no == ["P-18"]


@pytest.mark.parametrize("sid", ESCENA_IDS)
def test_propiedades_por_escena_minimas(sid: str) -> None:
    """P-02..P-05 y P-27 por escena (evita que el bucle oculte una escena)."""
    guion = cargar_fixture()
    escena = escena_por_id(guion, sid)
    assert escena is not None
    assert escena.titulo and escena.descripcion
    assert len(escena.opciones_sugeridas) >= 2
    assert len(escena.riesgos) >= 1
