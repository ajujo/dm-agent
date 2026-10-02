"""Tests de W0 (R1-06): backup verificado/restaurable sobre fixtures legacy.

Cubren el contrato congelado del PLAN §6: manifest no autoreferente, estados,
path safety, aislamiento, TOCTOU/S1, IO/ENOSPC, idempotencia y no-mutación del
source. Todo sobre ``tmp_path``; nunca sobre ``./storage`` real.
"""

from __future__ import annotations

import errno
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.backup import FicheroBackup, ManifestBackup
from dm_agent.estado import backup as bk
from tests import _r1_06_harness as h

SHA_CERO = "0" * 64


def _crear(tmp_path: Path, campaign_id: str = "campana_legacy") -> Path:
    h.crear_campana_legacy(tmp_path, campaign_id)
    return tmp_path


def _backup(tmp_path: Path, campaign_id: str = "campana_legacy") -> Path:
    manifest = bk.crear_backup(tmp_path, campaign_id, migracion_id="mig1", clase_origen="L3")
    assert manifest.verificado is True
    return bk.ruta_backup(tmp_path, campaign_id, "mig1")


# -- creación y contrato del manifest --------------------------------------- #


def test_crear_backup_copia_bytes_y_no_muta_source(tmp_path: Path) -> None:
    raiz = _crear(tmp_path)
    origen = raiz / "campañas" / "campana_legacy"
    antes = h.inventario_ficheros(origen)

    manifest = bk.crear_backup(raiz, "campana_legacy", migracion_id="mig1", clase_origen="L3")

    assert manifest.completo is True
    assert manifest.verificado is True
    assert manifest.campaign_id == "campana_legacy"
    assert manifest.source_root_relative == "campañas/campana_legacy"
    assert manifest.files, "el inventario no puede estar vacío"
    # Source intacto, byte a byte.
    assert h.inventario_ficheros(origen) == antes
    # Sin artefactos current creados por W0.
    assert not (origen / "meta.json").exists()
    assert not (origen / "estado_partida.json").exists()


def test_manifest_no_es_autoreferente(tmp_path: Path) -> None:
    _crear(tmp_path)
    ruta = _backup(tmp_path)
    manifest_bytes = (ruta / bk.NOMBRE_MANIFEST).read_bytes()
    companion = (ruta / bk.NOMBRE_MANIFEST_SHA256).read_text(encoding="ascii").strip()

    assert companion == h.sha256_bytes(manifest_bytes)
    # El hash del manifest no vive dentro de sus propios bytes.
    assert "manifest_sha256" not in manifest_bytes.decode("utf-8")
    assert h.sha256_bytes(manifest_bytes) not in manifest_bytes.decode("utf-8")


def test_verificar_backup_marca_verificado_y_es_idempotente(tmp_path: Path) -> None:
    _crear(tmp_path)
    ruta = _backup(tmp_path)
    primera = (ruta / bk.NOMBRE_MANIFEST).read_bytes()
    manifest = bk.verificar_backup(ruta)
    assert manifest.verificado is True
    # Idempotente: ya verificado ⇒ no reescribe.
    assert (ruta / bk.NOMBRE_MANIFEST).read_bytes() == primera


def test_inventario_ordenado_y_sin_mtime(tmp_path: Path) -> None:
    raiz = _crear(tmp_path)
    manifest = bk.crear_backup(raiz, "campana_legacy", migracion_id="mig1")
    rutas = [f.relative_path for f in manifest.files]
    assert rutas == sorted(rutas)
    assert "eventos.jsonl" in rutas
    assert "narrativa/entradas.jsonl" in rutas


# -- verificación / manipulación -------------------------------------------- #


def test_fichero_alterado_falla_hash_mismatch(tmp_path: Path) -> None:
    _crear(tmp_path)
    ruta = _backup(tmp_path)
    victima = ruta / bk.SUBDIR_FILES / "eventos.jsonl"
    h.mutar_fichero(victima)
    with pytest.raises(bk.ErrorBackupHashMismatch):
        bk.verificar_backup(ruta)


def test_fichero_ausente_falla_hash_mismatch(tmp_path: Path) -> None:
    _crear(tmp_path)
    ruta = _backup(tmp_path)
    (ruta / bk.SUBDIR_FILES / "eventos.jsonl").unlink()
    with pytest.raises(bk.ErrorBackupHashMismatch):
        bk.verificar_backup(ruta)


def test_manifest_alterado_falla_manifest_invalido(tmp_path: Path) -> None:
    _crear(tmp_path)
    ruta = _backup(tmp_path)
    ruta_manifest = ruta / bk.NOMBRE_MANIFEST
    datos = json.loads(ruta_manifest.read_text(encoding="utf-8"))
    datos["creado_en"] = "2020-01-01T00:00:00+00:00"
    ruta_manifest.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(bk.ErrorBackupManifestInvalido):
        bk.verificar_backup(ruta)


def test_companion_ausente_falla_manifest_invalido(tmp_path: Path) -> None:
    _crear(tmp_path)
    ruta = _backup(tmp_path)
    (ruta / bk.NOMBRE_MANIFEST_SHA256).unlink()
    with pytest.raises(bk.ErrorBackupManifestInvalido):
        bk.leer_manifest_backup(ruta)


# -- restore / restaurabilidad ---------------------------------------------- #


def test_restore_a_temp_reproduce_y_reverifica(tmp_path: Path) -> None:
    _crear(tmp_path)
    ruta = _backup(tmp_path)
    destino = tmp_path / "restore"
    manifest = bk.restaurar_backup(ruta, destino)
    esperado = sorted((f.relative_path, f.size, f.sha256) for f in manifest.files)
    assert h.inventario_ficheros(destino) == esperado
    assert bk.clasificar_backup(ruta) is bk.EstadoBackup.RESTORABLE
    bk.probar_restauracion(ruta)


def test_restore_verification_es_load_bearing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W0-R1(A): la comparación final del árbol restaurado es load-bearing.

    Si `restaurar_backup` (o `probar_restauracion`) dejara de comparar el árbol
    restaurado contra el manifest, este test se vuelve ROJO: el destino queda
    corrupto y NO se eleva `ErrorBackupRestoreVerify`.
    """
    _crear(tmp_path)
    ruta = _backup(tmp_path)
    original = bk._copiar_fichero

    def _copia_y_corrompe(src: Path, dst: Path) -> None:
        original(src, dst)
        with dst.open("ab") as f:
            f.write(b"corrupto")

    monkeypatch.setattr(bk, "_copiar_fichero", _copia_y_corrompe)
    with pytest.raises(bk.ErrorBackupRestoreVerify):
        bk.restaurar_backup(ruta, tmp_path / "restore_corrupto")
    with pytest.raises(bk.ErrorBackupRestoreVerify):
        bk.probar_restauracion(ruta)


def test_publicacion_manifest_hace_fsync_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W0-R1(B): la publicación durable del manifest hace `fsync_dir` del padre.

    Si `_publicar_bytes` dejara de llamar a `fsync_dir`, no habría ninguna llamada
    para el directorio del backup y el test se vuelve ROJO.
    """
    _crear(tmp_path)
    llamadas: list[Path] = []
    original = bk.fsync_dir

    def _espia(directorio: Path) -> None:
        llamadas.append(Path(directorio))
        original(directorio)

    monkeypatch.setattr(bk, "fsync_dir", _espia)
    ruta = bk.ruta_backup(tmp_path, "campana_legacy", "mig1")
    bk.crear_backup(tmp_path, "campana_legacy", migracion_id="mig1", clase_origen="L3")
    assert ruta in llamadas, "la publicación del manifest debe fsync_dir del backup"


def test_restore_destino_no_vacio_falla_cerrado(tmp_path: Path) -> None:
    _crear(tmp_path)
    ruta = _backup(tmp_path)
    destino = tmp_path / "restore"
    destino.mkdir()
    (destino / "ya_existe.txt").write_text("x", encoding="utf-8")
    with pytest.raises(bk.ErrorBackupIO):
        bk.restaurar_backup(ruta, destino)


def test_restore_no_crea_campanas_ajenas(tmp_path: Path) -> None:
    raiz = _crear(tmp_path)
    h.crear_storage_multicampaign(raiz, ("campana_a", "campana_b"))
    bk.crear_backup(raiz, "campana_a", migracion_id="migA")
    bk.crear_backup(raiz, "campana_b", migracion_id="migB")
    destino = tmp_path / "restore_a"
    bk.restaurar_backup(bk.ruta_backup(raiz, "campana_a", "migA"), destino)
    rels = {r for r, _, _ in h.inventario_ficheros(destino)}
    assert all("campana_b" not in r for r in rels)


# -- path safety ------------------------------------------------------------ #


def test_crear_backup_campaign_id_con_traversal_falla(tmp_path: Path) -> None:
    _crear(tmp_path)
    with pytest.raises(bk.ErrorBackupIO):
        bk.crear_backup(tmp_path, "../evil", migracion_id="mig1")


def test_schema_rechaza_relative_path_traversal() -> None:
    for malo in ("../evil", "/abs", "a/../../b", "a\\b", "./a", "a//b"):
        with pytest.raises(ValidationError):
            FicheroBackup(relative_path=malo, size=0, sha256=SHA_CERO)


def test_symlink_en_source_rechazado(tmp_path: Path) -> None:
    h.crear_symlink_escape(tmp_path)
    with pytest.raises(bk.ErrorBackupIO):
        bk.crear_backup(tmp_path, "campana_link", migracion_id="mig1")


# -- aislamiento ------------------------------------------------------------ #


def test_aislamiento_cross_campaign(tmp_path: Path) -> None:
    raiz = _crear(tmp_path)
    h.crear_storage_multicampaign(raiz, ("campana_a", "campana_b"))
    ma = bk.crear_backup(raiz, "campana_a", migracion_id="migA")
    mb = bk.crear_backup(raiz, "campana_b", migracion_id="migB")
    assert {f.relative_path for f in ma.files} == {f.relative_path for f in mb.files}
    # Los manifests no se cruzan ni comparten directorio.
    assert bk.ruta_backup(raiz, "campana_a", "migA") != bk.ruta_backup(raiz, "campana_b", "migB")
    assert ma.campaign_id == "campana_a" and mb.campaign_id == "campana_b"


# -- TOCTOU / S1 ------------------------------------------------------------ #


def test_toctou_source_cambia_falla_cerrado(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raiz = _crear(tmp_path)
    origen = raiz / "campañas" / "campana_legacy"
    original = bk._copiar_fichero
    mutado = {"hecho": False}

    def _copia_y_muta(src: Path, dst: Path) -> None:
        original(src, dst)
        if not mutado["hecho"]:
            h.mutar_fichero(origen / "eventos.jsonl", b"\n# cambio\n")
            mutado["hecho"] = True

    monkeypatch.setattr(bk, "_copiar_fichero", _copia_y_muta)
    with pytest.raises(bk.ErrorBackupHashMismatch):
        bk.crear_backup(raiz, "campana_legacy", migracion_id="mig1")
    # Source sigue siendo el mutado por el test (nunca lo toca el backup), pero no
    # queda backup VERIFIED ni directorio con manifest.
    ruta = bk.ruta_backup(raiz, "campana_legacy", "mig1")
    assert not (ruta / bk.NOMBRE_MANIFEST).exists()


# -- IO / ENOSPC ------------------------------------------------------------ #


def test_io_error_falla_cerrado_y_source_intacto(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raiz = _crear(tmp_path)
    origen = raiz / "campañas" / "campana_legacy"
    antes = h.inventario_ficheros(origen)

    def _fallo(src: Path, dst: Path) -> None:
        raise OSError(errno.EIO, "io simulado")

    monkeypatch.setattr(bk, "_copiar_fichero", _fallo)
    with pytest.raises(bk.ErrorBackupIO):
        bk.crear_backup(raiz, "campana_legacy", migracion_id="mig1")
    assert h.inventario_ficheros(origen) == antes
    assert not (bk.ruta_backup(raiz, "campana_legacy", "mig1") / bk.NOMBRE_MANIFEST).exists()


def test_enospc_falla_cerrado_y_source_intacto(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raiz = _crear(tmp_path)
    origen = raiz / "campañas" / "campana_legacy"
    antes = h.inventario_ficheros(origen)

    def _sin_espacio(src: Path, dst: Path) -> None:
        raise OSError(errno.ENOSPC, "no space left on device")

    monkeypatch.setattr(bk, "_copiar_fichero", _sin_espacio)
    with pytest.raises(bk.ErrorBackupENOSPC):
        bk.crear_backup(raiz, "campana_legacy", migracion_id="mig1")
    assert h.inventario_ficheros(origen) == antes


# -- idempotencia / estados ------------------------------------------------- #


def test_segundo_backup_no_sobreescribe(tmp_path: Path) -> None:
    raiz = _crear(tmp_path)
    bk.crear_backup(raiz, "campana_legacy", migracion_id="mig1")
    with pytest.raises(bk.ErrorBackupIO):
        bk.crear_backup(raiz, "campana_legacy", migracion_id="mig1")


def test_clasificar_estados(tmp_path: Path) -> None:
    raiz = _crear(tmp_path)
    ruta = bk.ruta_backup(raiz, "campana_legacy", "mig1")
    # Sin manifest pero con copias ⇒ CREATED.
    (ruta / bk.SUBDIR_FILES).mkdir(parents=True)
    assert bk.clasificar_backup(ruta) is bk.EstadoBackup.CREATED

    # Backup bueno ⇒ RESTORABLE.
    bk._descartar_backup_parcial(ruta)
    bk.crear_backup(raiz, "campana_legacy", migracion_id="mig2")
    ruta2 = bk.ruta_backup(raiz, "campana_legacy", "mig2")
    assert bk.clasificar_backup(ruta2) is bk.EstadoBackup.RESTORABLE

    # Sin companion ⇒ COMPLETE (no VERIFIED).
    (ruta2 / bk.NOMBRE_MANIFEST_SHA256).unlink()
    assert bk.clasificar_backup(ruta2) is bk.EstadoBackup.COMPLETE


def test_manifest_valido_rechaza_version_desconocida(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        ManifestBackup(
            version_manifest=2,
            campaign_id="c",
            migracion_id="m",
            clase_origen="L3",
            source_root_relative="campañas/c",
            files=[],
            completo=True,
            verificado=True,
            creado_en="2026-01-01T00:00:00+00:00",
        )
