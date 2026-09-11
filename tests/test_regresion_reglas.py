"""Tests I-8 del contrato de regresión R0-04: ninguna regla decorativa.

Qué protege: que cada regla del regresor tenga un negro (que dispara) y un blanco
(que no dispara), y que el conjunto de reglas se derive estructuralmente por
``dataclasses.fields()`` — no por una lista paralela escrita a mano.

K3 (spec §13): igualdad de conjuntos de reglas, cada negro dispara y cada blanco
no. Una regla sin negro o sin blanco es un ``TypeError`` en import, no un test
rojo que nadie mira.

Corrige el F3 de la primera pasada: K3 comparaba ``n(NEGRO_*) ≥ len(REGLAS)`` con
una constante escrita a mano; añadir una regla sin negro no cambiaba ningún
recuento. Ahora los campos del dataclass SON el inventario y el test exige
igualdad exacta.

Qué NO protege: que el auditor subyacente sea semánticamente correcto (I-2).
"""

from __future__ import annotations

import dataclasses


class TestRegistroEstructural:
    """El conjunto de reglas se deriva por dataclasses.fields, no por lista a mano."""

    def test_campos_son_reglas(self) -> None:
        from scripts._regreso.reglas import Regla, ReglasR004

        for f in dataclasses.fields(ReglasR004):
            valor = getattr(ReglasR004, f.name)
            assert isinstance(valor, Regla), (
                f"campo {f.name!r} de ReglasR004 no es una Regla: {type(valor)}"
            )

    def test_nombres_coinciden_con_campos(self) -> None:
        """El nombre de cada regla coincide con el nombre del campo que la contiene.

        Si alguien renombrara un campo sin actualizar la Regla (o viceversa),
        la derivación por fields() y el dict reglas() divergirían.
        """
        from scripts._regreso.reglas import ReglasR004, reglas

        campos = {f.name for f in dataclasses.fields(ReglasR004)}
        nombres = set(reglas().keys())
        assert campos == nombres, (
            f"los campos de ReglasR004 ({campos}) no coinciden con los nombres "
            f"de reglas ({nombres}): una regla decorativa o mal nombrada"
        )

    def test_nombres_reglas_derivados(self) -> None:
        from scripts._regreso.reglas import ReglasR004, nombres_reglas

        esperados = frozenset(f.name for f in dataclasses.fields(ReglasR004))
        assert nombres_reglas() == esperados

    def test_toda_regla_tiene_auditor(self) -> None:
        """Cada regla tiene un auditor registrado en _AUDITORS.

        Sin esto, auditar_fragmento devolvería 'regla desconocida' y el negro
        no dispararía — la regla sería decorativa sin que ningún test lo viera.
        """
        from scripts._regreso.reglas import _AUDITORS, reglas

        for nombre in reglas():
            assert nombre in _AUDITORS, (
                f"la regla {nombre!r} no tiene auditor en _AUDITORS: es decorativa"
            )


class TestNegrosDisparan:
    """Cada negro DEBE disparar su regla. Sin esto, borrar el auditor pasa desapercibido."""

    def test_cada_negro_dispara(self) -> None:
        from scripts._regreso.reglas import auditar_fragmento, reglas

        for nombre, regla in reglas().items():
            violaciones = auditar_fragmento(regla.negro, nombre)
            assert violaciones, (
                f"el negro de {nombre!r} no dispara: el auditor es decorativo. "
                f"violaciones={violaciones}"
            )


class TestBlancosNoDisparan:
    """Cada blanco NO debe disparar su regla (falsos positivos).

    Sin esto, un auditor que marca todo pasaría los negros y nadie lo notaría.
    """

    def test_cada_blanco_no_dispara(self) -> None:
        from scripts._regreso.reglas import auditar_fragmento, reglas

        for nombre, regla in reglas().items():
            violaciones = auditar_fragmento(regla.blanco, nombre)
            assert violaciones == [], f"el blanco de {nombre!r} dispara falsamente: {violaciones}"


class TestReglaSinNegroEsTypeError:
    """Una regla sin negro o sin blanco es TypeError en construcción, no test rojo."""

    def test_regla_sin_negro(self) -> None:
        import pytest

        from scripts._regreso.reglas import Regla

        with pytest.raises(TypeError, match="sin negro"):
            Regla(nombre="x", descripcion="d", negro="", blanco="def f(): pass\n")

    def test_regla_sin_blanco(self) -> None:
        import pytest

        from scripts._regreso.reglas import Regla

        with pytest.raises(TypeError, match="sin blanco"):
            Regla(nombre="x", descripcion="d", negro="def f(): pass\n", blanco="")


class TestEjecutarNegrosYBlancos:
    """K3 completo: igualdad de conjuntos + cada negro dispara + cada blanco no.

    Este es el test de arquitectura que la spec exige: no hay ≥, no hay constante
    escrita a mano. El conjunto sale de dataclasses.fields y se ejecuta todo.
    """

    def test_k3_completo(self) -> None:
        from scripts._regreso.reglas import (
            ReglasR004,
            auditar_fragmento,
            nombres_reglas,
            reglas,
        )

        # Igualdad de conjuntos: campos == nombres de reglas == nombres derivados.
        campos = {f.name for f in dataclasses.fields(ReglasR004)}
        assert nombres_reglas() == frozenset(campos)
        assert set(reglas().keys()) == campos

        # Cada negro dispara y cada blanco no.
        for nombre, regla in reglas().items():
            assert auditar_fragmento(regla.negro, nombre), f"K3: el negro de {nombre!r} no dispara"
            assert not auditar_fragmento(regla.blanco, nombre), (
                f"K3: el blanco de {nombre!r} dispara falsamente"
            )
