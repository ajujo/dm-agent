"""E2E R1-06 W7 — migración administrativa → arranque, aislamiento y `--todas`.

Suite E2E de producto de la wave W7. Ejercita el **camino real** (`cli.main` /
`migrar_campaña_legacy` / `arranque.arrancar`) sobre fixtures `tmp_path`; nunca toca
``./storage`` real. Cubre las filas E2E del PLAN R1-06 §8-W7 que no tenían una prueba de
producto E2E explícita y cierra E-MLEG/E-M5 por el camino del owner W2/W5 (commit
``038c186``).

Invariantes load-bearing verificados aquí:

- L3 ⇒ `meta.json` adoptado + **sin** `M` (all-or-nothing §5.7; W7-A1=B).
- `M` v1 legacy ⇒ v2 de forma (`FORMA_V2_NULL`); admisión posterior `RECOVERY_REQUIRED`.
- El arranque se mantiene **read-only** y fail-closed cuando no hay historia demostrable.
- Migrar A no toca B/C; `--todas` sólo alcanza `{L3,L4,L5}`.
- `U` pendiente precede a toda migración (0 mutación).

Autoridad: PLAN §5.7/§7.1/§8-W7; W7-CONTRACT; LEGACY-MATRIX; W7-A1=B; W7-F1.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from dm_agent import cli
from dm_agent.estado import migracion as mig
from dm_agent.estado.clasificacion_storage import SUBDIR_CAMPAÑAS
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    bootstrap_clase_a,
)
from dm_agent.nucleo import arranque
from tests import _r1_06_harness as h

TS = "2026-01-01T00:00:00+00:00"
_CAMPOS_FRONTERA = (
    "sesion_bytes_confirmados",
    "sesion_prefix_sha256",
    "evento_confirmado_id",
    "eventos_byte_offset",
    "eventos_prefix_sha256",
    "narrativa_bytes_confirmados",
    "narrativa_prefix_sha256",
)


# -- helpers ---------------------------------------------------------------- #


def _sha(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _firma(raiz: Path) -> list[tuple[str, int, str]]:
    return [
        (p.relative_to(raiz).as_posix(), p.stat().st_size, _sha(p))
        for p in sorted(raiz.rglob("*"))
        if p.is_file()
    ]


def _meta_valida(raiz: Path, cid: str) -> None:
    dir_c = raiz / SUBDIR_CAMPAÑAS / cid
    dir_c.mkdir(parents=True, exist_ok=True)
    (dir_c / "meta.json").write_text(json.dumps({"id": cid, "nombre": cid}), encoding="utf-8")


def _bootstrap_corriente(raiz: Path, cid: str) -> str:
    """Campaña CURRENT válida (clase A bootstrapeada)."""
    _meta_valida(raiz, cid)
    co = CoordinadorUnidad(raiz, cid, ejecutor_replay=EjecutorReplayReal(raiz, cid))
    return bootstrap_clase_a(co, timestamp=TS).sesion_id


def _m_v1(cid: str) -> dict[str, Any]:
    return {
        "id": "M-1",
        "campaña_id": cid,
        "personaje_activo_id": "tyr",
        "fase_actual": "social",
        "escena_actual": "esc-3",
        "turno": 5,
        "sesion_id": "ses-9",
        "version_schema": 1,
    }


def _escribir_m(raiz: Path, cid: str, payload: dict[str, Any]) -> Path:
    ruta = raiz / SUBDIR_CAMPAÑAS / cid / "estado_partida.json"
    ruta.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return ruta


def _leer_m(raiz: Path, cid: str) -> dict[str, Any]:
    return json.loads((raiz / SUBDIR_CAMPAÑAS / cid / "estado_partida.json").read_text())


# -- E-L3 / W7-A1=B: registro sin fabricar M -------------------------------- #


def test_e2e_l3_admin_migration_then_startup_fail_closed(tmp_path: Path) -> None:
    """E-L3: L3 → `migrar-storage` registra `meta` (0 eventos) y **no** fabrica `M`.

    Tras migrar, el arranque real (`arrancar`) sigue fail-closed y no muta: la historia
    load-bearing es UNKNOWN ⇒ no hay `M` publicable (PLAN §5.7 / W7-A1=B).
    """
    dir_c = h.crear_campana_legacy(tmp_path, "l3r")
    eventos_antes = (dir_c / "eventos.jsonl").read_bytes()

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", "l3r"])

    assert codigo == 0
    assert (dir_c / "meta.json").is_file()
    assert not (dir_c / "estado_partida.json").exists()
    assert (dir_c / "eventos.jsonl").read_bytes() == eventos_antes  # C-1

    antes = _firma(tmp_path)
    with pytest.raises(arranque.ErrorArranque) as exc:
        arranque.arrancar(tmp_path, "l3r", reparar_r0_03=lambda: None)
    assert "migrar-storage" in str(exc.value) or "W5" in str(exc.value)
    assert not (dir_c / "estado_partida.json").exists()  # 0 fabricación
    assert _firma(tmp_path) == antes


# -- E-MLEG / migrate→start: M v1 becomes v2 form, still fail-closed --------- #


def test_e2e_mleg_admin_migration_then_startup_recovery_required(tmp_path: Path) -> None:
    """E-MLEG / migrate→start: `M` v1 → v2 (`FORMA_V2_NULL`) alcanzable por el CLI real.

    La admisión posterior del `M` v2 de forma es `RECOVERY_REQUIRED` y el arranque no muta:
    la forma v2 no afirma historia (W3-I1=A).
    """
    h.crear_campana_legacy(tmp_path, "l4r")
    _escribir_m(tmp_path, "l4r", _m_v1("l4r"))

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", "l4r"])

    assert codigo == 0
    m = _leer_m(tmp_path, "l4r")
    assert m["version_schema"] == 2
    assert all(m[campo] is None for campo in _CAMPOS_FRONTERA)
    assert mig.leer_journal(tmp_path, "l4r").fase is mig.FaseMigracion.DONE

    ruta_m = tmp_path / SUBDIR_CAMPAÑAS / "l4r" / "estado_partida.json"
    m_antes = ruta_m.read_bytes()
    adm = arranque.admitir_unidad(tmp_path, "l4r")
    rec = arranque.reconciliar_arranque(tmp_path, "l4r", adm)
    assert adm.estado is arranque.EstadoAdmision.RECOVERY_REQUIRED
    assert rec.estado is arranque.EstadoReconciliacion.RECOVERY_REQUIRED
    with pytest.raises(arranque.ErrorArranque):
        arranque.arrancar(tmp_path, "l4r", reparar_r0_03=lambda: None)
    assert ruta_m.read_bytes() == m_antes  # 0 rewrite


# -- aislamiento cross-campaña ---------------------------------------------- #


def test_e2e_migrate_a_keeps_current_b_and_l3_c(tmp_path: Path) -> None:
    """A (L4 transformable) migra; B (CURRENT) y C (L3) quedan byte-estables."""
    h.crear_campana_legacy(tmp_path, "a")
    _escribir_m(tmp_path, "a", _m_v1("a"))
    _bootstrap_corriente(tmp_path, "b")
    h.crear_campana_legacy(tmp_path, "c")

    b_firma = _firma(tmp_path / SUBDIR_CAMPAÑAS / "b")
    c_firma = _firma(tmp_path / SUBDIR_CAMPAÑAS / "c")

    resultado = mig.migrar_campaña_legacy(tmp_path, "a")

    assert resultado.ya_registrada is False
    assert _leer_m(tmp_path, "a")["version_schema"] == 2
    assert _firma(tmp_path / SUBDIR_CAMPAÑAS / "b") == b_firma  # B intacta
    assert _firma(tmp_path / SUBDIR_CAMPAÑAS / "c") == c_firma  # C intacta
    assert not (tmp_path / SUBDIR_CAMPAÑAS / "c" / "meta.json").exists()


# -- `--todas`: eligible set exacto y aislamiento --------------------------- #


def test_e2e_todas_l3_l4_isolates_current_and_corrupt(tmp_path: Path) -> None:
    """`--todas` alcanza `{L3,L4}` y deja CURRENT y CORRUPT sin tocar."""
    h.crear_campana_legacy(tmp_path, "a")  # L3
    h.crear_campana_legacy(tmp_path, "b")
    _escribir_m(tmp_path, "b", _m_v1("b"))  # L4
    _bootstrap_corriente(tmp_path, "cur")  # CURRENT
    dir_d = h.crear_campana_legacy(tmp_path, "d")  # CORRUPT
    (dir_d / "estado_partida.json").write_text("{ roto", encoding="utf-8")

    d_antes = (dir_d / "estado_partida.json").read_bytes()
    cur_firma = _firma(tmp_path / SUBDIR_CAMPAÑAS / "cur")

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--todas"])

    assert codigo == 0
    assert (tmp_path / SUBDIR_CAMPAÑAS / "a" / "meta.json").is_file()
    assert _leer_m(tmp_path, "b")["version_schema"] == 2
    assert _firma(tmp_path / SUBDIR_CAMPAÑAS / "cur") == cur_firma  # CURRENT intacta
    assert (dir_d / "estado_partida.json").read_bytes() == d_antes  # CORRUPT intacta
    assert not (dir_d / "meta.json").exists()


# -- pending U precede a la migración --------------------------------------- #


def test_e2e_pending_u_blocks_before_any_write(tmp_path: Path) -> None:
    """`U` pendiente ⇒ recovery R1-05 primero: 0 meta, 0 transform de `M`."""
    dir_c = h.crear_campana_legacy(tmp_path, "u4")
    ruta_m = _escribir_m(tmp_path, "u4", _m_v1("u4"))
    m_antes = ruta_m.read_bytes()
    (dir_c / "turno_pendiente.json").write_text("{}", encoding="utf-8")

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", "u4"])

    assert codigo == 2
    assert ruta_m.read_bytes() == m_antes
    assert not (dir_c / "meta.json").exists()


# -- target explícito ------------------------------------------------------- #


def test_e2e_explicit_target_migrates_only_that_campaign(tmp_path: Path) -> None:
    """`--campaña A` migra sólo A; una legacy B vecina queda intacta."""
    dir_a = h.crear_campana_legacy(tmp_path, "a")
    dir_b = h.crear_campana_legacy(tmp_path, "b")
    b_firma = _firma(dir_b)

    codigo = cli.main(["migrar-storage", "--storage", str(tmp_path), "--campaña", "a"])

    assert codigo == 0
    assert (dir_a / "meta.json").is_file()
    assert _firma(dir_b) == b_firma
    assert not (dir_b / "meta.json").exists()
