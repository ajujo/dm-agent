"""Escenarios de crash **reales** de los productores W6 (S/N/E/CREATE).

Se ejecutan en el proceso hijo del crash harness (`crash_harness.py` →
`scenario_runner.py`). Viven bajo `scripts/` para que el hijo no importe `tests.*`
(I-3). Reutilizan el harness de W0b; **no** lo modifican.

Puntos por stream (mismo vocabulario en las cuatro familias):

- `intent_antes`: corte ANTES del `os.replace` que publica el `INTENT` ⇒ no hay
  efecto durable que adjudicar (queda el `U` del BEGIN).
- `intent_despues`: corte DESPUÉS del `os.replace` del `INTENT` y ANTES del efecto
  físico ⇒ `NOT_APPLIED` replayable.
- `efecto_antes`: efecto físico YA aplicado, corte ANTES del `os.replace` de la
  publicación `APPLIED` ⇒ recovery re-adjudica `APPLIED` sin repetir.
- `efecto_despues`: publicación `APPLIED` YA durable ⇒ retry no re-ejecuta.

El crash point es determinista: se envuelve `os.replace` y se llama a `ctx.ready()`
en la ocurrencia/cara pedida; el padre mata al hijo bloqueado. Sin `sleep`.
"""

from __future__ import annotations

import hashlib
import json
import os
from contextlib import contextmanager as _contextmanager
from typing import Any

__all__ = ["crash_s", "crash_n", "crash_e", "crash_create"]

_CAMPAÑA = "campana_w6c"
_SID = "sesion-w6c"
_NUEVA = "sesion-w6c-nueva"
_CABECERA = b'{"tipo":"sesion","x":1}\n'
_TS = "2026-01-01T00:00:00+00:00"


class PuntoDesconocido(SystemExit):
    """El crash point no corresponde a este escenario."""


def _punto(args: dict) -> str:
    return os.environ.get("DM_R1_05_CRASH_POINT") or args.get("punto", "")


def _sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


@_contextmanager
def _crash_en(ctx: Any, operacion: str, cuando: str, objetivo: int = 1):
    """Envuelve ``os.<operacion>`` y llama a ``ctx.ready()`` en la ocurrencia pedida."""
    real = getattr(os, operacion)
    estado = {"n": 0}

    def envoltorio(*args: Any, **kwargs: Any) -> Any:
        estado["n"] += 1
        if estado["n"] == objetivo:
            if cuando == "antes":
                ctx.ready()
            else:
                resultado = real(*args, **kwargs)
                ctx.ready()
                return resultado
        return real(*args, **kwargs)

    setattr(os, operacion, envoltorio)
    try:
        yield
    finally:
        setattr(os, operacion, real)


def _montar(ctx: Any) -> None:
    """Crea la campaña mínima con `N`, `S` y un `M` v2 válido."""
    raiz = ctx.storage
    dir_campaña = raiz / "campañas" / _CAMPAÑA
    (dir_campaña / "narrativa").mkdir(parents=True, exist_ok=True)
    (dir_campaña / "narrativa" / "entradas.jsonl").write_bytes(b"")
    (raiz / "sesiones").mkdir(parents=True, exist_ok=True)
    (raiz / "sesiones" / f"{_SID}.jsonl").write_bytes(_CABECERA)
    m = {
        "id": "m1",
        "campaña_id": _CAMPAÑA,
        "fase_actual": "exploracion",
        "escena_actual": "",
        "turno": 0,
        "sesion_id": _SID,
        "sesion_bytes_confirmados": len(_CABECERA),
        "sesion_prefix_sha256": _sha256(_CABECERA),
        "narrativa_bytes_confirmados": 0,
        "narrativa_prefix_sha256": _sha256(b""),
        "version_schema": 3,
        "capitulo_id": "",
    }
    (dir_campaña / "estado_partida.json").write_text(json.dumps(m), encoding="utf-8")


def _co(ctx: Any, tipo: str = "NORMAL"):
    from dm_agent.estado.coordinador import (
        CoordinadorUnidad,
        EjecutorReplayReal,
        Llamador,
    )

    co = CoordinadorUnidad(
        ctx.storage, _CAMPAÑA, ejecutor_replay=EjecutorReplayReal(ctx.storage, _CAMPAÑA)
    )
    objetivo = _NUEVA if tipo == "CONTROL_NUEVA" else _SID
    co.begin_unidad(
        tipo,
        sesion_predecesora_id=_SID,
        sesion_objetivo_id=objetivo,
        llamador=Llamador.EXTERNO,
    )
    return co


def _flujo(
    ctx: Any,
    preparar: Any,
    ejecutar: Any,
    punto: str,
    *,
    tipo: str = "NORMAL",
    intent_objetivo: int = 1,
) -> None:
    """Ejecuta el flujo prepare/execute/publish con el corte pedido.

    `intent_objetivo` es la ocurrencia de `os.replace` que publica el INTENT del
    **efecto**: 1 para las operaciones dueñas de su efecto (S/N/CREATE); 2 para E, que
    publica primero su contenedora y luego la suboperación con el efecto.
    """
    _montar(ctx)
    co = _co(ctx, tipo)
    if punto == "intent_antes":
        with _crash_en(ctx, "replace", "antes", objetivo=intent_objetivo):
            preparar(co)
    elif punto == "intent_despues":
        with _crash_en(ctx, "replace", "despues", objetivo=intent_objetivo):
            preparar(co)
    elif punto == "efecto_antes":
        handle = preparar(co)
        ejecutar(co, handle)
        with _crash_en(ctx, "replace", "antes"):
            co.publicar_efecto(handle)
    elif punto == "efecto_despues":
        handle = preparar(co)
        ejecutar(co, handle)
        with _crash_en(ctx, "replace", "despues"):
            co.publicar_efecto(handle)
    else:
        raise PuntoDesconocido(f"punto desconocido para W6: {punto!r}")


def crash_s(ctx: Any, args: dict) -> None:
    """Productor S: corta en la frontera pedida (INTENT / efecto)."""
    _flujo(
        ctx,
        lambda co: co.preparar_s_user("hola", timestamp=_TS),
        lambda co, h: co.ejecutar_efecto(h),
        _punto(args),
    )


def crash_n(ctx: Any, args: dict) -> None:
    """Productor N: corta en la frontera pedida."""
    from dm_agent.esquemas.narrativa import EntradaNarrativa

    def preparar(co: Any):
        return co.preparar_n(
            EntradaNarrativa(
                id="n1", timestamp=_TS, campaña_id=_CAMPAÑA, tipo="nota", contenido="hola"
            )
        )

    _flujo(ctx, preparar, lambda co, h: co.ejecutar_efecto(h), _punto(args))


def crash_e(ctx: Any, args: dict) -> None:
    """Productor E: corta en la frontera pedida."""
    from dm_agent.esquemas.evento import Evento

    def preparar(co: Any):
        return co.preparar_evento(
            [Evento(id="ev1", tipo="dano_aplicado", tool="x", datos={}, timestamp=_TS)]
        )

    # E publica PRIMERO la contenedora y DESPUÉS la suboperación del efecto: el INTENT
    # del efecto es la SEGUNDA `os.replace`.
    _flujo(
        ctx,
        preparar,
        lambda co, h: co.ejecutar_efecto(h),
        _punto(args),
        intent_objetivo=2,
    )


def crash_create(ctx: Any, args: dict) -> None:
    """Productor CREATE: corta en la frontera pedida (unidad `CONTROL_NUEVA`)."""

    def preparar(co: Any):
        return co.preparar_create(
            ruta=f"sesiones/{_NUEVA}.jsonl", id_esperado=_NUEVA, timestamp=_TS
        )

    _flujo(
        ctx,
        preparar,
        lambda co, h: co.ejecutar_efecto(h),
        _punto(args),
        tipo="CONTROL_NUEVA",
    )
