"""CLI de dm-agent (F2.2): REPL mínima jugable.

`dm-agent` arranca un chat por turnos contra un endpoint LLM OpenAI-compatible,
con la tool `dados_tirar` disponible. Todavía NO hay ficha, combate, inventario,
RAG ni memoria avanzada (ver docs/PLAN_FASES.md).
"""

from __future__ import annotations

import argparse

from dm_agent import __version__
from dm_agent.estado.seleccion import ErrorResolucionCampaña, ErrorSeleccionInvalida
from dm_agent.llm.cliente import ErrorLLM
from dm_agent.nucleo.bucle import SesionInteractiva, repl


def _crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dm-agent",
        description="Director de Juego local-first (REPL mínima, F2.2).",
    )
    parser.add_argument("--version", action="version", version=f"dm-agent {__version__}")
    parser.add_argument(
        "--perfil",
        default=None,
        help="Perfil de modelo (rapido | grande | pequeno | …). Por defecto el de proyecto.json.",
    )
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument(
        "--nueva", action="store_true", help="Empieza una sesión nueva (por defecto)."
    )
    grupo.add_argument(
        "--continuar", action="store_true", help="Continúa la última sesión guardada."
    )
    # R1-04 §5.4.4: un solo flag y **fuera** del grupo mutuamente excluyente (es ortogonal a
    # `--nueva`/`--continuar`, §1.3). Exige argumento siempre; sin alias ASCII `--campana` (A-3).
    parser.add_argument(
        "--campaña",
        dest="campaña",
        metavar="ID",
        default=None,
        help="Campaña a usar (id registrado). Queda seleccionada para los siguientes arranques.",
    )
    parser.add_argument("--debug", action="store_true", help="Activa la traza de depuración.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _crear_parser()
    args = parser.parse_args(argv)

    # La ventana del `try` cubre construir la sesión **y** despachar `--nueva`/`--continuar`
    # (§5.6.1, F3 de la ronda 8): un `ErrorResolucionCampaña`/`ErrorSeleccionInvalida` que salga
    # del despacho tiene que salir como mensaje + `return 2`, no como traza (C-15). Se amplía esta
    # ventana en vez de abrir un segundo `try` para no duplicar el manejo de error. `SesionInteractiva`
    # **no** imprime y `cli.py` **no** resuelve (I-6).
    try:
        ctx = SesionInteractiva(perfil=args.perfil, debug=args.debug, campaña=args.campaña)
        if args.continuar:
            print(ctx.continuar_ultima())
        else:
            print(ctx.nueva_sesion())
    except (ErrorResolucionCampaña, ErrorSeleccionInvalida, ErrorLLM) as e:
        # Se nombran las clases concretas y **no** `Exception`: una excepción inesperada sigue
        # siendo un fallo real con traza, que es justo lo que un `except` laxo escondería.
        print(f"No se pudo iniciar dm-agent: {e}")
        if isinstance(e, ErrorLLM):
            print("Revisa config/ (perfiles.json, modelos.json, proyecto.json).")
        return 2

    return repl(ctx)
