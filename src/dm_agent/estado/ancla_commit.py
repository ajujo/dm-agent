"""`verificar_commit_event_confirmado` — ancla del estado confirmado de `E` (NK1.3 r.1-bis).

`E` **no** se representa por un prefijo único: son **dos piezas contiguas**
(`ConfirmedEventAnchor`, N37):

```
ConfirmedEventAnchor(M, E) := (O, H, CID, C)
  O   := M.eventos_byte_offset      # offset de INICIO del commit event C (NO el EOF)
  H   := M.eventos_prefix_sha256    # == sha256(bytes(E)[0:O]) — prefijo PRE-COMMIT
  CID := M.evento_confirmado_id     # == C.id
  C   := registro que EMPIEZA EXACTAMENTE en O y termina en el separador JSONL
```

`H` **EXCLUYE** `C`: `commit_event.datos` contiene el `TARGET` (= `M`), así que un hash
de prefijo que cubriese `C` se incluiría a sí mismo (autorreferencia **imposible**).
**Prohibido** un `commit_event_sha256` o huella de la representación de `C`: la
relación `C ↔ M` es por **igualdad de contenido** (pasos 3-7), no por huella.

Este módulo es **puro**: recibe `M` y los bytes de `E` (observados por W2b) y devuelve
`OK` o `ROTO` con motivo. No lee, no escribe, no repara.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.evento import Evento
from dm_agent.nucleo.identidad import commit_event_id

#: Tipos de `commit_event` admitidos por la tabla NK1.10 (los tres del ancla).
TIPOS_COMMIT_ANCLA: frozenset[str] = frozenset(
    {"turno_confirmado", "sesion_activada", "estado_inicializado"}
)

#: Campos de `EstadoPartida` v2 que `C.datos` debe reproducir campo a campo (NK1.3 r.1-bis
#: paso 7). El juez es la **igualdad de campos** (N37), no `str(dict)` ni un hash.
CAMPOS_ESTADO_PARTIDA: tuple[str, ...] = (
    "id",
    "campaña_id",
    "personaje_activo_id",
    "fase_actual",
    "escena_actual",
    "capitulo_id",
    "turno",
    "sesion_id",
    "sesion_bytes_confirmados",
    "sesion_prefix_sha256",
    "evento_confirmado_id",
    "eventos_byte_offset",
    "eventos_prefix_sha256",
    "narrativa_bytes_confirmados",
    "narrativa_prefix_sha256",
    "version_schema",
)


@dataclass(frozen=True)
class ResultadoAncla:
    """Veredicto de `verificar_commit_event_confirmado` (NK1.3 r.1-bis).

    `ok` es `True` sólo si los 7 pasos se cumplen. `motivo` explica el primer fallo;
    `commit_event` es el `C` decodificado cuando el framing lo permitió (para
    diagnóstico), o `None`.

    `commit_end` es el offset del **primer byte DESPUÉS de `C`** (`O + len(bytes de
    C)`), derivado del ancla verificada; `None` si el ancla no es `ok`. Es la frontera
    de historia confirmada de `E` para la unidad siguiente: `E[0:commit_end]` está
    explicado por `H` (prefijo pre-commit) **más** el commit event `C` — **no** se
    persiste ningún offset nuevo (se deriva de `M` + `E`).
    """

    ok: bool
    motivo: str = ""
    commit_event: Evento | None = None
    commit_end: int | None = None


def _registro_en_offset(e_bytes: bytes, offset: int) -> tuple[Evento | None, bytes | None, str]:
    """Decodifica el registro que empieza EXACTAMENTE en `offset` (framing exacto).

    Requiere: `offset` es un boundary de registro (`offset == 0` o el byte anterior es
    `\\n`); desde `offset` hay una línea terminada en `\\n` que decodifica a un `Evento`
    válido.

    Returns:
        `(evento, bytes_linea, motivo)`. `evento is None` si el framing falla.
    """
    if offset < 0 or offset > len(e_bytes):
        return None, None, f"O={offset} fuera de rango (len={len(e_bytes)})"
    if offset > 0 and e_bytes[offset - 1 : offset] != b"\n":
        return None, None, "O no es un boundary de registro (byte anterior != \\n)"
    fin = e_bytes.find(b"\n", offset)
    if fin == -1:
        return None, None, "el registro en O no termina en el separador JSONL"
    linea = e_bytes[offset : fin + 1]
    try:
        texto = linea.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, None, f"el registro en O no es UTF-8: {exc}"
    try:
        crudo = json.loads(texto)
    except json.JSONDecodeError as exc:
        return None, None, f"el registro en O no parsea como JSON: {exc}"
    try:
        evento = Evento.model_validate(crudo)
    except ValidationError as exc:
        return None, None, f"el registro en O no valida como Evento: {exc}"
    return evento, linea, ""


def _datos_igual_a_manifest(datos: dict[str, Any], m: EstadoPartida) -> tuple[bool, str]:
    """`C.datos` contiene un `EstadoPartida` v2 canónico igual campo a campo a `M`.

    Compara cada campo load-bearing de `M` con su valor en `datos`. La igualdad es de
    **estructura** (valor a valor), no de `str(dict)` ni de una representación
    intermedia. Campos extra de `datos` (fronteras portantes, `turno_tx_id`) están
    permitidos; **faltar** un campo de `M` ⇒ desajuste.
    """
    m_dump = m.model_dump()
    for campo in CAMPOS_ESTADO_PARTIDA:
        if campo not in datos:
            return False, f"`datos` no contiene el campo `{campo}` del EstadoPartida v2"
        if datos[campo] != m_dump[campo]:
            return False, f"`datos.{campo}` != `M.{campo}` (igualdad de campos)"
    return True, ""


def verificar_commit_event_confirmado(m: EstadoPartida, e_bytes: bytes) -> ResultadoAncla:
    """Verifica los 7 pasos del ancla de commit confirmada (NK1.3 r.1-bis).

    Pasos (sin `U`; tras el cleanup):

    1. `sha256(bytes(E)[0:O]) == H` (prefijo pre-commit intacto; falla cerrado);
    2. existe un boundary de registro **exactamente** en `O`, decodifica a un `Evento`
       `C` válido y termina en el separador JSONL;
    3. `C.id == CID == M.evento_confirmado_id`;
    4. `C.tool == "turno.confirmar"`;
    5. `C.tipo ∈ {turno_confirmado, sesion_activada, estado_inicializado}`;
    6. `C.id == uuid5(NAMESPACE_R1_05, f"{C.datos.campaña_id}:{C.datos.turno_tx_id}:commit").hex`
       ∧ `C.datos.campaña_id == M.campaña_id`;
    7. `C.datos` contiene un `EstadoPartida` v2 canónico **igual campo a campo** a `M`.

    La existencia de un **tail posterior** a `C` **no** invalida el ancla: esos bytes
    son de una `U` posterior y se adjudican aparte (`atribuir_tail`, NK11.4-bis B).

    Args:
        m: el manifest confirmado.
        e_bytes: los bytes **físicos** completos del log de eventos.

    Returns:
        `ResultadoAncla`; `ok=False` ⇒ FAIL CLOSED (cero escrituras).
    """
    o = m.eventos_byte_offset
    h = m.eventos_prefix_sha256
    cid = m.evento_confirmado_id
    if o is None or h is None or cid is None:
        return ResultadoAncla(
            False, "M no tiene ancla de eventos confirmada (offset/huella/id nulos)"
        )

    # Paso 1: prefijo PRE-COMMIT intacto.
    if o > len(e_bytes):
        return ResultadoAncla(False, f"O={o} > len(E)={len(e_bytes)}")
    if hashlib.sha256(e_bytes[:o]).hexdigest() != h:
        return ResultadoAncla(False, "sha256(bytes(E)[0:O]) != eventos_prefix_sha256 (paso 1)")

    # Paso 2: framing exacto en O.
    commit, linea, motivo = _registro_en_offset(e_bytes, o)
    if commit is None:
        return ResultadoAncla(False, f"framing del commit en O: {motivo}")
    assert linea is not None  # invariante de `_registro_en_offset` cuando commit != None
    commit_end = o + len(linea)

    # Paso 3: identidad lógica de la cola.
    if commit.id != cid:
        return ResultadoAncla(False, f"C.id={commit.id!r} != CID={cid!r} (paso 3)")

    # Paso 4: carga canónica de su clase.
    if commit.tool != "turno.confirmar":
        return ResultadoAncla(False, f"C.tool={commit.tool!r} != 'turno.confirmar' (paso 4)")

    # Paso 5: tipo de la tabla NK1.10.
    if commit.tipo not in TIPOS_COMMIT_ANCLA:
        return ResultadoAncla(False, f"C.tipo={commit.tipo!r} fuera de la tabla NK1.10 (paso 5)")

    # Paso 6: el id liga al `datos` del propio C, y la campaña casa con M.
    datos = commit.datos
    campaña = datos.get("campaña_id")
    turno_tx = datos.get("turno_tx_id")
    if not isinstance(campaña, str) or not isinstance(turno_tx, str):
        return ResultadoAncla(False, "C.datos sin campaña_id/turno_tx_id (paso 6)")
    if commit.id != commit_event_id(campaña, turno_tx):
        return ResultadoAncla(False, "C.id != uuid5(...campaña:turno_tx:commit) (paso 6)")
    if campaña != m.campaña_id:
        return ResultadoAncla(False, f"C.datos.campaña_id={campaña!r} != M.campaña_id (paso 6)")

    # Paso 7: `C.datos` contiene un EstadoPartida v2 igual campo a campo a M.
    ok_datos, motivo_datos = _datos_igual_a_manifest(datos, m)
    if not ok_datos:
        return ResultadoAncla(False, f"paso 7: {motivo_datos}", commit_event=commit)

    return ResultadoAncla(
        True,
        "ancla de commit confirmada",
        commit_event=commit,
        commit_end=commit_end,
    )
