"""W11 — aborto/reintento del bootstrap (NK13/NK11.3): CONTROL_BOOTSTRAP no es clean.

Un bootstrap interrumpido **no** se abandona: se recupera con
`recuperar_bootstrap_clase_a` (el testigo no se rompe a sí mismo) o se falla cerrado.
Nunca hay un segundo bootstrap ni un `unlink U` por aborto limpio.

Autoridad: kernel R1-05 NK11.3, NK13, NK14; PLAN W11 (`test_bootstrap_abort.py`).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.estado.aborto import aborto_limpio_permitido
from dm_agent.estado.clasificacion_storage import (
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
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

CAMPAÑA = "campana_abort"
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


def test_bootstrap_pendiente_no_es_clean_abort(tmp_path: Path) -> None:
    _campaña_fresca(tmp_path)
    co = _coordinador(tmp_path)
    sid = "sesion-abort00000000000000000000001"
    co.begin_unidad(
        "CONTROL_BOOTSTRAP",
        sesion_predecesora_id=None,
        sesion_objetivo_id=sid,
        llamador=Llamador.EXTERNO,
    )
    co.preparar_create(ruta=f"{SUBDIR_SESIONES}/{sid}.jsonl", id_esperado=sid, timestamp=TS)
    u = co.leer_unidad()
    # Aunque el target planificado esté ausente (NOT_APPLIED), el set cerrado de NK13
    # excluye CONTROL_BOOTSTRAP: no hay aborto limpio.
    assert aborto_limpio_permitido(u, tmp_path) is False


def test_bootstrap_interrumpido_se_recupera_no_se_abre_otro(tmp_path: Path) -> None:
    _campaña_fresca(tmp_path)
    co = _coordinador(tmp_path)
    sid = "sesion-abort00000000000000000000002"
    co.begin_unidad(
        "CONTROL_BOOTSTRAP",
        sesion_predecesora_id=None,
        sesion_objetivo_id=sid,
        llamador=Llamador.EXTERNO,
    )
    co.preparar_create(ruta=f"{SUBDIR_SESIONES}/{sid}.jsonl", id_esperado=sid, timestamp=TS)
    # Un segundo bootstrap fresh sobre la misma campaña no es admisible: hay U.
    from dm_agent.estado.coordinador import ErrorBootstrap

    with pytest.raises(ErrorBootstrap):
        bootstrap_clase_a(_coordinador(tmp_path), timestamp=TS)
    # El recovery converge sobre la MISMA unidad planificada.
    resultado = recuperar_bootstrap_clase_a(co, timestamp=TS)
    assert resultado.sesion_id == sid
    assert not co.ruta_pending.exists()
    m, _ = arranque.leer_m(tmp_path, CAMPAÑA)
    assert m is not None and m.sesion_id == sid


def test_rearranque_tras_bootstrap_es_admitido(tmp_path: Path) -> None:
    _campaña_fresca(tmp_path)
    bootstrap_clase_a(_coordinador(tmp_path), timestamp=TS)
    # Segundo arranque: no hay pending, no hay bootstrap, la campaña queda lista.
    admision = arranque.admitir_unidad(tmp_path, CAMPAÑA)
    assert admision.estado is EstadoAdmision.ADMITIDO
