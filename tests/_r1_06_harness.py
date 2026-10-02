"""Helpers de test de R1-06 W0: fixtures legacy **sanitizadas** sobre `tmp_path`.

Empieza por ``_``, así que pytest no lo recolecta: son helpers, no tests. No toca
``./storage`` real: todo vive bajo el ``tmp_path`` que el test pasa. Las campañas
que construye son legacy de verdad (sin ``meta.json`` y sin ``M``) para poder
probar el backup **antes** de cualquier mutación (W2).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

SUBDIR_CAMPANAS = "campañas"


def sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def sha256_fichero(ruta: Path) -> str:
    return sha256_bytes(Path(ruta).read_bytes())


def inventario_ficheros(raiz: Path) -> list[tuple[str, int, str]]:
    """`(relative_path, size, sha256)` ordenado, sin `mtime`."""
    raiz = Path(raiz)
    filas: list[tuple[str, int, str]] = []
    for ruta in sorted(p for p in raiz.rglob("*") if p.is_file()):
        filas.append((ruta.relative_to(raiz).as_posix(), ruta.stat().st_size, sha256_fichero(ruta)))
    return filas


def _escribir_jsonl(ruta: Path, registros: list[dict]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in registros), encoding="utf-8"
    )


def crear_campana_legacy(
    raiz_storage: Path,
    campaign_id: str = "campana_legacy",
    *,
    con_eventos: bool = True,
    con_narrativa: bool = True,
    con_fichas: bool = True,
    con_combates: bool = True,
) -> Path:
    """Crea `raiz_storage/campañas/<id>/` legacy (sin `meta.json`, sin `M`)."""
    campana = Path(raiz_storage) / SUBDIR_CAMPANAS / campaign_id
    campana.mkdir(parents=True, exist_ok=True)
    if con_eventos:
        _escribir_jsonl(
            campana / "eventos.jsonl",
            [
                {
                    "id": "evt_1",
                    "timestamp": "2026-06-20T17:25:08+00:00",
                    "tipo": "combate_iniciado",
                    "datos": {"campaña_id": campaign_id, "combate_id": "combate_1"},
                    "version_schema": 1,
                }
            ],
        )
    if con_narrativa:
        _escribir_jsonl(
            campana / "narrativa" / "entradas.jsonl",
            [
                {
                    "id": "narr_1",
                    "timestamp": "2026-06-23T06:55:33+00:00",
                    "campaña_id": campaign_id,
                    "tipo": "nota",
                    "contenido": "entrada sintetica",
                    "version_schema": 1,
                }
            ],
        )
    if con_fichas:
        ficha = campana / "fichas" / "tyr.json"
        ficha.parent.mkdir(parents=True, exist_ok=True)
        ficha.write_text(
            json.dumps({"id": "tyr", "nombre": "Tyr", "version_schema": 1}), encoding="utf-8"
        )
    if con_combates:
        combate = campana / "combates" / "activo.json"
        combate.parent.mkdir(parents=True, exist_ok=True)
        combate.write_text(json.dumps({"id": "combate_1", "version_schema": 1}), encoding="utf-8")
    return campana


def crear_storage_multicampaign(
    raiz_storage: Path, ids: tuple[str, ...] = ("campana_a", "campana_b")
) -> dict[str, Path]:
    """Crea varias campañas legacy y devuelve `{id: ruta}`."""
    return {cid: crear_campana_legacy(raiz_storage, cid) for cid in ids}


def mutar_fichero(ruta: Path, sufijo: bytes = b"\n# mutado\n") -> None:
    """Añade bytes a un fichero del source (para TOCTOU/tampering)."""
    ruta = Path(ruta)
    with ruta.open("ab") as f:
        f.write(sufijo)


def crear_symlink_escape(raiz_storage: Path, campaign_id: str = "campana_link") -> Path:
    """Campaña cuyo contenido apunta fuera (symlink), para path-safety."""
    campana = Path(raiz_storage) / SUBDIR_CAMPANAS / campaign_id
    campana.mkdir(parents=True, exist_ok=True)
    externo = Path(raiz_storage) / "fuera.txt"
    externo.write_text("fuera\n", encoding="utf-8")
    (campana / "enlace.txt").symlink_to(externo)
    return campana
