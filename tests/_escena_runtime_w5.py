"""Soporte de tests R2 W5: guion estructurado + gestor resoluble.

La autoridad de runtime es el `GuionAventura` de la aventura activa única. Estos helpers
montan la fixture A e inyectan en un `MagicMock`-gestor las operaciones que la tool
consulta (`listar_aventuras`, `cargar_guion`, `cargar_estado_partida`). Test-only: no es
fuente de producción.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

from dm_agent.esquemas.aventura import Aventura, AventuraEstado
from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.guion import Capitulo, Escena, GuionAventura
from dm_agent.estado.gestor import GestorEstado, texto_aventura_persistido

FIXTURES = Path(__file__).resolve().parent / "fixtures"
ORACLE = json.loads((FIXTURES / "guion_8_escenas_oracle.json").read_text(encoding="utf-8"))
AVENTURA_ID = "av-fixture-a"


def guion_fixture_a() -> GuionAventura:
    return GuionAventura.model_validate_json(
        (FIXTURES / "guion_8_escenas.json").read_text(encoding="utf-8")
    )


def configurar_gestor_estructurado(
    mock: MagicMock, guion: GuionAventura | None = None, escena_actual: str = ""
) -> MagicMock:
    """Configura un gestor mock para que la tool resuelva el guion estructurado."""
    guion = guion if guion is not None else guion_fixture_a()
    mock.listar_aventuras.return_value = [
        Aventura(
            id=AVENTURA_ID,
            campaña_id="campana_demo",
            nombre="Fixture A",
            estado=AventuraEstado.ACTIVA,
        )
    ]
    mock.cargar_guion.return_value = guion
    mock.cargar_estado_partida.return_value = EstadoPartida(
        id="m1", campaña_id="campana_demo", escena_actual=escena_actual
    )
    return mock


def escenas_oracle() -> dict[str, Any]:
    return dict(ORACLE["escenas"])


def montar_guion_estructurado(
    raiz: Path, campaña_id: str, escena_ids: list[str], aventura_id: str = "av-test"
) -> None:
    """Registra una aventura activa y escribe un guion con las escenas dadas (test-only)."""
    gestor = GestorEstado(raiz)
    aventura = Aventura(
        id=aventura_id, campaña_id=campaña_id, nombre="Test", estado=AventuraEstado.ACTIVA
    )
    gestor.escribir_meta_aventura_por_texto(
        campaña_id, aventura_id, texto_aventura_persistido(aventura)
    )
    guion = GuionAventura(
        aventura_id=aventura_id,
        campaña_id=campaña_id,
        titulo="Guion de test",
        capitulo_inicial_id="cap:test",
        capitulos=[
            Capitulo(
                id="cap:test",
                titulo="Test",
                orden=0,
                resumen="Capítulo de test.",
                escenas=[
                    Escena(
                        id=escena_id,
                        titulo=escena_id.replace("_", " ").title(),
                        orden=indice,
                        descripcion=f"Descripción de {escena_id}.",
                        opciones_sugeridas=["Avanzar.", "Retroceder."],
                        riesgos=[f"Riesgo de {escena_id}."],
                    )
                    for indice, escena_id in enumerate(escena_ids)
                ],
            )
        ],
    )
    gestor.escribir_guion_por_texto(campaña_id, aventura_id, guion.model_dump_json(indent=2))
