"""R2 W5 — runtime estructurado: resolución, proyección de compatibilidad, condiciones.

La autoridad es el `GuionAventura` (fixture A). Se ejercita la **implementación productiva**
(`crear_tool_transicionar`, `resolver_destino`, `proyectar_escena_compatibilidad`) contra la
fixture A y el oráculo congelado. Cubre G3/G4/G10/G13/G17 y la guarda de no-fallback.
"""

from __future__ import annotations

import ast
import hashlib
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

from dm_agent.esquemas.aventura import Aventura, AventuraEstado
from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.ficha import Atributos, Ficha, ObjetoInventario
from dm_agent.esquemas.guion import (
    Acceso,
    Escena,
    GuionAventura,
    TipoAcceso,
)
from dm_agent.estado.gestor import GestorEstado, texto_aventura_persistido
from dm_agent.herramientas import escena as modulo_escena
from dm_agent.herramientas.escena import (
    crear_tool_transicionar,
    proyectar_escena_compatibilidad,
    resolver_destino,
)
from tests._escena_runtime_w5 import ORACLE, guion_fixture_a

CAMPAÑA = "campana_demo"
AVENTURA = "av_8_escenas"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _ficha(
    *,
    hp_actual: int = 12,
    inventario: list[Any] | None = None,
    condiciones: list[str] | None = None,
) -> Ficha:
    return Ficha(
        id="pj:tyr",
        nombre="Tyr",
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16, destreza=12, constitucion=14, inteligencia=10, sabiduria=12, carisma=10
        ),
        hp_max=20,
        hp_actual=hp_actual,
        ca=16,
        bonificador_competencia=2,
        xp=0,
        condiciones=condiciones or [],
        inventario=inventario or [],
        notas="",
    )


def _gestor(
    tmp_path: Path, *, escena_actual: str = "", guion: GuionAventura | None = None
) -> GestorEstado:
    gestor = GestorEstado(tmp_path)
    aventura = Aventura(
        id=AVENTURA, campaña_id=CAMPAÑA, nombre="Fixture A", estado=AventuraEstado.ACTIVA
    )
    gestor.escribir_meta_aventura_por_texto(CAMPAÑA, AVENTURA, texto_aventura_persistido(aventura))
    gestor.escribir_guion_por_texto(
        CAMPAÑA, AVENTURA, (guion or guion_fixture_a()).model_dump_json(indent=2)
    )
    gestor.guardar_estado_partida(
        EstadoPartida(id="m1", campaña_id=CAMPAÑA, escena_actual=escena_actual)
    )
    return gestor


def _tool(tmp_path: Path, ficha: Ficha, *, escena_actual: str = "") -> tuple[Any, GestorEstado]:
    gestor = _gestor(tmp_path, escena_actual=escena_actual)
    gestor.guardar_ficha(CAMPAÑA, ficha)
    return crear_tool_transicionar(MagicMock(), gestor), gestor


def _ejecutar(tool: Any, destino: str, **kwargs: Any) -> Any:
    defaults = {"campaña_id": CAMPAÑA, "personaje_id": "pj:tyr", "destino": destino}
    defaults.update(kwargs)
    return tool.ejecutar(None, **defaults)


# -- P-18 / fail closed -------------------------------------------------------- #


def test_destino_desconocido_falla(tmp_path: Path) -> None:
    tool, _ = _tool(tmp_path, _ficha())
    r = _ejecutar(tool, "habitacion_inexistente")
    assert r.ok is False
    assert r.datos == {}
    assert r.errores


def test_herencia_f5101_destino_desconocido_sin_escena_generica(tmp_path: Path) -> None:
    """REPLACE de f5101::test_destino_desconocido_escena_generica."""
    tool, _ = _tool(tmp_path, _ficha())
    r = _ejecutar(tool, "habitacion_inexistente")
    assert "escena" not in r.datos


# -- Resolución de destino (producto) ----------------------------------------- #


def test_resolver_destino_exacto() -> None:
    assert resolver_destino(guion_fixture_a(), "pasillo_humedo") == "pasillo_humedo"


def test_resolver_destino_alias_global() -> None:
    assert resolver_destino(guion_fixture_a(), "puerta") == "pasillo_humedo"


def test_resolver_destino_desconocido_none() -> None:
    assert resolver_destino(guion_fixture_a(), "lugar_inexistente") is None


def test_resolver_destino_global_sin_escena_actual() -> None:
    assert resolver_destino(guion_fixture_a(), "túnel", "") == "tunel_estrecho"


def test_resolver_destino_local_con_escena_actual() -> None:
    guion = guion_fixture_a()
    guion = guion.model_copy(deep=True)
    guion.capitulos[0].escenas[0].accesos = [
        Acceso(
            id="acc:atajo",
            nombre="Atajo",
            tipo=TipoAcceso.PASAJE,
            destino_escena_id="pozo_seco",
            alias=["atajo secreto"],
        )
    ]
    assert resolver_destino(guion, "atajo secreto", "sotano") == "pozo_seco"


def test_resolver_destino_local_sin_escena_actual_falla() -> None:
    guion = guion_fixture_a()
    guion = guion.model_copy(deep=True)
    guion.capitulos[0].escenas[0].accesos = [
        Acceso(
            id="acc:atajo",
            nombre="Atajo",
            tipo=TipoAcceso.PASAJE,
            destino_escena_id="pozo_seco",
            alias=["atajo secreto"],
        )
    ]
    assert resolver_destino(guion, "atajo secreto", "") is None


def test_resolver_destino_global_gana_a_local() -> None:
    guion = guion_fixture_a()
    guion = guion.model_copy(deep=True)
    # Alias local con la MISMA clave que un global existente: el global precede.
    guion.capitulos[0].escenas[0].accesos = [
        Acceso(
            id="acc:colision",
            nombre="Colisión",
            tipo=TipoAcceso.PASAJE,
            destino_escena_id="pozo_seco",
            alias=["puerta"],
        )
    ]
    assert resolver_destino(guion, "puerta", "sotano") == "pasillo_humedo"


def test_resolver_destino_id_gana_a_alias() -> None:
    assert resolver_destino(guion_fixture_a(), "sotano", "sotano") == "sotano"


# -- MD5 rotación productiva --------------------------------------------------- #


def test_md5_productiva_exacta_multiples() -> None:
    guion = guion_fixture_a()
    for sid, escena in ((e.id, e) for c in guion.capitulos for e in c.escenas):
        for personaje in ("pj:tyr", "pj:otro", ""):
            base = ORACLE["escenas"][sid]["opciones"]
            idx = int(hashlib.md5(f"{personaje}:{sid}".encode()).hexdigest(), 16) % len(base)
            assert proyectar_escena_compatibilidad(escena, personaje)["opciones"] == (
                base[idx:] + base[:idx]
            )


def test_md5_opciones_vacias() -> None:
    escena = Escena(id="vacia", titulo="Vacía", orden=0, descripcion="d")
    assert proyectar_escena_compatibilidad(escena, "pj:x")["opciones"] == []


# -- Proyección de compatibilidad ---------------------------------------------- #


def test_proyeccion_exacta_fixture_a() -> None:
    guion = guion_fixture_a()
    for escena in (e for c in guion.capitulos for e in c.escenas):
        esperado = ORACLE["escenas"][escena.id]
        proyeccion = proyectar_escena_compatibilidad(escena, "pj:tyr")
        assert proyeccion["id"] == esperado["id"]
        assert proyeccion["nombre"] == esperado["nombre"]
        assert proyeccion["descripcion"] == esperado["descripcion"]
        assert proyeccion["estado"] == "activa"
        assert proyeccion["riesgos"] == esperado["riesgos"]
        assert proyeccion["condiciones_de_acceso"] == esperado["condiciones_de_acceso"]
        assert proyeccion["efectos_de_entrada"] == esperado["efectos_de_entrada"]


def test_proyeccion_no_tiene_campos_estructurados() -> None:
    guion = guion_fixture_a()
    escena = guion.capitulos[0].escenas[0]
    proyeccion = proyectar_escena_compatibilidad(escena, "pj:tyr")
    assert set(proyeccion) == {
        "id",
        "nombre",
        "descripcion",
        "estado",
        "opciones",
        "riesgos",
        "condiciones_de_acceso",
        "efectos_de_entrada",
    }


# -- Condiciones de entrada (ruta destino) ------------------------------------- #


def test_camara_sellada_sin_llave_falla(tmp_path: Path) -> None:
    tool, _ = _tool(tmp_path, _ficha())
    r = _ejecutar(tool, "camara_sellada")
    assert r.ok is False
    assert any("llave" in e for e in (r.errores or []))


def test_camara_sellada_con_llave_ok(tmp_path: Path) -> None:
    ficha = _ficha(
        inventario=[ObjetoInventario(id="obj:llave", nombre="llave_de_la_camara", cantidad=1)]
    )
    tool, _ = _tool(tmp_path, ficha)
    r = _ejecutar(tool, "camara_sellada")
    assert r.ok is True
    assert r.datos["destino"] == "camara_sellada"


def test_biblioteca_con_atado_falla(tmp_path: Path) -> None:
    tool, _ = _tool(tmp_path, _ficha(condiciones=["atado"]))
    r = _ejecutar(tool, "biblioteca_derruida")
    assert r.ok is False


def test_biblioteca_sin_atado_ok(tmp_path: Path) -> None:
    tool, _ = _tool(tmp_path, _ficha(condiciones=[]))
    r = _ejecutar(tool, "biblioteca_derruida")
    assert r.ok is True


def test_condicion_no_se_lee_de_escena_actual(tmp_path: Path) -> None:
    """La condición es de la escena DESTINO: estar en biblioteca_derruida no bloquea sotano."""
    tool, _ = _tool(tmp_path, _ficha(condiciones=["atado"]), escena_actual="biblioteca_derruida")
    r = _ejecutar(tool, "sotano")
    assert r.ok is True


def test_pozo_sin_condiciones_ok(tmp_path: Path) -> None:
    tool, _ = _tool(tmp_path, _ficha())
    assert _ejecutar(tool, "pozo_seco").ok is True


# -- Efectos de entrada -------------------------------------------------------- #


def test_efectos_exactos(tmp_path: Path) -> None:
    ficha = _ficha(inventario=[ObjetoInventario(id="obj:llave", nombre="llave", cantidad=1)])
    tool, _ = _tool(tmp_path, ficha)
    assert _ejecutar(tool, "camara_sellada").datos["escena"]["efectos_de_entrada"] == {
        "cambia_hp": False,
        "requiere_llave": True,
    }
    assert _ejecutar(tool, "pozo_seco").datos["escena"]["efectos_de_entrada"] == {
        "cambia_hp": False,
        "pierde_tiempo": True,
    }
    assert _ejecutar(tool, "biblioteca_derruida").datos["escena"]["efectos_de_entrada"] == {
        "cambia_hp": False,
        "revela_peligro": True,
    }


# -- Aventura activa / guion (G13) --------------------------------------------- #


def test_sin_aventura_activa_falla(tmp_path: Path) -> None:
    gestor = GestorEstado(tmp_path)
    gestor.guardar_ficha(CAMPAÑA, _ficha())
    tool = crear_tool_transicionar(MagicMock(), gestor)
    r = _ejecutar(tool, "sotano")
    assert r.ok is False


def test_aventura_activa_inexistente_falla(tmp_path: Path) -> None:
    tool, _ = _tool(tmp_path, _ficha())
    r = _ejecutar(tool, "sotano", campaña_id="otra_campana")
    assert r.ok is False


def test_guion_cruzado_falla(tmp_path: Path) -> None:
    gestor = _gestor(tmp_path)
    gestor.guardar_ficha(CAMPAÑA, _ficha())
    # Escribe un guion con binding cruzado en la ruta canónica.
    ruta = gestor.ruta_guion_estructurado(CAMPAÑA, AVENTURA)
    guion = guion_fixture_a().model_copy(update={"campaña_id": "otra"})
    ruta.write_text(guion.model_dump_json(indent=2), encoding="utf-8")
    tool = crear_tool_transicionar(MagicMock(), gestor)
    assert _ejecutar(tool, "sotano").ok is False


# -- G10: datos de tool sin futuro/oculto -------------------------------------- #


def test_datos_sin_futuro_ni_oculto(tmp_path: Path) -> None:
    """`datos["escena"]` es la forma legacy exacta; sin campos estructurados/futuros."""
    tool, _ = _tool(tmp_path, _ficha())
    r = _ejecutar(tool, "pasillo_humedo")
    escena = r.datos["escena"]
    for prohibido in ("npcs", "tesoros", "secreto", "encuentro", "visibilidad", "accesos"):
        assert prohibido not in escena
    assert set(escena) == {
        "id",
        "nombre",
        "descripcion",
        "estado",
        "opciones",
        "riesgos",
        "condiciones_de_acceso",
        "efectos_de_entrada",
    }


# -- Guardas de no-fallback (LOW-7 / G17) -------------------------------------- #


def test_modulo_no_expone_escenas_ni_alias_destino() -> None:
    assert not hasattr(modulo_escena, "ESCENAS")
    assert not hasattr(modulo_escena, "ALIAS_DESTINO")


def test_ast_sin_dependencia_de_escenas() -> None:
    arbol = ast.parse(Path(modulo_escena.__file__).read_text(encoding="utf-8"))
    nombres = {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}
    nombres |= {n.attr for n in ast.walk(arbol) if isinstance(n, ast.Attribute)}
    assert "ESCENAS" not in nombres
    assert "ALIAS_DESTINO" not in nombres
    assert "normalizar_destino" not in nombres
    assert "_seleccionar_escena" not in nombres
    assert "_seleccionar_opciones_escena" not in nombres


def test_esquema_tool_sin_cambios(tmp_path: Path) -> None:
    tool, _ = _tool(tmp_path, _ficha())
    assert set(tool.schema["required"]) == {"campaña_id", "personaje_id", "destino"}
    assert tool.nombre == "escena.transicionar"
