"""W9 — unidad `CONTROL_CIERRE` (`/cerrar`) sobre el coordinador.

Autoridad: kernel R1-05 NK3/NK3-ter/NK8.4/NK9; PLAN §W9.
Cubre: `/cerrar` inscribe ≥ 2 entradas `N` y commitea sin avanzar el turno conversacional.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.estado.gestor import GestorEstado
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.turno_durable import TurnoDurable
from dm_agent.persistencia.sesion import Sesion
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA


class _ClienteNoLlamado:
    def chat(self, messages: Any, **kwargs: Any) -> Any:
        raise AssertionError("CONTROL_CIERRE no llama al LLM en este test")


def _turno(tmp_path: Path) -> TurnoDurable:
    w6.montar_campaña(tmp_path)
    gestor = GestorEstado(tmp_path)
    agente = AgenteDM(
        _ClienteNoLlamado(),  # type: ignore[arg-type]
        _registro(),
        Sesion(w6.ruta_s(tmp_path)),
        system_prompt="sys",
        campaña_id=CAMPAÑA,
    )
    return TurnoDurable(raiz_storage=tmp_path, campaña_id=CAMPAÑA, gestor=gestor, agente=agente)


def _registro() -> Any:
    from dm_agent.herramientas.registro import RegistroHerramientas

    reg = RegistroHerramientas()
    reg.campaña_autoridad = CAMPAÑA
    return reg


def test_control_cierre_inscribe_dos_entradas(tmp_path: Path) -> None:
    turno = _turno(tmp_path)
    entradas = [
        crear_entrada(
            CAMPAÑA,
            "resumen",
            "resumen de la sesión",
            titulo="Resumen",
            tags=["resumen"],
            importancia=3,
            origen="sistema",
            sesion_id=w6.SID,
        ),
        crear_entrada(
            CAMPAÑA,
            "preparacion",
            "preparación de la próxima sesión",
            titulo="Preparación",
            tags=["preparacion"],
            importancia=3,
            origen="sistema",
            sesion_id=w6.SID,
        ),
    ]
    turno.ejecutar_control_cierre(entradas, timestamp="t")
    n = w6.ruta_n(tmp_path).read_bytes()
    assert n.count(b"\n") == 2  # dos entradas narrativas
    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.turno == 0
    assert not w6.ruta_pending(tmp_path).exists()
