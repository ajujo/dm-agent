"""Escenarios de crash **reales** del coordinador R1-05 (W4, NK7.3/NK6.1/NK8.2).

Se ejecutan en el proceso **hijo** del crash harness (``crash_harness.py`` →
``scenario_runner.py``), resueltos por ``"modulo:callable"``. Viven fuera de
``tests/**`` porque el hijo no puede importar ``tests.*`` (I-3).

Qué demuestran. Que ante un ``SIGKILL`` en una frontera concreta de una operación
del coordinador, el estado **físico observable por un proceso nuevo** coincide con
la ventana de crash de NK14/NK7.3:

- ``BEGIN``: antes de publicar ``U`` no hay pending; después existe completo (nunca
  parcial).
- ``PUBLICAR_EFECTO_APLICADO``: ``APPLIED`` y la frontera avanzada quedan juntos o
  ninguno; **nunca** un JSON híbrido (``APPLIED`` con frontera stale, C-8).
- **crash entre el efecto físico y la publicación**: ``U`` sigue sin ``APPLIED``,
  pero la prueba física ya existe ⇒ la re-adjudicación posterior da ``APPLIED``
  sin un segundo replay (NK6.2).

Mecanismo. El escenario lee ``DM_R1_05_CRASH_POINT`` y envuelve ``os.replace``
(publicación atómica de ``U``) o ``os.link`` (creación exclusiva) para, al
alcanzarlos, llamar a ``ctx.ready()``: señaliza READY y **bloquea**; el padre mata
al hijo mientras está bloqueado. Sin ``sleep``: el punto es determinista.
"""

from __future__ import annotations

import os
from contextlib import contextmanager as _contextmanager
from typing import Any

__all__ = ["crash_begin", "crash_publicar_aplicado"]

_CAMPAÑA = "campana_w4"
_SID = "sesion-w4"
_CABECERA = b'{"tipo":"sesion","campa\xc3\xb1a_id":"campana_w4","timestamp":"t"}\n'


class PuntoDesconocido(SystemExit):
    """El ``DM_R1_05_CRASH_POINT`` no corresponde a este escenario."""


def _punto(args: dict) -> str:
    return os.environ.get("DM_R1_05_CRASH_POINT") or args.get("punto", "")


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


def _montar_campaign(ctx: Any) -> None:
    """Crea la campaña mínima con `N`, `S` y un `M` válido (persistencia real)."""
    raiz = ctx.storage
    dir_campaña = raiz / "campañas" / _CAMPAÑA
    (dir_campaña / "narrativa").mkdir(parents=True, exist_ok=True)
    (dir_campaña / "narrativa" / "entradas.jsonl").write_bytes(b"")
    (raiz / "sesiones").mkdir(parents=True, exist_ok=True)
    (raiz / "sesiones" / f"{_SID}.jsonl").write_bytes(_CABECERA)
    # `M` v2 mínimo (para el `prueba_manifest` del BEGIN).
    import json

    m = {
        "id": "m1",
        "campaña_id": _CAMPAÑA,
        "fase_actual": "exploracion",
        "escena_actual": "",
        "turno": 0,
        "sesion_id": _SID,
        "sesion_bytes_confirmados": len(_CABECERA),
        "sesion_prefix_sha256": _sha256(_CABECERA),
        "version_schema": 3,
        "capitulo_id": "",
    }
    (dir_campaña / "estado_partida.json").write_text(json.dumps(m), encoding="utf-8")


def _sha256(datos: bytes) -> str:
    import hashlib

    return hashlib.sha256(datos).hexdigest()


def crash_begin(ctx: Any, args: dict) -> None:
    """Crash en una frontera de ``begin_unidad`` (publicación de `U`).

    Puntos:

    - ``antes``: antes de ``os.link`` (publicación exclusiva) ⇒ sin ``U``.
    - ``despues``: tras ``os.link`` ⇒ ``U`` completa (nunca parcial).
    """
    _montar_campaign(ctx)
    from dm_agent.estado.coordinador import CoordinadorUnidad, Llamador

    co = CoordinadorUnidad(ctx.storage, _CAMPAÑA)
    punto = _punto(args)
    if punto == "antes":
        with _crash_en(ctx, "link", "antes"):
            co.begin_unidad(
                "NORMAL",
                sesion_predecesora_id=_SID,
                sesion_objetivo_id=_SID,
                llamador=Llamador.EXTERNO,
            )
    elif punto == "despues":
        with _crash_en(ctx, "link", "despues"):
            co.begin_unidad(
                "NORMAL",
                sesion_predecesora_id=_SID,
                sesion_objetivo_id=_SID,
                llamador=Llamador.EXTERNO,
            )
    else:
        raise PuntoDesconocido(f"punto desconocido para crash_begin: {punto!r}")


def crash_publicar_aplicado(ctx: Any, args: dict) -> None:
    """Crash en una frontera de ``publicar_efecto_aplicado`` (NK7.3).

    Monta una `U` con un efecto `APPEND_BACKED` sobre `N` ya **físicamente escrito**
    (crash entre el efecto físico y la publicación, NK6.2), y corta en:

    - ``antes``: antes de ``os.replace`` ⇒ `U` sigue sin `APPLIED` (old completo).
    - ``despues``: tras ``os.replace`` ⇒ `U` con `APPLIED` (new completo) o old;
      nunca híbrido.
    """
    _montar_campaign(ctx)
    import json

    from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
    from dm_agent.estado.clasificadores import Clasificacion
    from dm_agent.estado.coordinador import CoordinadorUnidad, Llamador

    co = CoordinadorUnidad(ctx.storage, _CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=_SID,
        sesion_objetivo_id=_SID,
        llamador=Llamador.EXTERNO,
    )
    ctx_ = co.contexto
    assert ctx_ is not None
    op_id = ctx_.preparar_operacion_contenedora("lote", artefactos=[])
    artefacto = f"campañas/{_CAMPAÑA}/narrativa/entradas.jsonl"
    segmento = b'{"tipo":"narrativa","x":1}\n'
    sub_id = ctx_.preparar_suboperacion(
        op_id,
        clase="APPEND_BACKED",
        nombre="n.registrar",
        prueba=_prueba_append(artefacto, segmento, offset_inicial=0),
        datos_replay={"payload_destino": segmento.hex()},
        artefactos=[artefacto],
        after_state=_after_state_n(artefacto, segmento, offset_inicial=0),
    )
    # El efecto físico se ejecuta AHORA (esta es la ventana NK6.2).
    (ctx.storage / artefacto).write_bytes(segmento)
    del sub_id

    u = co.leer_unidad()
    punto = _punto(args)
    if punto == "antes":
        with _crash_en(ctx, "replace", "antes"):
            co.publicar_efecto_aplicado(u, 0, Clasificacion.APPLIED)
    elif punto == "despues":
        with _crash_en(ctx, "replace", "despues"):
            co.publicar_efecto_aplicado(u, 0, Clasificacion.APPLIED)
    else:
        raise PuntoDesconocido(f"punto desconocido para crash_publicar_aplicado: {punto!r}")
    _ = (FICHERO_TURNO_PENDIENTE, json)


def _prueba_append(artefacto: str, segmento: bytes, *, offset_inicial: int) -> Any:
    from dm_agent.esquemas.unidad import PruebaAppendReplayable

    return PruebaAppendReplayable(
        artefacto=artefacto,
        offset_inicial=offset_inicial,
        bytes_len=len(segmento),
        payload_sha256=_sha256(segmento),
        offset_final_esperado=offset_inicial + len(segmento),
        bytes_canonicos_hex=segmento.hex(),
    )


def _after_state_n(artefacto: str, segmento: bytes, *, offset_inicial: int) -> Any:
    from dm_agent.esquemas.unidad import AfterStateSessionPrefix, SessionFrontier

    offset_final = offset_inicial + len(segmento)
    prefijo = (b"\x00" * offset_inicial) + segmento
    fr = SessionFrontier(
        session_id=_SID,
        ruta_relativa=artefacto,
        byte_offset=offset_final,
        prefix_sha256=_sha256(prefijo),
        identidad="n",
        rol="sesion_objetivo",
    )
    return AfterStateSessionPrefix(writer_family="Sesion", identidad="n", frontera_esperada=fr)


#: Mapa de puntos por escenario (documentación + validación temprana).
PUNTOS_BEGIN = ("antes", "despues")
PUNTOS_PUBLICAR = ("antes", "despues")
