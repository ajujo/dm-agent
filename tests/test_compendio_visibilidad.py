"""W0-C: índice canónico y resolución visibility-safe (W0-T08, T20, T21, T29, T30).

Contrato: `REFERENCE-DESIGN-R4-W0.md` §8/§9/§11, `TEST-MATRIX-R4-W0.md` (T08/T20/T21/T29/T30),
`R4-W0-DC-01-HC9.md` (visibilidad ≠ redistribución). Sin filesystem ni loader: entidades en
memoria explícitas.
"""

from __future__ import annotations

import ast
import importlib
import inspect
from pathlib import Path

import pytest

from dm_agent.compendio import (
    CODIGO_NO_ENCONTRADO,
    ContextoVisibilidad,
    EntidadCanonica,
    ErrorEntidadDuplicada,
    ErrorReferencia,
    IdentidadCanonica,
    Procedencia,
    ReferenciaTipada,
    ResolutorCompendio,
    construir_resolutor,
    parse_referencia,
    resolver_bare_r3,
)

_PUBLICO = ContextoVisibilidad()


def _ent(
    namespace: str,
    kind: str,
    local_id: str,
    *,
    content_class: str = "srd",
    redistribuible: bool = True,
    contenido: object = None,
) -> EntidadCanonica:
    return EntidadCanonica(
        identidad=IdentidadCanonica(namespace, kind, local_id),
        contenido=contenido,
        procedencia=Procedencia(
            source="S",
            source_version="V",
            license="L",
            attribution="A",
            content_class=content_class,
            redistribuible=redistribuible,
        ),
    )


def _ref(namespace: str, kind: str, local_id: str) -> ReferenciaTipada:
    return ReferenciaTipada(IdentidadCanonica(namespace, kind, local_id), kind)


def _resolver() -> ResolutorCompendio:
    return construir_resolutor(
        [
            _ent("srd", "clase", "fighter"),
            _ent("srd", "clase", "rogue", redistribuible=False),
            _ent("srd", "especie", "fighter"),
            _ent("private", "clase", "secreto", content_class="private"),
            _ent("campaign_a", "clase", "fighter"),
            _ent("campaign_b", "clase", "fighter"),
        ]
    )


def _fallo(res: ResolutorCompendio, ref: ReferenciaTipada, ctx: ContextoVisibilidad) -> tuple:
    """Error público normalizado: solo se sustituye la referencia aportada por el llamante."""
    try:
        res.resolver(ref, ctx)
    except ErrorReferencia as e:
        return (type(e).__name__, e.codigo, str(e).replace(str(ref.destino), "<ref>"))
    raise AssertionError("se esperaba un fallo de resolución")


# --- W0-T29: no observabilidad de existencia privada ---


def test_t29_privado_existente_y_ausente_son_indistinguibles() -> None:
    res = _resolver()

    existente = _fallo(res, _ref("private", "clase", "secreto"), _PUBLICO)
    ausente = _fallo(res, _ref("private", "clase", "inexistente"), _PUBLICO)

    assert existente == ausente
    assert existente[1] == CODIGO_NO_ENCONTRADO


def test_t29_mensaje_solo_depende_de_la_referencia_del_llamante() -> None:
    res = _resolver()
    ref = _ref("private", "clase", "secreto")

    try:
        res.resolver(ref, _PUBLICO)
    except ErrorReferencia as e:
        assert str(e) == f"[{CODIGO_NO_ENCONTRADO}]: {str(ref.destino)!r}"
    else:  # pragma: no cover
        raise AssertionError("se esperaba fallo")


def test_t29_no_filtra_ids_conocidos_ni_metadatos() -> None:
    res = _resolver()

    try:
        res.resolver(_ref("private", "clase", "secreto"), _PUBLICO)
    except ErrorReferencia as e:
        mensaje = str(e)
    else:  # pragma: no cover
        raise AssertionError("se esperaba fallo")

    for token in ("srd:clase:fighter", "rogue", "campaign_a", "campaign_b"):
        assert token not in mensaje


# --- W0-T30: no observabilidad cross-scope ---


def test_t30_cross_campaign_existente_y_ausente_son_indistinguibles() -> None:
    res = _resolver()

    existente = _fallo(res, _ref("campaign_b", "clase", "fighter"), _PUBLICO)
    ausente = _fallo(res, _ref("campaign_b", "clase", "inexistente"), _PUBLICO)

    assert existente == ausente
    assert existente[1] == CODIGO_NO_ENCONTRADO


def test_t30_scope_autorizado_no_ve_otra_campana_ni_hay_fallback() -> None:
    res = _resolver()
    ctx_a = ContextoVisibilidad(namespaces_autorizados=frozenset({"srd", "campaign_a"}))

    visible = res.resolver(_ref("campaign_a", "clase", "fighter"), ctx_a)
    assert visible.identidad == IdentidadCanonica("campaign_a", "clase", "fighter")

    # campaign_b no cae a srd ni a campaign_a.
    assert _fallo(res, _ref("campaign_b", "clase", "fighter"), ctx_a)[1] == CODIGO_NO_ENCONTRADO


# --- W0-T08: campañas distintas no se fusionan ---


def test_t08_campanas_no_se_fusionan() -> None:
    res = _resolver()
    a = _ent("campaign_a", "clase", "fighter")
    b = _ent("campaign_b", "clase", "fighter")

    assert a.identidad != b.identidad
    assert len({a.identidad, b.identidad}) == 2

    ctx_a = ContextoVisibilidad(namespaces_autorizados=frozenset({"campaign_a"}))
    assert res.resolver(_ref("campaign_a", "clase", "fighter"), ctx_a).identidad == a.identidad
    assert _fallo(res, _ref("campaign_b", "clase", "fighter"), ctx_a)[1] == CODIGO_NO_ENCONTRADO


# --- W0-T20 / W0-T21: enumeración y diagnósticos ---


def test_t20_privado_fuera_de_enumeracion_publica() -> None:
    res = _resolver()

    assert res.enumerar(namespace="private", kind="clase", ctx=_PUBLICO) == ()
    publicas = res.enumerar(namespace="srd", kind="clase", ctx=_PUBLICO)
    assert {e.identidad.local_id for e in publicas} == {"fighter", "rogue"}


def test_t21_conocidos_excluye_privado() -> None:
    res = _resolver()

    conocidos = res.conocidos(kind="clase", ctx=_PUBLICO)
    assert conocidos == ("srd:clase:fighter", "srd:clase:rogue")
    assert all("private" not in c and "campaign_" not in c for c in conocidos)


# --- C12/C11/C13: contexto obligatorio y sin bypass público ---


def test_c12_toda_operacion_exige_contexto() -> None:
    res = _resolver()

    with pytest.raises(TypeError):
        res.resolver(_ref("srd", "clase", "fighter"))  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        res.enumerar(namespace="srd", kind="clase")  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        res.conocidos(kind="clase")  # type: ignore[call-arg]


def test_c11_sin_bypass_publico_ni_almacen_expuesto() -> None:
    res = _resolver()

    for atributo in ("obtener", "almacen", "indice", "todos", "_por_identidad"):
        assert not hasattr(res, atributo)

    import dm_agent.compendio as paquete

    assert "_AlmacenCanonico" not in paquete.__all__
    assert "filtrar_conocidos" not in paquete.__all__


def test_c13_contexto_por_defecto_no_abre_privado() -> None:
    res = _resolver()

    assert _PUBLICO.incluir_privado is False
    assert _PUBLICO.namespaces_autorizados is None
    with pytest.raises(ErrorReferencia):
        res.resolver(_ref("private", "clase", "secreto"), _PUBLICO)

    ctx_privado = ContextoVisibilidad(
        incluir_privado=True, namespaces_autorizados=frozenset({"private"})
    )
    assert (
        res.resolver(_ref("private", "clase", "secreto"), ctx_privado).identidad.local_id
        == "secreto"
    )


# --- C14/C15/C16: duplicados y publicación atómica ---


def test_c14_c16_duplicado_falla_cerrado() -> None:
    with pytest.raises(ErrorEntidadDuplicada) as exc:
        construir_resolutor(
            [
                _ent("srd", "clase", "fighter"),
                _ent("srd", "clase", "fighter"),
            ]
        )
    assert exc.value.codigo == "DUPLICADA"


def test_c15_construccion_fallida_no_publica_parcial() -> None:
    with pytest.raises(ErrorEntidadDuplicada):
        construir_resolutor(
            [
                _ent("srd", "clase", "fighter"),
                _ent("srd", "clase", "fighter"),
            ]
        )


# --- C17/C18: identidades distintas por namespace/kind ---


def test_c17_c18_mismo_local_id_distinto_namespace_o_kind() -> None:
    res = _resolver()

    clase = res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO)
    especie = res.resolver(_ref("srd", "especie", "fighter"), _PUBLICO)

    assert clase.identidad.kind == "clase"
    assert especie.identidad.kind == "especie"
    assert clase.identidad != especie.identidad
    assert len({clase.identidad, especie.identidad}) == 2


# --- C19/C23: resultados inmutables, sin alias mutable ---


def test_c19_c23_resultados_inmutables() -> None:
    entradas = [_ent("srd", "clase", "fighter")]
    res = construir_resolutor(entradas)

    # Mutar el input del llamador no altera el índice publicado.
    entradas.append(_ent("srd", "clase", "rogue"))
    assert {
        e.identidad.local_id for e in res.enumerar(namespace="srd", kind="clase", ctx=_PUBLICO)
    } == {"fighter"}

    resultado = res.enumerar(namespace="srd", kind="clase", ctx=_PUBLICO)
    assert isinstance(resultado, tuple)


# --- C5/C6/C7: no fallback, bare rechazado, tipado por kind ---


def test_c5_namespace_incorrecto_no_cae_a_srd() -> None:
    res = _resolver()

    assert _fallo(res, _ref("campaign_a", "clase", "fighter"), _PUBLICO)[1] == CODIGO_NO_ENCONTRADO
    # srd sí tiene fighter: no se usa como fallback.
    assert res.resolver(_ref("srd", "clase", "fighter"), _PUBLICO).identidad.namespace == "srd"


def test_c6_generico_rechaza_bare() -> None:
    with pytest.raises(ErrorReferencia) as exc:
        parse_referencia("fighter", kind_esperado="clase")
    assert exc.value.codigo == "SIN_CUALIFICAR"


def test_c7_tipado_no_resuelve_otro_kind() -> None:
    with pytest.raises(ErrorReferencia) as exc:
        parse_referencia("srd:especie:fighter", kind_esperado="clase")
    assert exc.value.codigo == "KIND_INCORRECTO"


# --- C20/C21: visibilidad independiente de redistribución ---


def test_c20_no_redistribuible_visible_no_se_oculta() -> None:
    res = _resolver()

    # `rogue` es redistribuible=False pero visible: la visibilidad no depende de la elegibilidad.
    assert res.resolver(_ref("srd", "clase", "rogue"), _PUBLICO).identidad.local_id == "rogue"
    assert "srd:clase:rogue" in res.conocidos(kind="clase", ctx=_PUBLICO)


def test_c21_redistribuible_pero_privado_no_se_expone() -> None:
    res = construir_resolutor(
        [_ent("private", "clase", "candado", content_class="private", redistribuible=True)]
    )

    with pytest.raises(ErrorReferencia) as exc:
        res.resolver(_ref("private", "clase", "candado"), _PUBLICO)
    assert exc.value.codigo == CODIGO_NO_ENCONTRADO
    assert res.enumerar(namespace="private", kind="clase", ctx=_PUBLICO) == ()


def test_c22_referencia_a_oculto_no_revela() -> None:
    res = _resolver()

    assert _fallo(res, _ref("private", "clase", "secreto"), _PUBLICO) == _fallo(
        res, _ref("private", "clase", "otro_inexistente"), _PUBLICO
    )


# --- C24/C25: regresión W0-A / W0-B ---


def test_c24_w0a_identidad_y_bare_intactos() -> None:
    assert str(resolver_bare_r3("fighter", kind_esperado="clase")) == "srd:clase:fighter"
    assert IdentidadCanonica("srd", "clase", "fighter") == IdentidadCanonica(
        "srd", "clase", "fighter"
    )
    with pytest.raises(ErrorReferencia) as exc:
        parse_referencia("fighter", kind_esperado="clase")
    assert exc.value.codigo == "SIN_CUALIFICAR"


def test_c25_w0b_elegibilidad_intacta() -> None:
    from dm_agent.compendio import procedencia_efectiva

    defaults = Procedencia(
        source="S",
        source_version="V",
        license="L",
        attribution="A",
        content_class="homebrew",
        redistribuible=True,
    )
    from dm_agent.compendio import ProcedenciaEntidad

    assert (
        procedencia_efectiva(defaults, ProcedenciaEntidad(redistribuible=False)).redistribuible
        is False
    )
    assert (
        procedencia_efectiva(
            defaults, ProcedenciaEntidad(content_class="private", redistribuible=True)
        ).redistribuible
        is False
    )


# --- C26: sin E/S ni loader ---


def test_c26_capa_sin_loader_ni_io() -> None:
    import dm_agent.compendio.indice as indice
    import dm_agent.compendio.visibilidad as visibilidad

    permitidos = {
        "__future__",
        "collections.abc",
        "dataclasses",
        "types",
        "typing",
        "pydantic",
        "dm_agent.esquemas.comun",
        "dm_agent.esquemas.catalogo",
    }
    for modulo in (indice, visibilidad):
        arbol = ast.parse(Path(modulo.__file__).read_text(encoding="utf-8"))
        imports = []
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Import):
                imports += [a.name for a in nodo.names]
            elif isinstance(nodo, ast.ImportFrom):
                imports.append(nodo.module or "")
        for imp in imports:
            assert imp in permitidos or imp.startswith("dm_agent.compendio"), (
                f"{modulo.__name__}: {imp}"
            )
            assert "personaje" not in imp and "estado" not in imp


def test_c26_imports_sin_efectos_de_io() -> None:
    modulo = importlib.import_module("dm_agent.compendio.indice")
    assert hasattr(modulo, "construir_resolutor")
    assert inspect.isclass(modulo.ResolutorCompendio)
