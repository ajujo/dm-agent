"""Crash/recovery de la ejecución de planes de tool calls (W7) — in-process.

Reutiliza el patrón de W6 (`writer aplica y lanza`) sobre el camino de ejecución del
plan: un efecto físico escrito sin publicación `APPLIED` se recupera sin repetir; un
efecto `INTENT` sin efecto físico se replaya; el resultado se persiste desde el plan.

Autoridad: kernel R1-05 NK6.1/NK6.2/NK7.3/NK4.7-bis; PLAN §W7 (`test_tool_plan_crash`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.estado.coordinador import EstadoRecovery
from dm_agent.estado.planificacion import LlamadaLLM, PlanInvocacion, construir_llm_tool_batch
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
SID = w6.SID
TS = w6.TIMESTAMP


def _setup(tmp_path: Path):
    w6.montar_campaña(tmp_path)
    return w6.abrir(tmp_path)


def _plan() -> PlanInvocacion:
    return PlanInvocacion(
        tool="demo.tool",
        args_canonicos={"x": 1},
        ok=True,
        tool_result_canonico={"r": 1},
        timestamp=TS,
        entradas_n=(crear_entrada(CAMPAÑA, "nota", "n", id="n1", timestamp=TS, sesion_id=SID),),
    )


def _preparar_plan(co):
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="r0",
        llamadas=[LlamadaLLM("demo.tool", {"x": 1})],
    )
    u = co.publicar_tool_batch(batch)
    inv = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv, _plan())
    return inv


def _aplicar_y_lanzar(monkeypatch, objetivo, nombre: str) -> None:
    original = getattr(objetivo, nombre)

    def envuelto(self, *args, **kwargs):
        original(self, *args, **kwargs)
        raise RuntimeError("writer aplica y luego lanza (W7)")

    monkeypatch.setattr(objetivo, nombre, envuelto)


def test_tool_call_aplica_y_lanza_recovery_no_duplica(tmp_path: Path, monkeypatch) -> None:
    """`S.tool_call` físico sin `APPLIED` ⇒ recovery da `APPLIED` sin duplicar el append."""
    from dm_agent.persistencia.sesion import Sesion

    co = _setup(tmp_path)
    inv = _preparar_plan(co)
    plan = co.leer_unidad().tool_plans[0]
    _aplicar_y_lanzar(monkeypatch, Sesion, "escribir_bytes_exactos")
    with pytest.raises(RuntimeError):
        co.ejecutar_invocacion(inv)
    fisico = w6.ruta_s(tmp_path).read_bytes()
    assert fisico.count(b"tool_call") == 1
    monkeypatch.undo()
    resultado = co.recover_effect(co.leer_unidad(), plan.append_tool_call.effect_seq)
    assert resultado.estado is EstadoRecovery.APPLIED
    assert w6.ruta_s(tmp_path).read_bytes().count(b"tool_call") == 1


def test_dominio_aplica_y_lanza_recovery_no_duplica(tmp_path: Path, monkeypatch) -> None:
    """`N` físico sin `APPLIED` ⇒ recovery da `APPLIED` sin duplicar la entrada."""
    from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

    co = _setup(tmp_path)
    inv = _preparar_plan(co)
    _aplicar_y_lanzar(monkeypatch, GestorMemoriaNarrativa, "escribir_bytes_entrada")
    with pytest.raises(RuntimeError):
        co.ejecutar_invocacion(inv)
    fisico = w6.ruta_n(tmp_path).read_bytes()
    assert fisico.count(b'"n"') == 1
    monkeypatch.undo()
    # Reanudar completa: dominio APPLIED sin repetir + resultado desde el plan.
    co.reanudar_invocaciones()
    assert w6.ruta_n(tmp_path).read_bytes() == fisico
    assert w6.ruta_s(tmp_path).read_bytes().count(b"tool_result") == 1


def test_reanudar_tras_crash_completa_la_invocacion(tmp_path: Path, monkeypatch) -> None:
    """`reanudar_invocaciones` recupera tool_call + dominio y persiste el resultado."""
    from dm_agent.persistencia.sesion import Sesion

    co = _setup(tmp_path)
    inv = _preparar_plan(co)
    _aplicar_y_lanzar(monkeypatch, Sesion, "escribir_bytes_exactos")
    with pytest.raises(RuntimeError):
        co.ejecutar_invocacion(inv)
    monkeypatch.undo()
    final = co.reanudar_invocaciones()
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b"tool_call") == 1
    assert s.count(b"tool_result") == 1
    assert w6.ruta_n(tmp_path).read_bytes().count(b'"n"') == 1
    efectos = [o.efecto for o in final.operaciones if o.efecto] + [
        x.efecto for x in final.suboperaciones
    ]
    assert all(str(e.estado) == "APPLIED" for e in efectos)


def test_ejecutar_invocacion_doble_no_duplica(tmp_path: Path) -> None:
    """Re-ejecutar una invocación completa es idempotente: 0 bytes nuevos (F-W7-01)."""
    co = _setup(tmp_path)
    inv = _preparar_plan(co)
    co.ejecutar_invocacion(inv)
    s1 = w6.ruta_s(tmp_path).read_bytes()
    n1 = w6.ruta_n(tmp_path).read_bytes()
    # Segunda ejecución: re-adjudica APPLIED y NO vuelve a escribir.
    final = co.ejecutar_invocacion(inv)
    assert w6.ruta_s(tmp_path).read_bytes() == s1
    assert w6.ruta_n(tmp_path).read_bytes() == n1
    assert s1.count(b"tool_call") == 1
    assert s1.count(b"tool_result") == 1
    assert n1.count(b'"n"') == 1
    efectos = [o.efecto for o in final.operaciones if o.efecto] + [
        x.efecto for x in final.suboperaciones
    ]
    assert all(str(e.estado) == "APPLIED" for e in efectos)


def test_ejecutar_invocacion_tras_crash_parcial_no_duplica(tmp_path: Path) -> None:
    """Crash con tool_call+dominio APPLIED y result pendiente: retry no duplica (F-W7-01)."""
    co = _setup(tmp_path)
    inv = _preparar_plan(co)
    plan = co.leer_unidad().tool_plans[0]
    co._producir_por_seq(plan.append_tool_call.effect_seq)
    co._producir_por_seq(plan.efectos_previstos[0])
    s_mid = w6.ruta_s(tmp_path).read_bytes()
    n_mid = w6.ruta_n(tmp_path).read_bytes()
    assert b"tool_result" not in s_mid
    # Retry por el camino normal: materializa sólo el resultado pendiente.
    final = co.ejecutar_invocacion(inv)
    s_fin = w6.ruta_s(tmp_path).read_bytes()
    assert s_fin.count(b"tool_call") == 1  # sin duplicar el tool_call ya APPLIED
    assert s_fin.count(b"tool_result") == 1  # el resultado pendiente, una sola vez
    assert w6.ruta_n(tmp_path).read_bytes() == n_mid  # sin duplicar el dominio
    efectos = [o.efecto for o in final.operaciones if o.efecto] + [
        x.efecto for x in final.suboperaciones
    ]
    assert all(str(e.estado) == "APPLIED" for e in efectos)
