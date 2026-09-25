"""Gate de completitud, frontera==fold y CLASE-A→CLASE-B del COMMIT (W5).

Cubre NK6.4 (A/B separadas), NK9.3 (una escritura CLASE-A→CLASE-B), NK7.4 (frontera
== fold) y las tres claves inseparables de R1-05-K1.3. Autoridad: kernel R1-05
NK6.4/NK9.2/NK9.3/NK7.4; PLAN W5.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.esquemas.unidad import FaseEjecucion
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.commit import ErrorPrepareIlegal, gate_completitud
from dm_agent.estado.fronteras import frontier_objetivo_esperado
from tests._r1_05_harness import w5


def test_prepare_legal_cuando_fase_completa_y_todos_applied(tmp_path: Path) -> None:
    """Una unidad con fase COMPLETA y todos APPLIED prepara el commit."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    legal, motivo = gate_completitud(u)
    assert legal, motivo
    nuevo = m.coordinador.preparar_commit(u, timestamp="2026-01-01T00:00:00+00:00")
    assert w5.ruta_pending(tmp_path).is_file()  # CLASE-B publicada
    assert nuevo.commit_event is not None
    assert nuevo.commit_target_sha256 is not None
    assert nuevo.commit_event_orden is not None


def test_fase_no_completa_no_hay_prepare(tmp_path: Path) -> None:
    """(A) es DURA e independiente: fase != COMPLETA ⇒ NO PREPARE aunque todo esté APPLIED."""
    m = w5.unidad_lista_para_commit(tmp_path)
    base = m.coordinador.leer_unidad()
    nuevo = base.model_copy(deep=True)
    nuevo.fase_ejecucion = FaseEjecucion.PRODUCIENDO  # no terminal
    m.coordinador._publicar_unidad(nuevo, base_esperada=base)
    u = m.coordinador.leer_unidad()
    legal, motivo = gate_completitud(u)
    assert not legal
    assert "COMPLETA" in motivo
    with pytest.raises(ErrorPrepareIlegal):
        m.coordinador.preparar_commit(u, timestamp="t")
    # Cero escrituras de `M`/`C`: el pending sigue CLASE-A.
    assert "commit_event" not in u.model_fields_set


def test_efecto_no_aplicado_no_hay_prepare(tmp_path: Path) -> None:
    """(B): un efecto no-APPLIED (con fase COMPLETA) bloquea el PREPARE."""
    m = w5.unidad_lista_para_commit(tmp_path)
    base = m.coordinador.leer_unidad()
    nuevo = base.model_copy(deep=True)
    for dueno in list(nuevo.operaciones) + list(nuevo.suboperaciones):
        if dueno.efecto is not None:
            dueno.efecto.estado = Clasificacion.NOT_APPLIED.value  # type: ignore[assignment]
    m.coordinador._publicar_unidad(nuevo, base_esperada=base)
    u = m.coordinador.leer_unidad()
    legal, motivo = gate_completitud(u)
    assert not legal
    assert "APPLIED" in motivo


def test_frontera_objetivo_igual_al_fold(tmp_path: Path) -> None:
    """`U.sesion_objetivo_frontier == frontier_objetivo_esperado(U)` (N20/NK7.4)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    fold = frontier_objetivo_esperado(u)
    assert fold is not None
    assert u.sesion_objetivo_frontier is not None
    assert u.sesion_objetivo_frontier.byte_offset == fold.byte_offset
    assert u.sesion_objetivo_frontier.prefix_sha256 == fold.prefix_sha256


def test_prepare_es_una_sola_escritura_clase_a_a_b(tmp_path: Path) -> None:
    """CLASE-A → CLASE-B es UNA escritura: las tres claves aparecen juntas."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    assert all(
        clave not in u.model_fields_set for clave in ("commit_event", "commit_target_sha256")
    )
    nuevo = m.coordinador.preparar_commit(u, timestamp="t")
    assert nuevo.commit_event is not None
    assert nuevo.commit_event_orden == 0  # sin subops => 0 (NK1.4)
    # Round-trip: persistido y releído, las tres claves siguen presentes.
    releido = m.coordinador.leer_unidad()
    assert releido.commit_event == nuevo.commit_event
    assert releido.commit_target_sha256 == nuevo.commit_target_sha256


def test_commit_event_id_es_determinista_uuid5(tmp_path: Path) -> None:
    """El `id` del commit es la fórmula UUID5 de `(campaña, tx)` (NK1.10)."""
    from dm_agent.nucleo.identidad import commit_event_id

    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    nuevo = m.coordinador.preparar_commit(u, timestamp="t")
    assert nuevo.commit_event is not None
    esperado = commit_event_id(w5.CAMPAÑA, u.turno_tx_id)
    assert nuevo.commit_event["id"] == esperado
