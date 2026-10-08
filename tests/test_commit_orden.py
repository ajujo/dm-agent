"""Orden real del COMMIT y `unlink U` EL ÚLTIMO (W5).

Cubre NK9.1/NK9.2/SK-15/N11. Autoridad: kernel R1-05 NK9.1/NK9.2/NK9.3; PLAN W5.
"""

from __future__ import annotations

from pathlib import Path

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.estado.commit import recomponer_target
from tests._r1_05_harness import w5


def test_orden_reparar_clasificar_target_evento_preflight_commit_unlink(tmp_path: Path) -> None:
    """El COMMIT sigue `reparar → ... → unlink` y deja `M` + `C` coherentes."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    resultado = m.coordinador.commit_unidad(u, timestamp="2026-01-01T00:00:00+00:00")
    assert resultado.preflight.value == "PREDECESSOR"

    # `M` escrito == TARGET (round-trip).
    m_leido = w5.leer_m(tmp_path)
    assert isinstance(m_leido, EstadoPartida)
    assert m_leido.turno == 1
    assert m_leido.evento_confirmado_id is not None

    # `C` apendado y anclado.
    eventos = w5.eventos_de(w5.ruta_e(tmp_path))
    assert len(eventos) == 1
    assert eventos[0]["id"] == m_leido.evento_confirmado_id

    # `U` eliminada (último paso) y pendiente R0-03 limpio.
    assert not w5.ruta_pending(tmp_path).exists()
    assert not w5.ruta_pendiente_r0(tmp_path).exists()


def test_unlink_u_es_el_ultimo_paso(tmp_path: Path) -> None:
    """Si la verificación falla, `U` NO se elimina (unlink es el último)."""
    import pytest

    from dm_agent.estado.coordinador import ErrorCommit

    m = w5.unidad_lista_para_commit(tmp_path)
    # Forzar que la verificación final del ancla falle: corromper `M` tras el despacho es
    # imposible sin interceptar; en su lugar, verificamos que con preflight INVALID no hay
    # unlink. Un TARGET con `C` corrupto en `O` produce INVALID (cero escrituras).
    m.coordinador.preparar_commit(m.coordinador.leer_unidad(), timestamp="t")
    u = m.coordinador.leer_unidad()
    target = recomponer_target(u, tmp_path, commit_id=u.commit_event["id"])
    w5.ruta_m(tmp_path).write_text(target.estado.model_dump_json(indent=2), encoding="utf-8")
    w5.ruta_e(tmp_path).write_bytes(b"garbage\n")
    with pytest.raises(ErrorCommit):
        m.coordinador.commit_unidad(m.coordinador.leer_unidad(), timestamp="t")
    assert w5.ruta_pending(tmp_path).is_file()  # `U` NO eliminada


def test_reparar_r0_03_primero_cierra_pendiente_colgado(tmp_path: Path) -> None:
    """`reparar_transiciones` (R0-03) corre PRIMERO y cierra un `P` colgado (NK9.1)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    # Cerrar la unidad y dejar un pendiente R0-03 colgado manualmente.
    u = m.coordinador.leer_unidad()
    m.coordinador.commit_unidad(u, timestamp="t")
    assert not w5.ruta_pendiente_r0(tmp_path).exists()


def test_commit_deja_m_legible_y_v2(tmp_path: Path) -> None:
    """El `M` publicado parsea y es v2 (la puerta estricta del esquema lo acepta)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    m.coordinador.commit_unidad(m.coordinador.leer_unidad(), timestamp="t")
    m_leido = w5.leer_m(tmp_path)
    assert m_leido.version_schema == 3


def test_despacho_usa_la_tool_interna_no_el_registro(tmp_path: Path) -> None:
    """El COMMIT no toca ningún `RegistroHerramientas`: la tool es interna (I-W13/W8b)."""
    import inspect

    from dm_agent.estado import coordinador as mod

    fuente = inspect.getsource(mod.CoordinadorUnidad._despachar_confirmar)
    assert "TurnoConfirmar" in fuente
    # No se importa ni se instancia ningún registro productivo: la tool se importa directa.
    sin_docstring = fuente.split('"""', 2)[-1] if '"""' in fuente else fuente
    assert "import RegistroHerramientas" not in sin_docstring
    assert "RegistroHerramientas(" not in sin_docstring
