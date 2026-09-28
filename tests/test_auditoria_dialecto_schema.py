"""Auditoría AST del dialecto real de schema y de la pureza de la FASE 0 (W8a).

Autoridad: kernel R1-05 NK11.5/R1-05-130/R1-05-145; PLAN §W8a
(`tests/test_auditoria_dialecto_schema.py`). Dos propiedades:

1. **Inventario real medido por AST**: ningún `schema` de herramienta usa keywords
   fuera del dialecto soportado (0 ocurrencias de `minItems`/`pattern`/`$ref`/…).
2. **Pureza de W8a**: `validacion_schema.py` no lee disco ni llama a escritura,
   ejecución o `BEGIN`; el seam `resolver`/`validar_argumentos` del registro no
   despacha ni ejecuta.
"""

from __future__ import annotations

import ast
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
_HERRAMIENTAS = _SRC / "herramientas"
_VALIDACION = _HERRAMIENTAS / "validacion_schema.py"
_REGISTRO = _HERRAMIENTAS / "registro.py"

#: Keywords del dialecto soportado + los que se ignoran (no validan ni inyectan).
_SOPORTADOS = {
    "type",
    "properties",
    "required",
    "additionalProperties",
    "enum",
    "minimum",
    "maximum",
    "items",
    "description",
    "default",
}

#: Prefijos de import que la capa FASE 0 no puede tocar (pureza read-only).
_MODULOS_PROHIBIDOS = (
    "dm_agent.persistencia",
    "dm_agent.memoria",
    "dm_agent.estado",
    "dm_agent.nucleo",
    "os",
    "shutil",
    "subprocess",
)

#: Llamadas prohibidas en la ruta read-only.
_LLAMADAS_PROHIBIDAS = (
    "open",
    "write",
    "write_text",
    "write_bytes",
    "append",
    "begin",
    "begin_unidad",
    "ejecutar",
    "dispatch",
    "dispatch_api",
    "publicar",
    "emitir",
    "uuid4",
    "now",
    "utcnow",
)


def _modulos_de(nombre: str) -> list[Path]:
    return sorted((_HERRAMIENTAS).glob(nombre))


def _asignaciones_modulo(arbol: ast.Module) -> dict[str, ast.expr]:
    """Mapa nombre-de-módulo → expresión, para resolver sub-schemas por `Name`."""
    mapa: dict[str, ast.expr] = {}
    for nodo in arbol.body:
        if isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
            mapa[nodo.target.id] = nodo.value  # type: ignore[assignment]
        elif isinstance(nodo, ast.Assign):
            for objetivo in nodo.targets:
                if isinstance(objetivo, ast.Name):
                    mapa[objetivo.id] = nodo.value
    return mapa


def _resolver(nodo: ast.expr | None, mapa: dict[str, ast.expr]) -> ast.expr | None:
    if isinstance(nodo, ast.Name):
        return mapa.get(nodo.id)
    return nodo


def _nodos_schema(schema: ast.expr | None, mapa: dict[str, ast.expr]) -> list[ast.Dict]:
    """Nodos que ocupan posición de schema (raíz, `properties.*`, `items`)."""
    schema = _resolver(schema, mapa)
    if not isinstance(schema, ast.Dict):
        return []
    nodos = [schema]
    for clave, valor in zip(schema.keys, schema.values, strict=True):
        nombre = clave.value if isinstance(clave, ast.Constant) else None
        if nombre == "properties":
            valor = _resolver(valor, mapa)
            if isinstance(valor, ast.Dict):
                for sub in valor.values:
                    nodos.extend(_nodos_schema(sub, mapa))
        elif nombre == "items":
            nodos.extend(_nodos_schema(valor, mapa))
    return nodos


def _schemas_de(arbol: ast.Module) -> list[ast.expr]:
    schemas: list[ast.expr] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
            if nodo.target.id == "schema" and nodo.value is not None:
                schemas.append(nodo.value)
        elif isinstance(nodo, ast.Assign):
            for objetivo in nodo.targets:
                if (
                    getattr(objetivo, "id", None) == "schema"
                    or getattr(objetivo, "attr", None) == "schema"
                ):
                    schemas.append(nodo.value)
    return schemas


def _keywords_de_schema() -> set[str]:
    encontrados: set[str] = set()
    for ruta in _modulos_de("*.py"):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        mapa = _asignaciones_modulo(arbol)
        for schema in _schemas_de(arbol):
            for nodo in _nodos_schema(schema, mapa):
                for clave in nodo.keys:
                    if isinstance(clave, ast.Constant) and isinstance(clave.value, str):
                        encontrados.add(clave.value)
    return encontrados


def _nombre_llamada(nodo: ast.Call) -> str:
    func = nodo.func
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


def _funciones(arbol: ast.Module) -> dict[str, ast.FunctionDef]:
    return {n.name: n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef)}


def test_inventario_real_del_dialecto_no_tiene_keywords_no_soportados() -> None:
    """El árbol real sólo usa el dialecto soportado (NK11.5, inventario AST)."""
    encontrados = _keywords_de_schema()
    no_soportados = sorted(encontrados - _SOPORTADOS)
    assert no_soportados == [], (
        f"keywords de schema no soportados en el árbol real: {no_soportados}. "
        "Un keyword nuevo obliga a implementarlo o a no introducirlo (R1-05-130)."
    )
    # Anclas del dialecto realmente presente (si desaparecieran, la auditoría sería vacua).
    assert {"type", "properties", "required"} <= encontrados


def test_validacion_schema_no_importa_nada_que_escriba_o_lea_disco() -> None:
    arbol = ast.parse(_VALIDACION.read_text(encoding="utf-8"), filename=str(_VALIDACION))
    importados: list[str] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            importados.extend(alias.name for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            importados.append(nodo.module)
    for modulo in importados:
        assert not modulo.startswith(_MODULOS_PROHIBIDOS), (
            f"validacion_schema.py importa {modulo!r}: la FASE 0 es read-only (NK11.1)"
        )


def test_validacion_schema_no_llama_a_escritura_ejecucion_ni_begin() -> None:
    arbol = ast.parse(_VALIDACION.read_text(encoding="utf-8"), filename=str(_VALIDACION))
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Call):
            llamada = _nombre_llamada(nodo)
            assert llamada not in _LLAMADAS_PROHIBIDAS, (
                f"validacion_schema.py llama a {llamada!r}: la FASE 0 no escribe, no ejecuta "
                "y no abre transacción (NK11.1)"
            )


def test_seam_fase0_del_registro_no_despacha_ni_ejecuta() -> None:
    arbol = ast.parse(_REGISTRO.read_text(encoding="utf-8"), filename=str(_REGISTRO))
    funciones = _funciones(arbol)
    for nombre in ("resolver", "validar_argumentos"):
        nodo = funciones[nombre]
        for sub in ast.walk(nodo):
            if isinstance(sub, ast.Call):
                llamada = _nombre_llamada(sub)
                assert llamada not in ("ejecutar", "dispatch", "dispatch_api", "open", "write"), (
                    f"registro.{nombre} llama a {llamada!r}: el seam FASE 0 es read-only"
                )


def test_w8b_introduce_capacidad_y_gate() -> None:
    """W8b introduce capacidad/gate en `registro.py`; `validacion_schema.py` sigue puro.

    El validador de W8a (bloque A) no conoce capacidad ni binding: el gate y el binding
    viven en el borde de despacho (`registro.py`), no en el validador (NK11.5).
    """
    terminos = ("capacidad", "INTERNAL", "PUBLIC", "HerramientaNoAccesible", "binding_campana")
    registro = _REGISTRO.read_text(encoding="utf-8")
    for termino in terminos:
        assert termino in registro, (
            f"registro.py no contiene {termino!r}: W8b debe introducir la capacidad/gate"
        )
    validacion = _VALIDACION.read_text(encoding="utf-8")
    for termino in terminos:
        assert termino not in validacion, (
            f"validacion_schema.py contiene {termino!r}: el validador W8a es puro y no "
            "conoce capacidad/binding (NK11.5)"
        )


def test_seam_fase0_del_registro_usa_el_validador_autoritativo() -> None:
    """El seam `validar_argumentos` invoca el único validador (NK11.5/R1-05-145)."""
    arbol = ast.parse(_REGISTRO.read_text(encoding="utf-8"), filename=str(_REGISTRO))
    nodo = _funciones(arbol)["validar_argumentos"]
    llamadas = {_nombre_llamada(sub) for sub in ast.walk(nodo) if isinstance(sub, ast.Call)}
    assert "validar_argumentos_herramienta" in llamadas


def test_dispatch_productivo_no_valida_aun_schema_w8b() -> None:
    """Frontera W8a→W8b: el `dispatch` productivo aún **no** valida schema.

    W8a no introduce consumidor productivo (PLAN §W8a rollback); la integración del
    validador en el despacho llega con el gate de exposición en W8b. Si alguien la
    adelanta a W8a, este test lo delata.
    """
    arbol = ast.parse(_REGISTRO.read_text(encoding="utf-8"), filename=str(_REGISTRO))
    nodo = _funciones(arbol)["dispatch"]
    llamadas = {_nombre_llamada(sub) for sub in ast.walk(nodo) if isinstance(sub, ast.Call)}
    assert "validar_argumentos_herramienta" not in llamadas
