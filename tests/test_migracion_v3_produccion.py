"""R2 W6 — M1.12 producción: `migrar_campaña_legacy` deriva `capitulo_id` de un `M` v2.

Usa la **ruta productiva real** (`migrar_campaña_legacy`), no `002.migrar_archivo`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from dm_agent.estado import migracion as mig
from dm_agent.estado import migracion_deteccion as md
from dm_agent.estado.gestor import GestorEstado
from tests import _r1_06_harness as h
from tests._escena_runtime_w5 import montar_guion_estructurado

_C = "campana_test"


def _campana_adoptada(tmp_path: Path) -> None:
    """Campaña legacy adoptada por R1-06 (meta + journal DONE), sin `M`."""
    h.crear_campana_legacy(tmp_path, _C)
    mig.migrar_campaña_legacy(tmp_path, _C)


def _m_v2_current(tmp_path: Path, escena: str) -> dict[str, Any]:
    """`M` v2 current-shaped mínimo (una frontera no nula) con escena."""
    return {
        "id": "m1",
        "campaña_id": _C,
        "personaje_activo_id": None,
        "fase_actual": "exploracion",
        "escena_actual": escena,
        "turno": 0,
        "sesion_id": None,
        "sesion_bytes_confirmados": None,
        "sesion_prefix_sha256": None,
        "evento_confirmado_id": None,
        "eventos_byte_offset": None,
        "eventos_prefix_sha256": None,
        "narrativa_bytes_confirmados": 0,
        "narrativa_prefix_sha256": hashlib.sha256(b"").hexdigest(),
        "version_schema": 2,
    }


def _escribir_m(tmp_path: Path, payload: dict[str, Any]) -> Path:
    ruta = tmp_path / "campañas" / _C / "estado_partida.json"
    ruta.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta


def _leer_m(tmp_path: Path) -> dict[str, Any]:
    return json.loads((tmp_path / "campañas" / _C / "estado_partida.json").read_text())


def test_m112_produccion_deriva_capitulo(tmp_path: Path) -> None:
    """M1.12: v2 current + guion autoritativo inequívoco ⇒ v3 current con capítulo."""
    _campana_adoptada(tmp_path)
    montar_guion_estructurado(tmp_path, _C, ["sotano", "otra"], aventura_id="av-test")
    _escribir_m(tmp_path, _m_v2_current(tmp_path, "sotano"))
    assert md.diagnosticar_storage(tmp_path, _C).version_m == 2

    resultado = mig.migrar_campaña_legacy(tmp_path, _C)

    assert resultado.ya_registrada is True
    out = _leer_m(tmp_path)
    assert out["version_schema"] == 3
    assert out["escena_actual"] == "sotano"
    assert out["capitulo_id"] == "cap:test"
    # capítulo derivado del guion autoritativo, no fabricado
    assert out["turno"] == 0


def test_m112_produccion_escena_desconocida_sin_fabricar(tmp_path: Path) -> None:
    """Escena ausente del guion ⇒ `capitulo_id=""` (UNKNOWN), sin fabricar."""
    _campana_adoptada(tmp_path)
    montar_guion_estructurado(tmp_path, _C, ["sotano"], aventura_id="av-test")
    _escribir_m(tmp_path, _m_v2_current(tmp_path, "escena_fantasma"))

    mig.migrar_campaña_legacy(tmp_path, _C)

    out = _leer_m(tmp_path)
    assert out["version_schema"] == 3
    assert out["escena_actual"] == "escena_fantasma"
    assert out["capitulo_id"] == ""


def _montar_aventura_inactiva(tmp_path: Path) -> None:
    """Aventura NO activa con guion que contiene `sotano` en `cap:ajeno`."""
    from dm_agent.esquemas.aventura import Aventura, AventuraEstado
    from dm_agent.esquemas.guion import Capitulo, Escena, GuionAventura
    from dm_agent.estado.gestor import texto_aventura_persistido

    gestor = GestorEstado(tmp_path)
    av = Aventura(id="av-ajena", campaña_id=_C, nombre="Ajena", estado=AventuraEstado.BORRADOR)
    gestor.escribir_meta_aventura_por_texto(_C, "av-ajena", texto_aventura_persistido(av))
    guion = GuionAventura(
        aventura_id="av-ajena",
        campaña_id=_C,
        titulo="Ajena",
        capitulo_inicial_id="cap:ajeno",
        capitulos=[
            Capitulo(
                id="cap:ajeno",
                titulo="Ajeno",
                orden=0,
                resumen="r",
                escenas=[Escena(id="sotano", titulo="S", orden=0, descripcion="d")],
            )
        ],
    )
    gestor.escribir_guion_por_texto(_C, "av-ajena", guion.model_dump_json(indent=2))


def test_m112_produccion_guion_ajeno_no_deriva(tmp_path: Path) -> None:
    """Un guion ajeno (aventura NO activa) no aporta capítulo; solo la activa autorizada."""
    _campana_adoptada(tmp_path)
    _montar_aventura_inactiva(tmp_path)
    _escribir_m(tmp_path, _m_v2_current(tmp_path, "sotano"))

    mig.migrar_campaña_legacy(tmp_path, _C)

    out = _leer_m(tmp_path)
    assert out["version_schema"] == 3
    assert out["capitulo_id"] == ""


def test_m112_gestor_carga_v3(tmp_path: Path) -> None:
    """Tras la migración productiva el `M` es cargable como v3 por el GestorEstado."""
    _campana_adoptada(tmp_path)
    montar_guion_estructurado(tmp_path, _C, ["sotano"], aventura_id="av-test")
    _escribir_m(tmp_path, _m_v2_current(tmp_path, "sotano"))

    mig.migrar_campaña_legacy(tmp_path, _C)

    m = GestorEstado(tmp_path).cargar_estado_partida(_C)
    assert m.version_schema == 3 and m.capitulo_id == "cap:test"
