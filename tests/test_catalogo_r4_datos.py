"""DM-02: capa de datos SRD R4 cargable por el loader real."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from dm_agent.compendio import (
    ContextoVisibilidad,
    EntidadCanonica,
    IdentidadCanonica,
    MontajeCapa,
    ReferenciaTipada,
    ResolutorCompendio,
    cargar_compendio,
)
from dm_agent.esquemas.catalogo import EntradaConjuro, EntradaObjeto, EntradaRasgo

REPO = Path(__file__).resolve().parents[1]
CAPA = REPO / "compendio" / "srd"
MANIFIESTO = CAPA / "manifest.json"
CLASES = REPO / "compendio" / "srd_5.2.1" / "clases.json"

ATRIBUTOS = {"fuerza", "destreza", "constitucion", "inteligencia", "sabiduria", "carisma"}
RESOLUCIONES = {
    "ataque_conjuro",
    "salvacion",
    "impacto_auto",
    "curacion",
    "curacion_condicion",
    "buff",
    "utilidad",
}
FRECUENCIAS = {"pasivo", "descanso_corto", "descanso_largo", "combate"}
CLASES_VALIDAS = {"fighter", "rogue", "cleric", "wizard"}

#: H3 §1.1: id -> campos deterministas de la tabla.
CONJUROS_H3: dict[str, dict[str, Any]] = {
    "descarga_de_fuego": {
        "nivel": 0,
        "coste": 0,
        "clases": ["wizard"],
        "resolucion": "ataque_conjuro",
        "atributo": None,
        "mitad": False,
        "dano": "1d10",
        "dano_nv5": "2d10",
        "tipo_dano": "fuego",
        "curacion": None,
        "condicion": None,
    },
    "rayo_de_escarcha": {
        "nivel": 0,
        "coste": 0,
        "clases": ["wizard"],
        "resolucion": "ataque_conjuro",
        "atributo": None,
        "mitad": False,
        "dano": "1d8",
        "dano_nv5": "2d8",
        "tipo_dano": "frio",
        "curacion": None,
        "condicion": "ralentizado",
    },
    "llama_sagrada": {
        "nivel": 0,
        "coste": 0,
        "clases": ["cleric"],
        "resolucion": "salvacion",
        "atributo": "destreza",
        "mitad": False,
        "dano": "1d8",
        "dano_nv5": "2d8",
        "tipo_dano": "radiante",
        "curacion": None,
        "condicion": None,
    },
    "luz": {
        "nivel": 0,
        "coste": 0,
        "clases": ["wizard", "cleric"],
        "resolucion": "utilidad",
        "atributo": None,
        "mitad": False,
        "dano": None,
        "dano_nv5": None,
        "tipo_dano": None,
        "curacion": None,
        "condicion": None,
    },
    "proyectil_magico": {
        "nivel": 1,
        "coste": 1,
        "clases": ["wizard"],
        "resolucion": "impacto_auto",
        "atributo": None,
        "mitad": False,
        "dano": "3d4+3",
        "dano_nv5": None,
        "tipo_dano": "fuerza",
        "curacion": None,
        "condicion": None,
    },
    "manos_ardientes": {
        "nivel": 1,
        "coste": 1,
        "clases": ["wizard"],
        "resolucion": "salvacion",
        "atributo": "destreza",
        "mitad": True,
        "dano": "3d6",
        "dano_nv5": None,
        "tipo_dano": "fuego",
        "curacion": None,
        "condicion": None,
    },
    "armadura_de_mago": {
        "nivel": 1,
        "coste": 1,
        "clases": ["wizard"],
        "resolucion": "buff",
        "atributo": None,
        "mitad": False,
        "dano": None,
        "dano_nv5": None,
        "tipo_dano": None,
        "curacion": None,
        "condicion": None,
    },
    "escudo": {
        "nivel": 1,
        "coste": 1,
        "clases": ["wizard"],
        "resolucion": "buff",
        "atributo": None,
        "mitad": False,
        "dano": None,
        "dano_nv5": None,
        "tipo_dano": None,
        "curacion": None,
        "condicion": None,
    },
    "curar_heridas": {
        "nivel": 1,
        "coste": 1,
        "clases": ["cleric"],
        "resolucion": "curacion",
        "atributo": None,
        "mitad": False,
        "dano": None,
        "dano_nv5": None,
        "tipo_dano": None,
        "curacion": "2d8 + mod_SAB",
        "condicion": None,
    },
    "saeta_guiada": {
        "nivel": 1,
        "coste": 1,
        "clases": ["cleric"],
        "resolucion": "ataque_conjuro",
        "atributo": None,
        "mitad": False,
        "dano": "4d6",
        "dano_nv5": None,
        "tipo_dano": "radiante",
        "curacion": None,
        "condicion": None,
    },
    "bendicion": {
        "nivel": 1,
        "coste": 1,
        "clases": ["cleric"],
        "resolucion": "buff",
        "atributo": None,
        "mitad": False,
        "dano": None,
        "dano_nv5": None,
        "tipo_dano": None,
        "curacion": None,
        "condicion": None,
    },
    "paso_brumoso": {
        "nivel": 2,
        "coste": 2,
        "clases": ["wizard"],
        "resolucion": "utilidad",
        "atributo": None,
        "mitad": False,
        "dano": None,
        "dano_nv5": None,
        "tipo_dano": None,
        "curacion": None,
        "condicion": None,
    },
    "inmovilizar_persona": {
        "nivel": 2,
        "coste": 2,
        "clases": ["wizard", "cleric"],
        "resolucion": "salvacion",
        "atributo": "sabiduria",
        "mitad": False,
        "dano": None,
        "dano_nv5": None,
        "tipo_dano": None,
        "curacion": None,
        "condicion": "paralizado",
    },
    "restablecimiento_menor": {
        "nivel": 2,
        "coste": 2,
        "clases": ["cleric"],
        "resolucion": "curacion_condicion",
        "atributo": None,
        "mitad": False,
        "dano": None,
        "dano_nv5": None,
        "tipo_dano": None,
        "curacion": None,
        "condicion": None,
    },
    "bola_de_fuego": {
        "nivel": 3,
        "coste": 3,
        "clases": ["wizard"],
        "resolucion": "salvacion",
        "atributo": "destreza",
        "mitad": True,
        "dano": "6d6",
        "dano_nv5": None,
        "tipo_dano": "fuego",
        "curacion": None,
        "condicion": None,
    },
    "espiritus_guardianes": {
        "nivel": 3,
        "coste": 3,
        "clases": ["cleric"],
        "resolucion": "salvacion",
        "atributo": "sabiduria",
        "mitad": True,
        "dano": "3d8",
        "dano_nv5": None,
        "tipo_dano": "radiante",
        "curacion": None,
        "condicion": None,
    },
}

#: H3 §1.2: id -> (clases_permitidas, frecuencia).
RASGOS_H3: dict[str, tuple[list[str], str]] = {
    "tomar_aliento": (["fighter"], "descanso_corto"),
    "oleada_de_accion": (["fighter"], "descanso_largo"),
    "estilo_defensa": (["fighter", "cleric"], "pasivo"),
    "ataque_furtivo": (["rogue"], "pasivo"),
    "accion_astuta": (["rogue"], "pasivo"),
    "esquiva_asombrosa": (["rogue"], "combate"),
    "canalizar_sanacion": (["cleric"], "descanso_corto"),
    "recuperacion_arcana": (["wizard"], "descanso_corto"),
    "duro_de_pelar": ([], "pasivo"),
    "alerta": ([], "pasivo"),
}


@pytest.fixture(scope="module")
def manifiesto() -> dict[str, Any]:
    return json.loads(MANIFIESTO.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def resolutor() -> ResolutorCompendio:
    return cargar_compendio([MontajeCapa("srd", CAPA)])


def _entidad(resolutor: ResolutorCompendio, kind: str, local_id: str) -> EntidadCanonica:
    ref = ReferenciaTipada(IdentidadCanonica("srd", kind, local_id), kind)
    return resolutor.resolver(ref, ContextoVisibilidad())


def _ids(resolutor: ResolutorCompendio, kind: str) -> set[str]:
    return {
        identificador.rsplit(":", 1)[1]
        for identificador in resolutor.conocidos(kind=kind, ctx=ContextoVisibilidad())
    }


def _objetos_de_clases() -> set[str]:
    datos = json.loads(CLASES.read_text(encoding="utf-8"))
    return {
        item["objeto_id"]
        for clase in datos["clases"]
        for item in clase["paquete_creacion"]["equipo_inicial"]
    }


def _ficheros(carpeta: str) -> list[Path]:
    return sorted((CAPA / carpeta).glob("*.json"))


def test_manifest_licencia_y_atribucion(manifiesto: dict[str, Any]) -> None:
    assert manifiesto["namespace"] == "srd"
    assert manifiesto["license"] == "CC-BY-4.0"
    assert manifiesto["redistribuible"] is True
    assert manifiesto["content_class"] == "srd"
    assert manifiesto["source"] == "srd_5.2.1"
    assert manifiesto["source_version"] == "5.2.1"
    assert manifiesto["namespaces_habilitados"] == ["srd"]

    atribucion = manifiesto["attribution"]
    assert isinstance(atribucion, str) and atribucion.strip()
    assert "SRD 5.2.1" in atribucion
    assert "Wizards of the Coast" in atribucion
    assert "Creative Commons" in atribucion
    assert "4.0" in atribucion

    clases = json.loads(CLASES.read_text(encoding="utf-8"))
    assert atribucion == clases["fuente"]["atribucion"]


def test_manifest_declara_solo_las_familias_presentes(manifiesto: dict[str, Any]) -> None:
    assert dict(manifiesto["schema_version"]) == {"objeto": 1, "conjuro": 1, "rasgo": 1}
    entradas = {ruta.name for ruta in CAPA.iterdir()}
    assert entradas == {"manifest.json", "objetos", "conjuros", "rasgos"}


def test_conjuros_h3_completos(resolutor: ResolutorCompendio) -> None:
    assert len(CONJUROS_H3) == 16
    assert _ids(resolutor, "conjuro") == set(CONJUROS_H3)
    for conjunto in ("objeto", "rasgo"):
        assert _ids(resolutor, conjunto)


def test_conjuros_coinciden_con_la_tabla_h3(resolutor: ResolutorCompendio) -> None:
    for local_id, esperado in CONJUROS_H3.items():
        entidad = _entidad(resolutor, "conjuro", local_id)
        conjuro = entidad.contenido
        assert isinstance(conjuro, EntradaConjuro)
        assert conjuro.nivel == esperado["nivel"]
        assert conjuro.coste_huecos == esperado["coste"]
        assert conjuro.clases == esperado["clases"]
        assert conjuro.tipo_resolucion == esperado["resolucion"]
        assert conjuro.atributo_salvacion == esperado["atributo"]
        assert conjuro.mitad_en_exito is esperado["mitad"]
        assert conjuro.dano == esperado["dano"]
        assert conjuro.dano_nv5 == esperado["dano_nv5"]
        assert conjuro.tipo_dano == esperado["tipo_dano"]
        assert conjuro.curacion == esperado["curacion"]
        assert conjuro.condicion_aplicada == esperado["condicion"]


def test_conjuros_respetan_validadores(resolutor: ResolutorCompendio) -> None:
    for local_id in CONJUROS_H3:
        conjuro = _entidad(resolutor, "conjuro", local_id).contenido
        assert isinstance(conjuro, EntradaConjuro)
        assert conjuro.tipo_resolucion in RESOLUCIONES
        if conjuro.nivel == 0:
            assert conjuro.coste_huecos == 0
        else:
            assert conjuro.coste_huecos >= 1
        if conjuro.tipo_resolucion == "salvacion":
            assert conjuro.atributo_salvacion in ATRIBUTOS
        else:
            assert conjuro.atributo_salvacion is None


def test_rasgos_h3_completos(resolutor: ResolutorCompendio) -> None:
    assert len(RASGOS_H3) == 10
    assert _ids(resolutor, "rasgo") == set(RASGOS_H3)


def test_rasgos_coinciden_con_la_tabla_h3(resolutor: ResolutorCompendio) -> None:
    for local_id, (clases, frecuencia) in RASGOS_H3.items():
        rasgo = _entidad(resolutor, "rasgo", local_id).contenido
        assert isinstance(rasgo, EntradaRasgo)
        assert rasgo.clases_permitidas == clases
        assert rasgo.frecuencia == frecuencia
        assert rasgo.frecuencia in FRECUENCIAS
        assert set(rasgo.clases_permitidas) <= CLASES_VALIDAS


def test_objetos_cubren_los_paquetes_de_las_cuatro_clases(resolutor: ResolutorCompendio) -> None:
    referenciados = _objetos_de_clases()
    assert len(referenciados) == 22
    assert referenciados <= _ids(resolutor, "objeto")
    for local_id in referenciados:
        objeto = _entidad(resolutor, "objeto", local_id).contenido
        assert isinstance(objeto, EntradaObjeto)
        assert objeto.id == local_id


def test_ids_kind_y_modelo_por_fichero() -> None:
    familias = (
        ("objetos", "objeto", EntradaObjeto),
        ("conjuros", "conjuro", EntradaConjuro),
        ("rasgos", "rasgo", EntradaRasgo),
    )
    for carpeta, kind, modelo in familias:
        for ruta in _ficheros(carpeta):
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            assert datos["kind"] == kind
            payload = modelo.model_validate(
                {clave: valor for clave, valor in datos.items() if clave != "kind"}
            )
            assert payload.id == ruta.stem


def test_resolutor_devuelve_identidad_canonica(resolutor: ResolutorCompendio) -> None:
    familias = (("objeto", "objetos"), ("conjuro", "conjuros"), ("rasgo", "rasgos"))
    for kind, carpeta in familias:
        for ruta in _ficheros(carpeta):
            entidad = _entidad(resolutor, kind, ruta.stem)
            assert str(entidad.identidad) == f"srd:{kind}:{ruta.stem}"
            assert entidad.contenido.id == ruta.stem


def test_sin_ficheros_ni_directorios_no_declarados() -> None:
    for carpeta, _kind, _modelo in (
        ("objetos", "objeto", EntradaObjeto),
        ("conjuros", "conjuro", EntradaConjuro),
        ("rasgos", "rasgo", EntradaRasgo),
    ):
        hijos = list((CAPA / carpeta).iterdir())
        assert hijos, f"{carpeta} no puede estar vacío"
        assert all(hijo.is_file() and hijo.suffix == ".json" for hijo in hijos)
        assert not (CAPA / "legacy").exists()
