"""`turno.confirmar` está registrada INTERNAL y NO es alcanzable externamente (I-W13).

Autoridad: kernel R1-05 NK11.1/NK11.8/I-W13; PLAN W5 y §W8b
(`tests/test_turno_confirmar_no_expuesta.py`). W5 la introdujo como función interna; W8b la
registra **productivamente** con capacidad `INTERNAL` y el gate ya en vigor: invisible en
`esquemas_disponibles`, rechazada por `dispatch_api` externo y resoluble por la seam interna.
Su USO programático desde el bucle es W9.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.transicion import GestorTransiciones
from dm_agent.herramientas.registro import (
    HerramientaNoAccesible,
    HerramientaNoRegistrada,
    RegistroHerramientas,
)
from dm_agent.herramientas.turno import TurnoConfirmar
from dm_agent.nucleo.bucle import _crear_registro
from tests._r1_05_harness import w5


def _registro_productivo(tmp_path: Path) -> RegistroHerramientas:
    """Registro real del bucle (`_crear_registro`) con su conmutador cableado."""
    gestor = GestorEstado(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    transiciones = GestorTransiciones(gestor, eventos)
    gestor.cablear(transiciones)
    return _crear_registro(
        gestor,
        eventos,
        MagicMock(),  # memoria_narrativa
        MagicMock(),  # resumidor
        MagicMock(),  # cierre
        tmp_path / "sesiones",
        MagicMock(),  # entidades_narrativas
        MagicMock(),  # combate
        transiciones=transiciones,
    )


def test_tool_existe_e_instancia(tmp_path: Path) -> None:
    """La tool `turno.confirmar` existe, es instanciable e invocable programáticamente."""
    tool = TurnoConfirmar.desde_raiz(tmp_path)
    assert tool.nombre == "turno.confirmar"
    assert tool.capacidad == "INTERNAL"
    assert callable(tool.ejecutar)


def test_turno_confirmar_esta_en_el_registro_productivo(tmp_path: Path) -> None:
    """W8b la registra en el registro real del bucle, con capacidad INTERNAL."""
    registro = _registro_productivo(tmp_path)
    assert "turno.confirmar" in registro
    assert registro.obtener("turno.confirmar").capacidad == "INTERNAL"
    assert registro.resolver("turno_confirmar").nombre == "turno.confirmar"


def test_registro_productivo_no_expone_turno_confirmar(tmp_path: Path) -> None:
    """El vocabulario externo del registro real la omite (NK11.1/NK11.8)."""
    registro = _registro_productivo(tmp_path)
    nombres = {e["function"]["name"] for e in registro.esquemas_disponibles(None)}
    assert "turno_confirmar" not in nombres


def test_registro_productivo_rechaza_turno_confirmar_externo(tmp_path: Path) -> None:
    """`dispatch_api` externo la rechaza antes de ejecutar (0 escrituras)."""
    registro = _registro_productivo(tmp_path)
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("turno_confirmar", None)
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("turno.confirmar", None)


def test_turno_confirmar_resoluble_por_seam_interna(tmp_path: Path) -> None:
    """La seam programática INTERNAL la resuelve sin exponerla externamente."""
    registro = _registro_productivo(tmp_path)
    # Resuelve por ambos vocabularios y su capacidad es INTERNAL.
    assert registro.resolver("turno_confirmar").capacidad == "INTERNAL"
    # `dispatch_interno` no la rechaza por capacidad; la falta de args la rechaza el schema.
    resultado = registro.dispatch_interno("turno_confirmar", None)
    assert resultado.ok is False
    assert not any("NoAccesible" in e for e in resultado.errores)


def test_registro_vacio_no_contiene_la_tool() -> None:
    """Un registro vacío (sin conmutador) no la registra: no hay alta accidental."""
    registro = RegistroHerramientas()
    assert "turno.confirmar" not in registro
    with pytest.raises(HerramientaNoRegistrada):
        registro.nombre_api_a_interno("turno_confirmar")


def test_coordinador_usa_la_tool_por_import_directo(tmp_path: Path) -> None:
    """El coordinador llama la tool por import/instancia; su ruteo por registro es W9."""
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


def test_capacidad_internal_es_gate_en_w8b(tmp_path: Path) -> None:
    """W8b: registrada, la capacidad `INTERNAL` es un gate ejecutable (no informativa)."""
    tool = TurnoConfirmar.desde_raiz(tmp_path)
    assert tool.capacidad == "INTERNAL"
    assert tool.disponible(None) == (True, "")
    registro = RegistroHerramientas()
    registro.registrar(tool)
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("turno_confirmar", ctx=None)
    assert "turno_confirmar" not in {
        e["function"]["name"] for e in registro.esquemas_disponibles(None)
    }
