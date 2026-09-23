"""Helpers de storage temporal para los tests de R1-05 (W0b).

Construyen campañas mínimas sobre ``tmp_path`` y leen evidencia física (bytes,
``sha256``, inventario). **Sin ``subprocess``** y sin tocar ``./storage``: todo
vivirá bajo el ``tmp_path`` que el test pasa.

El objetivo es que las waves posteriores (W2a-W13) midan el disco con las mismas
primitivas y no reinventen lectura/``sha256``/inventario en cada test.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

#: Marcadores canónicos de directorio de una campaña mínima (forma, no semántica
#: R1-05: sólo nombres de fichero para tests de filesystem).
ARCHIVO_ESTADO = "estado_actual.json"
ARCHIVO_EVENTOS = "eventos.jsonl"
ARCHIVO_SESION = "sesion.json"
ARCHIVO_NARRATIVA = "memoria_narrativa.json"


def crear_campana_minima(raiz: Path, campana_id: str = "campana_test") -> Path:
    """Crea ``raiz/<campana_id>/`` vacía y devuelve la ruta de la campaña.

    No escribe ficheros: cada test decide qué artefactos necesita. Devuelve la
    ruta para pasarla a los helpers de lectura.
    """
    campana = Path(raiz) / campana_id
    campana.mkdir(parents=True, exist_ok=True)
    return campana


def escribir_bytes(campana: Path, nombre: str, datos: bytes) -> Path:
    """Escribe ``datos`` en ``campana/nombre`` (sin ``fsync``) y devuelve la ruta.

    Para preparar fixtures; la durabilidad explícita es responsabilidad del
    helper o del escenario correspondiente.
    """
    campana = Path(campana)
    campana.mkdir(parents=True, exist_ok=True)
    ruta = campana / nombre
    ruta.write_bytes(datos)
    return ruta


def leer_bytes(campana: Path, nombre: str) -> bytes:
    """Lee los bytes físicos de ``campana/nombre``."""
    return (Path(campana) / nombre).read_bytes()


def existe(campana: Path, nombre: str) -> bool:
    """True si ``campana/nombre`` existe como fichero."""
    return (Path(campana) / nombre).is_file()


def sha256_bytes(datos: bytes) -> str:
    """``sha256`` hex de ``datos``."""
    return hashlib.sha256(datos).hexdigest()


def sha256_fichero(campana: Path, nombre: str) -> str:
    """``sha256`` hex de ``campana/nombre``."""
    return sha256_bytes(leer_bytes(campana, nombre))


def prefijo_sha256(campana: Path, nombre: str, longitud: int) -> str:
    """``sha256`` hex de los primeros ``longitud`` bytes de ``campana/nombre``.

    Es la medida canónica de prefijo confirmado (bytes ``[0:longitud]``): permite
    asertar que un prefijo no cambió sin depender del sufijo.
    """
    return sha256_bytes(leer_bytes(campana, nombre)[:longitud])


def inventario(campana: Path) -> list[str]:
    """Nombres de fichero presentes en ``campana``, ordenados."""
    raiz = Path(campana)
    if not raiz.is_dir():
        return []
    return sorted(p.name for p in raiz.iterdir() if p.is_file())


def residuos_tmp(campana: Path) -> list[str]:
    """Nombres de ficheros ``*.tmp`` presentes en ``campana`` (residuo de escritura)."""
    return [n for n in inventario(campana) if n.endswith(".tmp")]
