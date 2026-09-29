"""F-13 — crash real (harness W0b) de la frontera W9 plan durable → APPLY.

Demuestra con `SIGKILL` de proceso real que, tras publicar batch + plan durables y
morir antes de cualquier efecto físico, un proceso nuevo recupera el plan por
`effect_seq`, lo materializa una sola vez y **no** vuelve a llamar al LLM. Sin
`subprocess` directo (el harness vive bajo `scripts/`).

Autoridad: kernel R1-05 NK4.7-bis/NK6.1/NK14; PLAN §W9; prompt §47/§64.
"""

from __future__ import annotations

import signal
from pathlib import Path

from dm_agent.esquemas.unidad import TurnoPendiente
from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    Llamador,
)
from dm_agent.herramientas.planificadores import crear_registro_planificadores
from scripts.r1_05.crash_harness import (
    EstadoEscenario,
    arrancar_escenario,
    existe_en_disco,
    leer_disco,
)

CAMPAÑA = "campana_w9c"
SID = "sesion-w9c"
ESCENARIO = "escenarios_w9:crash_w9_plan_antes_apply"


def _ruta(storage: Path, artefacto: str) -> Path:
    return storage / artefacto


def test_crash_w9_plan_antes_apply_recovery_sin_llm(tmp_path: Path) -> None:
    with arrancar_escenario(tmp_path, ESCENARIO, args={}, crash_point="plan_antes_apply") as esc:
        assert esc.esperar_ready() is True
        rc = esc.matar()
        resultado = esc.recoger()
    assert rc == -signal.SIGKILL
    assert resultado.estado is EstadoEscenario.MATADO
    assert resultado.matado_por_sigkill is True

    ruta_pending = _ruta(tmp_path, f"campañas/{CAMPAÑA}/{FICHERO_TURNO_PENDIENTE}")
    assert ruta_pending.is_file()
    u = TurnoPendiente.model_validate_json(ruta_pending.read_text(encoding="utf-8"))
    assert len(u.tool_batches) == 1
    assert len(u.tool_plans) == 1
    # Ningún efecto físico aplicado: S sólo tiene la cabecera + el user.
    s0 = leer_disco(tmp_path, f"sesiones/{SID}.jsonl")
    assert b'"tool_call"' not in s0 and b'"tool_result"' not in s0
    assert not existe_en_disco(tmp_path, f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl") or (
        b"consecuencia" not in leer_disco(tmp_path, f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl")
    )

    # Proceso nuevo: recovery por effect_seq, sin LLM, sin duplicar.
    co = CoordinadorUnidad(tmp_path, CAMPAÑA, ejecutor_replay=EjecutorReplayReal(tmp_path, CAMPAÑA))
    from dm_agent.estado.gestor import GestorEstado

    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=u.sesion_predecesora_id,
        sesion_objetivo_id=u.sesion_objetivo_id,
        llamador=Llamador.INTERNO,
        turno_tx_id_esperado=u.turno_tx_id,
    )
    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    co.reanudar_invocaciones(reg)
    s1 = leer_disco(tmp_path, f"sesiones/{SID}.jsonl")
    assert s1.count(b'"tool_call"') == 1
    assert s1.count(b'"tool_result"') == 1
    co.reanudar_invocaciones(reg)
    assert leer_disco(tmp_path, f"sesiones/{SID}.jsonl") == s1
