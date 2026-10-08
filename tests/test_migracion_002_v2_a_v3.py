"""R2 W6 — migrador de forma `EstadoPartida` v2 → v3 (`002`) y cadena con `001`.

Cubre: derivación/no-fabricación de `capitulo_id`, idempotencia, backup verificado,
rechazo de v1 directo y cadena unívoca v1→001→v2→002→v3.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_RAIZ = Path(__file__).resolve().parents[1]


def _cargar(nombre: str):
    ruta = _RAIZ / "scripts" / "migraciones" / nombre
    spec = importlib.util.spec_from_file_location(nombre[:-3], ruta)
    assert spec and spec.loader
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


m001 = _cargar("001_estado_partida_v1_a_v2.py")
m002 = _cargar("002_estado_partida_v2_a_v3.py")

_C = "campana_demo"


def _payload_v1() -> dict:
    return {
        "id": "m1",
        "campaña_id": _C,
        "personaje_activo_id": None,
        "fase_actual": "exploracion",
        "escena_actual": "sotano",
        "turno": 3,
        "sesion_id": None,
        "version_schema": 1,
    }


def _payload_v2(**over) -> dict:
    base = {
        "id": "m1",
        "campaña_id": _C,
        "personaje_activo_id": None,
        "fase_actual": "exploracion",
        "escena_actual": "sotano",
        "turno": 3,
        "sesion_id": None,
        "sesion_bytes_confirmados": None,
        "sesion_prefix_sha256": None,
        "evento_confirmado_id": None,
        "eventos_byte_offset": None,
        "eventos_prefix_sha256": None,
        "narrativa_bytes_confirmados": None,
        "narrativa_prefix_sha256": None,
        "version_schema": 2,
    }
    base.update(over)
    return base


# -- transform puro ------------------------------------------------------------ #


def test_v2_a_v3_deriva_capitulo_aportado() -> None:
    out = m002.migrar_payload_v2_a_v3(_payload_v2(), capitulo_id="cap:uno")
    assert out["version_schema"] == 3
    assert out["capitulo_id"] == "cap:uno"
    assert out["escena_actual"] == "sotano"


def test_v2_a_v3_sin_evidencia_no_fabrica() -> None:
    out = m002.migrar_payload_v2_a_v3(_payload_v2())
    assert out["capitulo_id"] == ""
    assert out["version_schema"] == 3


def test_v2_a_v3_idempotente() -> None:
    ya = _payload_v2(version_schema=3, capitulo_id="cap:dos")
    out = m002.migrar_payload_v2_a_v3(ya, capitulo_id="cap:otro")
    assert out == ya  # no re-migra ni pisa capítulo


def test_v2_a_v3_rechaza_v1() -> None:
    with pytest.raises(m002.ErrorMigracion):
        m002.migrar_payload_v2_a_v3(_payload_v1())


def test_v2_a_v3_rechaza_version_desconocida() -> None:
    with pytest.raises(m002.ErrorMigracion):
        m002.migrar_payload_v2_a_v3({**_payload_v2(), "version_schema": 9})


# -- archivo + backup + cadena ------------------------------------------------- #


def test_migrar_archivo_v2_a_v3_y_backup(tmp_path: Path) -> None:
    ruta = tmp_path / "estado_partida.json"
    original = json.dumps(_payload_v2(), ensure_ascii=False).encode("utf-8")
    ruta.write_bytes(original)
    backup = m002.migrar_archivo(ruta, raiz_backups=tmp_path / "backups", capitulo_id="cap:uno")
    assert backup.read_bytes() == original  # backup exacto (AGENTS §16)
    out = json.loads(ruta.read_text(encoding="utf-8"))
    assert out["version_schema"] == 3 and out["capitulo_id"] == "cap:uno"


def test_migrar_archivo_v3_idempotente_no_reescribe(tmp_path: Path) -> None:
    ruta = tmp_path / "estado_partida.json"
    contenido = json.dumps(_payload_v2(version_schema=3, capitulo_id="cap:uno")).encode("utf-8")
    ruta.write_bytes(contenido)
    m002.migrar_archivo(ruta, raiz_backups=tmp_path / "b")
    assert ruta.read_bytes() == contenido


def test_cadena_001_luego_002(tmp_path: Path) -> None:
    ruta = tmp_path / "estado_partida.json"
    ruta.write_text(json.dumps(_payload_v1()), encoding="utf-8")
    m001.migrar_archivo(ruta, raiz_backups=tmp_path / "b1")
    assert json.loads(ruta.read_text())["version_schema"] == 2
    m002.migrar_archivo(ruta, raiz_backups=tmp_path / "b2", capitulo_id="cap:uno")
    out = json.loads(ruta.read_text(encoding="utf-8"))
    assert out["version_schema"] == 3 and out["capitulo_id"] == "cap:uno"


def test_cadena_001_no_sube_a_v3_sola(tmp_path: Path) -> None:
    """`001` no introduce `capitulo_id` ni sube a v3; sólo `002`."""
    out = m001.migrar_payload_v1_a_v2(_payload_v1())
    assert out["version_schema"] == 2 and "capitulo_id" not in out


def test_backup_verificado_falla_si_tampered(tmp_path: Path, monkeypatch) -> None:
    ruta = tmp_path / "estado_partida.json"
    ruta.write_text(json.dumps(_payload_v2()), encoding="utf-8")
    # Fuerza un backup distinto para que la verificación por bytes falle.
    real_copy2 = __import__("shutil").copy2

    def copy2_falso(src, dst, **kw):
        real_copy2(src, dst, **kw)
        Path(dst).write_bytes(b"tampered")

    monkeypatch.setattr(m002.shutil, "copy2", copy2_falso)
    with pytest.raises(m002.ErrorMigracion):
        m002.migrar_archivo(ruta, raiz_backups=tmp_path / "b")
