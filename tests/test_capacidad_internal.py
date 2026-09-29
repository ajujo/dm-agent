"""W8b — capacidad PUBLIC/INTERNAL, gate EXTERNAL y borde `dispatch_api` (NK11.1).

Autoridad: kernel R1-05 NK11.1 (bloques A/B/C/D), NK11.5, NK11.8 e I-W13; PLAN §W8b.
W8a congeló el validador puro y el seam read-only; W8b añade capacidad, gate, filtro de
vocabulario externo, binding de campaña y el cableado del validador en `dispatch_api`.

Propiedades que fija este fichero:
- la capacidad es una propiedad **de la tool**, no del nombre;
- `esquemas_disponibles` es el vocabulario externo y omite `INTERNAL`;
- el gate precede a schema, a `disponible` y a `ejecutar` (cero escrituras, cero efectos);
- `dispatch_api` reutiliza el **mismo** validador de W8a (equivalencia de veredicto);
- la vía programática `capacidad=INTERNAL` ejecuta; la externa rechaza;
- W9 (`agente.py`/`bucle.py`) queda intacto.
"""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from dm_agent.herramientas.base import (
    CAPACIDAD_INTERNAL,
    CAPACIDAD_PUBLIC,
    ResultadoHerramienta,
    capacidad_de,
)
from dm_agent.herramientas.registro import (
    HerramientaNoAccesible,
    RegistroHerramientas,
)
from dm_agent.herramientas.turno import TurnoConfirmar
from dm_agent.herramientas.validacion_schema import validar_argumentos_herramienta

_SCHEMA_ESTRICTO: dict[str, Any] = {
    "type": "object",
    "properties": {
        "campaña_id": {"type": "string"},
        "n": {"type": "integer", "minimum": 1},
        "modo": {"type": "string", "enum": ["a", "b"]},
    },
    "required": ["campaña_id"],
    "additionalProperties": False,
}


class _ToolContada:
    """Doble público con contador de ejecuciones; nunca escribe si no se lo pide."""

    descripcion = "doble contada"
    requiere: list[str] = []
    modifica: list[str] = []

    def __init__(
        self,
        nombre: str,
        *,
        schema: dict[str, Any] | None = None,
        capacidad: str | None = None,
        disponible: bool = True,
        sentinela: Path | None = None,
    ) -> None:
        self.nombre = nombre
        self.schema = schema if schema is not None else {"type": "object"}
        if capacidad is not None:
            self.capacidad = capacidad
        self._disponible = disponible
        self._sentinela = sentinela
        self.ejecuciones = 0
        self.llamadas: list[dict[str, Any]] = []

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return self._disponible, "" if self._disponible else "no disponible en el doble"

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        self.ejecuciones += 1
        self.llamadas.append(dict(args))
        if self._sentinela is not None:
            self._sentinela.write_text("ejecutada", encoding="utf-8")
        return ResultadoHerramienta(ok=True, datos={"args": dict(args)})


def _registro(*tools: _ToolContada) -> RegistroHerramientas:
    registro = RegistroHerramientas()
    for tool in tools:
        registro.registrar(tool)
    return registro


# --------------------------------------------------------------------------- #
# Modelo de capacidad
# --------------------------------------------------------------------------- #


def test_default_capacidad_public() -> None:
    """Una tool sin `capacidad` declarada es `PUBLIC` (default que no rompe nada)."""
    tool = _ToolContada("falsa.publica")
    assert not hasattr(tool, "capacidad")
    assert capacidad_de(tool) == CAPACIDAD_PUBLIC


def test_turno_confirmar_es_internal() -> None:
    assert capacidad_de(TurnoConfirmar) == CAPACIDAD_INTERNAL
    assert TurnoConfirmar.capacidad == "INTERNAL"


def test_capacidad_es_de_la_tool_no_del_nombre(tmp_path: Path) -> None:
    """El filtro es por `capacidad`, no por el nombre: un nombre «internal» es PUBLIC."""
    publica = _ToolContada("internal.looking")
    oculta = _ToolContada("falsa.oculta", capacidad=CAPACIDAD_INTERNAL)
    registro = _registro(publica, oculta)
    nombres = {e["function"]["name"] for e in registro.esquemas_disponibles(None)}
    assert "internal_looking" in nombres
    assert "falsa_oculta" not in nombres


def test_filtro_por_capacidad_no_por_nombre() -> None:
    """No hay lista negra de nombres: el vocabulario externo es exactamente PUBLIC."""
    publicas = [_ToolContada(f"p{i}.x") for i in range(3)]
    internas = [_ToolContada(f"i{i}.x", capacidad=CAPACIDAD_INTERNAL) for i in range(2)]
    registro = _registro(*publicas, *internas)
    externos = {e["function"]["name"] for e in registro.esquemas_disponibles(None)}
    esperado = {f"p{i}_x" for i in range(3)}
    assert externos == esperado


# --------------------------------------------------------------------------- #
# Gate EXTERNAL (bloque B)
# --------------------------------------------------------------------------- #


def test_dispatch_api_externo_rechaza_internal() -> None:
    tool = _ToolContada("falsa.internal", capacidad=CAPACIDAD_INTERNAL)
    registro = _registro(tool)
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("falsa_internal", ctx=None)
    assert tool.ejecuciones == 0


def test_gate_cubre_dos_vocabularios() -> None:
    """La tool se rechaza tanto por nombre API como por nombre interno."""
    tool = _ToolContada("falsa.internal", capacidad=CAPACIDAD_INTERNAL)
    registro = _registro(tool)
    for nombre in ("falsa_internal", "falsa.internal"):
        with pytest.raises(HerramientaNoAccesible):
            registro.dispatch_api(nombre, ctx=None)
    assert tool.ejecuciones == 0


def test_gate_precede_a_schema_y_ejecucion() -> None:
    """Capacidad antes de schema: args inválidos no cambian el rechazo (NK11.1)."""
    tool = _ToolContada("falsa.internal", schema=_SCHEMA_ESTRICTO, capacidad=CAPACIDAD_INTERNAL)
    registro = _registro(tool)
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("falsa_internal", ctx=None, basura=1)
    assert tool.ejecuciones == 0


def test_payload_capacidad_no_eleva_a_internal() -> None:
    """C-W8B-01: una clave `capacidad` del payload NO es autorización.

    `dispatch_api` no tiene parámetro de capacidad; la clave cae en `args` y la tool
    INTERNAL se rechaza por el gate EXTERNAL (o el schema la rechaza), sin ejecutar.
    """
    interna = _ToolContada(
        "falsa.internal", schema={"type": "object"}, capacidad=CAPACIDAD_INTERNAL
    )
    publica = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO)
    registro = _registro(interna, publica)
    # Tool INTERNAL: el gate estructural la rechaza antes de mirar el payload.
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("falsa_internal", None, **{"capacidad": "INTERNAL"})
    assert interna.ejecuciones == 0
    # Tool PUBLIC con schema cerrado: `capacidad` es una propiedad extra ⇒ schema reject.
    resultado = registro.dispatch_api(
        "falsa_publica", None, **{"capacidad": "INTERNAL", "campaña_id": "A"}
    )
    assert resultado.ok is False
    assert publica.ejecuciones == 0


def test_dispatch_interno_hardcodea_internal() -> None:
    """La vía INTERNAL es un método separado, no un valor de payload."""
    tool = _ToolContada("falsa.internal", schema={"type": "object"}, capacidad=CAPACIDAD_INTERNAL)
    registro = _registro(tool)
    assert registro.dispatch_interno("falsa_internal", SimpleNamespace(campaña_id="A")).ok is True
    assert tool.ejecuciones == 1


def test_esquemas_externos_omiten_internal() -> None:
    tool = _ToolContada("falsa.internal", capacidad=CAPACIDAD_INTERNAL)
    registro = _registro(tool)
    nombres = {e["function"]["name"] for e in registro.esquemas_disponibles(None)}
    assert "falsa_internal" not in nombres


# --------------------------------------------------------------------------- #
# Validador W8a en dispatch_api (bloques A/E)
# --------------------------------------------------------------------------- #


def test_dispatch_api_usa_validador_w8a() -> None:
    tool = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO)
    registro = _registro(tool)
    resultado = registro.dispatch_api("falsa_publica", ctx=None, campaña_id=7)
    assert resultado.ok is False
    assert resultado.errores == [validar_argumentos_herramienta(tool, {"campaña_id": 7}).mensaje()]
    assert tool.ejecuciones == 0


@pytest.mark.parametrize(
    "args",
    [
        {"campaña_id": "A"},
        {"campaña_id": "A", "n": 1},
        {"campaña_id": "A", "n": 0},
        {"campaña_id": "A", "modo": "c"},
        {"campaña_id": 7},
        {"extra": 1},
        {},
    ],
)
def test_equivalencia_schema_fase0_dispatch(args: dict[str, Any]) -> None:
    """Mismo `(schema, args)` ⇒ mismo veredicto de schema en el seam y en `dispatch_api`."""
    tool = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO)
    registro = _registro(tool)
    # Autoridad presente para que el binding no enmascare el veredicto de schema.
    ctx = SimpleNamespace(campaña_id="A")
    fase0 = registro.validar_argumentos("falsa_publica", args)
    despacho = registro.dispatch_api("falsa_publica", ctx, **args)
    # Sin fallo de capacidad/binding, el veredicto de schema manda: si FASE 0 rechaza,
    # dispatch_api rechaza; si FASE 0 acepta, dispatch_api llega a ejecutar (ok=True).
    assert despacho.ok is fase0.ok


def test_dispatch_interno_legacy_sin_schema() -> None:
    """`dispatch` (interno) no valida schema: admite kwargs internos como `_hp_antes`."""
    tool = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO)
    registro = _registro(tool)
    resultado = registro.dispatch("falsa.publica", ctx=None, _hp_antes=10, cualquiera=1)
    assert resultado.ok is True
    assert tool.llamadas == [{"_hp_antes": 10, "cualquiera": 1}]


def test_orden_de_checks() -> None:
    """Capacidad (B) precede a schema (A); schema precede a ejecución."""
    interna = _ToolContada("falsa.internal", schema=_SCHEMA_ESTRICTO, capacidad=CAPACIDAD_INTERNAL)
    publica = _ToolContada("falsa.rara", schema=_SCHEMA_ESTRICTO)
    registro = _registro(interna, publica)
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("falsa_internal", ctx=None, campaña_id=7)
    assert registro.dispatch_api("falsa_rara", ctx=None, campaña_id=7).ok is False
    assert interna.ejecuciones == 0 and publica.ejecuciones == 0


# --------------------------------------------------------------------------- #
# Binding de campaña en el borde (bloque C)
# --------------------------------------------------------------------------- #


def test_binding_mismatch_rechaza_pre_efecto() -> None:
    tool = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO)
    registro = _registro(tool)
    ctx = SimpleNamespace(campaña_id="A")
    resultado = registro.dispatch_api("falsa_publica", ctx, campaña_id="B")
    assert resultado.ok is False
    assert any("RECHAZO_IDENTIDAD" in e for e in resultado.errores)
    assert tool.ejecuciones == 0


def test_binding_match_ejecuta() -> None:
    tool = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO)
    registro = _registro(tool)
    ctx = SimpleNamespace(campaña_id="A")
    resultado = registro.dispatch_api("falsa_publica", ctx, campaña_id="A")
    assert resultado.ok is True
    assert tool.ejecuciones == 1


def test_autoridad_de_tx_manda_sobre_runtime() -> None:
    tool = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO)
    registro = _registro(tool)
    ctx = SimpleNamespace(tx=SimpleNamespace(campaña_id="U"), campaña_id="runtime")
    assert registro.dispatch_api("falsa_publica", ctx, campaña_id="U").ok is True
    assert registro.dispatch_api("falsa_publica", ctx, campaña_id="runtime").ok is False


# --------------------------------------------------------------------------- #
# Precondición (bloque D) y vía INTERNAL (F)
# --------------------------------------------------------------------------- #


def test_precondition_before_execute() -> None:
    tool = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO, disponible=False)
    registro = _registro(tool)
    resultado = registro.dispatch_api(
        "falsa_publica", SimpleNamespace(campaña_id="A"), campaña_id="A"
    )
    assert resultado.ok is False
    assert any("no disponible" in e for e in resultado.errores)
    assert tool.ejecuciones == 0


def test_via_interna_ejecuta_internal() -> None:
    tool = _ToolContada("falsa.internal", schema={"type": "object"}, capacidad=CAPACIDAD_INTERNAL)
    registro = _registro(tool)
    resultado = registro.dispatch_interno(
        "falsa_internal", SimpleNamespace(campaña_id="A"), cualquier=1
    )
    assert resultado.ok is True
    assert tool.ejecuciones == 1


def test_via_interna_por_nombre_interno() -> None:
    tool = _ToolContada("falsa.internal", schema={"type": "object"}, capacidad=CAPACIDAD_INTERNAL)
    registro = _registro(tool)
    resultado = registro.dispatch_interno("falsa.internal", SimpleNamespace(campaña_id="A"))
    assert resultado.ok is True


# --------------------------------------------------------------------------- #
# turno.confirmar (NK11.8): registrada INTERNAL, invisible externo
# --------------------------------------------------------------------------- #


def test_turno_confirmar_registrada_internal(tmp_path: Path) -> None:
    registro = RegistroHerramientas()
    tool = TurnoConfirmar.desde_raiz(tmp_path)
    registro.registrar(tool)
    assert "turno.confirmar" in registro
    assert registro.nombre_api_a_interno("turno_confirmar") == "turno.confirmar"


def test_turno_confirmar_invisible_y_rechazada_externamente(tmp_path: Path) -> None:
    registro = RegistroHerramientas()
    registro.registrar(TurnoConfirmar.desde_raiz(tmp_path))
    assert "turno_confirmar" not in {
        e["function"]["name"] for e in registro.esquemas_disponibles(None)
    }
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("turno_confirmar", ctx=None)
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("turno.confirmar", ctx=None)


# --------------------------------------------------------------------------- #
# Cero ejecución / cero escritura en todo rechazo
# --------------------------------------------------------------------------- #


def test_rechazos_cero_ejecucion(tmp_path: Path) -> None:
    sentinela = tmp_path / "efecto.txt"
    publica = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO, sentinela=sentinela)
    disponible_falso = _ToolContada("falsa.nodisp", schema=_SCHEMA_ESTRICTO, disponible=False)
    interna = _ToolContada("falsa.internal", schema=_SCHEMA_ESTRICTO, capacidad=CAPACIDAD_INTERNAL)
    registro = _registro(publica, disponible_falso, interna)

    with pytest.raises(KeyError):
        registro.dispatch_api("no_existe", ctx=None)
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("falsa_internal", ctx=None)
    assert registro.dispatch_api("falsa_publica", ctx=None, campaña_id=7).ok is False
    assert registro.dispatch_api("falsa_nodisp", ctx=None, campaña_id="A").ok is False
    assert (
        registro.dispatch_api("falsa_publica", SimpleNamespace(campaña_id="A"), campaña_id="B").ok
        is False
    )

    assert publica.ejecuciones == 0
    assert disponible_falso.ejecuciones == 0
    assert interna.ejecuciones == 0
    assert not sentinela.exists(), "un rechazo ejecutó la tool (escribió la sentinela)"


def test_autoridad_ausente_fail_closed() -> None:
    """C-W8B-02: un claim de campaña sin autoridad no ejecuta (fail-closed)."""
    tool = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO)
    registro = _registro(tool)
    resultado = registro.dispatch_api("falsa_publica", ctx=None, campaña_id="B")
    assert resultado.ok is False
    assert any("RECHAZO_IDENTIDAD" in e for e in resultado.errores)
    assert tool.ejecuciones == 0
    # Una tool sin claim de identidad y sin exigencia sí ejecuta con ctx=None.
    abierta = _ToolContada("falsa.abierta", schema={"type": "object"})
    registro2 = _registro(abierta)
    assert registro2.dispatch_api("falsa_abierta", ctx=None).ok is True


def test_autoridad_de_registro_permite_el_borde_legacy() -> None:
    """El runtime resuelto fijado en el registro autoriza el borde con `ctx=None`."""
    tool = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO)
    registro = _registro(tool)
    registro.campaña_autoridad = "A"
    assert registro.dispatch_api("falsa_publica", ctx=None, campaña_id="A").ok is True
    assert registro.dispatch_api("falsa_publica", ctx=None, campaña_id="B").ok is False


def test_rechazo_no_usa_primitivas_de_escritura(tmp_path: Path, monkeypatch: Any) -> None:
    """Oráculo independiente de ruta: ningún rechazo abre o escribe un fichero."""
    llamadas: list[str] = []

    def _prohibido(nombre: str) -> Any:
        def _fallar(*_a: Any, **_k: Any) -> Any:
            llamadas.append(nombre)
            raise AssertionError(f"un rechazo usó una primitiva de escritura: {nombre}")

        return _fallar

    monkeypatch.setattr("builtins.open", _prohibido("open"))
    monkeypatch.setattr(Path, "write_text", _prohibido("Path.write_text"))
    monkeypatch.setattr(Path, "write_bytes", _prohibido("Path.write_bytes"))
    monkeypatch.setattr(Path, "mkdir", _prohibido("Path.mkdir"))
    monkeypatch.setattr(Path, "unlink", _prohibido("Path.unlink"))
    monkeypatch.setattr(os, "replace", _prohibido("os.replace"))
    monkeypatch.setattr(os, "rename", _prohibido("os.rename"))
    monkeypatch.setattr(os, "link", _prohibido("os.link"))
    monkeypatch.setattr(os, "symlink", _prohibido("os.symlink"))

    publica = _ToolContada("falsa.publica", schema=_SCHEMA_ESTRICTO, sentinela=None)
    interna = _ToolContada("falsa.internal", schema=_SCHEMA_ESTRICTO, capacidad=CAPACIDAD_INTERNAL)
    registro = _registro(publica, interna)
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("falsa_internal", ctx=None)
    assert registro.dispatch_api("falsa_publica", ctx=None, campaña_id=7).ok is False
    assert registro.dispatch_api("falsa_publica", ctx=None, campaña_id="A").ok is False
    assert publica.ejecuciones == 0 and interna.ejecuciones == 0
    assert llamadas == []


# --------------------------------------------------------------------------- #
# Frontera W8b -> W9 (cruce legítimo por diseño de la wave)
# --------------------------------------------------------------------------- #


def test_w9_cruza_frontera_sin_gate_externo() -> None:
    """W9 conecta ctx.tx/JOIN y FASE 0 al bucle, pero el gate EXTERNAL permanece.

    W8b dejó el registro INTERNAL probado y sin uso productivo ("registra pero no
    rutea"); W9 implementa ese routing. Es un **cruce legítimo** de la frontera: el bucle
    pasa a importar el binding (FASE 0 bloque C) y el turno durable. Lo que **no** cambia
    es la garantía del gate: el bucle externo no llama a `dispatch_interno` ni nombra
    `turno.confirmar` como vía de ejecución (el COMMIT lo despacha el coordinador, W5).
    """
    nucleo = Path(__file__).resolve().parents[1] / "src" / "dm_agent" / "nucleo"
    bucle = (nucleo / "bucle.py").read_text(encoding="utf-8")
    agente = (nucleo / "agente.py").read_text(encoding="utf-8")
    # Registro productivo W8b (NK11.8): presente, con el gate ya en vigor.
    assert "TurnoConfirmar" in bucle
    assert "campaña_autoridad" in bucle
    # W9: el bucle consume la FASE 0 (binding) y el turno durable.
    assert "turno_durable" in bucle, "bucle.py: el turno durable (W9) no está conectado"
    assert "binding_campana" in bucle, "bucle.py: FASE 0 (bloque C) no se consume en W9"
    # La vía EXTERNAL no gana una puerta INTERNAL: ni el bucle ni el agente despachan
    # INTERNAL directamente (lo hace el coordinador en el COMMIT, NK11.8).
    for texto, nombre in ((bucle, "bucle.py"), (agente, "agente.py")):
        assert "dispatch_interno" not in texto, (
            f"{nombre}: la vía INTERNAL productiva es del coordinador"
        )
