"""W9 — unidad `CONTROL_NUEVA` (`/nueva`) sobre el coordinador.

Autoridad: kernel R1-05 NK3/NK3-ter/NK8.4/NK9; PLAN §W9.
Cubre: `/nueva` crea la sesión objetivo (`M.sesion_id` = objetivo, `turno := turno_base`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dm_agent.estado.gestor import GestorEstado
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.turno_durable import TurnoDurable
from dm_agent.persistencia.sesion import Sesion
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA


class _ClienteNoLlamado:
    def chat(self, messages: Any, **kwargs: Any) -> Any:
        raise AssertionError("CONTROL_* no llama al LLM en este test")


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


def test_control_nueva_crea_sesion_objetivo(tmp_path: Path) -> None:
    turno = _turno(tmp_path)
    nuevo = turno.ejecutar_control_nueva(timestamp="t")
    assert nuevo.startswith("sesion-")
    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.sesion_id == nuevo
    assert m.turno == 0  # CONTROL_NUEVA no avanza el turno conversacional
    assert (w6.ruta_s(tmp_path).parent / f"{nuevo}.jsonl").is_file()
    assert not w6.ruta_pending(tmp_path).exists()
