"""W11 — bootstrap `CONTROL_BOOTSTRAP CLASE-A` (NK11.3) y su recuperación.

Autoridad: kernel R1-05 NK11.3, NK12.3, NK13, NK14; PLAN W11.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.estado.aborto import aborto_limpio_permitido
from dm_agent.estado.clasificacion_storage import (
    FICHERO_ESTADO,
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
    es_storage_nuevo_bootstrapeable,
)
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    Llamador,
    bootstrap_clase_a,
    recuperar_bootstrap_clase_a,
)
from dm_agent.nucleo import arranque
from dm_agent.nucleo.arranque import EstadoAdmision
from tests._r1_05_harness.factories import u_bootstrap

CAMPAÑA = "campana_boot"
TS = "2026-01-01T00:00:00+00:00"


def _campaña_fresca(raiz: Path, campaña_id: str = CAMPAÑA) -> None:
    dir_campaña = raiz / SUBDIR_CAMPAÑAS / campaña_id
    (dir_campaña / "fichas").mkdir(parents=True)
    (dir_campaña / "narrativa").mkdir(parents=True)
    (dir_campaña / "meta.json").write_text(
        json.dumps({"id": campaña_id, "nombre": campaña_id}), encoding="utf-8"
    )


def _coordinador(raiz: Path, campaña_id: str = CAMPAÑA) -> CoordinadorUnidad:
    return CoordinadorUnidad(raiz, campaña_id, ejecutor_replay=EjecutorReplayReal(raiz, campaña_id))


def _sesiones(raiz: Path) -> list[str]:
    dir_sesiones = raiz / SUBDIR_SESIONES
    if not dir_sesiones.is_dir():
        return []
    return sorted(p.name for p in dir_sesiones.iterdir() if p.suffix == ".jsonl")


def test_fresh_es_clase_a_y_bootstrapea(tmp_path: Path) -> None:
    _campaña_fresca(tmp_path)
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is True
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.BOOTSTRAP_REQUERIDO

    resultado = bootstrap_clase_a(_coordinador(tmp_path), timestamp=TS)
    # La sesión creada es la planificada y `M` la activa; `U` se limpió.
    assert (tmp_path / SUBDIR_SESIONES / f"{resultado.sesion_id}.jsonl").is_file()
    m, _ = arranque.leer_m(tmp_path, CAMPAÑA)
    assert m is not None and m.sesion_id == resultado.sesion_id
    assert not (tmp_path / SUBDIR_CAMPAÑAS / CAMPAÑA / "turno_pendiente.json").exists()
    assert arranque.admitir_unidad(tmp_path, CAMPAÑA).estado is EstadoAdmision.ADMITIDO


def test_bootstrap_retry_idempotente(tmp_path: Path) -> None:
    _campaña_fresca(tmp_path)
    primero = bootstrap_clase_a(_coordinador(tmp_path), timestamp=TS)
    sesiones_tras_primero = _sesiones(tmp_path)
    # Un segundo arranque sobre el disco ya convergido no crea nada.
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.ADMITIDO
    assert _sesiones(tmp_path) == sesiones_tras_primero
    m, _ = arranque.leer_m(tmp_path, CAMPAÑA)
    assert m is not None and m.sesion_id == primero.sesion_id


def test_recuperar_bootstrap_crea_sesion_una_vez(tmp_path: Path) -> None:
    """Crash tras el BEGIN+INTENT (target ausente): el recovery crea la sesión una vez."""
    _campaña_fresca(tmp_path)
    co = _coordinador(tmp_path)
    sid = "sesion-crash000000000000000000000001"
    co.begin_unidad(
        "CONTROL_BOOTSTRAP",
        sesion_predecesora_id=None,
        sesion_objetivo_id=sid,
        llamador=Llamador.EXTERNO,
    )
    co.preparar_create(ruta=f"{SUBDIR_SESIONES}/{sid}.jsonl", id_esperado=sid, timestamp=TS)
    assert not (tmp_path / SUBDIR_SESIONES / f"{sid}.jsonl").exists()

    resultado = recuperar_bootstrap_clase_a(co, timestamp=TS)
    assert resultado.sesion_id == sid
    assert resultado.modo == "recuperado"
    assert _sesiones(tmp_path) == [f"{sid}.jsonl"]
    m, _ = arranque.leer_m(tmp_path, CAMPAÑA)
    assert m is not None and m.sesion_id == sid


def test_recuperar_bootstrap_aplicado_no_recrea(tmp_path: Path) -> None:
    """Crash tras el efecto físico exacto pero antes de publicar APPLIED."""
    from dm_agent.persistencia.sesion import _bytes_apertura

    _campaña_fresca(tmp_path)
    co = _coordinador(tmp_path)
    sid = "sesion-crash000000000000000000000002"
    co.begin_unidad(
        "CONTROL_BOOTSTRAP",
        sesion_predecesora_id=None,
        sesion_objetivo_id=sid,
        llamador=Llamador.EXTERNO,
    )
    preparado = co.preparar_create(
        ruta=f"{SUBDIR_SESIONES}/{sid}.jsonl", id_esperado=sid, timestamp=TS
    )
    # Efecto físico EXACTO ya escrito, `U` todavía en INTENT.
    (tmp_path / SUBDIR_SESIONES).mkdir(parents=True, exist_ok=True)
    cabecera = _bytes_apertura(CAMPAÑA, TS)
    (tmp_path / SUBDIR_SESIONES / f"{sid}.jsonl").write_bytes(cabecera)
    assert preparado is not None

    resultado = recuperar_bootstrap_clase_a(co, timestamp=TS)
    assert resultado.sesion_id == sid
    assert _sesiones(tmp_path) == [f"{sid}.jsonl"]


def test_recuperar_bootstrap_divergente_fail_closed(tmp_path: Path) -> None:
    _campaña_fresca(tmp_path)
    co = _coordinador(tmp_path)
    sid = "sesion-crash000000000000000000000003"
    co.begin_unidad(
        "CONTROL_BOOTSTRAP",
        sesion_predecesora_id=None,
        sesion_objetivo_id=sid,
        llamador=Llamador.EXTERNO,
    )
    co.preparar_create(ruta=f"{SUBDIR_SESIONES}/{sid}.jsonl", id_esperado=sid, timestamp=TS)
    # Divergente: contenido ajeno en la ruta planificada.
    (tmp_path / SUBDIR_SESIONES).mkdir(parents=True, exist_ok=True)
    (tmp_path / SUBDIR_SESIONES / f"{sid}.jsonl").write_bytes(b"otra cosa\n")
    from dm_agent.estado.coordinador import ErrorBootstrap

    with pytest.raises(ErrorBootstrap):
        recuperar_bootstrap_clase_a(co, timestamp=TS)
    # Ninguna escritura de dominio: `M` sigue ausente y `U` sigue presente.
    assert not (tmp_path / SUBDIR_CAMPAÑAS / CAMPAÑA / FICHERO_ESTADO).exists()
    assert co.ruta_pending.exists()


def test_clase_b_no_bootstrapea(tmp_path: Path) -> None:
    dir_campaña = tmp_path / SUBDIR_CAMPAÑAS / CAMPAÑA
    (dir_campaña / "fichas").mkdir(parents=True)
    (dir_campaña / "fichas" / "pj:x.json").write_text("{}", encoding="utf-8")
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.DELEGADO_R1_06


def test_control_bootstrap_no_es_clean_abortable(tmp_path: Path) -> None:
    u = u_bootstrap()
    assert aborto_limpio_permitido(u, tmp_path) is False


def test_bootstrap_por_campana_otra_sesion_no_bloquea(tmp_path: Path) -> None:
    # Campaña A bootstrapeada (su sesión lleva cabecera de A).
    _campaña_fresca(tmp_path, "campana_A")
    bootstrap_clase_a(_coordinador(tmp_path, "campana_A"), timestamp=TS)
    # Campaña B fresca: la sesión de A no bloquea el bootstrap de B (P6′, NK12.3).
    _campaña_fresca(tmp_path, "campana_B")
    admision = arranque.admitir_unidad(tmp_path, "campana_B")
    assert admision.estado is EstadoAdmision.BOOTSTRAP_REQUERIDO
