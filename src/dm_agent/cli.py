"""CLI de dm-agent (F2.2): REPL mínima jugable + entry point administrativo R1-06 W2.

`dm-agent` arranca un chat por turnos contra un endpoint LLM OpenAI-compatible,
con la tool `dados_tirar` disponible. `dm-agent migrar-storage` es el entry point
**administrativo** de R1-06 W2: registra campañas legacy por identidad explícita sin
pasar por el resolver de arranque (no exige `meta.json`/selector/`campaña_activa`).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from dm_agent import __version__
from dm_agent.esquemas import Campaña
from dm_agent.esquemas.aventura import AventuraEstado
from dm_agent.esquemas.guion import GuionAventura
from dm_agent.esquemas.guion_validacion import ErrorGuion, validar_guion
from dm_agent.estado.adopcion_legacy import ErrorAdopcion
from dm_agent.estado.backup import ErrorBackup
from dm_agent.estado.clasificacion_storage import (
    FICHERO_ESTADO,
    FICHERO_TURNO_PENDIENTE,
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
    campaña_de_apertura,
    clase_sesion,
)
from dm_agent.estado.gestor import ErrorEstado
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

_RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
_DIR_AVENTURAS_DEFECTO = _RAIZ_PROYECTO / "compendio" / "aventuras"
_CONFIG_DEFECTO = _RAIZ_PROYECTO / "config"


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
    parser.add_argument(
        "--aventura",
        dest="aventura",
        metavar="SLUG_O_RUTA",
        default=None,
        help="Aventura del compendio (ej. la_cripta_del_vigia) o ruta a guion JSON para arrancar/reanudar.",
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


def _raiz_storage_desde_config(config_dir: Path) -> Path:
    proyecto_path = config_dir / "proyecto.json"
    if not proyecto_path.is_file():
        return (config_dir.resolve().parent / "storage").resolve()
    try:
        proyecto = json.loads(proyecto_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ErrorResolucionCampaña(f"no se pudo leer {proyecto_path}: {exc}") from exc
    storage = proyecto.get("rutas", {}).get("storage", "./storage")
    return (config_dir.resolve().parent / storage).resolve()


def resolver_guion_aventura(
    spec: str,
    *,
    dir_aventuras: Path | None = None,
) -> GuionAventura:
    """Resuelve y valida un guion de aventura por ruta o slug de ``compendio/aventuras``."""
    candidato = Path(spec)
    if not candidato.is_file():
        base = dir_aventuras or _DIR_AVENTURAS_DEFECTO
        nombre = spec if spec.endswith(".json") else f"{spec}.json"
        candidato = base / nombre
    if not candidato.is_file():
        raise ErrorResolucionCampaña(f"aventura no encontrada: {spec!r} (buscada en {candidato})")
    try:
        guion = GuionAventura.model_validate_json(candidato.read_text(encoding="utf-8"))
        errores = validar_guion(guion)
    except (OSError, ValueError, ErrorGuion) as exc:
        raise ErrorResolucionCampaña(f"guion de aventura inválido ({candidato}): {exc}") from exc
    if errores:
        raise ErrorResolucionCampaña(
            f"guion de aventura inválido ({candidato}): {'; '.join(str(e) for e in errores)}"
        )
    return guion


def _sesiones_bloqueantes_clase_a(raiz_storage: Path, campaña_id: str) -> list[tuple[str, str]]:
    """Lista ficheros en `sesiones/` que impiden el bootstrap clase A bajo R1-05 P6'."""
    dir_sesiones = raiz_storage / SUBDIR_SESIONES
    if not dir_sesiones.is_dir():
        return []
    bloqueantes: list[tuple[str, str]] = []
    for ruta in sorted(p for p in dir_sesiones.iterdir() if p.is_file()):
        sid = ruta.name[: -len(".jsonl")] if ruta.name.endswith(".jsonl") else ruta.name
        clase = clase_sesion(raiz_storage, sid)
        if clase == "INDETERMINADA":
            bloqueantes.append((ruta.name, "indeterminada"))
        elif clase == "HISTORIA":
            apertura = campaña_de_apertura(raiz_storage, sid)
            if apertura is None:
                bloqueantes.append((ruta.name, "sin_cabecera_campana"))
            elif apertura == campaña_id:
                bloqueantes.append((ruta.name, "misma_campana"))
    return bloqueantes


def asegurar_campana_registrada(
    raiz_storage: Path,
    campaña_id: str,
    nombre: str,
) -> bool:
    """Registra una campaña nueva vacía (`meta.json`) si aún no existe en disco.

    Devuelve ``True`` si se creó un ``meta.json`` nuevo, ``False`` si la campaña ya
    estaba registrada o su directorio ya existía en disco. Lanza
    ``ErrorResolucionCampaña`` antes de crear nada si ``sesiones/`` contiene
    ficheros bloqueantes bajo ``R1-05 P6'``.
    """
    dir_campaña = raiz_storage / SUBDIR_CAMPAÑAS / campaña_id
    ruta_meta = dir_campaña / "meta.json"
    if ruta_meta.is_file():
        return False
    if dir_campaña.exists() or dir_campaña.is_symlink():
        return False
    bloqueantes = _sesiones_bloqueantes_clase_a(raiz_storage, campaña_id)
    if bloqueantes:
        resumen = ", ".join(f"{archivo} ({motivo})" for archivo, motivo in bloqueantes[:3])
        if len(bloqueantes) > 3:
            resumen += f", ... (+{len(bloqueantes) - 3} más)"
        dir_sesiones = raiz_storage / SUBDIR_SESIONES
        dir_backups = raiz_storage / "_backups"
        raise ErrorResolucionCampaña(
            f"no se puede inicializar la campaña nueva {campaña_id!r} porque "
            f"{dir_sesiones} contiene {len(bloqueantes)} sesión(es) bloqueante(s) bajo "
            f"R1-05 P6' ({resumen}); archiva o mueve las sesiones legacy a "
            f"{dir_backups} antes de arrancar una campaña nueva"
        )
    dir_campaña.mkdir(parents=True, exist_ok=True)
    campaña = Campaña(id=campaña_id, nombre=nombre)
    ruta_meta.write_text(campaña.model_dump_json(indent=2), encoding="utf-8")
    return True


def _revertir_registro_nuevo(raiz_storage: Path, campaña_id: str) -> None:
    """Limpia un `meta.json` recién creado si el arranque abortó antes de bootstrapear."""
    dir_campaña = raiz_storage / SUBDIR_CAMPAÑAS / campaña_id
    if not dir_campaña.is_dir() or dir_campaña.is_symlink():
        return
    if (dir_campaña / FICHERO_ESTADO).exists() or (dir_campaña / FICHERO_TURNO_PENDIENTE).exists():
        return
    try:
        entradas = [p.name for p in dir_campaña.iterdir()]
        if entradas == ["meta.json"]:
            (dir_campaña / "meta.json").unlink()
            dir_campaña.rmdir()
    except OSError:
        pass


def _exigir_tool_ok(res: dict[str, Any], nombre_api: str) -> None:
    if res.get("error"):
        raise ErrorResolucionCampaña(f"falló {nombre_api}: {res['error']}")
    errores = res.get("errores")
    if isinstance(errores, list) and errores:
        raise ErrorResolucionCampaña(f"falló {nombre_api}: {'; '.join(str(e) for e in errores)}")


def preparar_aventura_en_sesion(ctx: SesionInteractiva, guion: GuionAventura) -> str:
    """Deja lista la aventura, guion y héroe inicial vía tools durables (idempotente)."""
    guion_campana = guion.model_copy(update={"campaña_id": ctx.campaña_id})
    aventura_meta = ctx.gestor.cargar_aventura(ctx.campaña_id, guion_campana.aventura_id)
    if aventura_meta is None:
        res_crear = ctx.ejecutar_tool_runtime(
            "aventura_crear",
            {
                "campaña_id": ctx.campaña_id,
                "aventura_id": guion_campana.aventura_id,
                "nombre": guion_campana.titulo,
            },
        )
        _exigir_tool_ok(res_crear, "aventura_crear")
        aventura_meta = ctx.gestor.cargar_aventura(ctx.campaña_id, guion_campana.aventura_id)

    ruta_guion = ctx.gestor.ruta_guion_estructurado(ctx.campaña_id, guion_campana.aventura_id)
    if not ruta_guion.is_file():
        ruta_guion.parent.mkdir(parents=True, exist_ok=True)
        ruta_guion.write_text(guion_campana.model_dump_json(indent=2), encoding="utf-8")

    if aventura_meta is not None and aventura_meta.estado is AventuraEstado.BORRADOR:
        res_gen = ctx.marcar_aventura_generada(guion_campana.aventura_id)
        _exigir_tool_ok(res_gen, "aventura_marcar_generada")
        aventura_meta = ctx.gestor.cargar_aventura(ctx.campaña_id, guion_campana.aventura_id)

    if aventura_meta is not None and aventura_meta.estado in (
        AventuraEstado.GENERADA,
        AventuraEstado.PAUSADA,
    ):
        activas = [
            a
            for a in ctx.gestor.listar_aventuras(ctx.campaña_id)
            if a.estado is AventuraEstado.ACTIVA and a.id != guion_campana.aventura_id
        ]
        if activas:
            raise ErrorResolucionCampaña(
                f"no se puede activar {guion_campana.aventura_id!r}: ya está activa "
                f"{activas[0].id!r}"
            )
        res_sel = ctx.ejecutar_tool_runtime(
            "aventura_seleccionar",
            {
                "campaña_id": ctx.campaña_id,
                "aventura_id": guion_campana.aventura_id,
            },
        )
        _exigir_tool_ok(res_sel, "aventura_seleccionar")

    fichas = ctx.gestor.listar_fichas(ctx.campaña_id)
    if not fichas:
        res_pj = ctx.ejecutar_tool_runtime(
            "personaje_crear",
            {
                "campaña_id": ctx.campaña_id,
                "elecciones": {
                    "campaña_id": ctx.campaña_id,
                    "personaje_id": "pj_heroe",
                    "nombre": "Héroe",
                    "clase_id": "fighter",
                    "especie_id": "human",
                    "trasfondo_id": "soldier",
                    "nivel": 1,
                    "atributos": {
                        "fuerza": 15,
                        "destreza": 14,
                        "constitucion": 14,
                        "inteligencia": 8,
                        "sabiduria": 10,
                        "carisma": 12,
                    },
                },
            },
        )
        _exigir_tool_ok(res_pj, "personaje_crear")
        _exigir_tool_ok(
            ctx.ejecutar_tool_runtime(
                "personaje_seleccionar",
                {"campaña_id": ctx.campaña_id, "personaje_id": "pj_heroe"},
            ),
            "personaje_seleccionar",
        )
        _exigir_tool_ok(
            ctx.ejecutar_tool_runtime(
                "inventario_equipar",
                {
                    "campaña_id": ctx.campaña_id,
                    "personaje_id": "pj_heroe",
                    "objeto_id": "espadon",
                    "motivo": "equipo inicial de aventura",
                },
            ),
            "inventario_equipar",
        )
    else:
        try:
            estado_m = ctx.gestor.cargar_estado_partida(ctx.campaña_id)
            if not estado_m.personaje_activo_id:
                pid = (
                    "pj_heroe"
                    if "pj_heroe" in fichas
                    else (fichas[0] if len(fichas) == 1 else None)
                )
                if pid is not None:
                    _exigir_tool_ok(
                        ctx.ejecutar_tool_runtime(
                            "personaje_seleccionar",
                            {"campaña_id": ctx.campaña_id, "personaje_id": pid},
                        ),
                        "personaje_seleccionar",
                    )
        except ErrorEstado:
            pass

    lineas = [f"Aventura activa: {guion_campana.titulo}"]
    try:
        estado_m = ctx.gestor.cargar_estado_partida(ctx.campaña_id)
        if estado_m.escena_actual:
            lineas.append(
                f"Checkpoint reanudado: escena '{estado_m.escena_actual}' (turno {estado_m.turno})."
            )
    except ErrorEstado:
        pass
    bloque_escena = ctx.runtime_escena.proyectar_escena_jugador()
    if bloque_escena:
        lineas.append("")
        lineas.append(bloque_escena.rstrip())
    return "\n".join(lineas)


def _arrancar_aventura(
    aventura: str,
    *,
    perfil: str | None = None,
    campaña: str | None = None,
    nueva: bool = False,
    debug: bool = False,
    stream: bool = True,
    config_dir: Path | None = None,
    storage_dir: Path | None = None,
    http_client: Any | None = None,
    dir_aventuras: Path | None = None,
    inyectar_dirs: bool = True,
) -> tuple[SesionInteractiva, str, str]:
    """Arranca o reanuda una aventura verificando bootstrap clase A y rollback limpio."""
    guion = resolver_guion_aventura(aventura, dir_aventuras=dir_aventuras)
    campaña_id = campaña or guion.campaña_id
    cfg_dir = (config_dir or _CONFIG_DEFECTO).resolve()
    raiz = storage_dir.resolve() if storage_dir is not None else _raiz_storage_desde_config(cfg_dir)
    creada_nueva = asegurar_campana_registrada(raiz, campaña_id, guion.titulo)
    kwargs_ctx: dict[str, Any] = {
        "perfil": perfil,
        "debug": debug,
        "campaña": campaña_id,
        "stream": stream,
    }
    if inyectar_dirs:
        kwargs_ctx["config_dir"] = cfg_dir
        kwargs_ctx["storage_dir"] = raiz
        kwargs_ctx["http_client"] = http_client
    try:
        ctx = SesionInteractiva(**kwargs_ctx)
        if nueva and not creada_nueva:
            ctx.continuar_ultima()
            mensaje_sesion = ctx.nueva_sesion()
        else:
            mensaje_sesion = ctx.continuar_ultima()
        banner = preparar_aventura_en_sesion(ctx, guion)
    except Exception:
        if creada_nueva:
            _revertir_registro_nuevo(raiz, campaña_id)
        raise
    return ctx, banner, mensaje_sesion


def iniciar_sesion_aventura(
    aventura: str,
    *,
    perfil: str | None = None,
    campaña: str | None = None,
    nueva: bool = False,
    debug: bool = False,
    stream: bool = True,
    config_dir: Path | None = None,
    storage_dir: Path | None = None,
    http_client: Any | None = None,
    dir_aventuras: Path | None = None,
) -> tuple[SesionInteractiva, str]:
    """Arranca o reanuda una sesión lista para jugar una aventura en lenguaje natural."""
    ctx, banner, _mensaje = _arrancar_aventura(
        aventura,
        perfil=perfil,
        campaña=campaña,
        nueva=nueva,
        debug=debug,
        stream=stream,
        config_dir=config_dir,
        storage_dir=storage_dir,
        http_client=http_client,
        dir_aventuras=dir_aventuras,
        inyectar_dirs=True,
    )
    return ctx, banner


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
        if args.aventura is not None:
            ctx, banner, mensaje_sesion = _arrancar_aventura(
                args.aventura,
                perfil=args.perfil,
                campaña=args.campaña,
                nueva=args.nueva,
                debug=args.debug,
                stream=args.stream,
                inyectar_dirs=False,
            )
            print(mensaje_sesion)
            if banner:
                print(banner)
        else:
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
