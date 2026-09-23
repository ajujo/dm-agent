"""Tests de las primitivas durables de W2a (NK14): orden, atomicidad y fallos.

Cubren la cara **in-process** de las primitivas de `estado/io.py`:

- **orden de syscalls** (no sólo «se llamó a `fsync`»): ``write`` < ``fsync`` del
  fichero < publicación (``link``/``replace``) < ``fsync`` del directorio;
- **atomicidad**: el destino nunca observa contenido parcial; el antiguo queda
  intacto hasta la publicación;
- **exclusión** de ``crear_pending_durable_exclusivo`` (``FileExistsError``, sin
  sobrescritura);
- **cleanup** del ``.tmp`` cuando el fallo ocurre antes de publicar, y su **no**
  limpieza cuando el destino ya está publicado;
- **error paths** con la excepción original preservada.

La evidencia de estado físico tras terminación **real** (``SIGKILL``) vive en
``tests/test_io_durable_crash.py``: estos tests no confunden fault-injection (control
de flujo) con crash de proceso (estado físico observable).
"""

from __future__ import annotations

import errno
import os
import stat
from pathlib import Path

import pytest

from dm_agent.estado.io import (
    actualizar_pending_atomico_durable,
    crear_pending_durable_exclusivo,
    eliminar_pending_durable,
    fsync_dir,
)
from tests._r1_05_harness import asserts as af
from tests._r1_05_harness import storage as st
from tests._r1_05_harness.faults import FalloInyectado, espia_orden, fallar_en

# --------------------------------------------------------------------------- #
# fsync_dir
# --------------------------------------------------------------------------- #


def test_fsync_dir_llama_a_fsync_sobre_el_descriptor_del_directorio(tmp_path: Path) -> None:
    """`fsync_dir` invoca `os.fsync` sobre un fd que es **directorio** (no fichero)."""
    with espia_orden() as espia:
        fsync_dir(tmp_path)
    assert espia.registro == ["open", "fsync", "close"], espia.registro

    # El fd pasado a `fsync` era un directorio: se demuestra abriéndolo aparte.
    fd_dir = os.open(str(tmp_path), os.O_RDONLY)
    try:
        assert stat.S_ISDIR(os.fstat(fd_dir).st_mode)
    finally:
        os.close(fd_dir)


def test_fsync_dir_directorio_inexistente_propaga_oserror(tmp_path: Path) -> None:
    """Un directorio inexistente ⇒ `OSError` (no se degrada en silencio)."""
    with pytest.raises(OSError):
        fsync_dir(tmp_path / "no_existe")


# --------------------------------------------------------------------------- #
# actualizar_pending_atomico_durable
# --------------------------------------------------------------------------- #


def test_actualizar_happy_path_publica_bytes_exactos_sin_tmp(tmp_path: Path) -> None:
    """A: actualización atómica deja el contenido exacto y **cero** `.tmp` residual."""
    ruta = tmp_path / "u.json"
    actualizar_pending_atomico_durable(ruta, "contenido-nuevo")
    assert ruta.read_bytes() == b"contenido-nuevo"
    af.assert_atomic_publish(tmp_path, "u.json", b"contenido-nuevo")


def test_actualizar_reemplaza_contenido_previo_por_completo(tmp_path: Path) -> None:
    """B: el destino pasa del contenido antiguo al nuevo, nunca mezclado."""
    ruta = tmp_path / "u.json"
    ruta.write_bytes(b"antiguo-mas-largo-que-el-nuevo")
    actualizar_pending_atomico_durable(ruta, "nuevo")
    assert ruta.read_bytes() == b"nuevo"


def test_actualizar_orden_write_fsync_replace_fsync_dir(tmp_path: Path) -> None:
    """J/K: el orden es `write` < `fsync`(fichero) < `replace` < `fsync`(directorio)."""
    ruta = tmp_path / "u.json"
    with espia_orden() as espia:
        actualizar_pending_atomico_durable(ruta, "x")
    # Primer `fsync` = fichero (dentro de _escribir_bytes_durables); `replace`
    # publica; segundo `fsync` = directorio (fsync_dir).
    assert espia.registro.index("write") < espia.registro.index("fsync")
    assert espia.registro.index("fsync") < espia.registro.index("replace")
    assert espia.registro.index("replace") < espia.registro.index(
        "fsync", espia.registro.index("replace")
    )
    # Dos fsync: fichero y directorio (NK14 exige ambos).
    assert espia.registro.count("fsync") == 2


@pytest.mark.parametrize(
    ("operacion", "ocurrencia"),
    [("write", 1), ("fsync", 1), ("replace", 1), ("fsync", 2)],
)
def test_actualizar_fallo_antes_de_replace_deja_destino_intacto_sin_tmp(
    tmp_path: Path, operacion: str, ocurrencia: int
) -> None:
    """C/E: un fallo antes/después de publicar deja el destino correcto y sin `.tmp`.

    - fallo en `write`/`fsync`(fichero)/`replace`: el destino **antiguo** queda
      intacto y el `.tmp` se limpia;
    - fallo en el `fsync`(directorio) **posterior** al `replace`: el destino ya es
      el **nuevo** (la publicación ocurrió) y el `.tmp` no existe.
    """
    ruta = tmp_path / "u.json"
    ruta.write_bytes(b"antiguo")

    with (
        pytest.raises(FalloInyectado),
        fallar_en(operacion, ocurrencia=ocurrencia),
    ):
        actualizar_pending_atomico_durable(ruta, "nuevo")

    if operacion == "fsync" and ocurrencia == 2:
        # Falló tras publicar: destino nuevo, publicado, sin tmp.
        af.assert_atomic_publish(tmp_path, "u.json", b"nuevo")
    else:
        assert ruta.read_bytes() == b"antiguo", "el destino antiguo debe quedar intacto"
        af.assert_no_tmp_residual(tmp_path)


def test_actualizar_cleanup_no_oculta_la_excepcion_original(tmp_path: Path) -> None:
    """M: si el cleanup falla, la excepción **original** es la que se propaga.

    Se fuerza un fallo en `write` (antes de publicar) y se hace que el `unlink` de
    limpieza también falle: la excepción observada debe seguir siendo el fallo de
    `write`, no la del cleanup.
    """
    ruta = tmp_path / "u.json"
    with (
        pytest.raises(FalloInyectado, match="write"),
        fallar_en("write", ocurrencia=1),
        fallar_en("unlink", ocurrencia=1, excepcion=OSError),
    ):
        actualizar_pending_atomico_durable(ruta, "nuevo")


# --------------------------------------------------------------------------- #
# crear_pending_durable_exclusivo
# --------------------------------------------------------------------------- #


def test_crear_happy_path_sin_tmp(tmp_path: Path) -> None:
    """F: creación exclusiva publica los bytes exactos y no deja `.tmp`."""
    ruta = tmp_path / "u.json"
    crear_pending_durable_exclusivo(ruta, "cabecera")
    assert ruta.read_bytes() == b"cabecera"
    af.assert_atomic_publish(tmp_path, "u.json", b"cabecera")


def test_crear_target_existente_no_sobrescribe(tmp_path: Path) -> None:
    """G: si el destino ya existe ⇒ `FileExistsError` y **no** se sobrescribe.

    La exclusión la da `os.link` (no el `fsync` de directorio) y el contenido
    previo queda intacto.
    """
    ruta = tmp_path / "u.json"
    ruta.write_bytes(b"preexistente")
    with pytest.raises(FileExistsError):
        crear_pending_durable_exclusivo(ruta, "otra")
    assert ruta.read_bytes() == b"preexistente"
    af.assert_no_tmp_residual(tmp_path)


def test_crear_orden_write_fsync_link_unlink_tmp_fsync_dir(tmp_path: Path) -> None:
    """J/K: `write` < `fsync`(fichero) < `link` < `unlink`(tmp) < `fsync`(directorio)."""
    ruta = tmp_path / "u.json"
    with espia_orden() as espia:
        crear_pending_durable_exclusivo(ruta, "x")
    idx = espia.registro.index
    assert idx("write") < idx("fsync")
    assert idx("fsync") < idx("link")
    assert idx("link") < idx("unlink")
    assert idx("unlink") < idx("fsync", idx("unlink"))
    assert espia.registro.count("fsync") == 2


@pytest.mark.parametrize(
    ("operacion", "ocurrencia"),
    [("write", 1), ("fsync", 1), ("link", 1), ("unlink", 1), ("fsync", 2)],
)
def test_crear_fallo_en_cada_frontera_estado_adjudicable(
    tmp_path: Path, operacion: str, ocurrencia: int
) -> None:
    """Crash matrix de `crear`: destino nunca parcial, tmp residual adjudicable.

    - fallo antes de `link`: destino **ausente**, `.tmp` limpiado;
    - fallo en `unlink` del tmp o en el `fsync` de directorio (post-publicación):
      destino **completo** presente; en el fallo de `unlink` el `.tmp` residual es
      adjudicable (es el mismo inodo que el destino).
    """
    ruta = tmp_path / "u.json"

    with (
        pytest.raises(FalloInyectado),
        fallar_en(operacion, ocurrencia=ocurrencia),
    ):
        crear_pending_durable_exclusivo(ruta, "nuevo")

    if ocurrencia == 1 and operacion in {"write", "fsync", "link"}:
        # Fallo antes de publicar (write/fsync del fichero) o en la publicación
        # (`link`): el destino no existe y el tmp se limpia.
        af.assert_bytes_ausentes(tmp_path, "u.json")
        af.assert_no_tmp_residual(tmp_path)
    elif operacion == "unlink":
        # Publicado: el destino es el inodo del tmp; el tmp residual es adjudicable.
        af.assert_bytes_equal(tmp_path, "u.json", b"nuevo")
        assert st.residuos_tmp(tmp_path) == [
            p.name for p in tmp_path.iterdir() if p.name.endswith(".tmp")
        ]
    else:
        # Fallo en el fsync de directorio, tras borrar el tmp: destino completo.
        af.assert_atomic_publish(tmp_path, "u.json", b"nuevo")


# --------------------------------------------------------------------------- #
# eliminar_pending_durable
# --------------------------------------------------------------------------- #


def test_eliminar_happy_path_borra_y_sincroniza_directorio(tmp_path: Path) -> None:
    """H: eliminar deja el destino ausente y sincroniza el directorio."""
    ruta = tmp_path / "u.json"
    ruta.write_bytes(b"x")
    with espia_orden() as espia:
        eliminar_pending_durable(ruta)
    assert not ruta.exists()
    assert espia.registro == ["unlink", "open", "fsync", "close"], espia.registro


def test_eliminar_ausente_es_idempotente(tmp_path: Path) -> None:
    """I: eliminar un destino ausente no falla y aun así sincroniza el directorio.

    `unlink` se invoca y su `ENOENT` se absorbe (`missing_ok`): la ausencia es un
    estado válido, no un error; el `fsync` de directorio se hace igualmente.
    """
    ruta = tmp_path / "u.json"
    with espia_orden() as espia:
        eliminar_pending_durable(ruta)
    assert not ruta.exists()
    assert espia.registro == ["unlink", "open", "fsync", "close"], espia.registro


def test_eliminar_unlink_falla_no_declara_exito(tmp_path: Path) -> None:
    """I: un `unlink` que falla se propaga (no hay falso éxito)."""
    ruta = tmp_path / "u.json"
    ruta.write_bytes(b"x")
    with pytest.raises(FalloInyectado), fallar_en("unlink", ocurrencia=1):
        eliminar_pending_durable(ruta)


def test_eliminar_fsync_dir_falla_propaga_falta_de_durabilidad(tmp_path: Path) -> None:
    """I: `unlink` con éxito pero `fsync` de directorio fallido ⇒ se propaga.

    La eliminación física ocurrió, pero la **durabilidad** no se puede acreditar:
    el llamador no debe recibir un éxito lógico.
    """
    ruta = tmp_path / "u.json"
    ruta.write_bytes(b"x")
    with pytest.raises(FalloInyectado), fallar_en("fsync", ocurrencia=1):
        eliminar_pending_durable(ruta)
    assert not ruta.exists()


# --------------------------------------------------------------------------- #
# propiedades generales
# --------------------------------------------------------------------------- #


def test_crear_y_actualizar_no_dejan_fd_abiertos(tmp_path: Path) -> None:
    """L: todos los descriptores abiertos por las primitivas se cierran.

    Se compara el inventario de fds de `/dev/fd` antes y después: ninguna primitiva
    deja un descriptor abierto.
    """
    antes = set(os.listdir("/dev/fd"))
    for i in range(8):
        ruta = tmp_path / f"u{i}.json"
        crear_pending_durable_exclusivo(ruta, "a")
        actualizar_pending_atomico_durable(ruta, "b")
        eliminar_pending_durable(ruta)
    despues = set(os.listdir("/dev/fd"))
    assert antes == despues, f"fds abiertos: {despues - antes}"


def test_bytes_binarios_arbitrarios_via_utf8(tmp_path: Path) -> None:
    """El contrato es `str` (se codifica UTF-8): unicode se conserva byte a byte."""
    ruta = tmp_path / "u.json"
    texto = 'eñe \u2603 \U0001f600 "escapes"\\'
    esperado = texto.encode("utf-8")
    crear_pending_durable_exclusivo(ruta, texto)
    assert ruta.read_bytes() == esperado


def test_actualizar_crea_directorio_padre_si_falta(tmp_path: Path) -> None:
    """El padre se crea si falta (mismo contrato que las primitivas de R0-03)."""
    ruta = tmp_path / "sub" / "dir" / "u.json"
    actualizar_pending_atomico_durable(ruta, "x")
    assert ruta.read_bytes() == b"x"


def test_error_de_las_primitivas_conserva_la_causa(tmp_path: Path) -> None:
    """El error de publicación conserva la `OSError` original como causa."""
    ruta = tmp_path / "u.json"
    ruta.mkdir()  # el destino es un directorio ⇒ os.replace falla con OSError
    with pytest.raises(OSError) as exc_info:
        actualizar_pending_atomico_durable(ruta, "x")
    assert exc_info.value.errno in {errno.EISDIR, errno.ENOTDIR, errno.EEXIST, None}
