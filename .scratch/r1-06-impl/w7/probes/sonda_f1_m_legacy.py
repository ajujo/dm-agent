"""Sonda W7-F1: ¿es alcanzable el transform M v1→v2 por el camino productivo?

Read-only fuera del repo real: todo bajo un TemporaryDirectory. Demuestra:
1. `migrar-storage --campaña` sobre un `L4` (M v1, sin meta) ⇒ rc 2, M queda v1.
2. `migrar-storage --campaña` sobre un `L4` (M v1, con meta) ⇒ rc 0 no-op, M queda v1.
3. `_resolver_m` con journal no-DONE y M v1 físico ⇒ M queda v1 (rama transform muerta).
4. El primitivo W3 `transformar_estado_legacy` sí publica v2.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from tests import _r1_06_harness as h
from dm_agent import cli
from dm_agent.estado import migracion as mig
from dm_agent.estado import migracion_transforms as mt
from dm_agent.estado.backup import leer_manifest_backup, ruta_backup
from dm_agent.estado.migracion_deteccion import diagnosticar_storage


def _m_v1(cid: str) -> dict:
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


def main() -> None:
    # Caso 1: L4 sin meta.
    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td)
        d = h.crear_campana_legacy(raiz, "cx")
        (d / "estado_partida.json").write_text(json.dumps(_m_v1("cx")), encoding="utf-8")
        clase = diagnosticar_storage(raiz, "cx").clase
        rc = cli.main(["migrar-storage", "--storage", str(raiz), "--campaña", "cx"])
        v = json.loads((d / "estado_partida.json").read_text())["version_schema"]
        print(f"caso1 L4-sin-meta: clase={clase} rc={rc} M.version={v}")

    # Caso 2: L4 con meta (migrada antes).
    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td)
        d = h.crear_campana_legacy(raiz, "cx")
        mig.migrar_campaña_legacy(raiz, "cx")
        (d / "estado_partida.json").write_text(json.dumps(_m_v1("cx")), encoding="utf-8")
        clase = diagnosticar_storage(raiz, "cx").clase
        rc = cli.main(["migrar-storage", "--storage", str(raiz), "--campaña", "cx"])
        v = json.loads((d / "estado_partida.json").read_text())["version_schema"]
        print(f"caso2 L4-con-meta: clase={clase} rc={rc} M.version={v}")

    # Caso 3: journal no-DONE + M v1 físico ⇒ resume, pero M queda v1.
    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td)
        d = h.crear_campana_legacy(raiz, "cx")
        mig.migrar_campaña_legacy(raiz, "cx")
        from dm_agent.esquemas.migracion import FaseMigracion

        j = mig.leer_journal(raiz, "cx")
        mig.escribir_journal(
            raiz, "cx", j.model_copy(update={"fase": FaseMigracion.RECONCILIANDO})
        )
        (d / "estado_partida.json").write_text(json.dumps(_m_v1("cx")), encoding="utf-8")
        rc = cli.main(["migrar-storage", "--storage", str(raiz), "--campaña", "cx"])
        v = json.loads((d / "estado_partida.json").read_text())["version_schema"]
        print(f"caso3 resume-L4: rc={rc} M.version={v}")

    # Caso 4: primitivo W3 directo ⇒ v2.
    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td)
        d = h.crear_campana_legacy(raiz, "cx")
        mig.migrar_campaña_legacy(raiz, "cx")
        (d / "estado_partida.json").write_text(json.dumps(_m_v1("cx")), encoding="utf-8")
        j = mig.leer_journal(raiz, "cx")
        manifest = leer_manifest_backup(ruta_backup(raiz, "cx", j.migracion_id))
        dg = diagnosticar_storage(raiz, "cx")
        res = mt.transformar_estado_legacy(raiz, "cx", dg, manifest=manifest)
        v = json.loads((d / "estado_partida.json").read_text())["version_schema"]
        print(f"caso4 primitivo-W3: outcome={res.outcome} M.version={v}")


if __name__ == "__main__":
    main()
