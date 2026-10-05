"""Utilidades de E/S atómica para el paquete estado.

Contiene dos familias:

- las primitivas **atómico-best-effort** de R0-03 (``_escribir_json_atomico``,
  ``_crear_exclusivo``, ``_append_linea_duradera``, ``_reescribir_contenido``),
  que se conservan byte a byte porque R0-03 las usa tal cual (K0.6);
- las primitivas **durables** de R1-05 (NK14: ``fsync_dir``,
  ``crear_pending_durable_exclusivo``, ``actualizar_pending_atomico_durable``,
  ``eliminar_pending_durable``), que añaden el ``fsync`` de **directorio** que
  ninguna ruta existente hacía y separan **EXCLUSIÓN** de **DURABILIDAD**.

**ATÓMICO ≠ DURABLE.** Una publicación ``tmp + replace`` es atómica (el destino
nunca observa contenido parcial), pero sin ``fsync`` de fichero **y** de
directorio no hay garantía de durabilidad tras pérdida de energía. Ninguna
primitiva de esta familia introduce ``F_FULLFSYNC`` ni extensión alguna: el
contrato es el del kernel R1-05 (NK14).
"""

from __future__ import annotations

import contextlib
import os
import tempfile
import uuid
from pathlib import Path


class ErrorLongitudFisica(Exception):
    """`longitud_fisica` no puede declarar una longitud (fail-closed, NK1.8/K1.8).

    Se usa cuando el artefacto **no** tiene contrato de «ausencia == stream vacío» y
    no existe, cuando la ruta no es un fichero regular, o cuando `stat` falla
    (permisos, E/S). Nunca se sustituye por un valor: la ausencia inesperada de un
    artefacto que no es `E`/`N` denuncia otra cosa.
    """


def longitud_fisica(ruta: Path, *, ausencia_es_vacio: bool = False) -> int:
    """Devuelve la longitud física en bytes de `ruta`, o falla **cerrado** (NK1.8).

    Es la **única** primitiva de medida del kernel (R1-05-K1.8): la unidad física es
    el byte. Reglas:

    - `ausencia_es_vacio=True` **sólo** para `E` y `N` (streams jsonl append-only cuyo
      contrato declara «ausencia == stream vacío»): un `.jsonl` inexistente mide `0`;
    - para cualquier otro artefacto (`S`, `M`, ficheros por-id, entidades), la
      ausencia es `ERROR`: no se puede declarar longitud;
    - si la ruta existe pero **no** es un fichero regular ⇒ `ERROR`;
    - si `stat` falla (permisos, E/S) ⇒ `ERROR` (nunca se sustituye por `0`).

    **Prohibido** generalizar «ausente == 0» fuera de `E`/`N`; el llamador lo
    declara explícitamente con `ausencia_es_vacio`.
    """
    try:
        existe = ruta.exists()
    except OSError as exc:
        raise ErrorLongitudFisica(f"no se puede resolver la existencia de {ruta}: {exc}") from exc
    if not existe:
        if ausencia_es_vacio:
            return 0
        raise ErrorLongitudFisica(
            f"artefacto ausente sin contrato de stream vacío: {ruta} (fail-closed, NK1.8)"
        )
    if not ruta.is_file():
        raise ErrorLongitudFisica(f"no es un fichero regular: {ruta} (fail-closed, NK1.8)")
    try:
        return ruta.stat().st_size
    except OSError as exc:
        raise ErrorLongitudFisica(f"stat no resoluble para {ruta}: {exc} (NK1.8)") from exc


def _escribir_json_atomico(ruta: Path, texto: str) -> None:
    """Escribe `texto` de forma atómica (tmp + fsync + replace)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_nombre = tempfile.mkstemp(dir=str(ruta.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_nombre, ruta)
    except BaseException:
        Path(tmp_nombre).unlink(missing_ok=True)
        raise


def _crear_exclusivo(ruta: Path, texto: str) -> None:
    """Crea `ruta` con `O_EXCL`: falla si ya existe (nunca sobrescribe).

    Usado por `GestorTransiciones` para el registro de transición pendiente:
    cardinalidad máxima 1 transición abierta por campaña (R0-03 I-8). Hace
    `flush` + `fsync` antes de volver para que el pendiente sea duradero.

    Lanza `FileExistsError` si la ruta ya existe.
    """
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(ruta), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
    except BaseException:
        ruta.unlink(missing_ok=True)
        raise


def _append_linea_duradera(ruta: Path, linea: str) -> None:
    """Añade `linea` (con salto de línea) a `ruta` con `flush` + `fsync`.

    Refuerzo best-effort de durabilidad del log append-only (R0-03 S1): el
    `fsync` del fichero no implica `fsync` de directorio, así que NO se
    garantiza tolerancia a pérdida de alimentación.
    """
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("a", encoding="utf-8") as f:
        f.write(linea if linea.endswith("\n") else linea + "\n")
        f.flush()
        os.fsync(f.fileno())


def fsync_dir(directorio: Path) -> None:
    """Sincroniza el **directorio** ``directorio`` (durabilidad del namespace).

    NK14: un ``fsync`` de fichero no hace durable la **entrada de directorio** que
    publica el nombre; para eso hay que abrir el directorio y ``fsync`` su
    descriptor. R1-05 es el primer lugar del árbol donde se hace (hoy no existe
    ningún ``fsync`` de directorio).

    El fallo **no** se degrada en silencio: si el ``open`` o el ``fsync`` del
    descriptor fallan, la ``OSError`` se propaga (con la ruta en el mensaje). Un
    ``fsync`` de directorio que no se puede hacer es una falta de durabilidad, no
    un éxito lógico.
    """
    fd = os.open(str(directorio), os.O_RDONLY)
    try:
        os.fsync(fd)
    except OSError as exc:
        raise OSError(
            exc.errno,
            f"fsync de directorio {directorio} falló: {exc.strerror} (NK14)",
            str(directorio),
        ) from exc
    finally:
        os.close(fd)


def _escribir_bytes_durables(fd: int, datos: bytes) -> None:
    """Escribe **todos** los ``datos`` en ``fd`` y los sincroniza al fichero.

    Usa ``os.write`` en bucle: una sola llamada **no** garantiza escribir todo el
    buffer (short writes), así que se avanza por el número real de bytes escritos
    hasta agotar ``datos``. Después ``os.fsync(fd)`` para forzar el fichero (a
    diferencia de un ``flush`` de objeto, que sólo vacía buffers de usuario).
    """
    vista = memoryview(datos)
    escritos = 0
    while escritos < len(vista):
        escritos += os.write(fd, vista[escritos:])
    os.fsync(fd)


def crear_pending_durable_exclusivo(ruta: Path, texto: str) -> None:
    """Publica ``texto`` en ``ruta`` **sin sobrescribir** y de forma durable (NK14).

    Secuencia exacta del kernel::

        tmp := <dir>/.<ruta.name>.<uuid4().hex>.tmp    # NO publicado
        open O_WRONLY|O_CREAT|O_EXCL ; write ; fsync ; close
        os.link(tmp, ruta)      # publica SIN sobrescribir
        os.unlink(tmp)
        fsync_dir(dir)

    Propiedades:

    - el ``tmp`` se crea en el **mismo** directorio que ``ruta`` (rename/link
      atómico exige el mismo filesystem); nunca en otro;
    - ``ruta`` **nunca** observa contenido parcial: mientras el ``tmp`` no se
      publica, ``ruta`` no existe o conserva su contenido previo;
    - la **exclusión** la da ``os.link`` (``FileExistsError`` si ``ruta`` ya
      existe): esta primitiva **no** sobrescribe. La exclusión no depende del
      ``fsync`` de directorio;
    - un fallo **antes** de ``os.link`` no cambia ``ruta`` y elimina el ``tmp``
      (cleanup que **no** oculta la excepción original);
    - un fallo **después** de ``os.link`` (``unlink`` del ``tmp`` o ``fsync`` de
      directorio) **no** elimina ``ruta`` publicada: se propaga la excepción y el
      residuo ``tmp``, si lo hay, es adjudicable por el llamador (W4);
    - si la limpieza del ``tmp`` falla, se propaga la excepción original (nunca se
      sustituye por el fallo de cleanup).
    """
    directorio = ruta.parent
    directorio.mkdir(parents=True, exist_ok=True)
    nombre_tmp = f".{ruta.name}.{uuid.uuid4().hex}.tmp"
    ruta_tmp = directorio / nombre_tmp
    fd = os.open(str(ruta_tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    publicado = False
    try:
        _escribir_bytes_durables(fd, texto.encode("utf-8"))
        os.close(fd)
        fd = -1
        os.link(str(ruta_tmp), str(ruta))
        publicado = True
        os.unlink(str(ruta_tmp))
        fsync_dir(directorio)
    except BaseException:
        if fd >= 0:
            os.close(fd)
        if not publicado:
            # Fallo ANTES de publicar: el tmp no es evidencia de nada; se limpia.
            # El cleanup no debe ocultar la excepción original (NK14/A21).
            with contextlib.suppress(OSError):
                os.unlink(str(ruta_tmp))
        raise


def actualizar_pending_atomico_durable(ruta: Path, texto: str) -> None:
    """Reemplaza el contenido de ``ruta`` de forma atómica y durable (NK14).

    Secuencia exacta del kernel::

        tmp := <dir>/.<ruta.name>.<uuid4().hex>.tmp
        write ; fsync(tmp) ; os.replace(tmp, ruta) ; fsync_dir(dir)

    Propiedades:

    - el ``tmp`` vive en el **mismo** directorio que ``ruta`` (mismo filesystem)
      para que ``os.replace`` sea atómico;
    - ``ruta`` pasa del contenido **antiguo** al **nuevo** completo: nunca un
      contenido mezclado o parcial;
    - un fallo **antes** de ``os.replace`` deja ``ruta`` intacta y elimina el
      ``tmp``;
    - el ``fsync`` del fichero precede a la publicación; el ``fsync`` del
      directorio la sigue (orden NK14);
    - la excepción original nunca queda ocultada por el cleanup.
    """
    directorio = ruta.parent
    directorio.mkdir(parents=True, exist_ok=True)
    nombre_tmp = f".{ruta.name}.{uuid.uuid4().hex}.tmp"
    ruta_tmp = directorio / nombre_tmp
    fd = os.open(str(ruta_tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    publicado = False
    try:
        _escribir_bytes_durables(fd, texto.encode("utf-8"))
        os.close(fd)
        fd = -1
        os.replace(str(ruta_tmp), str(ruta))
        publicado = True
        fsync_dir(directorio)
    except BaseException:
        if fd >= 0:
            os.close(fd)
        if not publicado:
            with contextlib.suppress(OSError):
                os.unlink(str(ruta_tmp))
        raise


def escribir_json_durable(ruta: Path, texto: str) -> None:
    """Escribe ``texto`` en ``ruta`` de forma atómica y durable (NK14).

    Secuencia exacta: ``tmp + fsync(fichero) + os.replace + fsync_dir(parent)``.
    Expone la durabilidad NK14 para dueños de ficheros **administrativos** que no
    son el pendiente de gameplay: R1-06 W5 lo usa para el journal de migración
    (``storage/campañas/<c>/migracion/journal.json``). El llamador es el dueño del
    fichero; esta función no conoce semántica.
    """
    _escribir_json_atomico(ruta, texto)
    fsync_dir(ruta.parent)


def eliminar_pending_durable(ruta: Path) -> None:
    """Elimina ``ruta`` de forma durable (NK14): ``unlink`` + ``fsync_dir``.

    - ``ruta`` inexistente ⇒ no-op (idempotente); el ``fsync`` del directorio se
      hace igualmente para que el *namespace* quede sincronizado;
    - un ``unlink`` que falla (permisos, E/S) se propaga: no se declara éxito
      lógico;
    - un ``unlink`` con éxito cuyo ``fsync`` de directorio falla **propaga** el
      fallo de durabilidad (el llamador no puede dar por cerrada la eliminación).
    """
    directorio = ruta.parent
    with contextlib.suppress(FileNotFoundError):
        os.unlink(str(ruta))
    fsync_dir(directorio)


def _reescribir_contenido(ruta: Path, texto: str) -> None:
    """Reescribe `ruta` con `texto` de forma atómica (`tmp + fsync + replace`).

    Único uso autorizado hoy: sanear la cola truncada de `eventos.jsonl` en
    `RegistroEventosEstado.sanear_cola`, que NO es un append (añadiría una línea)
    y cuyo escritor es único (monoproceso, §11 R9). No es una vía de mutación de
    estado autoritativo ni de auditoría: el log sigue siendo append-only en su
    semántica (ningún evento ya completado se reescribe ni se borra).
    """
    _escribir_json_atomico(ruta, texto)
