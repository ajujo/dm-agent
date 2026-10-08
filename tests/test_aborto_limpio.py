"""Aborto limpio NK13 — `aborto_limpio_permitido` / `storage_limpio_respecto_al_begin`.

Matriz mínima del kernel: tipo × testigo idéntico/divergente × estado de efecto.
La elegibilidad es de **UNIDAD** y de **set CERRADO** `{TOOL, CONTROL_CIERRE}`.
`CONTROL_BOOTSTRAP` **nunca** es abortable, aunque su testigo sea idéntico.

Autoridad: kernel R1-05 NK13/NK8.5; PLAN W4.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.estado.aborto import aborto_limpio_permitido, storage_limpio_respecto_al_begin
from dm_agent.estado.testigo import inventario_productivo
from tests._r1_05_harness import factories as f

CAMPAÑA = "campana_w4"
SID = "sesion-w4"


def _crear_campaña(tmp_path: Path) -> Path:
    """Campaña con un artefacto productivo conocido y su testigo capturado del disco."""
    import json

    dir_campaña = tmp_path / "campañas" / CAMPAÑA
    (dir_campaña / "narrativa").mkdir(parents=True, exist_ok=True)
    (dir_campaña / "narrativa" / "entradas.jsonl").write_bytes(b"")
    # `M` v2 mínimo válido (el BEGIN lee su `prueba_manifest`).
    m = {
        "id": "m1",
        "campaña_id": CAMPAÑA,
        "fase_actual": "exploracion",
        "escena_actual": "",
        "turno": 0,
        "sesion_id": SID,
        "version_schema": 3,
        "capitulo_id": "",
    }
    (dir_campaña / "estado_partida.json").write_text(json.dumps(m), encoding="utf-8")
    # Un artefacto productivo por-id (ficha).
    (dir_campaña / "fichas").mkdir(exist_ok=True)
    (dir_campaña / "fichas" / "pj1.json").write_text('{"hp":10}', encoding="utf-8")
    return tmp_path


def _testigo_del_disco(tmp_path: Path, tipo_unidad: str):
    """`TestigoStorage` capturado del disco real (mismo algoritmo que el BEGIN)."""
    inventario = inventario_productivo(tmp_path, scope=CAMPAÑA)
    return f.testigo_minimo_desde_inventario(
        tipo_unidad=tipo_unidad, campaña_id=CAMPAÑA, inventario=list(inventario.values())
    )


def _u_con_testigo(*, tipo_unidad: str, testigo, efecto) -> object:
    """`U` CLASE-A mínima con testigo y (opcional) un efecto inscrito."""
    return f.u_con_testigo_y_efecto(
        tipo_unidad=tipo_unidad, campaña_id=CAMPAÑA, testigo=testigo, efecto=efecto
    )


# --------------------------------------------------------------------------- #
# 1. storage_limpio_respecto_al_begin — igualdad EXACTA (NK8.5)
# --------------------------------------------------------------------------- #


def test_storage_limpio_con_testigo_identico(tmp_path: Path) -> None:
    """Sin tocar el disco, el storage es EXACTAMENTE el del BEGIN ⇒ limpio."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=testigo, efecto=None)
    assert storage_limpio_respecto_al_begin(u, storage) is True


def test_storage_no_limpio_misma_longitud_distintos_bytes(tmp_path: Path) -> None:
    """Sustitución de IGUAL longitud con distinto contenido ⇒ NO limpio (N23)."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=testigo, efecto=None)
    (storage / "campañas" / CAMPAÑA / "fichas" / "pj1.json").write_text(
        '{"hp":99}', encoding="utf-8"
    )  # misma longitud, distinto contenido
    assert storage_limpio_respecto_al_begin(u, storage) is False


def test_storage_no_limpio_truncado(tmp_path: Path) -> None:
    """Truncación por debajo del BEGIN ⇒ NO limpio."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=testigo, efecto=None)
    (storage / "campañas" / CAMPAÑA / "fichas" / "pj1.json").write_text("{", encoding="utf-8")
    assert storage_limpio_respecto_al_begin(u, storage) is False


def test_storage_no_limpio_artefacto_ausente(tmp_path: Path) -> None:
    """Un artefacto productivo ausente ⇒ NO limpio (no se borra nada)."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=testigo, efecto=None)
    (storage / "campañas" / CAMPAÑA / "fichas" / "pj1.json").unlink()
    assert storage_limpio_respecto_al_begin(u, storage) is False


def test_storage_no_limpio_artefacto_nuevo(tmp_path: Path) -> None:
    """Un artefacto productivo nuevo no autorizado ⇒ NO limpio."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=testigo, efecto=None)
    (storage / "campañas" / CAMPAÑA / "fichas" / "pj2.json").write_text(
        '{"hp":1}', encoding="utf-8"
    )
    assert storage_limpio_respecto_al_begin(u, storage) is False


def test_storage_no_limpio_sin_testigo(tmp_path: Path) -> None:
    """Sin `TestigoStorage` el predicado es NO limpio (fail-closed)."""
    storage = _crear_campaña(tmp_path)
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=None, efecto=None)
    assert storage_limpio_respecto_al_begin(u, storage) is False


# --------------------------------------------------------------------------- #
# 2. aborto_limpio_permitido — set CERRADO de tipos
# --------------------------------------------------------------------------- #


def test_tooi_elegible_sin_efectos(tmp_path: Path) -> None:
    """`TOOL` OPEN sin efectos + testigo idéntico ⇒ clean permitido."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=testigo, efecto=None)
    assert aborto_limpio_permitido(u, storage) is True


def test_control_cierre_elegible_sin_efectos(tmp_path: Path) -> None:
    """`CONTROL_CIERRE` OPEN sin efectos + testigo idéntico ⇒ clean permitido."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "CONTROL_CIERRE")
    u = _u_con_testigo(tipo_unidad="CONTROL_CIERRE", testigo=testigo, efecto=None)
    assert aborto_limpio_permitido(u, storage) is True


def test_normal_no_elegible(tmp_path: Path) -> None:
    """`NORMAL` NO es abortable aunque el testigo sea idéntico (set CERRADO)."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    u = _u_con_testigo(tipo_unidad="NORMAL", testigo=testigo, efecto=None)
    assert aborto_limpio_permitido(u, storage) is False


def test_control_nueva_no_elegible(tmp_path: Path) -> None:
    """`CONTROL_NUEVA` NO es abortable."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    u = _u_con_testigo(tipo_unidad="CONTROL_NUEVA", testigo=testigo, efecto=None)
    assert aborto_limpio_permitido(u, storage) is False


def test_control_bootstrap_nunca_elegible_aunque_testigo_identico(tmp_path: Path) -> None:
    """`CONTROL_BOOTSTRAP` NUNCA es abortable, ni con testigo PERFECTAMENTE idéntico."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "CONTROL_BOOTSTRAP")
    u = _u_con_testigo(tipo_unidad="CONTROL_BOOTSTRAP", testigo=testigo, efecto=None)
    assert aborto_limpio_permitido(u, storage) is False


# --------------------------------------------------------------------------- #
# 3. residuo NOT_APPLIED / UNDECIDABLE
# --------------------------------------------------------------------------- #


def test_residuo_not_applied_elegible_con_predicado_completo(tmp_path: Path) -> None:
    """Residuo `NOT_APPLIED` demostrable + resto del predicado ⇒ clean elegible."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    # El residuo mide su offset_inicial == longitud actual del artefacto (0).
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    efecto = f.efecto_residuo(effect_seq=0, offset_inicial=0, artefacto=artefacto)
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=testigo, efecto=efecto)
    assert aborto_limpio_permitido(u, storage) is True


def test_residuo_undecidable_no_elegible(tmp_path: Path) -> None:
    """Residuo con crecimiento (UNDECIDABLE) ⇒ NO clean (NK5.1 regla 2)."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    # El BEGIN midió offset_inicial=0; ahora el artefacto crece ⇒ UNDECIDABLE.
    (storage / artefacto).write_bytes(b"x")
    efecto = f.efecto_residuo(effect_seq=0, offset_inicial=0, artefacto=artefacto)
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=testigo, efecto=efecto)
    assert aborto_limpio_permitido(u, storage) is False


def test_efecto_undecidable_no_elegible(tmp_path: Path) -> None:
    """Un efecto UNDECIDABLE (residuo con crecimiento) bloquea el clean (NK5.1 regla 2)."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    # El BEGIN midió offset_inicial=0; el artefacto crece ⇒ UNDECIDABLE.
    (storage / artefacto).write_bytes(b"crecido")
    efecto = f.efecto_residuo(effect_seq=0, offset_inicial=0, artefacto=artefacto)
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=testigo, efecto=efecto)
    assert aborto_limpio_permitido(u, storage) is False


def test_efecto_replayable_no_elegible(tmp_path: Path) -> None:
    """Un efecto REPLAYABLE bloquea el clean (cláusula 3-bis), aunque esté NOT_APPLIED."""
    storage = _crear_campaña(tmp_path)
    testigo = _testigo_del_disco(storage, "TOOL")
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    efecto = f.efecto_append(
        effect_seq=0, bytes_canonicos=b'{"x":1}\n', offset_inicial=0, artefacto=artefacto
    )
    # El artefacto real está vacío (no se ejecutó): `NOT_APPLIED`.
    efecto.estado = "NOT_APPLIED"
    u = _u_con_testigo(tipo_unidad="TOOL", testigo=testigo, efecto=efecto)
    assert aborto_limpio_permitido(u, storage) is False


# --------------------------------------------------------------------------- #
# Error durable al borrar el pending: NO se declara clean success
# --------------------------------------------------------------------------- #


def test_clean_abort_propaga_fallo_de_fsync_dir(tmp_path: Path) -> None:
    """Si el `fsync(dir)` del unlink falla, el clean NO se declara resuelto (NK14/NK13)."""
    from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
    from dm_agent.estado.coordinador import CoordinadorUnidad, Llamador
    from tests._r1_05_harness.faults import FalloInyectado, fallar_en

    storage = _crear_campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    co.begin_unidad(
        "TOOL",
        sesion_predecesora_id=SID,
        sesion_objetivo_id=SID,
        llamador=Llamador.EXTERNO,
    )
    u = co.leer_unidad()
    # El primer `os.fsync` es el del directorio (tras el unlink del pending).
    with (
        fallar_en("fsync", ocurrencia=1, excepcion=FalloInyectado),
        pytest.raises(FalloInyectado),
    ):
        co.clean_abort(u)
    # La operación NO se declaró exitosa: el fallo de durabilidad se propaga (fail-closed).
    assert not (storage / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE).exists()
