"""F-W14-02 — durabilidad de la transición de escena (subop, scene target, `M`).

Corrección retroactiva del finding MODERATE F-W14-02: una transición
`escena.transicionar` se representaba como subop genérica `n.registrar` con
`escena_destino_normalizada=None`, de modo que `escena_target`/`M.escena_actual` no
avanzaban nunca (NK7.2 paso 2/regla 2; NK9.5; R1-05-K1.10; R1-05-153; G-23).

Estos tests son del **owner W7/W9** (planning/adaptador durable), no de W14: prueban
la representación durable (subop/efecto), la derivación de `escena_target`, y la
materialización de `M.escena_actual` tras commit y tras recovery.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from dm_agent.estado.commit import escena_target
from dm_agent.estado.coordinador import CoordinadorUnidad
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    LlamadaLLM,
    construir_llm_tool_batch,
)
from dm_agent.herramientas.planificadores import crear_registro_planificadores
from dm_agent.llm.cliente import RespuestaLLM, ToolCall
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.turno_durable import TurnoDurable
from dm_agent.persistencia.sesion import Sesion
from tests._escena_runtime_w5 import montar_guion_estructurado
from tests._r1_05_harness import w6
from tests.test_bucle_normal_unit import (
    CAMPAÑA,
    _ClienteSecuencia,
    _ficha,
    _registro_vacio,
)

SID = w6.SID
TS = w6.TIMESTAMP


def _args_escena(destino: str) -> dict[str, Any]:
    return {"campaña_id": CAMPAÑA, "personaje_id": "pj:tyr", "destino": destino}


def _abrir_con_ficha(tmp_path: Path) -> CoordinadorUnidad:
    w6.montar_campaña(tmp_path)
    montar_guion_estructurado(tmp_path, CAMPAÑA, ["cripta_a34", "cripta_b"])
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha())
    return w6.abrir(tmp_path)


def _publicar_plan_escena(
    tmp_path: Path, co: CoordinadorUnidad, *, destino: str = "cripta_a34"
) -> Any:
    """Publica el `ToolInvocationPlan` durable de `escena.transicionar` (INTENT)."""
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="r0",
        llamadas=[LlamadaLLM("escena.transicionar", _args_escena(destino))],
    )
    co.publicar_tool_batch(batch)
    inv = batch.invocaciones[0]
    registro = crear_registro_planificadores(GestorEstado(tmp_path))
    plan = registro.planificar(
        ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, SID, timestamp=TS), inv
    )
    co.contexto.publicar_invocacion_planificada(inv, plan)
    return inv, plan


def _escena_efecto(u: Any) -> Any:
    escenas = [s for s in u.suboperaciones if s.nombre == "escena.transicionar"]
    assert len(escenas) == 1, f"esperaba UNA subop de escena, hay {len(escenas)}"
    return escenas[0].efecto


def _u_con_estado(u: Any, estado: str) -> Any:
    copia = u.model_copy(deep=True)
    for s in copia.suboperaciones:
        if s.nombre == "escena.transicionar":
            s.efecto.estado = estado
    return copia


def _turno_sobre(tmp_path: Path, respuestas: list[RespuestaLLM]) -> tuple[TurnoDurable, Any]:
    """`TurnoDurable` sobre storage YA montado (simula un restart)."""
    cliente = _ClienteSecuencia(respuestas)
    agente = AgenteDM(
        cliente,  # type: ignore[arg-type]
        _registro_vacio(),
        Sesion(w6.ruta_s(tmp_path)),
        system_prompt="sys",
        max_iter_turno=4,
        campaña_id=CAMPAÑA,
    )
    turno = TurnoDurable(
        raiz_storage=tmp_path, campaña_id=CAMPAÑA, gestor=GestorEstado(tmp_path), agente=agente
    )
    return turno, cliente


# --------------------------------------------------------------------------- #
# Representación durable de la subop de escena
# --------------------------------------------------------------------------- #


def test_escena_transicionar_inscribe_subop_semantica(tmp_path: Path) -> None:
    """La transición se inscribe como subop `escena.transicionar` con destino (NK7.2/NK9.5)."""
    co = _abrir_con_ficha(tmp_path)
    _publicar_plan_escena(tmp_path, co)

    u = co.leer_unidad()
    escenas = [s for s in u.suboperaciones if s.nombre == "escena.transicionar"]
    assert len(escenas) == 1
    efecto = escenas[0].efecto
    assert efecto is not None
    assert str(efecto.clase) == "APPEND_BACKED"
    assert str(efecto.estado) == "INTENT"
    assert efecto.escena_destino_normalizada == "cripta_a34"
    assert isinstance(efecto.effect_seq, int) and efecto.effect_seq >= 0
    # one-effect-one-owner: la misma entrada NO crea además una subop genérica.
    duenos = [s for s in u.suboperaciones if s.efecto is efecto]
    assert len(duenos) == 1
    assert not any(s.nombre == "n.registrar" for s in u.suboperaciones)


def test_escena_applied_conserva_identidad_y_destino(tmp_path: Path) -> None:
    """Tras el APPLY físico, la MISMA subop queda APPLIED con su destino (sin duplicar)."""
    co = _abrir_con_ficha(tmp_path)
    inv, _ = _publicar_plan_escena(tmp_path, co)
    antes = _escena_efecto(co.leer_unidad())
    assert str(antes.estado) == "INTENT"

    co.ejecutar_invocacion(inv)

    u = co.leer_unidad()
    despues = _escena_efecto(u)
    assert str(despues.estado) == "APPLIED"
    assert despues.escena_destino_normalizada == "cripta_a34"
    assert despues.effect_seq == antes.effect_seq
    assert len([s for s in u.suboperaciones if s.nombre == "escena.transicionar"]) == 1


# --------------------------------------------------------------------------- #
# `escena_target` (NK9.5)
# --------------------------------------------------------------------------- #


def test_escena_target_solo_avanza_con_applied(tmp_path: Path) -> None:
    """INTENT/NOT_APPLIED no adelantan la escena; APPLIED sí (NK9.5)."""
    co = _abrir_con_ficha(tmp_path)
    inv, _ = _publicar_plan_escena(tmp_path, co)
    u = co.leer_unidad()

    assert escena_target(u, escena_predecesora="previa") == "previa"
    assert escena_target(_u_con_estado(u, "NOT_APPLIED"), escena_predecesora="previa") == "previa"
    assert escena_target(_u_con_estado(u, "UNDECIDABLE"), escena_predecesora="previa") == "previa"

    co.ejecutar_invocacion(inv)
    assert escena_target(co.leer_unidad(), escena_predecesora="previa") == "cripta_a34"


def test_escena_target_toma_la_de_mayor_effect_seq(tmp_path: Path) -> None:
    """Con varias subops de escena APPLIED gana la de MAYOR `effect_seq` (NK9.5)."""
    co = _abrir_con_ficha(tmp_path)
    inv, _ = _publicar_plan_escena(tmp_path, co)
    co.ejecutar_invocacion(inv)

    u = co.leer_unidad().model_copy(deep=True)
    original = next(s for s in u.suboperaciones if s.nombre == "escena.transicionar")
    clon = original.model_copy(deep=True)
    clon.subop_id = "clon:0"
    clon.subop_seq = len(u.suboperaciones)
    clon.efecto.escena_destino_normalizada = "cripta_b"
    clon.efecto.effect_seq = original.efecto.effect_seq + 100
    u.suboperaciones.append(clon)

    assert escena_target(u, escena_predecesora="previa") == "cripta_b"


# --------------------------------------------------------------------------- #
# COMMIT / `M.escena_actual` y recovery
# --------------------------------------------------------------------------- #


def test_commit_materializa_m_escena_actual(tmp_path: Path) -> None:
    """Un turno `NORMAL` con escena APPLIED confirma `M.escena_actual` = destino (NK9.5)."""
    args = _args_escena("cripta_a34")
    tc = ToolCall(
        id="c1", nombre_api="escena_transicionar", argumentos=args, argumentos_json=json.dumps(args)
    )
    w6.montar_campaña(tmp_path)
    montar_guion_estructurado(tmp_path, CAMPAÑA, ["cripta_a34", "cripta_b"])
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha())
    turno, _ = _turno_sobre(
        tmp_path,
        [RespuestaLLM(content=None, tool_calls=[tc]), RespuestaLLM(content="Te adentras.")],
    )
    turno.ejecutar_normal("voy a la cripta")

    m = GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA)
    assert m.escena_actual == "cripta_a34"
    assert not w6.ruta_pending(tmp_path).exists()


def test_crash_tras_apply_antes_de_commit_recovery_m_escena(tmp_path: Path, monkeypatch) -> None:
    """Crash tras APPLIED y antes de COMMIT: restart recupera y `M.escena_actual` = destino."""
    args = _args_escena("cripta_a34")
    tc = ToolCall(
        id="c1", nombre_api="escena_transicionar", argumentos=args, argumentos_json=json.dumps(args)
    )
    w6.montar_campaña(tmp_path)
    montar_guion_estructurado(tmp_path, CAMPAÑA, ["cripta_a34", "cripta_b"])
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha())
    turno, _ = _turno_sobre(
        tmp_path,
        [RespuestaLLM(content=None, tool_calls=[tc]), RespuestaLLM(content="Te adentras.")],
    )

    def _falla_commit(self: CoordinadorUnidad, *a: Any, **k: Any) -> None:
        raise RuntimeError("crash antes de COMMIT (test)")

    monkeypatch.setattr(CoordinadorUnidad, "commit_unidad", _falla_commit)
    with pytest.raises(RuntimeError):
        turno.ejecutar_normal("voy a la cripta")
    monkeypatch.undo()

    # Unidad durable completa pero SIN commit; `M` no avanzó.
    assert w6.ruta_pending(tmp_path).exists()
    assert GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).escena_actual == ""

    # Restart: la unidad pendiente se recupera y commitea sin duplicar el append de `N`.
    turno2, _ = _turno_sobre(tmp_path, [RespuestaLLM(content="Sigues.")])
    turno2.ejecutar_normal("miro alrededor")

    assert GestorEstado(tmp_path).cargar_estado_partida(CAMPAÑA).escena_actual == "cripta_a34"
    assert w6.ruta_n(tmp_path).read_bytes().count(b"transicion_escena") == 1
