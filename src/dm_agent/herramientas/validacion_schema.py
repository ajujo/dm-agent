"""Validador **puro** del dialecto real de `schema` de herramientas (W8a, NK11.5).

Es el **único** validador autoritativo de FASE 0 (bloque A). Lo usan los dos puntos
del kernel: la FASE 0 read-only, antes de `BEGIN`, y el `dispatch` del registro,
como defensa en profundidad, **sobre el mismo objeto `h`** (R1-05-145).

Propiedades exigidas por el kernel
----------------------------------
- **Puro**: no lee disco, no consulta `ctx`, no usa reloj, **no muta `args`** y **no
  inyecta `default`**.
- **Dialecto real medido por AST** (`NK11.5`): `type`, `properties`, `required`,
  `additionalProperties` (sólo `false`), `enum`, `minimum`, `maximum`, `items`
  (sólo sub-schema único). `description`/`default` no validan.
- **Fail-closed ante keyword desconocido**: error de **configuración** (no de
  argumentos); nunca validación parcial silenciosa (R1-05-130).

Autoridad: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK11.5) y PLAN §W8a.
No hay dependencias nuevas (`jsonschema` no está instalado; pydantic no valida un
`schema` dict arbitrario sin perder `additionalProperties`/`enum`/cotas).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from dm_agent.herramientas.base import Herramienta

#: Keywords con semántica de validación soportadas (inventario AST real).
KEYWORDS_VALIDACION: frozenset[str] = frozenset(
    {
        "type",
        "properties",
        "required",
        "additionalProperties",
        "enum",
        "minimum",
        "maximum",
        "items",
    }
)

#: Keywords presentes en el árbol que **no** validan ni se inyectan.
KEYWORDS_IGNORADOS: frozenset[str] = frozenset({"description", "default"})

_SOPORTADOS = KEYWORDS_VALIDACION | KEYWORDS_IGNORADOS

_TIPOS = frozenset({"object", "string", "integer", "number", "boolean", "array"})


@dataclass(frozen=True, slots=True)
class ResultadoValidacion:
    """Veredicto del validador: `OK` o `ERROR(motivo, ruta)`.

    `error_configuracion` distingue un `schema` inválido (keyword desconocido,
    `additionalProperties` no booleano, etc.) de unos argumentos inválidos: el
    primero es un defecto de la herramienta, no de la petición.
    """

    ok: bool
    motivo: str = ""
    ruta: str = ""
    error_configuracion: bool = False

    def mensaje(self) -> str:
        """Representación legible para `ResultadoHerramienta.errores`."""
        if self.ok:
            return "argumentos válidos"
        if self.ruta:
            return f"{self.motivo} en {self.ruta!r}"
        return self.motivo


def _ok() -> ResultadoValidacion:
    return ResultadoValidacion(ok=True)


def _error(motivo: str, ruta: str = "") -> ResultadoValidacion:
    return ResultadoValidacion(ok=False, motivo=motivo, ruta=ruta)


def _error_config(motivo: str, ruta: str = "") -> ResultadoValidacion:
    return ResultadoValidacion(ok=False, motivo=motivo, ruta=ruta, error_configuracion=True)


def _unir(ruta: str, campo: str) -> str:
    return f"{ruta}.{campo}" if ruta else campo


# --------------------------------------------------------------------------- #
# Auditoría estática del schema (fail-closed ante keyword desconocido)
# --------------------------------------------------------------------------- #


def _auditar_schema(schema: Any, ruta: str) -> ResultadoValidacion | None:
    """Recorre el schema completo; devuelve error de configuración o `None`.

    No depende de `args`: un keyword no soportado en cualquier sub-schema debe
    fallar cerrado aunque esos argumentos no se hayan aportado.
    """
    if not isinstance(schema, dict):
        return _error_config("el schema de un nodo no es un objeto", ruta)
    for keyword in schema:
        if keyword not in _SOPORTADOS:
            return _error_config(
                f"keyword de schema no soportado: {keyword!r} (fail-closed, NK11.5)",
                _unir(ruta, keyword),
            )
    tipo = schema.get("type")
    if tipo is not None and (not isinstance(tipo, str) or tipo not in _TIPOS):
        return _error_config(f"tipo de schema no soportado: {tipo!r}", _unir(ruta, "type"))
    if "properties" in schema:
        propiedades = schema["properties"]
        if not isinstance(propiedades, dict):
            return _error_config("'properties' debe ser un objeto", _unir(ruta, "properties"))
        for nombre, sub in propiedades.items():
            error = _auditar_schema(sub, _unir(ruta, nombre))
            if error is not None:
                return error
    if "required" in schema:
        requeridos = schema["required"]
        if not isinstance(requeridos, list) or any(not isinstance(c, str) for c in requeridos):
            return _error_config(
                "'required' debe ser una lista de cadenas", _unir(ruta, "required")
            )
    if "additionalProperties" in schema and schema["additionalProperties"] is not False:
        return _error_config(
            "'additionalProperties' sólo se admite como false", _unir(ruta, "additionalProperties")
        )
    if "enum" in schema and not isinstance(schema["enum"], list):
        return _error_config("'enum' debe ser una lista", _unir(ruta, "enum"))
    for cota in ("minimum", "maximum"):
        if cota in schema and (
            isinstance(schema[cota], bool) or not isinstance(schema[cota], (int, float))
        ):
            return _error_config(f"'{cota}' debe ser un número", _unir(ruta, cota))
    if "items" in schema:
        if not isinstance(schema["items"], dict):
            return _error_config("'items' debe ser un sub-schema único", _unir(ruta, "items"))
        error = _auditar_schema(schema["items"], f"{ruta}[]")
        if error is not None:
            return error
    return None


# --------------------------------------------------------------------------- #
# Validación de argumentos
# --------------------------------------------------------------------------- #


def _es_entero(valor: Any) -> bool:
    """`int` sin `bool`; un `float` sin parte fraccionaria cuenta como entero."""
    if isinstance(valor, bool):
        return False
    if isinstance(valor, int):
        return True
    return isinstance(valor, float) and valor.is_integer()


def _es_numero(valor: Any) -> bool:
    return not isinstance(valor, bool) and isinstance(valor, (int, float))


def _tipo_ok(tipo: str, valor: Any) -> bool:
    if tipo == "object":
        return isinstance(valor, dict)
    if tipo == "string":
        return isinstance(valor, str)
    if tipo == "integer":
        return _es_entero(valor)
    if tipo == "number":
        return _es_numero(valor)
    if tipo == "boolean":
        return isinstance(valor, bool)
    if tipo == "array":
        return isinstance(valor, list)
    return False  # pragma: no cover - _auditar_schema ya rechazó tipos no soportados


def _igual_json(a: Any, b: Any) -> bool:
    """Igualdad por valor JSON: `true != 1`; `1 == 1.0`."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if type(a) is not type(b):
        return False
    return bool(a == b)


def _validar(schema: dict[str, Any], valor: Any, ruta: str) -> ResultadoValidacion | None:
    """Valida `valor` contra un schema ya auditado; devuelve error o `None`."""
    tipo = schema.get("type")
    if tipo is not None and not _tipo_ok(tipo, valor):
        return _error(f"tipo esperado {tipo!r}", ruta)
    if "enum" in schema and not any(_igual_json(valor, permitido) for permitido in schema["enum"]):
        return _error("valor fuera del enum permitido", ruta)
    if _es_numero(valor):
        if "minimum" in schema and valor < schema["minimum"]:
            return _error(f"valor menor que el mínimo {schema['minimum']!r}", ruta)
        if "maximum" in schema and valor > schema["maximum"]:
            return _error(f"valor mayor que el máximo {schema['maximum']!r}", ruta)
    if isinstance(valor, dict):
        propiedades: dict[str, Any] = schema.get("properties", {})
        requeridos: list[str] = schema.get("required", [])
        for campo in requeridos:
            if campo not in valor:
                return _error("campo requerido ausente", _unir(ruta, campo))
        for campo, sub in propiedades.items():
            if campo in valor:
                error = _validar(sub, valor[campo], _unir(ruta, campo))
                if error is not None:
                    return error
        if schema.get("additionalProperties", True) is False:
            for campo in valor:
                if campo not in propiedades:
                    return _error("propiedad adicional no permitida", _unir(ruta, campo))
    if isinstance(valor, list) and "items" in schema:
        for indice, item in enumerate(valor):
            error = _validar(schema["items"], item, f"{ruta}[{indice}]")
            if error is not None:
                return error
    return None


def validar_argumentos_herramienta(h: Herramienta, args: dict[str, Any]) -> ResultadoValidacion:
    """Valida `args` contra `h.schema` (FASE 0, bloque A; NK11.5).

    Devuelve `OK` o `ERROR(motivo, ruta)`. Es **puro** y **read-only**: no toca
    disco, `ctx`, reloj ni muta `args`. No inyecta `default`. Un `schema` con
    keyword no soportado produce un error de **configuración** (fail-closed).
    """
    schema = getattr(h, "schema", None)
    error = _auditar_schema(schema, "")
    if error is not None:
        return error
    assert isinstance(schema, dict)  # garantizado por _auditar_schema
    error = _validar(schema, args, "")
    if error is not None:
        return error
    return _ok()
