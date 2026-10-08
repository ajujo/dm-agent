"""Fábricas y helpers de los tests W6 (producers S/N/E/CREATE).

Montan campañas mínimas en ``tmp_path`` (sin tocar ``./storage``), abren unidades y
leen el `U` durable. **No** es producto: los bytes de fixture se escriben con
``Path.write_bytes`` (montaje de test). Los efectos de producto se preparan/ejecutan
por los productores W6 del coordinador.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.unidad import EfectoPersistido, TurnoPendiente
from dm_agent.estado.clasificacion_storage import (
    FICHERO_ESTADO,
    FICHERO_EVENTOS,
    FICHERO_TURNO_PENDIENTE,
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
)
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EfectoPreparado,
    EjecutorReplayReal,
    Llamador,
)
from dm_agent.persistencia.sesion import Sesion

CAMPAÑA = "campana_w6"
SID = "sesion-w6"
CABECERA = b'{"tipo":"sesion","x":1}\n'
TIMESTAMP = "2026-01-01T00:00:00+00:00"


def sha256(datos: bytes) -> str:
    """`sha256` hex independiente (nunca un helper bajo prueba)."""
    return hashlib.sha256(datos).hexdigest()


def ruta_s(raiz: Path, sid: str = SID) -> Path:
    return raiz / SUBDIR_SESIONES / f"{sid}.jsonl"


def ruta_n(raiz: Path, campaña_id: str = CAMPAÑA) -> Path:
    return raiz / SUBDIR_CAMPAÑAS / campaña_id / "narrativa" / "entradas.jsonl"


def ruta_e(raiz: Path, campaña_id: str = CAMPAÑA) -> Path:
    return raiz / SUBDIR_CAMPAÑAS / campaña_id / FICHERO_EVENTOS


def ruta_pending(raiz: Path, campaña_id: str = CAMPAÑA) -> Path:
    return raiz / SUBDIR_CAMPAÑAS / campaña_id / FICHERO_TURNO_PENDIENTE


def montar_campaña(
    raiz: Path,
    *,
    campaña_id: str = CAMPAÑA,
    sesion_id: str = SID,
    cabecera: bytes = CABECERA,
    con_m: bool = True,
) -> None:
    """Crea el árbol mínimo: `N` vacía, `S` con cabecera, `E` ausente y `M` v2."""
    ruta_n(raiz, campaña_id).parent.mkdir(parents=True, exist_ok=True)
    ruta_n(raiz, campaña_id).write_bytes(b"")
    (raiz / SUBDIR_SESIONES).mkdir(parents=True, exist_ok=True)
    ruta_s(raiz, sesion_id).write_bytes(cabecera)
    if con_m:
        m = {
            "id": "m1",
            "campaña_id": campaña_id,
            "fase_actual": "exploracion",
            "escena_actual": "",
            "turno": 0,
            "sesion_id": sesion_id,
            "sesion_bytes_confirmados": len(cabecera),
            "sesion_prefix_sha256": sha256(cabecera),
            "narrativa_bytes_confirmados": 0,
            "narrativa_prefix_sha256": sha256(b""),
            "version_schema": 3,
            "capitulo_id": "",
        }
        (raiz / SUBDIR_CAMPAÑAS / campaña_id / FICHERO_ESTADO).write_text(
            json.dumps(m), encoding="utf-8"
        )


def abrir(
    raiz: Path,
    tipo: str = "NORMAL",
    *,
    campaña_id: str = CAMPAÑA,
    sesion_predecesora_id: str | None = SID,
    sesion_objetivo_id: str | None = SID,
    con_ejecutor: bool = True,
) -> CoordinadorUnidad:
    """Abre una unidad con `BEGIN` y devuelve el coordinador (con replay W6 inyectado)."""
    ejecutor = EjecutorReplayReal(raiz, campaña_id) if con_ejecutor else None
    co = CoordinadorUnidad(raiz, campaña_id, ejecutor_replay=ejecutor)
    co.begin_unidad(
        tipo,
        sesion_predecesora_id=sesion_predecesora_id,
        sesion_objetivo_id=sesion_objetivo_id,
        llamador=Llamador.EXTERNO,
    )
    return co


def leer_pending(raiz: Path, campaña_id: str = CAMPAÑA) -> TurnoPendiente:
    return TurnoPendiente.model_validate_json(
        ruta_pending(raiz, campaña_id).read_text(encoding="utf-8")
    )


def efecto(co: CoordinadorUnidad, preparado: EfectoPreparado) -> EfectoPersistido:
    """El `EfectoPersistido` durable del handle, leído del `U` (no de RAM)."""
    u = co.leer_unidad()
    for dueno in list(u.operaciones) + list(u.suboperaciones):
        e = dueno.efecto
        if e is not None and e.effect_seq == preparado.effect_seq:
            return e
    raise AssertionError(f"no existe efecto {preparado.effect_seq}")


def evento(id: str, *, tipo: str = "dano_aplicado", **kwargs: object) -> Evento:
    """`Evento` mínimo válido con `tool` por defecto."""
    datos = dict(kwargs)
    datos.setdefault("tool", "x")
    datos.setdefault("datos", {})
    return Evento(id=id, tipo=tipo, **datos)  # type: ignore[arg-type]


def bytes_registro_s(registro: dict[str, object]) -> bytes:
    """Renderer de `S` independiente (para comparar con los bytes sellados)."""
    return Sesion(Path("/dev/null")).bytes_de_registro(registro)


__all__ = [
    "CABECERA",
    "CAMPAÑA",
    "SID",
    "TIMESTAMP",
    "abrir",
    "bytes_registro_s",
    "efecto",
    "evento",
    "leer_pending",
    "montar_campaña",
    "ruta_e",
    "ruta_n",
    "ruta_pending",
    "ruta_s",
    "sha256",
]
