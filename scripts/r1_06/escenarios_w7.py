"""Escenario de crash REAL de la publicación `M` legacy→v2 (R1-06 W7-F1 / E-M5).

Se ejecuta en el proceso hijo del crash harness de R1-05 y vive bajo ``scripts/`` para
que el hijo no importe ``tests.*`` (I-3). Reproduce la ventana *physical-write-before-journal*
de la transformación W3: el `M` legacy (v1) sigue en disco, el journal está en
``RECONCILIANDO`` y el proceso muere **antes** de que el writer publica el `M` v2.

Al reanudar, W5 adjudica por estado físico (meta + backup VERIFIED) y `_resolver_m` vuelve a
conducir el `M` v1 al owner W3, que publica v2. Nunca queda un `M` parcial/corrupto ni se
duplica el transform (idempotente).
"""

from __future__ import annotations

import json
from typing import Any

__all__ = ["crash_m_legacy"]

_CAMP_POR_DEFECTO = "campana_w7"


def _montar_legacy(storage: Any, camp: str) -> None:
    dir_c = storage / "campañas" / camp
    (dir_c / "fichas").mkdir(parents=True, exist_ok=True)
    (dir_c / "narrativa").mkdir(parents=True, exist_ok=True)
    (dir_c / "eventos.jsonl").write_text(
        json.dumps(
            {
                "id": "evt_1",
                "timestamp": "2026-06-20T17:25:08+00:00",
                "tipo": "combate_iniciado",
                "datos": {"campaña_id": camp},
                "version_schema": 1,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (dir_c / "narrativa" / "entradas.jsonl").write_text(
        json.dumps(
            {
                "id": "narr_1",
                "timestamp": "2026-06-23T06:55:33+00:00",
                "campaña_id": camp,
                "tipo": "nota",
                "contenido": "sintetica",
                "version_schema": 1,
            }
        )
        + "\n",
        encoding="utf-8",
    )


def _m_v1(camp: str) -> dict[str, object]:
    return {
        "id": "M-1",
        "campaña_id": camp,
        "personaje_activo_id": "tyr",
        "fase_actual": "social",
        "escena_actual": "esc-3",
        "turno": 5,
        "sesion_id": "ses-9",
        "version_schema": 1,
    }


def crash_m_legacy(ctx: Any, args: dict) -> None:
    """Monta L4 con journal RECONCILIANDO y bloquea antes de publicar el `M` v2."""
    from dm_agent.esquemas.migracion import FaseMigracion
    from dm_agent.estado import migracion as mig
    from dm_agent.estado.gestor import GestorEstado

    camp = args.get("campaña", _CAMP_POR_DEFECTO)
    _montar_legacy(ctx.storage, camp)

    # meta + journal DONE (preimagen de backup ya verificada).
    mig.migrar_campaña_legacy(ctx.storage, camp)

    # `M` v1 presente + journal retrocedido: el próximo step M debe transformarlo.
    (ctx.storage / "campañas" / camp / "estado_partida.json").write_text(
        json.dumps(_m_v1(camp), ensure_ascii=False), encoding="utf-8"
    )
    journal = mig.leer_journal(ctx.storage, camp)
    assert journal is not None
    mig.escribir_journal(
        ctx.storage,
        camp,
        journal.model_copy(update={"fase": FaseMigracion.RECONCILIANDO}),
    )

    # Crash justo antes del writer del `M` v2 (seam de publicación de W3).
    real = GestorEstado.escribir_estado_partida_por_texto
    estado = {"bloqueado": False}

    def envuelto(self: GestorEstado, campagne_id: str, texto: str) -> Any:
        if not estado["bloqueado"]:
            estado["bloqueado"] = True
            ctx.ready()  # bloquea; el padre mata aquí (antes de escribir el M v2)
        return real(self, campagne_id, texto)

    GestorEstado.escribir_estado_partida_por_texto = envuelto  # type: ignore[method-assign]
    mig.migrar_campaña_legacy(ctx.storage, camp)
