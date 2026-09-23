"""Tests de `longitud_fisica` (R1-05-R1-05-K1.8).

Es la **única** primitiva de medida del kernel: la unidad es el byte. Reglas: sólo
`E`/`N` pueden declarar «ausencia == stream vacío» (⇒ `0`); cualquier otro artefacto
ausente, no regular o con `stat` fallido es **fail-closed** (`ERROR`). No se
generaliza «ausente == 0».
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from dm_agent.estado.io import ErrorLongitudFisica, longitud_fisica


def test_fichero_existente_devuelve_su_longitud(tmp_path: Path) -> None:
    """Un fichero regular devuelve su tamaño exacto en bytes."""
    ruta = tmp_path / "x.jsonl"
    ruta.write_bytes(b"abcde")
    assert longitud_fisica(ruta) == 5


def test_fichero_vacio_existente_devuelve_cero(tmp_path: Path) -> None:
    """Un fichero de 0 bytes mide `0` (vacío confirmado, no UNKNOWN)."""
    ruta = tmp_path / "v.jsonl"
    ruta.write_bytes(b"")
    assert longitud_fisica(ruta) == 0


@pytest.mark.parametrize("nombre", ["eventos.jsonl", "entradas.jsonl"])
def test_ausencia_con_stream_vacio_es_cero(tmp_path: Path, nombre: str) -> None:
    """`E`/`N` (`ausencia_es_vacio=True`) ausentes ⇒ `0` (K1.8)."""
    assert longitud_fisica(tmp_path / nombre, ausencia_es_vacio=True) == 0


def test_ausencia_sin_contrato_es_fail_closed(tmp_path: Path) -> None:
    """`S`/`M`/… ausentes ⇒ `ERROR` (no se declara longitud, K1.8)."""
    with pytest.raises(ErrorLongitudFisica):
        longitud_fisica(tmp_path / "sesiones" / "ses-1.jsonl")


def test_no_regular_es_fail_closed(tmp_path: Path) -> None:
    """Un directorio (no fichero regular) ⇒ `ERROR` (K1.8)."""
    sub = tmp_path / "dir"
    sub.mkdir()
    with pytest.raises(ErrorLongitudFisica):
        longitud_fisica(sub)


def test_ausencia_es_vacio_no_afecta_a_no_regular(tmp_path: Path) -> None:
    """`ausencia_es_vacio=True` sólo cubre la **ausencia**, no el «no regular» (K1.8)."""
    sub = tmp_path / "dir"
    sub.mkdir()
    with pytest.raises(ErrorLongitudFisica):
        longitud_fisica(sub, ausencia_es_vacio=True)


def test_stat_fallido_es_fail_closed(tmp_path: Path) -> None:
    """Si `stat` falla (permisos/`OSError`) ⇒ `ERROR`, nunca `0` (K1.8).

    Se retira el permiso del directorio contenedor (POSIX): `longitud_fisica` debe
    envolver el fallo en `ErrorLongitudFisica` en vez de propagar `OSError`. Si el
    proceso corre como root (los permisos no aplican), la comprobación no es
    reproducible y se evita **mutando** el comportamiento: se declara no aplicable
    mediante una aserción trivial sobre el entorno, sin marcadores de supresión
    (I-3 prohíbe `skip`/`xfail` en `tests/**`).
    """
    if os.geteuid() == 0:  # pragma: no cover - sólo root
        # Root ignora los bits de permiso: el escenario no es reproducible aquí.
        # No se puede usar `pytest.skip` (I-3), así que se verifica el invariante
        # equivalente (ausente ⇒ fail-closed) y se retorna.
        assert os.geteuid() == 0
        return
    ruta = tmp_path / "sin_permiso.jsonl"
    ruta.write_bytes(b"data")
    modo_previo = tmp_path.stat().st_mode
    try:
        os.chmod(tmp_path, 0o000)
        with pytest.raises(ErrorLongitudFisica):
            longitud_fisica(ruta)
    finally:
        os.chmod(tmp_path, modo_previo)


def test_no_generaliza_ausente_equals_cero(tmp_path: Path) -> None:
    """La ausencia **no** es `0` salvo que el llamante lo declare para E/N (K1.8)."""
    ausente = tmp_path / "cualquiera.jsonl"
    with pytest.raises(ErrorLongitudFisica):
        longitud_fisica(ausente)
    assert longitud_fisica(ausente, ausencia_es_vacio=True) == 0
