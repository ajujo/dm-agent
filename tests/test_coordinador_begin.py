"""BEGIN de la unidad: NK8.2, NK3 (cardinalidad 1 / no anidamiento) — W4.

Ejercita el arranque del coordinador: construcción de `U` `CLASE-A` con sus cinco
clases, roles de sesión, fase inicial, testigo de storage cuando toca, y las guardas
de cardinalidad/llamador. **Sin commit** (W5) y **sin punto de entrada productivo**.

Autoridad: kernel R1-05 NK8.2/NK3/NK3-ter/NK8.5/NK1.4; PLAN W4.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.esquemas.unidad import TurnoPendiente, serializar_turno_pendiente
from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    ErrorCardinalidadUnidad,
    ErrorProgramacionUnidad,
    Llamador,
)
from tests._r1_05_harness import storage as st

CAMPAÑA = "campana_w4"


def _campaña(tmp_path: Path) -> Path:
    """Crea la campaña mínima (sólo el directorio; sin artefactos)."""
    dir_campaña = tmp_path / "campañas" / CAMPAÑA
    dir_campaña.mkdir(parents=True, exist_ok=True)
    return tmp_path


def _leer_pending(tmp_path: Path) -> TurnoPendiente:
    """Lee y deserializa la `U` publicada del disco (round-trip real)."""
    ruta = tmp_path / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE
    return TurnoPendiente.model_validate_json(ruta.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# A. begin crea pending durable
# --------------------------------------------------------------------------- #


def test_begin_normal_crea_pending_durable(tmp_path: Path) -> None:
    """`begin_unidad(NORMAL)` publica `U` `CLASE-A` durable (NK8.2 paso 7)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    tx = co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    assert isinstance(tx, str) and tx
    u = _leer_pending(tmp_path)
    assert u.turno_tx_id == tx
    assert u.tipo_unidad == "NORMAL"
    assert u.campaña_id == CAMPAÑA
    assert u.fase_ejecucion == "PREPARANDO"
    assert u.effects_enrolled == 0


def test_begin_normal_no_escribe_claves_de_preparacion(tmp_path: Path) -> None:
    """`CLASE-A`: las TRES claves `commit_event*` **no existen** en el JSON (K1.3)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    ruta = tmp_path / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE
    crudo = ruta.read_text(encoding="utf-8")
    assert "commit_event" not in crudo
    assert "commit_target_sha256" not in crudo


def test_begin_normal_frontera_objetivo_presente(tmp_path: Path) -> None:
    """Sin rotación, la frontera objetivo nace PRESENTE (== predecesora sin efectos)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    u = _leer_pending(tmp_path)
    assert u.sesion_objetivo_frontier is not None
    assert u.sesion_objetivo_frontier.session_id == "sesion-1"


def test_begin_normal_tiene_contexto_tx(tmp_path: Path) -> None:
    """`ctx.tx` es un `ContextoUnidad` con la identidad vigente (NK4.6)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    tx = co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    ctx = co.contexto
    assert ctx is not None
    assert ctx.campaña_id == CAMPAÑA
    assert ctx.turno_tx_id == tx
    assert ctx.sesion_objetivo_id == "sesion-1"


# --------------------------------------------------------------------------- #
# B. segundo begin rechazado (cardinalidad 1)
# --------------------------------------------------------------------------- #


def test_segundo_begin_externo_rechazado(tmp_path: Path) -> None:
    """Un segundo llamador EXTERNO con `U` presente ⇒ `RECOVERY_REQUIRED` (NK3)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    with pytest.raises(ErrorCardinalidadUnidad):
        co.begin_unidad(
            "NORMAL",
            sesion_predecesora_id="sesion-1",
            sesion_objetivo_id="sesion-1",
            llamador=Llamador.EXTERNO,
        )
    # El pending previo sigue intacto (no se sobrescribe).
    u = _leer_pending(tmp_path)
    assert u.tipo_unidad == "NORMAL"


def test_segundo_begin_interno_es_join(tmp_path: Path) -> None:
    """Un llamador INTERNO con `U` presente y tx esperada correcta ⇒ JOIN, sin escribir."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    tx1 = co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    antes = st.leer_bytes(tmp_path / "campañas" / CAMPAÑA, FICHERO_TURNO_PENDIENTE)
    tx2 = co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.INTERNO,
        turno_tx_id_esperado=tx1,
    )
    despues = st.leer_bytes(tmp_path / "campañas" / CAMPAÑA, FICHERO_TURNO_PENDIENTE)
    assert tx2 == tx1
    assert antes == despues  # JOIN no escribe


def test_begin_interno_sin_unidad_es_error_de_programacion(tmp_path: Path) -> None:
    """`U` ausente + llamador INTERNO ⇒ ERROR DE PROGRAMACIÓN (NK3)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    with pytest.raises(ErrorProgramacionUnidad):
        co.begin_unidad(
            "NORMAL",
            sesion_predecesora_id="sesion-1",
            sesion_objetivo_id="sesion-1",
            llamador=Llamador.INTERNO,
        )


# --------------------------------------------------------------------------- #
# C. roundtrip de pending
# --------------------------------------------------------------------------- #


def test_pending_roundtrip_es_lossless(tmp_path: Path) -> None:
    """Serializar → leer → igualdad normativa (formas A/B preservadas)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    u = _leer_pending(tmp_path)
    assert serializar_turno_pendiente(u) == serializar_turno_pendiente(
        TurnoPendiente.model_validate(serializar_turno_pendiente(u))
    )
    # Las tres claves se mantienen AUSENTES tras el roundtrip (CLASE-A, forma A).
    assert "commit_event" not in serializar_turno_pendiente(u)


# --------------------------------------------------------------------------- #
# D. cinco clases: fase inicial, roles de sesión y testigo
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("tipo", "fase_inicial"),
    [
        ("NORMAL", "PREPARANDO"),
        ("TOOL", "PREPARANDO"),
        ("CONTROL_NUEVA", "CREANDO_OBJETIVO"),
        ("CONTROL_CIERRE", "PRODUCIENDO_CIERRE"),
        ("CONTROL_BOOTSTRAP", "CREANDO_OBJETIVO"),
    ],
)
def test_begin_fase_inicial_por_clase(tmp_path: Path, tipo: str, fase_inicial: str) -> None:
    """La fase inicial del BEGIN es la de NK3-ter, nunca `COMPLETA`."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    if tipo == "CONTROL_BOOTSTRAP":
        co.begin_unidad(
            tipo,
            sesion_predecesora_id=None,
            sesion_objetivo_id="sesion-2",
            llamador=Llamador.EXTERNO,
        )
    elif tipo == "CONTROL_NUEVA":
        co.begin_unidad(
            tipo,
            sesion_predecesora_id="sesion-1",
            sesion_objetivo_id="sesion-2",
            llamador=Llamador.EXTERNO,
        )
    else:
        co.begin_unidad(
            tipo,
            sesion_predecesora_id="sesion-1",
            sesion_objetivo_id="sesion-1",
            llamador=Llamador.EXTERNO,
        )
    u = _leer_pending(tmp_path)
    assert u.fase_ejecucion == fase_inicial
    assert u.fase_ejecucion != "COMPLETA"


def test_begin_tool_lleva_testigo(tmp_path: Path) -> None:
    """`TOOL` captura `TestigoStorage` en el BEGIN (NK1.4/NK8.5)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    co.begin_unidad(
        "TOOL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    u = _leer_pending(tmp_path)
    assert u.clasificacion_storage is not None
    assert u.clasificacion_storage.tipo_unidad == "TOOL"
    assert u.clasificacion_storage.campaña_id == CAMPAÑA


def test_begin_control_cierre_lleva_testigo(tmp_path: Path) -> None:
    """`CONTROL_CIERRE` captura `TestigoStorage` (elegible para aborto limpio)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    co.begin_unidad(
        "CONTROL_CIERRE",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    u = _leer_pending(tmp_path)
    assert u.clasificacion_storage is not None


def test_begin_normal_sin_testigo(tmp_path: Path) -> None:
    """`NORMAL` NO captura testigo (no elegible, NK1.4)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    u = _leer_pending(tmp_path)
    assert u.clasificacion_storage is None


def test_begin_control_bootstrap_sin_predecesor(tmp_path: Path) -> None:
    """`CONTROL_BOOTSTRAP`: `M` ausente y predecesor `null` (NK1.4)."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    co.begin_unidad(
        "CONTROL_BOOTSTRAP",
        sesion_predecesora_id=None,
        sesion_objetivo_id="sesion-2",
        llamador=Llamador.EXTERNO,
    )
    u = _leer_pending(tmp_path)
    assert u.prueba_manifest.existia is False
    assert u.sesion_predecesora_id is None
    assert u.sesion_predecesora_frontier is None
    assert u.clasificacion_storage is not None


# --------------------------------------------------------------------------- #
# E. no nested unit / campaña
# --------------------------------------------------------------------------- #


def test_pending_de_otra_campana_no_se_acepta(tmp_path: Path) -> None:
    """La `U` pertenece a la campaña de su directorio; otra campaña no la ve."""
    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    otra = CoordinadorUnidad(storage, "campana_otra")
    # No hay pending en `campana_otra` ⇒ el begin externo procede (no hay mismatch).
    tx = otra.begin_unidad(
        "NORMAL",
        sesion_predecesora_id="sesion-1",
        sesion_objetivo_id="sesion-1",
        llamador=Llamador.EXTERNO,
    )
    assert tx
    # La `U` de la primera campaña sigue intacta.
    assert _leer_pending(tmp_path).campaña_id == CAMPAÑA


# --------------------------------------------------------------------------- #
# D. exclusive begin: sin TOCTOU en la publicación (NK8.2 paso 7 / NK3)
# --------------------------------------------------------------------------- #


def test_begin_no_sobrescribe_pending_concurrente(tmp_path: Path, monkeypatch) -> None:
    """Si una `U` aparece ENTRE la guarda de cardinalidad y la publicación, NO se sobrescribe.

    NK8.2 paso 7 exige `crear_pending_durable_exclusivo`: la publicación del BEGIN es
    create-exclusive, nunca `if exists(): write()`. Un `U` concurrente que gane la
    carrera hace fallar el BEGIN con el error normativo de cardinalidad, y sus bytes
    permanecen **idénticos**.
    """
    import dm_agent.estado.coordinador as mod
    from dm_agent.estado.io import crear_pending_durable_exclusivo

    storage = _campaña(tmp_path)
    co = CoordinadorUnidad(storage, CAMPAÑA)
    ruta_pending = tmp_path / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE
    contenido_concurrente = b'{"version_schema": 1, "turno_tx_id": "CONCURRENTE"}'

    original = mod.CoordinadorUnidad._crear_unidad_exclusiva
    estado = {"inyectado": False}

    def crear_con_raza(self, u):
        if not estado["inyectado"] and not ruta_pending.exists():
            # Un creador concurrente gana justo antes de la publicación del BEGIN.
            crear_pending_durable_exclusivo(ruta_pending, contenido_concurrente.decode("utf-8"))
            estado["inyectado"] = True
        return original(self, u)

    monkeypatch.setattr(mod.CoordinadorUnidad, "_crear_unidad_exclusiva", crear_con_raza)

    with pytest.raises(ErrorCardinalidadUnidad):
        co.begin_unidad(
            "NORMAL",
            sesion_predecesora_id="sesion-1",
            sesion_objetivo_id="sesion-1",
            llamador=Llamador.EXTERNO,
        )

    # El `U` concurrente sobrevive byte a byte (el BEGIN no lo clobberó).
    assert ruta_pending.read_bytes() == contenido_concurrente
