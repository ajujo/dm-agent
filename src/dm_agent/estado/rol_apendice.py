"""Rol normativo de un append de sesión, derivado de sus BYTES canónicos (W3).

NK12.2 e-ter exige, para `NORMAL COMPLETA`, el efecto `S.assistant` inscrito; para
`TOOL COMPLETA`, el `tool_result`. El kernel **no** añade un campo de rol a
`ExpectedAfterState` (`AfterStateSessionPrefix` sólo porta `frontera_esperada`): el
rol vive en los **bytes** del append, cuyo formato fija NK11.4.

Este módulo responde a una única pregunta, de forma **pura**:

```
efecto APPEND_BACKED REPLAYABLE sobre S
  -> bytes canónicos esperados (A)
  -> registro de sesión válido
  -> campo `tipo`
  -> rol normativo ∈ {user, assistant, tool_call, tool_result}
```

**Fuente normativa del rol.** El campo `tipo` del registro de sesión, con el
vocabulario CERRADO de NK11.4:

```
tipo ∈ {sesion, user, assistant, tool_call, tool_result}
  · user/assistant  -> content: str
  · tool_call       -> nombre_api: str no vacío; argumentos: object
  · tool_result     -> nombre_api: str no vacío; ok: bool; resultado: object
```

**Un solo origen de bytes.** NK1.5-ter obliga a
`replay_envelope.payload_destino == prueba.bytes_canonicos_hex`; si ambos campos
discrepan, la contradicción es **fail-closed** (nunca se elige uno en silencio).

**Binding con `after_state`.** El rol se deriva de `A` = los bytes del MISMO efecto
cuyo `after_state_esperado` (SESSION_PREFIX) sella `sha256(prefix + A)`. El binding
lo comprueba `validar_U` (f.3-bis/NK1.5-quater) y el fold de fronteras
(`frontier_objetivo_esperado`); aquí no se duplica el cálculo de frontera.

**Sin filesystem.** Todo se lee de campos ya presentes en `U` (bytes sellados). No
se abre ningún artefacto: la verificación física de prefijos/colas es de W2b
(`validar_sesion_estricto`) y de la atribución de cola (NK11.4-bis).
"""

from __future__ import annotations

import json
from typing import Literal

from dm_agent.esquemas.unidad import EfectoPersistido, PruebaAppendReplayable
from dm_agent.estado.validacion_estricta import TIPOS_SESION

#: Roles de un append de sesión (NK11.4). Vocabulario CERRADO.
RolApendice = Literal["user", "assistant", "tool_call", "tool_result"]

#: El rol de una entrada de sesión es su campo `tipo`. `sesion` es la cabecera (no un
#: append de rol) y por eso NO es un `RolApendice`: su presencia en un append
#: replayable ⇒ fail-closed.
_ROLES: frozenset[str] = frozenset({"user", "assistant", "tool_call", "tool_result"})


class ErrorRolApendice(Exception):
    """El rol del append esperado no es derivable de forma inequívoca (fail-closed).

    Se lanza —y `validar_U` lo traduce a `INVALID`— ante cualquier forma que no sea
    un append replayable canónico sobre `S` con un registro de sesión válido y un
    `tipo` del vocabulario de rol. Nunca se adivina un rol.
    """


def _forma_de_registro_valida(registro: dict[str, object]) -> bool:
    """¿El registro de sesión casa con la forma exigida por su `tipo`? (NK11.4).

    Tabla por tipo (NK11.4, «forma por tipo»):

    - `sesion`: `campaña_id: str` no vacío y `timestamp: str`;
    - `user`/`assistant`: `content: str`;
    - `tool_call`: `nombre_api: str` no vacío y `argumentos: object`;
    - `tool_result`: `nombre_api: str` no vacío, `ok: bool` y `resultado: object`.

    Es el MISMO contrato que el validador estricto de W2b
    (`estado.validacion_estricta._forma_registro_valida`); se factoriza aquí en W3
    en vez de importar un símbolo privado, sin introducir semántica nueva.
    """
    tipo = registro.get("tipo")
    if tipo == "sesion":
        return (
            isinstance(registro.get("campaña_id"), str)
            and bool(str(registro["campaña_id"]).strip())
            and isinstance(registro.get("timestamp"), str)
        )
    if tipo in ("user", "assistant"):
        return isinstance(registro.get("content"), str)
    if tipo == "tool_call":
        nombre = registro.get("nombre_api")
        return isinstance(nombre, str) and bool(str(nombre).strip()) and "argumentos" in registro
    if tipo == "tool_result":
        nombre = registro.get("nombre_api")
        return (
            isinstance(nombre, str)
            and bool(str(nombre).strip())
            and isinstance(registro.get("ok"), bool)
            and "resultado" in registro
        )
    return False


def _bytes_del_append(efecto: EfectoPersistido) -> bytes:
    """Bytes canónicos esperados de un append replayable, con su binding verificado.

    - Sólo `APPEND_BACKED` con `PruebaAppendReplayable` (FORMA A) tiene bytes
      (NK1.6). La FORMA B (residuo 104) no los tiene por diseño y **no** demuestra
      rol: además NK1.11-bis fija `RESIDUE104_ALLOWED_WRITERS = ∅`, de modo que un
      `Sesion._append` es `REPLAYABLE` y declararlo residuo sería `INVALID`.
    - `replay_envelope.payload_destino` y `prueba.bytes_canonicos_hex` describen el
      MISMO payload (NK1.5-ter); si discrepan, la contradicción es fail-closed.

    Args:
        efecto: el efecto persistido.

    Returns:
        Los bytes exactos del append esperado.

    Raises:
        ErrorRolApendice: el efecto no es un append replayable de bytes derivables,
            el hex es inválido, o `payload_destino` contradice a la prueba.
    """
    if efecto.clase != "APPEND_BACKED":
        raise ErrorRolApendice(f"efecto de clase {efecto.clase!r} no es un append de sesión")
    prueba = efecto.prueba
    if not isinstance(prueba, PruebaAppendReplayable):
        raise ErrorRolApendice(
            "append sin bytes canónicos (FORMA B no demuestra rol; NK1.6/NK1.11-bis)"
        )
    try:
        bytes_canonicos = bytes.fromhex(prueba.bytes_canonicos_hex)
    except ValueError as exc:
        raise ErrorRolApendice(f"bytes_canonicos_hex no es hex válido: {exc}") from exc
    payload = efecto.replay_envelope.payload_destino
    if payload is None:
        raise ErrorRolApendice(
            "append REPLAYABLE sin payload_destino (NK1.7-bis exige los bytes exactos)"
        )
    try:
        bytes_payload = bytes.fromhex(payload)
    except ValueError as exc:
        raise ErrorRolApendice(f"payload_destino no es hex válido: {exc}") from exc
    if bytes_payload != bytes_canonicos:
        raise ErrorRolApendice(
            "payload_destino contradice bytes_canonicos_hex: dos autoridades de bytes "
            "que discrepan (NK1.5-ter, fail-closed)"
        )
    return bytes_canonicos


def _tipo_de_registro(bytes_canonicos: bytes) -> RolApendice:
    """Extrae y valida el `tipo` de UN registro de sesión canónico (NK11.4).

    El renderer de `S` es `json.dumps(registro, ensure_ascii=False) + "\\n"` (NK1.6):
    el append esperado es **exactamente** una línea terminada en `\\n`.

    Raises:
        ErrorRolApendice: no es UTF-8, no es una sola línea terminada en `\\n`, no
            parsea como objeto JSON, carece de `tipo`, el `tipo` está fuera de
            `TIPOS_SESION`, o la forma por tipo no casa (fail-closed).
    """
    try:
        texto = bytes_canonicos.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ErrorRolApendice(f"los bytes del append no son UTF-8 válido: {exc}") from exc
    if not texto.endswith("\n"):
        raise ErrorRolApendice(
            "los bytes del append no terminan en salto de línea (registro truncado)"
        )
    if texto.count("\n") != 1:
        raise ErrorRolApendice(
            "los bytes del append no son UN registro de sesión (más de una línea)"
        )
    try:
        crudo = json.loads(texto)
    except json.JSONDecodeError as exc:
        raise ErrorRolApendice(f"los bytes del append no parsean como JSON: {exc}") from exc
    if not isinstance(crudo, dict):
        raise ErrorRolApendice("el append no es un objeto JSON (registro de sesión)")
    tipo = crudo.get("tipo")
    if not isinstance(tipo, str) or not tipo.strip():
        raise ErrorRolApendice("el registro de sesión no porta un `tipo` no vacío (NK11.4)")
    if tipo not in TIPOS_SESION:
        raise ErrorRolApendice(f"`tipo` {tipo!r} fuera del vocabulario de sesión (NK11.4)")
    if not _forma_de_registro_valida(crudo):
        raise ErrorRolApendice(
            f"la forma del registro de sesión no casa con tipo {tipo!r} (NK11.4)"
        )
    if tipo not in _ROLES:
        # `sesion` (cabecera) es un registro de sesión válido pero NO un append de rol.
        raise ErrorRolApendice(f"`tipo` {tipo!r} no es un rol de append (cabecera de sesión)")
    return tipo  # type: ignore[return-value]


def tipo_registro_esperado(efecto: EfectoPersistido) -> RolApendice:
    """Rol normativo del append esperado, derivado de sus bytes canónicos (NK11.4).

    Cadena normativa:

    ```
    efecto (APPEND_BACKED REPLAYABLE sobre S)
      -> A = bytes_canonicos_hex == payload_destino   (NK1.5-ter)
      -> registro de sesión válido                    (NK11.4)
      -> `tipo` ∈ {user, assistant, tool_call, tool_result}
    ```

    Es **puro**: no abre, escribe ni repara ningún artefacto; interpreta los bytes
    **sellados** dentro de `U`.

    Args:
        efecto: el efecto persistido cuyo rol se quiere conocer.

    Returns:
        El rol del append (`RolApendice`).

    Raises:
        ErrorRolApendice: cualquier forma que no permita derivar el rol de forma
            inequívoca (fail-closed). El llamador (`validar_U`) lo traduce a
            `INVALID`.
    """
    return _tipo_de_registro(_bytes_del_append(efecto))
