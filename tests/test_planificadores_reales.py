"""Planificadores PUROS reales de W7 (split W7/W9).

Verifica que `consecuencia`/`exploracion`/`escena` exponen un planificador puro
(`PlanInvocacion`) determinista, registrado en el `RegistroPlanificadores` interno,
sin escrituras ni APPLY de negocio; y que `reanudar_invocaciones` los usa sin LLM y
sin ejecutar la tool real.

Autoridad: kernel R1-05 NK4.7-bis/NK4.7-quater; PLAN §W7 (split W7/W9).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    ErrorPlanificacionUnidad,
    LlamadaLLM,
    RegistroPlanificadores,
    construir_llm_tool_batch,
)
from dm_agent.herramientas.consecuencia import planificar_consecuencia
from dm_agent.herramientas.escena import planificar_escena
from dm_agent.herramientas.exploracion import (
    planificar_exploracion,
    planificar_tirada_habilidad,
)
from dm_agent.herramientas.planificadores import crear_registro_planificadores
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
TS = "2026-01-01T00:00:00+00:00"


def _ficha(*, hp_actual: int = 12) -> Ficha:
    return Ficha(
        id="pj:tyr",
        nombre="Tyr",
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16, destreza=12, constitucion=14, inteligencia=10, sabiduria=12, carisma=10
        ),
        hp_max=20,
        hp_actual=hp_actual,
        ca=16,
        bonificador_competencia=2,
        xp=0,
        condiciones=[],
        inventario=[],
        notas="",
    )


def _gestor(ficha: Ficha) -> Any:
    g = MagicMock()
    g.cargar_ficha.return_value = ficha
    return g


def _ctx() -> ContextoPlanificacion:
    return ContextoPlanificacion("c", "tx", "s", timestamp=TS)


def _inv(tool: str, args: dict[str, Any]) -> Invocacion:
    return Invocacion(ordinal=0, invocation_id="inv0", tool_name=tool, args_canonicos=args)


def _args_consecuencia() -> dict[str, Any]:
    return {"campaña_id": CAMPAÑA, "personaje_id": "pj:tyr", "tipo_preferido": "captura"}


def _args_exploracion() -> dict[str, Any]:
    return {"campaña_id": CAMPAÑA, "personaje_id": "pj:tyr", "accion": "inspeccionar_zona"}


def _args_tirada() -> dict[str, Any]:
    return {
        "campaña_id": CAMPAÑA,
        "personaje_id": "pj:tyr",
        "habilidad": "percepcion",
        "accion": "observar",
        "semilla": 1234,
    }


def _args_escena() -> dict[str, Any]:
    return {"campaña_id": CAMPAÑA, "personaje_id": "pj:tyr", "destino": "sala"}


@pytest.mark.parametrize(
    ("planificar", "tool", "args"),
    [
        (planificar_consecuencia, "consecuencia.resolver_caida", _args_consecuencia()),
        (planificar_exploracion, "exploracion.resolver_accion", _args_exploracion()),
        (planificar_tirada_habilidad, "exploracion.tirada_habilidad", _args_tirada()),
        (planificar_escena, "escena.transicionar", _args_escena()),
    ],
)
def test_planner_real_puro_y_determinista(planificar: Any, tool: str, args: dict[str, Any]) -> None:
    """Mismos inputs/contexto ⇒ mismo plan; una sola entrada `N`; sin escrituras."""
    g = _gestor(_ficha(hp_actual=0))
    inv = _inv(tool, args)
    p1 = planificar(g, _ctx(), inv)
    p2 = planificar(g, _ctx(), inv)
    assert p1 == p2
    assert p1.tool == inv.tool_name
    assert p1.args_canonicos == inv.args_canonicos
    if p1.ok:
        assert len(p1.entradas_n) == 1
        entry = p1.entradas_n[0]
        assert entry.id == f"n:{inv.invocation_id}:0"
        assert entry.timestamp == TS
        assert entry.sesion_id == "s"


def test_planificadores_no_escriben_en_disco(tmp_path: Path) -> None:
    """Los planificadores reales no crean/modifican ficheros (side-effect counter = 0)."""
    w6.montar_campaña(tmp_path)
    gestor = GestorEstado(tmp_path)
    gestor.guardar_ficha(CAMPAÑA, _ficha(hp_actual=0))
    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    antes = sorted(str(p) for p in tmp_path.rglob("*"))
    for tool, args in (
        ("consecuencia.resolver_caida", _args_consecuencia()),
        ("exploracion.resolver_accion", _args_exploracion()),
        ("exploracion.tirada_habilidad", _args_tirada()),
        ("escena.transicionar", _args_escena()),
    ):
        reg.planificar(_ctx(), _inv(tool, args))
    assert sorted(str(p) for p in tmp_path.rglob("*")) == antes


def test_registro_planificadores_registra_los_cuatro(tmp_path: Path) -> None:
    """El registro interno conoce las cuatro tools reales; unknown sigue fail-closed."""
    w6.montar_campaña(tmp_path)
    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    for tool in (
        "consecuencia.resolver_caida",
        "exploracion.resolver_accion",
        "exploracion.tirada_habilidad",
        "escena.transicionar",
    ):
        assert reg.contiene(tool)
    with pytest.raises(ErrorPlanificacionUnidad):
        reg.obtener("tool.desconocida")


def test_reanudar_usa_planner_real_sin_llm_y_sin_ejecutar_tool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`reanudar_invocaciones(reg)` planifica/materializa con el planner real, sin tool APPLY."""
    from dm_agent.herramientas.consecuencia import _ToolResolverCaida

    def _no_ejecutar(self: Any, ctx: Any, **args: Any) -> Any:
        raise AssertionError("la tool real no debe ejecutarse durante la planificación (W7)")

    monkeypatch.setattr(_ToolResolverCaida, "ejecutar", _no_ejecutar)

    w6.montar_campaña(tmp_path)
    co = w6.abrir(tmp_path)
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha(hp_actual=0))
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="r0",
        llamadas=[LlamadaLLM("consecuencia.resolver_caida", _args_consecuencia())],
    )
    co.publicar_tool_batch(batch)
    reg: RegistroPlanificadores = crear_registro_planificadores(GestorEstado(tmp_path))
    final = co.reanudar_invocaciones(reg)
    assert [p.ordinal for p in final.tool_plans] == [0]
    assert final.tool_plans[0].mutante is True
    s = w6.ruta_s(tmp_path).read_bytes()
    n = w6.ruta_n(tmp_path).read_bytes()
    assert s.count(b"tool_call") == 1
    assert s.count(b"tool_result") == 1
    assert n.count(b'"consecuencia"') == 1
