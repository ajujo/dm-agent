"""Sesión de juego persistida como JSONL append-only.

Cada línea es un registro JSON con al menos `tipo` y `timestamp`. Tipos usados
en F2.2:

    {"tipo": "user",        "content": "...",            "timestamp": "..."}
    {"tipo": "assistant",   "content": "...",            "timestamp": "..."}
    {"tipo": "tool_call",   "nombre_api": "dados_tirar", "argumentos": {...}, "timestamp": "..."}
    {"tipo": "tool_result", "nombre_api": "dados_tirar", "ok": true, "resultado": {...}, "timestamp": "..."}

No se guarda estado mecánico: solo el historial narrativo/operativo.
"""

from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

#: Presupuesto (segundos) para que un creador **perdedor** de la carrera por el id vea la primera
#: línea completa del ganador. Es un techo defensivo, no un tiempo esperado: el ganador escribe la
#: cabecera por el descriptor exclusivo **antes** de cerrarlo, así que en la práctica el fichero ya
#: la trae cuando el perdedor lo abre.
_ESPERA_CABECERA = 1.0

#: Intervalo entre reintentos del bucle de espera.
_PASO_ESPERA_CABECERA = 0.001


def _ahora() -> str:
    return datetime.now(UTC).isoformat()


def _bytes_apertura(campaña_id: str, timestamp: str) -> bytes:
    """Bytes **canónicos** del registro de apertura de sesión (D-13/NK11.4-ter).

    Es el renderer ÚNICO de la cabecera: `json.dumps` compacto con `ensure_ascii=False`,
    en el MISMO orden de claves que `Sesion.crear` (`tipo`, `campaña_id`, `timestamp`),
    terminado en `\n`. La cabecera **no** porta `sesion_id` (el id se liga por
    `stem(ruta)`, NK11.4-ter).

    Un productor W6 sella estos bytes ANTES del efecto y los escribe **exactos**:
    cualquier segundo renderer que divergiera sería un defecto (bytes sellados ≠ bytes
    escritos).
    """
    cabecera = json.dumps(
        {"tipo": "sesion", "campaña_id": campaña_id, "timestamp": timestamp},
        ensure_ascii=False,
    )
    return (cabecera + "\n").encode("utf-8")


def _recorta(texto: str, limite: int) -> str:
    texto = " ".join(str(texto).split())
    return texto if len(texto) <= limite else texto[: limite - 1].rstrip() + "…"


def _id_por_defecto() -> str:
    # Ordenable lexicográficamente => la "última" sesión es la de id mayor.
    return datetime.now(UTC).strftime("sesion-%Y%m%d-%H%M%S")


def _es_nombre_simple_de_campaña(valor: object) -> bool:
    """¿`valor` es un id de campaña válido: cadena no en blanco y **nombre simple** de ruta?

    El `campaña_id` de la cabecera (D-13) es el mismo dato que validan `Campaña._validar_id`,
    `CampañaSeleccionada.campaña_id` y `campaña_activa_legacy`: se resuelve a `campañas/<id>/`, así
    que un valor con separadores (`"a/b"`), `"/abs"`, `"."`, `".."` o en blanco describe una ruta
    fuera del contenedor y **no** es un id. Se **replica la regla** (no se importa el validador de
    otra capa, como hace el resto de la base).

    Args:
        valor: Valor crudo del campo `campaña_id` del registro de apertura.

    Returns:
        `True` si es un id utilizable; `False` en caso contrario.
    """
    if not isinstance(valor, str) or not valor.strip():
        return False
    partes = Path(valor).parts
    return len(partes) == 1 and partes[0] == valor and partes[0] not in {".", ".."}


def _primera_linea_completa(ruta: Path) -> bytes | None:
    """Primera línea de `ruta` si está **completa** (termina en `\\n`), o `None`.

    «Completa» significa que la cabecera se escribió entera: una escritura corta de `os.write` deja
    un prefijo sin salto de línea final, y tomarlo por bueno dejaría al perdedor devolver la sesión
    antes de que la cabecera esté íntegra.

    Args:
        ruta: Fichero a inspeccionar.

    Returns:
        La primera línea como `bytes` (sin el `\\n`), o `None` si no hay línea completa.
    """
    try:
        with ruta.open("rb") as f:
            primera = f.readline()
    except FileNotFoundError:
        return None
    if not primera.endswith(b"\n"):
        return None
    return primera[:-1].rstrip(b"\r")


def _esperar_cabecera(ruta: Path) -> None:
    """Espera (acotado) a que `ruta` tenga la **primera línea completa**, para el perdedor de `crear`.

    Cuando `Sesion.crear` pierde la carrera por el id, el ganador está escribiendo la cabecera por el
    descriptor exclusivo. Devolver la sesión al instante podría entregarla vacía —o con una cabecera
    **truncada** por una escritura corta— y permitir que un turno quedara de **primera** línea, el
    defecto que D-13 prohíbe. Aquí se espera a que exista una primera línea completa, con un techo
    defensivo: en la práctica el ganador ya la escribió antes de cerrar el descriptor.

    Si el presupuesto se agota sin ver una línea completa, se **denuncia** con `ErrorSesionInvalida`:
    la alternativa (devolver a ciegas, o aceptar un prefijo) reintroduce el defecto silencioso.

    Args:
        ruta: Fichero de sesión que el ganador está inicializando.

    Raises:
        ErrorSesionInvalida: El fichero no tiene primera línea completa tras agotar la espera.
    """
    limite = time.monotonic() + _ESPERA_CABECERA
    while time.monotonic() < limite:
        if _primera_linea_completa(ruta) is not None:
            return
        time.sleep(_PASO_ESPERA_CABECERA)
    raise ErrorSesionInvalida(
        f"la sesión {ruta.stem!r} ({ruta}) existe sin registro de apertura completo tras esperar "
        f"a su creador ({_ESPERA_CABECERA}s): un creador la abrió en exclusiva y no escribió su "
        "cabecera entera; no se devuelve una sesión cuya primera línea pueda dejar de ser el "
        "vínculo campaña (D-13)"
    )


def _escribir_todo(descriptor: int, datos: bytes) -> None:
    """Escribe **todos** los `datos` por `descriptor`, tolerando escrituras cortas.

    `os.write` puede escribir **menos** bytes de los pedidos y devuelve cuántos escribió; ignorar ese
    valor deja en disco un **prefijo** de la cabecera (JSON truncado) y `os.fsync` no lo arregla. Se
    reintenta hasta agotar `datos`, tratando `InterruptedError` (una señal durante la escritura) como
    un reintento del resto pendiente. Si una escritura devuelve `0` (no progresaría), se denuncia con
    `OSError` para no entrar en un bucle infinito.

    Args:
        descriptor: Descriptor de fichero abierto para escritura.
        datos: Bytes a escribir íntegros.

    Raises:
        OSError: Si una escritura no progresa (retorno `0`).
    """
    vista = memoryview(datos)
    escritos = 0
    while escritos < len(datos):
        try:
            n = os.write(descriptor, vista[escritos:])
        except InterruptedError:
            continue
        if n == 0:
            raise OSError(
                f"os.write devolvió 0 tras escribir {escritos} de {len(datos)} bytes: la escritura "
                "no progresa y la cabecera quedaría truncada"
            )
        escritos += n


class ErrorCreacionSesion(Exception):
    """La creación estricta (`CREATE_BACKED`) encontró una ruta con contenido ajeno (NK11.4-ter).

    `Sesion.crear_estricta` usa `O_CREAT|O_EXCL` **sin rama de reapertura**. Si la ruta ya
    existe, se lee su contenido y se compara con los bytes de la prueba: igual ⇒ es la
    **misma** creación (`APPLIED`, idempotente); distinto ⇒ este error, fail-stop, **cero
    escrituras**. Prohibido reabrir, inventar otro id o seleccionar por `mtime`.
    """


class ErrorSesionInvalida(Exception):
    """El registro de apertura (D-13) de una sesión **existe pero es corrupto**.

    No es lo mismo que «sesión pre-R1-04» (sin registro de apertura), que es un estado legítimo y se
    resuelve con `None`: aquí la sesión **declara** ser de R1-04 (`tipo="sesion"`) y no trae un
    `campaña_id` válido. Interpretarlo como «campaña desconocida» sería una **reinterpretación
    silenciosa** que D-13/§5.6.1 prohíben: la sesión afirma tener vínculo y lo tiene roto, así que su
    acción es denunciarlo, no abrirla bajo otra campaña.

    Vive en la capa de persistencia porque es un defecto del formato del fichero que ella misma
    escribe; quien presenta el error (el borde de arranque) lo traduce a su error accionable.
    """


class Sesion:
    """Una sesión = un fichero `.jsonl`."""

    def __init__(self, ruta: Path) -> None:
        self.ruta = Path(ruta)
        self._historial_cache: list[dict[str, Any]] | None = None

    # -- Construcción ----------------------------------------------------------

    @property
    def id(self) -> str:
        return self.ruta.stem

    @classmethod
    def crear(
        cls, dir_sesiones: Path, id: str | None = None, campaña_id: str | None = None
    ) -> Sesion:
        """Crea (o abre) la sesión `id` y, si es **nueva**, escribe su registro de apertura.

        **D-13 (R1-04):** el vínculo sesión↔campaña nace con la sesión. Cuando el fichero **no
        existía** y se pasa `campaña_id`, la **primera** línea del `.jsonl` es el registro de
        apertura `{"tipo": "sesion", "campaña_id": <id>}`. Si el fichero **ya existía**, no se
        reescribe ni se añade una segunda cabecera: un `.jsonl` append-only no gana un encabezado a
        mitad, y una sesión sin cabecera se lee como «campaña desconocida» (pre-R1-04), nunca se
        parchea.

        La creación usa `O_CREAT|O_EXCL`: solo el creador que gana la carrera por el id escribe la
        cabecera, así que dos creadores concurrentes del mismo id **no** pueden producir dos
        registros de apertura (un `not exists()` + `touch(exist_ok=True)` sería un TOCTOU). El
        ganador escribe la cabecera **por el descriptor exclusivo** antes de cerrarlo, de modo que
        **cuando `crear` retorna con éxito la primera línea ya es la cabecera** (la creación
        exclusiva y la escritura son pasos distintos: el fichero es observable vacío entre `os.open`
        y el primer `os.write`; la garantía es sobre el **retorno exitoso**, no sobre toda
        observabilidad intermedia); el perdedor que encuentra el fichero espera a que esa primera
        línea esté **completa** antes de devolver la sesión (ver `_esperar_cabecera`).

        `campaña_id=None` **no** es un modo productivo: es la **excepción de API interna** que
        mantiene funcionando a los callers históricos de test y de montaje de escenario, que crean
        sesiones sin campaña. El camino productivo (`nucleo.bucle.SesionInteractiva.nueva_sesion`)
        pasa **siempre** `self.campaña_id`, y `tests/test_sesion_campana.py::test_t_cli_14_*` lo fija
        por AST y por conducta. Un `None` productivo sería una sesión sin vínculo, que es justo lo
        que D-13 prohíbe.

        Args:
            dir_sesiones: Directorio que contiene los `.jsonl`.
            id: Id de la sesión; por defecto uno basado en el instante actual.
            campaña_id: Campaña a la que se vincula la sesión nueva, o `None` (compatibilidad
                interna: sin cabecera).

        Returns:
            La `Sesion` correspondiente a la ruta.
        """
        dir_sesiones = Path(dir_sesiones)
        dir_sesiones.mkdir(parents=True, exist_ok=True)
        sid = id or _id_por_defecto()
        ruta = dir_sesiones / f"{sid}.jsonl"
        try:
            descriptor = os.open(str(ruta), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            # Perdedor de la carrera (o fichero preexistente): **no** gana cabecera. Si el ganador
            # está escribiéndola, se espera a que la primera línea esté completa para no devolver
            # una sesión vacía que pudiera recibir un turno antes que su cabecera (D-13).
            if campaña_id is not None:
                _esperar_cabecera(ruta)
            return cls(ruta)
        try:
            if campaña_id is not None:
                _escribir_todo(descriptor, _bytes_apertura(campaña_id, _ahora()))
                os.fsync(descriptor)
        finally:
            os.close(descriptor)
        return cls(ruta)

    @classmethod
    def crear_estricta(
        cls,
        dir_sesiones: Path,
        *,
        id: str,
        campaña_id: str,
        bytes_cabecera: bytes,
    ) -> Sesion:
        """Crea la sesión `id` con **bytes EXACTOS** y exclusividad (NK8.4/NK11.4-ter).

        Es el productor físico de un `CREATE_BACKED`:

        - `O_CREAT|O_EXCL` (sin TOCTOU, sin rama de reapertura);
        - escribe `bytes_cabecera` **tal cual** (los bytes sellados en la `PruebaCreate`),
          sin re-serializar;
        - `fsync` del fichero **y** del directorio;
        - si la ruta ya existe: lee su contenido y lo compara con `bytes_cabecera`;
          igual ⇒ devuelve la sesión (la MISMA creación, `APPLIED`); distinto ⇒
          `ErrorCreacionSesion` (fail-stop, cero escrituras). **Nunca** reabre.

        Args:
            dir_sesiones: Directorio que contiene los `.jsonl`.
            id: Id planificado de la sesión (= `stem(ruta)`).
            campaña_id: Campaña vinculada (solo informativo aquí: el binding de cabecera lo
                verificó el productor antes de sellar).
            bytes_cabecera: Bytes exactos de la cabecera a crear.

        Returns:
            La `Sesion` correspondiente a la ruta.

        Raises:
            ErrorCreacionSesion: La ruta existe con contenido distinto.
        """
        del campaña_id  # binding validado por el productor antes de sellar (NK11.4-ter)
        dir_sesiones = Path(dir_sesiones)
        dir_sesiones.mkdir(parents=True, exist_ok=True)
        ruta = dir_sesiones / f"{id}.jsonl"
        try:
            descriptor = os.open(str(ruta), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError as exc:
            existente = ruta.read_bytes()
            if existente == bytes_cabecera:
                return cls(ruta)
            raise ErrorCreacionSesion(
                f"la ruta {ruta} ya existe con contenido distinto al de la prueba CREATE_BACKED "
                f"({len(existente)} bytes != {len(bytes_cabecera)}): no se reabre ni se "
                "sobrescribe (fail-stop, NK11.4-ter)"
            ) from exc
        try:
            _escribir_todo(descriptor, bytes_cabecera)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        from dm_agent.estado.io import fsync_dir

        fsync_dir(ruta.parent)
        return cls(ruta)

    def bytes_de_registro(self, registro: dict[str, Any]) -> bytes:
        """Bytes **canónicos** de un registro de sesión (renderer único de `S`).

        Replica `Sesion._append`: `json.dumps(registro, ensure_ascii=False) + "\n"`. El
        productor construye el registro (con `timestamp` explícito, en el MISMO orden de
        claves del writer real) y sella **estos** bytes; la ejecución escribe **estos**
        bytes con `escribir_bytes_exactos` (sin una segunda serialización).
        """
        return (json.dumps(registro, ensure_ascii=False) + "\n").encode("utf-8")

    def escribir_bytes_exactos(self, datos: bytes) -> None:
        """Añade a la sesión **exactamente** `datos`, de forma durable (W6).

        Reutiliza la primitiva durable ya existente (`_append_linea_duradera`, con
        `flush`+`fsync`): no se inventa un segundo escritor. No re-serializa: el contrato es
        `bytes escritos == bytes sellados`.
        """
        from dm_agent.estado.io import _append_linea_duradera

        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        _append_linea_duradera(self.ruta, datos.decode("utf-8"))
        self._historial_cache = None

    def campaña_de_apertura(self) -> str | None:
        """Campaña del registro de apertura (D-13), o `None` si la sesión no lo trae.

        Se lee **solo la primera línea física**: el registro de apertura, si existe, **es** la
        primera línea, así que recorrer el resto es innecesario y frágil (una línea corrupta al
        final por una caída a mitad de `_append` haría reventar al lector en vez de decidir).

        Cuatro resultados, y su diferencia es la de §5.6.1 (la frontera es entre «no hay vínculo»
        y «hay un vínculo roto», **no** entre «parsea» y «no parsea»):

        * **sin registro de apertura** — fichero vacío/sin líneas físicas, línea **completa** en
          blanco, o primera línea **completa** que es un objeto JSON con `tipo != "sesion"`
          (p. ej. un `user`): sesión **pre-R1-04** ⇒ `None` ⇒ el borde avisa por stderr y continúa.
        * **registro de apertura válido**: devuelve su `campaña_id` para comparar con la resuelta.
        * **registro de apertura corrupto** — `tipo == "sesion"` sin `campaña_id` válido:
          `ErrorSesionInvalida`; la sesión **afirma** ser de R1-04 y no se reinterpreta. Devolver
          `None` sería tratar una sesión corrupta como histórica y abrirla bajo otra campaña.
        * **primera línea no íntegra o no interpretable** — línea **sin** salto de línea `\n`
          (prefijo de una escritura corta, aunque sus bytes sean espacios, y también una línea
          terminada en un `\r` suelto, que no es el terminador que escribe `_append`), línea completa
          que no es UTF-8 válido, o línea completa que no es un objeto JSON: `ErrorSesionInvalida`.
          Un `.jsonl` escribe un registro JSON por línea, así que una primera línea rota es
          corrupción, **no** una sesión histórica. La **completitud** se evalúa antes que «en
          blanco»: una línea no terminada no se clasifica como histórica por tener bytes de
          espacios.

        Returns:
            El `campaña_id` del registro de apertura, o `None` si la sesión es pre-R1-04.

        Raises:
            ErrorSesionInvalida: La primera línea es un registro de apertura sin `campaña_id` válido,
                o es una línea **no completa** (truncada / sin salto de línea) que no se puede
                interpretar como el primer registro íntegro de una sesión.
        """
        if not self.ruta.is_file():
            return None
        # Se lee la primera línea **física** en modo binario y se decodifica explícitamente. El
        # modo texto traduce finales de línea universales (un `\r` suelto se vuelve `\n`), lo que
        # haría que una primera línea terminada en `\r` —no en `\n`— pareciera completa; el `.jsonl`
        # se escribe con `\n` (`_append`), así que la completitud se mide sobre los bytes reales. Una
        # primera línea que no decodifica como UTF-8 es corrupción, no «sin vínculo»: se captura
        # abajo, junto con el `JSONDecodeError`, para no filtrar una excepción cruda.
        with self.ruta.open("rb") as f:
            cruda = f.readline()
        try:
            primera = cruda.decode("utf-8")
        except UnicodeDecodeError as e:
            raise ErrorSesionInvalida(
                f"la sesión {self.id!r} ({self.ruta}) tiene una primera línea que no es UTF-8 "
                f"válido: {e}"
            ) from e
        # Una línea **completa** termina en `\n`: un `.jsonl` escribe un registro por línea y la
        # cabecera que deja una escritura corta es un prefijo **sin** salto de línea. La
        # completitud se evalúa **antes** que «en blanco»: una primera línea no terminada es
        # corrupción (un prefijo a medias) y **no** debe colarse como pre-R1-04 solo porque sus
        # bytes sean espacios. Distinguirlo es lo que impide clasificar como histórica una
        # cabecera truncada —la reinterpretación silenciosa que D-13/§5.6.1 prohíben.
        if cruda == b"":
            # Fichero vacío o sin ninguna línea física: no hay vínculo que leer ⇒ pre-R1-04.
            return None
        if not primera.endswith("\n"):
            raise ErrorSesionInvalida(
                f"la sesión {self.id!r} ({self.ruta}) tiene una primera línea sin terminar "
                f"({primera!r}): una cabecera a medias no es «sin vínculo» y no se reinterpreta "
                "como sesión pre-R1-04; el fichero está corrupto"
            )
        if not primera.strip():
            # Línea **completa** en blanco (solo espacios/salto): no es un registro ⇒ pre-R1-04.
            return None
        try:
            registro = json.loads(primera)
        except json.JSONDecodeError as e:
            # Primera línea **completa** que no es JSON: un `.jsonl` escribe un registro JSON por
            # línea, así que una línea íntegra que no parsea es corrupción, **no** una sesión
            # pre-R1-04. Tratarla como histórica la abriría bajo otra campaña (D-13 lo prohíbe).
            raise ErrorSesionInvalida(
                f"la sesión {self.id!r} ({self.ruta}) tiene una primera línea que no es JSON "
                f"válido ({primera!r}): {e}"
            ) from e
        if not isinstance(registro, dict):
            # Primera línea JSON que no es un objeto: no puede ser un registro ⇒ corrupta.
            raise ErrorSesionInvalida(
                f"la sesión {self.id!r} ({self.ruta}) tiene una primera línea que no es un "
                f"objeto JSON: {registro!r}"
            )
        if registro.get("tipo") != "sesion":
            # Registro de apertura ausente (p. ej. un `user`): sesión pre-R1-04 legítima ⇒ `None`.
            return None
        campaña_id = registro.get("campaña_id")
        if not _es_nombre_simple_de_campaña(campaña_id):
            raise ErrorSesionInvalida(
                f"la sesión {self.id!r} ({self.ruta}) declara un registro de apertura sin un "
                f"`campaña_id` válido: {registro!r}. Es una sesión de R1-04 con el vínculo "
                "corrupto; no se reinterpreta bajo otra campaña"
            )
        return campaña_id

    @classmethod
    def cargar(cls, ruta: Path) -> Sesion:
        ruta = Path(ruta)
        if not ruta.is_file():
            raise FileNotFoundError(f"sesión inexistente: {ruta}")
        return cls(ruta)

    @classmethod
    def ultima(cls, dir_sesiones: Path) -> Sesion | None:
        dir_sesiones = Path(dir_sesiones)
        if not dir_sesiones.is_dir():
            return None
        ficheros = sorted(dir_sesiones.glob("*.jsonl"))
        if not ficheros:
            return None
        # Más reciente por mtime (robusto aunque el id no sea temporal).
        ultimo = max(ficheros, key=lambda p: p.stat().st_mtime)
        return cls(ultimo)

    # -- Escritura -------------------------------------------------------------

    def _append(self, registro: dict[str, Any]) -> None:
        registro.setdefault("timestamp", _ahora())
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        with self.ruta.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        # C-3: invalidar caché tras escritura
        self._historial_cache = None

    def registrar_usuario(self, content: str) -> None:
        self._append({"tipo": "user", "content": content})

    def registrar_asistente(self, content: str) -> None:
        self._append({"tipo": "assistant", "content": content})

    def registrar_tool_call(self, nombre_api: str, argumentos: dict[str, Any]) -> None:
        self._append({"tipo": "tool_call", "nombre_api": nombre_api, "argumentos": argumentos})

    def registrar_tool_result(
        self, nombre_api: str, resultado: dict[str, Any], *, ok: bool = True
    ) -> None:
        self._append(
            {"tipo": "tool_result", "nombre_api": nombre_api, "ok": ok, "resultado": resultado}
        )

    # -- Lectura ---------------------------------------------------------------

    def invalidar_cache(self) -> None:
        """Invalida la caché de historial cuando un writer externo (por ejemplo el
        camino durable W9, que apenda por el coordinador) ha modificado el `.jsonl`
        sin pasar por `_append`. Sin esto, `historial()`/`texto_para_resumen()`
        devolverían una vista stale del fichero."""
        self._historial_cache = None

    def historial(self) -> list[dict[str, Any]]:
        # C-3: usar caché en memoria; se invalida en _append()
        if self._historial_cache is not None:
            return self._historial_cache
        if not self.ruta.is_file():
            self._historial_cache = []
            return self._historial_cache
        registros: list[dict[str, Any]] = []
        with self.ruta.open(encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if not linea:
                    continue
                registros.append(json.loads(linea))
        self._historial_cache = registros
        return registros

    def __len__(self) -> int:
        return len(self.historial())

    def texto_para_resumen(self, max_chars_por_registro: int = 600) -> str:
        """Convierte el historial en texto legible para resumir/cerrar sesión.

        No vuelca el JSON bruto: traduce cada registro a una línea
        (`Usuario:`, `DM:`, `Tool ...`, `Resultado ...`) y trunca lo muy largo.
        """
        lineas: list[str] = []
        for ev in self.historial():
            tipo = ev.get("tipo")
            if tipo == "user":
                lineas.append(f"Usuario: {_recorta(ev.get('content', ''), max_chars_por_registro)}")
            elif tipo == "assistant":
                contenido = ev.get("content")
                if contenido:
                    lineas.append(f"DM: {_recorta(contenido, max_chars_por_registro)}")
            elif tipo == "tool_call":
                nombre = ev.get("nombre_api", "?")
                args = ev.get("argumentos", {})
                lineas.append(f"Tool {nombre}: {_recorta(str(args), max_chars_por_registro)}")
            elif tipo == "tool_result":
                nombre = ev.get("nombre_api", "?")
                res = ev.get("resultado", {})
                lineas.append(f"Resultado {nombre}: {_recorta(str(res), max_chars_por_registro)}")
        return "\n".join(lineas)
