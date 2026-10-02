"""Tests de W2 (R1-06): adopción legacy + entry point + selector.

Cubren W2.a (adopción con backup VERIFIED, zero-event, idempotencia, campos derivados),
W2.b (CLI `migrar-storage` sobre campaña no registrada, identidad explícita, path safety)
y W2.c (selector S0-S3 según §5.3). Todo sobre `tmp_path`; nunca sobre `./storage` real.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from dm_agent import cli
from dm_agent.esquemas.campana import Campaña
from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado import adopcion_legacy as ad
from dm_agent.estado import migracion as mig
from dm_agent.estado import migracion_deteccion as md
from dm_agent.estado.backup import ErrorBackupENOSPC, crear_backup, ruta_backup
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.resolucion_campana import ErrorResolucionCampaña, validar_registrada
from dm_agent.estado.seleccion import (
    cargar_seleccion_de_campaña,
    guardar_seleccion_de_campaña,
    ruta_seleccion,
)
from dm_agent.estado.transicion import GestorTransiciones
from tests import _r1_06_harness as h

_C = "campana_test"


# -- helpers ---------------------------------------------------------------- #


def _sha(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _firma(raiz: Path) -> list[tuple[str, int, str]]:
    return [
        (p.relative_to(raiz).as_posix(), p.stat().st_size, _sha(p))
        for p in sorted(raiz.rglob("*"))
        if p.is_file()
    ]


def _meta(raiz: Path, cid: str = _C) -> Campaña:
    return Campaña.model_validate_json(
        (raiz / "campañas" / cid / "meta.json").read_text(encoding="utf-8")
    )


def _eventos(raiz: Path, cid: str = _C) -> Path:
    return raiz / "campañas" / cid / "eventos.jsonl"


def _legacy(raiz: Path, cid: str = _C, **kwargs: object) -> Path:
    return h.crear_campana_legacy(raiz, cid, **kwargs)  # type: ignore[arg-type]


# -- W2.a: adopción --------------------------------------------------------- #


def test_w2a_l3_adoption_happy(tmp_path: Path) -> None:
    _legacy(tmp_path)
    antes = md.diagnosticar_storage(tmp_path, _C)
    assert antes.clase is md.ClaseStorage.L3_LEGACY_SIN_META

    resultado = mig.migrar_campaña_legacy(tmp_path, _C)

    assert resultado.meta_publicado is True and resultado.ya_registrada is False
    assert (tmp_path / "campañas" / _C / "meta.json").is_file()
    campana = _meta(tmp_path)
    assert campana.id == _C and campana.nombre == _C and campana.version_schema == 1
    assert not (tmp_path / "campañas" / _C / "estado_partida.json").exists()
    assert resultado.backup_dir is not None and Path(resultado.backup_dir).is_dir()


def test_w2a_meta_written_by_single_writer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _legacy(tmp_path)
    llamadas: list[str] = []
    original = GestorEstado.escribir_meta_por_texto

    def espia(self: GestorEstado, cid: str, texto: str) -> Path:
        llamadas.append(cid)
        return original(self, cid, texto)

    def prohibido(*args: object, **kwargs: object) -> object:
        raise AssertionError("W2 no puede usar transicion.guardar_campaña")

    monkeypatch.setattr(GestorEstado, "escribir_meta_por_texto", espia)
    monkeypatch.setattr(GestorTransiciones, "guardar_campaña", prohibido)

    mig.migrar_campaña_legacy(tmp_path, _C)

    assert llamadas == [_C]


def test_w2a_backup_precede_mutation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _legacy(tmp_path)
    backup_visto: list[bool] = []
    original = GestorEstado.escribir_meta_por_texto

    def espia(self: GestorEstado, cid: str, texto: str) -> Path:
        base = tmp_path / "_backups" / cid
        existe = base.is_dir() and any(
            (d / "manifest.json").is_file() for d in base.iterdir() if d.is_dir()
        )
        backup_visto.append(existe)
        return original(self, cid, texto)

    monkeypatch.setattr(GestorEstado, "escribir_meta_por_texto", espia)
    mig.migrar_campaña_legacy(tmp_path, _C)

    assert backup_visto == [True]


def test_w2a_backup_not_verified_blocks(tmp_path: Path) -> None:
    _legacy(tmp_path)
    diagnostico = md.diagnosticar_storage(tmp_path, _C)
    manifest = crear_backup(tmp_path, _C, migracion_id="m1", clase_origen="L3")
    # Tamper de una copia: el flag `verificado` sigue True, la re-verificación debe fallar.
    fichero = next(p for p in (ruta_backup(tmp_path, _C, "m1") / "files").rglob("*") if p.is_file())
    fichero.write_bytes(fichero.read_bytes() + b"\n# tamper\n")

    with pytest.raises(ad.ErrorBackupNoVerificado):
        ad.adoptar_campaña_legacy(
            raiz_storage=tmp_path, campaign_id=_C, diagnostico=diagnostico, manifest=manifest
        )
    assert not (tmp_path / "campañas" / _C / "meta.json").exists()


def test_w2a_backup_identity_mismatch(tmp_path: Path) -> None:
    _legacy(tmp_path)
    diagnostico = md.diagnosticar_storage(tmp_path, _C)
    manifest = crear_backup(tmp_path, _C, migracion_id="m1", clase_origen="L3")
    ajeno = manifest.model_copy(update={"campaign_id": "otra"})

    with pytest.raises(ad.ErrorBackupNoVerificado):
        ad.adoptar_campaña_legacy(
            raiz_storage=tmp_path, campaign_id=_C, diagnostico=diagnostico, manifest=ajeno
        )
    assert not (tmp_path / "campañas" / _C / "meta.json").exists()


def test_w2a_conflicting_meta_fail_closed(tmp_path: Path) -> None:
    d = _legacy(tmp_path)
    (d / "meta.json").write_text(json.dumps({"id": _C, "nombre": "distinto"}), encoding="utf-8")
    antes = (d / "meta.json").read_bytes()

    with pytest.raises(ad.ErrorMetaConflicto):
        mig.migrar_campaña_legacy(tmp_path, _C)
    assert (d / "meta.json").read_bytes() == antes


def test_w2a_idempotent_retry(tmp_path: Path) -> None:
    _legacy(tmp_path)
    primera = mig.migrar_campaña_legacy(tmp_path, _C)
    meta_antes = (tmp_path / "campañas" / _C / "meta.json").read_bytes()
    eventos_antes = _firma(_eventos(tmp_path))
    backups_antes = sorted(p.name for p in (tmp_path / "_backups" / _C).iterdir())

    segunda = mig.migrar_campaña_legacy(tmp_path, _C)

    assert primera.meta_publicado is True and segunda.ya_registrada is True
    assert segunda.meta_publicado is False
    assert (tmp_path / "campañas" / _C / "meta.json").read_bytes() == meta_antes
    assert _firma(_eventos(tmp_path)) == eventos_antes
    assert sorted(p.name for p in (tmp_path / "_backups" / _C).iterdir()) == backups_antes


def test_w2a_creado_en_lower_bound(tmp_path: Path) -> None:
    _legacy(tmp_path)
    mig.migrar_campaña_legacy(tmp_path, _C)
    # El evento (2026-06-20) es anterior a la narrativa (2026-06-23).
    assert _meta(tmp_path).creado_en == "2026-06-20T17:25:08+00:00"


def test_w2a_creado_en_no_derivable_fail_closed(tmp_path: Path) -> None:
    _legacy(tmp_path, con_eventos=False, con_narrativa=False)
    with pytest.raises(ad.ErrorCreadoEnNoDerivable):
        mig.migrar_campaña_legacy(tmp_path, _C)
    assert not (tmp_path / "campañas" / _C / "meta.json").exists()


def test_w2a_rejects_non_l3(tmp_path: Path) -> None:
    _legacy(tmp_path)
    (tmp_path / "campañas" / _C / "estado_partida.json").write_text(
        json.dumps({"id": "m", "campaña_id": _C, "version_schema": 1}), encoding="utf-8"
    )
    with pytest.raises(mig.ErrorNoAdoptable):
        mig.migrar_campaña_legacy(tmp_path, _C)
    assert not (tmp_path / "campañas" / _C / "meta.json").exists()


def test_w2a_no_partial_m_created(tmp_path: Path) -> None:
    _legacy(tmp_path)
    mig.migrar_campaña_legacy(tmp_path, _C)
    assert not (tmp_path / "campañas" / _C / "estado_partida.json").exists()


def test_w2a_zero_event_absent_stays_absent(tmp_path: Path) -> None:
    _legacy(tmp_path, con_eventos=False)
    assert not _eventos(tmp_path).exists()
    mig.migrar_campaña_legacy(tmp_path, _C)
    assert not _eventos(tmp_path).exists()


def test_w2a_zero_event_bytes_size_sha256(tmp_path: Path) -> None:
    _legacy(tmp_path)
    ruta = _eventos(tmp_path)
    antes = (ruta.read_bytes(), ruta.stat().st_size, _sha(ruta))
    mig.migrar_campaña_legacy(tmp_path, _C)
    despues = (ruta.read_bytes(), ruta.stat().st_size, _sha(ruta))
    assert antes == despues


def test_w2a_derivar_creado_en_ignora_no_atribuible(tmp_path: Path) -> None:
    d = tmp_path / "campañas" / _C
    (d / "narrativa").mkdir(parents=True)
    (d / "eventos.jsonl").write_text(
        json.dumps({"timestamp": "2020-01-01T00:00:00+00:00", "datos": {"campaña_id": "otra"}})
        + "\n",
        encoding="utf-8",
    )
    (d / "narrativa" / "entradas.jsonl").write_text(
        json.dumps({"timestamp": "2019-01-01T00:00:00+00:00", "campaña_id": "otra"}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ad.ErrorCreadoEnNoDerivable):
        ad.derivar_creado_en(d, _C)
    # Y un único registro atribuible sí deriva (cota inferior).
    (d / "narrativa" / "entradas.jsonl").write_text(
        json.dumps({"timestamp": "2026-05-05T05:05:05+00:00", "campaña_id": _C}) + "\n",
        encoding="utf-8",
    )
    assert ad.derivar_creado_en(d, _C) == "2026-05-05T05:05:05+00:00"


def test_w2a_backup_failure_no_mutation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _legacy(tmp_path)

    def falla(*args: object, **kwargs: object) -> object:
        raise ErrorBackupENOSPC("sin espacio (simulado)")

    monkeypatch.setattr(mig, "crear_backup", falla)
    with pytest.raises(ErrorBackupENOSPC):
        mig.migrar_campaña_legacy(tmp_path, _C)
    assert not (tmp_path / "campañas" / _C / "meta.json").exists()
    assert not ruta_seleccion(tmp_path).exists()


def test_w2a_toctou_revalidation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _legacy(tmp_path)
    real = mig.diagnosticar_storage
    llamadas = {"n": 0}

    def cambia(raiz: Path, cid: str, **kwargs: object) -> md.DiagnosticoStorage:
        llamadas["n"] += 1
        diagnostico = real(raiz, cid)
        if llamadas["n"] >= 2:
            return md.DiagnosticoStorage(
                campana_id=cid,
                clase=md.ClaseStorage.L8_HISTORIA_CORRUPTA,
                tiene_m=False,
                version_m=None,
                tiene_registro=False,
                registro_corrupto=False,
                tiene_selector=False,
                selector_estado=md.EstadoSelector.AUSENTE,
                tiene_u=False,
                historia=True,
                migrable=False,
                mixed_schema=False,
                interrupted=False,
                unknown=False,
                corrupto=True,
                sesion_sin_cabecera=False,
                motivos=("mutado",),
            )
        return diagnostico

    monkeypatch.setattr(mig, "diagnosticar_storage", cambia)
    with pytest.raises(mig.ErrorNoAdoptable):
        mig.migrar_campaña_legacy(tmp_path, _C)
    assert not (tmp_path / "campañas" / _C / "meta.json").exists()


# -- W2.b: entry point ------------------------------------------------------ #


def test_w2b_cli_reaches_unregistered_legacy(tmp_path: Path) -> None:
    _legacy(tmp_path)
    gestor = GestorEstado(tmp_path)
    with pytest.raises(ErrorResolucionCampaña):
        validar_registrada(gestor, _C)  # antes: no registrada

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", _C])

    assert codigo == 0
    assert (tmp_path / "campañas" / _C / "meta.json").is_file()
    assert validar_registrada(gestor, _C) == _C


def test_w2b_cli_dry_run_no_mutation(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _legacy(tmp_path)
    antes = _firma(tmp_path / "campañas" / _C)

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", _C, "--dry-run"])

    assert codigo == 0
    assert "dry-run" in capsys.readouterr().out
    assert _firma(tmp_path / "campañas" / _C) == antes
    assert not (tmp_path / "_backups" / _C).exists()


def test_w2b_cli_list_without_target(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _legacy(tmp_path)
    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path)])
    assert codigo == 0
    assert _C in capsys.readouterr().out
    assert not (tmp_path / "campañas" / _C / "meta.json").exists()


def test_w2b_cli_explicit_target_only(tmp_path: Path) -> None:
    _legacy(tmp_path, "A")
    _legacy(tmp_path, "B")
    firma_b = _firma(tmp_path / "campañas" / "B")

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", "A"])

    assert codigo == 0
    assert (tmp_path / "campañas" / "A" / "meta.json").is_file()
    assert _firma(tmp_path / "campañas" / "B") == firma_b


def test_w2b_cli_todas(tmp_path: Path) -> None:
    _legacy(tmp_path, "A")
    _legacy(tmp_path, "B")
    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--todas"])
    assert codigo == 0
    assert (tmp_path / "campañas" / "A" / "meta.json").is_file()
    assert (tmp_path / "campañas" / "B" / "meta.json").is_file()
    # `--todas` no autoselecciona: selector sigue ausente.
    assert not ruta_seleccion(tmp_path).exists()


def test_w2b_cli_path_traversal(tmp_path: Path) -> None:
    _legacy(tmp_path)
    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", "../evil"])
    assert codigo == 2
    assert not (tmp_path / "campañas" / _C / "meta.json").exists()


def test_w2b_cli_campaign_inexistente(tmp_path: Path) -> None:
    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", "nope"])
    assert codigo == 2


def test_w2b_pending_u_blocks(tmp_path: Path) -> None:
    d = _legacy(tmp_path)
    u = d / "turno_pendiente.json"
    u.write_text('{"cualquiera": true}', encoding="utf-8")
    antes = u.read_bytes()

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", _C])

    assert codigo == 2
    assert not (d / "meta.json").exists()
    assert u.read_bytes() == antes


def test_w2b_no_config_mutation(tmp_path: Path) -> None:
    _legacy(tmp_path)
    config = tmp_path / "config" / "proyecto.json"
    config.parent.mkdir()
    config.write_text('{"campaña_activa": "campana_demo"}', encoding="utf-8")
    antes = config.read_bytes()
    cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", _C])
    assert config.read_bytes() == antes


def test_w2b_enumerar_legacy_solo_l3(tmp_path: Path) -> None:
    _legacy(tmp_path, "A")
    (tmp_path / "campañas" / "B").mkdir(parents=True)  # vacía ⇒ UNKNOWN
    halladas = {d.campana_id for d in mig.enumerar_legacy(tmp_path)}
    assert halladas == {"A"}


# -- W2.c: selector --------------------------------------------------------- #


def test_w2c_selector_absent_publishes(tmp_path: Path) -> None:
    _legacy(tmp_path)
    resultado = mig.migrar_campaña_legacy(tmp_path, _C)
    assert resultado.selector_publicado is True
    seleccion = cargar_seleccion_de_campaña(tmp_path)
    assert seleccion is not None and seleccion.campaña_id == _C


def test_w2c_selector_current_not_overwritten(tmp_path: Path) -> None:
    _legacy(tmp_path, "A")
    _legacy(tmp_path, "B")
    mig.migrar_campaña_legacy(tmp_path, "A")
    antes = ruta_seleccion(tmp_path).read_bytes()

    resultado = mig.migrar_campaña_legacy(tmp_path, "B")

    assert resultado.selector_publicado is False
    assert ruta_seleccion(tmp_path).read_bytes() == antes
    seleccion = cargar_seleccion_de_campaña(tmp_path)
    assert seleccion is not None and seleccion.campaña_id == "A"


def test_w2c_selector_seleccionar_overwrites_with_backup(tmp_path: Path) -> None:
    _legacy(tmp_path, "A")
    _legacy(tmp_path, "B")
    mig.migrar_campaña_legacy(tmp_path, "A")

    resultado = mig.migrar_campaña_legacy(tmp_path, "B", seleccionar=True)

    assert resultado.selector_publicado is True
    seleccion = cargar_seleccion_de_campaña(tmp_path)
    assert seleccion is not None and seleccion.campaña_id == "B"
    backups = tmp_path / "_backups" / "_selector"
    assert backups.is_dir() and any(
        (d / "seleccion_campana.json").is_file() for d in backups.iterdir()
    )


def test_w2c_selector_corrupto_seleccionar_fail_closed(tmp_path: Path) -> None:
    d = _legacy(tmp_path)
    ruta_seleccion(tmp_path).write_text("{no json", encoding="utf-8")
    antes = ruta_seleccion(tmp_path).read_bytes()

    with pytest.raises(mig.ErrorSelectorContradictorio):
        mig.migrar_campaña_legacy(tmp_path, _C, seleccionar=True)

    assert ruta_seleccion(tmp_path).read_bytes() == antes
    assert not (d / "meta.json").exists()


def test_w2c_selector_corrupto_sin_seleccionar_no_bloquea(tmp_path: Path) -> None:
    d = _legacy(tmp_path)
    ruta_seleccion(tmp_path).write_text("{no json", encoding="utf-8")
    resultado = mig.migrar_campaña_legacy(tmp_path, _C)
    assert resultado.meta_publicado is True and resultado.selector_publicado is False
    assert (d / "meta.json").is_file()
    assert ruta_seleccion(tmp_path).read_text(encoding="utf-8") == "{no json"


def test_w2c_selector_dangling_not_rescued(tmp_path: Path) -> None:
    _legacy(tmp_path, "A")
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id="noexiste"))
    antes = ruta_seleccion(tmp_path).read_bytes()

    resultado = mig.migrar_campaña_legacy(tmp_path, "A")

    assert resultado.meta_publicado is True
    assert resultado.selector_publicado is False
    assert ruta_seleccion(tmp_path).read_bytes() == antes


def test_w2c_clasificar_selector_s0_s1_s2_s3(tmp_path: Path) -> None:
    _legacy(tmp_path, "A")
    assert mig.clasificar_selector(tmp_path) == ("S0", None)
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id="A"))
    assert mig.clasificar_selector(tmp_path) == ("S3", "A")  # A no registrada
    mig.migrar_campaña_legacy(tmp_path, "A", permitir_selector_s0=False)
    assert mig.clasificar_selector(tmp_path) == ("S1", "A")
    ruta_seleccion(tmp_path).write_text("{no json", encoding="utf-8")
    assert mig.clasificar_selector(tmp_path) == ("S2", None)


def test_w2c_meta_before_selector(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """La adopción de `meta.json` está confirmada físicamente antes de publicar el selector."""
    _legacy(tmp_path)
    orden: list[str] = []
    original_guardar = mig.guardar_seleccion_de_campaña

    def espia_accessor(*args: object, **kwargs: object) -> Path:
        orden.append("selector")
        assert (tmp_path / "campañas" / _C / "meta.json").is_file()
        return original_guardar(*args, **kwargs)

    monkeypatch.setattr(mig, "guardar_seleccion_de_campaña", espia_accessor)
    mig.migrar_campaña_legacy(tmp_path, _C)
    assert orden == ["selector"]


def test_w2c_selector_isolation_migrate_a_keeps_b(tmp_path: Path) -> None:
    _legacy(tmp_path, "A")
    _legacy(tmp_path, "B")
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id="B"))
    # B se registra primero para que el selector B quede válido.
    mig.migrar_campaña_legacy(tmp_path, "B", permitir_selector_s0=False)
    antes = ruta_seleccion(tmp_path).read_bytes()

    mig.migrar_campaña_legacy(tmp_path, "A")

    assert ruta_seleccion(tmp_path).read_bytes() == antes


# -- casos adicionales exigidos --------------------------------------------- #

_REALES = ("campana_bench_a", "campana_demo", "campana_qa_turno", "campana_tyr")


def test_w2b_all_four_real_ids_reachable(tmp_path: Path) -> None:
    """Los 4 ids reales son alcanzables por identidad explícita (fixtures aisladas)."""
    for cid in _REALES:
        _legacy(tmp_path, cid)
    for cid in _REALES:
        codigo = cli.main(
            ["migrar-storage", "--storage", str(tmp_path), "--campaña", cid, "--dry-run"]
        )
        assert codigo == 0, cid
    # Y una migración real de un id real no exige meta previo.
    assert cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", "campana_tyr"]) == 0
    assert (tmp_path / "campañas" / "campana_tyr" / "meta.json").is_file()


def test_w2c_campana_activa_no_autoridad(tmp_path: Path) -> None:
    """`campaña_activa` legacy no redirige el target ni el selector (D3/S5)."""
    _legacy(tmp_path, "A")
    _legacy(tmp_path, "B")
    config = tmp_path / "config" / "proyecto.json"
    config.parent.mkdir()
    config.write_text('{"campaña_activa": "B"}', encoding="utf-8")

    assert cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", "A"]) == 0

    assert (tmp_path / "campañas" / "A" / "meta.json").is_file()
    assert not (tmp_path / "campañas" / "B" / "meta.json").exists()
    seleccion = cargar_seleccion_de_campaña(tmp_path)
    assert seleccion is not None and seleccion.campaña_id == "A"


def test_w2a_meta_write_failure_no_selector(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _legacy(tmp_path)

    def falla(self: GestorEstado, cid: str, texto: str) -> Path:
        raise OSError("fallo de escritura simulado")

    monkeypatch.setattr(GestorEstado, "escribir_meta_por_texto", falla)
    with pytest.raises(OSError):
        mig.migrar_campaña_legacy(tmp_path, _C)
    assert not (tmp_path / "campañas" / _C / "meta.json").exists()
    assert not ruta_seleccion(tmp_path).exists()
    assert _eventos(tmp_path).exists()


def test_w2c_selector_write_failure_meta_persists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Si el selector falla tras adoptar, `meta` queda confirmado y el retry es idempotente."""
    d = _legacy(tmp_path)

    def falla(*args: object, **kwargs: object) -> Path:
        raise OSError("selector write falló")

    monkeypatch.setattr(mig, "guardar_seleccion_de_campaña", falla)
    with pytest.raises(OSError):
        mig.migrar_campaña_legacy(tmp_path, _C)
    assert (d / "meta.json").is_file()
    assert not ruta_seleccion(tmp_path).exists()

    monkeypatch.undo()
    segunda = mig.migrar_campaña_legacy(tmp_path, _C)
    assert segunda.ya_registrada is True
