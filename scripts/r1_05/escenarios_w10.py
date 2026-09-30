"""Escenario de crash **real** de la regeneración de `bitacora.md` (R1-05 W10).

Se ejecuta en el proceso hijo del crash harness (`crash_harness.py` →
`scenario_runner.py`) y vive bajo `scripts/` para que el hijo no importe `tests.*`
(I-3). Reutiliza el harness de W0b; **no** lo modifica.

Frontera: la regeneración publica `bitacora.md` con la primitiva durable W2a
(`tmp + fsync + replace + fsync dir`). Un `SIGKILL` en cada frontera debe dejar el
`.md` **antiguo completo** (antes de `replace`) o **nuevo completo** (tras
`replace`), nunca parcial, y **sin** tocar la fuente autoritativa (`entradas.jsonl`,
`estado_partida.json`). Los puntos son deterministas (sin `sleep`): el escenario
envuelve `os.<op>` y llama a `ctx.ready()` en el punto pedido.
"""

from __future__ import annotations

import json
from typing import Any

from escenarios_durables import _PLAN_ACTUALIZAR, _instalar_desde_punto, _punto

__all__ = ["crash_regenerar_bitacora"]


def _montar(ctx: Any, args: dict) -> None:
    """Monta la campaña: `N` con la historia confirmada y `M` coherente."""
    campaña_id = args["campaña_id"]
    raiz = ctx.storage
    dir_n = raiz / "campañas" / campaña_id / "narrativa"
    dir_n.mkdir(parents=True, exist_ok=True)
    ctx.escribir_durable(
        f"campañas/{campaña_id}/narrativa/entradas.jsonl",
        bytes.fromhex(args["n_hex"]),
    )
    ctx.escribir_durable(
        f"campañas/{campaña_id}/estado_partida.json",
        json.dumps(args["m"]).encode("utf-8"),
    )
    previo = args.get("bitacora_hex")
    if previo:
        ctx.escribir_durable(
            f"campañas/{campaña_id}/narrativa/bitacora.md",
            bytes.fromhex(previo),
        )


def crash_regenerar_bitacora(ctx: Any, args: dict) -> None:
    """Regenera la proyección con un crash point determinista en el writer atómico."""
    from dm_agent.memoria.bitacora_proyeccion import regenerar_bitacora

    _montar(ctx, args)
    with _instalar_desde_punto(ctx, _punto(args), _PLAN_ACTUALIZAR):
        regenerar_bitacora(args["campaña_id"], raiz_storage=ctx.storage)
