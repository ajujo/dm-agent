"""Orquestación **del padre** del crash harness de R1-05 (W0b).

Arranca procesos Python **reales**, sincroniza con ellos por un *handshake*
explícito de descriptores, los mata de forma abrupta (``SIGKILL``) cuando el
escenario alcanza un crash point, y recoge el resultado para que el test inspeccione
el disco físico. Es la pieza que permite a las waves posteriores (W2a, W4-W13)
demostrar propiedades de durabilidad ante terminación real del proceso — no
simulada por ``monkeypatch``.

Por qué vive aquí (I-3). ``scripts/_regreso/supresion.py`` prohíbe ``subprocess`` y
toda la familia de *process spawning* dentro del AST de ``tests/**``. Este módulo,
bajo ``scripts/``, **sí** puede usarlos (mismo patrón sancionado que
``scripts/_regreso/noqa.py`` o ``paridad.py``); los tests lo importan y no tocan
``subprocess``.

Diseño de sincronización (sin ``sleep`` como mecanismo primario):

1. El padre crea dos *pipes* (readiness y control) y un ``subprocess.Popen`` con
   ``argv`` estructurado (nunca ``shell=True``) usando ``sys.executable``.
2. El hijo ejecuta un escenario; cuando éste llama a ``ctx.ready()`` escribe
   ``READY`` por el *pipe* de readiness y **queda bloqueado** en el de control.
3. ``esperar_ready`` devuelve cuando llega ``READY``; si el hijo **muere** antes
   (retorno observable), lanza ``FalloAntesDeReady`` con diagnóstico (returncode +
   stderr), no un timeout opaco. Un ``timeout`` es sólo red de seguridad de *hang*.
4. ``matar`` envía ``SIGKILL`` (``proc.kill()`` en POSIX) y reapea al hijo.

Higiene de recursos (lado padre). En camino normal se cierran los descriptores
propios y se reapea al hijo. En camino kill se espera/reapea igualmente. Si el test
lanza una excepción, ``EscenarioCrash.__exit__`` garantiza no dejar un hijo vivo.
Esto es cleanup **del padre**; nunca se asume cleanup cooperativo del hijo.
"""

from __future__ import annotations

import contextlib
import json
import os
import select
import signal
import subprocess
import sys
import time
from contextlib import AbstractContextManager
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from types import TracebackType

#: Rutas de los módulos de soporte (runner del hijo), relativas al repo.
_RAIZ_SCRIPTS = Path(__file__).resolve().parent
_RUNNER = _RAIZ_SCRIPTS / "scenario_runner.py"
_RAIZ_REPO = _RAIZ_SCRIPTS.parent.parent

#: Timeout por defecto de ``esperar_ready`` (red de seguridad de hang, no sync).
TIMEOUT_READY_POR_DEFECTO = 30.0

#: Timeout por defecto de las operaciones de **recolección** acotada
#: (``recoger``/cleanup). Un solo lugar; no se dispersan números mágicos.
TIMEOUT_RECOGIDA_POR_DEFECTO = 30.0

#: Margen acotado para reapear tras un kill (SIGKILL es inmediato; el margen
#: sólo cubre la latencia del kernel y una eventual E/S de ``communicate``).
TIMEOUT_REAP_POR_DEFECTO = 10.0

#: Gracia acotada, tras observar EOF del canal READY sin READY, para distinguir
#: un hijo que **terminó antes de READY** (clasificable como ``FalloAntesDeReady``)
#: de uno que **cerró el canal y sigue vivo** (``ErrorProtocoloReady``). El cierre
#: del extremo de escritura del pipe puede preceder unos milisegundos al reap del
#: proceso; sin esta gracia, ``poll()`` daría ``None`` por carrera.
TIMEOUT_GRACE_EOF = 1.0


class EstadoEscenario(Enum):
    """Desenlace observable de un escenario hijo.

    ``NORMAL``, ``MATADO`` y ``FALLO_ANTES_DE_READY`` los produce ``recoger``.
    ``TIMEOUT`` nunca lo produce ``recoger``: un hang se diagnostica en
    ``esperar_ready`` como ``TimeoutEsperaReady`` (excepción) porque entonces el
    hijo **sigue vivo** y hay que decidir matarlo, no recogerlo. El miembro existe
    para que el vocabulario de desenlaces sea explícito y comparable.
    """

    NORMAL = "normal"  # terminó por su cuenta con exit esperado
    MATADO = "matado"  # el padre lo mató (SIGKILL) en un crash point
    FALLO_ANTES_DE_READY = "fallo_antes_de_ready"  # murió/falló antes de READY
    TIMEOUT = "timeout"  # hang: no llegó READY dentro del safety net


class ErrorHarness(RuntimeError):
    """Error base del harness (setup, protocolo o diagnóstico del hijo)."""


class FalloAntesDeReady(ErrorHarness):
    """El hijo terminó (o falló) **antes** de señalizar READY.

    Lleva el ``returncode`` y el ``stderr`` capturado para diagnóstico inmediato:
    el test **no** debe esperar un timeout opaco cuando el proceso ya murió.
    """

    def __init__(self, returncode: int | None, stderr: str, stdout: str = "") -> None:
        self.returncode = returncode
        self.stderr = stderr
        self.stdout = stdout
        super().__init__(
            f"el hijo terminó antes de READY (returncode={returncode}): {stderr.strip()!r}"
        )


class TimeoutEsperaReady(ErrorHarness):
    """El hijo no señalizó READY dentro del *safety net* de ``esperar_ready``."""


class ErrorProtocoloReady(ErrorHarness):
    """El canal READY llegó a EOF **sin** haberse observado READY y el hijo **sigue vivo**.

    No es ``FalloAntesDeReady``: el hijo no terminó; cerró el canal de readiness sin
    emitir el protocolo ``READY`` esperado y continúa ejecutándose. Es un fallo de
    protocolo del hijo/escenario, no una terminación previa. El padre lo trata como
    error: mata, reapea y cierra recursos (acotado).
    """

    def __init__(self, pid: int, stderr: str = "", stdout: str = "") -> None:
        self.pid = pid
        self.stderr = stderr
        self.stdout = stdout
        super().__init__(
            f"el canal READY llegó a EOF sin READY y el hijo (pid={pid}) sigue vivo: "
            "fallo de protocolo de readiness"
        )


class EstadoEscenarioInvalido(ErrorHarness):
    """La operación pedida no es válida en el estado actual del escenario.

    Ejemplos: ``continuar()`` cuando el hijo ya terminó o fue matado. Se prefiere un
    error de estado explícito del harness a un ``BrokenPipeError``/``OSError`` crudo,
    que es engañoso y difícil de diagnosticar.
    """


class TimeoutRecogida(ErrorHarness):
    """La recolección acotada del hijo agotó su deadline y el hijo fue terminado.

    Lleva el mejor diagnóstico disponible (``returncode`` tras el kill,
    ``stdout``/``stderr``). Se lanza en vez de devolver silenciosamente un resultado
    incompleto.
    """

    def __init__(
        self,
        returncode: int | None,
        stdout: str,
        stderr: str,
        ready_alcanzado: bool,
    ) -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        self.ready_alcanzado = ready_alcanzado
        super().__init__(
            f"recolección acotada agotada; hijo terminado (returncode={returncode}): "
            f"{stderr.strip()!r}"
        )


@dataclass
class ResultadoEscenario:
    """Resultado recogido de una ejecución del harness.

    ``estado`` describe el desenlace; ``returncode`` el código del proceso (o el
    negativo del número de señal, convención POSIX de ``subprocess``). ``stdout`` y
    ``stderr`` se conservan para diagnóstico. ``ready_alcanzado`` indica si el hijo
    llegó a señalizar READY antes de morir o terminar.
    """

    estado: EstadoEscenario
    returncode: int | None
    stdout: str
    stderr: str
    ready_alcanzado: bool

    @property
    def matado_por_sigkill(self) -> bool:
        """True si el hijo murió por ``SIGKILL`` (returncode ``-9``)."""
        return self.returncode == -signal.SIGKILL


class EscenarioCrash(AbstractContextManager["EscenarioCrash"]):
    """Proceso hijo real bajo control del padre, como *context manager*.

    Uso típico::

        with arrancar_escenario(storage, "normal", args={...}) as esc:
            esc.esperar_ready()
            esc.matar()
            resultado = esc.recoger()

    El ``__exit__`` garantiza que ningún hijo sobreviva a una excepción del test
    (cleanup del padre).
    """

    def __init__(
        self,
        storage: Path,
        escenario: str,
        *,
        args: dict | None = None,
        python_exe: str | None = None,
        cwd: Path | None = None,
        env_extra: dict[str, str] | None = None,
        crash_point: str | None = None,
    ) -> None:
        self.storage = Path(storage)
        self.escenario = escenario
        self.args = args or {}
        self.python_exe = python_exe or sys.executable
        self.cwd = Path(cwd) if cwd is not None else _RAIZ_REPO
        self.env_extra = dict(env_extra or {})
        self.crash_point = crash_point

        self._proc: subprocess.Popen[bytes] | None = None
        self._ready_r: int | None = None
        self._ready_w: int | None = None
        self._control_r: int | None = None
        self._control_w: int | None = None
        self._ready_alcanzado = False
        self._resultado: ResultadoEscenario | None = None
        # Salidas drenadas una sola vez (idempotencia de la recolección).
        self._stdout: str | None = None
        self._stderr: str | None = None

    # -- ciclo de vida ----------------------------------------------------- #

    def __enter__(self) -> EscenarioCrash:
        self._arrancar()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        # Cleanup DEL PADRE: nunca dejamos un hijo vivo, ni descriptores abiertos.
        # No es cleanup del hijo (tras un SIGKILL no hay cleanup cooperativo).
        # Todo acotado: jamás un wait ilimitado. Si ya hay una excepción original
        # en vuelo, el cleanup NO debe ocultarla: se traga cualquier fallo del
        # propio cleanup, pero nunca re-lanza sobre la excepción original.
        if self._proc is not None:
            try:
                self._finalizar_acotado()
            except ErrorHarness:
                if exc_type is None:
                    raise
            finally:
                self._cerrar_descriptores_padre()
        else:
            self._cerrar_descriptores_padre()

    # -- arranque ---------------------------------------------------------- #

    def _arrancar(self) -> None:
        if not _RUNNER.is_file():
            raise ErrorHarness(f"falta el runner del hijo: {_RUNNER}")
        self.storage.mkdir(parents=True, exist_ok=True)

        # readiness: hijo escribe -> padre lee.
        ready_r, ready_w = os.pipe()
        # control: padre escribe -> hijo lee (el hijo bloquea en read).
        control_r, control_w = os.pipe()
        self._ready_r, self._ready_w = ready_r, ready_w
        self._control_r, self._control_w = control_r, control_w

        env = dict(os.environ)
        env.update(self.env_extra)
        env["DM_R1_05_READY_FD"] = str(ready_w)
        env["DM_R1_05_CONTROL_FD"] = str(control_r)
        env["DM_R1_05_STORAGE"] = str(self.storage)

        argv = [self.python_exe, str(_RUNNER), self.escenario, json.dumps(self.args)]
        if self.crash_point is not None:
            env["DM_R1_05_CRASH_POINT"] = self.crash_point

        try:
            # argv estructurado, nunca shell=True (sin interpolación de shell).
            self._proc = subprocess.Popen(
                argv,
                cwd=str(self.cwd),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                # Los descriptores pasados por env deben sobrevivir al exec.
                close_fds=True,
                pass_fds=(ready_w, control_r),
            )
        except OSError as exc:
            self._cerrar_descriptores_padre()
            raise ErrorHarness(f"no se pudo arrancar el hijo: {exc}") from exc
        finally:
            # El padre no necesita los extremos del hijo.
            self._cerrar_extremos_hijo_heredados()

    def _cerrar_extremos_hijo_heredados(self) -> None:
        """Cierra en el padre los descriptores que el hijo usa como propios."""
        for attr in ("_ready_w", "_control_r"):
            fd = getattr(self, attr)
            if fd is not None:
                with contextlib.suppress(OSError):
                    os.close(fd)
                setattr(self, attr, None)

    def _cerrar_descriptores_padre(self) -> None:
        """Cierra los descriptores que el padre conserva para su lado del pipe."""
        for attr in ("_ready_r", "_control_w", "_ready_w", "_control_r"):
            fd = getattr(self, attr)
            if fd is not None:
                with contextlib.suppress(OSError):
                    os.close(fd)
                setattr(self, attr, None)

    # -- handshake --------------------------------------------------------- #

    @property
    def proc(self) -> subprocess.Popen[bytes]:
        if self._proc is None:
            raise ErrorHarness("el escenario no está arrancado")
        return self._proc

    @property
    def pid(self) -> int:
        """PID del hijo real (para diagnósticos)."""
        return self.proc.pid

    # -- espera del handshake --------------------------------------------- #

    def esperar_ready(self, *, timeout: float = TIMEOUT_READY_POR_DEFECTO) -> bool:
        """Espera a que el escenario haya alcanzado READY.

        Semántica **idempotente**: READY es un hecho histórico monotónico. Si este
        scenario **ya** señalizó READY (en una llamada previa), devuelve ``True``
        inmediatamente sin volver a leer el descriptor, sin interpretar EOF, sin
        esperar al proceso y con independencia de si después continuó o fue matado.

        Si aún no hay READY, espera con un **deadline monotónico único**: toda la
        operación está acotada por ``timeout``. Distingue:

        - **EOF sin READY y el hijo terminó** ⇒ ``FalloAntesDeReady`` (returncode +
          stderr, diagnóstico inmediato, sin agotar el timeout).
        - **EOF sin READY y el hijo sigue vivo** ⇒ ``ErrorProtocoloReady`` (el hijo
          cerró el canal de readiness sin el protocolo ``READY``): se mata, se
          reapea y se cierra, todo acotado.
        - **Deadline agotado sin READY ni EOF** ⇒ ``TimeoutEsperaReady`` (el hijo
          sigue vivo; el caller decide).

        El ``timeout`` es red de seguridad de hang; la sincronización real es el
        propio bloqueo del pipe.
        """
        if self._ready_alcanzado:
            return True
        if self._ready_r is None:
            raise ErrorHarness("descriptor de readiness ya cerrado")

        deadline = time.monotonic() + timeout
        while True:
            restante = deadline - time.monotonic()
            if restante <= 0:
                raise TimeoutEsperaReady(
                    f"el hijo no señalizó READY en {timeout}s (pid={self.pid})"
                )
            listos, _, _ = select.select([self._ready_r], [], [], restante)
            if not listos:
                continue  # deadline real: la cabecera del bucle decide

            datos = os.read(self._ready_r, 64)
            if b"READY" in datos:
                self._ready_alcanzado = True
                return True
            if datos == b"":
                # EOF sin READY. Distinguir "terminó antes de READY" de "cerró el
                # canal pero sigue vivo". El cierre del extremo de escritura del
                # pipe ocurre en el exit del hijo, así que un `poll()` inmediato
                # puede devolver None por carrera: se espera la terminación con una
                # gracia ACOTADA por el deadline restante, no un wait ilimitado.
                gracia = max(0.0, min(deadline - time.monotonic(), TIMEOUT_GRACE_EOF))
                try:
                    rc = self.proc.wait(timeout=gracia)
                except subprocess.TimeoutExpired:
                    # Sigue vivo pese a cerrar el canal: protocolo defectuoso.
                    _, stdout, stderr = self._finalizar_acotado()
                    raise ErrorProtocoloReady(self.pid, stderr, stdout) from None
                stdout, stderr = self._comunicar_acotado(TIMEOUT_REAP_POR_DEFECTO)
                raise FalloAntesDeReady(rc, stderr, stdout)
            # Línea parcial inesperada: seguir esperando dentro del deadline.
            continue

    def continuar(self) -> None:
        """Permite al hijo salir de ``ctx.ready()`` y terminar normalmente.

        Envía un byte por el pipe de control. Sólo se usa en escenarios que deben
        completar tras READY; los escenarios de crash **no** lo llaman (se mata).

        Si el hijo ya terminó o fue matado, lanza ``EstadoEscenarioInvalido`` en vez
        de un ``BrokenPipeError``/``OSError`` crudo.
        """
        proc = self.proc
        if proc.poll() is not None:
            raise EstadoEscenarioInvalido(
                f"no se puede continuar: el hijo ya terminó (returncode={proc.returncode})"
            )
        if self._control_w is None:
            raise EstadoEscenarioInvalido(
                "no se puede continuar: el descriptor de control ya está cerrado"
            )
        try:
            os.write(self._control_w, b"x")
        except (BrokenPipeError, OSError) as exc:
            raise EstadoEscenarioInvalido(
                f"no se puede continuar: el canal de control no acepta escritura ({exc})"
            ) from exc

    # -- terminación ------------------------------------------------------- #

    def matar(self, *, timeout: float = TIMEOUT_REAP_POR_DEFECTO) -> int:
        """Mata al hijo de forma abrupta (``SIGKILL``) y lo reapea (acotado).

        Devuelve el ``returncode`` (negativo del número de señal, ``-9`` para
        SIGKILL en POSIX). Es un hard kill: el hijo no ejecuta ``finally`` ni
        ``atexit`` como cleanup cooperativo. **Idempotente**: si el hijo ya terminó,
        no envía ninguna señal y devuelve el código existente.
        """
        proc = self.proc
        if proc.poll() is None:
            proc.kill()  # SIGKILL en POSIX
        rc, _, _ = self._finalizar_acotado(timeout=timeout)
        return 0 if rc is None else rc

    def recoger(self, *, timeout: float = TIMEOUT_RECOGIDA_POR_DEFECTO) -> ResultadoEscenario:
        """Recoge el desenlace del hijo, de forma **acotada**.

        Acepta un ``timeout`` explícito (default documentado del harness). Si el hijo
        sigue vivo al agotarse el deadline, lo mata, lo reapea y lanza
        ``TimeoutRecogida`` (nunca devuelve un resultado incompleto en silencio).

        Idempotente: una segunda llamada devuelve el resultado ya cacheado.
        """
        if self._resultado is not None:
            return self._resultado

        proc = self.proc
        if proc.poll() is None:
            try:
                stdout, stderr = self._comunicar_acotado(timeout)
            except subprocess.TimeoutExpired:
                rc, stdout, stderr = self._finalizar_acotado()
                raise TimeoutRecogida(rc, stdout, stderr, self._ready_alcanzado) from None
            rc = proc.returncode
        else:
            rc, stdout, stderr = self._finalizar_acotado()

        self._resultado = ResultadoEscenario(
            estado=self._clasificar(rc),
            returncode=rc,
            stdout=stdout,
            stderr=stderr,
            ready_alcanzado=self._ready_alcanzado,
        )
        return self._resultado

    # -- recolección centralizada (una sola implementación acotada) ------- #

    def _clasificar(self, rc: int | None) -> EstadoEscenario:
        """Clasifica un ``returncode`` en el vocabulario de desenlaces."""
        if rc == -signal.SIGKILL or rc == -signal.SIGTERM:
            return EstadoEscenario.MATADO
        if rc == 0:
            return EstadoEscenario.NORMAL
        if not self._ready_alcanzado:
            return EstadoEscenario.FALLO_ANTES_DE_READY
        return EstadoEscenario.NORMAL

    def _comunicar_acotado(self, timeout: float) -> tuple[str, str]:
        """``communicate(timeout=…)`` que espera, drena stdout/stderr y cachea.

        Preferido a ``wait()`` + ``communicate()``: un solo ``communicate`` acotado
        que evita el bloqueo por pipes llenos. Las salidas se drenan **una sola vez**.
        """
        if self._stdout is not None and self._stderr is not None:
            return self._stdout, self._stderr
        out, err = self.proc.communicate(timeout=timeout)
        self._stdout = (out or b"").decode("utf-8", errors="replace")
        self._stderr = (err or b"").decode("utf-8", errors="replace")
        return self._stdout, self._stderr

    def _finalizar_acotado(
        self, *, timeout: float = TIMEOUT_REAP_POR_DEFECTO
    ) -> tuple[int | None, str, str]:
        """Garantiza terminación + reap + drenaje, todo acotado. Idempotente.

        Si el hijo sigue vivo, se le envía ``SIGKILL`` (hard kill) y se drena con
        ``communicate(timeout=…)``. Devuelve ``(returncode, stdout, stderr)``. Es el
        helper único usado por ``matar``, ``recoger``, la rama ``FalloAntesDeReady``
        y ``__exit__``.
        """
        proc = self.proc
        if proc.poll() is None:
            proc.kill()
        stdout, stderr = self._comunicar_acotado(timeout)
        return proc.returncode, stdout, stderr


def arrancar_escenario(
    storage: Path,
    escenario: str,
    *,
    args: dict | None = None,
    python_exe: str | None = None,
    cwd: Path | None = None,
    env_extra: dict[str, str] | None = None,
    crash_point: str | None = None,
) -> EscenarioCrash:
    """Arranca un proceso hijo real que ejecuta ``escenario`` sobre ``storage``.

    `crash_point` **no** selecciona puntos dentro del harness: se **propaga** al
    entorno del hijo (``DM_R1_05_CRASH_POINT``) y es el escenario quien lo lee e
    interpreta para decidir en qué punto llama a ``ctx.ready(...)``. El harness
    nunca usa este valor para decidir dónde matar; el kill lo dispara siempre el
    test (``matar``) sobre el bloqueo que el escenario haya señalizado.

    ``escenario`` es un nombre builtin (``"normal"``, ``"crash_tras_marca"``,
    ``"crash_sin_post"``, ``"falla_antes_de_ready"``) o ``modulo:callable`` para que
    waves posteriores aporten sus propios escenarios sin tocar el runner.

    Devuelve un ``EscenarioCrash`` (context manager). El llamante **debe** usarlo
    con ``with`` para garantizar el reap del hijo ante excepciones.
    """
    return EscenarioCrash(
        storage,
        escenario,
        args=args,
        python_exe=python_exe,
        cwd=cwd,
        env_extra=env_extra,
        crash_point=crash_point,
    )


def matar(escenario: EscenarioCrash, *, timeout: float = TIMEOUT_REAP_POR_DEFECTO) -> int:
    """Atajo: hard-kill de un ``EscenarioCrash`` y devuelve el returncode."""
    return escenario.matar(timeout=timeout)


def recoger(
    escenario: EscenarioCrash, *, timeout: float = TIMEOUT_RECOGIDA_POR_DEFECTO
) -> ResultadoEscenario:
    """Atajo: recoge el resultado de un ``EscenarioCrash`` (acotado)."""
    return escenario.recoger(timeout=timeout)


def leer_disco(storage: Path, nombre: str) -> bytes:
    """Lee bytes físicos de ``storage/nombre`` para inspección del padre.

    Lanza ``FileNotFoundError`` si el fichero no existe: la ausencia es evidencia
    de primer orden (p. ej. «bytes post-crash no aparecen»), y el test debe poder
    observarla. Usar ``existe_en_disco`` para consultar sin excepción.
    """
    return (Path(storage) / nombre).read_bytes()


def existe_en_disco(storage: Path, nombre: str) -> bool:
    """True si ``storage/nombre`` existe como fichero."""
    return (Path(storage) / nombre).is_file()


def inventario_disco(storage: Path) -> list[str]:
    """Nombres de fichero presentes en el storage, ordenados (diagnóstico)."""
    raiz = Path(storage)
    if not raiz.is_dir():
        return []
    return sorted(p.name for p in raiz.iterdir() if p.is_file())


def sha256_de(ruta: Path) -> str:
    """``sha256`` hex de los bytes de ``ruta`` (inspección física del padre)."""
    import hashlib

    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()
