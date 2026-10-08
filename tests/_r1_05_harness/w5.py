"""Fábricas de fixtures durables para los tests de W5 (COMMIT/R0-03/ancla).

Montan una campaña mínima sobre ``tmp_path`` con `M` v2, `S` (cabecera), `N` vacía, y
abren una unidad `NORMAL` con un efecto `APPEND_BACKED` `APPLIED` y `fase_ejecucion
== COMPLETA`, de modo que la unidad es **elegible para commit** (NK6.4). A partir de
ahí cada test decide en qué frontera cortar.

**Sin producción de producto:** W5 no activa writers generales `S`/`N`/`E` (eso es W6).
Estas fábricas escriben bytes con ``Path.write_bytes`` porque es **montaje de test**, no
un efecto del juego (igual que el resto del harness); el COMMIT real escribe `M` y `C`
por la vía R0-03.

Autoridad: kernel R1-05 NK1.3 r.1-bis, NK6.4, NK9, NK10; PLAN W5.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.evento import Evento
from dm_agent.estado.clasificacion_storage import (
    FICHERO_ESTADO,
    FICHERO_EVENTOS,
    FICHERO_TURNO_PENDIENTE,
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
)
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.coordinador import CoordinadorUnidad, Llamador

#: Campaña y sesión por defecto de los tests W5.
CAMPAÑA = "campana_w5"
SID = "sesion-w5"
CABECERA = b'{"tipo":"sesion","x":1}\n'
SEGMENTO_S = b'{"tipo":"user","content":"hola"}\n'
#: Segmento del efecto de CIERRE de un `NORMAL` (rol `assistant`, exigido por e-ter).
SEGMENTO_ASSISTANT = b'{"tipo":"assistant","content":"respuesta"}\n'
RUTA_N = f"{SUBDIR_CAMPAÑAS}/{CAMPAÑA}/narrativa/entradas.jsonl"


def sha256(datos: bytes) -> str:
    """`sha256` hex independiente (nunca el helper bajo prueba)."""
    return hashlib.sha256(datos).hexdigest()


@dataclass
class MontajeW5:
    """Estado de un montaje W5 listo para commit."""

    raiz: Path
    campaña_id: str
    sesion_id: str
    coordinador: CoordinadorUnidad
    segmento: bytes


def _m_v2(*, turno: int = 0) -> dict[str, object]:
    return {
        "id": "m1",
        "campaña_id": CAMPAÑA,
        "fase_actual": "exploracion",
        "escena_actual": "",
        "turno": turno,
        "sesion_id": SID,
        "sesion_bytes_confirmados": len(CABECERA),
        "sesion_prefix_sha256": sha256(CABECERA),
        # `N` existe (entradas.jsonl vacío): frontera confirmada 0 con su huella
        # (`null` ⇔ `null`; un 0 sin huella o una huella sin offset es INVALID, NK1.1).
        "narrativa_bytes_confirmados": 0,
        "narrativa_prefix_sha256": sha256(b""),
        "version_schema": 3,
        "capitulo_id": "",
    }


def montar_campaña(raiz: Path, *, campaña_id: str = CAMPAÑA) -> Path:
    """Crea el árbol mínimo: `campañas/<c>/narrativa/entradas.jsonl`, `sesiones/<sid>.jsonl`, `M`."""
    del campaña_id
    (raiz / SUBDIR_CAMPAÑAS / CAMPAÑA / "narrativa").mkdir(parents=True, exist_ok=True)
    (raiz / SUBDIR_CAMPAÑAS / CAMPAÑA / "narrativa" / "entradas.jsonl").write_bytes(b"")
    (raiz / SUBDIR_SESIONES).mkdir(parents=True, exist_ok=True)
    (raiz / SUBDIR_SESIONES / f"{SID}.jsonl").write_bytes(CABECERA)
    (raiz / SUBDIR_CAMPAÑAS / CAMPAÑA / FICHERO_ESTADO).write_text(
        json.dumps(_m_v2()), encoding="utf-8"
    )
    return raiz / SUBDIR_CAMPAÑAS / CAMPAÑA


def unidad_lista_para_commit(raiz: Path, *, segmento: bytes = SEGMENTO_ASSISTANT) -> MontajeW5:
    """Monta una unidad `NORMAL` **canónica** elegible para commit (NK6.4/NK12.2 e-ter).

    - abre la unidad (BEGIN);
    - inscribe el efecto de cierre `S.assistant` (rol `assistant`, exigido por e-ter para
      `NORMAL COMPLETA`) como `APPEND_BACKED`;
    - escribe sus bytes físicos;
    - publica `APPLIED` por la vía de W4 (`publicar_efecto_aplicado`);
    - publica `fase_ejecucion := COMPLETA` (aquí lo hace el montaje; en producto lo hace
      el productor de cierre, NK3-ter).

    El rol del append se deriva de los BYTES canónicos (`tipo`), no de una heurística
    (`rol_apendice.tipo_registro_esperado`): un `NORMAL` con el cierre `assistant` pasa
    `validar_U` (NK12.2 e-ter). `narrativa` queda en su frontera del predecesor (0).
    """
    from dm_agent.esquemas.unidad import FaseEjecucion

    montar_campaña(raiz)
    co = CoordinadorUnidad(raiz, CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=SID,
        sesion_objetivo_id=SID,
        llamador=Llamador.EXTERNO,
    )
    ctx = co.contexto
    assert ctx is not None
    op = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    artefacto_s = f"{SUBDIR_SESIONES}/{SID}.jsonl"
    sub = ctx.preparar_suboperacion_append(
        op,
        nombre="S.assistant",
        artefacto=artefacto_s,
        bytes_canonicos=segmento,
        offset_inicial=len(CABECERA),
        prefijo_sellado=CABECERA + segmento,
        session_id=SID,
    )
    u = co.leer_unidad()
    seq = next(s.efecto.effect_seq for s in u.suboperaciones if s.subop_id == sub)
    (raiz / SUBDIR_SESIONES / f"{SID}.jsonl").write_bytes(CABECERA + segmento)
    co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)

    base = co.leer_unidad()
    nuevo = base.model_copy(deep=True)
    nuevo.fase_ejecucion = FaseEjecucion.COMPLETA
    co._publicar_unidad(nuevo, base_esperada=base)
    return MontajeW5(
        raiz=raiz, campaña_id=CAMPAÑA, sesion_id=SID, coordinador=co, segmento=segmento
    )


def ruta_m(raiz: Path) -> Path:
    return raiz / SUBDIR_CAMPAÑAS / CAMPAÑA / FICHERO_ESTADO


def ruta_e(raiz: Path) -> Path:
    return raiz / SUBDIR_CAMPAÑAS / CAMPAÑA / FICHERO_EVENTOS


def ruta_pending(raiz: Path) -> Path:
    return raiz / SUBDIR_CAMPAÑAS / CAMPAÑA / FICHERO_TURNO_PENDIENTE


def ruta_pendiente_r0(raiz: Path) -> Path:
    return raiz / SUBDIR_CAMPAÑAS / CAMPAÑA / "transicion_pendiente.json"


def leer_m(raiz: Path) -> EstadoPartida:
    return EstadoPartida.model_validate_json(ruta_m(raiz).read_text(encoding="utf-8"))


def eventos_de(ruta: Path) -> list[dict[str, object]]:
    if not ruta.is_file():
        return []
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines() if linea]


__all__ = [
    "CABECERA",
    "CAMPAÑA",
    "RUTA_N",
    "SEGMENTO_ASSISTANT",
    "SEGMENTO_S",
    "SID",
    "MontajeW5",
    "abrir_unidad_normal_sobre",
    "campaña_con_commit_real",
    "campaña_con_predecesor_confirmado",
    "escribir_evento_ajeno_en_e",
    "eventos_de",
    "leer_m",
    "montar_campaña",
    "ruta_e",
    "ruta_m",
    "ruta_pending",
    "ruta_pendiente_r0",
    "sha256",
    "unidad_lista_para_commit",
    "unidad_normal_canonica_sobre_predecesor",
    "unidad_normal_rol_erroneo",
    "unidad_normal_sin_cierre",
]


def _abrir_unidad_normal(raiz: Path) -> CoordinadorUnidad:
    """`BEGIN` de una unidad `NORMAL` sobre el `M`/`S` montados por ``montar_campaña``."""
    co = CoordinadorUnidad(raiz, CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=SID,
        sesion_objetivo_id=SID,
        llamador=Llamador.EXTERNO,
    )
    return co


def unidad_normal_sin_cierre(raiz: Path) -> CoordinadorUnidad:
    """`NORMAL` `COMPLETA` **sin** el efecto de cierre `S.assistant` (K-C2/e-ter).

    `gate_completitud` da `True` vacuamente (0 efectos), pero `validar_U` (NK12.2 e-ter)
    debe rechazarla. Precisa `montar_campaña(raiz)` antes.
    """
    from dm_agent.esquemas.unidad import FaseEjecucion

    co = _abrir_unidad_normal(raiz)
    base = co.leer_unidad()
    nuevo = base.model_copy(deep=True)
    nuevo.fase_ejecucion = FaseEjecucion.COMPLETA
    co._publicar_unidad(nuevo, base_esperada=base)
    return co


def unidad_normal_rol_erroneo(raiz: Path) -> CoordinadorUnidad:
    """`NORMAL` `COMPLETA` con un append de rol `user` (no `assistant`): e-ter lo rechaza.

    El rol se deriva de los bytes; `user` no es el cierre exigido por e-ter para `NORMAL`.
    Precisa `montar_campaña(raiz)` antes.
    """
    from dm_agent.esquemas.unidad import FaseEjecucion

    co = _abrir_unidad_normal(raiz)
    ctx = co.contexto
    assert ctx is not None
    op = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    sub = ctx.preparar_suboperacion_append(
        op,
        nombre="S.user",
        artefacto=f"{SUBDIR_SESIONES}/{SID}.jsonl",
        bytes_canonicos=SEGMENTO_S,
        offset_inicial=len(CABECERA),
        prefijo_sellado=CABECERA + SEGMENTO_S,
        session_id=SID,
    )
    u = co.leer_unidad()
    seq = next(s.efecto.effect_seq for s in u.suboperaciones if s.subop_id == sub)
    (raiz / SUBDIR_SESIONES / f"{SID}.jsonl").write_bytes(CABECERA + SEGMENTO_S)
    co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    base = co.leer_unidad()
    nuevo = base.model_copy(deep=True)
    nuevo.fase_ejecucion = FaseEjecucion.COMPLETA
    co._publicar_unidad(nuevo, base_esperada=base)
    return co


def campaña_con_predecesor_confirmado(raiz: Path, *, evento_id: str = "prev") -> bytes:
    """Monta `M` con un **evento confirmado del predecesor** (`O > 0`) que `E` contiene.

    Escribe el evento en `E`, y un `M` v2 cuyo ancla (`evento_confirmado_id` /
    `eventos_byte_offset` / `eventos_prefix_sha256`) lo reclama, de modo que el prefijo
    pre-commit de la unidad siguiente queda **cubierto** (NK7.2). Devuelve el evento
    físico (prefijo reclamado).
    """
    montar_campaña(raiz)
    evento = Evento(id=evento_id, tipo="daño_aplicado", tool="x", datos={})
    previo = evento.model_dump_json().encode("utf-8") + b"\n"
    ruta_e(raiz).write_bytes(previo)
    crudo = json.loads(ruta_m(raiz).read_text(encoding="utf-8"))
    crudo["evento_confirmado_id"] = evento_id
    crudo["eventos_byte_offset"] = len(previo)
    crudo["eventos_prefix_sha256"] = sha256(previo)
    ruta_m(raiz).write_text(json.dumps(crudo), encoding="utf-8")
    return previo


def escribir_evento_ajeno_en_e(raiz: Path, *, evento_id: str = "ajeno") -> bytes:
    """Escribe en `E` un evento VÁLIDO **no reclamado** por el predecesor (K-C1).

    El prefijo pre-commit contendrá un evento que ninguna frontera de la unidad reclama.
    """
    evento = Evento(id=evento_id, tipo="daño_aplicado", tool="x", datos={})
    datos = evento.model_dump_json().encode("utf-8") + b"\n"
    with ruta_e(raiz).open("ab") as f:
        f.write(datos)
    return datos


def campaña_con_commit_real(raiz: Path) -> bytes:
    """Commitea una `NORMAL` canónica y deja `M` con un `ConfirmedEventAnchor` REAL.

    Devuelve los bytes de `E` tras el commit (con el commit event `C` que EMPIEZA en
    `M.eventos_byte_offset`). A diferencia de ``campaña_con_predecesor_confirmado``
    (ancla sintética de W5, sin `C` en `O`), aquí la verificación canónica del ancla
    (`verificar_commit_event_confirmado`) pasa: es el predecesor real de una segunda
    unidad (kernel NK1.3 r.1-bis / NK7.2).
    """
    m = unidad_lista_para_commit(raiz)
    m.coordinador.commit_unidad(m.coordinador.leer_unidad(), timestamp="t")
    return ruta_e(raiz).read_bytes()


def abrir_unidad_normal_sobre(raiz: Path) -> CoordinadorUnidad:
    """`BEGIN` de una `NORMAL` sobre el `M` actual (predecesor ya confirmado)."""
    return _abrir_unidad_normal(raiz)


def unidad_normal_canonica_sobre_predecesor(raiz: Path) -> CoordinadorUnidad:
    """Unidad `NORMAL` canónica (cierre `S.assistant`) `COMPLETA` sobre el `M` actual."""
    from dm_agent.esquemas.unidad import FaseEjecucion

    co = _abrir_unidad_normal(raiz)
    ctx = co.contexto
    assert ctx is not None
    op = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    sub = ctx.preparar_suboperacion_append(
        op,
        nombre="S.assistant",
        artefacto=f"{SUBDIR_SESIONES}/{SID}.jsonl",
        bytes_canonicos=SEGMENTO_ASSISTANT,
        offset_inicial=len(CABECERA),
        prefijo_sellado=CABECERA + SEGMENTO_ASSISTANT,
        session_id=SID,
    )
    u = co.leer_unidad()
    seq = next(s.efecto.effect_seq for s in u.suboperaciones if s.subop_id == sub)
    (raiz / SUBDIR_SESIONES / f"{SID}.jsonl").write_bytes(CABECERA + SEGMENTO_ASSISTANT)
    co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    base = co.leer_unidad()
    nuevo = base.model_copy(deep=True)
    nuevo.fase_ejecucion = FaseEjecucion.COMPLETA
    co._publicar_unidad(nuevo, base_esperada=base)
    return co
