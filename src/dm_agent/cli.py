"""CLI de dm-agent (F2.2): REPL mínima jugable + entry point administrativo R1-06 W2.

`dm-agent` arranca un chat por turnos contra un endpoint LLM OpenAI-compatible,
con la tool `dados_tirar` disponible. `dm-agent migrar-storage` es el entry point
**administrativo** de R1-06 W2: registra campañas legacy por identidad explícita sin
pasar por el resolver de arranque (no exige `meta.json`/selector/`campaña_activa`).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dm_agent import __version__
from dm_agent.estado.adopcion_legacy import ErrorAdopcion
from dm_agent.estado.backup import ErrorBackup
from dm_agent.estado.migracion import (
    ErrorMigracion,
    ResultadoMigracion,
    enumerar_legacy,
    migrar_campaña_legacy,
)
from dm_agent.estado.migracion_deteccion import ErrorDeteccion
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
    grupo_stream = parser.add_mutually_exclusive_group()
    grupo_stream.add_argument(
        "--stream",
        dest="stream",
        action="store_true",
        help="Activa el streaming progresivo en consola (por defecto).",
    )
    grupo_stream.add_argument(
        "--no-stream",
        dest="stream",
        action="store_false",
        help="Desactiva el streaming y espera la respuesta completa antes de imprimir.",
    )
    parser.set_defaults(stream=True)
    return parser


def _crear_parser_migrar_storage() -> argparse.ArgumentParser:
    """Parser del entry point administrativo `migrar-storage` (R1-06 W2.b)."""
    parser = argparse.ArgumentParser(
        prog="dm-agent migrar-storage",
        description=(
            "Registro administrativo de campañas legacy (R1-06 W2). Migra por identidad "
            "explícita, sin depender de meta.json, selector, Sesion.ultima ni mtime."
        ),
    )
    parser.add_argument(
        "--storage",
        default="storage",
        help="Raíz de storage (por defecto ./storage).",
    )
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument(
        "--campaña",
        dest="campaña",
        metavar="ID",
        default=None,
        help="Campaña legacy a migrar (identidad explícita).",
    )
    grupo.add_argument(
        "--todas",
        action="store_true",
        help="Migra todas las campañas legacy adoptables bajo campañas/.",
    )
    parser.add_argument(
        "--seleccionar",
        action="store_true",
        help="Publica/actualiza el selector current con la campaña migrada (explícito).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Sólo clasifica; no crea backup ni muta.",
    )
    return parser


def _imprimir_resultado(resultado: ResultadoMigracion) -> None:
    if resultado.dry_run:
        print(f"dry-run {resultado.campana_id}: clase={resultado.clase} (sin mutación)")
        return
    accion = "ya registrada (no-op)" if resultado.ya_registrada else "registrada"
    selector = " selector=publicado" if resultado.selector_publicado else ""
    print(
        f"migrar-storage {resultado.campana_id}: {accion}; backup={resultado.backup_dir};"
        f"{selector}".rstrip(";")
    )


def _main_migrar_storage(argv: list[str]) -> int:
    parser = _crear_parser_migrar_storage()
    args = parser.parse_args(argv)
    raiz = Path(args.storage)
    try:
        if args.campaña is None and not args.todas:
            legacy = enumerar_legacy(raiz)
            if not legacy:
                print(f"migrar-storage: no hay campañas legacy adoptables en {raiz}")
                return 0
            for diagnostico in legacy:
                print(f"  legacy adoptable: {diagnostico.campana_id} (clase={diagnostico.clase})")
            print("Indica --campaña <ID> o --todas para aplicar (--dry-run para sólo clasificar).")
            return 0

        multi = args.todas
        objetivos = [d.campana_id for d in enumerar_legacy(raiz)] if multi else [args.campaña]
        if not objetivos:
            print(f"migrar-storage: no hay campañas legacy adoptables en {raiz}")
            return 0
        for campaign_id in objetivos:
            resultado = migrar_campaña_legacy(
                raiz,
                campaign_id,
                seleccionar=args.seleccionar,
                dry_run=args.dry_run,
                permitir_selector_s0=not multi,
            )
            _imprimir_resultado(resultado)
        return 0
    except (ErrorMigracion, ErrorDeteccion, ErrorAdopcion, ErrorBackup) as e:
        print(f"migrar-storage: {e}")
        return 2


def main(argv: list[str] | None = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)
    # R1-06 W2.b: entry point administrativo **antes** del resolver de arranque. No pasa por
    # `SesionInteractiva` (que exigiría `meta.json`/selector/`campaña_activa`).
    if args_list and args_list[0] == "migrar-storage":
        return _main_migrar_storage(args_list[1:])

    parser = _crear_parser()
    args = parser.parse_args(args_list)

    # La ventana del `try` cubre construir la sesión **y** despachar `--nueva`/`--continuar`
    # (§5.6.1, F3 de la ronda 8): un `ErrorResolucionCampaña`/`ErrorSeleccionInvalida` que salga
    # del despacho tiene que salir como mensaje + `return 2`, no como traza (C-15). Se amplía esta
    # ventana en vez de abrir un segundo `try` para no duplicar el manejo de error. `SesionInteractiva`
    # **no** imprime y `cli.py` **no** resuelve (I-6).
    try:
        ctx = SesionInteractiva(
            perfil=args.perfil,
            debug=args.debug,
            campaña=args.campaña,
            stream=args.stream,
        )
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
