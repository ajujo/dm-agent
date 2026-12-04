"""Telemetría mecánica visible (DM-18c): una línea compacta por tool mecánica real.

El jugador distingue así lo que ejecutó el motor de lo que es narración pura. Las lecturas
(`ficha_leer`, `inventario_listar`, ...) y los fallos no generan línea de éxito.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

PREFIJO = "[mecánica]"

CallbackMecanica = Callable[[str], None]


def _signo(valor: int) -> str:
    return f"+{valor}" if valor >= 0 else str(valor)


def _veredicto(exito: Any) -> str:
    return "éxito" if exito else "fallo"


def _dados(datos: dict[str, Any]) -> str:
    dados = datos.get("dados") or []
    mod = int(datos.get("modificador") or 0)
    expr = str(datos.get("expresion") or "")
    cuerpo = "+".join(str(d) for d in dados) if len(dados) != 1 else str(dados[0])
    base = expr.split("+")[0].split("-")[0] if expr else "dados"
    texto = f"{base}({cuerpo})"
    if mod:
        texto += _signo(mod)
    return f"Tirada {expr}: {texto} = {datos.get('total')}".strip()


def _dado_y_mod(dado: Any, mod: int, total: Any) -> str:
    if dado is None:
        return f"{total}"
    return f"dado {dado} + mod {_signo(mod)} = {total}"


def _prueba(datos: dict[str, Any], args: dict[str, Any]) -> str:
    clave = str(
        datos.get("clave")
        or datos.get("habilidad")
        or args.get("habilidad")
        or args.get("atributo")
        or ""
    ).strip()
    etiqueta = {"salvacion": "Salvación"}.get(str(datos.get("tipo") or ""), "Prueba")
    nombre = clave.replace("_", " ").capitalize()
    # `exploracion.tirada_habilidad` nombra distinto el dado, la CD y el veredicto.
    dado = datos.get("tirada_elegida", datos.get("dado_base"))
    mod = int(datos.get("modificador_total") or 0)
    cd = datos.get("cd", datos.get("dc"))
    resultado = str(datos.get("resultado") or "")
    exito = resultado.startswith("exito") if resultado else datos.get("exito")
    texto = f"{etiqueta} de {nombre}: {_dado_y_mod(dado, mod, datos.get('total'))}"
    if cd is not None:
        texto += f" vs CD {cd} -> {_veredicto(exito)}"
    if datos.get("critico") or resultado == "exito_critico":
        texto += " (crítico)"
    elif datos.get("pifia") or resultado == "fallo_critico":
        texto += " (pifia)"
    return texto


def _combate_iniciado(datos: dict[str, Any]) -> str:
    combate = datos.get("combate") or {}
    orden = combate.get("orden_iniciativa") or []
    if orden:
        resumen = ", ".join(f"{e.get('nombre')} {e.get('iniciativa')}" for e in orden)
        return f"Combate iniciado (iniciativa: {resumen})"
    enemigos = combate.get("enemigos") or []
    return f"Combate iniciado ({len(enemigos)} enemigo(s); iniciativa pendiente)"


def _iniciativa(datos: dict[str, Any]) -> str:
    combate = datos.get("combate") or {}
    orden = combate.get("orden_iniciativa") or datos.get("orden_iniciativa") or []
    resumen = ", ".join(f"{e.get('nombre')} {e.get('iniciativa')}" for e in orden)
    return f"Iniciativa: {resumen}" if resumen else "Iniciativa tirada"


def _desglose_dano(datos: dict[str, Any]) -> str | None:
    dados = datos.get("dados_dano")
    expr = str(datos.get("expresion_dano") or "")
    if not dados or not expr:
        return None
    base = expr.split("+")[0].split("-")[0]
    cuerpo = "+".join(str(d) for d in dados)
    mod = int(datos.get("modificador_dano") or 0)
    return f"{base}({cuerpo}) + mod {_signo(mod)} = {datos.get('dano')}"


def _ataque(cabecera: str, datos: dict[str, Any]) -> str:
    impacta = datos.get("impacta")
    mod = int(datos.get("modificador_ataque") or 0)
    mod += int(datos.get("modificador_situacional") or 0)
    tirada = _dado_y_mod(datos.get("tirada_d20"), mod, datos.get("total_ataque"))
    texto = f"{cabecera}: {tirada} vs CA {datos.get('ca_objetivo')}"
    if not impacta:
        return f"{texto} -> {'pifia' if datos.get('pifia') else 'fallo'}"
    texto += f" -> impacto{' crítico' if datos.get('critico') else ''}"
    desglose = _desglose_dano(datos)
    if desglose is not None:
        texto += f", daño: {desglose}"
    elif datos.get("dano") is not None:
        texto += f", {datos['dano']} daño"
    if datos.get("hp_despues") is not None:
        texto += f" (HP {datos.get('hp_antes')}->{datos.get('hp_despues')})"
    return texto


def _hp(etiqueta: str, datos: dict[str, Any]) -> str:
    return (
        f"{etiqueta}: HP {datos.get('hp_antes')}->{datos.get('hp_despues')}"
        f"/{datos.get('hp_max', '?')}"
    )


def _objeto(args: dict[str, Any]) -> tuple[str, int]:
    objeto = args.get("objeto")
    if isinstance(objeto, dict):
        nombre = objeto.get("nombre") or objeto.get("id") or "objeto"
        cantidad = objeto.get("cantidad", args.get("cantidad", 1))
    else:
        nombre = args.get("item_nombre") or args.get("objeto_id") or args.get("item_id") or "objeto"
        cantidad = args.get("cantidad", 1)
    try:
        return str(nombre), int(cantidad)
    except (TypeError, ValueError):
        return str(nombre), 1


def _transicion(datos: dict[str, Any]) -> str:
    escena = datos.get("escena")
    titulo = None
    if isinstance(escena, dict):
        titulo = escena.get("titulo") or escena.get("nombre") or escena.get("id")
    elif isinstance(escena, str):
        titulo = escena
    return f"Escena -> {titulo or datos.get('destino')}"


def formatear_mecanica(
    nombre_api: str, args: dict[str, Any], resultado: dict[str, Any]
) -> str | None:
    """Línea `[mecánica] ...` para una tool mecánica exitosa, o `None` si no procede."""
    if (
        not isinstance(resultado, dict)
        or "error" in resultado
        or resultado.get("errores")
        or resultado.get("ok") is False
    ):
        return None
    datos = resultado
    linea: str | None = None
    if nombre_api == "dados_tirar":
        linea = _dados(datos)
    elif nombre_api in (
        "reglas_prueba_habilidad",
        "reglas_prueba_generica",
        "reglas_salvacion_atributo",
        "exploracion_tirada_habilidad",
    ):
        linea = _prueba(datos, args)
    elif nombre_api == "combate_iniciar":
        linea = _combate_iniciado(datos)
    elif nombre_api == "combate_tirar_iniciativa":
        linea = _iniciativa(datos)
    elif nombre_api == "combate_atacar_enemigo":
        atacante = (
            datos.get("atacante_nombre")
            or datos.get("atacante_id")
            or args.get("atacante_id")
            or "personaje"
        )
        objetivo = datos.get("enemigo_id") or args.get("enemigo_id") or "objetivo"
        linea = _ataque(f"Ataque ({atacante} -> {objetivo})", datos)
    elif nombre_api == "combate_atacar_personaje":
        atacante = datos.get("enemigo_id") or args.get("enemigo_id") or "enemigo"
        objetivo = (
            datos.get("personaje_nombre")
            or datos.get("personaje_id")
            or args.get("personaje_id")
            or "personaje"
        )
        linea = _ataque(f"Ataque enemigo ({atacante} -> {objetivo})", datos)
    elif nombre_api == "combate_dano_enemigo":
        linea = f"Daño a {args.get('enemigo_id', 'enemigo')}: {args.get('cantidad', '?')}"
    elif nombre_api == "combate_terminar":
        linea = "Combate terminado"
    elif nombre_api == "hp_xp_aplicar_dano":
        linea = _hp("Daño", datos)
    elif nombre_api == "hp_xp_aplicar_curacion":
        linea = _hp("Curación", datos)
    elif nombre_api == "hp_xp_otorgar_xp":
        linea = f"+{datos.get('cantidad', args.get('cantidad', '?'))} XP"
    elif nombre_api == "inventario_anadir":
        nombre, cantidad = _objeto(args)
        linea = f"+{cantidad} {nombre}"
    elif nombre_api == "inventario_quitar":
        nombre, cantidad = _objeto(args)
        linea = f"-{cantidad} {nombre}"
    elif nombre_api == "inventario_equipar":
        linea = f"Equipado: {_objeto(args)[0]}"
    elif nombre_api == "inventario_desequipar":
        linea = f"Desequipado: {_objeto(args)[0]}"
    elif nombre_api in ("inventario_usar_consumible_curacion", "equipo_usar_consumible"):
        linea = f"Usado: {_objeto(args)[0]}"
    elif nombre_api == "equipo_otorgar_oro":
        linea = f"+{args.get('cantidad', '?')} oro"
    elif nombre_api == "escena_transicionar":
        linea = _transicion(datos)
    if linea is None:
        return None
    return f"{PREFIJO} {linea}"
