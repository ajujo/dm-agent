"""Tests de R1-06 W5: migración interrumpida + reanudación idempotente + mixed-schema.

Cubren: schema/version del journal, writer único y durabilidad, matriz fase × artefacto
(adjudicación física), physical > journal (stale/ahead), pending U (D6), backup bound,
reanudación idempotente, restore-required, L3 pristine (no interrumpido), aislamiento
cross-campaña, symlink safety, startup blocking read-only y hard-kill real con el harness
de R1-05 (cero ``subprocess`` en ``tests/**``, I-3 intacta).

Todo sobre ``tmp_path``; nunca sobre ``./storage`` real.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.migracion import (
    VERSION_JOURNAL_MIGRACION,
    EstadoArtefacto,
    FaseMigracion,
    JournalMigracion,
)
from dm_agent.estado import migracion as mig
from dm_agent.estado.backup import ruta_backup
from dm_agent.estado.seleccion import ruta_seleccion
from dm_agent.nucleo import arranque
from dm_agent.nucleo.arranque import EstadoReconciliacion
from tests import _r1_06_harness as h

_C = "campana_w5"
_OTRA = "campana_w5_otra"


# -- helpers ---------------------------------------------------------------- #


def _sha(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _firma(raiz: Path) -> list[tuple[str, int, str]]:
    return [
        (p.relative_to(raiz).as_posix(), p.stat().st_size, _sha(p))
        for p in sorted(raiz.rglob("*"))
        if p.is_file()
    ]


def _legacy(raiz: Path, cid: str = _C) -> Path:
    return h.crear_campana_legacy(raiz, cid)


def _meta(raiz: Path, cid: str = _C) -> Path:
    return raiz / "campañas" / cid / "meta.json"


def _eventos(raiz: Path, cid: str = _C) -> Path:
    return raiz / "campañas" / cid / "eventos.jsonl"


def _completar(raiz: Path, cid: str = _C) -> mig.ResultadoMigracion:
    """Migración fresca completa (meta + backup + journal DONE)."""
    return mig.migrar_campaña_legacy(raiz, cid)


def _poner_journal(
    raiz: Path, cid: str, fase: FaseMigracion, **cambios: object
) -> JournalMigracion:
    """Sobreescribe el journal existente con otra fase (synthetic crash state)."""
    actual = mig.leer_journal(raiz, cid)
    assert actual is not None
    base = actual.model_dump()
    base["fase"] = fase
    base.update(cambios)
    nuevo = JournalMigracion.model_validate(base)
    mig.escribir_journal(raiz, cid, nuevo)
    return nuevo


def _journal_nuevo(
    raiz: Path, cid: str, fase: FaseMigracion, **cambios: object
) -> JournalMigracion:
    """Crea un journal sintético (migración que nunca llegó a completar)."""
    base: dict[str, object] = {
        "version_journal": VERSION_JOURNAL_MIGRACION,
        "migracion_id": "m1",
        "campaign_id": cid,
        "clase_origen": "L3",
        "fase": fase,
        "backup_dir": "",
        "backup_manifest_sha256": None,
        "backup_verificado": False,
        "artefactos": {},
        "publicado": False,
        "creado_en": "2026-01-01T00:00:00+00:00",
        "motivo_fallo": None,
    }
    base.update(cambios)
    journal = JournalMigracion.model_validate(base)
    mig.escribir_journal(raiz, cid, journal)
    return journal


def _escribir_crudo(raiz: Path, cid: str, datos: object) -> Path:
    ruta = mig.ruta_journal(raiz, cid)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    return ruta


def _backup_rel(raiz: Path, cid: str = _C) -> str:
    journal = mig.leer_journal(raiz, cid)
    assert journal is not None and journal.backup_dir
    return journal.backup_dir


def _tamper_backup(raiz: Path, cid: str = _C) -> None:
    base = raiz / _backup_rel(raiz, cid) / "files"
    fichero = next(p for p in base.rglob("*") if p.is_file())
    fichero.write_bytes(fichero.read_bytes() + b"\n# tamper\n")


# -- 1. journal schema / version -------------------------------------------- #


def test_schema_version_gate() -> None:
    with pytest.raises(ValidationError):
        JournalMigracion.model_validate(
            {
                "version_journal": 2,
                "migracion_id": "m",
                "campaign_id": "c",
                "clase_origen": "L3",
                "fase": "DETECTADO",
                "creado_en": "2026-01-01T00:00:00+00:00",
            }
        )


def test_schema_fases_exactas() -> None:
    assert {f.value for f in FaseMigracion} == {
        "AUSENTE",
        "DETECTADO",
        "BACKUP_PENDIENTE",
        "BACKUP_VERIFICADO",
        "ADOPTANDO",
        "ADOPTADO",
        "RECONCILIANDO",
        "APLICADO",
        "PUBLICADO",
        "DONE",
        "FALLIDO_UNDECIDABLE",
    }


def test_schema_artefactos_exactos() -> None:
    assert {a.value for a in EstadoArtefacto} == {
        "INTENDED",
        "PHYSICALLY_ABSENT",
        "PHYSICALLY_PRESENT_VALID",
        "PHYSICALLY_PRESENT_INVALID",
        "AMBIGUOUS",
    }


def test_f1_fases_normativas_adjudicadas() -> None:
    """F1: la matriz de adjudicación es **closed-world** sobre el phase set §5.2.

    Si una fase normativa se elimina de la matriz, este test (o el `assert` de import)
    se pone rojo: ninguna fase puede caer silenciosamente en un catch-all.
    """
    assert mig.fases_adjudicadas() == frozenset(FaseMigracion)


def test_schema_extra_forbidden() -> None:
    with pytest.raises(ValidationError):
        JournalMigracion.model_validate(
            {
                "version_journal": 1,
                "migracion_id": "m",
                "campaign_id": "c",
                "clase_origen": "L3",
                "fase": "DETECTADO",
                "creado_en": "2026-01-01T00:00:00+00:00",
                "campo_extra": True,
            }
        )


def test_schema_campaign_simple() -> None:
    with pytest.raises(ValidationError):
        JournalMigracion.model_validate(
            {
                "version_journal": 1,
                "migracion_id": "m",
                "campaign_id": "../evil",
                "clase_origen": "L3",
                "fase": "DETECTADO",
                "creado_en": "2026-01-01T00:00:00+00:00",
            }
        )


# -- 2. writer único / durabilidad / lectura read-only ---------------------- #


def test_escribir_leer_roundtrip(tmp_path: Path) -> None:
    j = _journal_nuevo(tmp_path, _C, FaseMigracion.DETECTADO)
    leido = mig.leer_journal(tmp_path, _C)
    assert leido is not None and leido.fase is FaseMigracion.DETECTADO
    assert leido.migracion_id == j.migracion_id
    assert mig.ruta_journal(tmp_path, _C).name == "journal.json"
    assert mig.ruta_journal(tmp_path, _C).parent.name == "migracion"


def test_escribir_journal_ajeno_falla(tmp_path: Path) -> None:
    _legacy(tmp_path)
    j = JournalMigracion(
        migracion_id="m",
        campaign_id="otra",
        clase_origen="L3",
        fase=FaseMigracion.DETECTADO,
        creado_en="2026-01-01T00:00:00+00:00",
    )
    with pytest.raises(mig.ErrorJournalAjeno):
        mig.escribir_journal(tmp_path, _C, j)


def test_leer_journal_corrupto(tmp_path: Path) -> None:
    _escribir_crudo(tmp_path, _C, {"version_journal": 1, "no": "es un journal"})
    with pytest.raises(mig.ErrorJournalCorrupto):
        mig.leer_journal(tmp_path, _C)


def test_leer_journal_version_desconocida(tmp_path: Path) -> None:
    _escribir_crudo(
        tmp_path,
        _C,
        {
            "version_journal": 99,
            "migracion_id": "m",
            "campaign_id": _C,
            "clase_origen": "L3",
            "fase": "DETECTADO",
            "creado_en": "2026-01-01T00:00:00+00:00",
        },
    )
    with pytest.raises(mig.ErrorJournalVersionDesconocida):
        mig.leer_journal(tmp_path, _C)


def test_leer_journal_symlink_fail_closed(tmp_path: Path) -> None:
    _legacy(tmp_path)
    destino = tmp_path / "journal_real.json"
    destino.write_text("{}", encoding="utf-8")
    ruta = mig.ruta_journal(tmp_path, _C)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.symlink_to(destino)
    with pytest.raises(mig.ErrorJournalCorrupto):
        mig.leer_journal(tmp_path, _C)


def test_journal_durabilidad_fault_dir_fsync(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Un fallo de `fsync_dir` no se degrada: se propaga y el journal queda adjudicable."""
    import dm_agent.estado.io as io

    _legacy(tmp_path)
    j = JournalMigracion(
        migracion_id="m",
        campaign_id=_C,
        clase_origen="L3",
        fase=FaseMigracion.DETECTADO,
        creado_en="2026-01-01T00:00:00+00:00",
    )

    def falla(_d: Path) -> None:
        raise OSError("fsync_dir simulado")

    monkeypatch.setattr(io, "fsync_dir", falla)
    with pytest.raises(OSError):
        mig.escribir_journal(tmp_path, _C, j)
    monkeypatch.undo()
    leido = mig.leer_journal(tmp_path, _C)
    assert leido is not None and leido.fase is FaseMigracion.DETECTADO


# -- 3. migración fresca: fases y efectos ----------------------------------- #


def test_migracion_fresca_escribe_journal_done(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.DONE
    assert journal.publicado is True
    assert journal.backup_verificado is True
    assert journal.artefactos["meta"] is EstadoArtefacto.PHYSICALLY_PRESENT_VALID
    assert _meta(tmp_path).is_file()


def test_migracion_fresca_eventos_byte_identico(tmp_path: Path) -> None:
    _legacy(tmp_path)
    ruta = _eventos(tmp_path)
    antes = (ruta.read_bytes(), ruta.stat().st_size, _sha(ruta))
    _completar(tmp_path)
    assert (ruta.read_bytes(), ruta.stat().st_size, _sha(ruta)) == antes
    # 0 eventos gameplay de migración.
    assert "migracion" not in ruta.read_text(encoding="utf-8")


def test_done_rerun_noop(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    antes = _firma(tmp_path)
    resultado = mig.reanudar_migracion(tmp_path, _C)
    assert resultado.ya_registrada is True
    assert _firma(tmp_path) == antes  # 0 writes salvo nada (DONE no-op)


# -- 4. matriz fase × artefacto (adjudicación física) ----------------------- #


def test_matriz_detectado_sin_backup_resumable(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _journal_nuevo(tmp_path, _C, FaseMigracion.DETECTADO)
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.RESUMABLE


def test_matriz_backup_pendiente_con_backup_valido_roll_forward(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.BACKUP_PENDIENTE)
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.ROLL_FORWARD


def test_matriz_backup_verificado_sin_meta_resumable(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.BACKUP_VERIFICADO)
    (_meta(tmp_path)).unlink()
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.RESUMABLE


def test_matriz_adoptando_sin_meta_resumable(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.ADOPTANDO)
    (_meta(tmp_path)).unlink()
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.RESUMABLE


def test_matriz_adoptado_sin_meta_undecidable(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _journal_nuevo(tmp_path, _C, FaseMigracion.ADOPTADO)
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.UNDECIDABLE


def test_matriz_publicado_con_meta_roll_forward(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.PUBLICADO, publicado=True)
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.ROLL_FORWARD


def test_matriz_done_con_meta_already_complete(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.ALREADY_COMPLETE


def test_matriz_done_sin_meta_undecidable(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    (_meta(tmp_path)).unlink()
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.UNDECIDABLE


def test_matriz_fallido_undecidable_terminal(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _journal_nuevo(
        tmp_path,
        _C,
        FaseMigracion.FALLIDO_UNDECIDABLE,
        motivo_fallo="ambigüedad física",
    )
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.UNDECIDABLE


@pytest.mark.parametrize(
    ("fase", "con_backup", "con_meta", "esperado"),
    [
        (FaseMigracion.DETECTADO, False, False, mig.OutcomeMigracion.RESUMABLE),
        (FaseMigracion.BACKUP_PENDIENTE, True, False, mig.OutcomeMigracion.ROLL_FORWARD),
        (FaseMigracion.BACKUP_VERIFICADO, False, True, mig.OutcomeMigracion.ROLL_FORWARD),
        (FaseMigracion.BACKUP_VERIFICADO, False, False, mig.OutcomeMigracion.RESUMABLE),
        (FaseMigracion.ADOPTADO, False, True, mig.OutcomeMigracion.ROLL_FORWARD),
        (FaseMigracion.ADOPTANDO, True, False, mig.OutcomeMigracion.RESUMABLE),
        (FaseMigracion.ADOPTANDO, True, True, mig.OutcomeMigracion.ROLL_FORWARD),
        (FaseMigracion.RECONCILIANDO, False, True, mig.OutcomeMigracion.ROLL_FORWARD),
        (FaseMigracion.RECONCILIANDO, False, False, mig.OutcomeMigracion.UNDECIDABLE),
        (FaseMigracion.APLICADO, False, True, mig.OutcomeMigracion.ROLL_FORWARD),
        (FaseMigracion.APLICADO, False, False, mig.OutcomeMigracion.UNDECIDABLE),
        (FaseMigracion.PUBLICADO, False, True, mig.OutcomeMigracion.ROLL_FORWARD),
        (FaseMigracion.DONE, False, True, mig.OutcomeMigracion.ALREADY_COMPLETE),
    ],
)
def test_matriz_tabla_fase_artefacto(
    tmp_path: Path,
    fase: FaseMigracion,
    con_backup: bool,
    con_meta: bool,
    esperado: mig.OutcomeMigracion,
) -> None:
    """Tabla data-driven: la combinación física decide (no la fase por sí sola)."""
    _legacy(tmp_path)
    backup_dir = ""
    migracion_id = "m1"
    if con_backup:
        from dm_agent.estado.backup import crear_backup

        crear_backup(tmp_path, _C, migracion_id=migracion_id, clase_origen="L3")
        backup_dir = ruta_backup(tmp_path, _C, migracion_id).relative_to(tmp_path).as_posix()
    if con_meta:
        # meta válido sin pasar por el journal: adopción completa + rewound journal.
        mig.migrar_campaña_legacy(tmp_path, _C)
        if not con_backup:
            journal = mig.leer_journal(tmp_path, _C)
            assert journal is not None
            backup_dir = journal.backup_dir
            migracion_id = journal.migracion_id
    _journal_nuevo(
        tmp_path,
        _C,
        fase,
        migracion_id=migracion_id,
        backup_dir=backup_dir,
        backup_verificado=con_backup,
    )
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is esperado


# -- 5. physical > journal (stale / ahead / tamper) ------------------------- #


def test_physical_outranks_stale_journal_backup_tampered(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.BACKUP_VERIFICADO, backup_verificado=True)
    _tamper_backup(tmp_path)
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.RESTORE_REQUIRED


def test_physical_ahead_roll_forward_no_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Meta ya físicamente adoptado con journal atrás: se reconoce, no se reescribe."""
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.BACKUP_VERIFICADO, backup_verificado=True)
    meta_antes = _meta(tmp_path).read_bytes()
    llamadas: list[dict] = []
    real = mig.adoptar_campaña_legacy

    def espia(**kwargs: object) -> object:
        llamadas.append(dict(kwargs))
        return real(**kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(mig, "adoptar_campaña_legacy", espia)
    resultado = mig.reanudar_migracion(tmp_path, _C)
    assert resultado.ya_registrada is False
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.DONE
    assert _meta(tmp_path).read_bytes() == meta_antes  # no blind replay
    assert llamadas == []  # la postcondition física ya estaba satisfecha


def test_journal_ahead_of_physical_undecidable(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _journal_nuevo(tmp_path, _C, FaseMigracion.ADOPTADO)
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.UNDECIDABLE
    antes = _firma(tmp_path)
    with pytest.raises(mig.ErrorMigracionNoResumible):
        mig.reanudar_migracion(tmp_path, _C)
    assert _firma(tmp_path) == antes  # 0 mutación


def test_backup_wrong_campaign_fail_closed(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.BACKUP_VERIFICADO, backup_verificado=True)
    ruta = tmp_path / _backup_rel(tmp_path, _C) / "manifest.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["campaign_id"] = _OTRA
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.RESTORE_REQUIRED
    antes = _firma(tmp_path)
    meta_antes = _meta(tmp_path).read_bytes()
    with pytest.raises(mig.ErrorMigracionNoResumible):
        mig.reanudar_migracion(tmp_path, _C)
    assert _firma(tmp_path) == antes
    assert _meta(tmp_path).read_bytes() == meta_antes


def test_wrong_campaign_journal_no_se_aplica(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _escribir_crudo(
        tmp_path,
        _C,
        {
            "version_journal": 1,
            "migracion_id": "m",
            "campaign_id": _OTRA,
            "clase_origen": "L3",
            "fase": "DETECTADO",
            "backup_dir": "",
            "backup_manifest_sha256": None,
            "backup_verificado": False,
            "artefactos": {},
            "publicado": False,
            "creado_en": "2026-01-01T00:00:00+00:00",
        },
    )
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.UNDECIDABLE
    with pytest.raises(mig.ErrorMigracionNoResumible):
        mig.reanudar_migracion(tmp_path, _C)


def test_f2_residuo_sin_manifest_es_resumable_no_restore(tmp_path: Path) -> None:
    """F2/CW2: residuo de backup sin `manifest.json` publicado ⇒ descartable/reintentable.

    No es un snapshot publicado inválido: la acción es reintentar (W0 descarta el residuo),
    no `RESTORE_REQUIRED`.
    """
    _legacy(tmp_path)
    _journal_nuevo(tmp_path, _C, FaseMigracion.BACKUP_PENDIENTE, migracion_id="m1")
    residuo = ruta_backup(tmp_path, _C, "m1") / "files"
    residuo.mkdir(parents=True)
    (residuo / "ficha.json").write_text("{}", encoding="utf-8")
    assert not (ruta_backup(tmp_path, _C, "m1") / "manifest.json").exists()

    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.RESUMABLE

    resultado = mig.migrar_campaña_legacy(tmp_path, _C)
    assert resultado.ya_registrada is False
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.DONE
    assert (ruta_backup(tmp_path, _C, journal.migracion_id) / "manifest.json").is_file()
    assert _meta(tmp_path).is_file()


def test_f2_backup_publicado_fichero_perdido_sigue_invalid(tmp_path: Path) -> None:
    """F2: con `manifest.json` publicado, contenido perdido ⇒ sigue fail-closed (no CW2)."""
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.BACKUP_PENDIENTE, backup_verificado=True)
    bdir = tmp_path / _backup_rel(tmp_path, _C)
    fichero = next(p for p in (bdir / "files").rglob("*") if p.is_file())
    fichero.unlink()
    assert (bdir / "manifest.json").is_file()  # manifest publicado

    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.RESTORE_REQUIRED


# -- 6. pending U (D6) ------------------------------------------------------ #


def test_pending_u_precede_a_resume(tmp_path: Path) -> None:
    _legacy(tmp_path)
    d = tmp_path / "campañas" / _C
    u = d / "turno_pendiente.json"
    u.write_text('{"tipo":"CONTROL_CIERRE"}', encoding="utf-8")
    antes_u = u.read_bytes()
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.RECOVERY_REQUIRED
    with pytest.raises(mig.ErrorPendienteU):
        mig.reanudar_migracion(tmp_path, _C)
    assert u.read_bytes() == antes_u
    assert not _meta(tmp_path).exists()


def test_u_aparece_tras_journal_avanzado(tmp_path: Path) -> None:
    """Una U que aparece DESPUÉS no se ignora aunque el journal esté avanzado (no stale trust)."""
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.ADOPTANDO)
    u = tmp_path / "campañas" / _C / "turno_pendiente.json"
    u.write_text("{}", encoding="utf-8")
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.RECOVERY_REQUIRED


def test_skip_u_no_migra(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _legacy(tmp_path)
    d = tmp_path / "campañas" / _C
    (d / "turno_pendiente.json").write_text("{}", encoding="utf-8")
    with pytest.raises(mig.ErrorPendienteU):
        _completar(tmp_path)
    assert not _meta(tmp_path).exists()


# -- 7. L3 pristine: no interrumpido ---------------------------------------- #


def test_l3_pristine_no_es_migracion_interrumpida(tmp_path: Path) -> None:
    _legacy(tmp_path)
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.MIGRATION_REQUIRED
    assert mig.leer_journal(tmp_path, _C) is None  # no se crea journal
    with pytest.raises(mig.ErrorMigracionNoResumible):
        mig.reanudar_migracion(tmp_path, _C)
    assert mig.leer_journal(tmp_path, _C) is None
    assert not _meta(tmp_path).exists()


def test_mixed_sin_journal_no_resumible(tmp_path: Path) -> None:
    """Backup aislado sin journal **no** demuestra migración interrumpida (§5.6)."""
    _legacy(tmp_path)
    _completar(tmp_path)
    mig.ruta_journal(tmp_path, _C).unlink()
    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.UNDECIDABLE
    with pytest.raises(mig.ErrorMigracionNoResumible):
        mig.reanudar_migracion(tmp_path, _C)


def test_f3_ausente_current_meta_sin_backup_fail_closed(tmp_path: Path) -> None:
    """F3-A: sin journal + `meta.json` current + sin backup ⇒ fail-closed, no resumible."""
    _legacy(tmp_path)
    _completar(tmp_path)
    mig.ruta_journal(tmp_path, _C).unlink()
    for entrada in (tmp_path / "_backups" / _C).iterdir():
        if entrada.is_dir():
            shutil.rmtree(entrada)

    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.UNDECIDABLE
    antes = _firma(tmp_path)
    with pytest.raises(mig.ErrorMigracionNoResumible):
        mig.reanudar_migracion(tmp_path, _C)
    assert _firma(tmp_path) == antes


def test_f3_detectado_current_meta_sin_backup_fail_closed(tmp_path: Path) -> None:
    """F3-B: journal DETECTADO + `meta.json` current + sin backup ⇒ mixed fail-closed.

    No se debe crear un backup post-adopción ni reescribir `meta.json`; el estado no es
    resumible.
    """
    _legacy(tmp_path)
    _completar(tmp_path)
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None
    _poner_journal(tmp_path, _C, FaseMigracion.DETECTADO, backup_dir="", backup_verificado=False)
    shutil.rmtree(tmp_path / journal.backup_dir)
    bdir = ruta_backup(tmp_path, _C, journal.migracion_id)
    assert not bdir.exists()
    meta_antes = _meta(tmp_path).read_bytes()

    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.UNDECIDABLE
    with pytest.raises(mig.ErrorMigracionNoResumible):
        mig.reanudar_migracion(tmp_path, _C)
    assert not bdir.exists()  # 0 backup post-adopción
    assert _meta(tmp_path).read_bytes() == meta_antes  # 0 rewrite


def test_f3_legal_w2_w3_interruption_resumable(tmp_path: Path) -> None:
    """F3-C: backup VERIFIED primero + meta adoptado (W2) + journal atrasado ⇒ roll-forward."""
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.ADOPTANDO, backup_verificado=True)
    assert mig.adjudicar_migracion(tmp_path, _C).outcome is mig.OutcomeMigracion.ROLL_FORWARD
    resultado = mig.reanudar_migracion(tmp_path, _C)
    assert resultado.ya_registrada is False
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.DONE


def test_f3_current_meta_preimage_backup_roll_forward(tmp_path: Path) -> None:
    """F3-D: `meta.json` current + backup VERIFIED bound ⇒ roll-forward (no fail-close todo)."""
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.BACKUP_VERIFICADO, backup_verificado=True)
    assert mig.adjudicar_migracion(tmp_path, _C).outcome is mig.OutcomeMigracion.ROLL_FORWARD


def test_f2_f3_residuo_parcial_no_es_preimage(tmp_path: Path) -> None:
    """F2+F3: `meta.json` current + solo residuo parcial sin manifest ⇒ `UNDECIDABLE`."""
    _legacy(tmp_path)
    _completar(tmp_path)
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None
    _poner_journal(tmp_path, _C, FaseMigracion.DETECTADO, backup_dir="", backup_verificado=False)
    shutil.rmtree(tmp_path / journal.backup_dir)
    residuo = ruta_backup(tmp_path, _C, journal.migracion_id) / "files"
    residuo.mkdir(parents=True)
    (residuo / "x").write_text("{}", encoding="utf-8")

    adj = mig.adjudicar_migracion(tmp_path, _C)
    assert adj.outcome is mig.OutcomeMigracion.UNDECIDABLE


# -- 8. aislamiento cross-campaña ------------------------------------------- #


def test_aislamiento_migrar_a_no_toca_b(tmp_path: Path) -> None:
    _legacy(tmp_path, _C)
    _legacy(tmp_path, _OTRA)
    firma_b = _firma(tmp_path / "campañas" / _OTRA)
    _completar(tmp_path, _C)
    assert _firma(tmp_path / "campañas" / _OTRA) == firma_b
    assert mig.ruta_journal(tmp_path, _OTRA).exists() is False
    assert not _meta(tmp_path, _OTRA).exists()


def test_journal_done_rerun_no_segundo_backup(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    backups = sorted(p.name for p in (tmp_path / "_backups" / _C).iterdir())
    _completar(tmp_path)
    assert sorted(p.name for p in (tmp_path / "_backups" / _C).iterdir()) == backups


# -- 9. startup: adjudicación read-only y blocking -------------------------- #


def test_startup_interrumpido_bloquea_sin_mutar(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.ADOPTANDO)
    antes = _firma(tmp_path)
    admision = arranque.admitir_unidad(tmp_path, _C)
    rec = arranque.reconciliar_arranque(tmp_path, _C, admision)
    assert rec.estado is not EstadoReconciliacion.READY
    assert rec.estado is EstadoReconciliacion.MIGRATION_REQUIRED
    assert _firma(tmp_path) == antes  # startup no muta


def test_startup_journal_done_delegate_w5(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    admision = arranque.admitir_unidad(tmp_path, _C)
    rec = arranque.reconciliar_arranque(tmp_path, _C, admision)
    assert rec.estado is EstadoReconciliacion.DELEGATE_W5
    assert rec.estado is not EstadoReconciliacion.READY


def test_startup_corrupt_journal_undecidable(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.BACKUP_PENDIENTE)
    mig.ruta_journal(tmp_path, _C).write_text("{no-json", encoding="utf-8")
    admision = arranque.admitir_unidad(tmp_path, _C)
    rec = arranque.reconciliar_arranque(tmp_path, _C, admision)
    assert rec.estado is EstadoReconciliacion.UNDECIDABLE


def test_startup_no_crea_journal(tmp_path: Path) -> None:
    _legacy(tmp_path)
    antes = _firma(tmp_path)
    admision = arranque.admitir_unidad(tmp_path, _C)
    arranque.reconciliar_arranque(tmp_path, _C, admision)
    assert _firma(tmp_path) == antes
    assert mig.leer_journal(tmp_path, _C) is None


# -- 10. hard-kill real + resume -------------------------------------------- #


_RAIZ_REPO = Path(__file__).resolve().parents[1]
_ESC_W5 = "scripts.r1_06.escenarios_w5:crash_migracion"


def _hard_kill(tmp_path: Path, crash_point: str) -> None:
    from scripts.r1_05.crash_harness import arrancar_escenario

    esc = arrancar_escenario(
        tmp_path,
        _ESC_W5,
        args={"campaña": _C},
        crash_point=crash_point,
        env_extra={"PYTHONPATH": str(_RAIZ_REPO)},
    )
    with esc:
        assert esc.esperar_ready() is True
        esc.matar()
        esc.recoger()


def test_hardkill_post_backup_resume_completa(tmp_path: Path) -> None:
    _hard_kill(tmp_path, "post_backup_pre_journal_verificado")
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.BACKUP_PENDIENTE
    assert not _meta(tmp_path).exists()
    assert (tmp_path / "_backups" / _C).is_dir()
    eventos_antes = _firma(_eventos(tmp_path))
    resultado = mig.migrar_campaña_legacy(tmp_path, _C)
    assert resultado.ya_registrada is False
    assert _meta(tmp_path).is_file()
    journal2 = mig.leer_journal(tmp_path, _C)
    assert journal2 is not None and journal2.fase is FaseMigracion.DONE
    assert _firma(_eventos(tmp_path)) == eventos_antes


def test_hardkill_post_meta_resume_completa(tmp_path: Path) -> None:
    _hard_kill(tmp_path, "post_meta_pre_journal_adoptado")
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.ADOPTANDO
    assert _meta(tmp_path).is_file()
    resultado = mig.migrar_campaña_legacy(tmp_path, _C)
    assert resultado.ya_registrada is False
    journal2 = mig.leer_journal(tmp_path, _C)
    assert journal2 is not None and journal2.fase is FaseMigracion.DONE


def test_hardkill_cw2_backup_parcial_resume_recrea(tmp_path: Path) -> None:
    """F2/CW2 real: kill con `files/` copiado y sin manifest ⇒ reintento descarta y recrea.

    El residuo no committed **no** se adjudica como `RESTORE_REQUIRED`.
    """
    _hard_kill(tmp_path, "cw2_backup_parcial")
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.BACKUP_PENDIENTE
    bdir = ruta_backup(tmp_path, _C, journal.migracion_id)
    assert bdir.is_dir()
    assert (bdir / "files").is_dir()
    assert not (bdir / "manifest.json").exists()

    assert mig.adjudicar_migracion(tmp_path, _C).outcome is mig.OutcomeMigracion.RESUMABLE
    resultado = mig.migrar_campaña_legacy(tmp_path, _C)
    assert resultado.ya_registrada is False
    journal2 = mig.leer_journal(tmp_path, _C)
    assert journal2 is not None and journal2.fase is FaseMigracion.DONE
    assert (ruta_backup(tmp_path, _C, journal2.migracion_id) / "manifest.json").is_file()
    assert _meta(tmp_path).is_file()


# -- 10.b W7-F1 / E-M5: crash en la publicación `M` legacy→v2 ------------------- #


_ESC_W7 = "scripts.r1_06.escenarios_w7:crash_m_legacy"


def _m_path(raiz: Path, cid: str = _C) -> Path:
    return raiz / "campañas" / cid / "estado_partida.json"


def _hard_kill_m_legacy(tmp_path: Path) -> None:
    from scripts.r1_05.crash_harness import arrancar_escenario

    esc = arrancar_escenario(
        tmp_path,
        _ESC_W7,
        args={"campaña": _C},
        crash_point="m_legacy_pre_publicacion",
        env_extra={"PYTHONPATH": str(_RAIZ_REPO)},
    )
    with esc:
        assert esc.esperar_ready() is True
        esc.matar()
        esc.recoger()


def test_w7f1_hardkill_publicacion_m_legacy_resume(tmp_path: Path) -> None:
    """E-M5: crash antes de publicar el `M` v2 ⇒ resume cierra v2 exactly-once."""
    _hard_kill_m_legacy(tmp_path)
    m1 = json.loads(_m_path(tmp_path).read_text())
    assert m1.get("version_schema") == 1  # no hay `M` parcial/publicado
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.RECONCILIANDO

    resultado = mig.migrar_campaña_legacy(tmp_path, _C)

    assert resultado.ya_registrada is False
    assert json.loads(_m_path(tmp_path).read_text())["version_schema"] == 3
    assert mig.leer_journal(tmp_path, _C).fase is FaseMigracion.DONE
    firma = _firma(tmp_path)
    mig.migrar_campaña_legacy(tmp_path, _C)
    assert _firma(tmp_path) == firma  # sin doble transform


# -- 11. reanudación idempotente -------------------------------------------- #


def test_resume_idempotente_bytes_estables(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.BACKUP_VERIFICADO, backup_verificado=True)
    mig.reanudar_migracion(tmp_path, _C)
    firma_1 = _firma(tmp_path)
    mig.reanudar_migracion(tmp_path, _C)
    assert _firma(tmp_path) == firma_1


def test_resume_desde_backup_pendiente_reutiliza_backup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reanudar desde BACKUP_PENDIENTE con backup físico VERIFIED no crea un segundo backup."""
    from dm_agent.estado.backup import crear_backup

    _legacy(tmp_path)
    crear_backup(tmp_path, _C, migracion_id="m1", clase_origen="L3")
    _journal_nuevo(tmp_path, _C, FaseMigracion.BACKUP_PENDIENTE, migracion_id="m1")
    llamadas: list[str] = []
    real = mig.crear_backup

    def espia(*args: object, **kwargs: object) -> object:
        llamadas.append(str(kwargs.get("migracion_id")))
        return real(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(mig, "crear_backup", espia)
    resultado = mig.reanudar_migracion(tmp_path, _C)
    assert resultado.ya_registrada is False
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.DONE
    assert llamadas == []  # el backup físico ya satisfacia la postcondicion
    assert sorted(p.name for p in (tmp_path / "_backups" / _C).iterdir()) == ["m1"]


def test_restore_required_no_auto_restore(tmp_path: Path) -> None:
    _legacy(tmp_path)
    _completar(tmp_path)
    _poner_journal(tmp_path, _C, FaseMigracion.ADOPTANDO)
    _tamper_backup(tmp_path)
    antes = _firma(tmp_path)
    with pytest.raises(mig.ErrorMigracionNoResumible):
        mig.reanudar_migracion(tmp_path, _C)
    assert _firma(tmp_path) == antes  # no hay restore automático


def test_selector_no_se_reescribe_al_reanudar(tmp_path: Path) -> None:
    _legacy(tmp_path, _C)
    _completar(tmp_path, _C)
    seleccion = ruta_seleccion(tmp_path)
    assert seleccion.is_file()
    antes = seleccion.read_bytes()
    _poner_journal(tmp_path, _C, FaseMigracion.BACKUP_VERIFICADO, backup_verificado=True)
    mig.reanudar_migracion(tmp_path, _C)
    assert seleccion.read_bytes() == antes


# -- 12. CLI admin resume + guards ------------------------------------------ #


def test_cli_migrar_storage_reanuda_interrumpida(tmp_path: Path) -> None:
    """`migrar-storage --campaña <id>` reanuda una migración interrumpida (identidad explícita)."""
    from dm_agent import cli
    from dm_agent.estado.backup import crear_backup

    _legacy(tmp_path)
    crear_backup(tmp_path, _C, migracion_id="m1", clase_origen="L3")
    _journal_nuevo(tmp_path, _C, FaseMigracion.BACKUP_PENDIENTE, migracion_id="m1")

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", _C])

    assert codigo == 0
    assert _meta(tmp_path).is_file()
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.DONE


def test_cli_migrar_storage_pristine_l3_no_inventa_resume(tmp_path: Path) -> None:
    """Pristine L3 (sin journal) no se trata como interrumpida: migración fresca normal."""
    from dm_agent import cli

    _legacy(tmp_path)
    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", _C])
    assert codigo == 0
    assert _meta(tmp_path).is_file()
    journal = mig.leer_journal(tmp_path, _C)
    assert journal is not None and journal.fase is FaseMigracion.DONE


def test_guard_journal_durable_writer_unico() -> None:
    """Guard: sólo `estado/migracion.py` importa el writer durable del journal (W5).

    Un segundo importador de `escribir_json_durable` sería un escritor lateral del journal
    (o un dueño nuevo sin declarar): el negro falla y obliga a ampliar la guarda a conciencia.
    """
    import ast

    src = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
    importadores: list[str] = []
    for p in src.rglob("*.py"):
        try:
            arbol = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:  # pragma: no cover - un fichero no parseable no es un import
            continue
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ImportFrom) and any(
                alias.name == "escribir_json_durable" for alias in nodo.names
            ):
                importadores.append(p.relative_to(src).as_posix())
    assert importadores == ["estado/migracion.py"]


def test_guard_journal_es_writer_de_migracion() -> None:
    """Guard: `escribir_journal` está definido sólo en el owner W5."""
    src = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
    definidores = [
        p.relative_to(src).as_posix()
        for p in src.rglob("*.py")
        if "def escribir_journal(" in p.read_text(encoding="utf-8")
    ]
    assert definidores == ["estado/migracion.py"]
