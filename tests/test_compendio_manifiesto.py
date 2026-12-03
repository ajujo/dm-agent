"""W0-B: manifiesto, procedencia y boundary de familia (W0-T18, W0-T19).

Contrato: `REFERENCE-DESIGN-R4-W0.md` §3/§5, `TEST-MATRIX-R4-W0.md` W0-T18/T19.
Sin filesystem, catálogo, índice ni visibilidad: solo datos puros y deterministas.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.compendio import (
    REGISTRO_FAMILIAS,
    IdentidadCanonica,
    Manifiesto,
    Procedencia,
    ProcedenciaEntidad,
    familia_por_kind,
    procedencia_efectiva,
)
from dm_agent.esquemas.catalogo import (
    EntradaClase,
    EntradaConjuro,
    EntradaEspecie,
    EntradaObjeto,
    EntradaRasgo,
    EntradaTrasfondo,
)

_CAMPOS = ("source", "source_version", "license", "attribution", "content_class", "redistribuible")


def _defaults() -> Procedencia:
    return Procedencia(
        source="srd_5.2.1",
        source_version="5.2.1",
        license="CC-BY-4.0",
        attribution="SRD 5.1 (CC-BY-4.0)",
        content_class="srd",
        redistribuible=True,
    )


def _manifiesto(**overrides: object) -> Manifiesto:
    base: dict[str, object] = {
        "namespace": "srd",
        "schema_version": {"clase": 1, "especie": 1, "trasfondo": 1},
        "source": "srd_5.2.1",
        "source_version": "5.2.1",
        "license": "CC-BY-4.0",
        "attribution": "SRD 5.1 (CC-BY-4.0)",
        "content_class": "srd",
        "redistribuible": True,
        "namespaces_habilitados": ["srd"],
    }
    base.update(overrides)
    return Manifiesto(**base)


def test_t18_herencia_determinista_sin_excepcion() -> None:
    defaults = _defaults()

    assert procedencia_efectiva(defaults) == defaults
    assert procedencia_efectiva(defaults, ProcedenciaEntidad()) == defaults
    # Determinismo: mismo input ⇒ mismo output.
    assert procedencia_efectiva(defaults, ProcedenciaEntidad()) == procedencia_efectiva(
        defaults, ProcedenciaEntidad()
    )


def test_t18_ejes_de_version_independientes() -> None:
    manifiesto = _manifiesto(schema_version={"clase": 7, "especie": 1, "trasfondo": 1})
    entidad = ProcedenciaEntidad(content_revision=42)

    # Tres ejes con valores distintos: un alias/derivación sería detectable.
    assert manifiesto.schema_version["clase"] == 7
    assert manifiesto.source_version == "5.2.1"
    assert entidad.content_revision == 42
    assert entidad.content_revision != manifiesto.schema_version["clase"]
    assert entidad.content_revision != 5


def test_t19_override_parcial_no_borra_campos_no_mencionados() -> None:
    defaults = _defaults()
    # R4-W0-DC-01: sustituir `license` exige redeclarar `redistribuible`.
    excepcion = ProcedenciaEntidad(license="Propia-1.0", redistribuible=True)

    efectiva = procedencia_efectiva(defaults, excepcion)

    assert efectiva.source == "srd_5.2.1"
    assert efectiva.source_version == "5.2.1"
    assert efectiva.attribution == "SRD 5.1 (CC-BY-4.0)"
    assert efectiva.content_class == "srd"
    assert efectiva.license == "Propia-1.0"


def test_t19_excepcion_no_redistribuible_no_contagia() -> None:
    defaults = _defaults()
    privada = ProcedenciaEntidad(content_class="private")

    efectiva_privada = procedencia_efectiva(defaults, privada)
    efectiva_normal = procedencia_efectiva(defaults, ProcedenciaEntidad())

    assert efectiva_privada.content_class == "private"
    assert efectiva_privada.redistribuible is False
    assert efectiva_normal.content_class == "srd"
    assert efectiva_normal.redistribuible is True


def test_t19_excepcion_de_una_entidad_no_afecta_a_otra() -> None:
    defaults = _defaults()

    _ = procedencia_efectiva(defaults, ProcedenciaEntidad(content_class="private"))
    otra = procedencia_efectiva(defaults, ProcedenciaEntidad(source="otra_fuente"))

    assert otra.content_class == "srd"
    assert otra.redistribuible is True
    assert otra.source == "otra_fuente"


def test_semantica_omitido_hereda_cada_campo() -> None:
    defaults = _defaults()

    for campo in _CAMPOS:
        assert getattr(procedencia_efectiva(defaults, ProcedenciaEntidad()), campo) == getattr(
            defaults, campo
        )


@pytest.mark.parametrize("campo", _CAMPOS)
def test_semantica_null_explicito_invalido(campo: str) -> None:
    with pytest.raises(ValidationError):
        ProcedenciaEntidad(**{campo: None})  # type: ignore[arg-type]


@pytest.mark.parametrize("campo", _CAMPOS)
def test_semantica_cadena_vacia_invalida(campo: str) -> None:
    with pytest.raises(ValidationError):
        ProcedenciaEntidad(**{campo: ""})


def test_omitido_y_null_no_son_equivalentes() -> None:
    # Omitir es válido (hereda); null explícito es inválido.
    assert ProcedenciaEntidad() is not None
    with pytest.raises(ValidationError):
        ProcedenciaEntidad(source=None)  # type: ignore[arg-type]


def test_contenido_revision_invalida_si_negativa_o_cero() -> None:
    with pytest.raises(ValidationError):
        ProcedenciaEntidad(content_revision=0)
    with pytest.raises(ValidationError):
        ProcedenciaEntidad(content_revision=-1)


def test_procedencia_efectiva_no_muta_defaults_ni_excepcion() -> None:
    defaults = _defaults()
    excepcion = ProcedenciaEntidad(license="Propia-1.0", redistribuible=True)

    efectiva = procedencia_efectiva(defaults, excepcion)

    assert defaults == _defaults()
    assert excepcion.license == "Propia-1.0"
    assert efectiva is not defaults


def test_manifiesto_extra_forbid() -> None:
    with pytest.raises(ValidationError):
        _manifiesto(paquete=1)


def test_manifiesto_schema_version_validacion() -> None:
    with pytest.raises(ValidationError):
        _manifiesto(schema_version={})
    with pytest.raises(ValidationError):
        _manifiesto(schema_version={"clase": 0})
    with pytest.raises(ValidationError):
        _manifiesto(schema_version={"": 1})


def test_familia_registro_estatico_reutiliza_modelos_r3() -> None:
    assert set(REGISTRO_FAMILIAS) == {
        "clase",
        "especie",
        "trasfondo",
        "objeto",
        "conjuro",
        "rasgo",
    }

    clase = REGISTRO_FAMILIAS["clase"]
    assert (clase.kind, clase.directorio, clase.modelo) == ("clase", "clases", EntradaClase)
    especie = REGISTRO_FAMILIAS["especie"]
    assert (especie.kind, especie.directorio, especie.modelo) == (
        "especie",
        "especies",
        EntradaEspecie,
    )
    trasfondo = REGISTRO_FAMILIAS["trasfondo"]
    assert (trasfondo.kind, trasfondo.directorio, trasfondo.modelo) == (
        "trasfondo",
        "trasfondos",
        EntradaTrasfondo,
    )
    objeto = REGISTRO_FAMILIAS["objeto"]
    assert (objeto.kind, objeto.directorio, objeto.modelo) == ("objeto", "objetos", EntradaObjeto)
    conjuro = REGISTRO_FAMILIAS["conjuro"]
    assert (conjuro.kind, conjuro.directorio, conjuro.modelo) == (
        "conjuro",
        "conjuros",
        EntradaConjuro,
    )
    rasgo = REGISTRO_FAMILIAS["rasgo"]
    assert (rasgo.kind, rasgo.directorio, rasgo.modelo) == ("rasgo", "rasgos", EntradaRasgo)

    assert familia_por_kind("clase") is clase
    assert familia_por_kind("inexistente") is None


def test_familia_es_metadata_auxiliar_no_identidad() -> None:
    # El registro es inmutable: no hay registro dinámico ni last-wins.
    with pytest.raises(TypeError):
        REGISTRO_FAMILIAS["clase"] = None  # type: ignore[index]

    # El `kind` de identidad es independiente del directorio de almacenamiento.
    identidad = IdentidadCanonica("srd", "clase", "fighter")
    assert REGISTRO_FAMILIAS["clase"].directorio == "clases"
    assert identidad.kind == "clase"
    assert identidad == IdentidadCanonica("srd", "clase", "fighter")
    assert len({identidad, IdentidadCanonica("srd", "especie", "fighter")}) == 2


# --- R4-W0-DC-01: elegibilidad de redistribución explícita (HC-9) ---


def test_ct01_no_privado_no_redistribuible() -> None:
    efectiva = procedencia_efectiva(_defaults(), ProcedenciaEntidad(redistribuible=False))

    assert efectiva.content_class == "srd"
    assert efectiva.redistribuible is False


def test_ct02_manifest_positivo_entidad_negativa() -> None:
    defaults = _defaults()
    efectiva = procedencia_efectiva(defaults, ProcedenciaEntidad(redistribuible=False))

    assert efectiva.redistribuible is False
    assert efectiva.source == defaults.source
    assert efectiva.source_version == defaults.source_version
    assert efectiva.license == defaults.license
    assert efectiva.attribution == defaults.attribution
    assert efectiva.content_class == defaults.content_class


def test_ct03_veto_privado_gana_a_declaracion_positiva() -> None:
    privado_por_override = procedencia_efectiva(
        _defaults(), ProcedenciaEntidad(content_class="private", redistribuible=True)
    )
    assert privado_por_override.content_class == "private"
    assert privado_por_override.redistribuible is False

    defaults_privados = Procedencia(
        source="S",
        source_version="V",
        license="L",
        attribution="A",
        content_class="private",
        redistribuible=False,
    )
    reintento = procedencia_efectiva(defaults_privados, ProcedenciaEntidad(redistribuible=True))
    assert reintento.redistribuible is False


def test_ct04_ausencia_no_es_permiso_implicito() -> None:
    defaults_no_redistribuible = Procedencia(
        source="S",
        source_version="V",
        license="L",
        attribution="A",
        content_class="homebrew",
        redistribuible=False,
    )
    assert procedencia_efectiva(defaults_no_redistribuible).redistribuible is False
    assert (
        procedencia_efectiva(defaults_no_redistribuible, ProcedenciaEntidad()).redistribuible
        is False
    )

    # El manifest exige declaración explícita: sin ella no valida (fail-closed).
    with pytest.raises(ValidationError):
        Manifiesto(
            namespace="user",
            schema_version={"clase": 1},
            source="S",
            source_version="V",
            license="L",
            attribution="A",
            content_class="homebrew",
            namespaces_habilitados=["user"],
        )


def test_ct05_licencia_exige_redeclarar_elegibilidad() -> None:
    with pytest.raises(ValidationError):
        ProcedenciaEntidad(license="Restrictiva-1.0")

    efectiva = procedencia_efectiva(
        _defaults(), ProcedenciaEntidad(license="Restrictiva-1.0", redistribuible=False)
    )
    assert efectiva.license == "Restrictiva-1.0"
    assert efectiva.redistribuible is False


@pytest.mark.parametrize("valor", [None, "", 1, 0, "true", "false"])
def test_ct06_redistribuible_estricto_invalido(valor: object) -> None:
    with pytest.raises(ValidationError):
        ProcedenciaEntidad(redistribuible=valor)  # type: ignore[arg-type]


def test_ct06_redistribuible_bool_valido() -> None:
    assert ProcedenciaEntidad(redistribuible=True).redistribuible is True
    assert ProcedenciaEntidad(redistribuible=False).redistribuible is False


def test_ct07_pureza_redistribuible() -> None:
    defaults = _defaults()
    excepcion = ProcedenciaEntidad(redistribuible=False)

    _ = procedencia_efectiva(defaults, excepcion)

    assert defaults == _defaults()
    assert excepcion.redistribuible is False
    assert excepcion.source is None


def test_ct08_entidades_independientes() -> None:
    defaults = _defaults()

    restringida = procedencia_efectiva(defaults, ProcedenciaEntidad(redistribuible=False))
    normal = procedencia_efectiva(defaults, ProcedenciaEntidad())

    assert restringida.redistribuible is False
    assert normal.redistribuible is True


def test_ct09_sin_inferencia_legal() -> None:
    defaults = _defaults()

    # La elegibilidad la gobierna el campo explícito, no la prosa de la licencia.
    con_licencia_restrictiva = procedencia_efectiva(
        defaults, ProcedenciaEntidad(license="Todos-los-derechos-reservados", redistribuible=True)
    )
    with_license_mit = procedencia_efectiva(
        defaults, ProcedenciaEntidad(license="MIT", redistribuible=False)
    )

    assert con_licencia_restrictiva.redistribuible is True
    assert with_license_mit.redistribuible is False


def test_ct10_inmutabilidad_anidada_del_manifest() -> None:
    schema = {"clase": 1, "especie": 1, "trasfondo": 1}
    namespaces = ["srd"]
    manifiesto = _manifiesto(schema_version=schema, namespaces_habilitados=namespaces)

    # Mutar el input del llamador no afecta al estado validado.
    schema["clase"] = 99
    namespaces.append("otro")
    assert manifiesto.schema_version["clase"] == 1
    assert list(manifiesto.namespaces_habilitados) == ["srd"]

    # El estado anidado expuesto es inmutable.
    with pytest.raises(TypeError):
        manifiesto.schema_version["clase"] = 5  # type: ignore[index]
    with pytest.raises(TypeError):
        manifiesto.namespaces_habilitados.append("x")
