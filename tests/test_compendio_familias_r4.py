"""Tests de esquemas de catálogo R4 y coherencia fail-closed en compendio (DM-03)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from dm_agent.compendio import (
    ContextoVisibilidad,
    ErrorKindDirectorio,
    ErrorSchemaVersion,
    IdentidadCanonica,
    MontajeCapa,
    ReferenciaTipada,
    cargar_compendio,
)
from dm_agent.esquemas.catalogo import EntradaConjuro, EntradaObjeto, EntradaRasgo

_ATRIBUTOS = {
    "fuerza": 15,
    "destreza": 13,
    "constitucion": 14,
    "inteligencia": 10,
    "sabiduria": 12,
    "carisma": 8,
}


def _manifest(namespace: str, schema_version: dict[str, int]) -> dict[str, object]:
    return {
        "namespace": namespace,
        "schema_version": schema_version,
        "source": "srd_5.2.1",
        "source_version": "5.2.1",
        "license": "CC-BY-4.0",
        "attribution": "SRD 5.2.1 (CC-BY-4.0)",
        "content_class": "srd" if namespace == "srd" else "homebrew",
        "redistribuible": True,
        "namespaces_habilitados": [namespace],
    }


def _objeto_crudo(local_id: str = "espada_corta") -> dict[str, object]:
    return {
        "kind": "objeto",
        "id": local_id,
        "nombre": "Espada corta",
        "categoria": "arma",
        "descripcion": "Hoja ligera y sutil.",
        "dano": "1d6",
        "tipo_dano": "perforante",
        "propiedades": ["sutil", "ligera"],
        "valor_oro": 10,
    }


def _conjuro_crudo(local_id: str = "descarga_de_fuego", **over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "kind": "conjuro",
        "id": local_id,
        "nombre": "Descarga de fuego",
        "nivel": 0,
        "coste_huecos": 0,
        "clases": ["wizard"],
        "tipo_resolucion": "ataque_conjuro",
        "dano": "1d10",
        "dano_nv5": "2d10",
        "tipo_dano": "fuego",
        "descripcion": "Mota de fuego lanzada a distancia.",
    }
    base.update(over)
    return base


def _rasgo_crudo(local_id: str = "tomar_aliento", **over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "kind": "rasgo",
        "id": local_id,
        "nombre": "Tomar aliento",
        "clases_permitidas": ["fighter"],
        "frecuencia": "descanso_corto",
        "descripcion": "Recupera 1d10 + nivel HP.",
    }
    base.update(over)
    return base


def _clase_cruda(local_id: str = "fighter") -> dict[str, object]:
    return {
        "kind": "clase",
        "id": local_id,
        "nombre": "Guerrero",
        "descripcion": "Combatiente marcial.",
        "dado_golpe": 10,
        "es_lanzador": False,
        "paquete_creacion": {
            "equipo_inicial": [],
            "ca_base_equipo": 10,
            "tope_destreza": 2,
            "escudo": 0,
            "sugerencia_atributos": _ATRIBUTOS,
        },
    }


def _escribir_capa(
    raiz: Path,
    *,
    namespace: str = "srd",
    schema_version: dict[str, int],
    entidades: dict[str, dict[str, object]] | None = None,
    dirs_vacios: tuple[str, ...] = (),
) -> Path:
    raiz.mkdir(parents=True, exist_ok=True)
    (raiz / "manifest.json").write_text(
        json.dumps(_manifest(namespace, schema_version)), encoding="utf-8"
    )
    for d in dirs_vacios:
        (raiz / d).mkdir(parents=True, exist_ok=True)
    for rel, data in (entidades or {}).items():
        ruta = raiz / rel
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(data), encoding="utf-8")
    return raiz


# --- Validación de modelos de catálogo R4 ---


def test_entrada_objeto_valida_y_rechaza_errores() -> None:
    arma = EntradaObjeto.model_validate(
        {
            "id": "espada_corta",
            "nombre": "Espada corta",
            "categoria": "arma",
            "descripcion": "Arma sutil.",
            "dano": "1d6",
            "tipo_dano": "perforante",
            "propiedades": ["sutil"],
            "valor_oro": 10,
        }
    )
    pocion = EntradaObjeto.model_validate(
        {
            "id": "pocion_de_curacion",
            "nombre": "Poción de curación",
            "categoria": "consumible",
            "descripcion": "Restaura vitalidad.",
            "curacion": "2d4+2",
            "valor_oro": 50,
        }
    )
    assert arma.categoria == "arma"
    assert pocion.curacion == "2d4+2"

    with pytest.raises(ValidationError):
        EntradaObjeto.model_validate(
            {
                "id": "EspadaMala",
                "nombre": "Mala",
                "categoria": "arma",
                "descripcion": "d",
            }
        )
    with pytest.raises(ValidationError):
        EntradaObjeto.model_validate(
            {
                "id": "escudo",
                "nombre": "Escudo",
                "categoria": "escudo",
                "descripcion": "d",
                "extra_no": 1,
            }
        )


@pytest.mark.parametrize(
    "tipo_resolucion, extra",
    [
        ("ataque_conjuro", {"dano": "1d10", "tipo_dano": "fuego"}),
        (
            "salvacion",
            {
                "atributo_salvacion": "destreza",
                "mitad_en_exito": True,
                "dano": "3d6",
                "tipo_dano": "fuego",
            },
        ),
        ("impacto_auto", {"dano": "3d4+3", "tipo_dano": "fuerza"}),
        ("curacion", {"curacion": "2d8"}),
        ("curacion_condicion", {"condicion_aplicada": "envenenado"}),
        ("buff", {}),
        ("utilidad", {}),
    ],
)
def test_entrada_conjuro_valida_tipos_resolucion(
    tipo_resolucion: str, extra: dict[str, object]
) -> None:
    payload: dict[str, object] = {
        "id": f"conjuro_{tipo_resolucion}",
        "nombre": "Conjuro prueba",
        "nivel": 0 if tipo_resolucion == "ataque_conjuro" else 1,
        "coste_huecos": 0 if tipo_resolucion == "ataque_conjuro" else 1,
        "clases": ["wizard", "cleric"],
        "tipo_resolucion": tipo_resolucion,
        "descripcion": "Efecto determinista.",
    }
    payload.update(extra)
    conjuro = EntradaConjuro.model_validate(payload)
    assert conjuro.tipo_resolucion == tipo_resolucion


def test_entrada_conjuro_rechaza_incoherencias() -> None:
    # Truco con coste > 0
    with pytest.raises(ValidationError):
        EntradaConjuro.model_validate(
            {
                "id": "truco_malo",
                "nombre": "Truco malo",
                "nivel": 0,
                "coste_huecos": 1,
                "clases": ["wizard"],
                "tipo_resolucion": "utilidad",
                "descripcion": "d",
            }
        )
    # Conjuro nivel > 0 con coste 0
    with pytest.raises(ValidationError):
        EntradaConjuro.model_validate(
            {
                "id": "conjuro_malo",
                "nombre": "Conjuro malo",
                "nivel": 1,
                "coste_huecos": 0,
                "clases": ["wizard"],
                "tipo_resolucion": "buff",
                "descripcion": "d",
            }
        )
    # Salvación sin atributo_salvacion
    with pytest.raises(ValidationError):
        EntradaConjuro.model_validate(
            {
                "id": "salv_mala",
                "nombre": "Salvación mala",
                "nivel": 1,
                "coste_huecos": 1,
                "clases": ["cleric"],
                "tipo_resolucion": "salvacion",
                "descripcion": "d",
            }
        )
    # Clases vacías o nivel fuera de rango
    with pytest.raises(ValidationError):
        EntradaConjuro.model_validate(
            {
                "id": "sin_clases",
                "nombre": "Sin clases",
                "nivel": 1,
                "coste_huecos": 1,
                "clases": [],
                "tipo_resolucion": "buff",
                "descripcion": "d",
            }
        )
    with pytest.raises(ValidationError):
        EntradaConjuro.model_validate(
            {
                "id": "nv4",
                "nombre": "Nivel 4",
                "nivel": 4,
                "coste_huecos": 3,
                "clases": ["wizard"],
                "tipo_resolucion": "buff",
                "descripcion": "d",
            }
        )


def test_entrada_rasgo_valida_y_rechaza_errores() -> None:
    especifico = EntradaRasgo.model_validate(
        {
            "id": "tomar_aliento",
            "nombre": "Tomar aliento",
            "clases_permitidas": ["fighter"],
            "frecuencia": "descanso_corto",
            "descripcion": "Recupera HP.",
        }
    )
    general = EntradaRasgo.model_validate(
        {
            "id": "alerta",
            "nombre": "Alerta",
            "clases_permitidas": [],
            "frecuencia": "pasivo",
            "descripcion": "+3 iniciativa.",
        }
    )
    assert especifico.clases_permitidas == ["fighter"]
    assert general.clases_permitidas == []

    with pytest.raises(ValidationError):
        EntradaRasgo.model_validate(
            {
                "id": "malo",
                "nombre": "Malo",
                "frecuencia": "por_minuto",
                "descripcion": "d",
            }
        )
    with pytest.raises(ValidationError):
        EntradaRasgo.model_validate(
            {
                "id": "malo_clase",
                "nombre": "Malo",
                "clases_permitidas": ["Fighter"],
                "frecuencia": "combate",
                "descripcion": "d",
            }
        )


# --- Loader con familias R4 y coherencia fail-closed ---


def test_loader_carga_capa_solo_r4_y_convive_con_r4_w0(tmp_path: Path) -> None:
    capa_r4 = _escribir_capa(
        tmp_path / "srd_r4",
        namespace="srd",
        schema_version={"objeto": 1, "conjuro": 1, "rasgo": 1},
        entidades={
            "objetos/espada_corta.json": _objeto_crudo("espada_corta"),
            "conjuros/descarga_de_fuego.json": _conjuro_crudo("descarga_de_fuego"),
            "rasgos/tomar_aliento.json": _rasgo_crudo("tomar_aliento"),
        },
    )
    capa_r3_w0 = _escribir_capa(
        tmp_path / "camp_w0",
        namespace="campaign_w0",
        schema_version={"clase": 1, "especie": 1, "trasfondo": 1},
        entidades={"clases/fighter.json": _clase_cruda("fighter")},
    )

    res = cargar_compendio([MontajeCapa("srd", capa_r4), MontajeCapa("campaign_w0", capa_r3_w0)])
    ctx = ContextoVisibilidad(namespaces_autorizados=frozenset({"srd", "campaign_w0"}))

    assert res.conocidos(kind="objeto", ctx=ctx) == ("srd:objeto:espada_corta",)
    assert res.conocidos(kind="conjuro", ctx=ctx) == ("srd:conjuro:descarga_de_fuego",)
    assert res.conocidos(kind="rasgo", ctx=ctx) == ("srd:rasgo:tomar_aliento",)
    assert res.conocidos(kind="clase", ctx=ctx) == ("campaign_w0:clase:fighter",)

    objeto = res.resolver(
        ReferenciaTipada(IdentidadCanonica("srd", "objeto", "espada_corta"), "objeto"), ctx
    )
    assert isinstance(objeto.contenido, EntradaObjeto)
    assert objeto.contenido.valor_oro == 10


@pytest.mark.parametrize(
    "schema_version, dir_no_declarado, extra_entidad",
    [
        ({"clase": 1, "especie": 1, "trasfondo": 1}, "objetos", None),
        (
            {"clase": 1, "especie": 1, "trasfondo": 1},
            "conjuros",
            {"conjuros/descarga_de_fuego.json": _conjuro_crudo("descarga_de_fuego")},
        ),
        (
            {"objeto": 1, "conjuro": 1, "rasgo": 1},
            "clases",
            {"clases/fighter.json": _clase_cruda()},
        ),
    ],
)
def test_loader_rechaza_directorio_familia_sin_declarar_en_manifest(
    tmp_path: Path,
    schema_version: dict[str, int],
    dir_no_declarado: str,
    extra_entidad: dict[str, dict[str, object]] | None,
) -> None:
    raiz = _escribir_capa(
        tmp_path / "incoherente",
        namespace="srd",
        schema_version=schema_version,
        entidades=extra_entidad,
        dirs_vacios=(dir_no_declarado,),
    )
    with pytest.raises(ErrorSchemaVersion) as exc:
        cargar_compendio([MontajeCapa("srd", raiz)])
    assert exc.value.codigo == "FAMILIA_AUSENTE"


def test_loader_rechaza_kind_incoherente_en_directorio_r4(tmp_path: Path) -> None:
    raiz = _escribir_capa(
        tmp_path / "srd",
        namespace="srd",
        schema_version={"objeto": 1, "conjuro": 1, "rasgo": 1},
        entidades={"conjuros/espada_corta.json": _objeto_crudo("espada_corta")},
    )
    with pytest.raises(ErrorKindDirectorio) as exc:
        cargar_compendio([MontajeCapa("srd", raiz)])
    assert exc.value.codigo == "KIND_INCOHERENTE"


def test_loader_tolera_carpeta_no_registrada_y_familia_declarada_sin_carpeta(
    tmp_path: Path,
) -> None:
    raiz = _escribir_capa(
        tmp_path / "srd",
        namespace="srd",
        schema_version={"objeto": 1, "conjuro": 1, "rasgo": 1},
        entidades={"objetos/espada_corta.json": _objeto_crudo("espada_corta")},
        dirs_vacios=("_generated", "notas"),
    )
    res = cargar_compendio([MontajeCapa("srd", raiz)])
    ctx = ContextoVisibilidad()
    assert res.conocidos(kind="objeto", ctx=ctx) == ("srd:objeto:espada_corta",)
    assert res.conocidos(kind="conjuro", ctx=ctx) == ()
    assert res.conocidos(kind="rasgo", ctx=ctx) == ()
