"""`atribuir_tail` — ÚNICA autoridad de adjudicación de la cola pendiente (NK11.4-bis B).

Con `F` := frontera **confirmada** (con su `prefix_sha256` **ya verificado**, NK1.3) y
`P` := EOF **físico**, esta función reparte los bytes `[F:P]` entre los efectos de la
**misma** `U` sobre el **mismo** artifact, en orden `effect_seq` creciente.

```
atribuir_tail(U, artifact, frontier) -> mapa { effect_seq -> APPLIED | NOT_APPLIED | UNDECIDABLE }

 si P == F:  no hay cola: todos los efectos PENDING del artifact -> NOT_APPLIED.
 si P > F:   cursor := F
   # Los matches se registran PROVISIONALMENTE y SÓLO se materializan APPLIED si la cola
   # entera queda explicada; un match temprano NUNCA es APPLIED irreversible (regla dura 2).
   para cada effect e (de ESA U, sobre ESE artifact) en `effect_seq` creciente:
       si e no es APPEND replayable (o es residuo104): continuar
       seg := e.bytes_canonicos_hex
       si bytes[cursor:cursor+len(seg)] == seg:  e -> provisional ; cursor += len(seg)
       sino:
           si cursor == P:  provisionales -> APPLIED ; e -> NOT_APPLIED
           sino:            provisionales -> UNDECIDABLE ; e -> UNDECIDABLE
           para todo effect posterior f: f -> UNDECIDABLE
           FAIL CLOSED (fin)
   si cursor == P: provisionales -> APPLIED
   sino:           provisionales -> UNDECIDABLE   # bytes extra inexplicados: NUNCA APPLIED
 si P < F: TRUNCADO -> fallo de integridad: cero escrituras.
```

**Una sola función de atribución.** No existe una segunda regla de tail attribution:
ninguna regla local (`size > offset_final_esperado ⇒ APPLIED`) sobrevive. **Un disco
⇒ una clasificación**: para el mismo disco y la misma `U` devuelve el MISMO mapa.

Es **puro**: recibe los bytes del artifact ya leídos (por W2b) y la frontera ya
verificada. No abre, no escribe, no repara, no borra tails.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from dm_agent.esquemas.unidad import (
    EfectoPersistido,
    Operacion,
    PruebaAppendReplayable,
    Suboperacion,
    TurnoPendiente,
)
from dm_agent.estado.clasificadores import Clasificacion


class EstadoAtribucion(StrEnum):
    """Estado global de una atribución de cola (NK11.4-bis B).

    - `SIN_COLA`: `P == F` (no hay bytes pendientes);
    - `COMPLETA`: el cursor alcanzó EOF exactamente (cola enteramente explicada);
    - `PARCIAL`: `cursor < P` tras procesar todos los efectos (bytes no explicados);
    - `TRUNCADO`: `P < F` (fallo de integridad, fail-closed).
    """

    SIN_COLA = "SIN_COLA"
    COMPLETA = "COMPLETA"
    PARCIAL = "PARCIAL"
    TRUNCADO = "TRUNCADO"


@dataclass(frozen=True)
class ResultadoAtribucion:
    """Resultado de `atribuir_tail` (NK11.4-bis B).

    `mapa`: `effect_seq -> Clasificacion` para los efectos **APPEND replayable** de la
    misma `U` sobre el artifact. Los efectos posteriores a un fallo se marcan
    `UNDECIDABLE`. Los efectos que no participan (otra clase, otro artifact, residuo)
    **no** aparecen en el mapa (su adjudicación es la de su clase).

    `estado` y `cursor` describen la cola global. `motivo` explica el fail-closed.
    """

    estado: EstadoAtribucion
    mapa: dict[int, Clasificacion] = field(default_factory=dict)
    cursor: int = 0
    motivo: str = ""

    def clasificacion_de(self, effect_seq: int) -> Clasificacion | None:
        """Adjudicación de un efecto por su `effect_seq`, o `None` si no participa."""
        return self.mapa.get(effect_seq)


def _efectos_append_replayable_sobre(
    u: TurnoPendiente, artifact_ref: str
) -> list[EfectoPersistido]:
    """Efectos `APPEND_BACKED` FORMA A de `U` sobre `artifact_ref`, orden `effect_seq`.

    Sólo participan los efectos `APPEND_BACKED` con `PruebaAppendReplayable` cuyo
    `prueba.artefacto == artifact_ref`. El residuo 104 y las demás clases **no**
    participan de la cola (su adjudicación es la de su clase). El orden es
    `effect_seq` (único orden total, NK1.5-bis-2), **nunca** `operation_seq`/
    `subop_seq` ni la posición física de la lista.
    """
    duenos: list[Operacion | Suboperacion] = list(u.operaciones) + list(u.suboperaciones)
    seleccion: list[EfectoPersistido] = []
    for dueno in duenos:
        efecto = dueno.efecto
        if efecto is None:
            continue
        if efecto.clase != "APPEND_BACKED":
            continue
        if not isinstance(efecto.prueba, PruebaAppendReplayable):
            continue
        if efecto.prueba.artefacto != artifact_ref:
            continue
        seleccion.append(efecto)
    seleccion.sort(key=lambda e: e.effect_seq)
    return seleccion


def _es_prueba_replayable(e: EfectoPersistido) -> PruebaAppendReplayable:
    """`PruebaAppendReplayable` del efecto, o `AssertionError` (invariante del filtro)."""
    prueba = e.prueba
    assert isinstance(prueba, PruebaAppendReplayable)
    return prueba


def _offset_final_esperado(e: EfectoPersistido) -> int:
    """`offset_final_esperado` del append replayable (geometría de la atribución)."""
    return _es_prueba_replayable(e).offset_final_esperado


def _offset_inicial(e: EfectoPersistido) -> int:
    """`offset_inicial` del append replayable (geometría de la atribución)."""
    return _es_prueba_replayable(e).offset_inicial


def atribuir_tail(
    u: TurnoPendiente,
    artifact: bytes,
    frontier_byte_offset: int,
    *,
    artifact_ref: str,
) -> ResultadoAtribucion:
    """Adjudica la cola `[F:P]` de un artifact entre los efectos de `U` (NK11.4-bis B).

    **Entrada**: el prefijo confirmado **ya verificado** (`sha256(bytes[0:F]) ==
    frontier.prefix_sha256`), los bytes `[F:P]` del artifact, los efectos PENDING de
    esa `U` sobre ese artifact y el orden global `effect_seq`. Si el prefijo no
    verifica, el gate es **externo** (NK1.3): no se llama a esta función.

    **Selección GEOMÉTRICA de participantes (W6-C-01).** La frontera `F` representa
    bytes ya cubiertos: un `APPEND` cuyo `offset_final_esperado <= F` está
    **enteramente** antes o en `F` y **no participa** de la atribución del tail
    `E[F:]`. La regla es geométrica, **no** de estado: no se filtra por
    `estado != APPLIED` (un `APPLIED` con rango cubierto se omite; un efecto —APPLIED
    o no— cuyo rango **invade** `F` por la izquierda, `offset_inicial < F <
    offset_final_esperado`, es una inconsistencia y **falla cerrado**, jamás se
    oculta).

    Args:
        u: la unidad cuyos efectos se adjudican.
        artifact: los bytes **físicos** completos del artifact (observados por W2b).
        frontier_byte_offset: `F`, la frontera confirmada en bytes.
        artifact_ref: la ruta canónica relativa del artifact (identidad del stream).

    Returns:
        `ResultadoAtribucion` con el mapa `effect_seq -> Clasificacion` y el estado
        global de la cola.
    """
    p = len(artifact)
    f = frontier_byte_offset

    if p < f:
        return ResultadoAtribucion(
            estado=EstadoAtribucion.TRUNCADO,
            cursor=p,
            motivo=f"P={p} < F={f}: truncación, fallo de integridad (NK11.4-bis B)",
        )

    todos = _efectos_append_replayable_sobre(u, artifact_ref)
    # Sólo puede reclamar bytes del tail [F:] quien termina DESPUÉS de F.
    efectos = [e for e in todos if _offset_final_esperado(e) > f]
    # Un efecto que empieza antes de F y termina después la INVADE: inconsistencia
    # (la frontera confirmada corta su rango). Fail-closed, nunca omitido.
    invasores = [e for e in efectos if _offset_inicial(e) < f]
    if invasores:
        mapa_invasion = {e.effect_seq: Clasificacion.UNDECIDABLE for e in efectos}
        return ResultadoAtribucion(
            estado=EstadoAtribucion.PARCIAL,
            mapa=mapa_invasion,
            cursor=f,
            motivo=(
                "un APPEND invade la frontera F (offset_inicial < F < offset_final): "
                "inconsistencia, fail-closed (NK11.4-bis B)"
            ),
        )

    if p == f:
        # No hay cola pendiente: todos los efectos pendientes del artifact -> NOT_APPLIED.
        mapa_sin_cola = {e.effect_seq: Clasificacion.NOT_APPLIED for e in efectos}
        return ResultadoAtribucion(
            estado=EstadoAtribucion.SIN_COLA,
            mapa=mapa_sin_cola,
            cursor=f,
            motivo="P == F: sin cola",
        )

    cursor = f
    mapa: dict[int, Clasificacion] = {}
    aplicados_provisionales: list[int] = []
    for indice, efecto in enumerate(efectos):
        prueba = efecto.prueba
        assert isinstance(prueba, PruebaAppendReplayable)  # garantizado por el filtro
        segmento = bytes.fromhex(prueba.bytes_canonicos_hex)
        fin = cursor + len(segmento)
        if artifact[cursor:fin] == segmento:
            # Match PROVISIONAL: no se materializa `APPLIED` hasta comprobar que la cola
            # entera queda explicada (regla dura 2: bytes extra inexplicados ⇒ UNDECIDABLE).
            aplicados_provisionales.append(efecto.effect_seq)
            cursor = fin
            continue
        # El siguiente segmento físico NO coincide con los bytes canónicos de `e`.
        if cursor == p:
            # El cursor alcanzó EOF: los matches provisionales SON la descomposición
            # completa hasta EOF ⇒ APPLIED; este efecto (sin bytes) ⇒ NOT_APPLIED, y los
            # posteriores dependientes ⇒ UNDECIDABLE (regla dura 3).
            for seq in aplicados_provisionales:
                mapa[seq] = Clasificacion.APPLIED
            mapa[efecto.effect_seq] = Clasificacion.NOT_APPLIED
        else:
            # Hay bytes no explicables en medio: los matches provisionales dependen de una
            # descomposición NO inequívoca ⇒ UNDECIDABLE; este efecto y los posteriores
            # ⇒ UNDECIDABLE (fail-closed).
            for seq in aplicados_provisionales:
                mapa[seq] = Clasificacion.UNDECIDABLE
            mapa[efecto.effect_seq] = Clasificacion.UNDECIDABLE
        # Los efectos POSTERIORES dependientes NO pueden asumirse APPLIED.
        for posterior in efectos[indice + 1 :]:
            mapa[posterior.effect_seq] = Clasificacion.UNDECIDABLE
        return ResultadoAtribucion(
            estado=EstadoAtribucion.PARCIAL,
            mapa=mapa,
            cursor=cursor,
            motivo="bytes no explicables exactamente (fail-closed, NK11.4-bis B)",
        )

    if cursor == p:
        # Cola ENTERAMENTE explicada: sólo ahora los matches se materializan APPLIED.
        for seq in aplicados_provisionales:
            mapa[seq] = Clasificacion.APPLIED
        return ResultadoAtribucion(
            estado=EstadoAtribucion.COMPLETA,
            mapa=mapa,
            cursor=cursor,
            motivo="cola enteramente explicada",
        )

    # cursor < P: quedan bytes NO explicados por effects posteriores de la misma U. Los
    # matches provisionales NO pueden quedar APPLIED (regla dura 2/4 + K6/H4/M23): ningún
    # efecto cuya ventana casó pero deja bytes extra inexplicados puede ser APPLIED.
    for seq in aplicados_provisionales:
        mapa[seq] = Clasificacion.UNDECIDABLE
    return ResultadoAtribucion(
        estado=EstadoAtribucion.PARCIAL,
        mapa=mapa,
        cursor=cursor,
        motivo="bytes extra no explicados (nunca APPLIED, NK11.4-bis B regla 2/4)",
    )
