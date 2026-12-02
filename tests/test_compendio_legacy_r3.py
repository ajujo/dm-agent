"""W0-D: compatibilidad R3 del adaptador legacy (W0-T25, W0-T26, W0-T27).

Contrato: `REFERENCE-DESIGN §7`, `TEST-MATRIX-R4-W0.md` (T25–T27). La autoridad R3 es
`cargar_catalogo`; el adaptador solo la proyecta. No hay un segundo lector de R3.
"""

from __future__ import annotations

import ast
import hashlib
from pathlib import Path

import pytest

from dm_agent.compendio import (
    ContextoVisibilidad,
    IdentidadCanonica,
    ResolutorCompendio,
    construir_resolutor,
    resolver_bare_r3,
)
from dm_agent.compendio.legacy import cargar_capa_srd_legacy
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.personaje.catalogo import RUTA_CATALOGO_DEFECTO, ErrorCatalogo, cargar_catalogo
from dm_agent.personaje.identidad import validar_identidad_canonica

_ATRIBUTOS = Atributos(
    fuerza=10, destreza=10, constitucion=10, inteligencia=10, sabiduria=10, carisma=10
)


def _ficha(catalogo) -> Ficha:
    clase = next(c for c in catalogo.clases if c.id == "fighter")
    especie = next(e for e in catalogo.especies if e.id == "human")
    trasfondo = next(t for t in catalogo.trasfondos if t.id == "acolyte")
    return Ficha(
        id="pj_legacy",
        nombre="Legacy",
        clase=clase.nombre,
        nivel=1,
        raza=especie.nombre,
        trasfondo=trasfondo.nombre,
        clase_id=clase.id,
        especie_id=especie.id,
        trasfondo_id=trasfondo.id,
        atributos=_ATRIBUTOS,
        hp_max=10,
        hp_actual=10,
        ca=10,
        bonificador_competencia=2,
    )


def _hashes_raiz(raiz: Path) -> dict[str, str]:
    return {p.name: hashlib.md5(p.read_bytes()).hexdigest() for p in sorted(raiz.glob("*.json"))}


# --- W0-T25 / L1 / L2 / L3 / L5 / L7: comportamiento R3 compatible ---


def test_t25_adapter_consume_cargar_catalogo(monkeypatch: pytest.MonkeyPatch) -> None:
    import dm_agent.compendio.legacy as legacy

    original = legacy.cargar_catalogo
    llamadas: list[Path] = []

    def espia(raiz: Path = RUTA_CATALOGO_DEFECTO):
        llamadas.append(raiz)
        return original(raiz)

    monkeypatch.setattr(legacy, "cargar_catalogo", espia)
    manifiesto, entidades = legacy.cargar_capa_srd_legacy()

    assert len(llamadas) == 1
    assert manifiesto.namespace == "srd"
    assert entidades


def test_t25_ids_y_valores_intactos() -> None:
    catalogo = cargar_catalogo()
    manifiesto, entidades = cargar_capa_srd_legacy()

    por_clave = {(e.identidad.kind, e.identidad.local_id): e for e in entidades}
    assert (
        len(por_clave)
        == len(entidades)
        == len(catalogo.clases) + len(catalogo.especies) + len(catalogo.trasfondos)
    )

    # Valores idénticos al lector autoritativo, familia a familia.
    for clase in catalogo.clases:
        assert por_clave[("clase", clase.id)].contenido == clase
    for especie in catalogo.especies:
        assert por_clave[("especie", especie.id)].contenido == especie
    for trasfondo in catalogo.trasfondos:
        assert por_clave[("trasfondo", trasfondo.id)].contenido == trasfondo

    # Manifest sintetizado desde `Catalogo.fuente`.
    assert manifiesto.source == catalogo.fuente.sistema
    assert manifiesto.source_version == catalogo.fuente.version
    assert manifiesto.license == catalogo.fuente.licencia
    assert manifiesto.attribution == catalogo.fuente.atribucion
    assert manifiesto.schema_version == dict.fromkeys(
        ("clase", "especie", "trasfondo"), catalogo.version_schema
    )


def test_t25_identidad_canonica_srd() -> None:
    catalogo = cargar_catalogo()
    _, entidades = cargar_capa_srd_legacy()

    esperadas = (
        {IdentidadCanonica("srd", "clase", clase.id) for clase in catalogo.clases}
        | {IdentidadCanonica("srd", "especie", especie.id) for especie in catalogo.especies}
        | {IdentidadCanonica("srd", "trasfondo", trasfondo.id) for trasfondo in catalogo.trasfondos}
    )
    assert {e.identidad for e in entidades} == esperadas


def test_t25_determinista_por_identidad() -> None:
    _, entidades = cargar_capa_srd_legacy()
    assert list(entidades) == sorted(entidades, key=lambda e: e.identidad)


def test_l7_repetibilidad() -> None:
    m1, e1 = cargar_capa_srd_legacy()
    m2, e2 = cargar_capa_srd_legacy()
    assert m1 == m2
    assert [(e.identidad, e.procedencia) for e in e1] == [(e.identidad, e.procedencia) for e in e2]
    assert [e.contenido for e in e1] == [e.contenido for e in e2]


def test_t26_bare_ids_de_ficha_siguen_validos() -> None:
    catalogo = cargar_catalogo()
    ficha = _ficha(catalogo)

    assert ficha.clase_id == "fighter"
    assert validar_identidad_canonica(ficha, catalogo) == []


# --- W0-T27 / L4 / L8: sin migración ni mutación ---


def test_t27_ficheros_r3_sin_migrar() -> None:
    antes = _hashes_raiz(RUTA_CATALOGO_DEFECTO)
    cargar_capa_srd_legacy()
    despues = _hashes_raiz(RUTA_CATALOGO_DEFECTO)
    assert antes == despues
    assert antes  # hay ficheros R3 reales


def test_l4_no_muta_el_catalogo() -> None:
    catalogo = cargar_catalogo()
    antes = catalogo.model_dump()
    cargar_capa_srd_legacy()
    assert catalogo.model_dump() == antes


# --- L5 / L6 / L9 / L10 ---


def test_l5_bare_id_resuelve_solo_a_srd() -> None:
    _, entidades = cargar_capa_srd_legacy()
    assert all(e.identidad.namespace == "srd" for e in entidades)
    assert str(resolver_bare_r3("fighter", kind_esperado="clase")) == "srd:clase:fighter"
    assert all(e.identidad.namespace != "campaign_x" for e in entidades)


def test_l6_sin_lector_r3_independiente() -> None:
    import dm_agent.compendio.legacy as legacy

    arbol = ast.parse(Path(legacy.__file__).read_text(encoding="utf-8"))
    importados: list[str] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            importados += [a.name for a in nodo.names]
        elif isinstance(nodo, ast.ImportFrom):
            importados.append(nodo.module or "")
    assert "dm_agent.personaje.catalogo" in importados
    for prohibido in ("json", "os", "shutil"):
        assert prohibido not in importados
    fuente = Path(legacy.__file__).read_text(encoding="utf-8")
    assert "open(" not in fuente


def test_l9_error_de_fuente_se_propaga() -> None:
    vacio = Path(__file__).parent / "_no_existe_catalogo"
    with pytest.raises(ErrorCatalogo):
        cargar_capa_srd_legacy(vacio)


def test_l10_sin_bypass_de_visibilidad() -> None:
    _, entidades = cargar_capa_srd_legacy()
    resolver = construir_resolutor(entidades)
    assert isinstance(resolver, ResolutorCompendio)

    conocidos = resolver.conocidos(kind="clase", ctx=ContextoVisibilidad())
    assert "srd:clase:fighter" in conocidos
    # La frontera externa sigue exigiendo contexto.
    with pytest.raises(TypeError):
        resolver.conocidos(kind="clase")  # type: ignore[call-arg]
