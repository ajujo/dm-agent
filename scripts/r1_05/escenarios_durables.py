"""Escenarios de crash **reales** para las primitivas durables de W2a (R1-05).

Se ejecutan en el proceso **hijo** del crash harness
(``scripts/r1_05/crash_harness.py`` → ``scripts/r1_05/scenario_runner.py``), que
los resuelve por ``"modulo:callable"``. Viven fuera de ``tests/**`` porque el
hijo **no** puede importar ``tests.*`` (su ``sys.path[0]`` es ``scripts/r1_05/``) y
porque I-3 prohíbe la orquestación de procesos dentro de ``tests/**``.

Qué demuestran. Que el estado **físico observable por un proceso nuevo** tras un
``SIGKILL`` en una frontera concreta de una primitiva coincide con la ventana de
crash de NK14: el destino nunca queda parcial, el ``.tmp`` residual es adjudicable
y la publicación ocurre o no ocurre completa. **No** demuestran tolerancia a
pérdida de energía: ``SIGKILL`` no simula caída de kernel ni pérdida de caché
volátil del dispositivo; sólo mata el proceso de usuarios (sin cleanup
cooperativo), dejando el estado que el kernel ya tiene en su caché.

Mecanismo de crash point. El escenario lee ``DM_R1_05_CRASH_POINT`` y envuelve la
operación de ``os`` correspondiente para, al alcanzarla, llamar a ``ctx.ready()``:
señaliza READY y **bloquea** en el pipe de control; el padre (el test) lo mata
mientras está bloqueado. No hay ``sleep`` ni carrera: el punto es determinista.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from contextlib import contextmanager as _contextmanager
from contextlib import nullcontext
from typing import Any

__all__ = ["crash_actualizar", "crash_crear", "crash_eliminar"]

# Nota: este módulo **no** importa ``scripts.r1_05.scenario_runner``. El hijo del
# harness arranca con ``sys.path[0] == scripts/r1_05/`` (la raíz del repo no está en
# ``sys.path``), y ``scripts/`` es un paquete de namespace: importar
# ``scripts.r1_05.*`` exigiría un bootstrap de ``sys.path`` o una supresión del
# linter (Zona B congelada). El contexto del hijo se consume por *duck typing*
# (``storage``, ``escribir_durable``, ``ready``): no hace falta el tipo concreto.


class PuntoDesconocido(SystemExit):
    """El ``DM_R1_05_CRASH_POINT`` no corresponde a este escenario."""


def _preparar_destino(ctx: Any, ruta: str, contenido_previo: str | None) -> None:
    """Deja, si se pide, un destino previo **durable** antes de la operación.

    Permite asertar la propiedad «el destino antiguo queda intacto antes de la
    publicación»: si el escenario no prepara nada, el destino no existe.
    """
    if contenido_previo is None:
        return
    ctx.escribir_durable(ruta, contenido_previo.encode("utf-8"))


@_contextmanager
def _crash_en(ctx: Any, disparador: Callable[..., bool | None], operacion: str):
    """Envuelve ``os.<operacion>`` y llama a ``ctx.ready()`` cuando ``disparador`` lo pide.

    ``disparador`` recibe ``(contador, args)`` y decide si este es el punto. Se
    evalúa **antes** de delegar si ``antes=True``, o **después** si no. El wrapper
    lleva el contador de llamadas a esa operación (1-based).
    """
    real = getattr(os, operacion)
    estado = {"n": 0}

    def envoltorio(*args: Any, **kwargs: Any) -> Any:
        estado["n"] += 1
        antes = disparador(estado["n"], args)
        if antes is True:
            ctx.ready()  # bloquea; el padre mata aquí (crash ANTES de esta operación)
        resultado = real(*args, **kwargs)
        if antes is False:
            ctx.ready()  # bloquea; el padre mata aquí (crash DESPUÉS de esta operación)
        return resultado

    setattr(os, operacion, envoltorio)
    try:
        yield
    finally:
        setattr(os, operacion, real)


def _instalar_desde_punto(ctx: Any, punto: str, plan: dict[str, str]) -> Any:
    """Instala el intercept correspondiente a ``punto`` según el ``plan`` del escenario.

    ``plan`` mapea nombre de punto → ``"antes|despues:<operacion>[:ocurrencia]"``.
    Se lanza ``PuntoDesconocido`` si el punto no está en el plan (fail-closed: un
    crash point mal escrito no debe terminar en un verde silencioso).
    """
    if not punto:
        # Sin crash point: se ejecuta la primitiva completa (camino normal).
        return nullcontext()
    if punto not in plan:
        raise PuntoDesconocido(f"crash point desconocido: {punto!r} (plan: {sorted(plan)})")
    spec = plan[punto]
    momento, _, resto = spec.partition(":")
    operacion, _, ocurrencia_txt = resto.partition(":")
    objetivo = int(ocurrencia_txt) if ocurrencia_txt else 1
    antes = momento == "antes"

    def disparador(contador: int, _args: tuple[Any, ...]) -> bool | None:
        if contador != objetivo:
            return None
        return antes

    return _crash_en(ctx, disparador, operacion)


# --------------------------------------------------------------------------- #
# Escenarios
# --------------------------------------------------------------------------- #

#: Plan de crash points de `actualizar_pending_atomico_durable` (NK14):
#: write → fsync(fichero) → replace → fsync(directorio).
_PLAN_ACTUALIZAR = {
    "A0": "antes:fsync:1",  # tras escribir el tmp, antes de fsync del fichero
    "A1": "despues:fsync:1",  # tras fsync del fichero, antes de replace
    "A2": "despues:replace",  # tras publicar, antes del fsync de directorio
    "A3": "despues:fsync:2",  # tras fsync de directorio (primitiva completa)
}

#: Plan de crash points de `crear_pending_durable_exclusivo`:
#: write → fsync(fichero) → link → unlink(tmp) → fsync(directorio).
_PLAN_CREAR = {
    "C0": "antes:fsync:1",
    "C1": "despues:fsync:1",  # tras fsync del fichero, antes de publicar con link
    "C2": "despues:link",  # tras publicar, antes de borrar el tmp
    "C3": "despues:unlink",  # tras borrar el tmp, antes del fsync de directorio
    "C4": "despues:fsync:2",
}

#: Plan de crash points de `eliminar_pending_durable`: unlink → fsync(directorio).
_PLAN_ELIMINAR = {
    "U0": "antes:unlink",
    "U1": "despues:unlink",  # tras borrar, antes del fsync de directorio
    "U2": "despues:fsync:1",
}


def _punto(args: dict) -> str:
    """Lee el crash point de ``DM_R1_05_CRASH_POINT`` (o de los args del escenario)."""
    return os.environ.get("DM_R1_05_CRASH_POINT") or args.get("punto", "")


def crash_actualizar(ctx: Any, args: dict) -> None:
    """Crash determinista en una frontera de ``actualizar_pending_atomico_durable``."""
    from dm_agent.estado.io import actualizar_pending_atomico_durable

    ruta = args["nombre"]
    _preparar_destino(ctx, ruta, args.get("previo"))
    with _instalar_desde_punto(ctx, _punto(args), _PLAN_ACTUALIZAR):
        actualizar_pending_atomico_durable(ctx.storage / ruta, args["texto"])


def crash_crear(ctx: Any, args: dict) -> None:
    """Crash determinista en una frontera de ``crear_pending_durable_exclusivo``."""
    from dm_agent.estado.io import crear_pending_durable_exclusivo

    ruta = args["nombre"]
    _preparar_destino(ctx, ruta, args.get("previo"))
    with _instalar_desde_punto(ctx, _punto(args), _PLAN_CREAR):
        crear_pending_durable_exclusivo(ctx.storage / ruta, args["texto"])


def crash_eliminar(ctx: Any, args: dict) -> None:
    """Crash determinista en una frontera de ``eliminar_pending_durable``."""
    from dm_agent.estado.io import eliminar_pending_durable

    ruta = args["nombre"]
    _preparar_destino(ctx, ruta, args.get("previo"))
    with _instalar_desde_punto(ctx, _punto(args), _PLAN_ELIMINAR):
        eliminar_pending_durable(ctx.storage / ruta)
