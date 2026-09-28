"""Productor `CREATE` de W6 — creación exclusiva, binding y frontera inicial.

Cubre la matriz del PLAN §W6 y NK11.4-ter: target planificado ausente ⇒
`NOT_APPLIED`; exacto ⇒ `APPLIED` + `ConfirmedPrefix`; cabecera de otra campaña ⇒
`INVALID`; sin `sesion_id` en la cabecera; preexistente divergente ⇒ fail-closed;
parcial/truncado ⇒ `UNDECIDABLE`; y reintento idempotente.

Autoridad: kernel R1-05 NK5.1/NK6.1/NK7.1/NK7.4/NK8.4/NK11.4-ter; PLAN §W6.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.coordinador import (
    ErrorProductorUnidad,
    ErrorPublicacionUnidad,
    clasificar_efecto,
)
from dm_agent.persistencia.sesion import ErrorCreacionSesion
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
SID = w6.SID
TS = w6.TIMESTAMP
NUEVA = "sesion-nueva"
RUTA_NUEVA = f"sesiones/{NUEVA}.jsonl"


def _setup(tmp_path: Path):
    w6.montar_campaña(tmp_path)
    co = w6.abrir(
        tmp_path,
        "CONTROL_NUEVA",
        sesion_predecesora_id=SID,
        sesion_objetivo_id=NUEVA,
    )
    return co


def _bytes_nueva(tmp_path: Path) -> bytes | None:
    ruta = tmp_path / "sesiones" / f"{NUEVA}.jsonl"
    return ruta.read_bytes() if ruta.exists() else None


def test_create_ausente_no_publica(tmp_path: Path) -> None:
    """Target planificado ausente ⇒ `NOT_APPLIED` (no se publica sobre la nada)."""
    co = _setup(tmp_path)
    preparado = co.preparar_create(ruta=RUTA_NUEVA, id_esperado=NUEVA, timestamp=TS)
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)
    assert _bytes_nueva(tmp_path) is None


def test_create_normal_crea_y_publica_con_frontier(tmp_path: Path) -> None:
    """El camino normal crea el fichero exacto y publica `APPLIED` + `ConfirmedPrefix`."""
    co = _setup(tmp_path)
    preparado = co.preparar_create(ruta=RUTA_NUEVA, id_esperado=NUEVA, timestamp=TS)
    efecto = w6.efecto(co, preparado)
    bytes_cabecera = bytes.fromhex(efecto.prueba.cabecera_bytes_hex)
    publicada = co.producir_efecto(preparado)
    assert _bytes_nueva(tmp_path) == bytes_cabecera
    efecto_publicado = publicada.operaciones[0].efecto
    assert efecto_publicado is not None and efecto_publicado.estado == "APPLIED"
    assert publicada.sesion_objetivo_frontier is not None
    fr = publicada.sesion_objetivo_frontier
    assert fr.byte_offset == len(bytes_cabecera)
    assert fr.prefix_sha256 == w6.sha256(bytes_cabecera)
    assert fr.session_id == NUEVA


def test_create_recovery_replaya_y_no_duplica(tmp_path: Path) -> None:
    """`NOT_APPLIED` ⇒ recovery crea una vez; segunda recovery no re-crea."""
    co = _setup(tmp_path)
    preparado = co.preparar_create(ruta=RUTA_NUEVA, id_esperado=NUEVA, timestamp=TS)
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado.value == "APPLIED"
    bytes_tras_primera = _bytes_nueva(tmp_path)
    co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert _bytes_nueva(tmp_path) == bytes_tras_primera
    assert bytes_tras_primera.count(b"\n") == 1  # una sola cabecera


def test_create_existente_exacto_es_aplicado_sin_rewrite(tmp_path: Path) -> None:
    """`CREATE` físico ya hecho y exacto (crash antes de publicar) ⇒ `APPLIED` sin rewrite."""
    co = _setup(tmp_path)
    preparado = co.preparar_create(ruta=RUTA_NUEVA, id_esperado=NUEVA, timestamp=TS)
    efecto = w6.efecto(co, preparado)
    bytes_cabecera = bytes.fromhex(efecto.prueba.cabecera_bytes_hex)
    # Efecto físico ya presente (crash entre efecto y publicación).
    (tmp_path / "sesiones" / f"{NUEVA}.jsonl").write_bytes(bytes_cabecera)
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado.value == "APPLIED"
    assert _bytes_nueva(tmp_path) == bytes_cabecera


def test_create_preexistente_divergente_fail_closed(tmp_path: Path) -> None:
    """Preexistente divergente ⇒ `INTEGRITY_ERROR`/`RECOVERY_REQUIRED`; sin overwrite."""
    co = _setup(tmp_path)
    preparado = co.preparar_create(ruta=RUTA_NUEVA, id_esperado=NUEVA, timestamp=TS)
    ajeno = '{"tipo":"sesion","campaña_id":"ajena","timestamp":"t"}\n'.encode()
    (tmp_path / "sesiones" / f"{NUEVA}.jsonl").write_bytes(ajeno)
    efecto = w6.efecto(co, preparado)
    real = clasificar_efecto(efecto, co.leer_unidad(), raiz=co.raiz, campaña_id=co.campaña_id)
    assert real is not Clasificacion.APPLIED
    with pytest.raises(ErrorCreacionSesion):
        co.ejecutar_efecto(preparado)
    assert _bytes_nueva(tmp_path) == ajeno  # no se sobrescribió


def test_create_parcial_es_undecidable(tmp_path: Path) -> None:
    """Target parcial/truncado ⇒ `UNDECIDABLE` (fail-closed)."""
    co = _setup(tmp_path)
    preparado = co.preparar_create(ruta=RUTA_NUEVA, id_esperado=NUEVA, timestamp=TS)
    efecto = w6.efecto(co, preparado)
    completo = bytes.fromhex(efecto.prueba.cabecera_bytes_hex)
    (tmp_path / "sesiones" / f"{NUEVA}.jsonl").write_bytes(completo[: len(completo) // 2])
    real = clasificar_efecto(efecto, co.leer_unidad(), raiz=co.raiz, campaña_id=co.campaña_id)
    assert real is Clasificacion.UNDECIDABLE
    with pytest.raises(ErrorPublicacionUnidad):
        co.publicar_efecto(preparado)


def test_create_cabecera_de_otra_campana_invalid(tmp_path: Path) -> None:
    """Una cabecera de otra campaña ⇒ `INVALID` antes del sellado, cero escrituras."""
    co = _setup(tmp_path)
    from dm_agent.persistencia.sesion import _bytes_apertura

    ajena = _bytes_apertura("otra-campana", TS)
    with pytest.raises(ErrorProductorUnidad):
        co.preparar_create(ruta=RUTA_NUEVA, id_esperado=NUEVA, timestamp=TS, bytes_cabecera=ajena)
    assert _bytes_nueva(tmp_path) is None
    assert w6.leer_pending(tmp_path).effects_enrolled == 0


def test_create_cabecera_sin_sesion_id(tmp_path: Path) -> None:
    """La cabecera real NO porta `sesion_id` (NK11.4-ter)."""
    co = _setup(tmp_path)
    preparado = co.preparar_create(ruta=RUTA_NUEVA, id_esperado=NUEVA, timestamp=TS)
    efecto = w6.efecto(co, preparado)
    cabecera = bytes.fromhex(efecto.prueba.cabecera_bytes_hex)
    decodificada = json.loads(cabecera.decode("utf-8"))
    assert "sesion_id" not in decodificada
    assert decodificada["tipo"] == "sesion"
    assert decodificada["campaña_id"] == CAMPAÑA


def test_create_binding_de_id_y_ruta(tmp_path: Path) -> None:
    """`id_esperado == stem(ruta) == U.sesion_objetivo_id`; cualquier otro ⇒ `INVALID`."""
    co = _setup(tmp_path)
    with pytest.raises(ErrorProductorUnidad):
        co.preparar_create(ruta="sesiones/otra.jsonl", id_esperado=NUEVA, timestamp=TS)
    with pytest.raises(ErrorProductorUnidad):
        co.preparar_create(ruta=RUTA_NUEVA, id_esperado="otra", timestamp=TS)
    # Mismo stem pero otro directorio: no es la ruta canónica ⇒ fail-closed.
    with pytest.raises(ErrorProductorUnidad):
        co.preparar_create(ruta=f"otra/{NUEVA}.jsonl", id_esperado=NUEVA, timestamp=TS)
    assert w6.leer_pending(tmp_path).effects_enrolled == 0
