"""Tests de W3 (R1-06): transforms + reconciliación por evidencia + `M` v2 all-or-nothing.

Cubren paridad 15/15 con el schema, autoridad de las 7 fronteras, adjudicación por
campo, `PROVEN_NULL` ≠ `UNKNOWN`, gate all-or-nothing, conflicto, precondición de
`meta.json`, backup/identidad/TOCTOU, publicación durable por el writer único,
idempotencia, zero-event, pureza read-only y aislamiento de target. Todo sobre
`tmp_path`; nunca sobre `./storage` real.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from dm_agent.esquemas.estado import CAMPOS_FRONTERA_V2, VERSION_ESQUEMA_ESTADO, EstadoPartida
from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado import gestor as gestor_module
from dm_agent.estado import migracion as mig
from dm_agent.estado import migracion_transforms as mt
from dm_agent.estado.adopcion_legacy import ErrorBackupNoVerificado
from dm_agent.estado.backup import ErrorBackupENOSPC, crear_backup, ruta_backup, verificar_backup
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.migracion_deteccion import diagnosticar_storage
from dm_agent.estado.seleccion import (
    cargar_seleccion_de_campaña,
    guardar_seleccion_de_campaña,
    ruta_seleccion,
)
from dm_agent.estado.transicion import GestorTransiciones
from tests import _r1_06_harness as h

_C = "campana_test"


def _firma(raiz: Path) -> list[tuple[str, int, str]]:
    import hashlib

    return [
        (
            p.relative_to(raiz).as_posix(),
            p.stat().st_size,
            hashlib.sha256(p.read_bytes()).hexdigest(),
        )
        for p in sorted(raiz.rglob("*"))
        if p.is_file()
    ]


def _adoptar(raiz: Path, cid: str = _C) -> Path:
    """Crea campaña legacy y la adopta por W2 (meta.json + backup + selector)."""
    d = h.crear_campana_legacy(raiz, cid)
    resultado = mig.migrar_campaña_legacy(raiz, cid)
    assert resultado.meta_publicado is True
    return d


def _payload_v1(cid: str = _C, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "id": "M-1",
        "campaña_id": cid,
        "personaje_activo_id": "tyr",
        "fase_actual": "social",
        "escena_actual": "esc-3",
        "turno": 5,
        "sesion_id": "ses-9",
        "version_schema": 1,
    }
    payload.update(overrides)
    return payload


def _escribir_m_v1(d: Path, payload: dict[str, object]) -> None:
    (d / "estado_partida.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _m_path(raiz: Path, cid: str = _C) -> Path:
    return raiz / "campañas" / cid / "estado_partida.json"


def _eventos(raiz: Path, cid: str = _C) -> Path:
    return raiz / "campañas" / cid / "eventos.jsonl"


# -- 1. schema parity / frontier authority ---------------------------------- #


_EXPECTED_15 = (
    "id",
    "campaña_id",
    "personaje_activo_id",
    "fase_actual",
    "escena_actual",
    "capitulo_id",
    "turno",
    "sesion_id",
    "sesion_bytes_confirmados",
    "sesion_prefix_sha256",
    "evento_confirmado_id",
    "eventos_byte_offset",
    "eventos_prefix_sha256",
    "narrativa_bytes_confirmados",
    "narrativa_prefix_sha256",
    "version_schema",
)


def test_schema_parity_15_15() -> None:
    assert set(mt.CAMPOS_ESTADO_PARTIDA) == set(_EXPECTED_15)
    assert set(mt.CAMPOS_ESTADO_PARTIDA) == set(EstadoPartida.model_fields)
    assert len(mt.CAMPOS_ESTADO_PARTIDA) == 16


def test_fronteras_authority_is_schema() -> None:
    assert tuple(CAMPOS_FRONTERA_V2) == mt.CAMPOS_FRONTERA
    assert len(mt.CAMPOS_FRONTERA) == 7
    assert set(mt.CAMPOS_FRONTERA) <= set(EstadoPartida.model_fields)


def test_required_union_is_frontiers_plus_conserved() -> None:
    conservados = set(mt.CAMPOS_CONSERVADOS_V1)
    assert len(conservados) == 7
    assert conservados < set(mt.CAMPOS_ESTADO_PARTIDA)
    assert set(mt.CAMPOS_FRONTERA).isdisjoint(conservados)
    assert conservados | set(mt.CAMPOS_FRONTERA) == set(mt.CAMPOS_ESTADO_PARTIDA) - {
        "version_schema",
        "capitulo_id",
    }


# -- 2. L3: sin M ⇒ RECOVERY_REQUIRED --------------------------------------- #


def test_l3_no_m_recovery_required(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.RECOVERY_REQUIRED
    assert resultado.publicado is False
    assert not (d / "estado_partida.json").exists()
    # `id` y las fronteras son UNKNOWN (nunca derivados).
    assert "id" in resultado.campos_bloqueantes
    for campo in mt.CAMPOS_FRONTERA:
        assert campo in resultado.campos_bloqueantes


def test_l3_all_fields_adjudicated(tmp_path: Path) -> None:
    _adoptar(tmp_path)
    ev = mt.extraer_evidencia(tmp_path, _C)
    campos = mt.adjudicar_campos(ev)
    assert len(campos) == 16
    assert {c.campo for c in campos} == set(EstadoPartida.model_fields)
    por_campo = {c.campo: c for c in campos}
    assert por_campo["campaña_id"].clase is mt.ClaseEvidencia.DIRECTLY_PRESENT
    assert por_campo["version_schema"].valor == VERSION_ESQUEMA_ESTADO
    for campo in ("id", "turno", "sesion_id", "fase_actual", "escena_actual"):
        assert por_campo[campo].clase is mt.ClaseEvidencia.UNKNOWN
        assert por_campo[campo].publicable is False


def test_evidence_purity_read_only(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    antes = _firma(tmp_path / "campañas" / _C)
    ev = mt.extraer_evidencia(tmp_path, _C)
    _ = mt.adjudicar_campos(ev)
    _ = mt.transformar_estado_legacy(tmp_path, _C)  # RECOVERY_REQUIRED, sin mutar
    despues = _firma(tmp_path / "campañas" / _C)
    assert antes == despues
    assert not (d / "estado_partida.json").exists()


def test_conflict_campana_id_narrativa(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    (d / "narrativa" / "entradas.jsonl").write_text(
        json.dumps({"timestamp": "2026-06-23T06:55:33+00:00", "campaña_id": "otra"}) + "\n",
        encoding="utf-8",
    )
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.RECOVERY_REQUIRED
    assert "campaña_id" in resultado.campos_bloqueantes
    assert not (d / "estado_partida.json").exists()


# -- 3. M v1: form + PROVEN_NULL vs UNKNOWN --------------------------------- #


def test_v1_happy_publishes_form(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    eventos_antes = _eventos(tmp_path).read_bytes()

    resultado = mt.transformar_estado_legacy(tmp_path, _C)

    assert resultado.outcome is mt.OutcomeTransformacion.PUBLICADO
    assert resultado.publicado is True
    m = EstadoPartida.model_validate_json(_m_path(tmp_path).read_text(encoding="utf-8"))
    assert m.id == "M-1" and m.campaña_id == _C and m.turno == 5
    assert m.sesion_id == "ses-9" and m.escena_actual == "esc-3"
    for campo in mt.CAMPOS_FRONTERA:
        assert getattr(m, campo) is None
    assert _eventos(tmp_path).read_bytes() == eventos_antes


def test_v1_published_serialization_is_canonical(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    mt.transformar_estado_legacy(tmp_path, _C)
    texto = _m_path(tmp_path).read_text(encoding="utf-8")
    modelo = EstadoPartida.model_validate_json(texto)
    assert texto == modelo.model_dump_json(indent=2)


def test_v1_fronteras_are_forma_v2_null(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    ev = mt.extraer_evidencia(tmp_path, _C)
    por_campo = {c.campo: c for c in mt.adjudicar_campos(ev)}
    for campo in mt.CAMPOS_FRONTERA:
        assert por_campo[campo].clase is mt.ClaseEvidencia.FORMA_V2_NULL
        assert por_campo[campo].publicable is True


def test_v1_proven_null_is_publicable(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1(personaje_activo_id=None, sesion_id=None))
    ev = mt.extraer_evidencia(tmp_path, _C)
    por_campo = {c.campo: c for c in mt.adjudicar_campos(ev)}
    assert por_campo["personaje_activo_id"].clase is mt.ClaseEvidencia.PROVEN_NULL
    assert por_campo["sesion_id"].clase is mt.ClaseEvidencia.PROVEN_NULL
    assert por_campo["personaje_activo_id"].publicable is True
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.PUBLICADO
    m = EstadoPartida.model_validate_json(_m_path(tmp_path).read_text(encoding="utf-8"))
    assert m.personaje_activo_id is None and m.sesion_id is None


def test_v1_proven_null_is_not_unknown(tmp_path: Path) -> None:
    """Clave ausente ⇒ UNKNOWN (bloquea); clave con `null` ⇒ PROVEN_NULL (publicable)."""
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1(personaje_activo_id=None))
    ev = mt.extraer_evidencia(tmp_path, _C)
    por_campo = {c.campo: c for c in mt.adjudicar_campos(ev)}
    assert por_campo["personaje_activo_id"].clase is mt.ClaseEvidencia.PROVEN_NULL

    payload_sin = _payload_v1()
    payload_sin.pop("personaje_activo_id")
    _escribir_m_v1(d, payload_sin)
    ev2 = mt.extraer_evidencia(tmp_path, _C)
    por_campo2 = {c.campo: c for c in mt.adjudicar_campos(ev2)}
    assert por_campo2["personaje_activo_id"].clase is mt.ClaseEvidencia.UNKNOWN
    assert por_campo2["personaje_activo_id"].publicable is False


def test_v1_missing_turno_blocks(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    payload = _payload_v1()
    payload.pop("turno")
    _escribir_m_v1(d, payload)
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.RECOVERY_REQUIRED
    assert "turno" in resultado.campos_bloqueantes
    # el v1 no se toca (sigue v1)
    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 1


def test_v1_missing_escena_blocks(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    payload = _payload_v1()
    payload.pop("escena_actual")
    _escribir_m_v1(d, payload)
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.RECOVERY_REQUIRED
    assert "escena_actual" in resultado.campos_bloqueantes
    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 1


def test_v1_fase_invalida_blocks(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1(fase_actual="no-existe"))
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.RECOVERY_REQUIRED
    assert "fase_actual" in resultado.campos_bloqueantes


def test_v1_payload_campana_id_conflict(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1(campaña_id="otra"))
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.RECOVERY_REQUIRED
    assert "campaña_id" in resultado.campos_bloqueantes
    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 1


def test_frontera_unknown_blocks_candidate(tmp_path: Path) -> None:
    """S-M3: una frontera UNKNOWN (no FORM) bloquea aunque el resto sea publicable."""
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    ev = mt.extraer_evidencia(tmp_path, _C)
    campos = list(mt.adjudicar_campos(ev))
    idx = next(i for i, c in enumerate(campos) if c.campo == mt.CAMPOS_FRONTERA[0])
    campos[idx] = replace(campos[idx], clase=mt.ClaseEvidencia.UNKNOWN, publicable=False)
    campos_t = tuple(campos)
    assert mt.construir_candidato(campos_t) is None
    assert mt.CAMPOS_FRONTERA[0] in mt.campos_bloqueantes(campos_t)


def test_default_fabrication_never_used(tmp_path: Path) -> None:
    """Quitar un campo con default del schema ⇒ no `M` (el default NO es evidencia)."""
    d = _adoptar(tmp_path)
    payload = _payload_v1()
    payload.pop("escena_actual")  # default schema = ""
    _escribir_m_v1(d, payload)
    assert (
        mt.transformar_estado_legacy(tmp_path, _C).outcome
        is mt.OutcomeTransformacion.RECOVERY_REQUIRED
    )
    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 1


# -- 4. precondiciones: meta / U -------------------------------------------- #


def test_meta_precondition_required(tmp_path: Path) -> None:
    h.crear_campana_legacy(tmp_path, _C)  # sin adoptar (sin meta.json)
    with pytest.raises(mt.ErrorMetaNoAdoptada):
        mt.transformar_estado_legacy(tmp_path, _C)
    assert not _m_path(tmp_path).exists()


def test_pending_u_blocks(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    u = d / "turno_pendiente.json"
    u.write_text('{"cualquiera": true}', encoding="utf-8")
    antes = u.read_bytes()
    with pytest.raises(mt.ErrorPendienteU):
        mt.transformar_estado_legacy(tmp_path, _C)
    assert not _m_path(tmp_path).exists()
    assert u.read_bytes() == antes


# -- 5. backup gate / identidad / TOCTOU ------------------------------------ #


def test_backup_identity_bound(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    manifest = crear_backup(tmp_path, _C, migracion_id="m1", clase_origen="L4")
    ajeno = manifest.model_copy(update={"campaign_id": "otra"})
    with pytest.raises(ErrorBackupNoVerificado):
        mt.transformar_estado_legacy(tmp_path, _C, manifest=ajeno)
    assert (
        not _m_path(tmp_path).exists()
        or json.loads(_m_path(tmp_path).read_text())["version_schema"] == 1
    )


def test_backup_tampered_blocks(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    manifest = crear_backup(tmp_path, _C, migracion_id="m1", clase_origen="L4")
    fichero = next(p for p in (ruta_backup(tmp_path, _C, "m1") / "files").rglob("*") if p.is_file())
    fichero.write_bytes(fichero.read_bytes() + b"\n# tamper\n")
    with pytest.raises(ErrorBackupNoVerificado):
        mt.transformar_estado_legacy(tmp_path, _C, manifest=manifest)
    # el M v1 sigue intacto (no se mutó)
    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 1


def test_backup_created_and_verified(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    mt.transformar_estado_legacy(tmp_path, _C)
    bdirs = list((tmp_path / "_backups" / _C).iterdir())
    assert bdirs
    assert any(verificar_backup(b).verificado for b in bdirs)


def test_backup_precedes_mutation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    visto: list[bool] = []
    original = GestorEstado.escribir_estado_partida_por_texto

    def espia(self: GestorEstado, cid: str, texto: str) -> Path:
        base = tmp_path / "_backups" / cid
        visto.append(
            base.is_dir()
            and any((b / "manifest.json").is_file() for b in base.iterdir() if b.is_dir())
        )
        return original(self, cid, texto)

    monkeypatch.setattr(GestorEstado, "escribir_estado_partida_por_texto", espia)
    mt.transformar_estado_legacy(tmp_path, _C)
    assert visto == [True]


def test_backup_enospc_no_mutation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())

    def falla(*args: object, **kwargs: object) -> object:
        raise ErrorBackupENOSPC("sin espacio (simulado)")

    monkeypatch.setattr(mt, "crear_backup", falla)
    with pytest.raises(ErrorBackupENOSPC):
        mt.transformar_estado_legacy(tmp_path, _C)
    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 1


def test_toctou_source_change_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    original = mt.crear_backup

    def crea_y_muta(*args: object, **kwargs: object) -> object:
        manifest = original(*args, **kwargs)
        _escribir_m_v1(d, _payload_v1(turno=99))  # fuente cambia tras extraer
        return manifest

    monkeypatch.setattr(mt, "crear_backup", crea_y_muta)
    with pytest.raises(mt.ErrorToctou):
        mt.transformar_estado_legacy(tmp_path, _C)
    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 1


# -- 6. writer ownership / zero event --------------------------------------- #


def test_writer_single_no_event(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    llamadas: list[str] = []
    original = GestorEstado.escribir_estado_partida_por_texto

    def espia(self: GestorEstado, cid: str, texto: str) -> Path:
        llamadas.append(cid)
        return original(self, cid, texto)

    def prohibido(*args: object, **kwargs: object) -> object:
        raise AssertionError("W3 no puede usar el conmutador ni guardar_campaña")

    monkeypatch.setattr(GestorEstado, "escribir_estado_partida_por_texto", espia)
    monkeypatch.setattr(GestorEstado, "guardar_estado_partida", prohibido)
    monkeypatch.setattr(GestorTransiciones, "guardar_campaña", prohibido)
    mt.transformar_estado_legacy(tmp_path, _C)
    assert llamadas == [_C]


def test_no_direct_atomic_primitive() -> None:
    texto = Path(mt.__file__).read_text(encoding="utf-8")
    assert "_escribir_json_atomico" not in texto
    assert "_escribir_lista_atomico" not in texto


def test_module_no_journal_no_mtime_no_now() -> None:
    texto = Path(mt.__file__).read_text(encoding="utf-8")
    assert "st_mtime" not in texto
    assert "datetime.now" not in texto
    assert "journal.json" not in texto
    assert "def _reanudar" not in texto


def test_zero_event_byte_identical(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    import hashlib

    antes = (
        _eventos(tmp_path).read_bytes(),
        _eventos(tmp_path).stat().st_size,
        hashlib.sha256(_eventos(tmp_path).read_bytes()).hexdigest(),
    )
    mt.transformar_estado_legacy(tmp_path, _C)
    despues = (
        _eventos(tmp_path).read_bytes(),
        _eventos(tmp_path).stat().st_size,
        hashlib.sha256(_eventos(tmp_path).read_bytes()).hexdigest(),
    )
    assert antes == despues


# -- 7. idempotencia / existente -------------------------------------------- #


def test_idempotent_second_run(tmp_path: Path) -> None:
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    primera = mt.transformar_estado_legacy(tmp_path, _C)
    m_antes = _m_path(tmp_path).read_bytes()
    meta_antes = (d / "meta.json").read_bytes()
    eventos_antes = _eventos(tmp_path).read_bytes()
    selector_antes = ruta_seleccion(tmp_path).read_bytes()

    segunda = mt.transformar_estado_legacy(tmp_path, _C)

    assert primera.outcome is mt.OutcomeTransformacion.PUBLICADO
    assert segunda.outcome is mt.OutcomeTransformacion.YA_ACTUAL
    assert segunda.publicado is False
    assert _m_path(tmp_path).read_bytes() == m_antes
    assert (d / "meta.json").read_bytes() == meta_antes
    assert _eventos(tmp_path).read_bytes() == eventos_antes
    assert ruta_seleccion(tmp_path).read_bytes() == selector_antes


def test_existing_v2_no_rewrite(tmp_path: Path) -> None:
    _adoptar(tmp_path)
    existente = EstadoPartida(id="M-x", campaña_id=_C, turno=2, escena_actual="e")
    _m_path(tmp_path).write_text(existente.model_dump_json(indent=2), encoding="utf-8")
    antes = _m_path(tmp_path).read_bytes()
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.YA_ACTUAL
    assert _m_path(tmp_path).read_bytes() == antes


def test_corrupt_m_no_overwrite(tmp_path: Path) -> None:
    _adoptar(tmp_path)
    _m_path(tmp_path).write_text("{no json", encoding="utf-8")
    antes = _m_path(tmp_path).read_bytes()
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.UNDECIDABLE
    assert _m_path(tmp_path).read_bytes() == antes


def test_symlink_m_not_evidence(tmp_path: Path) -> None:
    _adoptar(tmp_path)
    externo = tmp_path / "fuera.json"
    externo.write_text(json.dumps(_payload_v1()), encoding="utf-8")
    _m_path(tmp_path).symlink_to(externo)
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.UNDECIDABLE
    assert externo.read_text(encoding="utf-8") == json.dumps(_payload_v1())


# -- 8. aislamiento --------------------------------------------------------- #


def test_target_isolation(tmp_path: Path) -> None:
    da = _adoptar(tmp_path, "A")
    db = _adoptar(tmp_path, "B")
    _escribir_m_v1(da, _payload_v1("A"))
    _escribir_m_v1(db, _payload_v1("B"))
    firma_b = _firma(tmp_path / "campañas" / "B")

    resultado = mt.transformar_estado_legacy(tmp_path, "A")

    assert resultado.outcome is mt.OutcomeTransformacion.PUBLICADO
    assert json.loads(_m_path(tmp_path, "A").read_text())["campaña_id"] == "A"
    assert _firma(tmp_path / "campañas" / "B") == firma_b
    assert json.loads(_m_path(tmp_path, "B").read_text())["version_schema"] == 1


def test_selector_campana_activa_independent(tmp_path: Path) -> None:
    da = _adoptar(tmp_path, "A")
    _adoptar(tmp_path, "B")
    _escribir_m_v1(da, _payload_v1("A"))
    # Selector apunta a B; campaña_activa legacy apunta a B.
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id="B"))
    config = tmp_path / "config" / "proyecto.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text('{"campaña_activa": "B"}', encoding="utf-8")

    resultado = mt.transformar_estado_legacy(tmp_path, "A")

    assert resultado.outcome is mt.OutcomeTransformacion.PUBLICADO
    m = EstadoPartida.model_validate_json(_m_path(tmp_path, "A").read_text(encoding="utf-8"))
    assert m.campaña_id == "A"
    seleccion = cargar_seleccion_de_campaña(tmp_path)
    assert seleccion is not None and seleccion.campaña_id == "B"


def test_seven_frontiers_table() -> None:
    """Tabla 7/7: cada frontera es publicable sólo como FORM (v1), no como UNKNOWN (L3)."""
    base = {
        "campana_id": _C,
        "payload_m": None,
        "version_m": None,
        "m_corrupto": False,
        "meta_valida": True,
        "narrativa_campana_ids": (),
        "fuentes": (),
        "fingerprint": "x",
        "clase_origen": None,
    }
    ev_l3 = mt.EvidenciaEstado(**base)  # type: ignore[arg-type]
    adj_l3 = {c.campo: c for c in mt.adjudicar_campos(ev_l3)}
    base_v1 = dict(base)
    base_v1["payload_m"] = {"campaña_id": _C, "version_schema": 1}
    base_v1["version_m"] = 1
    ev_v1 = mt.EvidenciaEstado(**base_v1)  # type: ignore[arg-type]
    adj_v1 = {c.campo: c for c in mt.adjudicar_campos(ev_v1)}

    for campo in CAMPOS_FRONTERA_V2:
        assert adj_l3[campo].clase is mt.ClaseEvidencia.UNKNOWN
        assert adj_l3[campo].publicable is False
        assert adj_v1[campo].clase is mt.ClaseEvidencia.FORMA_V2_NULL
        assert adj_v1[campo].publicable is True


# -- 9. M-1: pending U revalidado FÍSICAMENTE (no confiar en el diagnóstico) -- #


def _u(d: Path) -> Path:
    return d / "turno_pendiente.json"


def test_m1_forged_diagnostico_false_blocks(tmp_path: Path) -> None:
    """M-1A: U física presente + `DiagnosticoStorage.tiene_u=False` forjado ⇒ no publica."""
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    u = _u(d)
    u.write_text('{"cualquiera": true}', encoding="utf-8")
    u_antes = u.read_bytes()

    real = diagnosticar_storage(tmp_path, _C)
    assert real.tiene_u is True
    forjado = replace(real, tiene_u=False)

    with pytest.raises(mt.ErrorPendienteU):
        mt.transformar_estado_legacy(tmp_path, _C, diagnostico=forjado)

    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 1
    assert u.read_bytes() == u_antes  # U byte-idéntica, no se toca


def test_m1_stale_diagnostico_blocks(tmp_path: Path) -> None:
    """M-1B: diagnóstico obtenido SIN U, luego se crea U, luego transform con el viejo ⇒ no publica."""
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    viejo = diagnosticar_storage(tmp_path, _C)
    assert viejo.tiene_u is False

    _u(d).write_text('{"cualquiera": true}', encoding="utf-8")

    with pytest.raises(mt.ErrorPendienteU):
        mt.transformar_estado_legacy(tmp_path, _C, diagnostico=viejo)
    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 1


def test_m1_invalid_u_fails_closed(tmp_path: Path) -> None:
    """M-1C: U física malformada ⇒ fail-closed; nunca «U inválida = no U»."""
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    _u(d).write_text("no-es-json", encoding="utf-8")

    real = diagnosticar_storage(tmp_path, _C)
    assert real.tiene_u is True
    with pytest.raises(mt.ErrorPendienteU):
        mt.transformar_estado_legacy(tmp_path, _C, diagnostico=replace(real, tiene_u=False))
    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 1


def test_m1_no_u_does_not_block(tmp_path: Path) -> None:
    """M-1D: sin U física, la revalidación no bloquea un transform válido."""
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    resultado = mt.transformar_estado_legacy(tmp_path, _C)
    assert resultado.outcome is mt.OutcomeTransformacion.PUBLICADO
    assert not _u(d).exists()


# -- 10. M-2: publicación de M durable (fsync_dir del padre) ----------------- #


def test_m2_fsync_dir_targets_campaign_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M-2A: la publicación W3 real fsync-ea el directorio de la campaña (no sólo backups)."""
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    raiz_campana = tmp_path / "campañas" / _C
    llamados: list[Path] = []
    real = gestor_module.fsync_dir

    def espia(directorio: Path) -> None:
        llamados.append(Path(directorio))
        real(directorio)

    monkeypatch.setattr(gestor_module, "fsync_dir", espia)
    resultado = mt.transformar_estado_legacy(tmp_path, _C)

    assert resultado.outcome is mt.OutcomeTransformacion.PUBLICADO
    assert raiz_campana in llamados


def test_m2_replace_precedes_fsync_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """M-2B: cuando se fsync-ea el padre, el `replace` del M ya ocurrió (orden)."""
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    raiz_campana = tmp_path / "campañas" / _C
    observado: list[str] = []
    real = gestor_module.fsync_dir

    def espia(directorio: Path) -> None:
        if Path(directorio) == raiz_campana:
            observado.append(_m_path(tmp_path).read_text(encoding="utf-8"))
        real(directorio)

    monkeypatch.setattr(gestor_module, "fsync_dir", espia)
    mt.transformar_estado_legacy(tmp_path, _C)

    assert observado, "no se fsync-eó el directorio de la campaña"
    assert json.loads(observado[0])["version_schema"] == VERSION_ESQUEMA_ESTADO


def test_m2_fsync_dir_failure_does_not_report_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M-2C: si `fsync_dir` falla tras el replace, NO hay éxito durable reportado.

    El `replace` ya ocurrió, así que el `M` físico puede estar en v2; lo que se exige es
    que la operación **propague** el fallo (no devuelva `PUBLICADO`) y no toque eventos.
    """
    d = _adoptar(tmp_path)
    _escribir_m_v1(d, _payload_v1())
    eventos_antes = _eventos(tmp_path).read_bytes()

    def falla(directorio: Path) -> None:
        raise OSError("fsync_dir simulado")

    monkeypatch.setattr(gestor_module, "fsync_dir", falla)
    with pytest.raises(OSError):
        mt.transformar_estado_legacy(tmp_path, _C)

    assert _eventos(tmp_path).read_bytes() == eventos_antes
    # Estado físico documentado: el replace ya se hizo (v2), pero sin éxito declarado.
    assert json.loads(_m_path(tmp_path).read_text(encoding="utf-8"))["version_schema"] == 3
