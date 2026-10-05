"""W9 — gate estructural de cobertura de tools y pureza de los read-only (D-W9-03).

1. Para cada tool `PUBLIC` del registro **productivo real** debe existir routing W9:
   planner puro (W7 o read-only W9) o, mientras D-W9-03 esté OPEN por el blocker de
   representación de `DOMAIN_TRANSITION_STATE`, estar en la **deuda declarada** (rechazo
   fail-closed en admisión). Una `PUBLIC` nueva fuera de ambos conjuntos ⇒ RED.
2. Las tools declaradas read-only no pueden **escribir** durante el cálculo del plan
   (NK4.7-quater): un bug de clasificación (p. ej. `resumen.*`, que persiste vía el
   resumidor) se detecta comparando el árbol de storage antes/después.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import httpx

from dm_agent.esquemas import Campaña
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.planificacion import ContextoPlanificacion
from dm_agent.herramientas.base import CAPACIDAD_PUBLIC, capacidad_de
from dm_agent.herramientas.planificadores import crear_registro_planificadores
from dm_agent.herramientas.planificadores_lectura import (
    TOOLS_LECTURA,
    crear_registro_planificadores_lectura,
)
from dm_agent.nucleo.bucle import SesionInteractiva

#: Deuda declarada de D-W9-03 (OPEN): `PUBLIC` mutantes cuyo efecto de dominio
#: (`DOMAIN_TRANSITION_STATE`, NK1.7-bis) todavía no tiene representación durable
#: ejecutable en W6. Se rechazan fail-closed en la admisión. **No** es un owner ni una
#: wave: migrar una ⇒ quitarla de aquí; registrar una nueva sin routing ⇒ RED.
DEUDA_DW9_03: frozenset[str] = frozenset()


class _SinRed(httpx.Client):
    def request(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise AssertionError("el montaje no puede hacer red")


def _registro_productivo(tmp_path: Path) -> Any:
    config = tmp_path / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "modelos.json").write_text(
        json.dumps(
            {
                "version": 1,
                "endpoints": {
                    "l": {
                        "base_url": "http://127.0.0.1:1/v1",
                        "tipo": "openai-compatible",
                        "backend": "vllm",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (config / "perfiles.json").write_text(
        json.dumps(
            {"version": 1, "perfiles": {"r": {"endpoint": "l", "modelo": "m", "max_tokens": 8}}}
        ),
        encoding="utf-8",
    )
    (config / "proyecto.json").write_text(
        json.dumps(
            {
                "nombre": "p",
                "perfil_por_defecto": "r",
                "rutas": {"storage": str(tmp_path)},
                "campaña_activa": "c1",
            }
        ),
        encoding="utf-8",
    )
    gestor = GestorEstado(tmp_path)
    gestor.escribir_meta_por_texto("c1", texto_meta_persistido(Campaña(id="c1", nombre="c1")))
    return SesionInteractiva(
        config_dir=config, http_client=_SinRed(), storage_dir=tmp_path, campaña="c1"
    )


def _arbol_hash(raiz: Path) -> str:
    h = hashlib.sha256()
    for ruta in sorted(raiz.rglob("*")):
        if ruta.is_file():
            h.update(str(ruta.relative_to(raiz)).encode("utf-8"))
            h.update(ruta.read_bytes())
    return h.hexdigest()


def test_w9_toda_public_tiene_routing_o_deuda_declarada(tmp_path: Path) -> None:
    si = _registro_productivo(tmp_path)
    registro = si.registro
    routed = (
        {n for n, _ in crear_registro_planificadores(si.gestor).items()}
        | {n for n, _ in crear_registro_planificadores_lectura(registro).items()}
        | set(TOOLS_LECTURA)
    )
    publicas = {
        interno
        for interno in registro._herramientas
        if capacidad_de(registro._herramientas[interno]) == CAPACIDAD_PUBLIC
    }
    sin_routing = publicas - routed
    assert sin_routing <= DEUDA_DW9_03, (
        "PUBLIC sin routing W9 y fuera de la deuda declarada (D-W9-03): "
        f"{sorted(sin_routing - DEUDA_DW9_03)}"
    )
    assert sin_routing == DEUDA_DW9_03, (
        f"deuda D-W9-03 desactualizada: real={sorted(sin_routing)} declarada={sorted(DEUDA_DW9_03)}"
    )


def test_w9_sensibilidad_cobertura_nueva_public_sin_routing() -> None:
    """S3: una `PUBLIC` nueva sin routing no declarada ⇒ el gate se pone RED."""
    sin_routing = {"ficha.leer", "tool.nueva_sin_planner"} - {"ficha.leer"}
    assert not (sin_routing <= DEUDA_DW9_03)


def test_w9_readonly_planners_no_escriben(tmp_path: Path) -> None:
    """S5/§15: el cálculo de un plan read-only no altera el storage (NK4.7-quater)."""
    si = _registro_productivo(tmp_path)
    registro = si.registro
    planes = crear_registro_planificadores_lectura(registro)
    ctx = ContextoPlanificacion("c1", "tx", "c1", timestamp="t")
    antes = _arbol_hash(tmp_path)
    for interno, planificador in planes.items():
        tool = registro.obtener(interno)
        args = _args_minimos(tool.schema)
        inv = Invocacion(
            ordinal=0,
            invocation_id=f"inv-{interno}",
            tool_name=interno,
            args_canonicos=args,
        )
        planificador(ctx, inv)  # no debe escribir
    assert _arbol_hash(tmp_path) == antes


def _args_minimos(schema: dict[str, Any]) -> dict[str, Any]:
    props = schema.get("properties", {})
    out: dict[str, Any] = {}
    for clave in schema.get("required", []):
        tipo = props.get(clave, {}).get("type")
        if clave in ("campaña_id", "campana_id"):
            out[clave] = "c1"
        elif clave == "personaje_id":
            out[clave] = "pj:tyr"
        elif tipo == "integer":
            out[clave] = 1
        elif tipo == "array":
            out[clave] = []
        elif tipo == "object":
            out[clave] = {}
        elif tipo == "boolean":
            out[clave] = False
        else:
            out[clave] = "x"
    return out
