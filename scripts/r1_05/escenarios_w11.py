"""Escenarios de crash REALES del arranque/bootstrap R1-05 (W11).

Se ejecutan en el proceso hijo del crash harness de W0b
(`crash_harness.py` → `scenario_runner.py`) y viven bajo `scripts/` para que el hijo
no importe `tests.*` (I-3). Reutilizan el harness externo de W0b; **no** lo modifican.

Ventanas load-bearing del bootstrap `CONTROL_BOOTSTRAP CLASE-A` (NK11.3/NK14):

- ``pre_effect``: antes de producir el efecto físico de `CREATE_BACKED` (sesión ausente,
  `U` en INTENT).
- ``post_effect``: tras el efecto físico y antes de cerrar ejecución.
- ``pre_commit``: tras cerrar ejecución y antes de `COMMIT` (`M` ausente, `U` completa).

El crash point es determinista (sin `sleep`): el escenario envuelve el método del
coordinador correspondiente y llama a ``ctx.ready()`` justo antes de él; el padre mata
al hijo mientras está bloqueado.

`startup_recupera_bootstrap` es el **proceso 2**: converge el bootstrap interrumpido con
`RECUPERAR_BOOTSTRAP_CLASE_A` (NK11.3) + proyección (escalón 8) y señaliza READY para que
el padre lo deje terminar.
"""

from __future__ import annotations

import json
from typing import Any

__all__ = [
    "crash_bootstrap",
    "startup_recupera_bootstrap",
    "startup_productivo_recupera_bootstrap",
]

TS = "2026-01-01T00:00:00+00:00"
_PUNTOS = ("pre_effect", "post_effect", "pre_commit")


def _montar_fresh(ctx: Any, camp: str) -> None:
    """Campaña clase A: dirs estructurales + `meta.json` (artefacto de protocolo)."""
    dir_c = ctx.storage / "campañas" / camp
    (dir_c / "fichas").mkdir(parents=True, exist_ok=True)
    (dir_c / "narrativa").mkdir(parents=True, exist_ok=True)
    ctx.escribir_durable(
        f"campañas/{camp}/meta.json",
        json.dumps({"id": camp, "nombre": camp}).encode("utf-8"),
    )
    (ctx.storage / "sesiones").mkdir(parents=True, exist_ok=True)


def _envolver(ctx: Any, co: Any, nombre: str) -> None:
    """Envuelve `co.<nombre>` para bloquear (READY) justo ANTES de ejecutarlo."""
    real = getattr(co, nombre)

    def envoltorio(*args: Any, **kwargs: Any) -> Any:
        ctx.ready()  # bloquea; el padre mata aquí (crash ANTES de la operación)
        return real(*args, **kwargs)

    setattr(co, nombre, envoltorio)


def crash_bootstrap(ctx: Any, args: dict) -> None:
    """Bootstrap clase A con crash determinista en `args['punto']`."""
    from dm_agent.estado.coordinador import (
        CoordinadorUnidad,
        EjecutorReplayReal,
        bootstrap_clase_a,
    )

    camp = args["campaña_id"]
    punto = args.get("punto", "pre_commit")
    if punto not in _PUNTOS:
        raise SystemExit(f"escenarios_w11: punto desconocido {punto!r}")
    _montar_fresh(ctx, camp)

    co = CoordinadorUnidad(ctx.storage, camp, ejecutor_replay=EjecutorReplayReal(ctx.storage, camp))
    objetivo = {
        "pre_effect": "producir_efecto",
        "post_effect": "cerrar_ejecucion",
        "pre_commit": "commit_unidad",
    }[punto]
    _envolver(ctx, co, objetivo)
    bootstrap_clase_a(co, timestamp=TS)


def startup_recupera_bootstrap(ctx: Any, args: dict) -> None:
    """Proceso 2: recovery del bootstrap interrumpido + proyección; luego READY."""
    from dm_agent.estado.coordinador import (
        CoordinadorUnidad,
        EjecutorReplayReal,
        recuperar_bootstrap_clase_a,
    )
    from dm_agent.nucleo import arranque

    camp = args["campaña_id"]
    co = CoordinadorUnidad(ctx.storage, camp, ejecutor_replay=EjecutorReplayReal(ctx.storage, camp))
    if co.ruta_pending.exists():
        recuperar_bootstrap_clase_a(co, timestamp="2026-01-02T00:00:00+00:00")
    arranque.reparar_proyeccion(ctx.storage, camp)
    ctx.ready()


def _escribir_config_productiva(ctx: Any) -> Any:
    """Config mínima para que `SesionInteractiva` arranque sin red (no llama al modelo)."""
    cfg = ctx.storage / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    cfg.joinpath("modelos.json").write_text(
        json.dumps(
            {
                "version": 1,
                "endpoints": {
                    "l": {
                        "base_url": "http://127.0.0.1:1/v1",
                        "tipo": "openai-compatible",
                        "backend": "vllm",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    cfg.joinpath("perfiles.json").write_text(
        json.dumps(
            {
                "version": 1,
                "perfiles": {
                    "rapido": {"endpoint": "l", "modelo": "m", "max_tokens": 64, "temperatura": 0.7}
                },
            }
        ),
        encoding="utf-8",
    )
    cfg.joinpath("proyecto.json").write_text(
        json.dumps(
            {"nombre": "p", "perfil_por_defecto": "rapido", "rutas": {"storage": str(ctx.storage)}}
        ),
        encoding="utf-8",
    )
    return cfg


def startup_productivo_recupera_bootstrap(ctx: Any, args: dict) -> None:
    """Proceso 2 **PRODUCTIVO**: el arranque real (`SesionInteractiva`) debe recuperar el
    bootstrap interrumpido (M ausente + U CONTROL_BOOTSTRAP) antes de aceptar turno.

    No llama al helper de recovery: atraviesa `_arranque_normativo` del borde. Un
    `http_client` explosivo garantiza que el arranque no hace red (si el recovery no
    ocurre, el camino legacy intentaría el modelo y el proceso fallaría en vez de dar
    falsos verdes).
    """
    import httpx

    from dm_agent.nucleo.bucle import SesionInteractiva

    class _Explosivo(httpx.Client):
        def request(self, *a: Any, **k: Any) -> Any:
            raise AssertionError("el arranque productivo no puede llamar al modelo")

    camp = args["campaña_id"]
    cfg = _escribir_config_productiva(ctx)
    si = SesionInteractiva(
        config_dir=cfg, http_client=_Explosivo(), storage_dir=ctx.storage, campaña=camp
    )
    si.continuar_ultima()
    ctx.ready()
