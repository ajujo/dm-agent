"""W8b — binding de campaña read-only (NK11.6, NK1.5-ter, I-CAMP).

Autoridad: kernel R1-05 NK11.6 (`U.campaña_id` es autoridad; mismatch ⇒
`RECHAZO_IDENTIDAD` pre-efecto; `sesion_id` ligada por relación durable; `aventura_id`
por pertenencia), PLAN §W8b (`tests/test_binding_campana.py`, §A7).

Todo el módulo es **read-only**: ninguna función crea campaña, crea sesión, repara,
hace backup ni muta el estado. Los rechazos dejan el árbol byte-idéntico.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from dm_agent.nucleo.binding_campana import (
    MOTIVO_RECHAZO_IDENTIDAD,
    aventura_ligada_a,
    campaña_autoridad,
    inyectar_campaña_id,
    retirar_campaña_id,
    sesion_ligada_a,
    validar_binding_de_despacho,
    validar_campaña_solicitada,
)
from dm_agent.persistencia.sesion import Sesion


def _crear_sesion(dir_sesiones: Path, sid: str, campaña_id: str | None) -> Path:
    Sesion.crear(dir_sesiones, id=sid, campaña_id=campaña_id)
    return dir_sesiones / f"{sid}.jsonl"


def _crear_aventura(raiz: Path, campaña_id: str, aventura_id: str) -> Path:
    ruta = raiz / "campañas" / campaña_id / "aventuras" / aventura_id / "meta.json"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("{}", encoding="utf-8")
    return ruta


def _snapshot(raiz: Path) -> dict[str, str]:
    """Inventario byte-a-byte (ruta → sha256) de todos los ficheros bajo `raiz`."""
    inventario: dict[str, str] = {}
    if not raiz.exists():
        return inventario
    for ruta in sorted(p for p in raiz.rglob("*") if p.is_file()):
        inventario[str(ruta.relative_to(raiz))] = hashlib.sha256(ruta.read_bytes()).hexdigest()
    return inventario


# --------------------------------------------------------------------------- #
# Autoridad y comparación de campaña
# --------------------------------------------------------------------------- #


def test_campana_autoridad() -> None:
    assert campaña_autoridad(None) is None
    assert campaña_autoridad(SimpleNamespace()) is None
    assert campaña_autoridad(SimpleNamespace(campaña_id="runtime")) == "runtime"
    assert campaña_autoridad(SimpleNamespace(campaña_id="")) is None
    # `tx` (dentro de unidad) manda sobre el runtime (NK11.6).
    ctx = SimpleNamespace(tx=SimpleNamespace(campaña_id="U"), campaña_id="runtime")
    assert campaña_autoridad(ctx) == "U"


def test_mismatch_campana_rechaza() -> None:
    rechazo = validar_campaña_solicitada("B", "A")
    assert rechazo.ok is False
    assert MOTIVO_RECHAZO_IDENTIDAD in rechazo.mensaje()
    assert validar_campaña_solicitada("A", "A").ok is True
    # Sin autoridad o sin campaña aportada no se afirma mismatch.
    assert validar_campaña_solicitada("B", None).ok is True
    assert validar_campaña_solicitada(None, "A").ok is True
    # Un id que no es cadena también rechaza (fail-closed).
    assert validar_campaña_solicitada(7, "A").ok is False


# --------------------------------------------------------------------------- #
# Sesión ligada por relación durable (NK1.5-ter regla 2)
# --------------------------------------------------------------------------- #


def test_sesion_ligada(tmp_path: Path) -> None:
    dir_sesiones = tmp_path / "sesiones"
    _crear_sesion(dir_sesiones, "s-a", "A")
    assert sesion_ligada_a("A", "s-a", dir_sesiones).ok is True
    rechazo = sesion_ligada_a("B", "s-a", dir_sesiones)
    assert rechazo.ok is False
    assert MOTIVO_RECHAZO_IDENTIDAD in rechazo.mensaje()


def test_sesion_ausente_o_sin_vinculo_rechaza(tmp_path: Path) -> None:
    dir_sesiones = tmp_path / "sesiones"
    _crear_sesion(dir_sesiones, "s-sin", None)  # sesión histórica sin cabecera
    assert sesion_ligada_a("A", "s-sin", dir_sesiones).ok is False
    assert sesion_ligada_a("A", "no-existe", dir_sesiones).ok is False
    # Un id vacío NO es sentinel de «sin sesión»: la pertenencia falla cerrado.
    assert sesion_ligada_a("A", "", dir_sesiones).ok is False


# --------------------------------------------------------------------------- #
# Aventura por pertenencia (NK11.6)
# --------------------------------------------------------------------------- #


def test_aventura_ligada(tmp_path: Path) -> None:
    _crear_aventura(tmp_path, "A", "av-1")
    assert aventura_ligada_a("A", "av-1", tmp_path).ok is True
    rechazo = aventura_ligada_a("B", "av-1", tmp_path)
    assert rechazo.ok is False
    assert aventura_ligada_a("A", "av-2", tmp_path).ok is False
    # Un id vacío NO es sentinel de «sin aventura»: la pertenencia falla cerrado.
    assert aventura_ligada_a("A", "", tmp_path).ok is False


# --------------------------------------------------------------------------- #
# Cross-campaña fail-closed
# --------------------------------------------------------------------------- #


def test_cross_campana_fail_closed(tmp_path: Path) -> None:
    dir_sesiones = tmp_path / "sesiones"
    _crear_sesion(dir_sesiones, "s-a", "A")
    _crear_sesion(dir_sesiones, "s-b", "B")
    _crear_aventura(tmp_path, "A", "av-a")
    assert sesion_ligada_a("A", "s-a", dir_sesiones).ok is True
    assert sesion_ligada_a("A", "s-b", dir_sesiones).ok is False
    assert aventura_ligada_a("A", "av-a", tmp_path).ok is True
    assert aventura_ligada_a("B", "av-a", tmp_path).ok is False


# --------------------------------------------------------------------------- #
# Binding de despacho
# --------------------------------------------------------------------------- #


def test_binding_de_despacho_campana(tmp_path: Path) -> None:
    ctx = SimpleNamespace(campaña_id="A")
    assert validar_binding_de_despacho({"campaña_id": "A"}, ctx).ok is True
    rechazo = validar_binding_de_despacho({"campaña_id": "B"}, ctx)
    assert rechazo.ok is False and MOTIVO_RECHAZO_IDENTIDAD in rechazo.mensaje()
    assert validar_binding_de_despacho({}, ctx).ok is True


def test_binding_de_despacho_sesion_y_aventura(tmp_path: Path) -> None:
    dir_sesiones = tmp_path / "sesiones"
    _crear_sesion(dir_sesiones, "s-a", "A")
    _crear_aventura(tmp_path, "A", "av-a")
    ctx = SimpleNamespace(campaña_id="A", dir_sesiones=dir_sesiones, raiz_storage=tmp_path)
    assert validar_binding_de_despacho({"sesion_id": "s-a"}, ctx).ok is True
    assert validar_binding_de_despacho({"sesion_id": "s-otra"}, ctx).ok is False
    assert validar_binding_de_despacho({"aventura_id": "av-a"}, ctx).ok is True
    assert validar_binding_de_despacho({"aventura_id": "av-otra"}, ctx).ok is False


def test_authority_missing_fail_closed() -> None:
    """C-W8B-02: sin autoridad, un claim de identidad o una exigencia ⇒ rechazo."""
    assert validar_binding_de_despacho({"campaña_id": "A"}, None).ok is False
    assert validar_binding_de_despacho({"sesion_id": "s"}, None).ok is False
    assert validar_binding_de_despacho({"aventura_id": "av"}, None).ok is False
    assert validar_binding_de_despacho({}, None, requiere_autoridad=True).ok is False
    # Sin claim ni exigencia, `ctx=None` no afirma mismatch (borde legacy).
    assert validar_binding_de_despacho({}, None).ok is True


def test_authority_registro_fallback() -> None:
    """El runtime del registro es autoridad de confianza cuando `ctx` no la aporta."""
    assert validar_binding_de_despacho({"campaña_id": "A"}, None, autoridad_registro="A").ok
    assert not validar_binding_de_despacho({"campaña_id": "B"}, None, autoridad_registro="A").ok


def test_aventura_traversal_absoluta_y_separadores(tmp_path: Path) -> None:
    """C-W8B-03: un id de aventura no canónico nunca demuestra pertenencia."""
    _crear_aventura(tmp_path, "A", "av-a")
    _crear_aventura(tmp_path, "B", "av-b")
    for malicioso in (
        "../../B/aventuras/av-b",
        "../av-a",
        "/etc",
        "a/b",
        ".",
        "..",
        "",
        "a\\b",
        "..\\av-a",
    ):
        assert aventura_ligada_a("A", malicioso, tmp_path).ok is False, malicioso
    # El id canónico local sí se acepta.
    assert aventura_ligada_a("A", "av-a", tmp_path).ok is True


def test_id_no_canonico_rechaza_aunque_el_path_literal_exista(tmp_path: Path) -> None:
    """La capa canónica se prueba aislada: un separador alternativo con dir real falla.

    Se crea `campañas/A/aventuras/a\\b/meta.json` (en POSIX un nombre literal). Si la
    validación canónica no rechazara `a\\b`, la comprobación de existencia lo aceptaría:
    el test detecta la retirada de esa capa (no pasa por casualidad por ausencia).
    """
    literal = tmp_path / "campañas" / "A" / "aventuras" / "a\\b"
    literal.mkdir(parents=True)
    (literal / "meta.json").write_text("{}", encoding="utf-8")
    assert literal.is_dir()  # el path literal existe de verdad
    assert aventura_ligada_a("A", "a\\b", tmp_path).ok is False


def test_sesion_traversal_rechazado(tmp_path: Path) -> None:
    dir_sesiones = tmp_path / "sesiones"
    _crear_sesion(dir_sesiones, "s-a", "A")
    for malicioso in ("../s-a", "/etc/passwd", "a/b", ".", "", "a\\b", "..\\s-a"):
        assert sesion_ligada_a("A", malicioso, dir_sesiones).ok is False, malicioso
    assert sesion_ligada_a("A", "s-a", dir_sesiones).ok is True


def test_aventura_symlink_escape_rechazado(tmp_path: Path) -> None:
    _crear_aventura(tmp_path, "B", "av-b")
    base_a = tmp_path / "campañas" / "A" / "aventuras"
    base_a.mkdir(parents=True, exist_ok=True)
    (base_a / "av-link").symlink_to(tmp_path / "campañas" / "B" / "aventuras" / "av-b")
    # El id es un nombre simple pero resuelve fuera de la campaña A ⇒ fail-closed.
    assert aventura_ligada_a("A", "av-link", tmp_path).ok is False


# --------------------------------------------------------------------------- #
# Inyección / retirada puras
# --------------------------------------------------------------------------- #


def test_inyectar_retirar_puros() -> None:
    original = {"campaña_id": "llamador", "x": 1}
    retirado = retirar_campaña_id(original)
    assert retirado == {"x": 1}
    assert original == {"campaña_id": "llamador", "x": 1}  # no muta
    inyectado = inyectar_campaña_id(retirado, "autoridad")
    assert inyectado == {"x": 1, "campaña_id": "autoridad"}
    assert retirado == {"x": 1}  # no muta


# --------------------------------------------------------------------------- #
# Read-only
# --------------------------------------------------------------------------- #


def test_binding_es_read_only(tmp_path: Path) -> None:
    dir_sesiones = tmp_path / "sesiones"
    _crear_sesion(dir_sesiones, "s-a", "A")
    _crear_aventura(tmp_path, "A", "av-a")
    antes = _snapshot(tmp_path)
    # Casos válidos e inválidos: ninguno puede escribir ni crear nada.
    validar_campaña_solicitada("B", "A")
    sesion_ligada_a("A", "s-a", dir_sesiones)
    sesion_ligada_a("B", "s-a", dir_sesiones)
    sesion_ligada_a("A", "no-existe", dir_sesiones)
    aventura_ligada_a("A", "av-a", tmp_path)
    aventura_ligada_a("B", "av-a", tmp_path)
    validar_binding_de_despacho(
        {"campaña_id": "B", "sesion_id": "no-existe", "aventura_id": "av-no"},
        SimpleNamespace(campaña_id="A", dir_sesiones=dir_sesiones, raiz_storage=tmp_path),
    )
    # C-W8B-02/03: autoridad ausente y traversal tampoco escriben.
    validar_binding_de_despacho({"campaña_id": "A"}, None)
    validar_binding_de_despacho({}, None, requiere_autoridad=True)
    sesion_ligada_a("A", "../s-a", dir_sesiones)
    aventura_ligada_a("A", "../../B/aventuras/av-b", tmp_path)
    assert _snapshot(tmp_path) == antes


def test_binding_no_usa_primitivas_de_escritura(tmp_path: Path, monkeypatch: Any) -> None:
    dir_sesiones = tmp_path / "sesiones"
    _crear_sesion(dir_sesiones, "s-a", "A")
    llamadas: list[str] = []

    def _prohibido(nombre: str) -> Any:
        def _fallar(*_a: Any, **_k: Any) -> Any:
            llamadas.append(nombre)
            raise AssertionError(f"el binding usó una primitiva de escritura: {nombre}")

        return _fallar

    monkeypatch.setattr(Path, "write_text", _prohibido("Path.write_text"))
    monkeypatch.setattr(Path, "write_bytes", _prohibido("Path.write_bytes"))
    monkeypatch.setattr(Path, "mkdir", _prohibido("Path.mkdir"))
    monkeypatch.setattr(Path, "unlink", _prohibido("Path.unlink"))
    monkeypatch.setattr(os, "replace", _prohibido("os.replace"))
    monkeypatch.setattr(os, "rename", _prohibido("os.rename"))
    monkeypatch.setattr(os, "link", _prohibido("os.link"))
    monkeypatch.setattr(os, "symlink", _prohibido("os.symlink"))

    assert sesion_ligada_a("A", "s-a", dir_sesiones).ok is True
    assert sesion_ligada_a("B", "s-a", dir_sesiones).ok is False
    assert sesion_ligada_a("A", "../s-a", dir_sesiones).ok is False
    assert aventura_ligada_a("A", "av-a", tmp_path).ok is False
    assert aventura_ligada_a("A", "../../B/aventuras/av-b", tmp_path).ok is False
    assert llamadas == []
