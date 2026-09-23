"""Aserciones físicas de filesystem para los tests de R1-05 (W0b).

Cada helper aserta una propiedad **observable en disco**, no una llamada simulada:
bytes exactos, prefijo por ``sha256``, ausencia de ``.tmp`` residual, orden de
``fsync`` a partir de un registro de espías. Son las aserciones que las waves
posteriores (W2a-W13) reutilizan para no reescribirlas en cada test.

**Sin ``subprocess``**: la orquestación de procesos reales vive en
``scripts/r1_05/crash_harness.py`` (fuera de ``tests/**`` por I-3).

Estas funciones lanzan ``AssertionError`` con mensajes que nombran el artefacto y
la expectativa, para que un rojo sea diagnosticable sin abrir el test.
"""

from __future__ import annotations

from pathlib import Path

from tests._r1_05_harness.storage import (
    leer_bytes,
    prefijo_sha256,
    residuos_tmp,
    sha256_bytes,
    sha256_fichero,
)


def assert_bytes_equal(campana: Path, nombre: str, esperado: bytes) -> None:
    """Los bytes de ``campana/nombre`` son **exactamente** ``esperado``."""
    real = leer_bytes(campana, nombre)
    assert real == esperado, (
        f"{nombre}: bytes distintos\n  esperado ({len(esperado)}): {esperado!r}"
        f"\n  real     ({len(real)}): {real!r}"
    )


def assert_bytes_ausentes(campana: Path, nombre: str) -> None:
    """``campana/nombre`` **no** existe (evidencia de «post-crash no escribió»)."""
    ruta = Path(campana) / nombre
    assert not ruta.exists(), f"{nombre} existe y no debería: {ruta}"


def assert_bytes_presentes(campana: Path, nombre: str) -> None:
    """``campana/nombre`` existe como fichero."""
    ruta = Path(campana) / nombre
    assert ruta.is_file(), f"{nombre} no existe como fichero: {ruta}"


def assert_prefijo_sha256(campana: Path, nombre: str, longitud: int, sha_esperado: str) -> None:
    """Los primeros ``longitud`` bytes de ``campana/nombre`` conservan su ``sha256``.

    Detecta un prefijo confirmado que cambió de contenido con la misma longitud.
    """
    real = prefijo_sha256(campana, nombre, longitud)
    assert real == sha_esperado, (
        f"{nombre}: prefijo [0:{longitud}] cambió de huella\n"
        f"  esperado: {sha_esperado}\n  real     : {real}"
    )


def assert_prefijo_igual(campana: Path, nombre: str, longitud: int, bytes_esperados: bytes) -> None:
    """Los primeros ``longitud`` bytes coinciden byte a byte con ``bytes_esperados``."""
    real = leer_bytes(campana, nombre)[:longitud]
    assert real == bytes_esperados, (
        f"{nombre}: prefijo [0:{longitud}] distinto\n  esperado: {bytes_esperados!r}"
        f"\n  real     : {real!r}"
    )


def assert_no_tmp_residual(campana: Path) -> None:
    """No quedan ficheros ``*.tmp`` en ``campana`` (sin residuo de escritura)."""
    residuos = residuos_tmp(campana)
    assert residuos == [], f"residuos .tmp inesperados en {campana}: {residuos}"


def assert_atomic_publish(campana: Path, nombre: str, esperado: bytes) -> None:
    """Publicación atómica: el contenido final es exacto y no hay ``.tmp`` residual.

    Verifica las dos caras de una publicación ``tmp + fsync + replace``: el
    destino tiene el contenido completo y el temporal intermedio no sobrevive.
    """
    assert_bytes_equal(campana, nombre, esperado)
    assert_no_tmp_residual(campana)


def assert_fsync_order(registro: list[str], *esperado: str) -> None:
    """El registro de espías de ``fsync``/``replace`` sigue exactamente ``esperado``.

    ``registro`` lo llena el test (o un espía sobre ``estado/io.py``) en orden de
    llamada; aquí se aserta la secuencia completa. No usa procesos: es una
    aserción sobre el orden observable de las llamadas de durabilidad.
    """
    assert list(registro) == list(esperado), (
        f"orden de fsync/publicación distinto\n  esperado: {list(esperado)}"
        f"\n  real    : {list(registro)}"
    )


def assert_sha256_del_fichero(campana: Path, nombre: str, esperado: bytes) -> None:
    """``sha256`` de ``campana/nombre`` coincide con el de ``esperado``."""
    real = sha256_fichero(campana, nombre)
    esperado_sha = sha256_bytes(esperado)
    assert real == esperado_sha, (
        f"{nombre}: sha256 distinto\n  esperado: {esperado_sha}\n  real    : {real}"
    )
