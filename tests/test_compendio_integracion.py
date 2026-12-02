"""W0-E: conformidad integrada entre slices (loader + R3 + visibilidad).

Estos tests ejercitan el camino real source → resolver a través de varias capas y las
fronteras de autoridad únicas. No duplican los tests unitarios de W0-A/B/C/D; cubren
interacciones entre ellas.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.compendio import (
    ContextoVisibilidad,
    EntidadCanonica,
    ErrorEntidad,
    ErrorEntidadDuplicada,
    ErrorKindDirectorio,
    ErrorNamespaceColision,
    ErrorReferencia,
    ErrorSchemaVersion,
    IdentidadCanonica,
    MontajeCapa,
    Procedencia,
    ReferenciaTipada,
    ResolutorCompendio,
    cargar_capa_srd_legacy,
    cargar_compendio,
    construir_resolutor,
    resolver_bare_r3,
)
from dm_agent.esquemas.catalogo import EntradaClase

#: Raíz de los fixtures estáticos obligatorios de W0-E (FILE-MAP §4).
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "compendio"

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


def _entidad(
    ns: str, kind: str, local_id: str, *, content_class: str = "srd", redistribuible: bool = True
) -> EntidadCanonica:
    return EntidadCanonica(
        identidad=IdentidadCanonica(ns, kind, local_id),
        contenido=None,
        procedencia=Procedencia("S", "V", "L", "A", content_class, redistribuible),
    )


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


def _conocidos(
    res: ResolutorCompendio, kind: str, ctx: ContextoVisibilidad | None = None
) -> tuple[str, ...]:
    return res.conocidos(kind=kind, ctx=ctx or ContextoVisibilidad())


def _ref(ns: str, kind: str, local_id: str) -> ReferenciaTipada:
    return ReferenciaTipada(IdentidadCanonica(ns, kind, local_id), kind)


# --- Fachada ---


def test_facade_exporta_superficie_publica_frozen() -> None:
    import dm_agent.compendio as compendio

    esperados = {
        "IdentidadCanonica",
        "ReferenciaTipada",
        "parse_referencia",
        "resolver_bare_r3",
        "Manifiesto",
        "Procedencia",
        "ProcedenciaEntidad",
        "procedencia_efectiva",
        "REGISTRO_FAMILIAS",
        "familia_por_kind",
        "EntidadCanonica",
        "ResolutorCompendio",
        "construir_resolutor",
        "ContextoVisibilidad",
        "PoliticaVisibilidad",
        "politica_publica",
        "MontajeCapa",
        "cargar_compendio",
        "cargar_capa_srd_legacy",
    }
    assert esperados <= set(compendio.__all__)
    assert "_AlmacenCanonico" not in compendio.__all__


# --- Loader + visibilidad end-to-end ---


def test_integracion_loader_publica_resolutor_visibility_safe(tmp_path: Path) -> None:
    raiz = _raiz(
        tmp_path,
        entidades={
            "clases/fighter.json": _fighter(),
            "especies/human.json": {
                "kind": "especie",
                "id": "human",
                "nombre": "H",
                "descripcion": "d",
            },
        },
        manifest=_manifest(redistribuible=True),
    )
    raiz_privada = _raiz(
        tmp_path / "priv",
        manifest=_manifest("private", content_class="private", redistribuible=True),
        entidades={
            "clases/secreto.json": _fighter(
                id="secreto", provenance={"content_class": "private", "redistribuible": True}
            )
        },
    )

    res = cargar_compendio([MontajeCapa("srd", raiz), MontajeCapa("private", raiz_privada)])
    assert isinstance(res, ResolutorCompendio)

    assert _conocidos(res, "clase") == ("srd:clase:fighter",)
    with pytest.raises(ErrorReferencia) as exc:
        res.resolver(_ref("private", "clase", "secreto"), ContextoVisibilidad())
    assert exc.value.codigo == "TARGET_NOT_FOUND"

    ctx_privado = ContextoVisibilidad(
        incluir_privado=True, namespaces_autorizados=frozenset({"private"})
    )
    assert (
        res.resolver(_ref("private", "clase", "secreto"), ctx_privado).identidad.local_id
        == "secreto"
    )


# --- Identidad / scope entre capas ---


def test_integracion_srd_y_campana_mismo_local_id_no_se_fusionan(tmp_path: Path) -> None:
    srd = _raiz(tmp_path / "srd", entidades={"clases/fighter.json": _fighter()})
    camp = _raiz(
        tmp_path / "camp",
        manifest=_manifest("campaign_aurora", content_class="homebrew"),
        entidades={"clases/fighter.json": _fighter()},
    )
    res = cargar_compendio([MontajeCapa("srd", srd), MontajeCapa("campaign_aurora", camp)])

    ctx = ContextoVisibilidad(namespaces_autorizados=frozenset({"srd", "campaign_aurora"}))
    srd_e = res.resolver(_ref("srd", "clase", "fighter"), ctx)
    camp_e = res.resolver(_ref("campaign_aurora", "clase", "fighter"), ctx)
    assert srd_e.identidad != camp_e.identidad

    # El contexto público no ve la capa de campaña.
    assert _conocidos(res, "clase", ContextoVisibilidad()) == ("srd:clase:fighter",)


def test_integracion_legacy_y_filesystem_srd_no_se_fusionan() -> None:
    _, legacy = cargar_capa_srd_legacy()
    # Un candidato que combine la proyección R3 con una entidad srd homónima debe fallar.
    with pytest.raises(ErrorEntidadDuplicada):
        construir_resolutor([*legacy, _entidad("srd", "clase", "fighter")])


# --- Atomicidad entre capas ---


def test_integracion_fallo_tardio_multimontaje_no_publica(tmp_path: Path) -> None:
    buena = _raiz(tmp_path / "buena", entidades={"clases/fighter.json": _fighter()})
    previo = cargar_compendio([MontajeCapa("srd", buena)])

    from dm_agent.compendio import ErrorEntidad

    mala = _raiz(
        tmp_path / "mala",
        manifest=_manifest("campaign_b", content_class="homebrew"),
        entidades={"clases/rogue.json": {"kind": "clase", "id": "rogue"}},
    )
    with pytest.raises(ErrorEntidad):
        cargar_compendio([MontajeCapa("srd", buena), MontajeCapa("campaign_b", mala)])

    assert _conocidos(previo, "clase") == ("srd:clase:fighter",)


# --- Visibilidad vs redistribución ---


def test_integracion_redistribucion_no_es_visibilidad(tmp_path: Path) -> None:
    visible_no_redistribuible = _entidad("srd", "clase", "rogue", redistribuible=False)
    privado_redistribuible = _entidad(
        "private", "clase", "candado", content_class="private", redistribuible=True
    )
    res = construir_resolutor([visible_no_redistribuible, privado_redistribuible])

    assert (
        res.resolver(
            _ref("srd", "clase", "rogue"), ContextoVisibilidad()
        ).procedencia.redistribuible
        is False
    )
    with pytest.raises(ErrorReferencia):
        res.resolver(_ref("private", "clase", "candado"), ContextoVisibilidad())


# --- Referencias entre capas cargadas ---


def test_integracion_referencia_campana_a_srd_resuelve_y_a_otra_campana_no(tmp_path: Path) -> None:
    srd = _raiz(
        tmp_path / "srd",
        entidades={
            "clases/fighter.json": _fighter(),
            "especies/human.json": {
                "kind": "especie",
                "id": "human",
                "nombre": "H",
                "descripcion": "d",
            },
        },
    )
    camp_a = _raiz(
        tmp_path / "a",
        manifest=_manifest("campaign_a", content_class="homebrew"),
        entidades={"clases/fighter.json": _fighter(referencias=["srd:especie:human"])},
    )
    res = cargar_compendio([MontajeCapa("srd", srd), MontajeCapa("campaign_a", camp_a)])
    assert _conocidos(
        res, "clase", ContextoVisibilidad(namespaces_autorizados=frozenset({"campaign_a"}))
    ) == ("campaign_a:clase:fighter",)

    camp_b = _raiz(
        tmp_path / "b",
        manifest=_manifest("campaign_b", content_class="homebrew"),
        entidades={"clases/fighter.json": _fighter(referencias=["campaign_a:clase:fighter"])},
    )
    camp_a_sin_refs = _raiz(
        tmp_path / "a2",
        manifest=_manifest("campaign_a", content_class="homebrew"),
        entidades={"clases/fighter.json": _fighter()},
    )
    with pytest.raises(ErrorReferencia) as exc:
        cargar_compendio(
            [
                MontajeCapa("campaign_a", camp_a_sin_refs),
                MontajeCapa("campaign_b", camp_b),
            ]
        )
    assert exc.value.codigo == "SCOPE"


# --- R3 autoridad única y determinismo ---


def test_integracion_r3_una_sola_autoridad() -> None:
    from dm_agent.personaje.catalogo import cargar_catalogo

    catalogo = cargar_catalogo()
    _, entidades = cargar_capa_srd_legacy()
    assert {e.identidad for e in entidades} == {
        IdentidadCanonica("srd", "clase", c.id) for c in catalogo.clases
    } | {IdentidadCanonica("srd", "especie", e.id) for e in catalogo.especies} | {
        IdentidadCanonica("srd", "trasfondo", t.id) for t in catalogo.trasfondos
    }
    # `cargar_catalogo` sigue siendo la autoridad tras adaptar.
    assert cargar_catalogo().clases[0].id == catalogo.clases[0].id
    assert str(resolver_bare_r3("fighter", kind_esperado="clase")) == "srd:clase:fighter"


def test_integracion_determinismo_multimontaje(tmp_path: Path) -> None:
    srd = _raiz(tmp_path / "srd", entidades={"clases/fighter.json": _fighter()})
    camp = _raiz(
        tmp_path / "camp",
        manifest=_manifest("campaign_aurora", content_class="homebrew"),
        entidades={"clases/rogue.json": _fighter(id="rogue")},
    )
    montajes = [MontajeCapa("srd", srd), MontajeCapa("campaign_aurora", camp)]
    a = cargar_compendio(montajes)
    b = cargar_compendio(montajes)
    ctx = ContextoVisibilidad(namespaces_autorizados=frozenset({"srd", "campaign_aurora"}))
    assert a.conocidos(kind="clase", ctx=ctx) == b.conocidos(kind="clase", ctx=ctx)
    assert [e.identidad.local_id for e in a.enumerar(namespace="srd", kind="clase", ctx=ctx)] == [
        "fighter"
    ]


# --- Sin bypass de contexto ---


def test_integracion_resolutor_loaded_exige_contexto(tmp_path: Path) -> None:
    raiz = _raiz(tmp_path, entidades={"clases/fighter.json": _fighter()})
    res = cargar_compendio([MontajeCapa("srd", raiz)])

    assert not hasattr(res, "almacen")
    assert not hasattr(res, "obtener")
    with pytest.raises(TypeError):
        res.conocidos(kind="clase")  # type: ignore[call-arg]


# --- Fixtures estáticos W0-E (FILE-MAP §4): consumo real por interfaces aprobadas ---


def test_fixtures_entidad_cargan_y_mapean() -> None:
    res = cargar_compendio([MontajeCapa("srd", FIXTURES / "entidad")])

    assert _conocidos(res, "clase") == ("srd:clase:fighter", "srd:clase:rogue")
    assert _conocidos(res, "especie") == ("srd:especie:elf",)
    assert _conocidos(res, "trasfondo") == ("srd:trasfondo:sage",)

    fighter = res.resolver(_ref("srd", "clase", "fighter"), ContextoVisibilidad())
    assert fighter.identidad == IdentidadCanonica("srd", "clase", "fighter")
    assert fighter.contenido.id == "fighter"
    assert fighter.contenido.nombre == "Guerrero"


def test_fixtures_colision_mismo_namespace_falla_cerrado() -> None:
    with pytest.raises(ErrorNamespaceColision) as exc:
        cargar_compendio(
            [
                MontajeCapa("srd", FIXTURES / "colision/a"),
                MontajeCapa("srd", FIXTURES / "colision/b"),
            ]
        )
    assert exc.value.codigo == "NAMESPACE_REPETIDO"


def test_fixtures_campaign_scope_respetado() -> None:
    res = cargar_compendio(
        [
            MontajeCapa("campaign_a", FIXTURES / "campaign_a"),
            MontajeCapa("campaign_b", FIXTURES / "campaign_b"),
        ]
    )
    assert _conocidos(res, "clase", ContextoVisibilidad()) == ()

    ctx_a = ContextoVisibilidad(namespaces_autorizados=frozenset({"campaign_a"}))
    assert _conocidos(res, "clase", ctx_a) == ("campaign_a:clase:fighter",)
    with pytest.raises(ErrorReferencia) as exc:
        res.resolver(_ref("campaign_b", "clase", "fighter"), ctx_a)
    assert exc.value.codigo == "TARGET_NOT_FOUND"


@pytest.mark.parametrize(
    "fixture, error",
    [
        ("malformado", ErrorEntidad),
        ("schema_malo", ErrorSchemaVersion),
        ("kind_malo", ErrorKindDirectorio),
    ],
)
def test_fixtures_invalidas_fallan_por_su_causa(fixture: str, error: type[Exception]) -> None:
    with pytest.raises(error):
        cargar_compendio([MontajeCapa("srd", FIXTURES / fixture)])


def test_fixtures_privado_oculto_y_veto_efectivo() -> None:
    res = cargar_compendio([MontajeCapa("private", FIXTURES / "privado")])
    ref = _ref("private", "clase", "secreto")

    assert res.conocidos(kind="clase", ctx=ContextoVisibilidad()) == ()
    assert res.enumerar(namespace="private", kind="clase", ctx=ContextoVisibilidad()) == ()
    with pytest.raises(ErrorReferencia) as exc:
        res.resolver(ref, ContextoVisibilidad())
    assert exc.value.codigo == "TARGET_NOT_FOUND"

    ctx_privado = ContextoVisibilidad(
        incluir_privado=True, namespaces_autorizados=frozenset({"private"})
    )
    entidad = res.resolver(ref, ctx_privado)
    assert entidad.procedencia.content_class == "private"
    assert entidad.procedencia.redistribuible is False


def test_fixtures_referencias_valida_ausente_y_cross_scope() -> None:
    cargar_compendio([MontajeCapa("srd", FIXTURES / "refs/valida")])  # no lanza

    with pytest.raises(ErrorReferencia) as ausente:
        cargar_compendio([MontajeCapa("srd", FIXTURES / "refs/ausente")])
    assert ausente.value.codigo == "AUSENTE"

    with pytest.raises(ErrorReferencia) as scope:
        cargar_compendio(
            [
                MontajeCapa("campaign_origen", FIXTURES / "refs/cross_a"),
                MontajeCapa("campaign_destino", FIXTURES / "refs/cross_b"),
            ]
        )
    assert scope.value.codigo == "SCOPE"


def test_fixtures_md_injection_markdown_no_es_autoridad() -> None:
    md = FIXTURES / "md_injection" / "clases" / "rogue.md"
    assert md.is_file()  # el fixture contiene Markdown real...
    res = cargar_compendio([MontajeCapa("srd", FIXTURES / "md_injection")])
    assert _conocidos(res, "clase") == ("srd:clase:fighter",)  # ...que NO es autoridad


def test_fixtures_duplicado_con_legacy_falla_cerrado() -> None:
    _, legacy = cargar_capa_srd_legacy()
    datos = json.loads((FIXTURES / "duplicado" / "clases" / "fighter.json").read_text("utf-8"))
    datos.pop("kind")
    fixture = EntidadCanonica(
        identidad=IdentidadCanonica("srd", "clase", "fighter"),
        contenido=EntradaClase.model_validate(datos),
        procedencia=legacy[0].procedencia,
    )
    with pytest.raises(ErrorEntidadDuplicada):
        construir_resolutor([*legacy, fixture])


def test_fixtures_atomicidad_estado_previo_intacto() -> None:
    publicado = cargar_compendio([MontajeCapa("srd", FIXTURES / "entidad")])
    with pytest.raises(ErrorEntidad):
        cargar_compendio(
            [
                MontajeCapa("campaign_a", FIXTURES / "campaign_a"),
                MontajeCapa("srd", FIXTURES / "malformado"),
            ]
        )
    assert _conocidos(publicado, "clase") == ("srd:clase:fighter", "srd:clase:rogue")
