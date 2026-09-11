"""Tests para scripts/_regreso/diferencial.py — motor de diferencial R0-04.

Qué protege: que el contrato detecte borros (ausente), debilitamientos
(baja de métrica / aserción trivial / suelo universal), reintroducciones de ids
retirados y base ausente; y que crecer el árbol sea verde sin exigir igualdad
de conteo (errata R0-04-E1).
Qué NO protege: la corrección semántica de las métricas (I-2) ni la supresión
(I-3, otra guarda).

Los casos se construyen en tmp_path. Las refutaciones "reales" copian ficheros
del repo a tmp y los mutan; nunca tocan el árbol real.
"""

from __future__ import annotations

import json
import re
import shutil
import textwrap
from pathlib import Path

import pytest

from scripts._regreso.diferencial import (
    ROJO,
    VERDE,
    ContratoRoto,
    estados_rojos,
    evaluar_diferencial,
    evaluar_miembros,
    verificar_contrato,
)


def _escribir_raiz(tmp_path: Path, archivos: dict[str, str]) -> Path:
    """Crea una estructura repo sintética en tmp_path con tests/."""
    raiz = tmp_path / "repo"
    (raiz / "tests").mkdir(parents=True)
    for nombre, contenido in archivos.items():
        ruta = raiz / "tests" / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(textwrap.dedent(contenido))
    return raiz


def _escribir_base(raiz: Path, entradas: list[dict]) -> None:
    """Escribe linea_base.jsonl y retiradas.jsonl (vacío) en raiz."""
    dir_datos = raiz / "tests" / "_regreso"
    dir_datos.mkdir(parents=True, exist_ok=True)
    with open(dir_datos / "linea_base.jsonl", "w", encoding="utf-8") as f:
        for e in entradas:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    (dir_datos / "retiradas.jsonl").touch()


def _base(
    id_: str,
    n_comprobaciones: int = 1,
    n_aserciones: int = 1,
    n_raises: int = 0,
    n_llamadas_helper: int = 0,
    n_parametros: int = 0,
) -> dict:
    return {
        "id": id_,
        "n_comprobaciones": n_comprobaciones,
        "n_aserciones": n_aserciones,
        "n_raises": n_raises,
        "n_llamadas_helper": n_llamadas_helper,
        "n_parametros": n_parametros,
    }


class TestEstadosBasicos:
    """Los siete estados del §4, sobre árboles sintéticos."""

    def test_nuevo_verde_sin_regenerar(self, tmp_path: Path) -> None:
        """Crecer el árbol es verde: una def nueva sin entrada en la base es nuevo.

        No exige igualdad de conteo ni regenerar (errata R0-04-E1)."""
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_existente():
                    assert 2 == 1 + 1

                def test_recien_anadido():
                    assert 3 > 0
            """,
            },
        )
        # La base solo conoce test_existente; el árbol tiene también test_recien_anadido.
        _escribir_base(raiz, [_base("test_a.py::test_existente")])

        res = {r.id: r for r in evaluar_diferencial(raiz)}
        assert res["test_a.py::test_existente"].estado == "sin_cambio"
        assert res["test_a.py::test_recien_anadido"].estado == "nuevo"
        # Ningún estado rojo por crecer.
        assert estados_rojos(list(res.values())) == []

    def test_sin_cambio_verde(self, tmp_path: Path) -> None:
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert 2 == 1 + 1
            """,
            },
        )
        _escribir_base(raiz, [_base("test_a.py::test_uno")])

        res = evaluar_diferencial(raiz)
        assert len(res) == 1
        assert res[0].estado == "sin_cambio"
        assert res[0].estado in VERDE

    def test_cambiado_no_debil_verde(self, tmp_path: Path) -> None:
        """Añadir una aserción a un test existente es verde (no baja métrica)."""
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert 2 == 1 + 1
                    assert 3 < 4
            """,
            },
        )
        # La base registra 1 aserción; el árbol ahora tiene 2 (crece, no baja).
        _escribir_base(
            raiz,
            [
                _base(
                    "test_a.py::test_uno",
                    n_comprobaciones=1,
                    n_aserciones=1,
                    n_raises=0,
                    n_llamadas_helper=0,
                    n_parametros=0,
                )
            ],
        )

        res = evaluar_diferencial(raiz)
        assert res[0].estado in VERDE

    def test_debilitado_baja_metrica(self, tmp_path: Path) -> None:
        """Quitar una aserción baja n_aserciones ⇒ debilitado."""
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert 2 == 1 + 1
            """,
            },
        )
        # La base registra 3 aserciones; el árbol solo tiene 1.
        _escribir_base(raiz, [_base("test_a.py::test_uno", n_comprobaciones=3, n_aserciones=3)])

        res = evaluar_diferencial(raiz)
        assert res[0].estado == "debilitado"
        assert any("n_aserciones" in m for m in res[0].motivos)

    def test_debilitado_baja_raises(self, tmp_path: Path) -> None:
        """Quitar un pytest.raises baja n_raises ⇒ debilitado."""
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                def test_uno():
                    assert 1 == 1
            """,
            },
        )
        # La base registra un raises; el árbol ya no lo tiene.
        _escribir_base(raiz, [_base("test_a.py::test_uno", n_comprobaciones=2, n_raises=1)])

        res = evaluar_diferencial(raiz)
        assert res[0].estado == "debilitado"
        assert any("n_raises" in m for m in res[0].motivos)

    def test_debilitado_baja_parametros(self, tmp_path: Path) -> None:
        """Reducir un parametrize baja n_parametros ⇒ debilitado."""
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.mark.parametrize("x", [1, 2])
                def test_uno(x):
                    assert x > 0
            """,
            },
        )
        # La base registra 4 parámetros; el árbol solo tiene 2.
        _escribir_base(raiz, [_base("test_a.py::test_uno", n_comprobaciones=1, n_parametros=4)])

        res = evaluar_diferencial(raiz)
        assert res[0].estado == "debilitado"
        assert any("n_parametros" in m for m in res[0].motivos)

    def test_asercion_trivial(self, tmp_path: Path) -> None:
        """Ganar una aserción trivial (assert True) ⇒ debilitado."""
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert 2 == 1 + 1
                    assert True
            """,
            },
        )
        # Métricas no bajan (hay 2 aserciones vs base de 2), pero una es trivial.
        _escribir_base(
            raiz,
            [
                _base(
                    "test_a.py::test_uno",
                    n_comprobaciones=2,
                    n_aserciones=2,
                    n_raises=0,
                    n_llamadas_helper=0,
                    n_parametros=0,
                )
            ],
        )

        res = evaluar_diferencial(raiz)
        assert res[0].estado == "debilitado"
        assert any("trivial" in m for m in res[0].motivos)

    def test_ausente_def_borrada(self, tmp_path: Path) -> None:
        """I-1: una entrada registrada cuya def ya no existe ⇒ ausente (rojo)."""
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_otro():
                    assert 1 == 1
            """,
            },
        )
        # La base registra test_borrado, que ya no está en el árbol.
        _escribir_base(raiz, [_base("test_a.py::test_borrado"), _base("test_a.py::test_otro")])

        res = {r.id: r for r in evaluar_diferencial(raiz)}
        assert res["test_a.py::test_borrado"].estado == "ausente"
        assert res["test_a.py::test_borrado"].estado in ROJO

    def test_retirada_referenciada_no_es_ausente(self, tmp_path: Path) -> None:
        """Una def ausente pero retirada es legal (no rojo)."""
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_otro():
                    assert 2 == 1 + 1
            """,
            },
        )
        dir_datos = raiz / "tests" / "_regreso"
        _escribir_base(raiz, [_base("test_a.py::test_borrado"), _base("test_a.py::test_otro")])
        # Retirar test_borrado con justificación.
        with open(dir_datos / "retiradas.jsonl", "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "test_a.py::test_borrado", "ref": "obsoleto"}) + "\n")

        res = {r.id: r for r in evaluar_diferencial(raiz)}
        # test_borrado no aparece como ausente; solo test_otro.
        assert "test_a.py::test_borrado" not in res
        assert res["test_a.py::test_otro"].estado == "sin_cambio"

    def test_retirada_reintroducida(self, tmp_path: Path) -> None:
        """Un id retirado que vuelve a estar presente ⇒ retirada_reintroducida."""
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_reintroducido():
                    assert 1 == 1
            """,
            },
        )
        # No está en la base (se retiró), pero su id sigue en retiradas.jsonl.
        _escribir_base(raiz, [])
        dir_datos = raiz / "tests" / "_regreso"
        with open(dir_datos / "retiradas.jsonl", "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "test_a.py::test_reintroducido", "ref": "antes"}) + "\n")

        res = {r.id: r for r in evaluar_diferencial(raiz)}
        assert res["test_a.py::test_reintroducido"].estado == "retirada_reintroducida"


class TestSueloUniversal:
    """I-2: el suelo n_comprobaciones >= 1 es universal (registrado y nuevo)."""

    def test_nuevo_con_cero_comprobaciones(self, tmp_path: Path) -> None:
        """Una def nueva sin comprobación ⇒ rojo por el suelo."""
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_vacia():
                    pass
            """,
            },
        )
        _escribir_base(raiz, [])  # base vacía: todo es nuevo.

        res = {r.id: r for r in evaluar_diferencial(raiz)}
        assert res["test_a.py::test_vacia"].estado == "debilitado"
        assert any("suelo" in m for m in res["test_a.py::test_vacia"].motivos)

    def test_registrado_con_cero_comprobaciones(self, tmp_path: Path) -> None:
        """Una def registrada que BAJA a 0 comprobaciones ⇒ rojo por degradación
        de métrica (base=1 → actual=0). Es la rama de bajada, no el suelo.
        """
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_vacia():
                    pass
            """,
            },
        )
        # La base decía que tenía 1 comprobación; ahora tiene 0.
        _escribir_base(raiz, [_base("test_a.py::test_vacia", n_comprobaciones=1)])

        res = {r.id: r for r in evaluar_diferencial(raiz)}
        assert res["test_a.py::test_vacia"].estado == "debilitado"
        assert any("bajó" in m for m in res["test_a.py::test_vacia"].motivos)

    def test_registrada_base_cero_actual_cero_suelo(self, tmp_path: Path) -> None:
        """Suelo universal (§6 I-2 / §13 K11) en la rama REGISTRADA.

        El caso que la degradación de métrica NO cubre: una def registrada cuyo
        valor ya era 0 en la base y sigue 0 en el árbol (no-bajada). Sin la rama
        del suelo en ``evaluar_diferencial`` quedaría ``sin_cambio`` (verde). Este
        negro es el que refuta esa rama; el de arriba dispara antes por bajada.
        """
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_vacia():
                    pass
            """,
            },
        )
        # Base y árbol coinciden en 0 comprobaciones: no hay bajada que comparar.
        _escribir_base(
            raiz,
            [
                _base(
                    "test_a.py::test_vacia",
                    n_comprobaciones=0,
                    n_aserciones=0,
                )
            ],
        )

        res = {r.id: r for r in evaluar_diferencial(raiz)}
        assert res["test_a.py::test_vacia"].estado == "debilitado", res["test_a.py::test_vacia"]
        assert any("suelo" in m for m in res["test_a.py::test_vacia"].motivos)


class TestLineaBaseAusente:
    """I-6: la línea base debe existir y parsear estrictamente."""

    def test_base_truncada_roja(self, tmp_path: Path) -> None:
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert 1 == 1
            """,
            },
        )
        dir_datos = raiz / "tests" / "_regreso"
        dir_datos.mkdir(parents=True)
        # Línea truncada a mitad del JSON.
        (dir_datos / "linea_base.jsonl").write_text('{"id": "test_a.py::test_uno", "n_comp\n')
        (dir_datos / "retiradas.jsonl").touch()

        with pytest.raises(ContratoRoto, match="linea_base_ausente|ilegal"):
            verificar_contrato(raiz)

    def test_base_con_id_duplicado_roja(self, tmp_path: Path) -> None:
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert 1 == 1
            """,
            },
        )
        dir_datos = raiz / "tests" / "_regreso"
        dir_datos.mkdir(parents=True)
        linea = json.dumps(_base("test_a.py::test_uno"))
        (dir_datos / "linea_base.jsonl").write_text(linea + "\n" + linea + "\n")
        (dir_datos / "retiradas.jsonl").touch()

        with pytest.raises(ContratoRoto, match="duplicad|ilegal"):
            verificar_contrato(raiz)


class TestVerificarContrato:
    """La entrada del gate lanza ContratoRoto solo si hay estados rojos."""

    def test_verde_no_lanza(self, tmp_path: Path) -> None:
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert 2 == 1 + 1
                    assert 3 < 4
            """,
            },
        )
        _escribir_base(
            raiz,
            [
                _base(
                    "test_a.py::test_uno",
                    n_comprobaciones=2,
                    n_aserciones=2,
                    n_raises=0,
                    n_llamadas_helper=0,
                    n_parametros=0,
                )
            ],
        )
        assert verificar_contrato(raiz) is None  # no debe lanzar

    def test_rojo_lanza(self, tmp_path: Path) -> None:
        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    pass
            """,
            },
        )
        # Base dice 1 comprobación; el árbol tiene 0.
        _escribir_base(raiz, [_base("test_a.py::test_uno", n_comprobaciones=1)])
        with pytest.raises(ContratoRoto):
            verificar_contrato(raiz)


class TestRefutacionSobreArbolReal:
    """Refutaciones sobre COPIAS de ficheros reales del repo, en tmp_path.

    Nunca muta el árbol real: copia los ficheros implicados a un repo sintético
    y demuestra que la mutación correspondiente produce el estado rojo esperado.
    """

    def _copiar_repo_real(self, tmp_path: Path) -> Path:
        """Copia tests/ del repo real (incluido conftest.py) a tmp y materializa
        la línea base completa (tests + helpers + fixtures + hooks)."""
        from scripts._regreso.materializar_linea_base import materializar

        raiz = tmp_path / "repo"
        (raiz / "tests").mkdir(parents=True)
        # Copia solo los ficheros .py del repo real (no _regreso).
        raiz_real_tests = Path(__file__).resolve().parent
        for f in sorted(raiz_real_tests.glob("*.py")):
            if f.name.startswith("_"):
                continue
            shutil.copy2(f, raiz / "tests" / f.name)
        # pyproject mínimo para que el descubrimiento no se queje.
        (raiz / "pyproject.toml").write_text('[tool.pytest.ini_options]\ntestpaths = ["tests"]\n')
        # chequear_paridad=False: la copia sintética no trae scripts/ ni Makefile,
        # así que pytest --collect-only fallaría en el import de scripts._regreso.
        # La paridad se verifica sobre el árbol real (test_regresion_paridad.py).
        materializar(raiz, chequear_paridad=False)
        return raiz

    def test_refutacion_borrar_metodo_clase(self, tmp_path: Path) -> None:
        """Borrar un método de class Test* en la copia ⇒ ausente (rojo).

        Es el caso que v1 no veía (276 métodos de clase). Se usa un fichero real
        con una clase Test* y se elimina uno de sus métodos test_.
        """
        import re

        raiz = self._copiar_repo_real(tmp_path)
        # Elige el primer fichero real que contenga una clase Test* con método test_.
        objetivo: Path | None = None
        for f in sorted((raiz / "tests").glob("test_*.py")):
            if re.search(r"(?m)^class Test\w*", f.read_text(encoding="utf-8")):
                objetivo = f
                break
        assert objetivo is not None, "no hay ninguna clase Test* en esta rama"
        texto = objetivo.read_text(encoding="utf-8")

        # Encuentra un def test_ indentado (método de clase) y lo elimina.
        m = re.search(
            r"(?ms)^(    def test_\w+\(self.*?\n)(?:[ \t].*\n)*?(?=^    def |^class |\Z)", texto
        )
        assert m, "no se encontró un método de clase en la copia"
        nombre = re.search(r"def (test_\w+)\(", m.group(1)).group(1)

        objetivo.write_text(texto[: m.start()] + texto[m.end() :], encoding="utf-8")

        res = {r.id: r for r in evaluar_diferencial(raiz)}
        # El método borrado debe aparecer como ausente (su id incluye la clase).
        ausentes = [r for r in res.values() if r.estado == "ausente"]
        assert any(nombre in r.id for r in ausentes), f"no se detectó '{nombre}' como ausente"

    def test_refutacion_vaciar_helper(self, tmp_path: Path) -> None:
        """I-7b (K9): vaciar _verificar_sin_dano en la copia ⇒ rojo.

        Las aserciones viven DENTRO del helper, no en los tests llamadores: el
        que se debilita es el miembro helper (sus n_aserciones/n_comprobaciones
        caen a 0), detectado por :func:`evaluar_miembros`. Reemplaza al test
        anterior que asertaba ``llamadores == []`` (codificaba el hueco).
        """
        import re

        raiz = self._copiar_repo_real(tmp_path)
        objetivo = raiz / "tests" / "test_exploracion_tirada_f592b.py"
        assert objetivo.exists(), "el fichero real debe estar en la copia"
        texto = objetivo.read_text(encoding="utf-8")

        # Vacía el cuerpo del helper _verificar_sin_dano (deja un pass).
        m = re.search(
            r"(?ms)(    def _verificar_sin_dano\(self.*?\n)(?:[ \t].*\n)*?(?=^    def |^class |\Z)",
            texto,
        )
        assert m, "helper no encontrado en la copia"
        nueva = texto[: m.start()] + m.group(1) + "        pass\n" + texto[m.end() :]
        objetivo.write_text(nueva, encoding="utf-8")

        res = {r.id: r for r in evaluar_miembros(raiz)}
        helper_id = "test_exploracion_tirada_f592b.py::TestPlantillasSinDano::_verificar_sin_dano"
        assert res[helper_id].estado == "debilitado", (
            f"vaciar el helper no se detectó: "
            f"{[(r.id, r.estado) for r in res.values() if 'f592b' in r.id][:3]}"
        )

    def test_refutacion_borrar_helper(self, tmp_path: Path) -> None:
        """I-7a: borrar _verificar_sin_dano sin retirada ⇒ ausente (rojo)."""
        import re

        raiz = self._copiar_repo_real(tmp_path)
        objetivo = raiz / "tests" / "test_exploracion_tirada_f592b.py"
        texto = objetivo.read_text(encoding="utf-8")
        m = re.search(
            r"(?ms)(    def _verificar_sin_dano\(self.*?\n)(?:[ \t].*\n)*?(?=^    def |^class |\Z)",
            texto,
        )
        assert m, "helper no encontrado en la copia"
        objetivo.write_text(texto[: m.start()] + texto[m.end() :], encoding="utf-8")

        res = {r.id: r for r in evaluar_miembros(raiz)}
        helper_id = "test_exploracion_tirada_f592b.py::TestPlantillasSinDano::_verificar_sin_dano"
        assert res[helper_id].estado == "ausente", (
            f"borrar el helper no se detectó: {res.get(helper_id)}"
        )

    def test_refutacion_borrar_fixture_conftest(self, tmp_path: Path) -> None:
        """I-7a (negro de la spec): borrar una fixture de conftest.py ⇒ ausente."""
        raiz = self._copiar_repo_real(tmp_path)
        conftest = raiz / "tests" / "conftest.py"
        assert conftest.exists(), "el conftest real debe estar en la copia"
        # Borrar el primer fixture del conftest (decorador @pytest.fixture + su def).

        lineas = conftest.read_text(encoding="utf-8").splitlines(keepends=True)
        i_decor = next((i for i, ln in enumerate(lineas) if ln.startswith("@pytest.fixture")), None)
        assert i_decor is not None, "no se encontró un fixture en el conftest copiado"
        # Buscar la def del fixture (primer def no indentado tras el decorador)
        # y su cuerpo (líneas vacías o indentadas). Borrar ese rango de líneas.
        i_def = next(
            (i for i in range(i_decor + 1, len(lineas)) if lineas[i].startswith("def ")),
            None,
        )
        assert i_def is not None, "el fixture no tiene una def asociada"
        fin = i_def + 1
        while fin < len(lineas) and (lineas[fin].strip() == "" or lineas[fin][:1] in (" ", "\t")):
            fin += 1
        # Quitar también líneas en blanco inmediatamente anteriores al decorador.
        inicio = i_decor
        while inicio > 0 and lineas[inicio - 1].strip() == "":
            inicio -= 1
        del lineas[inicio:fin]
        conftest.write_text("".join(lineas), encoding="utf-8")

        res = {r.id: r for r in evaluar_miembros(raiz)}
        ausentes = [r for r in res.values() if r.estado == "ausente"]
        assert ausentes, (
            f"borrar la fixture no se detectó: {[(r.id, r.estado) for r in list(res.values())[:5]]}"
        )
        assert all(r.id.startswith("conftest.py::") for r in ausentes)

    def test_negro_helper_solo_desde_fixture(self, tmp_path: Path) -> None:
        """Hueco #4: un helper al que solo llama una fixture esta protegido.

        Sembrar la clausura de helpers tambien desde fixtures. Vaciar ese helper
        (solo alcanzable desde el cuerpo de una fixture) debe ser ``debilitado``,
        no ``sin_cambio``.
        """
        from scripts._regreso.materializar_linea_base import materializar

        raiz = self._copiar_repo_real(tmp_path)
        (raiz / "tests" / "conftest.py").write_text(
            "import pytest\n\n\ndef _helper_de_fixture(x):\n    assert x > 0\n"
            "    assert x != 100\n\n\n@pytest.fixture\ndef fixture_que_llama():\n"
            "    _helper_de_fixture(5)\n    return 5\n",
            encoding="utf-8",
        )
        materializar(raiz, chequear_paridad=False)
        # Vaciar el helper (deja de tener asserts)
        (raiz / "tests" / "conftest.py").write_text(
            "import pytest\n\n\ndef _helper_de_fixture(x):\n    return None\n\n\n"
            "@pytest.fixture\ndef fixture_que_llama():\n    _helper_de_fixture(5)\n"
            "    return 5\n",
            encoding="utf-8",
        )
        res = {r.id: r for r in evaluar_miembros(raiz)}
        hit = [r for r in res.values() if "_helper_de_fixture" in r.id]
        assert hit and hit[0].estado == "debilitado", hit

    def test_negro_fixture_pierde_llamada_a_helper(self, tmp_path: Path) -> None:
        """Hueco #3: quitar a una fixture la llamada a su helper (helper intacto).

        La fixture debe contar la llamada a helper como comprobacion propia (no
        set() en descubrir_fixtures), asi que perder la llamada la deja
        ``debilitada`` aunque el helper siga intacto.
        """
        from scripts._regreso.materializar_linea_base import materializar

        raiz = self._copiar_repo_real(tmp_path)
        (raiz / "tests" / "conftest.py").write_text(
            "import pytest\n\n\ndef _helper_de_fixture(x):\n    assert x > 0\n\n\n"
            "@pytest.fixture\ndef fixture_que_llama():\n    _helper_de_fixture(5)\n"
            "    return 5\n",
            encoding="utf-8",
        )
        materializar(raiz, chequear_paridad=False)
        # Quitar la llamada al helper del cuerpo de la fixture (helper intacto)
        (raiz / "tests" / "conftest.py").write_text(
            "import pytest\n\n\ndef _helper_de_fixture(x):\n    assert x > 0\n\n\n"
            "@pytest.fixture\ndef fixture_que_llama():\n    return 5\n",
            encoding="utf-8",
        )
        res = {r.id: r for r in evaluar_miembros(raiz)}
        hit = [r for r in res.values() if "fixture_que_llama" in r.id]
        assert hit and hit[0].estado == "debilitado", hit

    def test_blanco_cero_fixtures_con_comprobaciones(self, tmp_path: Path) -> None:
        """I-7b blanco declarado y obligatorio: hoy 0 fixtures tienen comprobaciones.

        Está prohibido publicar una refutación de 'vaciar fixture con aserción'
        sin ejemplar: ninguna de las fixtures del árbol real tiene un assert, un
        pytest.raises/fail ni una llamada a helper. Este test fija ese 0 sobre la
        copia determinista en tmp_path (no skippea).
        """
        raiz = self._copiar_repo_real(tmp_path)
        from scripts._regreso.descubrimiento import descubrir_fixtures

        fixtures = descubrir_fixtures(raiz)
        assert fixtures, "la copia debe contener las fixtures del árbol real"
        con_comprobaciones = [f for f in fixtures if f["n_comprobaciones"] > 0]
        assert con_comprobaciones == [], (
            f"fixtures con comprobación propia (no deben existir): {con_comprobaciones}"
        )

    def test_blanco_fixture_nueva_verde(self, tmp_path: Path) -> None:
        """I-7a blanco: añadir una fixture al árbol es verde (crecer es libre)."""
        raiz = self._copiar_repo_real(tmp_path)
        conftest = raiz / "tests" / "conftest.py"
        texto = conftest.read_text(encoding="utf-8")
        if "import pytest" not in texto:
            texto = "import pytest\n" + texto
        conftest.write_text(
            texto + "\n\n@pytest.fixture\ndef fixture_nueva():\n    return 1\n",
            encoding="utf-8",
        )

        res = evaluar_miembros(raiz)
        assert estados_rojos(res) == [], (
            f"añadir una fixture no debe ser rojo: {[(r.id, r.estado) for r in estados_rojos(res)]}"
        )

    def test_refutacion_reducir_parametrize(self, tmp_path: Path) -> None:
        """Reducir un parametrize de 4+ a 2 en la copia ⇒ debilitado (rojo).

        Determinista sobre la copia en tmp_path: si el árbol real no tuviera un
        parametrize amplio, se inyecta uno en una copia del test más simple y se
        demuestra igualmente que la reducción se detecta.
        """
        raiz = self._copiar_repo_real(tmp_path)
        # Busca un test con parametrize de >=4 elementos y recórtalo a 2.
        import re

        objetivo: Path | None = None
        for f in sorted((raiz / "tests").glob("test_*.py")):
            t = f.read_text(encoding="utf-8")
            if re.search(r"@pytest\.mark\.parametrize\(\s*[\w\"']+\s*,\s*\[([^\]]{20,})\]\s*\)", t):
                objetivo = f
                break
        if objetivo is None:
            # Inyecta un parametrize de 4 en una copia real y lo recorta a 2.
            objetivo = raiz / "tests" / "test_a.py"
            objetivo.write_text(
                textwrap.dedent(
                    """\
                    import pytest

                    @pytest.mark.parametrize("x", [1, 2, 3, 4])
                    def test_parametrizado(x):
                        assert x > 0
                    """
                ),
                encoding="utf-8",
            )
            # La línea base de la copia no conoce este id: se añade con 4 parámetros.
            dir_datos = raiz / "tests" / "_regreso"
            with open(dir_datos / "linea_base.jsonl", "a", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        {
                            "id": "test_a.py::test_parametrizado",
                            "n_comprobaciones": 1,
                            "n_aserciones": 1,
                            "n_raises": 0,
                            "n_llamadas_helper": 0,
                            "n_parametros": 4,
                        }
                    )
                    + "\n"
                )
            objetivo.write_text(
                textwrap.dedent(
                    """\
                    import pytest

                    @pytest.mark.parametrize("x", [1, 2])
                    def test_parametrizado(x):
                        assert x > 0
                    """
                ),
                encoding="utf-8",
            )
            res = evaluar_diferencial(raiz)
            rojos = estados_rojos(res)
            assert any("n_parametros" in " ".join(r.motivos) for r in rojos), (
                f"no se detectó la reducción: {[(r.id, r.motivos) for r in rojos][:3]}"
            )
            return

        texto = objetivo.read_text(encoding="utf-8")
        # Recorta la lista de parámetros a sus dos primeros elementos.
        nueva, n_subs = re.subn(
            r"(\@pytest\.mark\.parametrize\(\s*[\w\"']+\s*,\s*\[)([^\]]*)\]",
            lambda mm: _recortar_lista(mm),
            texto,
            count=1,
        )
        assert n_subs == 1
        objetivo.write_text(nueva, encoding="utf-8")

        res = evaluar_diferencial(raiz)
        rojos = estados_rojos(res)
        # Al menos un test del fichero debe haber bajado n_parametros.
        assert any("n_parametros" in " ".join(r.motivos) for r in rojos), (
            f"no se detectó la reducción de parámetros; "
            f"rojos={[(r.id, r.motivos) for r in rojos][:3]}"
        )


def _recortar_lista(mm: re.Match) -> str:
    """Recorta la lista del parametrize a sus dos primeros elementos."""
    cabecera = mm.group(1)
    cuerpo = mm.group(2)
    # Divide por comas de nivel 0 (suficiente para listas planas de literales/tuplas simples).
    partes: list[str] = []
    profundidad = 0
    actual = ""
    for ch in cuerpo:
        if ch in "([":
            profundidad += 1
        elif ch in ")]":
            profundidad -= 1
        if ch == "," and profundidad == 0:
            partes.append(actual)
            actual = ""
        else:
            actual += ch
    if actual.strip():
        partes.append(actual)
    conservadas = [p for p in partes if p.strip()][:2]
    return cabecera + ", ".join(conservadas) + "]"
