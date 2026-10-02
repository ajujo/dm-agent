"""Tests de W1 (R1-06): detección y clasificación read-only del storage.

Cubren L0-L8, UNKNOWN/MIXED_SCHEMA, selector S0-S3, sesión sin cabecera, pureza del
árbol (incluso en error), independencia de `mtime` y aislamiento cross-campaña.
Todo sobre `tmp_path`; nunca sobre `./storage` real.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from dm_agent.esquemas.estado import CAMPOS_FRONTERA_V2, EstadoPartida
from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado import migracion_deteccion as md
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    Llamador,
    bootstrap_clase_a,
)
from dm_agent.estado.seleccion import guardar_seleccion_de_campaña
from tests import _r1_06_harness as h

TS = "2026-01-01T00:00:00+00:00"
_C = "campaña_test"


# -- fixtures --------------------------------------------------------------- #


def _fresca(raiz: Path, cid: str = _C) -> Path:
    d = raiz / "campañas" / cid
    (d / "fichas").mkdir(parents=True, exist_ok=True)
    (d / "narrativa").mkdir(parents=True, exist_ok=True)
    (d / "meta.json").write_text(json.dumps({"id": cid, "nombre": cid}), encoding="utf-8")
    return d


def _bootstrap(raiz: Path, cid: str = _C) -> str:
    _fresca(raiz, cid)
    co = CoordinadorUnidad(raiz, cid, ejecutor_replay=EjecutorReplayReal(raiz, cid))
    return bootstrap_clase_a(co, timestamp=TS).sesion_id


def _escribir_m(raiz: Path, cid: str, payload: dict) -> None:
    (raiz / "campañas" / cid / "estado_partida.json").write_text(
        json.dumps(payload), encoding="utf-8"
    )


def _crear_u(raiz: Path, cid: str, sid: str) -> None:
    co = CoordinadorUnidad(raiz, cid, ejecutor_replay=EjecutorReplayReal(raiz, cid))
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=sid,
        sesion_objetivo_id=sid,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(co.preparar_s_user("hola", timestamp=TS, session_id=sid))


def _fingerprint(raiz: Path) -> list[tuple[str, int, str]]:
    return h.inventario_ficheros(raiz)


# -- clases ---------------------------------------------------------------- #


def test_l0_fresh_current(tmp_path: Path) -> None:
    _fresca(tmp_path)
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is md.ClaseStorage.L0_FRESH
    assert d.migrable is False and d.unknown is False and d.corrupto is False


def test_l1_current_clean(tmp_path: Path) -> None:
    _bootstrap(tmp_path)
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is md.ClaseStorage.L1_CURRENT_CLEAN
    assert d.tiene_registro and d.tiene_m and d.version_m == 2


def test_l2_current_con_u(tmp_path: Path) -> None:
    sid = _bootstrap(tmp_path)
    _crear_u(tmp_path, _C, sid)
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is md.ClaseStorage.L2_CURRENT_U
    assert d.tiene_u is True


def test_l3_legacy_dominante(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is md.ClaseStorage.L3_LEGACY_SIN_META
    assert d.tiene_registro is False and d.tiene_m is False and d.historia is True
    assert d.migrable is True


def test_l4_m_v1(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    _escribir_m(tmp_path, _C, {"id": "m1", "campaña_id": _C, "version_schema": 1})
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is md.ClaseStorage.L4_M_V1
    assert d.tiene_m is True and d.version_m == 1 and d.migrable is True


def test_l5_m_v2_fronteras_null(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    _escribir_m(tmp_path, _C, {"id": "m1", "campaña_id": _C, "version_schema": 2})
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is md.ClaseStorage.L5_M_V2_LEGACY
    assert d.migrable is True and d.corrupto is False


def test_m1_eventos_byte_offset_no_null_no_es_l5(tmp_path: Path) -> None:
    """M-1: una frontera de E poblada no es la firma `001` (las 7 fronteras a `null`)."""
    h.crear_campana_legacy(tmp_path, _C)
    _escribir_m(
        tmp_path,
        _C,
        {
            "id": "m1",
            "campaña_id": _C,
            "version_schema": 2,
            "eventos_byte_offset": 0,
            "eventos_prefix_sha256": "0" * 64,
        },
    )
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is not md.ClaseStorage.L5_M_V2_LEGACY
    assert d.mixed_schema is True and d.migrable is False


def test_m1_fronteras_table_driven_son_siete() -> None:
    """M-1: cada campo de `CAMPOS_FRONTERA_V2` rompe la firma all-null (paridad 7/7)."""
    base = {"id": "m", "campaña_id": "c"}
    assert md._fronteras_todas_null(EstadoPartida.model_construct(**base)) is True
    for campo in CAMPOS_FRONTERA_V2:
        kwargs = {**base, campo: "X"}
        m = EstadoPartida.model_construct(**kwargs)
        assert md._fronteras_todas_null(m) is False, campo


def test_l8_historia_corrupta_e(tmp_path: Path) -> None:
    _bootstrap(tmp_path)
    ruta_e = tmp_path / "campañas" / _C / "eventos.jsonl"
    ruta_e.write_text("{no es json}\n", encoding="utf-8")
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is md.ClaseStorage.L8_HISTORIA_CORRUPTA
    assert d.corrupto is True and d.migrable is False


def test_l8_m_ilegible(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    (tmp_path / "campañas" / _C / "estado_partida.json").write_text("{no json", encoding="utf-8")
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is md.ClaseStorage.L8_HISTORIA_CORRUPTA
    assert d.corrupto is True


def test_l8_meta_corrupto(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    (tmp_path / "campañas" / _C / "meta.json").write_text("{no json", encoding="utf-8")
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is md.ClaseStorage.L8_HISTORIA_CORRUPTA
    assert d.registro_corrupto is True and d.corrupto is True


# -- UNKNOWN / MIXED_SCHEMA ------------------------------------------------- #


def test_unknown_campana_vacia(tmp_path: Path) -> None:
    (tmp_path / "campañas" / _C).mkdir(parents=True)
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is None and d.unknown is True and d.migrable is False


def test_unknown_m_v2_sin_registro_es_mixed(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    _escribir_m(
        tmp_path,
        _C,
        {
            "id": "m1",
            "campaña_id": _C,
            "version_schema": 2,
            "evento_confirmado_id": "evt_1",
            "eventos_byte_offset": 0,
            "eventos_prefix_sha256": "0" * 64,
        },
    )
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is None and d.mixed_schema is True and d.migrable is False


def test_unknown_m_ausente_con_registro(tmp_path: Path) -> None:
    _fresca(tmp_path)
    d = md.diagnosticar_storage(tmp_path, _C)
    # clase A ⇒ L0; añadimos historia para forzar el intermedio.
    (tmp_path / "campañas" / _C / "eventos.jsonl").write_text('{"id":"e"}\n', encoding="utf-8")
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is None and d.unknown is True and d.migrable is False


def test_candidato_l9_interrupted_no_current(tmp_path: Path) -> None:
    (tmp_path / "campañas" / _C).mkdir(parents=True)
    bdir = tmp_path / "_backups" / _C / "mig1"
    bdir.mkdir(parents=True)
    (bdir / "manifest.json").write_text("{}", encoding="utf-8")
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.interrupted is True and d.mixed_schema is True
    assert d.clase is None and d.migrable is False


# -- selector S0-S3 --------------------------------------------------------- #


def test_selector_ausente(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.selector_estado is md.EstadoSelector.AUSENTE and d.tiene_selector is False


def test_selector_current(tmp_path: Path) -> None:
    # S1 exige target **registrado** (PLAN §5.3): una campaña current, no una legacy.
    _fresca(tmp_path)
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id=_C))
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.selector_estado is md.EstadoSelector.CURRENT and d.tiene_selector is True


def test_selector_corrupto(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    (tmp_path / "seleccion_campana.json").write_text("{no json", encoding="utf-8")
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.selector_estado is md.EstadoSelector.CORRUPTO and d.tiene_selector is True


def test_selector_dangling(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id="otra"))
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.selector_estado is md.EstadoSelector.DANGLING


def test_m2_selector_target_existente_sin_registro_es_dangling(tmp_path: Path) -> None:
    """M-2: directorio legacy existente pero sin `meta.json` NO es selector current."""
    h.crear_campana_legacy(tmp_path, _C)
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id=_C))
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.selector_estado is md.EstadoSelector.DANGLING
    assert d.tiene_selector is True


def test_selector_corrupto_no_eleva_current_clean(tmp_path: Path) -> None:
    _bootstrap(tmp_path)
    (tmp_path / "seleccion_campana.json").write_text("{no json", encoding="utf-8")
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is None and d.unknown is True


# -- sesión histórica L7 ---------------------------------------------------- #


def test_sesion_sin_cabecera(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    ses = tmp_path / "sesiones" / "sesion-historica.jsonl"
    ses.parent.mkdir(parents=True, exist_ok=True)
    ses.write_text('{"tipo":"user","content":"hola"}\n', encoding="utf-8")
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.sesion_sin_cabecera is True


# -- pureza ----------------------------------------------------------------- #


def test_pureza_arbol_no_cambia(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    antes = _fingerprint(tmp_path)
    md.diagnosticar_storage(tmp_path, _C)
    assert _fingerprint(tmp_path) == antes


def test_pureza_error_path(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    (tmp_path / "campañas" / _C / "estado_partida.json").write_text("{no json", encoding="utf-8")
    antes = _fingerprint(tmp_path)
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.corrupto is True
    assert _fingerprint(tmp_path) == antes


def test_mtime_no_influye(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    d1 = md.diagnosticar_storage(tmp_path, _C)
    for ruta in (tmp_path / "campañas" / _C).rglob("*"):
        os.utime(ruta, (1_000_000, 1_000_000))
    d2 = md.diagnosticar_storage(tmp_path, _C)
    assert d1.clase == d2.clase
    assert (d1.migrable, d1.unknown, d1.corrupto) == (d2.migrable, d2.unknown, d2.corrupto)


# -- sensibilidad ----------------------------------------------------------- #


def test_sensitivity_current_requires_evidencia(tmp_path: Path) -> None:
    """W1 §29: eliminar una evidencia necesaria ⇒ ya NO es CURRENT_CLEAN.

    Un `meta.json` válido (o un marker superficial) no basta: sin `M` no hay L1.
    """
    _bootstrap(tmp_path)
    assert md.diagnosticar_storage(tmp_path, _C).clase is md.ClaseStorage.L1_CURRENT_CLEAN
    (tmp_path / "campañas" / _C / "estado_partida.json").unlink()
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is not md.ClaseStorage.L1_CURRENT_CLEAN
    assert d.unknown is True and d.migrable is False


# -- entradas inválidas ----------------------------------------------------- #


def test_campana_inexistente(tmp_path: Path) -> None:
    with pytest.raises(md.ErrorCampanaInexistente):
        md.diagnosticar_storage(tmp_path, "no_existe")


def test_campana_id_traversal(tmp_path: Path) -> None:
    with pytest.raises(md.ErrorCampanaIdInvalido):
        md.diagnosticar_storage(tmp_path, "../evil")


# -- aislamiento cross-campaña ---------------------------------------------- #


def test_cross_campaign_isolado(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, "A")
    _fresca(tmp_path, "B")
    antes = _fingerprint(tmp_path)
    da = md.diagnosticar_storage(tmp_path, "A")
    db = md.diagnosticar_storage(tmp_path, "B")
    assert da.clase is md.ClaseStorage.L3_LEGACY_SIN_META
    assert db.clase is md.ClaseStorage.L0_FRESH
    assert _fingerprint(tmp_path) == antes


# -- M-3: symlink evidence leak -------------------------------------------- #


def test_m3_symlink_eventos_no_es_evidencia(tmp_path: Path) -> None:
    """M-3: `A/eventos.jsonl` symlink a B no da historia L3 a A."""
    b = h.crear_campana_legacy(tmp_path, "B")
    a = tmp_path / "campañas" / "A"
    a.mkdir(parents=True)
    (a / "eventos.jsonl").symlink_to(b / "eventos.jsonl")
    da = md.diagnosticar_storage(tmp_path, "A")
    assert da.clase is not md.ClaseStorage.L3_LEGACY_SIN_META
    assert da.corrupto is True and da.migrable is False


def test_m3_symlink_meta_no_eleva_current(tmp_path: Path) -> None:
    """M-3: `A/meta.json` symlink a B no registra A ni lo hace fresh/current."""
    b = _fresca(tmp_path, "B")
    a = tmp_path / "campañas" / "A"
    a.mkdir(parents=True)
    (a / "meta.json").symlink_to(b / "meta.json")
    da = md.diagnosticar_storage(tmp_path, "A")
    assert da.clase is not md.ClaseStorage.L0_FRESH
    assert da.corrupto is True


def test_m3_symlink_interno_fail_closed(tmp_path: Path) -> None:
    """M-3: incluso un symlink dentro de la propia campaña se rechaza (fail-closed)."""
    h.crear_campana_legacy(tmp_path, _C)
    d_campana = tmp_path / "campañas" / _C
    origen = d_campana / "narrativa" / "entradas.jsonl"
    (d_campana / "eventos.jsonl").unlink()
    (d_campana / "eventos.jsonl").symlink_to(origen)
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.corrupto is True and d.migrable is False


def test_m3_symlink_purity_y_aislamiento(tmp_path: Path) -> None:
    """M-3: clasificar A con symlink no toca el árbol ni contamina a B."""
    b = h.crear_campana_legacy(tmp_path, "B")
    db_antes = md.diagnosticar_storage(tmp_path, "B").clase
    a = tmp_path / "campañas" / "A"
    a.mkdir(parents=True)
    enlace = a / "eventos.jsonl"
    enlace.symlink_to(b / "eventos.jsonl")
    antes = _fingerprint(tmp_path)
    da = md.diagnosticar_storage(tmp_path, "A")
    db = md.diagnosticar_storage(tmp_path, "B")
    assert _fingerprint(tmp_path) == antes
    assert enlace.is_symlink()
    assert da.corrupto is True and da.migrable is False
    assert db.clase is db_antes is md.ClaseStorage.L3_LEGACY_SIN_META


# -- M-4: evidencia L6 (`campaña_activa`) sin autoridad --------------------- #


def test_m4_l3_sin_campaña_activa_l6_false(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    d = md.diagnosticar_storage(tmp_path, _C)
    assert d.clase is md.ClaseStorage.L3_LEGACY_SIN_META
    assert d.campaña_activa_legacy is None


def test_m4_l3_con_campaña_activa_l6_true(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    d = md.diagnosticar_storage(tmp_path, _C, campaña_activa="campana_demo")
    assert d.clase is md.ClaseStorage.L3_LEGACY_SIN_META
    assert d.campaña_activa_legacy == "campana_demo"


def test_m4_campaña_activa_no_es_autoridad_de_target(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, "A")
    _fresca(tmp_path, "B")
    d = md.diagnosticar_storage(tmp_path, "A", campaña_activa="B")
    assert d.campana_id == "A"
    assert d.clase is md.ClaseStorage.L3_LEGACY_SIN_META
    assert d.campaña_activa_legacy == "B"


def test_m4_campaña_activa_no_rescata_selector_dangling(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id="inexistente"))
    d = md.diagnosticar_storage(tmp_path, _C, campaña_activa=_C)
    assert d.selector_estado is md.EstadoSelector.DANGLING
    assert d.clase is md.ClaseStorage.L3_LEGACY_SIN_META
    assert d.campaña_activa_legacy == _C


def test_m4_selector_current_mas_campaña_activa_conserva_ambos(tmp_path: Path) -> None:
    _fresca(tmp_path, "A")
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id="A"))
    d = md.diagnosticar_storage(tmp_path, "A", campaña_activa="otra")
    assert d.selector_estado is md.EstadoSelector.CURRENT
    assert d.campaña_activa_legacy == "otra"
