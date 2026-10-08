"""Escenarios de crash **reales** del COMMIT R1-05 (W5, NK9.2/NK9.4/NK14).

Se ejecutan en el proceso **hijo** del crash harness (``crash_harness.py`` →
``scenario_runner.py``). Viven fuera de ``tests/**`` porque el hijo no puede importar
``tests.*`` (I-3).

Qué demuestran. Que ante un ``SIGKILL`` en la frontera del orden real R0-03
(estado **antes** del evento), el estado **físico observable por un proceso nuevo**
coincide con la fila de NK14/NK9.4:

- ``antes_m``: antes del ``os.replace`` de `M` ⇒ `M` predecesor, `C.id ∉ E`
  (``PREDECESSOR``).
- ``despues_m``: tras el ``os.replace`` de `M` y **antes** del append de `C` ⇒
  `M == TARGET`, `C.id ∉ E`, `E` termina en `O` (``COMMIT_PENDIENTE``).
- ``despues_c``: tras el ``os.fsync`` del append de `C` ⇒ el commit físico YA está
  demostrado (``TARGET``); el cleanup de `U` puede no haberse hecho.

Mecanismo. El escenario lee ``DM_R1_05_CRASH_POINT`` y envuelve ``os.replace`` (la
publicación atómica de `M`) o ``os.fsync`` (el append durable de `C`), llamando a
``ctx.ready()`` en la ocurrencia pedida: señaliza READY y **bloquea**; el padre mata
al hijo. Sin ``sleep``: el punto es determinista.
"""

from __future__ import annotations

import hashlib
import json
import os
from contextlib import contextmanager as _contextmanager
from typing import Any

__all__ = ["crash_commit"]

_CAMPAÑA = "campana_w5c"
_SID = "sesion-w5c"
_CABECERA = b'{"tipo":"sesion","x":1}\n'
_SEGMENTO = b'{"tipo":"assistant","content":"x"}\n'
_TIMESTAMP = "2026-01-01T00:00:00+00:00"


class PuntoDesconocido(SystemExit):
    """El ``DM_R1_05_CRASH_POINT`` no corresponde a este escenario."""


def _punto(args: dict) -> str:
    return os.environ.get("DM_R1_05_CRASH_POINT") or args.get("punto", "")


def _sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


@_contextmanager
def _crash_en(ctx: Any, operacion: str, cuando: str, objetivo: int = 1):
    """Envuelve ``os.<operacion>`` y llama a ``ctx.ready()`` en la ocurrencia pedida.

    ``cuando == "antes"`` llama a ``ready()`` **antes** de la operación real
    (bloquea ⇒ el proceso muere sin completarla); ``cuando == "despues"`` la ejecuta
    y luego señaliza (bloquea ⇒ muere con la operación ya aplicada).
    """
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


def _montar_campaign(ctx: Any) -> None:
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


def _unidad_lista(ctx: Any) -> Any:
    """Abre una unidad `NORMAL` elegible para commit (todos `APPLIED`, fase `COMPLETA`)."""
    from dm_agent.esquemas.unidad import FaseEjecucion
    from dm_agent.estado.clasificadores import Clasificacion
    from dm_agent.estado.coordinador import CoordinadorUnidad, Llamador

    raiz = ctx.storage
    co = CoordinadorUnidad(raiz, _CAMPAÑA)
    co.begin_unidad(
        "NORMAL", sesion_predecesora_id=_SID, sesion_objetivo_id=_SID, llamador=Llamador.EXTERNO
    )
    ctx_ = co.contexto
    assert ctx_ is not None
    op = ctx_.preparar_operacion_contenedora("lote", artefactos=[])
    sub = ctx_.preparar_suboperacion_append(
        op,
        nombre="S.assistant",
        artefacto=f"sesiones/{_SID}.jsonl",
        bytes_canonicos=_SEGMENTO,
        offset_inicial=len(_CABECERA),
        prefijo_sellado=_CABECERA + _SEGMENTO,
        session_id=_SID,
    )
    u = co.leer_unidad()
    seq = next(s.efecto.effect_seq for s in u.suboperaciones if s.subop_id == sub)
    (raiz / "sesiones" / f"{_SID}.jsonl").write_bytes(_CABECERA + _SEGMENTO)
    co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    base = co.leer_unidad()
    nuevo = base.model_copy(deep=True)
    nuevo.fase_ejecucion = FaseEjecucion.COMPLETA
    co._publicar_unidad(nuevo, base_esperada=base)
    return co


def crash_commit(ctx: Any, args: dict) -> None:
    """Crash en una frontera del COMMIT (NK9.2/NK9.4).

    Puntos:

    - ``antes_m``: antes del ``os.replace`` de `M` ⇒ ``PREDECESSOR``.
    - ``despues_m``: tras ``os.replace`` de `M`, antes del append de `C`
      ⇒ ``COMMIT_PENDIENTE``.
    - ``despues_c``: tras el ``os.fsync`` del append de `C` ⇒ ``TARGET``.
    """
    _montar_campaign(ctx)
    co = _unidad_lista(ctx)
    punto = _punto(args)
    u = co.leer_unidad()
    if punto == "antes_m":
        # `os.replace` #1 es la publicación de la `U` `CLASE-B` (PREPARE); #2 es la
        # publicación de `M` (R0-03 paso 3).
        with _crash_en(ctx, "replace", "antes", objetivo=2):
            co.commit_unidad(u, timestamp=_TIMESTAMP)
    elif punto == "despues_m":
        with _crash_en(ctx, "replace", "despues", objetivo=2):
            co.commit_unidad(u, timestamp=_TIMESTAMP)
    elif punto == "despues_c":
        # `os.fsync`: #1 temp de `U`, #2 dir de `U`, #3 pendiente R0-03, #4 temp de `M`,
        # #5 dir de `M`, #6 append de `C`. El `#5 dir de M` es la barrera de durabilidad
        # del writer de `estado_partida.json` (R1-06 W3 M-2, plan §8 W3 M-5).
        with _crash_en(ctx, "fsync", "despues", objetivo=6):
            co.commit_unidad(u, timestamp=_TIMESTAMP)
    else:
        raise PuntoDesconocido(f"punto desconocido para crash_commit: {punto!r}")


#: Puntos válidos del escenario.
PUNTOS_COMMIT = ("antes_m", "despues_m", "despues_c")
