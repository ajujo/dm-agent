"""R2 W4 — fronteras de disclosure (G19): choke point único, sin guion crudo, sin MD.

Comprueba que `ContextoGuion` (nunca `GuionAventura`) es lo único que cruza hacia el
constructor de contexto y `construir_mensajes_llm` (LOW-3), que `guion.md` no es fuente
(LOW-4), y que la divulgación es fail-closed y read-only.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from dm_agent.esquemas.aventura import Aventura, AventuraEstado
from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.guion import GuionAventura
from dm_agent.estado.gestor import GestorEstado, texto_aventura_persistido
from dm_agent.memoria.contexto_guion import ConstructorContextoGuion
from dm_agent.nucleo.agente import AgenteDM, construir_mensajes_llm
from dm_agent.nucleo.disclosure import ContextoGuion, ErrorDisclosure, proyectar
from tests._guion_decoy_w4 import (
    ACTUAL,
    ACTUAL_JUGADOR,
    DM_VISIBLES,
    ESCENA_FUTURA,
    guion_senuelo,
)

_CAMPAÑA = "campana_demo"
_AVENTURA = "av_decoy"
_RAIZ_SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
_DISCLOSURE = _RAIZ_SRC / "nucleo" / "disclosure.py"
_CONTEXTO = _RAIZ_SRC / "memoria" / "contexto_guion.py"
_AGENTE = _RAIZ_SRC / "nucleo" / "agente.py"
_BUCLE = _RAIZ_SRC / "nucleo" / "bucle.py"


def _gestor(tmp_path: Path, *, con_guion: bool = True, escena: str = ACTUAL) -> GestorEstado:
    gestor = GestorEstado(tmp_path)
    aventura = Aventura(
        id=_AVENTURA, campaña_id=_CAMPAÑA, nombre="Señuelo", estado=AventuraEstado.ACTIVA
    )
    gestor.escribir_meta_aventura_por_texto(
        _CAMPAÑA, _AVENTURA, texto_aventura_persistido(aventura)
    )
    if con_guion:
        gestor.escribir_guion_por_texto(
            _CAMPAÑA, _AVENTURA, guion_senuelo().model_dump_json(indent=2)
        )
    gestor.guardar_estado_partida(EstadoPartida(id="m1", campaña_id=_CAMPAÑA, escena_actual=escena))
    return gestor


class _SesionVacia:
    def historial(self) -> list[dict[str, str]]:
        return []


# -- Choke point / fail-closed ------------------------------------------------- #


def test_proyectar_escena_desconocida_falla() -> None:
    with pytest.raises(ErrorDisclosure, match="desconocida"):
        proyectar(guion_senuelo(), escena_actual_id="no_existe", audiencia="dm")


def test_proyectar_capitulo_inicial_desconocido_falla() -> None:
    guion = guion_senuelo().model_copy(update={"capitulo_inicial_id": "cap:nope"})
    with pytest.raises(ErrorDisclosure, match="inicial"):
        proyectar(guion, escena_actual_id="", audiencia="dm")


def test_proyectar_audiencia_invalida_falla() -> None:
    with pytest.raises(ErrorDisclosure, match="audiencia"):
        proyectar(guion_senuelo(), escena_actual_id=ACTUAL, audiencia="público")  # type: ignore[arg-type]


def test_sin_escena_actual_usa_capitulo_inicial() -> None:
    contexto = proyectar(guion_senuelo(), escena_actual_id="", audiencia="dm")
    assert contexto.capitulo_id == "cap:uno"
    assert contexto.escena_actual_id is None
    assert ACTUAL in [e.id for e in contexto.escenas]


# -- LOW-3: solo ContextoGuion cruza ------------------------------------------- #


def test_contexto_guion_sin_guion_crudo() -> None:
    contexto = proyectar(guion_senuelo(), escena_actual_id=ACTUAL, audiencia="dm")
    assert isinstance(contexto, ContextoGuion)
    assert not isinstance(contexto, GuionAventura)
    assert not hasattr(contexto, "capitulos")


def test_constructor_solo_acepta_contexto_guion_dm() -> None:
    constructor = ConstructorContextoGuion(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="ContextoGuion"):
        constructor.construir_bloque_dm(guion_senuelo())  # type: ignore[arg-type]


def test_constructor_solo_acepta_contexto_guion_jugador() -> None:
    constructor = ConstructorContextoGuion(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="ContextoGuion"):
        constructor.construir_bloque_jugador(guion_senuelo())  # type: ignore[arg-type]


def test_ast_bloques_anotados_con_contexto_guion() -> None:
    arbol = ast.parse(_CONTEXTO.read_text(encoding="utf-8"))
    anotaciones: dict[str, str] = {}
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.FunctionDef) and nodo.name in {
            "construir_bloque_dm",
            "construir_bloque_jugador",
        }:
            arg = nodo.args.args[-1]
            assert isinstance(arg.annotation, ast.Name)
            anotaciones[nodo.name] = arg.annotation.id
    assert anotaciones == {
        "construir_bloque_dm": "ContextoGuion",
        "construir_bloque_jugador": "ContextoGuion",
    }


def test_ast_messages_base_no_pasa_guion_crudo() -> None:
    arbol = ast.parse(_AGENTE.read_text(encoding="utf-8"))
    clase_agente = next(
        n for n in ast.walk(arbol) if isinstance(n, ast.ClassDef) and n.name == "AgenteDM"
    )
    llamadas = [
        n
        for n in ast.walk(clase_agente)
        if isinstance(n, ast.Call)
        and (
            (isinstance(n.func, ast.Name) and n.func.id == "construir_mensajes_llm")
            or (
                isinstance(n.func, ast.Attribute)
                and n.func.attr == "desde_partes"
                and isinstance(n.func.value, ast.Name)
                and n.func.value.id == "PlanContextoSystem"
            )
        )
    ]
    assert llamadas, "no se encontró la llamada a construir_mensajes_llm/PlanContextoSystem"
    for llamada in llamadas:
        claves = {kw.arg for kw in llamada.keywords}
        assert "bloque_guion" in claves
        guion_kw = next(kw for kw in llamada.keywords if kw.arg == "bloque_guion")
        assert isinstance(guion_kw.value, ast.Call)
        assert isinstance(guion_kw.value.func, ast.Attribute)
        assert guion_kw.value.func.attr == "_bloque_guion"


def test_bloque_guion_es_str_en_mensajes() -> None:
    mensajes = construir_mensajes_llm("SYS", "", "", [], bloque_guion="BLOQUE_GUION_X")
    assert "BLOQUE_GUION_X" in mensajes[0]["content"]
    assert mensajes[0]["role"] == "system"


def test_agente_messages_base_inyecta_bloque_guion() -> None:
    # Stub del constructor: devuelve un ContextoGuion real construido con el señuelo.
    contexto = proyectar(guion_senuelo(), escena_actual_id=ACTUAL, audiencia="dm")

    class _Stub:
        def contexto_dm(self, campaña_id: str) -> ContextoGuion:
            return contexto

        def construir_bloque_dm(self, ctx: ContextoGuion) -> str:
            assert isinstance(ctx, ContextoGuion)
            return "BLOQUE_DM_STUB"

    agente = AgenteDM(
        cliente=None,  # type: ignore[arg-type]
        registro=None,  # type: ignore[arg-type]
        sesion=_SesionVacia(),  # type: ignore[arg-type]
        system_prompt="SYS",
        campaña_id=_CAMPAÑA,
        constructor_guion=_Stub(),  # type: ignore[arg-type]
    )
    mensajes = agente._messages_base()
    assert "BLOQUE_DM_STUB" in mensajes[0]["content"]
    assert mensajes[0]["role"] == "system"


def test_bucle_inyecta_constructor_guion() -> None:
    fuente = _BUCLE.read_text(encoding="utf-8")
    assert "constructor_guion=ConstructorContextoGuion(self.gestor)" in fuente


# -- LOW-4: guion.md no es fuente ---------------------------------------------- #


def test_ast_disclosure_no_lee_markdown() -> None:
    for modulo in (_DISCLOSURE, _CONTEXTO):
        texto = modulo.read_text(encoding="utf-8")
        assert "render_guion_md" not in texto
        assert ".md" not in texto
        arbol = ast.parse(texto)
        atributos = {n.attr for n in ast.walk(arbol) if isinstance(n, ast.Attribute)}
        assert not ({"read_text", "read_bytes", "open"} & atributos)
        nombres = {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}
        assert "open" not in nombres


def test_guion_md_no_es_fuente_conductual(tmp_path: Path) -> None:
    gestor = GestorEstado(tmp_path)
    aventura = Aventura(
        id=_AVENTURA, campaña_id=_CAMPAÑA, nombre="Señuelo", estado=AventuraEstado.ACTIVA
    )
    gestor.escribir_meta_aventura_por_texto(
        _CAMPAÑA, _AVENTURA, texto_aventura_persistido(aventura)
    )
    ruta_md = gestor.ruta_guion_estructurado(_CAMPAÑA, _AVENTURA).with_suffix(".md")
    ruta_md.parent.mkdir(parents=True, exist_ok=True)
    ruta_md.write_text("# guion md no fuente", encoding="utf-8")
    constructor = ConstructorContextoGuion(gestor)
    assert constructor.contexto_dm(_CAMPAÑA) is None


# -- Constructor: resolución y pureza ------------------------------------------ #


def test_constructor_sin_aventura_activa_devuelve_none(tmp_path: Path) -> None:
    gestor = GestorEstado(tmp_path)
    assert ConstructorContextoGuion(gestor).contexto_dm(_CAMPAÑA) is None


def test_constructor_aventura_activa_sin_guion_devuelve_none(tmp_path: Path) -> None:
    gestor = _gestor(tmp_path, con_guion=False)
    assert ConstructorContextoGuion(gestor).contexto_dm(_CAMPAÑA) is None


def test_constructor_aventura_activa_con_guion_devuelve_contexto(tmp_path: Path) -> None:
    gestor = _gestor(tmp_path)
    contexto = ConstructorContextoGuion(gestor).contexto_dm(_CAMPAÑA)
    assert contexto is not None
    bloque = ConstructorContextoGuion(gestor).construir_bloque_dm(contexto)
    assert ACTUAL_JUGADOR in bloque
    assert ESCENA_FUTURA not in bloque
    for token in DM_VISIBLES:
        assert token in bloque


def test_constructor_escena_desconocida_falla_cerrado(tmp_path: Path) -> None:
    gestor = _gestor(tmp_path, escena="no_existe")
    assert ConstructorContextoGuion(gestor).contexto_dm(_CAMPAÑA) is None


def test_constructor_read_only(tmp_path: Path) -> None:
    gestor = _gestor(tmp_path)
    base = tmp_path / "campañas" / _CAMPAÑA
    antes = {p: p.read_bytes() for p in sorted(base.rglob("*")) if p.is_file()}
    constructor = ConstructorContextoGuion(gestor)
    contexto = constructor.contexto_dm(_CAMPAÑA)
    assert contexto is not None
    constructor.construir_bloque_dm(contexto)
    constructor.contexto_jugador(_CAMPAÑA)
    despues = {p: p.read_bytes() for p in sorted(base.rglob("*")) if p.is_file()}
    assert antes == despues
