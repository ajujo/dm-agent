"""W9 — planificadores puros de tools APPEND (`N`) y con LLM secundario.

Verifica: (`dados.tirar`) EVENT-ONLY sellado; (`narrativa.registrar`) APPEND a `N`;
(`resumen.*`, `sesion.cerrar*`) inferencia secundaria **en PLAN** con salida sellada y
**cero** llamada durante el cálculo del plan; determinismo de `id`/`timestamp`; pureza
(zero escrituras) del planner. Autoridad: kernel NK4.7-bis/quater; review D-W9-03.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.planificacion import ContextoPlanificacion
from dm_agent.herramientas.dados import planificar_dados
from dm_agent.herramientas.narrativa import planificar_narrativa_registrar
from dm_agent.herramientas.resumen import (
    planificar_resumen_entradas,
    planificar_resumen_texto,
)
from dm_agent.herramientas.sesion import (
    planificar_sesion_cerrar,
    planificar_sesion_cerrar_texto,
)
from dm_agent.memoria.cierre_sesion import CierreSesionNarrativa
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.memoria.resumen import ResumidorNarrativo

CAMPAÑA = "c1"
CTX = ContextoPlanificacion(CAMPAÑA, "tx1", "s1", timestamp="2026-01-01T00:00:00+00:00")


class _ClienteFalso:
    """Cliente LLM mínimo: cuenta llamadas y devuelve un contenido fijo."""

    def __init__(self, contenido: str = "resumen generado por el modelo") -> None:
        self.contenido = contenido
        self.llamadas = 0

    def chat(self, messages: Any, stream: bool = False, **kwargs: Any) -> Any:
        self.llamadas += 1
        return SimpleNamespace(content=self.contenido)


def _inv(tool: str, args: dict[str, Any], invocation_id: str = "inv1") -> Invocacion:
    return Invocacion(ordinal=0, invocation_id=invocation_id, tool_name=tool, args_canonicos=args)


def _arbol_hash(raiz: Path) -> str:
    h = hashlib.sha256()
    for ruta in sorted(raiz.rglob("*")):
        if ruta.is_file():
            h.update(str(ruta.relative_to(raiz)).encode("utf-8"))
            h.update(ruta.read_bytes())
    return h.hexdigest()


def test_dados_planner_event_only_sellado() -> None:
    plan = planificar_dados(CTX, _inv("dados.tirar", {"expresion": "1d20", "semilla": 7}))
    assert plan.mutante
    assert not plan.dominios
    assert not plan.entradas_n
    assert len(plan.eventos) == 1
    assert plan.eventos[0].id == "ev:inv1:0"
    assert plan.eventos[0].timestamp == CTX.timestamp
    # Determinista para la misma invocación/contexto (retry no reintenta tirar).
    plan2 = planificar_dados(CTX, _inv("dados.tirar", {"expresion": "1d20", "semilla": 7}))
    assert plan2.eventos[0].model_dump() == plan.eventos[0].model_dump()


def test_dados_planner_error_no_es_mutante() -> None:
    plan = planificar_dados(CTX, _inv("dados.tirar", {"expresion": "no-valida"}))
    assert plan.ok is False
    assert plan.mutante is False
    assert not plan.eventos


def test_narrativa_planner_append_n_determinista() -> None:
    plan = planificar_narrativa_registrar(
        CTX,
        _inv("narrativa.registrar", {"campaña_id": CAMPAÑA, "tipo": "nota", "contenido": "hola"}),
    )
    assert plan.ok and plan.mutante
    assert not plan.dominios and not plan.eventos
    assert len(plan.entradas_n) == 1
    entrada = plan.entradas_n[0]
    assert entrada.id == "n:inv1:0"
    assert entrada.timestamp == CTX.timestamp
    assert entrada.contenido == "hola"


def test_narrativa_planner_error_sin_efecto() -> None:
    plan = planificar_narrativa_registrar(
        CTX, _inv("narrativa.registrar", {"campaña_id": CAMPAÑA, "tipo": "transicion_escena"})
    )
    assert plan.ok is False and not plan.mutante


def test_resumen_texto_llm_en_plan_y_pureza(tmp_path: Path) -> None:
    gestor = GestorMemoriaNarrativa(tmp_path)
    cliente = _ClienteFalso()
    resumidor = ResumidorNarrativo(cliente, gestor)  # type: ignore[arg-type]
    antes = _arbol_hash(tmp_path)
    plan = planificar_resumen_texto(
        resumidor,
        CTX,
        _inv("resumen.texto", {"campaña_id": CAMPAÑA, "texto": "una escena larga"}),
    )
    # El planner NO escribe: el resumidor real persiste, el planner no.
    assert _arbol_hash(tmp_path) == antes
    assert cliente.llamadas == 1
    assert len(plan.entradas_n) == 1
    assert plan.entradas_n[0].tipo == "resumen"
    assert plan.entradas_n[0].id == "n:inv1:0"


def test_resumen_entradas_llm_en_plan(tmp_path: Path) -> None:
    gestor = GestorMemoriaNarrativa(tmp_path)
    gestor.registrar_entrada(
        crear_entrada(CAMPAÑA, "nota", "hubo una pelea", titulo="nota", importancia=2)
    )
    cliente = _ClienteFalso()
    resumidor = ResumidorNarrativo(cliente, gestor)  # type: ignore[arg-type]
    antes = _arbol_hash(tmp_path)
    plan = planificar_resumen_entradas(
        resumidor, CTX, _inv("resumen.entradas", {"campaña_id": CAMPAÑA, "limite": 5})
    )
    assert _arbol_hash(tmp_path) == antes
    assert cliente.llamadas == 1
    assert len(plan.entradas_n) == 1


def test_sesion_cerrar_texto_dos_entradas(tmp_path: Path) -> None:
    gestor = GestorMemoriaNarrativa(tmp_path)
    cliente = _ClienteFalso("resumen\n# Preparación de próxima sesión\ntodo listo")
    cierre = CierreSesionNarrativa(cliente, gestor)  # type: ignore[arg-type]
    antes = _arbol_hash(tmp_path)
    plan = planificar_sesion_cerrar_texto(
        cierre,
        CTX,
        _inv("sesion.cerrar_texto", {"campaña_id": CAMPAÑA, "sesion_id": "s1", "texto": "fin"}),
    )
    assert _arbol_hash(tmp_path) == antes
    assert cliente.llamadas == 1
    assert len(plan.entradas_n) == 2
    assert {e.id for e in plan.entradas_n} == {"n:inv1:0", "n:inv1:1"}
    assert {e.tipo for e in plan.entradas_n} == {"resumen", "siguiente_sesion"}


def test_sesion_cerrar_sesion_inexistente(tmp_path: Path) -> None:
    gestor = GestorMemoriaNarrativa(tmp_path)
    cliente = _ClienteFalso()
    cierre = CierreSesionNarrativa(cliente, gestor)  # type: ignore[arg-type]
    plan = planificar_sesion_cerrar(
        cierre,
        tmp_path / "sesiones",
        CTX,
        _inv("sesion.cerrar", {"campaña_id": CAMPAÑA, "sesion_id": "s-inexistente"}),
    )
    assert plan.ok is False and not plan.mutante
    assert cliente.llamadas == 0
