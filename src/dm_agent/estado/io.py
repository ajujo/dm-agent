"""Utilidades de E/S atómica para el paquete estado."""

from __future__ import annotations

import os
import tempfile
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


def _reescribir_contenido(ruta: Path, texto: str) -> None:
    """Reescribe `ruta` con `texto` de forma atómica (`tmp + fsync + replace`).

    Único uso autorizado hoy: sanear la cola truncada de `eventos.jsonl` en
    `RegistroEventosEstado.sanear_cola`, que NO es un append (añadiría una línea)
    y cuyo escritor es único (monoproceso, §11 R9). No es una vía de mutación de
    estado autoritativo ni de auditoría: el log sigue siendo append-only en su
    semántica (ningún evento ya completado se reescribe ni se borra).
    """
    _escribir_json_atomico(ruta, texto)
