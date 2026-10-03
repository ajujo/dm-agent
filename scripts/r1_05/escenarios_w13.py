"""Escenarios de crash **reales** de la matriz E2E acumulativa R1-05 (W13).

Se ejecutan en el proceso hijo del crash harness de W0b (``crash_harness.py`` →
``scenario_runner.py``) y viven bajo ``scripts/`` para que el hijo no importe
``tests.*`` (I-3). **Reutilizan** el harness externo de W0b; **no** lo modifican ni
crean un segundo harness.

Qué demuestran. Que la composición completa del borde productivo
(``SesionInteractiva`` → ``TurnoDurable`` → ``CoordinadorUnidad`` → writers reales)
converge tras un ``SIGKILL`` real en cada frontera atómica de NK14, sin pérdida,
duplicación, reordenamiento, commit doble ni bootstrap doble.

Cómo se inyecta la ventana (determinista, sin ``sleep``). El escenario envuelve un
método semántico del producto (``CoordinadorUnidad``/``TurnoDurable``) o una primitiva
de disco (``os.replace``/``os.fsync``) y llama a ``ctx.ready()`` en la ocurrencia pedida:
señaliza READY al padre y **bloquea**; el padre mata con ``SIGKILL``. Todo lo posterior
a ``ready()`` es inalcanzable: no hay cleanup cooperativo.

Este módulo **no** implementa producto: sólo monta fixtures y dirige el borde real.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

__all__ = ["turno_productivo", "startup_productivo"]

TS = "2026-01-01T00:00:00+00:00"
PJ = "pj:tyr"

#: Vocabulario de puntos de crash soportados por ``turno_productivo``.
PUNTOS = (
    "s_intent",  # INTENT del `S.user` durable, antes del efecto físico
    "s_effect",  # efecto físico de `S.user` escrito, antes de publicar APPLIED
    "s_applied",  # `S.user` APPLIED, antes del bucle del modelo
    "pre_commit",  # unidad COMPLETA, antes de `commit_unidad`
    "commit_antes_m",  # antes del `os.replace` de `M`
    "commit_despues_m",  # tras el `os.replace` de `M`, antes del append de `C`
    "commit_despues_c",  # tras el `fsync` del append de `C`
    "tool_plan",  # plan durable, antes de aplicar la invocación
    "tool_domain",  # dominio APPLIED, `S.tool_result` pendiente (ocurrencia `n`)
    "tool_two",  # T0 completo, antes de la 2.ª invocación del batch
)


class PuntoDesconocido(SystemExit):
    """El punto de crash pedido no pertenece a este escenario."""


# --------------------------------------------------------------------------- #
# Configuración y fixture
# --------------------------------------------------------------------------- #


def _escribir_config(ctx: Any) -> None:
    """Config mínima para que `SesionInteractiva` arranque sin red."""
    cfg = ctx.storage / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "modelos.json").write_text(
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
    (cfg / "perfiles.json").write_text(
        json.dumps(
            {
                "version": 1,
                "perfiles": {
                    "rapido": {
                        "endpoint": "l",
                        "modelo": "m",
                        "max_tokens": 64,
                        "temperatura": 0.7,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (cfg / "proyecto.json").write_text(
        json.dumps(
            {
                "nombre": "p",
                "perfil_por_defecto": "rapido",
                "rutas": {"storage": str(ctx.storage)},
            }
        ),
        encoding="utf-8",
    )


def _montar_campaña(ctx: Any, camp: str) -> str:
    """Campaña fresca clase A registrada y bootstrapeada (M v2 + sesión), por producto.

    Devuelve el `sesion_id` resultante.
    """
    from dm_agent.estado.coordinador import (
        CoordinadorUnidad,
        EjecutorReplayReal,
        bootstrap_clase_a,
    )

    dir_c = ctx.storage / "campañas" / camp
    (dir_c / "fichas").mkdir(parents=True, exist_ok=True)
    (dir_c / "narrativa").mkdir(parents=True, exist_ok=True)
    (ctx.storage / "sesiones").mkdir(parents=True, exist_ok=True)
    ctx.escribir_durable(
        f"campañas/{camp}/meta.json",
        json.dumps({"id": camp, "nombre": camp}).encode("utf-8"),
    )
    _escribir_config(ctx)
    co = CoordinadorUnidad(ctx.storage, camp, ejecutor_replay=EjecutorReplayReal(ctx.storage, camp))
    return bootstrap_clase_a(co, timestamp=TS).sesion_id


def _ficha() -> Any:
    from dm_agent.esquemas.ficha import Atributos, Ficha

    return Ficha(
        id=PJ,
        nombre="Tyr",
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16,
            destreza=12,
            constitucion=14,
            inteligencia=10,
            sabiduria=12,
            carisma=10,
        ),
        hp_max=20,
        hp_actual=0,
        ca=16,
        bonificador_competencia=2,
        xp=0,
        condiciones=[],
        inventario=[],
        notas="",
    )


class _Explosivo:
    """Cliente que aborta cualquier red: el arranque no debe llamar al modelo real."""

    def request(self, *a: Any, **k: Any) -> Any:  # pragma: no cover - inalcanzable
        raise AssertionError("el borde productivo no puede hacer red")

    def get(self, *a: Any, **k: Any) -> Any:  # pragma: no cover
        raise AssertionError("el borde productivo no puede hacer red")

    def post(self, *a: Any, **k: Any) -> Any:  # pragma: no cover
        raise AssertionError("el borde productivo no puede hacer red")


class _ClienteGuion:
    """Cliente LLM determinista: sirve respuestas de un guion sellado en los args."""

    def __init__(self, respuestas: list[Any]) -> None:
        from dm_agent.llm.cliente import RespuestaLLM, ToolCall

        self.respuestas: list[Any] = []
        for bruta in respuestas:
            if "tool_calls" in bruta and bruta["tool_calls"]:
                tcs = [
                    ToolCall(
                        id=tc.get("id") or f"call_{tc['nombre_api']}",
                        nombre_api=tc["nombre_api"],
                        argumentos=dict(tc.get("argumentos", {})),
                        argumentos_json=json.dumps(tc.get("argumentos", {})),
                    )
                    for tc in bruta["tool_calls"]
                ]
            else:
                tcs = []
            self.respuestas.append(
                RespuestaLLM(
                    content=bruta.get("content"),
                    tool_calls=tcs,
                )
            )

    def chat(self, messages: list[dict[str, Any]], **kwargs: Any) -> Any:
        if not self.respuestas:  # pragma: no cover - guion agotado
            raise AssertionError("guion LLM agotado en el hijo (no debe ocurrir)")
        return self.respuestas.pop(0)


def _sesion_productiva(ctx: Any, camp: str, guion: list[Any]) -> Any:
    """Construye el borde productivo real y le inyecta el cliente-guion."""
    from dm_agent.nucleo.bucle import SesionInteractiva

    si = SesionInteractiva(
        config_dir=ctx.storage / "config",
        http_client=_Explosivo(),
        storage_dir=ctx.storage,
        campaña=camp,
    )
    fake = _ClienteGuion(guion)
    si.cliente = fake
    si.resumidor.cliente = fake
    si.cierre.cliente = fake
    si.continuar_ultima()
    assert si.agente is not None, "el borde productivo no adjuntó agente"
    si.agente.cliente = fake
    return si


# --------------------------------------------------------------------------- #
# Inyección de crash
# --------------------------------------------------------------------------- #


@contextmanager
def _crash_metodo(
    ctx: Any, cls: Any, nombre: str, *, ocurrencia: int = 1, cuando: str = "antes"
) -> Iterator[None]:
    """Envuelve ``cls.nombre`` y llama a ``ctx.ready()`` en la ocurrencia/cara pedida."""
    real = getattr(cls, nombre)
    estado = {"n": 0}

    def envoltorio(self: Any, *a: Any, **k: Any) -> Any:
        estado["n"] += 1
        if estado["n"] == ocurrencia:
            if cuando == "antes":
                ctx.ready()
            else:
                r = real(self, *a, **k)
                ctx.ready()
                return r
        return real(self, *a, **k)

    setattr(cls, nombre, envoltorio)
    try:
        yield
    finally:
        setattr(cls, nombre, real)


@contextmanager
def _crash_os(
    ctx: Any, operacion: str, *, cuando: str = "antes", objetivo: int = 1
) -> Iterator[None]:
    """Envuelve ``os.<operacion>`` y llama a ``ctx.ready()`` en la ocurrencia/cara pedida."""
    real = getattr(os, operacion)
    estado = {"n": 0}

    def envoltorio(*a: Any, **k: Any) -> Any:
        estado["n"] += 1
        if estado["n"] == objetivo:
            if cuando == "antes":
                ctx.ready()
            else:
                r = real(*a, **k)
                ctx.ready()
                return r
        return real(*a, **k)

    setattr(os, operacion, envoltorio)
    try:
        yield
    finally:
        setattr(os, operacion, real)


@contextmanager
def _crash_commit(ctx: Any, punto: str) -> Iterator[None]:
    """Inyecta la ventana de COMMIT envolviendo ``CoordinadorUnidad.commit_unidad``.

    Los ordinales de ``os.replace``/``os.fsync`` dentro del COMMIT son los de
    NK9.2/R0-03 y coinciden con los ya verificados por W5.
    """
    from dm_agent.estado.coordinador import CoordinadorUnidad

    real = CoordinadorUnidad.commit_unidad

    def env(self: Any, *a: Any, **k: Any) -> Any:
        if punto == "commit_antes_m":
            with _crash_os(ctx, "replace", cuando="antes", objetivo=2):
                return real(self, *a, **k)
        if punto == "commit_despues_m":
            with _crash_os(ctx, "replace", cuando="despues", objetivo=2):
                return real(self, *a, **k)
        if punto == "commit_despues_c":
            # Tras el `fsync` del append de `C`. El `fsync` de directorio del writer de
            # `estado_partida.json` (R1-06 W3 M-2) añade un `os.fsync` (`#5 dir de M`),
            # así que el append de `C` pasa a ser el `#6`.
            with _crash_os(ctx, "fsync", cuando="despues", objetivo=6):
                return real(self, *a, **k)
        raise PuntoDesconocido(f"punto de commit desconocido: {punto!r}")

    CoordinadorUnidad.commit_unidad = env
    try:
        yield
    finally:
        CoordinadorUnidad.commit_unidad = real


@contextmanager
def _inyectar(ctx: Any, punto: str) -> Iterator[None]:
    """Instala la ventana de crash semántica pedida (context manager)."""
    from dm_agent.estado.coordinador import CoordinadorUnidad
    from dm_agent.nucleo.turno_durable import TurnoDurable

    if punto == "s_intent":
        with _crash_metodo(ctx, CoordinadorUnidad, "ejecutar_efecto", ocurrencia=1):
            yield
    elif punto == "s_effect":
        with _crash_metodo(ctx, CoordinadorUnidad, "publicar_efecto", ocurrencia=1):
            yield
    elif punto == "s_applied":
        with _crash_metodo(ctx, TurnoDurable, "_bucle_llm", ocurrencia=1):
            yield
    elif punto == "pre_commit":
        with _crash_metodo(ctx, CoordinadorUnidad, "commit_unidad", ocurrencia=1):
            yield
    elif punto in ("commit_antes_m", "commit_despues_m", "commit_despues_c"):
        with _crash_commit(ctx, punto):
            yield
    elif punto == "tool_plan":
        with _crash_metodo(ctx, CoordinadorUnidad, "ejecutar_invocacion", ocurrencia=1):
            yield
    elif punto == "tool_two":
        with _crash_metodo(ctx, TurnoDurable, "_aplicar_invocacion", ocurrencia=2):
            yield
    elif punto == "tool_domain":
        with _crash_metodo(ctx, CoordinadorUnidad, "_producir_por_seq", ocurrencia=3):
            yield
    else:
        raise PuntoDesconocido(f"punto desconocido: {punto!r}")


# --------------------------------------------------------------------------- #
# Escenarios
# --------------------------------------------------------------------------- #


def turno_productivo(ctx: Any, args: dict) -> None:
    """Proceso 1: ejecuta un turno por el borde productivo con un crash inyectado.

    ``args``:

    - ``campaña_id``: campaña a montar fresca (clase A) y bootstrapear.
    - ``punto``: ventana de crash (ver ``PUNTOS``).
    - ``guion``: lista de respuestas LLM (``content`` y/o ``tool_calls``).
    - ``tipo``: ``"normal"`` (por defecto) o ``"tool"`` (una tool directa).
    - ``herramienta``: nombre API de la tool directa (sólo ``tipo="tool"``).
    """
    camp = args["campaña_id"]
    punto = args["punto"]
    if punto not in PUNTOS:
        raise PuntoDesconocido(f"punto no soportado: {punto!r}")
    _montar_campaña(ctx, camp)

    from dm_agent.estado.gestor import GestorEstado

    GestorEstado(ctx.storage).guardar_ficha(camp, _ficha())

    si = _sesion_productiva(ctx, camp, args.get("guion", [{"content": "listo"}]))
    tipo = args.get("tipo", "normal")
    with _inyectar(ctx, punto):
        if tipo == "tool":
            si.ejecutar_tool_manual(
                f"{args['herramienta']} "
                + json.dumps(
                    {
                        "campaña_id": camp,
                        "personaje_id": PJ,
                        "tipo_preferido": "captura",
                    }
                )
            )
        else:
            si.procesar(args.get("texto", "hola"))
    # Si llegamos aquí, el punto no se alcanzó: escenario inválido.
    raise SystemExit(f"el punto de crash {punto!r} no se alcanzó")


def startup_productivo(ctx: Any, args: dict) -> None:
    """Proceso 2/3: arranque/recovery por el borde productivo real.

    ``args``:

    - ``campaña_id``: campaña a arrancar.
    - ``guion``: respuestas LLM para la recovery / el turno siguiente.
    - ``accion``: ``"recuperar"`` (procesar un turno nuevo, forzando la recovery antes),
      ``"solo_arranque"`` (construir y continuar la sesión, sin turno) o
      ``"esperar_error"`` (se espera un fail-closed de arranque).
    - ``texto``: texto del turno nuevo (``accion="recuperar"``).
    """
    from dm_agent.nucleo.bucle import ErrorResolucionCampaña

    camp = args["campaña_id"]
    accion = args.get("accion", "recuperar")
    guion = args.get("guion", [{"content": "recuperado"}])

    if accion == "esperar_error":
        try:
            _sesion_productiva(ctx, camp, guion)
        except ErrorResolucionCampaña as exc:
            print(f"RESULT:error:{exc}")
            ctx.ready()
            return
        print("RESULT:sin_error")
        ctx.ready()
        return

    si = _sesion_productiva(ctx, camp, guion)
    if accion == "recuperar":
        salida = si.procesar(args.get("texto", "siguiente"))
        print(f"RESULT:ok:{salida}")
    else:
        print("RESULT:arranque_ok")
    ctx.ready()
