"""`turno.confirmar` existe como función interna pero NO está registrada (W5/I-W13).

Autoridad: kernel R1-05 NK11.8/I-W13; PLAN W5 (`tests/test_turno_confirmar_no_expuesta.py`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.herramientas.registro import (
    HerramientaNoRegistrada,
    RegistroHerramientas,
)
from dm_agent.herramientas.turno import TurnoConfirmar
from tests._r1_05_harness import w5


def test_tool_existe_e_instancia(tmp_path: Path) -> None:
    """La tool `turno.confirmar` existe, es instanciable e invocable programáticamente."""
    tool = TurnoConfirmar.desde_raiz(tmp_path)
    assert tool.nombre == "turno.confirmar"
    assert tool.capacidad == "INTERNAL"
    assert callable(tool.ejecutar)


def test_tool_no_esta_en_registro_productivo(tmp_path: Path) -> None:
    """La tool NO se registra en un `RegistroHerramientas` productivo (I-W13)."""
    registro = RegistroHerramientas()
    assert "turno.confirmar" not in registro
    with pytest.raises(HerramientaNoRegistrada):
        registro.nombre_api_a_interno("turno_confirmar")
    with pytest.raises(HerramientaNoRegistrada):
        registro.obtener("turno.confirmar")


def test_esquemas_disponibles_no_incluye_turno_confirmar(tmp_path: Path) -> None:
    """`esquemas_disponibles` no expone `turno.confirmar` al LLM."""
    registro = RegistroHerramientas()
    nombres = {e["function"]["name"] for e in registro.esquemas_disponibles(None)}
    assert "turno_confirmar" not in nombres


def test_coordinador_usa_la_tool_por_import_directo(tmp_path: Path) -> None:
    """El coordinador llama la tool por import/instancia, no vía el registro."""
    m = w5.unidad_lista_para_commit(tmp_path)
    resultado = m.coordinador.commit_unidad(
        m.coordinador.leer_unidad(), timestamp="2026-01-01T00:00:00+00:00"
    )
    assert resultado.despachos == 1  # la vía programática interna funcionó
    assert w5.leer_m(tmp_path).evento_confirmado_id is not None


def test_tool_delega_en_el_conmutador_con_evento(tmp_path: Path) -> None:
    """La tool delega en el conmutador con ≥1 evento; sin evento, `ok=False`."""
    m = w5.unidad_lista_para_commit(tmp_path)
    m.coordinador.preparar_commit(m.coordinador.leer_unidad(), timestamp="t")
    u = m.coordinador.leer_unidad()
    tool = TurnoConfirmar(m.coordinador._transiciones())
    from dm_agent.esquemas.estado import EstadoPartida
    from dm_agent.estado.commit import recomponer_target

    target = recomponer_target(u, tmp_path, commit_id=u.commit_event["id"]).estado
    assert isinstance(target, EstadoPartida)
    res = tool.ejecutar(
        None,
        campaña_id=w5.CAMPAÑA,
        target=target,
        eventos=[],  # cero eventos ⇒ rechazo
        tipo_unidad="NORMAL",
        turno_tx_id=u.turno_tx_id,
    )
    assert res.ok is False
    assert any("evento" in e for e in res.errores)


def test_capacidad_es_informativa_no_gate_en_w5(tmp_path: Path) -> None:
    """En W5 la capacidad es informativa (el gate ejecutable llega en W8b)."""
    tool = TurnoConfirmar.desde_raiz(tmp_path)
    # No existe aún un gate de capacidad en `base.py` (W8b); la tool es inalcanzable por
    # no estar registrada, no por un gate. Comprobamos que se puede invocar directamente.
    assert tool.disponible(None) == (True, "")


def test_begin_unidad_no_registra_herramientas(tmp_path: Path) -> None:
    """Abrir una unidad no registra la tool en ningún registro (no hay integración W9)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    del m
    registro = RegistroHerramientas()
    assert len(registro) == 0
