"""Escenarios de crash REALES de la migración interrumpida R1-06 (W5).

Se ejecutan en el proceso hijo del crash harness de R1-05
(``scripts/r1_05/crash_harness.py`` → ``scenario_runner.py``) y viven bajo ``scripts/``
para que el hijo no importe ``tests.*`` (I-3). Reutilizan el harness externo; no lo
modifican.

El crash point se lee de ``DM_R1_05_CRASH_POINT`` (el harness lo propaga, no lo
interpreta). El escenario envuelve ``estado.migracion._escribir_fase`` y llama a
``ctx.ready()`` justo **antes** de publicar la fase elegida; el padre mata al hijo
mientras está bloqueado. Así se reproducen de forma determinista las ventanas:

- ``post_backup_pre_journal_verificado``: backup físico ya VERIFIED, journal aún
  ``BACKUP_PENDIENTE`` (physical-write-before-journal).
- ``post_meta_pre_journal_adoptado``: ``meta.json`` físico ya escrito, journal aún
  ``ADOPTANDO``.
- ``cw2_backup_parcial``: copias del backup ya escritas pero **manifest aún no
  publicado** (``crear_backup`` abortado): residuo CW2 descartable/reintentable.

El escenario 2 (``startup_recupera_migracion``) es el proceso que reanuda en el test; se
ejecuta in-process desde el test (no necesita el harness).
"""

from __future__ import annotations

import json
from typing import Any

__all__ = ["crash_migracion"]

_PUNTOS = {
    "post_backup_pre_journal_verificado": "BACKUP_VERIFICADO",
    "post_meta_pre_journal_adoptado": "ADOPTADO",
}

#: Crash point CW2: mata al hijo **antes** de publicar el primer `manifest.json`, dejando
#: `files/` copiado pero sin manifest (backup no committed).
_PUNTO_CW2 = "cw2_backup_parcial"


def _montar_legacy(storage: Any, camp: str) -> None:
    """Campaña L3 mínima (sin ``meta.json``, sin ``M``, con historia atribuible)."""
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


def crash_migracion(ctx: Any, args: dict) -> None:
    """Ejecuta la migración y bloquea (READY) antes de publicar la fase del crash point."""
    import os

    from dm_agent.estado import migracion as mig

    camp = args.get("campaña", "campana_w5")
    punto = os.environ.get("DM_R1_05_CRASH_POINT", "post_backup_pre_journal_verificado")
    if punto == _PUNTO_CW2:
        _montar_legacy(ctx.storage, camp)
        _crash_backup_parcial(ctx, camp, mig)
        return
    fase_objetivo = _PUNTOS.get(punto)
    if fase_objetivo is None:
        raise SystemExit(f"escenarios_w5: crash point desconocido {punto!r}")

    _montar_legacy(ctx.storage, camp)

    real = mig._escribir_fase

    def envuelto(raiz, campaign_id, journal, fase, **kwargs):  # type: ignore[no-untyped-def]
        if fase.value == fase_objetivo:
            ctx.ready()  # bloquea; el padre mata aquí (antes de publicar la fase)
        return real(raiz, campaign_id, journal, fase, **kwargs)

    mig._escribir_fase = envuelto  # type: ignore[assignment]
    mig.migrar_campaña_legacy(ctx.storage, camp)  # type: ignore[arg-type]


def _crash_backup_parcial(ctx: Any, camp: str, mig: Any) -> None:
    """Reproduce CW2: bloquea antes del primer `manifest.json` (residuo sin manifest)."""
    from dm_agent.estado import backup as bkp

    real = bkp._publicar_manifest
    estado = {"bloqueado": False}

    def envuelto(ruta_dir, manifest):  # type: ignore[no-untyped-def]
        if not estado["bloqueado"]:
            estado["bloqueado"] = True
            ctx.ready()  # bloquea; el padre mata antes de publicar el manifest
        return real(ruta_dir, manifest)

    bkp._publicar_manifest = envuelto  # type: ignore[assignment]
    mig.migrar_campaña_legacy(ctx.storage, camp)  # type: ignore[arg-type]
