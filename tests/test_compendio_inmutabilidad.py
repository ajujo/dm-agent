"""W0-C/W0-D corrective: aislamiento HC-5 de la publicación canónica (R4-W0-DC-02).

Regresión del MAJOR-2 del review SOL 6 de W0-E: el contenedor del almacén era inmutable
pero el payload canónico ``contenido`` no, de modo que un resultado normal de
``resolver``/``enumerar`` (o una entidad de entrada, o la proyección legacy) podía mutar
el estado canónico publicado.

Contrato: HC-5 + `REFERENCE-DESIGN §6.F/§8.1`. Estos tests fallan contra la
implementación previa a la corrección y pasan con copy-in/copy-out.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.compendio import (
    ContextoVisibilidad,
    EntidadCanonica,
    ErrorEntidad,
    IdentidadCanonica,
    MontajeCapa,
    Procedencia,
    ReferenciaTipada,
    cargar_capa_srd_legacy,
    cargar_compendio,
    construir_resolutor,
)
from dm_agent.esquemas.catalogo import EntradaClase

_ATRIBUTOS = {
    "fuerza": 15,
    "destreza": 13,
    "constitucion": 14,
    "inteligencia": 10,
    "sabiduria": 12,
    "carisma": 8,
}

_PUBLICO = ContextoVisibilidad()


def _payload(nombre: str = "Guerrero") -> EntradaClase:
    return EntradaClase.model_validate(
        {
            "id": "fighter",
            "nombre": nombre,
            "descripcion": "d",
            "dado_golpe": 10,
            "es_lanzador": False,
            "paquete_creacion": {
                "equipo_inicial": [],
                "ca_base_equipo": 10,
                "tope_destreza": 2,
                "escudo": 0,
                "sugerencia_atributos": dict(_ATRIBUTOS),
            },
        }
    )


def _entidad(
    ns: str = "srd",
    kind: str = "clase",
    local_id: str = "fighter",
    contenido: object = None,
) -> EntidadCanonica:
    return EntidadCanonica(
        identidad=IdentidadCanonica(ns, kind, local_id),
        contenido=_payload() if contenido is None else contenido,
        procedencia=Procedencia("S", "V", "L", "A", "srd", True),
    )


def _ref(ns: str, kind: str, local_id: str) -> ReferenciaTipada:
    return ReferenciaTipada(IdentidadCanonica(ns, kind, local_id), kind)


# --- M1: mutar la entidad de entrada después de construir no altera lo publicado ---


def test_m1_mutacion_de_entrada_tras_construir_no_afecta() -> None:
    entidad = _entidad()
    res = construir_resolutor([entidad])

    entidad.contenido.nombre = "MUTADO"
    assert res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO).contenido.nombre == "Guerrero"


# --- M2: mutación antes/después de la instantánea ---


def test_m2_mutacion_antes_y_despues_de_construir() -> None:
    modelo = _payload()
    modelo.nombre = "Antes"  # mutación antes de construir: semántica normal
    res = construir_resolutor([_entidad(contenido=modelo)])
    assert res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO).contenido.nombre == "Antes"

    modelo.nombre = "Despues"  # mutación tras la instantánea: no debe propagarse
    assert res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO).contenido.nombre == "Antes"


# --- M3/M4: mutar la salida de resolver/enumerar no altera el estado canónico ---


def test_m3_mutacion_de_salida_de_resolver_no_afecta() -> None:
    res = construir_resolutor([_entidad()])

    salida = res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO)
    salida.contenido.id = "tampered"
    salida.contenido.nombre = "CORRUPTO"

    siguiente = res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO)
    assert siguiente.contenido.id == "fighter"
    assert siguiente.contenido.nombre == "Guerrero"
    assert siguiente is not salida


def test_m4_mutacion_de_salida_de_enumerar_no_afecta() -> None:
    res = construir_resolutor([_entidad()])

    enumeradas = res.enumerar(namespace="srd", kind="clase", ctx=_PUBLICO)
    enumeradas[0].contenido.nombre = "ENUM-MUT"

    assert res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO).contenido.nombre == "Guerrero"


# --- M5: aislamiento anidado (Pydantic, dicts y listas) ---


def test_m5_aislamiento_anidado_pydantic() -> None:
    res = construir_resolutor([_entidad()])

    salida = res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO)
    salida.contenido.paquete_creacion.escudo = 99
    salida.contenido.paquete_creacion.sugerencia_atributos.fuerza = 30

    siguiente = res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO)
    assert siguiente.contenido.paquete_creacion.escudo == 0
    assert siguiente.contenido.paquete_creacion.sugerencia_atributos.fuerza == 15


def test_m5_aislamiento_anidado_dict_y_lista() -> None:
    contenido = {"a": [1, 2, {"b": 3}], "c": {"d": [4]}}
    res = construir_resolutor([_entidad(contenido=contenido)])

    salida = res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO)
    salida.contenido["a"].append(99)
    salida.contenido["a"][2]["b"] = 999
    salida.contenido["c"]["d"].append(5)

    assert res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO).contenido == {
        "a": [1, 2, {"b": 3}],
        "c": {"d": [4]},
    }


# --- M6: lecturas repetidas estables ---


def test_m6_lecturas_repetidas_estables_tras_mutaciones() -> None:
    res = construir_resolutor([_entidad()])

    for _ in range(3):
        salida = res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO)
        salida.contenido.nombre = "X"
        salida.contenido.paquete_creacion.escudo = 100
    assert res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO).contenido.nombre == "Guerrero"
    assert (
        res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO).contenido.paquete_creacion.escudo
        == 0
    )


# --- M7/M8: aislamiento y equivalencia del adaptador legacy ---


def _capturar_catalogo(monkeypatch: pytest.MonkeyPatch) -> dict:
    import dm_agent.compendio.legacy as legacy
    from dm_agent.personaje.catalogo import RUTA_CATALOGO_DEFECTO, cargar_catalogo

    capturado: dict = {}

    def espia(raiz: object = RUTA_CATALOGO_DEFECTO):
        catalogo = cargar_catalogo(raiz)
        capturado["catalogo"] = catalogo
        return catalogo

    monkeypatch.setattr(legacy, "cargar_catalogo", espia)
    return capturado


def test_m7_legacy_no_aliasa_catalogo_vivo(monkeypatch: pytest.MonkeyPatch) -> None:
    capturado = _capturar_catalogo(monkeypatch)
    _, entidades = cargar_capa_srd_legacy()
    catalogo = capturado["catalogo"]
    antes = [clase.model_dump() for clase in catalogo.clases]

    entidades[0].contenido.nombre = "MUTADO"

    assert [clase.model_dump() for clase in catalogo.clases] == antes


def test_m8_legacy_igualdad_de_campos() -> None:
    from dm_agent.personaje.catalogo import cargar_catalogo

    catalogo = cargar_catalogo()
    _, entidades = cargar_capa_srd_legacy()
    por_clave = {(e.identidad.kind, e.identidad.local_id): e for e in entidades}

    for clase in catalogo.clases:
        assert por_clave[("clase", clase.id)].contenido == clase
    for especie in catalogo.especies:
        assert por_clave[("especie", especie.id)].contenido == especie
    for trasfondo in catalogo.trasfondos:
        assert por_clave[("trasfondo", trasfondo.id)].contenido == trasfondo


# --- M9: mutación de la entrada de origen del adaptador tras construir ---


def test_m9_mutacion_de_origen_legacy_tras_construir() -> None:
    _, entidades = cargar_capa_srd_legacy()
    res = construir_resolutor(entidades)
    identidad = entidades[0].identidad
    original = res.resolver(_ref(identidad.namespace, identidad.kind, identidad.local_id), _PUBLICO)

    entidades[0].contenido.nombre = "ORIGEN-MUTADO"

    assert (
        res.resolver(
            _ref(identidad.namespace, identidad.kind, identidad.local_id), _PUBLICO
        ).contenido.nombre
        != "ORIGEN-MUTADO"
    )
    assert original.contenido.nombre != "ORIGEN-MUTADO"


# --- M10: un candidato fallido preserva el resolutor publicado ---


def test_m10_fallo_de_candidato_preserva_publicado(tmp_path: Path) -> None:
    buena = tmp_path / "buena"
    (buena / "clases").mkdir(parents=True)
    (buena / "manifest.json").write_text(json.dumps(_manifest("srd")), encoding="utf-8")
    (buena / "clases" / "fighter.json").write_text(json.dumps(_fighter_crudo()), encoding="utf-8")
    publicado = cargar_compendio([MontajeCapa("srd", buena)])

    mala = tmp_path / "mala"
    (mala / "clases").mkdir(parents=True)
    (mala / "manifest.json").write_text(json.dumps(_manifest("campaign_b")), encoding="utf-8")
    (mala / "clases" / "rota.json").write_text(
        json.dumps({"kind": "clase", "id": "rota"}), encoding="utf-8"
    )
    with pytest.raises(ErrorEntidad):
        cargar_compendio([MontajeCapa("srd", buena), MontajeCapa("campaign_b", mala)])

    assert publicado.conocidos(kind="clase", ctx=_PUBLICO) == ("srd:clase:fighter",)


# --- M11: coherencia identidad/contenido tras intento de mutación ---


def test_m11_coherencia_identidad_contenido_tras_mutacion() -> None:
    res = construir_resolutor([_entidad()])
    salida = res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO)
    salida.contenido.id = "tampered"

    entidad = res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO)
    assert entidad.identidad.local_id == "fighter"
    assert entidad.contenido.id == entidad.identidad.local_id


# --- M12: payload no copiable falla cerrado (sin alias mutable) ---


def test_m12_payload_no_copiable_falla_cerrado() -> None:
    no_copiable = object()
    with pytest.raises(ErrorEntidad) as exc:
        construir_resolutor([_entidad(contenido=no_copiable)])
    assert exc.value.codigo == "CONTENIDO_NO_AISLABLE"


# --- helpers de carga en filesystem (M10) ---


def _manifest(ns: str) -> dict:
    return {
        "namespace": ns,
        "schema_version": {"clase": 1, "especie": 1, "trasfondo": 1},
        "source": "srd_5.2.1",
        "source_version": "5.2.1",
        "license": "CC-BY-4.0",
        "attribution": "SRD 5.1 (CC-BY-4.0)",
        "content_class": "srd" if ns == "srd" else "homebrew",
        "redistribuible": True,
        "namespaces_habilitados": [ns],
    }


def _fighter_crudo() -> dict:
    return {
        "kind": "clase",
        "id": "fighter",
        "nombre": "Guerrero",
        "descripcion": "d",
        "dado_golpe": 10,
        "es_lanzador": False,
        "paquete_creacion": {
            "equipo_inicial": [],
            "ca_base_equipo": 10,
            "tope_destreza": 2,
            "escudo": 0,
            "sugerencia_atributos": dict(_ATRIBUTOS),
        },
    }
