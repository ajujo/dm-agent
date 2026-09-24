"""Auditoría de pureza de W3: las funciones puras no mutan el filesystem (W3).

Se crea un inventario/hash before/after sobre un `tmp_path` representativo y se
invoca la lógica W3 (validar_U, clasificadores, atribuir_tail, fold, prefijo,
ancla). Nada debe cambiar.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from dm_agent.esquemas.unidad import Operacion
from dm_agent.estado.ancla_commit import verificar_commit_event_confirmado
from dm_agent.estado.atribucion import atribuir_tail
from dm_agent.estado.clasificadores import (
    AtribucionDeCola,
    Clasificacion,
    clasificar_append,
    clasificar_residuo104,
)
from dm_agent.estado.fronteras import (
    construir_snapshot_aplicado,
    frontier_objetivo_esperado,
    verificar_prefijo_confirmado,
)
from dm_agent.estado.validador_u import ContextoValidacion, validar_U
from tests._r1_05_harness import factories as fx


def _inventario(raiz: Path) -> dict[str, str]:
    """`{ruta_rel: sha256}` de todos los ficheros bajo `raiz`."""
    inventario: dict[str, str] = {}
    for ruta in sorted(raiz.rglob("*")):
        if ruta.is_file():
            inventario[str(ruta.relative_to(raiz))] = hashlib.sha256(ruta.read_bytes()).hexdigest()
    return inventario


def _sembrar(raiz: Path) -> None:
    (raiz / "campañas" / fx.CAMPAÑA).mkdir(parents=True)
    (raiz / "campañas" / fx.CAMPAÑA / "meta.json").write_text(
        json.dumps({"id": fx.CAMPAÑA, "nombre": "T", "version_schema": 1}), encoding="utf-8"
    )
    (raiz / "sesiones").mkdir(parents=True)
    (raiz / "sesiones" / f"{fx.SID}.jsonl").write_bytes(b"x" * 10 + b"hola\n")


def test_w3_no_muta_filesystem(tmp_path: Path):
    """Invoca toda la lógica W3 y comprueba que el filesystem queda idéntico."""
    _sembrar(tmp_path)
    antes = _inventario(tmp_path)

    ctx = ContextoValidacion(campaña_id=fx.CAMPAÑA)
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10)
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)

    validar_U(ctx, u)
    frontier_objetivo_esperado(u)
    construir_snapshot_aplicado(u, 0, Clasificacion.APPLIED)
    verificar_prefijo_confirmado(b"x" * 10 + seg, 10, fx.sha256(b"x" * 10))
    clasificar_append(e, 15, AtribucionDeCola(Clasificacion.APPLIED))
    clasificar_residuo104(fx.efecto_residuo(effect_seq=0, offset_inicial=10), 10)
    atribuir_tail(u, b"x" * 10 + seg, 10, artifact_ref=fx.RUTA_S)
    verificar_commit_event_confirmado(fx.estado_partida(), b"")

    despues = _inventario(tmp_path)
    assert antes == despues


def test_snapshot_no_toca_el_u_original():
    """`construir_snapshot_aplicado` devuelve un objeto nuevo y no muta el original."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"hola\n", offset_inicial=10)
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    snap = construir_snapshot_aplicado(u, 0, Clasificacion.APPLIED)
    assert snap is not u
    assert u.operaciones[0].efecto is not None
    assert u.operaciones[0].efecto.estado == "INTENT"
    assert snap.operaciones[0].efecto is not None
    assert snap.operaciones[0].efecto.estado == "APPLIED"
