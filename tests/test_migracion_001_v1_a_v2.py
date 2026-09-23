"""Tests del migrador de forma `EstadoPartida` v1→v2 (R1-05-NK14.1).

El migrador **no** toca storage productivo: aquí se ejercita sobre fixtures
temporales. Se verifica la forma de campos (tres offset + tres huellas + `id` de
commit a `null`), la conservación de `sesion_id`, la subida `1 -> 2`, la
idempotencia y el backup verificado (AGENTS §16).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest


def _cargar_migrador() -> ModuleType:
    """Carga `scripts/migraciones/001_estado_partida_v1_a_v2.py` por ruta.

    El módulo está **numerado** (`001_*`, AGENTS §10), así que su nombre no es un
    identificador Python válido y no se importa con `import`; se carga por ruta.
    """
    ruta = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "migraciones"
        / "001_estado_partida_v1_a_v2.py"
    )
    spec = importlib.util.spec_from_file_location("migracion_001", ruta)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


_migrador = _cargar_migrador()
CAMPOS_NUEVOS_NULL = _migrador.CAMPOS_NUEVOS_NULL
ErrorMigracion = _migrador.ErrorMigracion
migrar_archivo = _migrador.migrar_archivo
migrar_payload_v1_a_v2 = _migrador.migrar_payload_v1_a_v2

_PAYLOAD_V1 = {
    "id": "M-1",
    "campaña_id": "camp-1",
    "personaje_activo_id": "pj-1",
    "fase_actual": "social",
    "escena_actual": "esc-3",
    "turno": 5,
    "sesion_id": "ses-9",
    "version_schema": 1,
}


def test_migrar_conserva_sesion_id_y_campos_v1() -> None:
    """`sesion_id` y el resto de campos de v1 se conservan sin cambio (NK14.1)."""
    v2 = migrar_payload_v1_a_v2(dict(_PAYLOAD_V1))
    assert v2["sesion_id"] == "ses-9"
    assert v2["id"] == "M-1"
    assert v2["turno"] == 5
    assert v2["escena_actual"] == "esc-3"
    assert v2["fase_actual"] == "social"


def test_migrar_introduce_siete_campos_a_null() -> None:
    """Los 7 campos nuevos de v2 nacen a `null` (UNKNOWN), no a `0` (NK14.1)."""
    v2 = migrar_payload_v1_a_v2(dict(_PAYLOAD_V1))
    assert len(CAMPOS_NUEVOS_NULL) == 7
    for campo in CAMPOS_NUEVOS_NULL:
        assert v2[campo] is None, f"{campo} debe nacer null"


def test_migrar_sube_version_a_dos() -> None:
    """La versión sube `1 -> 2` (NK14.1)."""
    assert migrar_payload_v1_a_v2(dict(_PAYLOAD_V1))["version_schema"] == 2


def test_migrar_es_idempotente_en_payload() -> None:
    """Aplicar 2× en memoria ⇒ payload idéntico (idempotencia)."""
    v2a = migrar_payload_v1_a_v2(dict(_PAYLOAD_V1))
    v2b = migrar_payload_v1_a_v2(dict(v2a))
    assert v2a == v2b


def test_migrar_version_no_soportada_se_rechaza() -> None:
    """Una versión que no es 1 ni 2 ⇒ `ErrorMigracion` (fail-closed)."""
    with pytest.raises(ErrorMigracion):
        migrar_payload_v1_a_v2({**_PAYLOAD_V1, "version_schema": 3})


def test_migrar_archivo_escribe_v2_y_deja_backup_verificado(tmp_path: Path) -> None:
    """La migración de archivo escribe v2 y deja un backup con los bytes originales."""
    ruta = tmp_path / "storage" / "estado_partida.json"
    ruta.parent.mkdir(parents=True)
    original = json.dumps(_PAYLOAD_V1, ensure_ascii=False, indent=2) + "\n"
    ruta.write_text(original, encoding="utf-8")

    backup = migrar_archivo(ruta, raiz_backups=tmp_path / "storage" / "_backups")

    # El backup existe y conserva los bytes originales exactos.
    assert backup.is_file()
    assert backup.read_text(encoding="utf-8") == original
    # El archivo migrado es v2 y conserva sesion_id.
    migrado = json.loads(ruta.read_text(encoding="utf-8"))
    assert migrado["version_schema"] == 2
    assert migrado["sesion_id"] == "ses-9"
    for campo in CAMPOS_NUEVOS_NULL:
        assert migrado[campo] is None


def test_migrar_archivo_aplicar_dos_veces_deja_bytes_identicos(tmp_path: Path) -> None:
    """Aplicar 2× sobre el archivo ⇒ bytes idénticos (idempotencia real, NK14.1)."""
    ruta = tmp_path / "estado_partida.json"
    ruta.write_text(json.dumps(_PAYLOAD_V1, indent=2) + "\n", encoding="utf-8")
    raiz_backups = tmp_path / "_backups"

    migrar_archivo(ruta, raiz_backups=raiz_backups)
    bytes_tras_primera = ruta.read_bytes()
    migrar_archivo(ruta, raiz_backups=raiz_backups)
    assert ruta.read_bytes() == bytes_tras_primera
