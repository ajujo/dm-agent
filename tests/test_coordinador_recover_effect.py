"""RECOVER_EFFECT (NK6.1) — recuperación runtime de un efecto de la unidad (W4).

Algoritmo único: adjudicar PRIMERO contra el disco; `APPLIED` no re-ejecuta;
`UNDECIDABLE` fail-closed con cero escrituras; `NOT_APPLIED` ramifica por
`modo_replay`. La publicación `APPLIED` reutiliza **la misma** primitiva que el
camino normal (una sola autoridad).

Autoridad: kernel R1-05 NK6.1/NK6.2/NK6.3/NK8.3/NK8.3bis; PLAN W4.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.esquemas.unidad import TurnoPendiente, serializar_turno_pendiente
from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EstadoRecovery,
    ResultadoRecovery,
)
from tests._r1_05_harness import factories as f

CAMPAÑA = f.CAMPAÑA
SID = f.SID


def _bytes_pending(tmp_path: Path) -> bytes:
    return (tmp_path / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE).read_bytes()


def _escribir_u(tmp_path: Path, u: TurnoPendiente) -> None:
    """Fija la `U` de prueba en el disco (fixture: el test controla el state durable).

    Usa la serialización canónica W1b (`serializar_turno_pendiente`) para que el fichero
    sea un pending **real** (round-trip exacto), no un `model_dump_json` con claves de
    preparación nulas que el parser estricto rechaza.
    """
    import json

    ruta = tmp_path / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(serializar_turno_pendiente(u), ensure_ascii=False), encoding="utf-8")


def _preparar_storage(tmp_path: Path, *, ejecutor_replay=None) -> CoordinadorUnidad:
    (tmp_path / "campañas" / CAMPAÑA / "narrativa").mkdir(parents=True, exist_ok=True)
    (tmp_path / "campañas" / CAMPAÑA / "narrativa" / "entradas.jsonl").write_bytes(b"")
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)
    return CoordinadorUnidad(tmp_path, CAMPAÑA, ejecutor_replay=ejecutor_replay)


def _ejecutor_append_fisico(tmp_path: Path, artefacto: str):
    """Fake executor de replay: escribe EXACTAMENTE los bytes canónicos (W6 simulado)."""

    def ejecutar(efecto) -> None:
        payload = bytes.fromhex(efecto.replay_envelope.payload_destino or "")
        ruta = tmp_path / artefacto
        ruta.parent.mkdir(parents=True, exist_ok=True)
        existente = ruta.read_bytes() if ruta.exists() else b""
        if existente != payload:
            ruta.write_bytes(payload)

    return ejecutar


# --------------------------------------------------------------------------- #
# APPLIED: no re-ejecuta (idempotente)
# --------------------------------------------------------------------------- #


def test_recover_applied_no_reejecuta(tmp_path: Path) -> None:
    """Un efecto `APPLIED` (demostrado por el disco) no dispara replay ni escritura."""
    co = _preparar_storage(tmp_path)
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    segmento = b'{"tipo":"assistant","content":"ok"}\n'
    # El efecto físico YA está en disco: la prueba demuestra APPLIED.
    (tmp_path / artefacto).write_bytes(segmento)
    efecto = f.efecto_append(
        effect_seq=0, bytes_canonicos=segmento, offset_inicial=0, artefacto=artefacto
    )
    u = f.u_con_testigo_y_efecto(tipo_unidad="NORMAL", testigo=None, efecto=efecto)
    _escribir_u(tmp_path, u)
    resultado = co.recover_effect(u, 0)
    assert resultado.estado is EstadoRecovery.APPLIED
    assert resultado.escrituras == 1  # persistir APPLIED; CERO replay (sin segundo append)
    assert (tmp_path / artefacto).read_bytes() == segmento


# --------------------------------------------------------------------------- #
# UNDECIDABLE: fail-closed, cero escrituras
# --------------------------------------------------------------------------- #


def test_recover_undecidable_cero_escrituras(tmp_path: Path) -> None:
    """`UNDECIDABLE` ⇒ `RECOVERY_REQUIRED`, cero escrituras (NK6.1 paso 1)."""
    co = _preparar_storage(tmp_path)
    # Residuo con crecimiento físico ⇒ UNDECIDABLE (NK5.1 FORMA B).
    (tmp_path / "campañas" / CAMPAÑA / "narrativa" / "entradas.jsonl").write_bytes(b"zz")
    efecto = f.efecto_residuo(
        effect_seq=0, offset_inicial=0, artefacto=f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    )
    u = f.u_con_testigo_y_efecto(tipo_unidad="NORMAL", testigo=None, efecto=efecto)
    _escribir_u(tmp_path, u)
    antes = _bytes_pending(tmp_path)
    resultado = co.recover_effect(u, 0)
    assert resultado.estado is EstadoRecovery.RECOVERY_REQUIRED
    assert resultado.escrituras == 0
    assert _bytes_pending(tmp_path) == antes


# --------------------------------------------------------------------------- #
# NOT_APPLIED replayable: replay + re-adjudicación
# --------------------------------------------------------------------------- #


def test_recover_not_applied_replayable_replaya_y_publica(tmp_path: Path) -> None:
    """`NOT_APPLIED` replayable ⇒ replay orquestado + publicación APPLIED (NK6.1 paso 2a-2b)."""
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    co = _preparar_storage(tmp_path, ejecutor_replay=_ejecutor_append_fisico(tmp_path, artefacto))
    segmento = b'{"x":1}\n'
    efecto = f.efecto_append(
        effect_seq=0, bytes_canonicos=segmento, offset_inicial=0, artefacto=artefacto
    )
    u = f.u_con_testigo_y_efecto(tipo_unidad="NORMAL", testigo=None, efecto=efecto)
    _escribir_u(tmp_path, u)
    resultado = co.recover_effect(u, 0)
    assert resultado.estado is EstadoRecovery.APPLIED
    # El ejecutor escribió EXACTAMENTE los bytes canónicos.
    ruta_abs = tmp_path / artefacto
    assert ruta_abs.read_bytes() == segmento
    # Y `U` quedó con `APPLIED` durable.
    publicado = json.loads(_bytes_pending(tmp_path))
    assert publicado["operaciones"][0]["efecto"]["estado"] == "APPLIED"


def test_recover_replayable_sin_ejecutor_fail_closed(tmp_path: Path) -> None:
    """Sin ejecutor conectado, un replay necesario es fail-closed (NK6.1): no hay no-op."""
    from dm_agent.estado.coordinador import ErrorProgramacionUnidad

    co = _preparar_storage(tmp_path)  # sin ejecutor
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    efecto = f.efecto_append(
        effect_seq=0, bytes_canonicos=b'{"x":1}\n', offset_inicial=0, artefacto=artefacto
    )
    u = f.u_con_testigo_y_efecto(tipo_unidad="NORMAL", testigo=None, efecto=efecto)
    _escribir_u(tmp_path, u)
    antes = _bytes_pending(tmp_path)
    with pytest.raises(ErrorProgramacionUnidad):
        co.recover_effect(u, 0)
    assert _bytes_pending(tmp_path) == antes  # cero escrituras de U
    assert (tmp_path / artefacto).read_bytes() == b""  # cero efecto físico simulado


def test_recover_replaya_exactamente_sin_reejecutar_si_ya_esta(tmp_path: Path) -> None:
    """Tras el replay, una segunda recuperación NO vuelve a escribir (idempotente)."""
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    llamadas = {"n": 0}

    def ejecutor(efecto) -> None:
        llamadas["n"] += 1
        _ejecutor_append_fisico(tmp_path, artefacto)(efecto)

    co = _preparar_storage(tmp_path, ejecutor_replay=ejecutor)
    segmento = b'{"x":1}\n'
    efecto = f.efecto_append(
        effect_seq=0, bytes_canonicos=segmento, offset_inicial=0, artefacto=artefacto
    )
    u = f.u_con_testigo_y_efecto(tipo_unidad="NORMAL", testigo=None, efecto=efecto)
    _escribir_u(tmp_path, u)
    co.recover_effect(u, 0)
    assert llamadas["n"] == 1
    u2 = TurnoPendiente.model_validate_json(_bytes_pending(tmp_path).decode())
    antes = (tmp_path / artefacto).read_bytes()
    resultado = co.recover_effect(u2, 0)
    assert resultado.estado is EstadoRecovery.APPLIED
    assert (tmp_path / artefacto).read_bytes() == antes  # cero segundo replay
    assert llamadas["n"] == 1  # el ejecutor NO se invocó de nuevo


# --------------------------------------------------------------------------- #
# NOT_APPLIED residuo: clean-abort o RECOVERY_REQUIRED
# --------------------------------------------------------------------------- #


def test_recover_residuo_not_applied_aborta_limpio_si_elegible(tmp_path: Path) -> None:
    """Residuo `NOT_APPLIED` + elegible ⇒ aborto limpio (unlink U)."""
    co = _preparar_storage(tmp_path)
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    # Testigo capturado del disco actual (sin el pending, que es protocolo).
    from dm_agent.estado.testigo import inventario_productivo

    testigo = f.testigo_minimo_desde_inventario(
        tipo_unidad="TOOL",
        campaña_id=CAMPAÑA,
        inventario=list(inventario_productivo(tmp_path, scope=CAMPAÑA).values()),
    )
    efecto = f.efecto_residuo(effect_seq=0, offset_inicial=0, artefacto=artefacto)
    u = f.u_con_testigo_y_efecto(tipo_unidad="TOOL", testigo=testigo, efecto=efecto)
    _escribir_u(tmp_path, u)
    resultado = co.recover_effect(u, 0)
    assert resultado.estado is EstadoRecovery.CLEAN_ABORT
    assert not (tmp_path / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE).exists()


def test_recover_residuo_not_applied_no_elegible_recovery_required(tmp_path: Path) -> None:
    """Residuo `NOT_APPLIED` NO elegible ⇒ `RECOVERY_REQUIRED`, cero escrituras."""
    co = _preparar_storage(tmp_path)
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    efecto = f.efecto_residuo(effect_seq=0, offset_inicial=0, artefacto=artefacto)
    # `NORMAL` no es elegible para clean-abort.
    u = f.u_con_testigo_y_efecto(tipo_unidad="NORMAL", testigo=None, efecto=efecto)
    _escribir_u(tmp_path, u)
    antes = _bytes_pending(tmp_path)
    resultado = co.recover_effect(u, 0)
    assert resultado.estado is EstadoRecovery.RECOVERY_REQUIRED
    assert resultado.escrituras == 0
    assert _bytes_pending(tmp_path) == antes


def test_recover_residuo_undecidable_nunca_clean(tmp_path: Path) -> None:
    """Residuo UNDECIDABLE ⇒ NO clean, `RECOVERY_REQUIRED` (NK5.1 regla 2)."""
    co = _preparar_storage(tmp_path)
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    (tmp_path / artefacto).write_bytes(b"crecido")
    from dm_agent.estado.testigo import inventario_productivo

    testigo = f.testigo_minimo_desde_inventario(
        tipo_unidad="TOOL",
        campaña_id=CAMPAÑA,
        inventario=list(inventario_productivo(tmp_path, scope=CAMPAÑA).values()),
    )
    efecto = f.efecto_residuo(effect_seq=0, offset_inicial=0, artefacto=artefacto)
    u = f.u_con_testigo_y_efecto(tipo_unidad="TOOL", testigo=testigo, efecto=efecto)
    _escribir_u(tmp_path, u)
    resultado = co.recover_effect(u, 0)
    assert resultado.estado is EstadoRecovery.RECOVERY_REQUIRED
    assert resultado.escrituras == 0


# --------------------------------------------------------------------------- #
# Contrato del resultado
# --------------------------------------------------------------------------- #


def test_resultado_recovery_expone_estado_y_escrituras() -> None:
    """`ResultadoRecovery` nombra el desenlace y el número de escrituras durables."""
    r = ResultadoRecovery(EstadoRecovery.RECOVERY_REQUIRED, 0, "motivo")
    assert r.estado is EstadoRecovery.RECOVERY_REQUIRED
    assert r.escrituras == 0
    assert r.motivo


# --------------------------------------------------------------------------- #
# Fail-closed: ni UNDECIDABLE ni CORRUPTION mutan ni degradan
# --------------------------------------------------------------------------- #


def test_undecidable_no_muta_a_aplicado(tmp_path: Path) -> None:
    """`UNDECIDABLE` (residuo con crecimiento) no se publica como `APPLIED` (NK5.1)."""
    co = _preparar_storage(tmp_path)
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    (tmp_path / artefacto).write_bytes(b"crecido")
    from dm_agent.estado.testigo import inventario_productivo

    testigo = f.testigo_minimo_desde_inventario(
        tipo_unidad="TOOL",
        campaña_id=CAMPAÑA,
        inventario=list(inventario_productivo(tmp_path, scope=CAMPAÑA).values()),
    )
    efecto = f.efecto_residuo(effect_seq=0, offset_inicial=0, artefacto=artefacto)
    u = f.u_con_testigo_y_efecto(tipo_unidad="TOOL", testigo=testigo, efecto=efecto)
    _escribir_u(tmp_path, u)
    resultado = co.recover_effect(u, 0)
    assert resultado.estado is EstadoRecovery.RECOVERY_REQUIRED
    publicado = json.loads(_bytes_pending(tmp_path))
    assert publicado["operaciones"][0]["efecto"]["estado"] != "APPLIED"


def test_corruption_no_degrada_a_not_applied(tmp_path: Path) -> None:
    """Un append truncado (`size < offset_inicial`) es `RECOVERY_REQUIRED`, no replay."""
    co = _preparar_storage(tmp_path)
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    efecto = f.efecto_append(
        effect_seq=0, bytes_canonicos=b'{"x":1}\n', offset_inicial=5, artefacto=artefacto
    )
    u = f.u_con_testigo_y_efecto(tipo_unidad="NORMAL", testigo=None, efecto=efecto)
    _escribir_u(tmp_path, u)
    (tmp_path / artefacto).write_bytes(b"ab")  # size < offset_inicial ⇒ CORRUPTION
    antes = (tmp_path / artefacto).read_bytes()
    resultado = co.recover_effect(u, 0)
    assert resultado.estado is EstadoRecovery.RECOVERY_REQUIRED
    assert resultado.escrituras == 0
    # Cero segunda escritura: el artefacto corrupto queda intocado.
    assert (tmp_path / artefacto).read_bytes() == antes
