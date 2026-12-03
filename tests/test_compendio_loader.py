"""W0-D: loader determinista de filesystem y publicación atómica.

Contrato: `REFERENCE-DESIGN-R4-W0.md` §6 (etapas A–F) y `TEST-MATRIX-R4-W0.md`
(W0-T06, T07, T12, T14–T17, T22, T23, T24, T28). Fixtures en `tmp_path`; sin datos
externos.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from dm_agent.compendio import (
    ContextoVisibilidad,
    EntidadCanonica,
    ErrorEntidad,
    ErrorEntidadDuplicada,
    ErrorKindDirectorio,
    ErrorManifiesto,
    ErrorNamespaceColision,
    ErrorProcedencia,
    ErrorReferencia,
    ErrorSchemaVersion,
    IdentidadCanonica,
    MontajeCapa,
    Procedencia,
    ReferenciaTipada,
    cargar_compendio,
    construir_resolutor,
    namespace_campana,
)

_ATRIBUTOS = {
    "fuerza": 1,
    "destreza": 1,
    "constitucion": 1,
    "inteligencia": 1,
    "sabiduria": 1,
    "carisma": 1,
}


def _manifest(namespace: str = "srd", **over: object) -> dict:
    base: dict[str, object] = {
        "namespace": namespace,
        "schema_version": {"clase": 1, "especie": 1, "trasfondo": 1},
        "source": "srd_5.2.1",
        "source_version": "5.2.1",
        "license": "CC-BY-4.0",
        "attribution": "SRD",
        "content_class": "srd",
        "redistribuible": True,
        "namespaces_habilitados": [namespace],
    }
    base.update(over)
    return base


def _fighter(**over: object) -> dict:
    base: dict[str, object] = {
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
            "sugerencia_atributos": _ATRIBUTOS,
        },
    }
    base.update(over)
    return base


def _human(**over: object) -> dict:
    base: dict[str, object] = {
        "kind": "especie",
        "id": "human",
        "nombre": "Humano",
        "descripcion": "d",
    }
    base.update(over)
    return base


def _raiz(
    tmp_path: Path,
    *,
    manifest: dict | None = None,
    entidades: dict | None = None,
    extra: dict | None = None,
) -> Path:
    raiz = tmp_path / "compendio"
    for directorio in ("clases", "especies", "trasfondos"):
        (raiz / directorio).mkdir(parents=True, exist_ok=True)
    (raiz / "manifest.json").write_text(
        json.dumps(manifest if manifest is not None else _manifest()), encoding="utf-8"
    )
    for rel, data in (entidades or {}).items():
        ruta = raiz / rel
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(data), encoding="utf-8")
    for rel, texto in (extra or {}).items():
        ruta = raiz / rel
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")
    return raiz


def _local_ids(res, namespace: str, kind: str) -> set[str]:
    return {
        e.identidad.local_id
        for e in res.enumerar(namespace=namespace, kind=kind, ctx=ContextoVisibilidad())
    }


# --- W0-T06/T07: colisiones ---


def test_t06_duplicado_falla_cerrado(tmp_path: Path) -> None:
    entidad = EntidadCanonica(
        identidad=IdentidadCanonica("srd", "clase", "fighter"),
        contenido=None,
        procedencia=Procedencia("S", "V", "L", "A", "srd", True),
    )
    with pytest.raises(ErrorEntidadDuplicada) as exc:
        construir_resolutor([entidad, entidad])
    assert exc.value.codigo == "DUPLICADA"


def test_t07_mismo_namespace_dos_raices(tmp_path: Path) -> None:
    a = _raiz(tmp_path / "a")
    b = _raiz(tmp_path / "b")
    with pytest.raises(ErrorNamespaceColision) as exc:
        cargar_compendio([MontajeCapa("srd", a), MontajeCapa("srd", b)])
    assert exc.value.codigo == "NAMESPACE_REPETIDO"


def test_f5_misma_raiz_dos_namespaces(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path)
    with pytest.raises(ErrorNamespaceColision) as exc:
        cargar_compendio([MontajeCapa("srd", raiz), MontajeCapa("user", raiz)])
    assert exc.value.codigo == "RAIZ_COMPARTIDA"


# --- W0-T08-ish: campañas ---


def test_campanas_con_misma_identidad_no_se_fusionan(tmp_path: Path) -> None:
    a = _raiz(
        tmp_path / "a",
        manifest=_manifest("campaign_a", content_class="homebrew"),
        entidades={"clases/fighter.json": _fighter()},
    )
    b = _raiz(
        tmp_path / "b",
        manifest=_manifest("campaign_b", content_class="homebrew"),
        entidades={"clases/fighter.json": _fighter()},
    )
    res = cargar_compendio([MontajeCapa("campaign_a", a), MontajeCapa("campaign_b", b)])
    assert (
        res.resolver(
            ReferenciaTipada(IdentidadCanonica("campaign_a", "clase", "fighter"), "clase"),
            ContextoVisibilidad(namespaces_autorizados=frozenset({"campaign_a"})),
        ).identidad.namespace
        == "campaign_a"
    )


def test_f6_colision_de_slug_de_campana(tmp_path: Path) -> None:
    assert namespace_campana("A-B") == namespace_campana("a_b")
    ns = namespace_campana("A-B")
    a = _raiz(tmp_path / "a", manifest=_manifest(ns, content_class="homebrew"))
    b = _raiz(tmp_path / "b", manifest=_manifest(ns, content_class="homebrew"))
    with pytest.raises(ErrorNamespaceColision):
        cargar_compendio([MontajeCapa(ns, a), MontajeCapa(ns, b)])


# --- W0-T12/T14: referencias ---


def test_t12_referencia_ausente(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        entidades={"clases/fighter.json": _fighter(referencias=["srd:especie:inexistente"])},
    )
    with pytest.raises(ErrorReferencia) as exc:
        cargar_compendio([MontajeCapa("srd", raiz)])
    assert exc.value.codigo == "AUSENTE"


def test_t12_referencia_cualificada_valida(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        entidades={
            "clases/fighter.json": _fighter(referencias=["srd:especie:human"]),
            "especies/human.json": _human(),
        },
    )
    res = cargar_compendio([MontajeCapa("srd", raiz)])
    assert _local_ids(res, "srd", "clase") == {"fighter"}


def test_t14_referencia_cross_campana_falla_cerrado(tmp_path: Path) -> None:
    a = _raiz(
        tmp_path / "a",
        manifest=_manifest("campaign_a", content_class="homebrew"),
        entidades={"clases/fighter.json": _fighter(referencias=["campaign_b:clase:fighter"])},
    )
    b = _raiz(
        tmp_path / "b",
        manifest=_manifest("campaign_b", content_class="homebrew"),
        entidades={"clases/fighter.json": _fighter()},
    )
    with pytest.raises(ErrorReferencia) as exc:
        cargar_compendio([MontajeCapa("campaign_a", a), MontajeCapa("campaign_b", b)])
    assert exc.value.codigo == "SCOPE"


def test_s7_referencia_malformada(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path, entidades={"clases/fighter.json": _fighter(referencias=["fighter"])})
    with pytest.raises(ErrorReferencia) as exc:
        cargar_compendio([MontajeCapa("srd", raiz)])
    assert exc.value.codigo == "MALFORMADA"


# --- W0-T15/S5: kind/directorio ---


def test_t15_kind_no_coincide_con_directorio(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path, entidades={"clases/elf.json": _human(id="elf")})
    with pytest.raises(ErrorKindDirectorio) as exc:
        cargar_compendio([MontajeCapa("srd", raiz)])
    assert exc.value.codigo == "KIND_INCOHERENTE"


def test_t15_kind_no_registrado(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        entidades={
            "clases/x.json": {
                "kind": "monstruo_no_registrado",
                "id": "x",
                "nombre": "X",
                "descripcion": "d",
            }
        },
    )
    with pytest.raises(ErrorKindDirectorio) as exc:
        cargar_compendio([MontajeCapa("srd", raiz)])
    assert exc.value.codigo == "KIND_NO_REGISTRADO"


# --- W0-T16/S6/S1..S4: entidad/manifiesto ---


def test_t16_entidad_malformada_no_publica(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path, entidades={"clases/fighter.json": {"kind": "clase", "id": "fighter"}})
    with pytest.raises(ErrorEntidad):
        cargar_compendio([MontajeCapa("srd", raiz)])


def test_s6_id_ausente(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        entidades={"clases/fighter.json": {"kind": "clase", "nombre": "G", "descripcion": "d"}},
    )
    with pytest.raises(ErrorEntidad):
        cargar_compendio([MontajeCapa("srd", raiz)])


def test_s1_manifest_json_malformado(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path, extra={"manifest.json": "{no json"})
    with pytest.raises(ErrorManifiesto):
        cargar_compendio([MontajeCapa("srd", raiz)])


def test_s2_manifest_campo_desconocido(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path, manifest=_manifest(desconocido=1))
    with pytest.raises(ErrorManifiesto):
        cargar_compendio([MontajeCapa("srd", raiz)])


def test_t17_schema_version_no_soportada(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path, manifest=_manifest(schema_version={"clase": 2, "especie": 1, "trasfondo": 1})
    )
    with pytest.raises(ErrorSchemaVersion) as exc:
        cargar_compendio([MontajeCapa("srd", raiz)])
    assert exc.value.codigo == "NO_SOPORTADA"


def test_s3_manifest_namespace_incoherente(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path, manifest=_manifest("user"))
    with pytest.raises(ErrorManifiesto) as exc:
        cargar_compendio([MontajeCapa("srd", raiz)])
    assert exc.value.codigo == "NAMESPACE_INCOHERENTE"


# --- W0-T22/T23/F9: determinismo ---


def test_t22_bytes_identicos_indice_identico(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path, entidades={"clases/fighter.json": _fighter(), "especies/human.json": _human()}
    )
    a = cargar_compendio([MontajeCapa("srd", raiz)])
    b = cargar_compendio([MontajeCapa("srd", raiz)])
    assert a.conocidos(kind="clase", ctx=ContextoVisibilidad()) == b.conocidos(
        kind="clase", ctx=ContextoVisibilidad()
    )
    assert _local_ids(a, "srd", "especie") == _local_ids(b, "srd", "especie")


def test_t23_orden_filesystem_no_cambia_resultado(tmp_path: Path) -> None:
    a = _raiz(
        tmp_path / "a",
        entidades={"clases/rogue.json": _fighter(id="rogue"), "clases/fighter.json": _fighter()},
    )
    b = _raiz(
        tmp_path / "b",
        entidades={"clases/fighter.json": _fighter(), "clases/rogue.json": _fighter(id="rogue")},
    )
    ra = cargar_compendio([MontajeCapa("srd", a)])
    rb = cargar_compendio([MontajeCapa("srd", b)])
    assert ra.conocidos(kind="clase", ctx=ContextoVisibilidad()) == rb.conocidos(
        kind="clase", ctx=ContextoVisibilidad()
    )
    assert [
        e.identidad.local_id
        for e in ra.enumerar(namespace="srd", kind="clase", ctx=ContextoVisibilidad())
    ] == ["fighter", "rogue"]


# --- W0-T24/F8/F10: Markdown y extensiones ---


def test_t24_markdown_no_es_autoridad(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        entidades={"clases/fighter.json": _fighter()},
        extra={"clases/rogue.md": "# Rogue canónico falso", "clases/nota.txt": "no"},
    )
    res = cargar_compendio([MontajeCapa("srd", raiz)])
    assert _local_ids(res, "srd", "clase") == {"fighter"}


def test_f8_extension_no_soportada_ignorada(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        entidades={"clases/fighter.json": _fighter()},
        extra={"clases/otro.json.bak": "{}"},
    )
    res = cargar_compendio([MontajeCapa("srd", raiz)])
    assert _local_ids(res, "srd", "clase") == {"fighter"}


# --- F1..F4: raíces y alias ---


def test_f1_alias_relativo_absoluto_colisiona(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path)
    rel = Path(os.path.relpath(raiz, Path.cwd()))
    with pytest.raises(ErrorNamespaceColision):
        cargar_compendio([MontajeCapa("srd", raiz), MontajeCapa("srd", rel)])


def test_f2_alias_punto_y_punto(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path)
    alias = raiz / "clases" / ".."
    with pytest.raises(ErrorNamespaceColision):
        cargar_compendio([MontajeCapa("srd", raiz), MontajeCapa("srd", alias)])


def test_f3_alias_symlink(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path)
    enlace = tmp_path / "enlace"
    try:
        enlace.symlink_to(raiz, target_is_directory=True)
    except (OSError, NotImplementedError):  # pragma: no cover - plataforma sin symlinks
        return  # nada que verificar en esta plataforma
    with pytest.raises(ErrorNamespaceColision):
        cargar_compendio([MontajeCapa("srd", raiz), MontajeCapa("srd", enlace)])


def test_f7_entidad_fuera_de_raiz(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path)
    fuera = tmp_path / "fuera.json"
    fuera.write_text(json.dumps(_fighter()), encoding="utf-8")
    enlace = raiz / "clases" / "fighter.json"
    try:
        enlace.symlink_to(fuera)
    except (OSError, NotImplementedError):  # pragma: no cover - plataforma sin symlinks
        return  # nada que verificar en esta plataforma
    with pytest.raises(ErrorEntidad) as exc:
        cargar_compendio([MontajeCapa("srd", raiz)])
    assert exc.value.codigo == "FUERA_DE_RAIZ"


# --- S9..S13: procedencia/HC-9 ---


def test_s11_manifest_positivo_entidad_negativa(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        manifest=_manifest(redistribuible=True),
        entidades={"clases/fighter.json": _fighter(provenance={"redistribuible": False})},
    )
    res = cargar_compendio([MontajeCapa("srd", raiz)])
    e = res.resolver(
        ReferenciaTipada(IdentidadCanonica("srd", "clase", "fighter"), "clase"),
        ContextoVisibilidad(),
    )
    assert e.procedencia.redistribuible is False


def test_s12_privado_no_redistribuible(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        manifest=_manifest(content_class="private", redistribuible=True),
        entidades={
            "clases/fighter.json": _fighter(
                provenance={"content_class": "private", "redistribuible": True}
            )
        },
    )
    res = cargar_compendio([MontajeCapa("srd", raiz)])
    e = res.resolver(
        ReferenciaTipada(IdentidadCanonica("srd", "clase", "fighter"), "clase"),
        ContextoVisibilidad(incluir_privado=True, namespaces_autorizados=frozenset({"srd"})),
    )
    assert e.procedencia.redistribuible is False


def test_s9_null_explicito_invalido(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path, entidades={"clases/fighter.json": _fighter(provenance={"source": None})})
    with pytest.raises(ErrorProcedencia):
        cargar_compendio([MontajeCapa("srd", raiz)])


def test_s10_licencia_sin_redeclarar_elegibilidad(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path, entidades={"clases/fighter.json": _fighter(provenance={"license": "Otra-1.0"})}
    )
    with pytest.raises(ErrorProcedencia):
        cargar_compendio([MontajeCapa("srd", raiz)])


def test_s10b_licencia_con_redeclaracion_valida(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        entidades={
            "clases/fighter.json": _fighter(
                provenance={"license": "Otra-1.0", "redistribuible": False}
            )
        },
    )
    res = cargar_compendio([MontajeCapa("srd", raiz)])
    e = res.resolver(
        ReferenciaTipada(IdentidadCanonica("srd", "clase", "fighter"), "clase"),
        ContextoVisibilidad(),
    )
    assert e.procedencia.license == "Otra-1.0"
    assert e.procedencia.redistribuible is False


def test_s4_s13_content_revision_invalida(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path, entidades={"clases/fighter.json": _fighter(provenance={"content_revision": 0})}
    )
    with pytest.raises(ErrorProcedencia):
        cargar_compendio([MontajeCapa("srd", raiz)])


def test_s15_ejes_independientes(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        manifest=_manifest(
            schema_version={"clase": 1, "especie": 1, "trasfondo": 1}, source_version="9.9.9"
        ),
        entidades={"clases/fighter.json": _fighter(provenance={"content_revision": 42})},
    )
    res = cargar_compendio([MontajeCapa("srd", raiz)])
    assert _local_ids(res, "srd", "clase") == {"fighter"}


# --- W0-T28/A1..A10: atomicidad ---


def test_t28_fallo_tardio_no_publica_parcial(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        entidades={
            "clases/fighter.json": _fighter(),
            "especies/human.json": _human(),
            "clases/rogue.json": {"kind": "clase", "id": "rogue"},  # inválida (tardía)
        },
    )
    with pytest.raises(ErrorEntidad):
        cargar_compendio([MontajeCapa("srd", raiz)])


def test_a2_fallo_tardio_referencia(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        entidades={
            "clases/fighter.json": _fighter(),
            "especies/human.json": _human(),
            "clases/rogue.json": _fighter(id="rogue", referencias=["srd:especie:no_existe"]),
        },
    )
    with pytest.raises(ErrorReferencia):
        cargar_compendio([MontajeCapa("srd", raiz)])


def test_a7_estado_previo_intacto_tras_fallo(tmp_path: Path) -> None:
    buena = _raiz(tmp_path / "buena", entidades={"clases/fighter.json": _fighter()})
    previo = cargar_compendio([MontajeCapa("srd", buena)])

    mala = _raiz(
        tmp_path / "mala", entidades={"clases/fighter.json": {"kind": "clase", "id": "fighter"}}
    )
    with pytest.raises(ErrorEntidad):
        cargar_compendio([MontajeCapa("srd", mala)])

    # El resolutor previo no cambió.
    assert previo.conocidos(kind="clase", ctx=ContextoVisibilidad()) == ("srd:clase:fighter",)


def test_a5_a6_recarga_equivalente(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path, entidades={"clases/fighter.json": _fighter(), "especies/human.json": _human()}
    )
    a = cargar_compendio([MontajeCapa("srd", raiz)])
    b = cargar_compendio([MontajeCapa("srd", raiz)])
    assert a.conocidos(kind="clase", ctx=ContextoVisibilidad()) == b.conocidos(
        kind="clase", ctx=ContextoVisibilidad()
    )


def test_a9_fallo_no_devuelve_resolutor(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path, entidades={"clases/fighter.json": {"kind": "clase", "id": "fighter"}})
    with pytest.raises(ErrorEntidad):
        cargar_compendio([MontajeCapa("srd", raiz)])


# --- HC-11: el loader publica el resolutor visibility-safe ---


def test_publicacion_es_visibility_safe(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path, entidades={"clases/fighter.json": _fighter()})
    res = cargar_compendio([MontajeCapa("srd", raiz)])
    assert not hasattr(res, "almacen")
    assert not hasattr(res, "obtener")
    with pytest.raises(TypeError):
        res.resolver(ReferenciaTipada(IdentidadCanonica("srd", "clase", "fighter"), "clase"))  # type: ignore[call-arg]


def test_raiz_inexistente_manifest_ausente(tmp_path: Path) -> None:
    with pytest.raises(ErrorManifiesto):
        cargar_compendio([MontajeCapa("srd", tmp_path / "no_existe")])
