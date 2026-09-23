"""Crash tests **reales** de las primitivas durables de W2a (NK14).

A diferencia de ``tests/test_io_durable.py`` (fault-injection in-process: control
de flujo), aquí se demuestra el **estado físico observable por un proceso nuevo**
tras un ``SIGKILL`` en cada frontera de una primitiva. El hijo real lo orquesta
``scripts/r1_05/crash_harness.py`` (fuera de ``tests/**`` por I-3); el escenario
``escenarios_durables:*`` vive en ``scripts/r1_05/`` porque el hijo no puede
importar ``tests.*``.

**Precisión terminológica.** ``SIGKILL`` **no** simula pérdida de energía, caída del
kernel ni pérdida de la caché volátil del dispositivo. Demuestra: (a) el
comportamiento del proceso de usuarios ante terminación abrupta, (b) el orden de
syscalls, y (c) el estado físico visible por un proceso nuevo sin cleanup
cooperativo. **No** se afirma «power-loss safe» en ningún punto.

**Qué NO se puede distinguir.** ``SIGKILL`` no descarta la caché del kernel: tras
matar al hijo, un `os.replace` ya ejecutado es visible aunque su ``fsync`` de
directorio **no** haya corrido. Por eso los puntos ``…post-publicación/pre-dir-sync``
y ``…post-dir-sync`` comparten el mismo estado físico observable (destino nuevo):
lo que cambia es la **acreditación de durabilidad**, que sólo el retorno del
``fsync`` de directorio da, no el estado visible. El crash test aserta lo
observable; la durabilidad en sí la fija el orden de syscalls de
``tests/test_io_durable.py``.
"""

from __future__ import annotations

import signal
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from scripts.r1_05.crash_harness import (
    EstadoEscenario,
    arrancar_escenario,
    inventario_disco,
    leer_disco,
)
from tests._r1_05_harness import asserts as af
from tests._r1_05_harness import storage as st

#: Escenarios del hijo (fuera de tests/**, importables por sys.path[0]=scripts/r1_05/).
ESC_ACTUALIZAR = "escenarios_durables:crash_actualizar"
ESC_CREAR = "escenarios_durables:crash_crear"
ESC_ELIMINAR = "escenarios_durables:crash_eliminar"


@contextmanager
def watchdog(segundos: float = 20.0) -> Iterator[None]:
    """Watchdog POSIX acotado: una regresión contra hangs falla, no cuelga la suite."""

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


def _crashear(storage: Path, escenario: str, args: dict, crash_point: str) -> None:
    """Arranca el hijo, espera READY, lo mata y comprueba que fue un hard-kill.

    Detecta cadenas de escenario mal formadas como diagnóstico directo
    (``FalloAntesDeReady``) en vez de un timeout opaco.
    """
    with arrancar_escenario(storage, escenario, args=args, crash_point=crash_point) as esc:
        assert esc.esperar_ready() is True
        rc = esc.matar()
        resultado = esc.recoger()
    assert rc == -signal.SIGKILL, f"el hijo no murió por SIGKILL: rc={rc}"
    assert resultado.estado is EstadoEscenario.MATADO
    assert resultado.matado_por_sigkill is True


# --------------------------------------------------------------------------- #
# actualizar_pending_atomico_durable — write → fsync(file) → replace → fsync(dir)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("punto", ["A0", "A1"])
def test_crash_actualizar_antes_de_publicar_destino_antiguo(tmp_path: Path, punto: str) -> None:
    """N/O: crash antes de ``replace`` ⇒ destino **antiguo** intacto y `.tmp` residual.

    A0 (antes del ``fsync`` del fichero) y A1 (tras él, antes de publicar): el
    destino nunca observa contenido parcial; el `.tmp` sin publicar es adjudicable
    por el llamador (no es evidencia de efecto).
    """
    with watchdog():
        _crashear(
            tmp_path,
            ESC_ACTUALIZAR,
            {"nombre": "u.json", "texto": "nuevo", "previo": "viejo"},
            punto,
        )
    af.assert_bytes_equal(tmp_path, "u.json", b"viejo")
    assert len(st.residuos_tmp(tmp_path)) == 1, inventario_disco(tmp_path)


@pytest.mark.parametrize("punto", ["A2", "A3"])
def test_crash_actualizar_tras_publicar_destino_nuevo(tmp_path: Path, punto: str) -> None:
    """O: crash tras ``replace`` ⇒ destino **nuevo** completo y sin `.tmp`.

    A2 (tras publicar, antes del ``fsync`` de directorio) y A3 (tras él): el estado
    físico es idéntico (destino nuevo, sin residual). Lo que difiere es la
    acreditación de durabilidad (NK14), no el observable: el destino **jamás** es
    parcial.
    """
    with watchdog():
        _crashear(
            tmp_path,
            ESC_ACTUALIZAR,
            {"nombre": "u.json", "texto": "nuevo", "previo": "viejo"},
            punto,
        )
    af.assert_atomic_publish(tmp_path, "u.json", b"nuevo")


def test_crash_actualizar_sin_destino_previo_deja_destino_ausente(tmp_path: Path) -> None:
    """Sin destino previo, un crash pre-publicación deja el destino **ausente**."""
    with watchdog():
        _crashear(tmp_path, ESC_ACTUALIZAR, {"nombre": "u.json", "texto": "nuevo"}, "A1")
    af.assert_bytes_ausentes(tmp_path, "u.json")
    assert len(st.residuos_tmp(tmp_path)) == 1


# --------------------------------------------------------------------------- #
# crear_pending_durable_exclusivo — write → fsync → link → unlink(tmp) → fsync(dir)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("punto", ["C0", "C1"])
def test_crash_crear_antes_de_link_destino_ausente(tmp_path: Path, punto: str) -> None:
    """N: crash antes de publicar con ``link`` ⇒ destino **ausente**, `.tmp` sin publicar."""
    with watchdog():
        _crashear(tmp_path, ESC_CREAR, {"nombre": "u.json", "texto": "nuevo"}, punto)
    af.assert_bytes_ausentes(tmp_path, "u.json")
    assert len(st.residuos_tmp(tmp_path)) == 1


def test_crash_crear_tras_link_antes_de_unlink_tmp(tmp_path: Path) -> None:
    """Crash tras publicar con ``link`` y antes de borrar el `.tmp` ⇒ destino completo.

    El destino y el `.tmp` residual comparten inodo (es un hard link): el destino
    nunca es parcial y el residual no es un efecto distinto.
    """
    with watchdog():
        _crashear(tmp_path, ESC_CREAR, {"nombre": "u.json", "texto": "nuevo"}, "C2")
    af.assert_bytes_equal(tmp_path, "u.json", b"nuevo")
    tmp_residual = st.residuos_tmp(tmp_path)
    assert len(tmp_residual) == 1
    # El residual es el **mismo inodo** que el destino publicado.
    destino = tmp_path / "u.json"
    tmp_ruta = tmp_path / tmp_residual[0]
    assert destino.stat().st_ino == tmp_ruta.stat().st_ino
    assert destino.stat().st_nlink == 2


def test_crash_crear_no_sobrescribe_nunca(tmp_path: Path) -> None:
    """Un crash nunca convierte la creación exclusiva en sobrescritura.

    Con el destino ya presente, el escenario falla con ``FileExistsError`` antes de
    READY: el harness lo diagnostica como ``FalloAntesDeReady`` (no un timeout) y el
    destino previo queda intacto.
    """
    from scripts.r1_05.crash_harness import FalloAntesDeReady

    (tmp_path / "u.json").write_bytes(b"preexistente")
    # Sin crash point: la primitiva corre completa y `os.link` falla con
    # `FileExistsError` antes de READY (el hijo muere con traceback).
    with (
        watchdog(),
        pytest.raises(FalloAntesDeReady),
        arrancar_escenario(
            tmp_path,
            ESC_CREAR,
            args={"nombre": "u.json", "texto": "otra"},
        ) as esc,
    ):
        esc.esperar_ready()
    af.assert_bytes_equal(tmp_path, "u.json", b"preexistente")


@pytest.mark.parametrize("punto", ["C3", "C4"])
def test_crash_crear_tras_publicar_destino_nuevo_sin_tmp(tmp_path: Path, punto: str) -> None:
    """Crash tras borrar el `.tmp` ⇒ destino completo, inventario limpio."""
    with watchdog():
        _crashear(tmp_path, ESC_CREAR, {"nombre": "u.json", "texto": "nuevo"}, punto)
    af.assert_atomic_publish(tmp_path, "u.json", b"nuevo")


# --------------------------------------------------------------------------- #
# eliminar_pending_durable — unlink → fsync(dir)
# --------------------------------------------------------------------------- #


def test_crash_eliminar_pre_unlink_destino_presente(tmp_path: Path) -> None:
    """U0: crash antes del ``unlink`` ⇒ el destino sigue presente."""
    (tmp_path / "u.json").write_bytes(b"viejo")
    with watchdog():
        _crashear(tmp_path, ESC_ELIMINAR, {"nombre": "u.json"}, "U0")
    af.assert_bytes_equal(tmp_path, "u.json", b"viejo")


@pytest.mark.parametrize("punto", ["U1", "U2"])
def test_crash_eliminar_post_unlink_destino_ausente(tmp_path: Path, punto: str) -> None:
    """U1/U2: crash tras el ``unlink`` ⇒ el destino está ausente (namespace lógico).

    U1 (tras borrar, antes del ``fsync`` de directorio) y U2 (tras él) comparten
    estado físico observable: la eliminación ocurrió. La **durabilidad** de la
    eliminación sólo la acredita el ``fsync`` de directorio, que ``SIGKILL`` no
    permite distinguir en la caché del kernel.
    """
    (tmp_path / "u.json").write_bytes(b"viejo")
    with watchdog():
        _crashear(tmp_path, ESC_ELIMINAR, {"nombre": "u.json"}, punto)
    af.assert_bytes_ausentes(tmp_path, "u.json")


# --------------------------------------------------------------------------- #
# aislamiento y reutilización del harness W0b
# --------------------------------------------------------------------------- #


def test_dos_crashes_consecutivos_no_comparten_estado(tmp_path: Path) -> None:
    """P: dos ejecuciones consecutivas quedan aisladas (storages distintos)."""
    s1 = tmp_path / "s1"
    s2 = tmp_path / "s2"
    with watchdog():
        _crashear(s1, ESC_CREAR, {"nombre": "u.json", "texto": "uno"}, "C3")
        _crashear(s2, ESC_CREAR, {"nombre": "u.json", "texto": "dos"}, "C3")
    assert leer_disco(s1, "u.json") == b"uno"
    assert leer_disco(s2, "u.json") == b"dos"
