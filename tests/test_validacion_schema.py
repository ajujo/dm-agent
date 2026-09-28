"""Validador puro del dialecto real de `schema` (W8a, NK11.5).

Autoridad: kernel R1-05 NK11.5/R1-05-130/R1-05-145; PLAN §W8a
(`tests/test_validacion_schema.py`). Cubre el dialecto **medido por AST**:
`type`/`properties`/`required`/`additionalProperties:false`/`enum`/`minimum`/
`maximum`/`items`; `integer` no admite `bool` ni `float` fraccionario; `enum` por
valor JSON; keyword desconocido ⇒ error de **configuración**; no inyecta `default`.
"""

from __future__ import annotations

from typing import Any

from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.validacion_schema import (
    KEYWORDS_IGNORADOS,
    KEYWORDS_VALIDACION,
    ResultadoValidacion,
    validar_argumentos_herramienta,
)


class _HerramientaFalsa:
    """Doble mínimo: el validador sólo consume `h.schema`."""

    nombre = "falsa.x"
    descripcion = "doble de test"
    requiere: list[str] = []
    modifica: list[str] = []

    def __init__(self, schema: dict[str, Any]) -> None:
        self.schema = schema

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        return ResultadoHerramienta(ok=True)


_SCHEMA_OBJETO = {
    "type": "object",
    "properties": {
        "campana_id": {"type": "string"},
        "enemigos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "hp_max": {"type": "integer", "minimum": 1},
                },
                "required": ["id", "hp_max"],
                "additionalProperties": False,
            },
        },
        "modo": {"type": "string", "enum": ["facil", "dificil"]},
        "opcional": {"type": "string", "default": "x"},
    },
    "required": ["campana_id"],
    "additionalProperties": False,
}


def _val(schema: dict[str, Any], args: Any) -> ResultadoValidacion:
    return validar_argumentos_herramienta(_HerramientaFalsa(schema), args)


def test_valido_ok() -> None:
    res = _val(_SCHEMA_OBJETO, {"campana_id": "A", "modo": "facil"})
    assert res.ok is True
    assert res.error_configuracion is False


def test_required_ausente_con_ruta() -> None:
    res = _val(_SCHEMA_OBJETO, {"modo": "facil"})
    assert res.ok is False
    assert res.ruta == "campana_id"


def test_propiedad_adicional_prohibida() -> None:
    res = _val(_SCHEMA_OBJETO, {"campana_id": "A", "extra": 1})
    assert res.ok is False
    assert res.ruta == "extra"


def test_tipo_erroneo() -> None:
    res = _val(_SCHEMA_OBJETO, {"campana_id": 7})
    assert res.ok is False
    assert res.ruta == "campana_id"


def test_enteros_no_admiten_bool_ni_float_fraccionario() -> None:
    schema = {"type": "object", "properties": {"n": {"type": "integer"}}}
    assert _val(schema, {"n": True}).ok is False
    assert _val(schema, {"n": 1.5}).ok is False
    assert _val(schema, {"n": 1}).ok is True
    # Un float sin parte fraccionaria cuenta como entero (NK11.5).
    assert _val(schema, {"n": 1.0}).ok is True


def test_number_admite_int() -> None:
    schema = {"type": "object", "properties": {"n": {"type": "number"}}}
    assert _val(schema, {"n": 3}).ok is True
    assert _val(schema, {"n": 3.5}).ok is True
    assert _val(schema, {"n": "3"}).ok is False


def test_enum_por_valor_json() -> None:
    schema = {"type": "object", "properties": {"v": {"enum": [1, "a"]}}}
    assert _val(schema, {"v": 1}).ok is True
    assert _val(schema, {"v": True}).ok is False  # bool != 1 en JSON
    assert _val(schema, {"v": "b"}).ok is False


def test_minimum_y_maximum() -> None:
    schema = {
        "type": "object",
        "properties": {"n": {"type": "integer", "minimum": 1, "maximum": 5}},
    }
    assert _val(schema, {"n": 0}).ok is False
    assert _val(schema, {"n": 6}).ok is False
    assert _val(schema, {"n": 3}).ok is True


def test_recursion_objeto_y_array_con_ruta() -> None:
    res = _val(
        _SCHEMA_OBJETO,
        {"campana_id": "A", "enemigos": [{"id": "g", "hp_max": 0}]},
    )
    assert res.ok is False
    assert res.ruta == "enemigos[0].hp_max"


def test_items_de_strings() -> None:
    schema = {
        "type": "object",
        "properties": {"tags": {"type": "array", "items": {"type": "string"}}},
    }
    assert _val(schema, {"tags": ["a", "b"]}).ok is True
    res = _val(schema, {"tags": ["a", 1]})
    assert res.ok is False
    assert res.ruta == "tags[1]"


def test_keyword_desconocido_es_error_de_configuracion() -> None:
    schema = {"type": "object", "properties": {"x": {"type": "string", "pattern": "^a$"}}}
    res = _val(schema, {"x": "b"})
    assert res.ok is False
    assert res.error_configuracion is True
    assert "pattern" in res.motivo


def test_keyword_desconocido_se_detecta_aunque_el_campo_no_se_aporte() -> None:
    schema = {
        "type": "object",
        "properties": {"x": {"type": "string", "anyOf": [{"type": "string"}]}},
    }
    res = _val(schema, {})
    assert res.ok is False
    assert res.error_configuracion is True


def test_additional_properties_no_booleano_es_configuracion() -> None:
    schema = {"type": "object", "additionalProperties": {"type": "string"}}
    res = _val(schema, {})
    assert res.ok is False
    assert res.error_configuracion is True


def test_items_multiple_no_soportado() -> None:
    schema = {"type": "object", "properties": {"xs": {"type": "array", "items": []}}}
    res = _val(schema, {"xs": []})
    assert res.ok is False
    assert res.error_configuracion is True


def test_no_inyecta_default_y_no_muta_args() -> None:
    schema = {"type": "object", "properties": {"opcional": {"type": "string", "default": "x"}}}
    args: dict[str, Any] = {}
    res = _val(schema, args)
    assert res.ok is True
    assert args == {}, "el validador no debe inyectar `default` ni mutar `args`"


def test_description_ignorada_no_valida() -> None:
    schema = {
        "type": "object",
        "description": "no valida",
        "properties": {"x": {"type": "string", "description": "tampoco"}},
    }
    assert _val(schema, {"x": "v"}).ok is True


def test_args_no_objeto_contra_schema_objeto() -> None:
    assert _val(_SCHEMA_OBJETO, None).ok is False
    assert _val(_SCHEMA_OBJETO, ["no", "objeto"]).ok is False


def test_inventario_de_keywords_documentado() -> None:
    """El conjunto de keywords soportados coincide con el dialecto declarado (NK11.5)."""
    assert {
        "type",
        "properties",
        "required",
        "additionalProperties",
        "enum",
        "minimum",
        "maximum",
        "items",
    } == KEYWORDS_VALIDACION
    assert {"description", "default"} == KEYWORDS_IGNORADOS


def test_validador_puro_es_idempotente_y_determinista() -> None:
    """Mismo `(schema, args)` ⇒ mismo veredicto (sin reloj ni aleatoriedad)."""
    args = {"campana_id": "A", "enemigos": [{"id": "g", "hp_max": 0}]}
    resultados = {
        (_val(_SCHEMA_OBJETO, args).motivo, _val(_SCHEMA_OBJETO, args).ruta) for _ in range(5)
    }
    assert resultados == {("valor menor que el mínimo 1", "enemigos[0].hp_max")}
