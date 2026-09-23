"""Selfcheck del crash harness de R1-05 (W0b del PLAN aprobado).

El harness es código de test: si miente, todas las waves posteriores mienten. Estos
tests demuestran, con **procesos Python reales** y evidencia física en ``tmp_path``,
las seis propiedades mínimas del PLAN:

- **A** child normal ⇒ exit esperado ⇒ resultado observable.
- **B** child alcanza crash point ⇒ el padre hace hard-kill ⇒ el cleanup del child
  **no** se ejecuta.
- **C** bytes escritos antes del kill ⇒ sobreviven, exactos e inspeccionables.
- **D** bytes posteriores al crash point ⇒ **no** aparecen (determinista, sin race
  basada en ``sleep``).
- **E** fallo antes de readiness ⇒ diagnóstico inmediato (returncode + stderr),
  no un timeout opaco.
- **F** dos ejecuciones consecutivas ⇒ no comparten estado ni residuo.

I-3 (``scripts/_regreso/supresion.py``) prohíbe ``subprocess`` y la familia de
*process spawning* dentro de ``tests/**``. Este fichero **no** los usa: importa la
API del harness externo (``scripts.r1_05.crash_harness``), que vive fuera de
``tests/**``. El gate autoritativo sigue siendo ``python scripts/check_linea_base.py``.
"""

from __future__ import annotations

import signal
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from scripts.r1_05.crash_harness import (
    ErrorProtocoloReady,
    EstadoEscenario,
    EstadoEscenarioInvalido,
    FalloAntesDeReady,
    TimeoutEsperaReady,
    TimeoutRecogida,
    arrancar_escenario,
    existe_en_disco,
    inventario_disco,
    leer_disco,
    sha256_de,
)
from tests._r1_05_harness import storage as st


@contextmanager
def watchdog(segundos: float = 15.0) -> Iterator[None]:
    """Watchdog POSIX **acotado** para regresiones contra hangs del harness.

    Usa ``signal.signal(SIGALRM, ...)`` con un handler que **lanza** (no
    ``faulthandler``, que sólo imprime el stack y no desenrolla). Restaura handler
    y timer en ``finally``. No usa ``subprocess`` (I-3) ni ``sleep``.
    """

    class _WatchdogDisparado(Exception):
        pass

    def _handler(signum: int, frame: object) -> None:
        raise _WatchdogDisparado(f"watchdog de test agotado a {segundos}s")

    anterior = signal.signal(signal.SIGALRM, _handler)
    signal.setitimer(signal.ITIMER_REAL, segundos)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        signal.signal(signal.SIGALRM, anterior)


# --------------------------------------------------------------------------- #
# A — child normal
# --------------------------------------------------------------------------- #


def test_a_child_normal_completa_y_el_padre_observa(tmp_path: Path) -> None:
    """A: el hijo completa normalmente y deja el resultado inspeccionable."""
    storage = tmp_path / "storage_a"
    datos = b"resultado normal\n"

    with arrancar_escenario(
        storage, "normal", args={"nombre": "normal.txt", "datos": datos.decode()}
    ) as esc:
        resultado = esc.recoger()

    assert resultado.estado is EstadoEscenario.NORMAL
    assert resultado.returncode == 0
    # El escenario normal no llama a ready(): nunca hubo crash point.
    assert resultado.ready_alcanzado is False
    # Evidencia física observable por el padre.
    assert leer_disco(storage, "normal.txt") == datos


# --------------------------------------------------------------------------- #
# B — hard kill; cleanup no ejecutado
# --------------------------------------------------------------------------- #


def test_b_hard_kill_y_cleanup_no_ejecutado(tmp_path: Path) -> None:
    """B: tras READY, el padre mata al hijo; su ``finally`` nunca corre."""
    storage = tmp_path / "storage_b"

    with arrancar_escenario(
        storage,
        "crash_tras_marca",
        args={
            "nombre": "pre_crash.txt",
            "datos": "antes",
            "rastro_cleanup": "cleanup.txt",
        },
    ) as esc:
        assert esc.esperar_ready() is True
        rc = esc.matar()
        resultado = esc.recoger()

    # Muere por SIGKILL (returncode -9), no por salida cooperativa.
    assert rc == -9
    assert resultado.estado is EstadoEscenario.MATADO
    assert resultado.matado_por_sigkill is True
    assert resultado.ready_alcanzado is True
    # El bloque finally del hijo NO se ejecutó: no hay rastro de cleanup.
    assert not existe_en_disco(storage, "cleanup.txt")
    assert inventario_disco(storage) == ["pre_crash.txt"]


# --------------------------------------------------------------------------- #
# C — bytes pre-crash sobreviven
# --------------------------------------------------------------------------- #


def test_c_bytes_pre_crash_sobreviven_exactos(tmp_path: Path) -> None:
    """C: lo escrito con ``fsync`` antes de READY sobrevive al hard-kill, exacto."""
    storage = tmp_path / "storage_c"
    datos = b"bytes durables pre-crash \x00\x01\x02"

    with arrancar_escenario(
        storage,
        "crash_tras_marca",
        args={"nombre": "pre_crash.bin", "datos": datos.decode("latin-1")},
    ) as esc:
        assert esc.esperar_ready() is True
        esc.matar()
        esc.recoger()

    ruta = storage / "pre_crash.bin"
    assert ruta.is_file()
    # Bytes exactamente iguales (misma longitud, mismo contenido, misma huella).
    assert leer_disco(storage, "pre_crash.bin") == datos
    assert sha256_de(ruta) == st.sha256_bytes(datos)


# --------------------------------------------------------------------------- #
# D — bytes post-crash ausentes (determinista)
# --------------------------------------------------------------------------- #


def test_d_bytes_post_crash_no_aparecen(tmp_path: Path) -> None:
    """D: el hijo bloquea en READY **antes** de escribir el post-crash.

    Determinismo: el escenario sólo escribiría los bytes post-crash tras retornar
    de ``ctx.ready()``, lo que exige un byte de continuación del padre. El padre
    mata mientras el hijo está bloqueado, así que el código post-crash es
    inalcanzable. No hay ``sleep`` ni carrera temporal en juego.
    """
    storage = tmp_path / "storage_d"

    with arrancar_escenario(
        storage,
        "crash_sin_post",
        args={
            "nombre_pre": "pre_crash.txt",
            "datos_pre": "antes",
            "nombre_post": "post_crash.txt",
            "datos_post": "despues",
        },
    ) as esc:
        assert esc.esperar_ready() is True
        esc.matar()
        esc.recoger()

    assert leer_disco(storage, "pre_crash.txt") == b"antes"
    assert not existe_en_disco(storage, "post_crash.txt")
    assert inventario_disco(storage) == ["pre_crash.txt"]


# --------------------------------------------------------------------------- #
# E — failure antes de readiness
# --------------------------------------------------------------------------- #


def test_e_fallo_antes_de_ready_es_diagnostico_inmediato(tmp_path: Path) -> None:
    """E: el hijo falla antes de READY ⇒ error diagnóstico, no timeout opaco."""
    storage = tmp_path / "storage_e"

    with (
        arrancar_escenario(
            storage,
            "falla_antes_de_ready",
            args={"mensaje": "explosión controlada", "codigo": 7},
        ) as esc,
        pytest.raises(FalloAntesDeReady) as exc_info,
    ):
        esc.esperar_ready(timeout=30.0)

    err = exc_info.value
    # El diagnóstico lleva el código real y el stderr del hijo, sin esperar timeout.
    assert err.returncode == 7
    assert "explosión controlada" in err.stderr


def test_e_fallo_antes_de_ready_distingue_de_timeout(tmp_path: Path) -> None:
    """E (contraprueba): un proceso que muere no produce ``TimeoutEsperaReady``.

    Asegura que ``esperar_ready`` comprueba la muerte real del hijo en lugar de
    agotar ciegamente el safety net: el error es ``FalloAntesDeReady`` (con rc real)
    y **no** ``TimeoutEsperaReady``.
    """
    storage = tmp_path / "storage_e2"
    with arrancar_escenario(storage, "falla_antes_de_ready", args={"codigo": 3}) as esc:
        with pytest.raises(FalloAntesDeReady) as exc_info:
            esc.esperar_ready(timeout=30.0)
        # No es un timeout: es la muerte real del hijo, con su returncode.
        assert not isinstance(exc_info.value, TimeoutEsperaReady)
        assert exc_info.value.returncode == 3


# --------------------------------------------------------------------------- #
# F — aislamiento entre ejecuciones
# --------------------------------------------------------------------------- #


def test_f_dos_ejecuciones_no_comparten_estado(tmp_path: Path) -> None:
    """F: dos ejecuciones con storages temporales distintos no comparten nada."""
    storage_1 = tmp_path / "storage_f1"
    storage_2 = tmp_path / "storage_f2"

    with arrancar_escenario(
        storage_1, "normal", args={"nombre": "uno.txt", "datos": "uno"}
    ) as esc1:
        resultado_1 = esc1.recoger()

    with arrancar_escenario(
        storage_2, "normal", args={"nombre": "dos.txt", "datos": "dos"}
    ) as esc2:
        resultado_2 = esc2.recoger()

    assert resultado_1.estado is EstadoEscenario.NORMAL
    assert resultado_2.estado is EstadoEscenario.NORMAL
    # Storages aislados: cada uno tiene sólo su fichero.
    assert inventario_disco(storage_1) == ["uno.txt"]
    assert inventario_disco(storage_2) == ["dos.txt"]
    assert not existe_en_disco(storage_2, "uno.txt")
    assert not existe_en_disco(storage_1, "dos.txt")
    # PIDs distintos: son procesos distintos, sin estado residual compartido.
    assert resultado_1.returncode == resultado_2.returncode == 0


def test_f_dos_ejecuciones_con_el_mismo_escenario_no_reusan_handshake(tmp_path: Path) -> None:
    """F (contraprueba): dos crash consecutivos tienen sesiones de handshake propias.

    El segundo kill debe funcionar aunque el primero ya haya consumido su READY;
    si el harness reutilizara descriptores o estado, el segundo ``esperar_ready``
    fallaría.
    """
    for indice in (1, 2):
        storage = tmp_path / f"storage_f_crash_{indice}"
        with arrancar_escenario(
            storage,
            "crash_tras_marca",
            args={"nombre": f"pre_{indice}.txt", "datos": f"v{indice}"},
        ) as esc:
            assert esc.esperar_ready() is True
            esc.matar()
            resultado = esc.recoger()
        assert resultado.estado is EstadoEscenario.MATADO
        assert leer_disco(storage, f"pre_{indice}.txt") == f"v{indice}".encode()


# --------------------------------------------------------------------------- #
# R1–R6 — regresiones de la corrección post code review (F-1/F-2/F-3/F-4)
#
# Habrían fallado (R1/R2 por hang; R3–R6 por comportamiento) con la versión del
# harness anterior a esta corrección. Todos usan el `watchdog` acotado para que
# una reaparición del hang falle de forma diagnóstica en vez de colgar la suite.
# --------------------------------------------------------------------------- #


def test_r1_ready_dos_veces_no_cuelga_y_devuelve_true(tmp_path: Path) -> None:
    """R1 (F-1): una segunda ``esperar_ready`` tras READY devuelve ``True`` ya.

    READY es un hecho histórico monotónico: la segunda llamada NO debe releer el
    descriptor, NO debe interpretar EOF, NO debe esperar al hijo. Con la versión
    anterior esto colgaba indefinidamente (``proc.wait()`` sin deadline).
    """
    storage = tmp_path / "storage_r1"
    with (
        watchdog(15.0),
        arrancar_escenario(
            storage, "crash_tras_marca", args={"nombre": "a.txt", "datos": "x"}
        ) as esc,
    ):
        assert esc.esperar_ready() is True
        # El hijo sigue vivo y bloqueado; la segunda llamada debe ser inmediata.
        assert esc.proc.poll() is None
        assert esc.esperar_ready(timeout=2.0) is True
        assert esc.matar() == -9
        assert esc.recoger().estado is EstadoEscenario.MATADO


def test_r2_recoger_hijo_vivo_es_acotado_y_reapea(tmp_path: Path) -> None:
    """R2 (F-2): ``recoger`` sobre hijo vivo es acotado, mata+reapea y es explícito.

    Con la versión anterior ``recoger()`` bloqueaba indefinidamente en
    ``proc.wait()``. Ahora, con un ``timeout`` pequeño, mata al hijo, lo reapea y
    lanza ``TimeoutRecogida`` (nunca un resultado incompleto en silencio).
    """
    storage = tmp_path / "storage_r2"
    with (
        watchdog(15.0),
        arrancar_escenario(
            storage, "crash_tras_marca", args={"nombre": "a.txt", "datos": "x"}
        ) as esc,
    ):
        assert esc.esperar_ready() is True
        with pytest.raises(TimeoutRecogida) as exc_info:
            esc.recoger(timeout=0.5)
        # El hijo fue matado y reapeado: no queda vivo.
        assert esc.proc.poll() == -9
        assert exc_info.value.returncode == -9


def test_r3_ready_kill_esperar_ready_devuelve_true(tmp_path: Path) -> None:
    """R3 (F-3): tras READY → kill, ``esperar_ready`` devuelve ``True``, no error.

    READY ya se alcanzó; es incorrecto reinterpretarlo como
    ``FalloAntesDeReady`` (que afirmaría "terminó antes de READY").
    """
    storage = tmp_path / "storage_r3"
    with (
        watchdog(15.0),
        arrancar_escenario(
            storage, "crash_tras_marca", args={"nombre": "a.txt", "datos": "x"}
        ) as esc,
    ):
        assert esc.esperar_ready() is True
        assert esc.matar() == -9
        assert esc.esperar_ready(timeout=2.0) is True


def test_r4_eof_sin_ready_child_muerto_es_fallo_antes_de_ready(tmp_path: Path) -> None:
    """R4: EOF sin READY con el hijo **muerto** ⇒ ``FalloAntesDeReady`` (rc/stderr)."""
    storage = tmp_path / "storage_r4"
    with (
        watchdog(15.0),
        arrancar_escenario(
            storage, "falla_antes_de_ready", args={"codigo": 7, "mensaje": "boom r4"}
        ) as esc,
    ):
        with pytest.raises(FalloAntesDeReady) as exc_info:
            esc.esperar_ready(timeout=10.0)
        assert exc_info.value.returncode == 7
        assert "boom r4" in exc_info.value.stderr


def test_r5_eof_sin_ready_child_vivo_es_error_de_protocolo(tmp_path: Path) -> None:
    """R5: EOF sin READY con el hijo **vivo** ⇒ ``ErrorProtocoloReady`` + cleanup.

    El hijo cierra el canal de readiness sin ``READY`` pero sigue vivo: no es
    ``FalloAntesDeReady`` (el hijo no terminó). El harness lo mata, lo reapea y
    cierra, todo acotado.
    """
    storage = tmp_path / "storage_r5"
    with watchdog(15.0), arrancar_escenario(storage, "protocolo_defectuoso") as esc:
        with pytest.raises(ErrorProtocoloReady) as exc_info:
            esc.esperar_ready(timeout=10.0)
        assert exc_info.value.pid == esc.pid
        # El hijo quedó matado y reapeado (sin huérfano).
        assert esc.proc.poll() == -9


def test_r6_continuar_tras_kill_lanza_estado_invalido(tmp_path: Path) -> None:
    """R6 (F-4): ``continuar`` tras kill ⇒ ``EstadoEscenarioInvalido``, no EPIPE."""
    storage = tmp_path / "storage_r6"
    with (
        watchdog(15.0),
        arrancar_escenario(
            storage, "crash_tras_marca", args={"nombre": "a.txt", "datos": "x"}
        ) as esc,
    ):
        assert esc.esperar_ready() is True
        assert esc.matar() == -9
        with pytest.raises(EstadoEscenarioInvalido):
            esc.continuar()


def test_r6b_continuar_tras_ready_completa_normalmente(tmp_path: Path) -> None:
    """Cobertura del camino ``continuar()``: READY → continuar → ``NORMAL``.

    Ejercita el camino normal tras READY (que el escenario ``normal`` no usa) y
    demuestra que los bytes post-READY se escriben cuando el padre continúa.
    """
    storage = tmp_path / "storage_r6b"
    with (
        watchdog(15.0),
        arrancar_escenario(
            storage,
            "continuar_tras_ready",
            args={"nombre_pre": "pre.txt", "nombre_post": "post.txt"},
        ) as esc,
    ):
        assert esc.esperar_ready() is True
        esc.continuar()
        resultado = esc.recoger()
        assert resultado.estado is EstadoEscenario.NORMAL
        assert resultado.returncode == 0
    assert leer_disco(storage, "pre.txt") == b"antes"
    assert leer_disco(storage, "post.txt") == b"despues"
