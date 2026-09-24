"""Tests de la clasificación de storage para bootstrap (NK12.3).

Cubren `clase_sesion` (S0-S5), `es_storage_nuevo_bootstrapeable` (P1-P8/P6′) y
`CONTRATO_DE_DIRECTORIOS`. El predicado es **por campaña objetivo** (§§A43/A50):
una sesión de otra campaña no bloquea; la de esta campaña, la sin cabecera y la
`INDETERMINADA` sí bloquean. Todo bajo `tmp_path`.
"""

from __future__ import annotations

import json
from pathlib import Path

from dm_agent.estado.clasificacion_storage import (
    CONTRATO_DE_DIRECTORIOS,
    campaña_de_apertura,
    clase_sesion,
    es_storage_nuevo_bootstrapeable,
)

CAMPAÑA = "campana_test"


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def _campaña(raiz: Path, campaña_id: str = CAMPAÑA, *, con_meta: bool = True) -> Path:
    dir_campaña = raiz / "campañas" / campaña_id
    (dir_campaña / "fichas").mkdir(parents=True, exist_ok=True)
    if con_meta:
        (dir_campaña / "meta.json").write_text(
            json.dumps({"id": campaña_id, "nombre": "Test", "version_schema": 1}),
            encoding="utf-8",
        )
    return dir_campaña


def _sesion(raiz: Path, sid: str, datos: bytes) -> Path:
    dir_sesiones = raiz / "sesiones"
    dir_sesiones.mkdir(parents=True, exist_ok=True)
    ruta = dir_sesiones / f"{sid}.jsonl"
    ruta.write_bytes(datos)
    return ruta


def _cabecera(campaña_id: str) -> bytes:
    return (
        json.dumps(
            {"tipo": "sesion", "campaña_id": campaña_id, "timestamp": "t"},
            ensure_ascii=False,
        )
        + "\n"
    ).encode("utf-8")


# --------------------------------------------------------------------------- #
# Contrato de directorios
# --------------------------------------------------------------------------- #


def test_contrato_de_directorios_es_la_constante_unica() -> None:
    """El contrato incluye los directorios reales del layout (NK12.3)."""
    dirs = {fila.dir_rel for fila in CONTRATO_DE_DIRECTORIOS}
    assert {"fichas", "combates", "snapshots", "entidades", "aventuras", "narrativa", ""} <= dirs


# --------------------------------------------------------------------------- #
# clase_sesion S0-S5
# --------------------------------------------------------------------------- #


def test_clase_sesion_s0_inexistente(tmp_path: Path) -> None:
    """S0: sesión inexistente ⇒ `SIN_HISTORIA`."""
    assert clase_sesion(tmp_path, "no-existe") == "SIN_HISTORIA"


def test_clase_sesion_s1_vacia(tmp_path: Path) -> None:
    """S1: existe con 0 bytes ⇒ `SIN_HISTORIA`."""
    _sesion(tmp_path, "s1", b"")
    assert clase_sesion(tmp_path, "s1") == "SIN_HISTORIA"


def test_clase_sesion_s2_cabecera_esta_campaña(tmp_path: Path) -> None:
    """S2: cabecera válida de esta campaña ⇒ `HISTORIA`."""
    _sesion(tmp_path, "s2", _cabecera(CAMPAÑA))
    assert clase_sesion(tmp_path, "s2") == "HISTORIA"
    assert campaña_de_apertura(tmp_path, "s2") == CAMPAÑA


def test_clase_sesion_s2_cabecera_otra_campaña(tmp_path: Path) -> None:
    """S2: cabecera válida de OTRA campaña ⇒ `HISTORIA`."""
    _sesion(tmp_path, "s2b", _cabecera("otra"))
    assert clase_sesion(tmp_path, "s2b") == "HISTORIA"
    assert campaña_de_apertura(tmp_path, "s2b") == "otra"


def test_clase_sesion_s3_historica_sin_cabecera(tmp_path: Path) -> None:
    """S3: primera línea no-`sesion` con sesión no vacía ⇒ `HISTORIA`."""
    _sesion(tmp_path, "s3", b'{"tipo":"user","content":"hola"}\n')
    assert clase_sesion(tmp_path, "s3") == "HISTORIA"
    assert campaña_de_apertura(tmp_path, "s3") is None


def test_clase_sesion_s4_truncada(tmp_path: Path) -> None:
    """S4: primera línea truncada (sin `\\n`) ⇒ `INDETERMINADA`."""
    _sesion(tmp_path, "s4", b'{"tipo":"sesion"')
    assert clase_sesion(tmp_path, "s4") == "INDETERMINADA"


def test_clase_sesion_s4_no_utf8(tmp_path: Path) -> None:
    """S4: primera línea no-UTF-8 ⇒ `INDETERMINADA`."""
    _sesion(tmp_path, "s4b", b'{"tipo":"user","content":"\xff"}\n')
    assert clase_sesion(tmp_path, "s4b") == "INDETERMINADA"


def test_clase_sesion_s4_no_json(tmp_path: Path) -> None:
    """S4: primera línea completa que no es JSON ⇒ `INDETERMINADA`."""
    _sesion(tmp_path, "s4c", b"no json\n")
    assert clase_sesion(tmp_path, "s4c") == "INDETERMINADA"


def test_clase_sesion_s4_cabecera_sin_campaña(tmp_path: Path) -> None:
    """S4: cabecera `tipo=="sesion"` sin `campaña_id` válido ⇒ `INDETERMINADA`."""
    _sesion(tmp_path, "s4d", b'{"tipo":"sesion","timestamp":"t"}\n')
    assert clase_sesion(tmp_path, "s4d") == "INDETERMINADA"


# --------------------------------------------------------------------------- #
# es_storage_nuevo_bootstrapeable P1-P8
# --------------------------------------------------------------------------- #


def test_storage_nuevo_verdadero(tmp_path: Path) -> None:
    """Campaña registrada sin estado previo ⇒ clase A (bootstrap legal)."""
    _campaña(tmp_path)
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is True


def test_p1_m_existente_bloquea(tmp_path: Path) -> None:
    """P1: `M` existente ⇒ `False`."""
    dir_campaña = _campaña(tmp_path)
    (dir_campaña / "estado_partida.json").write_bytes(b"{}")
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p2_turno_pendiente_bloquea(tmp_path: Path) -> None:
    """P2: `turno_pendiente.json` existente ⇒ `False`."""
    dir_campaña = _campaña(tmp_path)
    (dir_campaña / "turno_pendiente.json").write_bytes(b"{}")
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p3_transicion_pendiente_bloquea(tmp_path: Path) -> None:
    """P3: `transicion_pendiente.json` existente ⇒ `False`."""
    dir_campaña = _campaña(tmp_path)
    (dir_campaña / "transicion_pendiente.json").write_bytes(b"{}")
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p4_e_con_bytes_bloquea(tmp_path: Path) -> None:
    """P4: `E` con bytes ⇒ `False`; `E` con 0 bytes ⇒ no bloquea."""
    dir_campaña = _campaña(tmp_path)
    (dir_campaña / "eventos.jsonl").write_bytes(b'{"id":"ev"}\n')
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False
    (dir_campaña / "eventos.jsonl").write_bytes(b"")
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is True


def test_p5_n_con_bytes_bloquea(tmp_path: Path) -> None:
    """P5: `N` con bytes ⇒ `False`."""
    dir_campaña = _campaña(tmp_path)
    narrativa = dir_campaña / "narrativa"
    narrativa.mkdir(parents=True, exist_ok=True)
    (narrativa / "entradas.jsonl").write_bytes(b'{"id":"n"}\n')
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p6_sesion_de_otra_campaña_no_bloquea(tmp_path: Path) -> None:
    """P6′: una sesión `HISTORIA` de OTRA campaña NO bloquea el bootstrap (A43/A50)."""
    _campaña(tmp_path)
    _sesion(tmp_path, "ajena", _cabecera("otra_campaña"))
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is True


def test_p6_sesion_de_esta_campaña_bloquea(tmp_path: Path) -> None:
    """P6′: una sesión `HISTORIA` de ESTA campaña bloquea."""
    _campaña(tmp_path)
    _sesion(tmp_path, "propia", _cabecera(CAMPAÑA))
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p6_sesion_historica_sin_cabecera_bloquea(tmp_path: Path) -> None:
    """P6′: una sesión `HISTORIA` sin cabecera (campaña no demostrable) bloquea."""
    _campaña(tmp_path)
    _sesion(tmp_path, "historica", b'{"tipo":"user","content":"x"}\n')
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p6_sesion_indeterminada_bloquea(tmp_path: Path) -> None:
    """P6′: una sesión `INDETERMINADA` bloquea (fail-closed)."""
    _campaña(tmp_path)
    _sesion(tmp_path, "rota", b'{"tipo":"sesion"')
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p6_sesion_vacia_no_bloquea(tmp_path: Path) -> None:
    """P6′: una sesión `SIN_HISTORIA` (0 bytes) no bloquea."""
    _campaña(tmp_path)
    _sesion(tmp_path, "vacia", b"")
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is True


def test_p7_artefacto_autoritativo_bloquea(tmp_path: Path) -> None:
    """P7: cualquier entrada autoritativa bloquea (p. ej. una ficha)."""
    dir_campaña = _campaña(tmp_path)
    (dir_campaña / "fichas" / "tyr.json").write_bytes(b"{}")
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p7_ficha_vacia_bloquea(tmp_path: Path) -> None:
    """P7: `fichas/<id>.json` de 0 bytes es autoritativo por presencia ⇒ bloquea."""
    dir_campaña = _campaña(tmp_path)
    (dir_campaña / "fichas" / "tyr.json").write_bytes(b"")
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p7_agregado_vacio_no_bloquea(tmp_path: Path) -> None:
    """P7: `entidades/pnj.json == []` es la forma válida vacía ⇒ no bloquea."""
    dir_campaña = _campaña(tmp_path)
    entidades = dir_campaña / "entidades"
    entidades.mkdir(parents=True, exist_ok=True)
    (entidades / "pnj.json").write_bytes(b"[]")
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is True


def test_p7_agregado_malformado_bloquea(tmp_path: Path) -> None:
    """P7: `entidades/pnj.json == {}` no es la forma vacía ⇒ bloquea."""
    dir_campaña = _campaña(tmp_path)
    entidades = dir_campaña / "entidades"
    entidades.mkdir(parents=True, exist_ok=True)
    (entidades / "pnj.json").write_bytes(b"{}")
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p7_directorio_vacio_no_bloquea(tmp_path: Path) -> None:
    """P7: un directorio sin entradas es estructural ⇒ no bloquea."""
    _campaña(tmp_path)  # crea `fichas/` vacío
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is True


def test_p8_meta_ausente_bloquea(tmp_path: Path) -> None:
    """P8: campaña no registrada (sin `meta.json`) ⇒ `False`."""
    _campaña(tmp_path, con_meta=False)
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p8_meta_invalido_bloquea(tmp_path: Path) -> None:
    """P8: `meta.json` inválido (sin `nombre`) ⇒ `False`."""
    dir_campaña = _campaña(tmp_path)
    (dir_campaña / "meta.json").write_text(
        json.dumps({"id": CAMPAÑA, "version_schema": 1}), encoding="utf-8"
    )
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_p8_meta_de_otra_campaña_bloquea(tmp_path: Path) -> None:
    """P8: `meta.json` con `id` distinto al directorio ⇒ `False`."""
    dir_campaña = _campaña(tmp_path)
    (dir_campaña / "meta.json").write_text(
        json.dumps({"id": "otra", "nombre": "X", "version_schema": 1}), encoding="utf-8"
    )
    assert es_storage_nuevo_bootstrapeable(tmp_path, CAMPAÑA) is False


def test_bootstrap_por_campaña_con_otra_campaña_presente(tmp_path: Path) -> None:
    """A43/A50: bootstrap de B con estado de A presente es legal."""
    _campaña(tmp_path, "A")
    dir_a = tmp_path / "campañas" / "A"
    (dir_a / "fichas" / "pj.json").write_bytes(b"{}")
    _campaña(tmp_path, "B")
    assert es_storage_nuevo_bootstrapeable(tmp_path, "B") is True
    assert es_storage_nuevo_bootstrapeable(tmp_path, "A") is False
