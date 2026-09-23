"""Entrypoint **del hijo** del crash harness de R1-05 (W0b).

Este módulo se ejecuta en un proceso Python **real** lanzado por
``scripts.r1_05.crash_harness.arrancar_escenario``. Su trabajo es ejecutar un
*escenario* determinista que toca disco y, cuando el escenario lo pida, señalizar
al padre que alcanzó un **crash point** y **bloquearse** hasta que el padre lo mate.

Por qué existe (I-3). Los tests de ``tests/**`` tienen prohibido ``subprocess`` y
toda la familia de *process spawning* (``scripts/_regreso/supresion.py``). La
orquestación de procesos vive en este paquete bajo ``scripts/``; el hijo es código
de test-support, **no** producto.

Protocolo de handshake (explícito, sin ``sleep`` como sincronización primaria):

- El padre crea dos *pipes* y los pasa como descriptores heredados por entorno:
  - ``DM_R1_05_READY_FD``: extremo de **escritura**; el hijo escribe ``READY\\n``
    exactamente cuando el escenario llama a ``ctx.ready()``.
  - ``DM_R1_05_CONTROL_FD``: extremo de **lectura**; tras escribir ``READY`` el
    hijo **bloquea** en ``os.read`` esperando un byte del padre. El padre **no**
    envía nunca ese byte en un escenario de crash: mata al hijo mientras está
    bloqueado, de modo que el código *posterior* al crash point no puede
    ejecutarse por carrera.
- ``DM_R1_05_STORAGE``: directorio de storage temporal (``tmp_path``) que el
  escenario recibe.
- ``argv[1]``: especificación del escenario (nombre builtin o ``modulo:callable``).
- ``argv[2]``: JSON opcional con argumentos del escenario.

Determinismo de bytes. El escenario decide cuándo hacer ``flush``/``fsync``; las
funciones «durables» de ``ChildContext`` hacen ambos antes de escribir ``READY``.
Así, «bytes pre-crash» es un conjunto exacto y «bytes post-crash» es el que sólo
se escribiría tras volver de ``ctx.ready()`` (imposible tras un SIGKILL).
"""

from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path


class ContextoHijo:
    """Contexto que el escenario recibe en el proceso hijo.

    Expone el storage temporal y las primitivas de sincronización con el padre.
    No conoce semántica de R1-05: sólo disco y el handshake.
    """

    def __init__(self, storage: Path, ready_fd: int, control_fd: int) -> None:
        self.storage = storage
        self._ready_fd = ready_fd
        self._control_fd = control_fd
        self._anunciado = False

    def escribir_durable(self, nombre: str, datos: bytes) -> Path:
        """Escribe ``datos`` en ``storage/nombre`` con ``flush`` + ``fsync``.

        Devuelve la ruta escrita. Es la primitiva que los escenarios de «bytes
        pre-crash sobreviven» usan para garantizar que lo escrito está en disco
        antes de que el padre mate al hijo.
        """
        self.storage.mkdir(parents=True, exist_ok=True)
        ruta = self.storage / nombre
        with ruta.open("wb") as f:
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        return ruta

    def escribir_no_durable(self, nombre: str, datos: bytes) -> Path:
        """Escribe ``datos`` **sin** ``fsync`` explícito (sólo ``close``).

        Se usa para el «post-crash» que el escenario nunca llega a ejecutar: el
        padre mata al hijo antes de que el código posterior al crash point corra.
        """
        self.storage.mkdir(parents=True, exist_ok=True)
        ruta = self.storage / nombre
        with ruta.open("wb") as f:
            f.write(datos)
        return ruta

    def ready(self) -> None:
        """Señaliza READY al padre y **bloquea** hasta que el padre actúe.

        Escribe ``READY\\n`` en el descriptor de readiness, lo cierra, y queda
        bloqueado en ``os.read`` del descriptor de control. En un escenario de
        crash el padre nunca escribe el byte de continuación: mata al hijo aquí.
        En un escenario de continuación, el padre escribe un byte y esta llamada
        retorna, permitiendo al escenario terminar normalmente.
        """
        if self._anunciado:
            return
        os.write(self._ready_fd, b"READY\n")
        os.close(self._ready_fd)
        self._anunciado = True
        # Bloqueo cooperativo: sólo retorna si el padre envía un byte. Jamás un
        # sleep: la sincronización es el propio bloqueo del descriptor.
        os.read(self._control_fd, 1)

    def cerrar_ready_sin_protocolo(self) -> None:
        """Cierra el canal READY **sin** emitir ``READY`` y queda bloqueado.

        Es el protocolo **defectuoso** que el harness debe detectar como
        ``ErrorProtocoloReady``: el hijo cierra su extremo de readiness (el padre
        observa EOF) pero **sigue vivo** (bloqueado en el canal de control). Se
        expone sólo para tests de protocolo; ningún escenario de crash legítimo la
        usa.
        """
        os.close(self._ready_fd)
        self._anunciado = True
        os.read(self._control_fd, 1)


def _contexto_desde_entorno() -> ContextoHijo:
    """Construye el ``ContextoHijo`` a partir de los descriptores heredados."""
    try:
        ready_fd = int(os.environ["DM_R1_05_READY_FD"])
        control_fd = int(os.environ["DM_R1_05_CONTROL_FD"])
    except (KeyError, ValueError) as exc:  # pragma: no cover - mala invocación
        raise SystemExit(f"crash_harness: falta descriptor de handshake: {exc}") from exc
    storage = Path(os.environ.get("DM_R1_05_STORAGE", ".")).resolve()
    return ContextoHijo(storage, ready_fd, control_fd)


# --------------------------------------------------------------------------- #
# Escenarios builtin (W0b). Waves posteriores pasan ``modulo:callable``.
# --------------------------------------------------------------------------- #


def escenario_normal(ctx: ContextoHijo, args: dict) -> None:
    """Escenario A: escribe un fichero durable y termina normalmente.

    No llama a ``ready()``: el hijo completa y sale con código 0.
    """
    nombre = args.get("nombre", "normal.txt")
    datos = args.get("datos", "hecho").encode("utf-8")
    ctx.escribir_durable(nombre, datos)


def escenario_crash_tras_marca(ctx: ContextoHijo, args: dict) -> None:
    """Escenarios B/C: prepara evidencia durable, READY, y queda bloqueado.

    El padre mata al hijo mientras ``ctx.ready()`` está bloqueado. El bloque
    ``finally`` posterior **no** se ejecuta: lo demuestra la evidencia física del
    escenario B (el fichero de cleanup nunca aparece).
    """
    nombre = args.get("nombre", "pre_crash.txt")
    datos = args.get("datos", "antes").encode("utf-8")
    rastro_cleanup = args.get("rastro_cleanup", "cleanup.txt")
    try:
        ctx.escribir_durable(nombre, datos)
        ctx.ready()  # bloquea; el padre mata aquí
        # Todo lo que sigue es inalcanzable tras un SIGKILL en ready().
    finally:
        # Si el hard-kill es real, este bloque NO corre (no hay cleanup
        # cooperativo). El escenario B aserta la ausencia de este fichero.
        ctx.escribir_durable(rastro_cleanup, b"cleanup-corrio")


def escenario_crash_sin_post(ctx: ContextoHijo, args: dict) -> None:
    """Escenario D: READY antes de escribir los bytes post-crash.

    Deja una marca pre-crash durable, señaliza READY y bloquea. Los bytes
    «post-crash» sólo se escribirían tras volver de ``ready()`` (requiere que el
    padre continúe, cosa que en D no ocurre): el escenario D aserta su ausencia.
    """
    nombre_pre = args.get("nombre_pre", "pre_crash.txt")
    datos_pre = args.get("datos_pre", "antes").encode("utf-8")
    nombre_post = args.get("nombre_post", "post_crash.txt")
    datos_post = args.get("datos_post", "despues").encode("utf-8")
    ctx.escribir_durable(nombre_pre, datos_pre)
    ctx.ready()
    ctx.escribir_no_durable(nombre_post, datos_post)


def escenario_falla_antes_de_ready(ctx: ContextoHijo, args: dict) -> None:
    """Escenario E: falla **antes** de READY.

    El hijo escribe el fallo a stderr y sale con el código indicado, sin
    ``ready()``. El padre debe diagnosticarlo de inmediato (no un timeout opaco).
    """
    mensaje = args.get("mensaje", "fallo inyectado antes de ready")
    codigo = int(args.get("codigo", 7))
    print(f"escenario_falla_antes_de_ready: {mensaje}", file=sys.stderr)
    raise SystemExit(codigo)


def escenario_protocolo_defectuoso(ctx: ContextoHijo, args: dict) -> None:
    """R5: cierra READY **sin** el protocolo y queda vivo (bloqueado).

    Protocolo defectuoso que el padre debe clasificar como ``ErrorProtocoloReady``
    (no ``FalloAntesDeReady``: el hijo no terminó) y limpiar de forma acotada.
    """
    ctx.cerrar_ready_sin_protocolo()


def escenario_continuar_tras_ready(ctx: ContextoHijo, args: dict) -> None:
    """Continúa tras READY y escribe el artefacto post (camino ``continuar()``).

    Prueba el camino normal tras READY: el escenario señaliza READY, el padre
    envía el byte de control (``continuar()``) y el escenario completa, dejando
    evidencia post-crash en disco. Es el camino que el escenario ``normal`` **no**
    ejercita (no llama a ``ready()``).
    """
    nombre_pre = args.get("nombre_pre", "pre_crash.txt")
    nombre_post = args.get("nombre_post", "post_crash.txt")
    ctx.escribir_durable(nombre_pre, b"antes")
    ctx.ready()
    ctx.escribir_durable(nombre_post, b"despues")


_ESCENARIOS_BUILTIN = {
    "normal": escenario_normal,
    "crash_tras_marca": escenario_crash_tras_marca,
    "crash_sin_post": escenario_crash_sin_post,
    "falla_antes_de_ready": escenario_falla_antes_de_ready,
    "protocolo_defectuoso": escenario_protocolo_defectuoso,
    "continuar_tras_ready": escenario_continuar_tras_ready,
}


def _resolver_escenario(spec: str):
    """Devuelve el callable del escenario a partir de su especificación.

    ``spec`` puede ser un nombre builtin (``"normal"``, …) o ``modulo:callable``
    (``"tests.mi_modulo:mi_escenario"``), que permite a waves posteriores definir
    escenarios propios sin tocar este runner.
    """
    if ":" in spec:
        modulo_nombre, _, callable_nombre = spec.partition(":")
        modulo = importlib.import_module(modulo_nombre)
        return getattr(modulo, callable_nombre)
    try:
        return _ESCENARIOS_BUILTIN[spec]
    except KeyError as exc:
        raise SystemExit(f"crash_harness: escenario desconocido {spec!r}") from exc


def main(argv: list[str] | None = None) -> int:
    """Ejecuta el escenario indicado en ``argv`` con el contexto de handshake."""
    argv = sys.argv if argv is None else argv
    if len(argv) < 2:
        raise SystemExit("uso: scenario_runner.py <escenario> [json_args]")
    spec = argv[1]
    args = json.loads(argv[2]) if len(argv) > 2 else {}
    if not isinstance(args, dict):
        raise SystemExit("crash_harness: los args del escenario deben ser un objeto JSON")

    ctx = _contexto_desde_entorno()
    escenario = _resolver_escenario(spec)
    escenario(ctx, args)
    return 0


if __name__ == "__main__":  # pragma: no cover - se ejecuta como hijo, no en pytest
    raise SystemExit(main())
