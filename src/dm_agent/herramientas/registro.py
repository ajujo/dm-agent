"""Registro central de herramientas.

Mantiene un dict nombre→Herramienta y expone:
- registrar(herramienta)
- dispatch(nombre_interno, ctx, **args) -> ResultadoHerramienta
- dispatch_api(nombre_api, ctx, **args) -> ResultadoHerramienta
- esquemas_disponibles(ctx) -> list[dict] (para enviar al LLM como `tools`)

Compatibilidad OpenAI-compatible
--------------------------------
Internamente las herramientas usan nombres `<toolset>.<accion>` (p. ej.
`dados.tirar`). Las APIs OpenAI-compatible exigen que `function.name` cumpla
`^[a-zA-Z0-9_-]{1,64}$` (sin puntos ni espacios). Por eso se mantiene un mapeo:

    interno: dados.tirar  <->  api: dados_tirar

El registro genera el nombre API al registrar, valida el formato interno y
detecta colisiones (dos nombres internos que producirían el mismo nombre API).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from dm_agent.herramientas.base import (
    CAPACIDAD_EXTERNAL,
    CAPACIDAD_INTERNAL,
    CAPACIDAD_PUBLIC,
    Herramienta,
    ResultadoHerramienta,
    capacidad_de,
)
from dm_agent.herramientas.validacion_schema import (
    ResultadoValidacion,
    validar_argumentos_herramienta,
)
from dm_agent.nucleo.binding_campana import validar_binding_de_despacho

# Nombre interno: segmentos de "palabra" (incl. letras Unicode del dominio en
# español, p. ej. `daño`, `campaña`) separados por puntos. `\w` con patrones str
# es Unicode por defecto. P. ej. `dados.tirar`, `hp_xp.aplicar_daño`.
_REGEX_NOMBRE_INTERNO = re.compile(r"^\w+(\.\w+)*$")
# Nombre API válido para endpoints OpenAI-compatible: solo ASCII seguro.
_REGEX_NOMBRE_API = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _a_ascii(texto: str) -> str:
    """Translitera a ASCII quitando diacríticos (ñ→n, á→a, …)."""
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


class HerramientaNoRegistrada(KeyError):
    pass


class HerramientaYaRegistrada(ValueError):
    pass


class NombreHerramientaInvalido(ValueError):
    pass


class ColisionNombreApi(ValueError):
    pass


class HerramientaNoAccesible(PermissionError):
    """Una tool `INTERNAL` no es invocable por un borde externo (NK11.1 bloque B).

    El gate la levanta **antes** de validar schema y **antes** de `ejecutar`: el rechazo
    es cero escrituras y cero efectos (NK11.1/NK11.8).
    """


def nombre_interno_a_api(nombre: str) -> str:
    """Convierte un nombre interno (`dados.tirar`, `hp_xp.aplicar_daño`) a un
    nombre API seguro para endpoints OpenAI-compatible (`dados_tirar`,
    `hp_xp_aplicar_dano`): translitera diacríticos a ASCII y reemplaza puntos por
    guiones bajos. Lanza `NombreHerramientaInvalido` si el nombre interno no
    cumple el formato o si el resultado no es válido para la API.
    """
    if not _REGEX_NOMBRE_INTERNO.match(nombre):
        raise NombreHerramientaInvalido(
            f"nombre interno inválido: {nombre!r} "
            "(se esperan segmentos de palabra separados por puntos)"
        )
    api = _a_ascii(nombre).replace(".", "_")
    if not _REGEX_NOMBRE_API.match(api):
        raise NombreHerramientaInvalido(
            f"nombre API resultante inválido: {api!r} (límite 64 chars, [A-Za-z0-9_-])"
        )
    return api


class RegistroHerramientas:
    def __init__(self) -> None:
        self._herramientas: dict[str, Herramienta] = {}
        # nombre_api -> nombre_interno
        self._api_a_interno: dict[str, str] = {}
        self._esquemas_cache: list[dict] | None = None
        #: Autoridad de campaña del **runtime** (R1-04) para el binding (NK11.6). La fija
        #: el borde de arranque desde código de confianza; **nunca** se lee del payload ni
        #: de `args`. Es el fallback cuando el `ctx` no aporta `tx`/campaña resuelta.
        self.campaña_autoridad: str | None = None

    def registrar(self, h: Herramienta) -> None:
        if h.nombre in self._herramientas:
            raise HerramientaYaRegistrada(h.nombre)
        api = nombre_interno_a_api(h.nombre)  # valida formato interno
        if api in self._api_a_interno:
            existente = self._api_a_interno[api]
            raise ColisionNombreApi(
                f"colisión de nombre API {api!r}: {h.nombre!r} y {existente!r} "
                "producen el mismo nombre para la API; renombra una de las dos"
            )
        self._herramientas[h.nombre] = h
        self._api_a_interno[api] = h.nombre
        self._esquemas_cache = None

    def obtener(self, nombre: str) -> Herramienta:
        if nombre not in self._herramientas:
            raise HerramientaNoRegistrada(nombre)
        return self._herramientas[nombre]

    def nombre_api_a_interno(self, nombre_api: str) -> str:
        """Resuelve el nombre interno a partir del nombre API. Lanza
        `HerramientaNoRegistrada` si no hay ninguna herramienta con ese
        nombre API (el mapeo `_`→`.` no es reversible sin la tabla)."""
        if nombre_api not in self._api_a_interno:
            raise HerramientaNoRegistrada(nombre_api)
        return self._api_a_interno[nombre_api]

    def resolver(self, nombre: str) -> Herramienta:
        """Resuelve por nombre **interno** o **API**, exacto y sin alias.

        Es la resolución read-only que consume la FASE 0 (bloque A): no despacha,
        no ejecuta y no implementa el gate de exposición (eso es W8b). Un nombre
        desconocido es fail-closed (`HerramientaNoRegistrada`), nunca fuzzy.
        """
        if nombre in self._herramientas:
            return self._herramientas[nombre]
        interno = self.nombre_api_a_interno(nombre)  # desconocido -> HerramientaNoRegistrada
        return self._herramientas[interno]

    def validar_argumentos(self, nombre: str, args: Any) -> ResultadoValidacion:
        """Seam read-only de FASE 0: resuelve por el **mismo** registro y valida
        `h.schema` con el único validador autoritativo (NK11.5, bloque A).

        No escribe, no altera el registro y no ejecuta la tool.
        """
        return validar_argumentos_herramienta(self.resolver(nombre), args)

    def dispatch(self, nombre_herramienta: str, ctx: Any, **args: Any) -> ResultadoHerramienta:
        # Parámetro `nombre_herramienta` (no `nombre`) para no colisionar con
        # tools que aceptan un argumento `nombre` (p. ej. `entidad.guardar_*`).
        #
        # W8a NO valida schema aquí: la integración del validador en el despacho
        # productivo y el gate de exposición llegan juntos en W8b (PLAN §W8a rollback:
        # «sin consumidor productivo hasta W8b/W9»). W8a sólo expone el seam read-only
        # `resolver`/`validar_argumentos`.
        h = self.obtener(nombre_herramienta)
        ok, motivo = h.disponible(ctx)
        if not ok:
            return ResultadoHerramienta(ok=False, errores=[f"no disponible: {motivo}"])
        return h.ejecutar(ctx, **args)

    def dispatch_api(self, nombre_api: str, ctx: Any, **args: Any) -> ResultadoHerramienta:
        """Borde de despacho **EXTERNAL** (NK11.1).

        La capacidad solicitada es **estructuralmente** `EXTERNAL`: no existe ningún
        parámetro de capacidad/selector de autorización en esta firma, así que ningún
        `**args` de payload puede enlazarse a un privilegio. Una clave `capacidad` del
        payload es un argumento de la tool como cualquier otro: la valida el schema o la
        rechaza (nunca autoriza).

        Orden normativo (NK11.1 / JOIN-FASE-0): lookup → capacidad (bloque B) → schema
        (bloque A, el **mismo** validador de W8a) → binding de campaña (bloque C) →
        precondición/ejecución (bloque D/E, vía `dispatch`). El gate de capacidad precede
        a todo: una tool `INTERNAL` se rechaza con `HerramientaNoAccesible` **sin**
        ejecutar, sin escribir y sin validar schema.

        La resolución acepta **los dos vocabularios** (nombre API `turno_confirmar` y
        nombre interno `turno.confirmar`) por el mismo registro: el gate cubre a la tool,
        no a una forma concreta de nombrarla (NK11.1).
        """
        return self._despachar(nombre_api, ctx, CAPACIDAD_EXTERNAL, args)

    def dispatch_interno(self, nombre: str, ctx: Any, **args: Any) -> ResultadoHerramienta:
        """Seam programática **INTERNAL** para código de confianza (NK11.8).

        La capacidad solicitada es **estructuralmente** `INTERNAL` y está hardcodeada
        aquí: no hay parámetro que el payload pueda controlar. Sólo el código interno de
        confianza (el coordinador) debe llamar a este método; un borde externo usa
        `dispatch_api`. El payload jamás selecciona este método: lo selecciona el
        *call-site*.
        """
        return self._despachar(nombre, ctx, CAPACIDAD_INTERNAL, args)

    def _despachar(
        self, nombre: str, ctx: Any, capacidad: str, args: dict[str, Any]
    ) -> ResultadoHerramienta:
        """Implementación común con la capacidad **ya decidida por control flow**.

        `args` llega como diccionario (no como `**kwargs`) para que ninguna clave del
        payload pueda enlazarse a un parámetro de autorización.
        """
        h = self.resolver(nombre)
        if capacidad != CAPACIDAD_INTERNAL and capacidad_de(h) != CAPACIDAD_PUBLIC:
            raise HerramientaNoAccesible(
                f"la herramienta {h.nombre!r} es {capacidad_de(h)} y no es invocable desde "
                "una entrada externa (NK11.1 bloque B)"
            )
        validacion = validar_argumentos_herramienta(h, args)
        if not validacion.ok:
            return ResultadoHerramienta(ok=False, errores=[validacion.mensaje()])
        binding = validar_binding_de_despacho(
            args,
            ctx,
            requiere_autoridad=capacidad_de(h) == CAPACIDAD_INTERNAL,
            autoridad_registro=self.campaña_autoridad,
        )
        if not binding.ok:
            return ResultadoHerramienta(ok=False, errores=[binding.mensaje()])
        return self.dispatch(h.nombre, ctx, **args)

    def esquemas_disponibles(self, ctx: Any) -> list[dict]:
        if self._esquemas_cache is not None:
            return self._esquemas_cache
        salida: list[dict] = []
        for h in self._herramientas.values():
            # `esquemas_disponibles` es el vocabulario EXTERNO: omite las INTERNAL
            # (NK11.1/NK11.8). El filtro es por capacidad declarada, nunca por una lista
            # de nombres de tools a ocultar.
            if capacidad_de(h) != CAPACIDAD_PUBLIC:
                continue
            ok, _ = h.disponible(ctx)
            if not ok:
                continue
            salida.append(
                {
                    "type": "function",
                    "function": {
                        "name": nombre_interno_a_api(h.nombre),
                        "description": h.descripcion,
                        "parameters": h.schema,
                    },
                }
            )
        self._esquemas_cache = salida
        return salida

    def __len__(self) -> int:
        return len(self._herramientas)

    def __contains__(self, nombre: object) -> bool:
        return nombre in self._herramientas
