"""R2 W1 — loader del guion canónico (`GestorEstado.cargar_guion`).

El loader consume **solo** el formato estructurado H1 (`guion_estructurado.json`): no hay
parser Markdown, no hay fallback a `guion.md`, no hay escritura ni auto-reparación. El
binding a una `Aventura` registrada es obligatorio (LOW-11). Cierra las porciones W1 de
G12 y G13 (TEST-MAP-R2 §1).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.esquemas.aventura import Aventura
from dm_agent.esquemas.guion import (
    Acceso,
    Capitulo,
    Escena,
    GuionAventura,
    TipoAcceso,
)
from dm_agent.esquemas.guion_validacion import ErrorGuionInvalido, ErrorGuionNoEncontrado
from dm_agent.estado.gestor import (
    GestorEstado,
    texto_aventura_persistido,
)

CAMPAÑA = "campana_demo"
AVENTURA = "av-1"


def _escena(id_: str, orden: int) -> Escena:
    return Escena(
        id=id_,
        titulo=id_.title(),
        orden=orden,
        descripcion=f"Descripción de {id_}.",
    )


def _guion(campaña_id: str = CAMPAÑA, aventura_id: str = AVENTURA) -> GuionAventura:
    return GuionAventura(
        aventura_id=aventura_id,
        campaña_id=campaña_id,
        titulo="La cueva del cristal",
        capitulo_inicial_id="cap:uno",
        capitulos=[
            Capitulo(
                id="cap:uno",
                titulo="Uno",
                orden=0,
                resumen="El principio.",
                escenas=[
                    _escena("sotano", 0),
                    _escena("pasillo_humedo", 1),
                ],
            )
        ],
        aliases_destino={"puerta": "pasillo_humedo"},
    )


def _texto(guion: GuionAventura) -> str:
    return guion.model_dump_json(indent=2)


def _registrar_aventura(
    gestor: GestorEstado, campaña_id: str = CAMPAÑA, aventura_id: str = AVENTURA
) -> None:
    aventura = Aventura(id=aventura_id, campaña_id=campaña_id, nombre="La cueva")
    gestor.escribir_meta_aventura_por_texto(
        campaña_id, aventura_id, texto_aventura_persistido(aventura)
    )


def _gestor_con_aventura(tmp_path: Path) -> GestorEstado:
    gestor = GestorEstado(tmp_path)
    _registrar_aventura(gestor)
    return gestor


# -- ruta / round-trip ---------------------------------------------------------


def test_ruta_guion_estructurado(tmp_path: Path) -> None:
    gestor = GestorEstado(tmp_path)
    assert gestor.ruta_guion_estructurado(CAMPAÑA, AVENTURA) == (
        tmp_path / "campañas" / CAMPAÑA / "aventuras" / AVENTURA / "guion_estructurado.json"
    )


def test_round_trip_escribir_y_cargar(tmp_path: Path) -> None:
    gestor = _gestor_con_aventura(tmp_path)
    guion = _guion()
    ruta = gestor.escribir_guion_por_texto(CAMPAÑA, AVENTURA, _texto(guion))
    assert ruta.is_file()
    assert gestor.cargar_guion(CAMPAÑA, AVENTURA) == guion


def test_no_hay_eventos_ni_pendiente_al_escribir(tmp_path: Path) -> None:
    """El escritor crudo no abre pendiente ni apenda eventos (R2-A4)."""
    gestor = _gestor_con_aventura(tmp_path)
    gestor.escribir_guion_por_texto(CAMPAÑA, AVENTURA, _texto(_guion()))
    base = tmp_path / "campañas" / CAMPAÑA
    assert not (base / "transicion_pendiente.json").exists()
    assert not (base / "turno_pendiente.json").exists()
    assert not (base / "eventos.jsonl").exists()


# -- G13: binding --------------------------------------------------------------


def test_binding_y_aventura(tmp_path: Path) -> None:
    """G13: sin `Aventura` o con binding cruzado el loader falla determinísticamente."""
    sin_aventura = GestorEstado(tmp_path)
    with pytest.raises(ErrorGuionNoEncontrado):
        sin_aventura.cargar_guion(CAMPAÑA, AVENTURA)
    with pytest.raises(ErrorGuionNoEncontrado):
        sin_aventura.escribir_guion_por_texto(CAMPAÑA, AVENTURA, _texto(_guion()))

    gestor = _gestor_con_aventura(tmp_path)
    with pytest.raises(ErrorGuionInvalido, match="campaña"):
        gestor.escribir_guion_por_texto(CAMPAÑA, AVENTURA, _texto(_guion(campaña_id="otra")))
    with pytest.raises(ErrorGuionInvalido, match="aventura"):
        gestor.escribir_guion_por_texto(CAMPAÑA, AVENTURA, _texto(_guion(aventura_id="otra")))


def test_binding_cruzado_en_disco_falla(tmp_path: Path) -> None:
    gestor = _gestor_con_aventura(tmp_path)
    ruta = gestor.ruta_guion_estructurado(CAMPAÑA, AVENTURA)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(_texto(_guion(campaña_id="otra")), encoding="utf-8")
    with pytest.raises(ErrorGuionInvalido, match="campaña"):
        gestor.cargar_guion(CAMPAÑA, AVENTURA)


# -- ausencia / formato --------------------------------------------------------


def test_guion_ausente_no_encontrado(tmp_path: Path) -> None:
    gestor = _gestor_con_aventura(tmp_path)
    with pytest.raises(ErrorGuionNoEncontrado):
        gestor.cargar_guion(CAMPAÑA, AVENTURA)


def test_version_incorrecta_falla(tmp_path: Path) -> None:
    gestor = _gestor_con_aventura(tmp_path)
    ruta = gestor.ruta_guion_estructurado(CAMPAÑA, AVENTURA)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(_texto(_guion()).replace('"version_schema": 1', '"version_schema": 2'), "utf-8")
    with pytest.raises(ErrorGuionInvalido, match="migración"):
        gestor.cargar_guion(CAMPAÑA, AVENTURA)


def test_json_malformado_falla(tmp_path: Path) -> None:
    gestor = _gestor_con_aventura(tmp_path)
    ruta = gestor.ruta_guion_estructurado(CAMPAÑA, AVENTURA)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("{no es json", encoding="utf-8")
    with pytest.raises(ErrorGuionInvalido):
        gestor.cargar_guion(CAMPAÑA, AVENTURA)


# -- pureza / sin Markdown -----------------------------------------------------


def test_loader_es_lectura_pura(tmp_path: Path) -> None:
    gestor = _gestor_con_aventura(tmp_path)
    gestor.escribir_guion_por_texto(CAMPAÑA, AVENTURA, _texto(_guion()))
    base = tmp_path / "campañas" / CAMPAÑA / "aventuras" / AVENTURA
    antes = sorted(p.name for p in base.iterdir())
    gestor.cargar_guion(CAMPAÑA, AVENTURA)
    gestor.cargar_guion(CAMPAÑA, AVENTURA)
    assert sorted(p.name for p in base.iterdir()) == antes


def test_no_hay_fallback_markdown(tmp_path: Path) -> None:
    """Con solo `guion.md` presente, el loader no lo usa: no encuentra el canónico."""
    gestor = _gestor_con_aventura(tmp_path)
    ruta = gestor.ruta_guion_estructurado(CAMPAÑA, AVENTURA)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    (ruta.parent / "guion.md").write_text("# guion falso", encoding="utf-8")
    with pytest.raises(ErrorGuionNoEncontrado):
        gestor.cargar_guion(CAMPAÑA, AVENTURA)


def test_acceso_con_destino_valido_sobrevive_round_trip(tmp_path: Path) -> None:
    gestor = _gestor_con_aventura(tmp_path)
    guion = _guion()
    guion.capitulos[0].escenas[0].accesos.append(
        Acceso(
            id="acc:puerta",
            nombre="Puerta",
            tipo=TipoAcceso.PUERTA,
            destino_escena_id="pasillo_humedo",
        )
    )
    gestor.escribir_guion_por_texto(CAMPAÑA, AVENTURA, _texto(guion))
    assert gestor.cargar_guion(CAMPAÑA, AVENTURA).capitulos[0].escenas[0].accesos[0].id == (
        "acc:puerta"
    )
