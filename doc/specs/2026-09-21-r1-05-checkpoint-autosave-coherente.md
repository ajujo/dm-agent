# SPEC R1-05 — Checkpoint y autosave coherente (C2-LITE)

> # ⚠ STATUS: HISTORICAL / NON-NORMATIVE
>
> **Este documento NO es autoridad normativa.** Es la SPEC v9 conservada como **rationale e
> historia**. Conserva: rationale de diseño, evolución, decisiones intermedias y trazabilidad
> histórica. **No** debe usarse para resolver decisiones semánticas ni para completar huecos.
>
> **Autoridad normativa vigente:**
> `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (KERNEL NORMATIVO R1-05, APPROVED / CANONICAL).
>
> **En caso de discrepancia entre este documento y el kernel: MANDA EL KERNEL.**
>
> **Prohibido** usar esta SPEC histórica para completar huecos del kernel. Si el kernel no cubre
> una decisión semántica, se corrige el kernel, no se rellena desde aquí. **No** se intenta
> «sincronizar» ambos documentos: este quedó congelado como registro histórico en el momento de la
> promoción del kernel.

- **Ticket:** R1-05 (BACKLOG R1), R1.5 (PLAN_FASES)
- **Depende de:** R1-01 ✅, R1-02 ✅, R1-03 ✅, R1-04 ✅, R0-03 ✅, R0-04 ✅
- **Estado:** **v9 — SPEC normativa corregida (Corrección 8: SF-1..SF-4, orden de construcción,
  frontera de sesión y residuo R1-05-104 con discriminador durable).** (*Estado histórico tal como
  quedó en el momento de su aprobación para planificación; **superado** por el KERNEL NORMATIVO
  R1-05 APPROVED / CANONICAL, que es hoy la única autoridad. Ver banner al inicio.*)
  Arquitectura **CONGELADA** en **C2-LITE** por
  `.scratch/r1-05-recon/VERIFICACION-MICRO-CLOSURE-D20-R1-05.md` §9-§10 (`APPROVE FOR SPEC`, 0
  Critical / 0 Moderate) sobre la base normativa **D14 + D15 + D16 + D17 + D18 + D19 + D20**.
  **Esta SPEC es autocontenida:** un lector puede implementar R1-05 sin leer D14-D20. Esos
  documentos son **trazabilidad histórica** (§26), no requisitos.
- **Núcleo normativo (K1-K6) — una sola autoridad por concepto.** La Corrección 3 reorganiza la
  SPEC para que **cada concepto tenga exactamente una sección canónica**; ninguna otra sección la
  **redefine**, sólo la **referencia** (§0.1). Es lo que impide la clase de regresión que produjo
  la Corrección 2 (definiciones normativas distribuidas):

  | kernel | tema | sección **canónica** |
  |---|---|---|
  | **K1** | modelos durables (`M`, `U`, `Operacion`, `Suboperacion`, pruebas, sobre de replay serializado, frontier structs) | **§7** |
  | **K2** | ciclo de vida de la unidad | **§9.11** (+ §9.1 tabla de clases) |
  | **K3** | propiedad de efecto / prueba / replay | **§15** |
  | **K4** | fronteras (sesión, eventos, narrativa) | **§7.2.4** |
  | **K5** | clasificación → acción de recuperación | **§9.3** |
  | **K6** | variaciones por tipo de unidad | **§9.12** |

- **Corrección 7:** aplicada sobre la v7 a partir de la verificación SD de Sol
  (`.scratch/r1-05-recon/VERIFICACION-SOL-SD-SPEC-V7-R1-05.md`, findings SE-1..SE-7) y su adjudicación
  (`.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-7-R1-05.md`). Alinea **schema ↔ productores ↔
  `validar_U` ↔ ciclo de vida ↔ recuperación** sobre los estados **que ya existían**: borra el espejo
  de prueba `U.prueba_create` (SE-1), fija **un** productor normativo de suboperación discriminado
  por efecto (SE-2), retira el estado productivo `"APPEND"` (SE-3), publica `APPLIED` **y** la
  frontera objetivo en **una** escritura atómica (SE-4), distingue las **dos familias** de frontera
  objetivo (SE-5), fija **precedencia** —no preferencia— entre replay y aborto limpio (SE-6) y hace
  que la reconciliación **sólo** mute `S`/`N` por el replay de los efectos originales (SE-7).
  **No** cambió arquitectura: C2-LITE y D14-D20 siguen congeladas. Adjudicación y simulación de la
  ronda en `.scratch/r1-05-recon/` (ADJUDICACION/VERIFICACION/SIMULACION-SE), **no** en el cuerpo
  normativo.
- **Corrección 8:** aplicada sobre la v8 a partir de la verificación SE de Sol
  (`.scratch/r1-05-recon/VERIFICACION-SOL-SE-SPEC-V8-R1-05.md`, findings SF-1..SF-4) y su adjudicación
  (`.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-8-R1-05.md`). Ronda **quirúrgica**: reordena
  la construcción para que la **identidad** (`op_id`/`subop_id`) se derive **antes** de sellar el
  `replay_envelope` (SF-1), estrecha la regla de frontera para **no** universalizar
  `byte_offset == len(cabecera)` (SF-2), **reencuadra** el residuo de R1-05-104 con un
  **discriminador durable** (`replay_envelope.modo_replay`) que distingue el residuo **deliberado**
  de la **corrupción** (SF-3) y corrige el guard G-37 para distinguir el **origen** de la mutación
  (SF-4). **No** cambió arquitectura: C2-LITE y D14-D20 siguen congeladas; R1-05-103/104
  **preservados**. Adjudicación, verificación y simulación de la ronda en `.scratch/r1-05-recon/`
  (ADJUDICACION/VERIFICACION/**SIMULACION-SF2**-SPEC-V9), **no** en el cuerpo normativo.
- **Corrección 4:** aplicada sobre la v4 a partir de la verificación dirigida de Sol
  (`.scratch/r1-05-recon/VERIFICACION-DIRIGIDA-SPEC-V4-R1-05.md`, findings DV-1..DV-8) y su
  adjudicación (`.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-4-R1-05.md`). **Elimina las
  cláusulas activas que contradecían K1-K6** (DV-4 borra «toda subop es `EVENT_BACKED`»; DV-7
  borra la apertura de `CONTROL_CIERRE` para reconciliar; DV-1 elimina el contador persistido de
  ordinales), **cierra las ventanas de crash** (DV-1), **fija la existencia de cada frontera por
  tipo×fase** (DV-2), **da dueño serializado al sobre** (DV-3), **prohíbe la duplicación de prueba
  padre/hijo** (DV-5), **elimina el efecto «opcional» tras INTENT** (DV-6) y **corrige el alcance de
  K3** (DV-8). **No** cambió arquitectura: C2-LITE y D14-D20 siguen congeladas (§26.8).
- **Corrección 3:** aplicada sobre la v3 a partir del `SPEC-REVIEW` 3
  (`.scratch/r1-05-recon/VERIFICACION-SPEC-REVIEW-3-R1-05.md`, findings ST-1..ST-11) y su
  adjudicación (`.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-3-R1-05.md`). Los **11** findings
  están **cerrados** y trazados uno a uno en §26.7. Consolidación: se sustituyen las definiciones
  duplicadas por referencias y se **borra** el mecanismo circular de reconciliación (§16.5). La SPEC
  pasa de **4291** a **4453** líneas: el aumento (+162) es el coste de los seis kernels K1-K6, del
  `SessionFrontier`, de la matriz de autoridad por familia, de la matriz única de K3 y de §26.7, y se
  compensa borrando las tablas históricas de §26.1-§26.6 (movidas a `.scratch/`) y el texto de
  revocación duplicado. **No** se cambió arquitectura: C2-LITE y D14-D20 siguen congeladas (§26.6.3).
- **Corrección 2:** aplicada sobre la v2 a partir del `SPEC-REVIEW` 2
  (`.scratch/r1-05-recon/VERIFICACION-SPEC-REVIEW-2-R1-05.md`, findings PB-1..PB-17) y su
  adjudicación (`.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-2-R1-05.md`). Los **17** findings
  están **cerrados** y trazados uno a uno en §26.6. **No** se cambió arquitectura: C2-LITE y D14-D20
  siguen congeladas (§26.6.3).
- **Corrección 1:** aplicada sobre la v1 a partir del `SPEC-REVIEW` adversarial
  (`.scratch/r1-05-recon/SPEC-REVIEW-SOL-RAW-findings.md`, 18 findings) y su adjudicación
  (`.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-1-R1-05.md`). Los **18** findings están
  **cerrados** y trazados uno a uno en §26.5.
- **Numeración de cláusulas:** las cláusulas normativas van de **R1-05-1** a **R1-05-166**, con
  **sufijos `-bis`/`-ter`** para refinamientos de una cláusula existente (p. ej. `R1-05-13bis`,
  `R1-05-7ter`); no hay ids duplicados ni referencias colgantes. §26.5.1 y §26.7.1 listan
  las que las correcciones introdujeron o reescribieron, y §26.5.2/§26.7.2 las que quedaron
  **revocadas**.
- **HEAD de partida:** `89228a9` (`main`), suite `2035 passed`.
- **ADRs implicados:** ADR-0006 (mutación validada + evento coherente) — se **cita** y se **respeta**:
  `R0-03` no cambia una línea de su protocolo. ADR-0008 (contenedor `Campaña`) — **no** se
  extiende. No se crea ADR nuevo: las decisiones de R1-05 son de **protocolo de unidad**, no de
  patrón global, y el roadmap las sitúa dentro de R1.
- **Frontera:** R1-05 **NO** migra storage real, **NO** recupera de verdad un cierre abrupto de
  producto y **NO** implementa UX. Eso es **R1-06** (§4.2, §23). El PLAN es el siguiente artefacto
  y **no se ha escrito**.

---

## 0. Cómo leer esta SPEC

Toda afirmación con carga lleva `fichero:línea`, reverificada contra el árbol en `89228a9`. Las
cláusulas normativas se numeran `R1-05-n` y se agrupan por sección. Los **hechos del árbol** van en
tablas con la forma «hecho → evidencia → consecuencia».

Las siglas del protocolo, fijadas aquí y usadas en todo el documento:

| sigla | significado |
|---|---|
| `M` | `storage/campañas/<c>/estado_partida.json` — el **manifest/checkpoint** |
| `U` | `storage/campañas/<c>/turno_pendiente.json` — el **coordinador de unidad** |
| `P` | `storage/campañas/<c>/transicion_pendiente.json` — el pendiente de **R0-03** |
| `E` | `storage/campañas/<c>/eventos.jsonl` — el log de eventos |
| `S` | `storage/sesiones/<sid>.jsonl` — la sesión autoritativa |
| `N` | `storage/campañas/<c>/narrativa/entradas.jsonl` — el stream narrativo |

### 0.1 Núcleo normativo — K1..K6 (una sola autoridad por concepto)

> **R1-05-148 (regla de autoridad única).** Cada uno de los seis temas siguientes tiene **una**
> sección **canónica**; ninguna otra sección **redefine** sus reglas, sólo las **referencia**. Si
> dos secciones parecen decir cosas distintas sobre el mismo tema, **manda la canónica** y la otra
> es un **defecto** a corregir (nunca dos definiciones vigentes del mismo hecho).

| kernel | tema | sección **canónica** | qué posee (y qué **no** se repite fuera) |
|---|---|---|---|
| **K1** | **Modelos durables** | **§7** (`7.1` `7.1.1` `7.2` `7.2.1` `7.2.2` `7.2.3` `7.2.4` `7.3` `7.4`) | `EstadoPartida` v2, `TurnoPendiente` v1, `Operacion`, `Suboperacion`, `PruebaManifest`, `PruebaAppend`, `PruebaCreate`, el **sobre de replay serializado** (`replay_envelope`, con su dueño único por efecto), `sesion_predecesora_frontier` / `sesion_objetivo_frontier` (dueño serializado de cada frontera) y los *frontier structs*. Por campo: tipo, req/opt, ausente vs `null`, fase legal, dueño, cuándo se sella, mutable/inmutable, propósito de recuperación. **Una `Suboperacion` es UN efecto de las TRES clases** (`EVENT_BACKED`/`APPEND_BACKED`/`CREATE_BACKED`), y hay **camino normativo** para las tres (§7.4 R1-05-159bis) |
| **K2** | **Ciclo de vida de la unidad** | **§9.11** (+ §9.1 tabla de clases) | la **única** máquina `BEGIN → OPEN → RECONCILE/COMPLETE OPERATIONS → PREPARE → PREPARED → PREDECESSOR → COMMIT → TARGET → CLEANUP`, con `INVALID`/`RECOVERY_REQUIRED` fuera del camino feliz; vale para **las cinco** clases. Las diferencias por tipo viven en **K6**, no en cinco máquinas copiadas |
| **K3** | **Propiedad de efecto / prueba / replay** | **§15** (+ §7.2.3 y §7.4 para la **forma** del sobre y del campo) | la **única** matriz `EVENT_BACKED` / `APPEND_BACKED` / `CREATE_BACKED` (dueño, dato pre-efecto, `APPLIED`, `NOT_APPLIED`, `UNDECIDABLE`, payload de replay, binding, acción de retry). **Cada efecto durable perteneciente a una operación tiene exactamente un dueño de prueba** (`Operacion`/`Suboperacion`); nunca se duplica entre `Operacion` y `Suboperacion`; el contenedor **agrupa**, no duplica evidencia. El **commit final es el único efecto de nivel de coordinador** y su dueño es `U` (DV-8) |
| **K4** | **Fronteras** | **§7.2.4** | `SessionFrontier`; frontera del **predecesor**; frontera **objetivo**; **existencia de cada frontera por `tipo_unidad` × fase** (R1-05-150bis, DV-2); unidad física; **ausencia por stream**; cobertura contigua; cola ajena; reconstrucción de contexto. `longitud_fisica` es **su** primitiva. Ninguna otra sección repite una fórmula de frontera |
| **K5** | **Clasificación → acción de recuperación** | **§9.3** | la tabla **única** que separa **clasificación** (`APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`) de **acción**. `NOT_APPLIED` tiene **un** significado: «el efecto no ocurrió». La recuperación **RE-ADJUDICA siempre antes** de ejecutar el sobre (`RECUPERAR_EFECTO`), el `PREPARE` exige **todos** los efectos `APPLIED`, y `aborto_limpio_permitido(U)` es un predicado **cerrado y observable** |
| **K6** | **Variaciones por tipo de unidad** | **§9.12** | las diferencias `NORMAL`/`TOOL`/`CONTROL_NUEVA`/`CONTROL_CIERRE`/`CONTROL_BOOTSTRAP`: roles de sesión, predecesor, target, **existencia de cada `SessionFrontier` por tipo × fase** (R1-05-150bis), operaciones obligatorias, `M` ausente en bootstrap. El resto **referencia** K6 |

**Cómo se usa:** al leer cualquier sección fuera de una canónica, si aparece una **regla** de K1-K6
allí, trátala como **referencia** a la canónica y verifícala contra ella; si **diverge**, la
canónica manda. Los guards G-* y los criterios C-* apuntan a la canónica, no a la copia.

---

## 1. Contexto

### 1.1 Qué hay hoy (probado, no recordado)

`EstadoPartida` v1 existe, tiene ocho campos y **no tiene puerta de versión**:

```
src/dm_agent/esquemas/estado.py:29-36
    id: CadenaNoVacia
    campaña_id: CadenaNoVacia
    personaje_activo_id: CadenaNoVacia | None = None
    fase_actual: FaseActual = FaseActual.EXPLORACION
    escena_actual: str = ""
    turno: int = Field(ge=0, default=0)
    sesion_id: str | None = None
    version_schema: int = 1
```

`extra="forbid"` (`estado.py:27`) y **ningún validador** que compare `version_schema`. El espejo
correcto existe en el contenedor vecino:

```
src/dm_agent/esquemas/campana.py:112-127   (@model_validator(mode="after"))
    if self.version_schema != VERSION_ESQUEMA_CAMPAÑA:
        raise ValueError("... se requiere una migración antes de leer la campaña ...")
```

| hecho | evidencia | consecuencia |
|---|---|---|
| `estado_partida.json` **no existe** en ningún storage real | `find storage -name estado_partida.json \| wc -l` → `0` | la migración v1→v2 no tiene datos reales que migrar; su fixture es sintética (§16.4) |
| Las cuatro campañas reales tienen `combates/`, `eventos.jsonl`, `fichas/`, `narrativa/` y **cero** `estado_partida.json` | `ls storage/campañas/*/` | el estado de dominio **precede** al manifest: un bootstrap que lo ignore fabrica un CLEAN falso |
| `storage/sesiones/` es un directorio **único y compartido** | `bucle.py:181-182` (`_dir_sesiones` = `_raiz_storage(...) / "sesiones"`) | no hay ruta bajo `campañas/<c>/` que atribuya una sesión a una campaña: la **única** evidencia de pertenencia es la cabecera de apertura |
| 29 sesiones reales, **18** con primera línea `user`, **8** con `tool_call` y **3 vacías** | `for f in storage/sesiones/*.jsonl; do head -1 …; done` | una sesión histórica **sin cabecera** (o vacía, o corrupta) es un estado real, no una hipótesis |
| `storage/personajes/` existe **vacío** y ningún módulo escribe ahí | `ls -la storage/personajes/` → vacío; `grep -rn "personajes/" src/` → sin escritor | no entra en el inventario autoritativo de §12 |
| `scripts/migraciones/` **no existe** | `ls scripts/migraciones` → *No such file or directory* | R1-05 lo crea para `001_estado_partida_v1_a_v2.py` |
| `jsonschema` **no** está instalado ni como dependencia | `pyproject.toml:22-27` (pyyaml, httpx, pydantic, rich); `importlib.util.find_spec("jsonschema") is None` | el validador de schema de FASE 0 se decide en §20.4 |
| `RegistroHerramientas.dispatch` **no valida argumentos** | `registro.py:113-120` (`disponible` → `ejecutar`); `dispatch_api` delega (`:122-125`) | hoy un argumento inválido se descubre **después** del efecto (§20.4) |
| `Herramienta` es un `Protocol` de seis miembros, sin capacidad | `herramientas/base.py:29-38` | la capacidad `INTERNAL` (§11.4) se añade con default `PUBLIC` sin romper ninguna tool |
| `mutaciones.py` admite `transiciones=None` como estado **soportado** | `nucleo/mutaciones.py:16-24` (docstring), `:313`, `:395` | es la única vía de escritura de estado **sin** `P`; §19.6 la cierra en producción |
| `escena.transicionar` sólo apenda narrativa | `herramientas/escena.py:558-567` (`crear_entrada(...)` → `registrar_entrada`) | no escribe `M`, no emite evento: su efecto necesita prueba propia (§13.3) |
| `Sesion._append` y `registrar_entrada` **no hacen `fsync`** | `persistencia/sesion.py:362-368`; `memoria/narrativa.py:59-71` | sus fronteras no serían medibles sin endurecerlos (§18.3) |
| `Sesion.crear` **reabre** en colisión | `persistencia/sesion.py:225-231` (`except FileExistsError: … return cls(ruta)`) | prohibido para la sesión del bootstrap (§12.6) |
| `_id_por_defecto()` tiene resolución de **segundos** | `persistencia/sesion.py:42-44` | el id no puede ser la identidad de una creación transaccional |
| `eventos.jsonl` se lee de forma **tolerante** | `estado/eventos.py:71-93` omite líneas ilegibles y vacías | el lector tolerante **no puede** decidir CLEAN (§14.3) |
| Todas las escrituras autoritativas de estado pasan por el conmutador | `estado/transicion.py:336-370` (`guardar_ficha`), `:371-444` (`guardar_estado`), `:465-560` (`guardar_combate`, `guardar_entidad`) vía `nucleo/mutaciones.py` | hay **un** punto donde enganchar el preflight y el INTENT previo (§9.4, §11.5) |

### 1.2 El defecto que R1-05 cierra

Hoy, tras un turno:

1. `S` crece **sin** `fsync` (`sesion.py:365-367`).
2. `N` crece **sin** `fsync` (`narrativa.py:61-67`).
3. `E` crece con `fsync` **de fichero** pero sin `fsync` de directorio (`io.py:46-57`).
4. **Nadie** escribe `M`: no hay manifest, luego no hay «último punto confirmado».
5. Si el proceso muere, `S` tiene un `user` sin `assistant`, `E` puede tener un evento y `N` una
   entrada, y **ningún** artefacto declara qué está confirmado.

El resultado medible: no existe un punto jugable al que reanudar, y no hay forma determinista de
decir si un efecto a medias se aplicó. R1-05 introduce el **manifest** (`M`) y el **coordinador de
unidad** (`U`) que hacen que esa pregunta tenga respuesta **sin reloj, sin `mtime` y sin
heurística**.

---

## 2. Objetivo

- **O-1** Definir `estado_partida.json` como **manifest/checkpoint**: el último punto jugable
  **confirmado**, con **sólo** punteros, fronteras e identidades (§7.1).
- **O-2** Definir `turno_pendiente.json` como el **coordinador de unidad** durable, de
  cardinalidad máxima 1 por campaña, con contrato negativo explícito (§7.2).
- **O-3** Fijar el **protocolo de unidad** (BEGIN → operaciones → COMMIT), con identidad
  transaccional propia y sin colisión con unidades administrativas (§9, §13).
- **O-4** Dar a **toda** escritura con efecto una **prueba durable** que la clasifique tras un
  crash como `APPLIED` / `NOT_APPLIED` / `UNDECIDABLE`, sin re-ejecutar lo aplicado (§15).
- **O-5** Hacer del **commit** una operación **exactamente-una-vez observable**: reintentar no
  repite efectos, no duplica eventos y no vuelve a incrementar `turno` (§13.6).
- **O-6** Impedir que un fallo de validación puramente decidible produzca **una sola escritura**
  (FASE 0, §11.3).
- **O-7** Cerrar la vía productiva que hoy muta estado fuera del contexto transaccional
  (`transiciones=None`, §19.6).
- **O-8** Versionar `EstadoPartida` a v2 con puerta estricta, primitiva de migración **fail-closed**
  y resultado honesto: `null` = DESCONOCIDO (§16).

---

## 3. Alcance

1. `EstadoPartida` **v2**: ocho campos de v1 con semántica ajustada + cuatro fronteras
   (`sesion_id`, `sesion_bytes_confirmados`, `evento_confirmado_id`,
   `narrativa_bytes_confirmados`) + puerta `version_schema == 2` (§16.1).
2. `turno_pendiente.json` v1 y su módulo dueño (§7.2, §20).
3. El **escritor normativo** `turno.confirmar` como tool `INTERNAL` del registro, invocada
   **programáticamente** por el coordinador y encauzada por el conmutador (§13.1, §20.2).
4. El **preflight semántico** en dos capas: coordinador (§13.2) y `GestorTransiciones` (§9.4).
5. Las **cinco clases de unidad**: `NORMAL`, `TOOL`, `CONTROL_NUEVA`, `CONTROL_CIERRE`,
   `CONTROL_BOOTSTRAP` (§10.1).
6. FASE 0 de validación pura en los puntos de entrada externos (§11.3).
7. El **bootstrap** del primer manifest, con predicado de storage nuevo (§12).
8. El **validador de argumentos** de FASE 0, con el dialecto real del árbol (§20.4).
9. La **migración** `001_estado_partida_v1_a_v2.py` y su fixture (§16.4).
10. Endurecimiento de `fsync` en `Sesion._append` y `registrar_entrada`, y las primitivas de
    durabilidad del pendiente (§18.3).
11. Un **guard** contra el camino directo (`transiciones=None`) en producción (§19.6).
12. Las **matrices de crash** (§22) como contrato de tests (§24).

---

## 4. No-alcance

### 4.1 Fuera por diseño

1. **Ningún `checkpoint.json`.** El ejemplo de `docs/ARQUITECTURA.md:354` («`estado_partida.json` +
   `checkpoint.json`) queda **revocado** aquí, y la resolución se documenta explícitamente: el
   objetivo-list de `ARQUITECTURA.md` es un **esquema aspiracional** y su propia nota lo dice —
   «Los nombres exactos pueden ajustarse en los specs de cada fase»
   (`docs/ARQUITECTURA.md:372-373`). R1-05 **es** el spec de la fase que ajusta el nombre. Se
   crea **un** manifest, no dos ficheros de checkpoint.
2. **Ningún capítulo materializado.** R1-05 escribe `turno + escena + fase + sesión` (+ campaña y
   aventura **por referencia**). El modelo estructurado de capítulo es **R2** (§23.3).
3. **Ninguna migración de storage real.** R1-05 entrega el **esquema**, la **primitiva** y el
   **veredicto fail-closed**; migrar las cuatro campañas reales es **R1-06** (§23.2).
4. **Ninguna recuperación de producto.** R1-05 entrega el **dato** (qué está confirmado) y la
   **política** (qué hacer ante ambigüedad: fail-closed). La experiencia de reanudar tras un cierre
   abrupto real es **R1-06** (§4.2). R1-05 **sí** entrega, como **primitiva invocable**, la
   reconciliación **de su propia evidencia** (§16.5): la reconciliación de un `M` **legado** (v1
   migrado con fronteras `null`) es **R1-06**, y R1-05 la **rechaza** (`RECHAZADO(legado)`) sin
   fabricar `S`/`E`/`N`. La **política** y la **UX** que deciden invocarla son R1-06, y **el
   arranque de R1-05 nunca la invoca** (§16.5 R1-05-114).
5. **Ninguna UX interactiva.** Menús, `--campaña` en caliente y cualquier flujo de selección son
   **R9** (`docs/BACKLOG.md:411`).
6. **Ninguna tool nueva visible al LLM** salvo las que ya existen. `turno.confirmar` es `INTERNAL`
   (§11.4).
7. **Ningún cambio a `config/proyecto.json`, a `Campaña` v1 ni a la precedencia de R1-04.**
8. **Ninguna concurrencia multi-proceso.** El modelo de fallo es **S1** (`estado/transicion.py:31-33`):
   monoproceso, sin tolerancia a pérdida de alimentación (§17.3).
9. **No se re-ancla** `tests/_regreso/linea_base.jsonl` (R0-04, §25.4).

### 4.2 Frontera R1-05 / R1-06 — declarada en una tabla

| entrega | R1-05 | R1-06 |
|---|---|---|
| Esquema `EstadoPartida` v2 + puerta de versión | **sí** | consume |
| Primitiva de migración v1→v2 (idempotente, con backup) | **sí** (§16.4) | la **ejecuta** sobre storage real |
| Migrador sobre `storage/` real | **no** | **sí** |
| `U` + protocolo de unidad + commit exactly-once | **sí** | consume |
| **Reconciliación** de **evidencia de R1-05** (`reconciliar_unidad_existente(U)` — **procedimiento de recuperación**, sin evento propio) | **sí**: **procedimiento** invocable, con su comando y sus tests (§16.5); **no** la llama nunca el arranque; **rechaza** el caso legado; devuelve la unidad al ciclo K2 normal y **no** genera commit ni evento alternativos | la **invoca** desde su política/UX y decide **cuándo** |
| **Reconciliación histórica/legada** (un `M` v1 migrado con fronteras `null`, storage sin prueba) | **no** — `RECHAZADO(legado)` | **sí** |
| **Política** de reconciliación (cuándo, con qué aviso, con qué UX) | **no** | **sí** |
| Reconciliación **automática/implícita** de un `M` migrado en el arranque | **no** (el arranque nunca reconcilia: `RECOVERY_REQUIRED`) | **sí** (política + comando) |
| Bootstrap automático del primer manifest en storage **demostrablemente nuevo** | **sí** | consume |
| Bootstrap de storage **legado** | **no** — `BOOTSTRAP_DELEGADO_A_R1_06` | **sí** |
| Retirada del fallback histórico `Sesion.ultima` | **no** — se conserva, declarado sin autoridad | **sí** |
| UX de reanudación | **no** | **sí** |

---

## 5. Autoridades y precondiciones

### 5.1 Orden de autoridad

El de `docs/BACKLOG.md:1-4`, aplicado a este ticket:

| # | fuente | qué dice de R1-05 |
|---|---|---|
| 1 | `docs/VISION.md`, `docs/decisiones/D-VISION-*` | continuidad de campaña como promesa de producto (D-VISION-05) |
| 2 | `docs/PLAN_FASES.md:186-187` | «**R1.5 [AUTO][RIESGO]** Checkpoint coherente de turno, escena, mecánica, capítulo y sesión; autosave continuo.» |
| 3 | `docs/BACKLOG.md:220` | «R1-05 · Checkpoint/autosave coherente · Turno+escena+mecánica+capítulo+sesión recuperables · dep. R1-02 · AUTO+RIESGO · P0» |
| 4 | `docs/PLAN_FASES.md:190-192` | «**R1.6** Recuperación tras cierre abrupto y migración del storage existente con backup» — la frontera de §4.2 |
| 5 | `docs/ARQUITECTURA.md:354,372-373` | objetivo-list del storage, **ajustable** por el spec de cada fase |
| 6 | `AGENTS.md` §8, §10, §12, §16, §17 | regla de oro de `EstadoPartida`, migraciones idempotentes, deps justificadas, backups, logs |
| 7 | decisiones D14-D20 (`.scratch/r1-05-recon/`) | **trazabilidad** de la arquitectura congelada (§26); no son requisito de lectura |
| 8 | el árbol en `89228a9` | zanja cualquier discrepancia |

### 5.2 Reconciliación de la redacción antigua del roadmap

`PLAN_FASES.md:186-187` y `BACKLOG.md:220` dicen «turno, escena, mecánica, **capítulo** y
sesión». El árbol **no tiene** capítulo: no existe `Capítulo`, ni `capitulo_id`, ni
`guion_estructurado.json` (la búsqueda por AST de `src/` no encuentra ningún modelo de capítulo, y
`docs/PLAN_FASES.md:207-209` sitúa «esquemas versionados para guión, **capítulos**, escenas,
timeline» en **R2.1**). La reconciliación **normativa** es:

> **R1-05-3.** R1-05 persiste `turno + escena + fase + sesión`, más `campaña_id` y `personaje_activo_id`,
> y referencia la **aventura** por identidad (pertenece a la campaña, §11.3). **No** materializa
> capítulo. La parte «capítulo» de la redacción del roadmap se satisface en **R2** mediante
> **evolución versionada** del manifest (el campo llega con `version_schema = 3` y su migrador),
> no por adelantarlo aquí.

La rotura parcial que esto **no** oculta: hasta R2, «capítulo recuperable» **no** está cubierto. Se
declara como límite operativo, no como deuda silenciosa.

### 5.3 Precondiciones que el PLAN debe re-verificar

1. **V-1:** `git rev-parse HEAD` == `89228a9` (o el HEAD del plan) y `pytest` == `2035 passed`.
2. **V-2:** `find storage -name estado_partida.json` → `0` antes de escribir la fixture v1.
3. **V-3:** `import jsonschema` falla **en el HEAD del plan** (§20.4 depende de esto).
4. **V-4:** el inventario AST de keywords de §20.4 se re-mide; un keyword nuevo obliga a ampliar el validador (§20.4 R1-05-130).
5. **V-5:** `storage/sesiones/` sigue teniendo sesiones con primera línea `user` y ficheros de 0
   bytes (§12.4 depende de que el caso sea real).

---

## 6. Terminología

| término | definición normativa en R1-05 |
|---|---|
| **unidad** | el intervalo durable entre un BEGIN y su COMMIT/aborto. Es la **unidad de atomicidad** y la **unidad de autosave**. |
| **operación** | un efecto de una unidad con identidad propia (`op_id`) y un plan de prueba. Una unidad tiene 0..N operaciones. |
| **suboperación** | una transición de dominio **dentro** de una operación, con `subop_id` y `subop_seq` propios. Una operación tiene 0..N suboperaciones. |
| **prueba** | el dato durable, persistido **antes** del efecto, que permite clasificarlo tras un crash. Tres clases: `EVENT_BACKED`, `APPEND_BACKED`, `CREATE_BACKED` (§15.1). Su forma serializada es **una**: `EfectoPersistido.prueba`, con la unión discriminada `PruebaEvento`/`PruebaAppend`/`PruebaCreate` (§7.3.1). |
| **efecto durable** | la unidad de propiedad de R1-05: **un** `EfectoPersistido` → **un** dueño (`Operacion.efecto` o `Suboperacion.efecto`) → **una** prueba. El commit final es el único efecto de nivel de **unidad** y su dueño es `U` (§15.1). |
| **frontera** | la longitud física (bytes) o el último `id` de un artefacto append-only, **medidos tras `fsync`**. |
| **confirmado** | un artefacto (o un prefijo suyo) está declarado en `M` como parte del último punto jugable. |
| **UNKNOWN** | `null` en una frontera de `M`: el dato **no se conoce**. Distinto de `0`, que es «vacío demostrado». |
| **manifiesto / checkpoint** | `M`. Un solo artefacto. **No** hay `checkpoint.json`. |
| **unidad externa** | la que abre un punto de entrada del borde (§10.1, tabla de entradas). |
| **JOIN** | la operación interna que pertenece a la unidad ya abierta y **no** abre nada (§10.4). |
| **CLASE-A / CLASE-B (unidad)** | la **partición discriminada** de toda unidad durable según el estado de `commit_event`: `CLASE-A` ⇔ `commit_event` **estrictamente ausente** (unidad no entró en preparación); `CLASE-B` ⇔ `commit_event` **presente**. Es una propiedad de la **unidad**, no una fase: no se nombra `PREPARED` como estado global (§7.2, §12.8, §13.2.1). |
| **OPEN** | el **nombre de la versión serializada** de `U` que **omite** las tres claves `commit_event*` (§7.2, R1-05-4); su clase de unidad es `CLASE-A`. `OPEN` es implementable: existe **toda** unidad que crashea antes de `PREPARAR_COMMIT`, **incluidas** `NORMAL`, `TOOL`, `CONTROL_NUEVA` y `CONTROL_CIERRE` (§9.11). |
| **CLASE-A / CLASE-B (storage)** | la partición de §12.4 (`A` demostrablemente vacío / `B` legado). **Nunca** se abrevia a «clase A» sin el calificador «storage»; «clase A» a secas en §12 significa storage. |
| **commit** | la transición que materializa `M` y apenda el evento canónico, **una vez** por unidad (§13). |
| **PREDECESSOR / TARGET / INVALID** | clasificación del estado durable antes de despachar el commit (§13.2). |
| **fail-closed** | ante ambigüedad, se detiene con `RECOVERY_REQUIRED` y **cero** escrituras. Nunca se adivina. |

---

## 7. Modelo de datos

### 7.1 `estado_partida.json` (`M`) — `EstadoPartida` v2

`M` **es** el manifest/checkpoint. Su contrato negativo es el de v1 ampliado: **no modela el
mundo**. No guarda HP, XP, inventario, condiciones, enemigos, ficha, combate ni entidades. Guarda
**punteros, fronteras e identidades** del último punto confirmado.

> **R1-05-5.** `M` es el **único** manifest. **Prohibido** crear `checkpoint.json` o cualquier
»). La duplicación de `M` en dos artefactos está prohibida
> por diseño, porque introduce dos verdades del mismo hecho y con ellas la pregunta «cuál manda».

| campo | tipo | req | default | significado | escritor |
|---|---|---|---|---|---|
| `id` | `CadenaNoVacia` | sí | — | identidad del manifest | primer COMMIT (§12.5) |
| `campaña_id` | `CadenaNoVacia` | sí | — | pertenencia; == directorio | COMMIT |
| `personaje_activo_id` | `CadenaNoVacia \| None` | no | `None` | eje vivo; **sink** derivado (§13.4) | COMMIT |
| `fase_actual` | `FaseActual` | no | `EXPLORACION` | estado para el **siguiente** input, no historia (§13.5) | COMMIT |
| `escena_actual` | `str` | no | `""` | destino de la **última** suboperación `APPLIED` de escena por ordinal (§13.3) | COMMIT |
| `turno` | `int ≥ 0` | no | `0` | nº de turnos **conversacionales** confirmados (§9.5) | COMMIT de `NORMAL` |
| `sesion_id` | `str \| None` | **sí** | — | **autoridad de sesión** (§14.4) | COMMIT |
| `sesion_bytes_confirmados` | `int ≥ 0 \| None` | **sí** | — | frontera confirmada de `S`; `null` = UNKNOWN | COMMIT |
| `evento_confirmado_id` | `str \| None` | **sí** | — | último `id` **físico** de `E` confirmado | COMMIT |
| `narrativa_bytes_confirmados` | `int ≥ 0 \| None` | **sí** | — | frontera confirmada de `N`; `null` = UNKNOWN | COMMIT |
| `version_schema` | `int` | no | `2` | puerta estricta (§16.2) | — |

**Retirados respecto al diseño previo (trazabilidad §26):** `evento_anterior_id` (no se puede
sostener un invariante de adyacencia física en un log donde un tercero puede apendar, y la
identidad de unidad no lo necesita) y `confirmado_en` (diagnóstico puro, recuperable de
`Evento.timestamp`). **Sin bandera sucia**: «hay una unidad abierta» se **deriva** de la existencia
de `U` (§14.2).

**Auditoría de campos (§7.1, Correción 1).** El manifest **no** gana campos en R1-05: la única
adición de la corrección (la prueba de predecesor) vive en `U`, no en `M` (§7.2). Consecuencias
normativas:

- `sesion_id` y las **tres** fronteras son **obligatorias** (req = sí): no existe payload v2 válido
  sin ellas. `null` es un **valor** y significa UNKNOWN, no ausencia (§7.2 R1-05-4).
- `sesion_id == None` con las tres fronteras presentes es un payload **válido** de v2: significa
  «no hay sesión autoritativa todavía», y **sólo** es alcanzable en un `M` **legado/migrado**
  (§16.4) o en un bootstrap abortado **antes** de crear la sesión (§12.11). **Nunca** lo produce un
  COMMIT de una unidad aplicada: §12.11 exige que el COMMIT del bootstrap con sesión `APPLIED`
  declare el `sesion_id` **planificado** y su frontera **medida**.
- La **huella del predecesor** (`M` en el momento del BEGIN) **no** se añade a `M`: se persiste en
  `U` (§7.1.1). Añadirla a `M` sería auto-referencia sin lector.

> **R1-05-6 (`null` ≠ `0`).** `null` significa **DESCONOCIDO**. `0` significa **vacío confirmado**.
> Son valores distintos y **ninguno** de los dos es un valor por defecto admitido en el camino
> productivo: `M` v2 escrito por el COMMIT escribe **siempre** un entero medido (`0` sólo si el
> artefacto no existe o está vacío). `null` **sólo** puede venir del migrador v1→v2 (§16.4).

### 7.1.1 `PruebaManifest` — la prueba de predecesor (nueva, Corrección 1)

> **R1-05-1.** `U` persiste, **en el BEGIN y antes de cualquier efecto**, la **prueba de
> predecesor**: una representación **canónica** del `M` vigente en ese instante (o la marca
> explícita de que `M` **no existía**), suficiente para decidir `M == predecesor esperado` **sin
> memoria de proceso y sin reconstruir `M` con reglas dispersas**. Cierra el agujero de SF-8: con
> sólo `turno_base` + fronteras, «ejes coherentes» **no era decidible**.

```
prueba_manifest: {
  existia:        bool,                     # false ⇔ M ausente en el BEGIN (sólo bootstrap)
  sha256:         str,                      # sha256 del texto canónico persistido (o del vacío si no existía)
  representacion: {
      id: CadenaNoVacia, campaña_id: str, turno: int,
      sesion_id: str | None, escena_actual: str, fase_actual: str,
      personaje_activo_id: str | None,
      sesion_bytes_confirmados: int | null,
      narrativa_bytes_confirmados: int | null,
      evento_confirmado_id: str | None,
      version_schema: int,
  } | null                      # null ⇔ existia == false
}
```

| aspecto | regla |
|---|---|
| forma | **el PLAN elige** la forma exacta (dict embebido frente a modelo pydantic `PruebaManifest`); la **semántica** de los campos no es negociable |
| canonicidad | `sha256` se calcula sobre el **texto canónico persistible** de `M` con el mismo serializador del conmutador (`model_dump_json(indent=2)`, §16.3), **nunca** sobre `st_mtime`, `st_size` ni el contenido leído en crudo. Comparar por `sha256` **y** por igualdad de campos: la huella es el atajo, la igualdad de campos es el juez |
| `M` ausente | `existia: false` y `representacion: null`. **Sólo** es válido para `CONTROL_BOOTSTRAP` |
| `M` presente | `existia: true` **y** `representacion` completa; una `representacion: null` con `existia: true` es `U` corrupta ⇒ `RECOVERY_REQUIRED` |
| lector | `comprobar_predecesor(c, U)` (parte de `preflight_commit`, §13.2). **Ningún** otro punto re-deriva el predecesor |
| invariante | `I-16`: `PREDECESSOR` exige `prueba_manifest` **igual** al `M` vigente, y `M` **inmutable** desde el BEGIN |
| qué **no** es | **no** duplica estado de dominio: `M` es punteros/fronteras, y esto es una copia de **esos** punteros, no del mundo (`U` sigue siendo el contrato negativo de R1-05-7) |
| coste | ~150 bytes en `U`, una sola escritura en el BEGIN |

> **R1-05-8 (precedencia de las fronteras iniciales).** `fronteras_iniciales` (§7.2) **no** es
> fuente del predecesor: es la **medida física** de `E`/`S`/`N` al abrir. Puede y suele coincidir
> con `prueba_manifest`, pero **no se supone**: una discrepancia entre ambas ⇒ `RECOVERY_REQUIRED`
> (`U` incoherente), nunca una elección silenciosa.

> **R1-05-9 (divergencia detectable).** Si el `M` vigente **no** iguala `prueba_manifest` y tampoco
> iguala el `TARGET` ⇒ `INVALID` ⇒ `RECOVERY_REQUIRED` con los dos hashes y los campos que difieren.
> Es exactamente el caso «un tercero/admin escribió `M` entre el BEGIN y el COMMIT»: hoy `M` no se
> escribe en ningún camino productivo fuera del COMMIT de R1-05 (§19.6, §11.2), así que la
> divergencia sólo puede venir de un editor externo, del migrador o del propio COMMIT ya hecho.

### 7.2 `turno_pendiente.json` (`U`) — coordinador de unidad v1

`U` existe **sólo** mientras una unidad está abierta. Vive en el mismo directorio que `P` y que `M`
(`estado/transicion.py:330-332`, `estado/gestor.py:216`).

| campo | tipo | req | significado | fases/estados en que existe |
|---|---|---|---|---|
| `version_schema` | `int` (`2`) | sí | gate: ≠ 2 ⇒ `RECOVERY_REQUIRED`, nunca «lo ignoro» (§14.3) | siempre |
| `turno_tx_id` | `str` (uuid4 hex) | sí | **identidad de la unidad**; generada en el BEGIN; inmutable; no es un timestamp | siempre |
| `tipo_unidad` | `"NORMAL" \| "TOOL" \| "CONTROL_NUEVA" \| "CONTROL_CIERRE" \| "CONTROL_BOOTSTRAP"` | sí | decide el incremento de `turno` (§9.5) y el **protocolo de recuperación** (§9.11, §13.2.1) | siempre |
| `campaña_id` | `str` | sí | **autoridad** de campaña del contexto (§11.2) | siempre |
| `sesion_predecesora_id` | `str \| None` | sí | sesión **autoritativa del predecesor** (la que `M` declara al abrir la unidad); `null` ⇔ `M` no declaraba sesión o no existía. Es la que prueba `PREDECESSOR` (§13.2) y **nunca** cambia durante la unidad | siempre |
| `sesion_objetivo_id` | `str \| None` | sí | sesión que la unidad **deja activa** al cerrar. `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP` la **fijan en el BEGIN** (id planificado, §9.9/§12.6); el resto de clases la fijan igual a `sesion_predecesora_id`. Es el valor que `TARGET.sesion_id` toma (§13.1.3) | siempre |
| `turno_base` | `int ≥ 0` | sí | `M.turno` en el momento del BEGIN (el **predecesor**, no el nuevo) | siempre |
| `prueba_manifest` | `PruebaManifest` (§7.1.1) | sí | **prueba del predecesor**: permite decidir `M == predecesor esperado` sin memoria de proceso | siempre |
| `fronteras_iniciales` | `list[SessionFrontier]` + `{evento_tail: str\|None, narrativa_bytes: int\|None}` | sí | fotografía **al abrir**, atada por identidad; detecta escritor ajeno (§7.2.4). **No** es el dueño serializado del `SessionFrontier` **objetivo**: el objetivo vive en `sesion_objetivo_frontier` (abajo) | siempre |
| `sesion_predecesora_frontier` | `SessionFrontier \| None` | sí (nullable) | frontera del stream **PREDECESOR** medida en el BEGIN; `null` ⇔ `sesion_predecesora_id == null` (`CONTROL_BOOTSTRAP`). Es la `SessionFrontier` de rol `sesion_predecesora` de `fronteras_iniciales`, **promovida a campo propio** para que `validar_U` la lea sin desambiguar listas (SD-4) | siempre |
| `sesion_objetivo_frontier` | `SessionFrontier \| None` | sí (nullable) | **dueño durable de la frontera OBJETIVO**: la frontera del stream `sesion_objetivo_id`. Su valor inicial **depende de la familia** (§7.2.4 R1-05-150bis): en unidad **sin rotación** (`NORMAL`/`TOOL`/`CONTROL_CIERRE`) el objetivo es **el mismo stream** que el predecesor y nace **igual a `sesion_predecesora_frontier`** (nunca `null`); en unidad **con creación/rotación** (`CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`) nace `null` mientras la sesión objetivo no existe y pasa a **PRESENTE** desde que la `CREATE_BACKED` del objetivo está `APPLIED` (su `byte_offset` = `longitud_fisica` post-`fsync`). **Obligatoria** en `PREPARED` en toda unidad. **Nunca** se le aplica el `byte_offset` de un stream distinto (K4 §7.2.4 R1-05-150) | siempre |
| `clasificacion_storage` | objeto | **no** | **sólo** `CONTROL_BOOTSTRAP`: testigo de storage nuevo, inventario de entradas (§12.4, §12.9) | sólo bootstrap, desde el BEGIN |
| `operaciones` | `list[Operacion]` | sí (puede ser `[]`) | ver §7.3 | siempre |
| `suboperaciones` | `list[Suboperacion]` | sí (puede ser `[]`) | ver §7.4 | siempre |
| `commit_event_orden` | `int` (**sólo presente**) | **no** | `len(suboperaciones) - 1` (el mayor ordinal **inscrito**; `0` si no hay subops) en el momento del COMMIT. **No** se deriva de `max(subop_seq de las APPLIED)` (K1 §7.2.2, §7.6 R1-05-22) | **CLASE-B**; ausente en CLASE-A |
| `commit_event` | `dict` (**sólo presente**) | **no** | envolvente **completa** del `Evento` canónico de commit, persistida **antes** del despacho (§13.1) | **CLASE-B**: existe; **CLASE-A**: la clave **no existe** |
| `commit_target_sha256` | `str` (**sólo presente**) | **no** | huella del `TARGET` serializado; detecta escritor ajeno entre intento y reintento | **CLASE-B**; ausente en CLASE-A |
| `estado` | `"abierta"` | sí | valor único en v1; punto de transición de esquema futuro | siempre |

> **R1-05-7 (contrato negativo de `U`).** `U` **no** es:> 1. **duplicación de estado de dominio** — no contiene HP, XP, inventario, condiciones, ficha,
>    combate ni entidades; sólo identidades, pruebas y fronteras;
> 2. **sustituto de `P`** — cada transición sigue abriendo su `transicion_pendiente.json`
>    (`transicion.py:1279-1303`), con su huella singular y su `unlink` (`transicion.py:1413-1415`);
>    `U` **no** participa de `_abrir`/`_commit`/`_cerrar`;
> 3. **un after-state** — no guarda el contenido de ningún fichero;
> 4. **un event store** — `E` sigue siendo el log (`estado/eventos.py:52-59`); `U` referencia `id`s;
> 5. **un checkpoint** — `M` lo es, y `U` se escribe **sólo** por el protocolo de §9 y §13.
>
> `prueba_manifest` (§7.1.1) **no** rompe este contrato: es prueba de **identidad del predecesor**
> (punteros y fronteras), no estado de dominio, y su lector es **uno** (`comprobar_predecesor`).

> **R1-05-8bis (dos identidades de sesión, dos roles — no una sola con dos significados
> temporales).** Una unidad que **rota** la sesión (`CONTROL_NUEVA`, `CONTROL_BOOTSTRAP`) tiene
> **dos** sesiones legítimamente distintas en el mismo instante: la del **predecesor** (la que `M`
> declara) y la **objetivo** (la que la unidad va a crear y a dejar activa). Persistir una sola
> `sesion_id` con dos significados temporales hacía que `validar_U` comparara la frontera del `M`
> contra una sesión **aún inexistente** y rechazara la unidad antes de poder crearla (SF-7/PB-8).
> Se fijan por tanto **dos** campos **obligatorios** con roles **disjuntos**:
>
> | campo | rol | quién lo fija | se compara con |
> |---|---|---|---|
> | `sesion_predecesora_id` | prueba del **predecesor**: la sesión que `M` declaraba en el BEGIN | el BEGIN, desde `M` (o `null`) — **inmutable** | `M.sesion_id` y el `SessionFrontier` de rol `sesion_predecesora` (§7.2.4, §13.2 `PREDECESSOR`) |
> | `sesion_objetivo_id` | la sesión que quedará **activa** al cerrar (`TARGET.sesion_id`) | el BEGIN: `sesion_id_nuevo` planificado en `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`; igual a `sesion_predecesora_id` en el resto | `TARGET.sesion_id` (§13.1.3) y la `CREATE_BACKED` cuando aplica |
>
> Reglas duras:
>
> 1. **`sesion_predecesora_id != sesion_objetivo_id` NO es contradicción**: es el estado **normal**
>    de una rotación. La FASE 0 / el binding de campaña **no** rechazan la unidad por que difieran
>    (§11.2).
> 2. **Sí** se rechaza por **inconsistencia**: si `sesion_predecesora_id` no casa con
>    `M.sesion_id`/`fronteras_iniciales`, o si `sesion_objetivo_id` no casa con la `CREATE_BACKED`
>    aplicada ni con `TARGET`, o si `campaña_id` difiere ⇒ `RECHAZO_IDENTIDAD` / `INVALID`.
> 3. **Cada rol tiene su campo** (`sesion_predecesora_frontier` y `sesion_objetivo_frontier`) y
>    **nunca** se le aplica a un stream el `byte_offset` de **otro** (K4 §7.2.4 R1-05-150). Dos
>    familias, discriminadas por `tipo_unidad` (§7.2.4 R1-05-150bis, tabla única):
>    · **sin rotación** (`NORMAL`/`TOOL`/`CONTROL_CIERRE`): objetivo y predecesor son **el mismo
>      stream**, así que la frontera objetivo **nace igual** a la del predecesor —medida del mismo
>      `S`/`M`/`fronteras_iniciales`— y avanza con los efectos confirmados de la unidad sobre **ese**
>      stream; **nunca** es `null`.
>    · **con creación/rotación** (`CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`): los dos streams son
>      **distintos**; la frontera objetivo **no existe** hasta que la `CREATE_BACKED` esté `APPLIED`
>      (§12.6 R1-05-66).
>    La cobertura de `S` corre **exclusivamente** sobre el stream objetivo
>    (`sesion_objetivo_frontier`), nunca sobre el predecesor.
> 4. Se **prohíbe** un único campo `sesion_id` que signifique «autoritativa» o «planeada» según el
>    momento; `validar_U` (§13.2.1.c-bis) rechaza un `U` sin los roles requeridos por su tipo × fase.

### 7.2.1 Contrato de serialización discriminado — `CLASE-A` / `CLASE-B`

> **R1-05-4 (ausente ≠ `null`).** `U` tiene **exactamente dos** formas serializadas, y son
> **discriminadas por la presencia de la clave `commit_event`**:
>
> | forma | claves `commit_event` / `commit_event_orden` / `commit_target_sha256` | cuándo |
> |---|---|---|
> | **`CLASE-A`** (`OPEN`, unidad no preparada) | **OMITIDAS las tres**. La clave **no existe** en el JSON | del BEGIN a `PREPARAR_COMMIT` (exclusive) |
> | **`CLASE-B`** (unidad preparada) | **PRESENTES las tres**, completas y coherentes | de `PREPARAR_COMMIT` (inclusive) al `unlink` |
>
> Y las reglas duras que se derivan:
>
> 1. **`null` nunca significa «ausente».** Una clave presente con valor `null` es **presencia** ⇒
>    `INVALID`. El BEGIN **no** escribe `commit_event: null`; **omite** la clave. Un `U` con
>    `commit_event: null` es un payload corrupto, no un `CLASE-A`.
> 2. **`CLASE-B` es todo-o-nada.** Las tres claves son **inseparables** (R1-05-10). `commit_event`
>    presente **sin** las otras dos ⇒ `INVALID` (forma B incompleta). Las otras dos sin
>    `commit_event` ⇒ `INVALID`.
> 3. **El discriminante es la presencia, no el valor**: `commit_event: {}` es *presente* (y luego
>    inválido por no validar como `Evento`), **no** `CLASE-A`.
> 4. **Una sola transición `CLASE-A → CLASE-B`**, en **una** escritura atómica (§12.10 R1-05-11,
>    §12.10 paso 3, §13.1 paso 7). **No existe** una forma intermedia publicable ni una transición
>    inversa.
> 5. **Mismas reglas** para los campos nullable legítimos (`sesion_id`): `sesion_id: null` es un
>    **valor** y significa «sin sesión autoritativa todavía» (§7.1); el resto de campos del
>    esquema v1 es **obligatorio** y su ausencia es `INVALID`.

> **R1-05-10 (las tres claves son inseparables).** `commit_event`, `commit_event_orden` y
> `commit_target_sha256` se persisten **juntas** o **ninguna**. No existe un estado publicado con
> una o dos de ellas: la atómicidad de §12.10 hace imposible esa observación, y el lector lo trata
> como `INVALID` si apareciera (fail-closed), sin intentar reconstruir la que falta.

> **R1-05-12 (forma de la escritura: serializador normativo discriminado, `exclude_none` PROHIBIDO).**
> `CLASE-A` se serializa con un serializador **discriminado** que **omite EXACTAMENTE las tres
> claves** `commit_event`, `commit_event_orden` y `commit_target_sha256`, y **conserva todo lo
> demás**, incluidos los `null` legítimos del esquema. Las mismas tres claves se **añaden** en
> `PREPARAR_COMMIT`, en la única escritura atómica.
>
> **Prohibido `model_dump(exclude_none=True)`** (y cualquier variante recursiva de omisión de
> `None`) como mecanismo de serialización de `U`. Motivo **reproducido**: en `pydantic 2.13.5`
> (la del repo) `exclude_none=True` es **recursivo** y elimina **todo** campo con valor `None`, no
> sólo las tres claves. Un `U` en memoria válido (p. ej. con `sesion_id=None` en un `M` migrado o
> en un bootstrap abortado, §12.11) se serializaría a un documento del que **desaparecen campos
> obligatorios** y, al releer, sería `INVALID`:
>
> ```
> M(id='x', sesion_id=None).model_dump(exclude_none=True) -> {'id': 'x', 'turno': 0}   # sesion_id DESAPARECIDO
> ```
>
> La omisión es por tanto **selectiva y explícita**: o bien un *dump* completo del modelo seguido de
> la **eliminación de la tupla exacta** de claves de preparación, o bien **dos modelos pydantic
> discriminados** (`CLASE-A` / `CLASE-B`). La **forma** la elige el PLAN (§20.5 RR-8); la
> **semántica** no es negociable:
>
> | campo | `CLASE-A` | `CLASE-B` |
> |---|---|---|
> | campos obligatorios del esquema v1 | **presentes** | **presentes** |
> | `sesion_id` (nullable legítimo) | `null` **se PRESERVA** como `null` | íd. |
> | `commit_event`, `commit_event_orden`, `commit_target_sha256` | **OMITIDAS las tres** | **PRESENTES las tres** |
>
> **Un `null` legítimo nunca se omite**: `null` es un **valor** con semántica propia (§7.1) y su
> desaparición destruiría el round-trip. La regla de R1-05-4.1 se cumple **por construcción**
> (ausencia real de la clave), no por el efecto colateral de `exclude_none`. Test obligatorio:
> **round-trip** `modelo → JSON → modelo` para un `CLASE-A` con todos sus nullable legítimos a
> `null` ⇒ el modelo releído **valida** y es **igual** al de partida (C-43).

### 7.2.2 Cardinalidad y orden de las inscripciones

> **R1-05-13.** `operaciones` y `suboperaciones` son **listas append-only dentro de `U`**: cada
> inscripción añade un elemento y **nunca** reescribe uno anterior salvo para **cambiar su
> `estado`** (`INTENT → APPLIED/NOT_APPLIED/UNDECIDABLE`). El `estado` es el único campo mutable de
> una inscripción; `op_id`, `operation_seq`, `subop_id`, `subop_seq`, `op_padre`, `clase`, `nombre`,
> `prueba`, `artefactos`, `escena_origen` y `escena_destino_normalizada` son **inmutables** desde su
> inscripción. Un `op_id`/`subop_id` duplicado en `U` ⇒ `INVALID`.

> **R1-05-13bis (ordinales: **una sola** representación — derivada del nº de inscripciones, base 0,
> y publicada en la **misma** escritura que el elemento — DV-1).** Definición **única** de
> `operation_seq` y `subop_seq`, aplicable a ambas listas. La SPEC elige **una** representación y
> **prohíbe** las otras. **No hay contador persistido**: el próximo ordinal libre se **deriva** de la
> lista, de modo que la ventana de crash «INTENT publicado + contador obsoleto» **no existe por
> construcción** (no hay nada que actualizar en una segunda escritura).
>
> ```
> ESTRATEGIA ÚNICA (normativa):
>     al inscribir un elemento del dominio D (D ∈ {operaciones, suboperaciones}):
>         seq := len(U.D)                 # próximo ordinal LIBRE = nº de inscripciones actuales
>         crear el INTENT del elemento con ese `seq`
>         añadir el elemento a U.D        # append — el ordinal queda ocupado
>         publicar TODO `U` en UNA sola escritura atómica durable (§18.3)  (+ fsync)
>     # la asignación y la publicación del ordinal son EL MISMO acto durables
>     al reintentar un elemento ya inscrito:
>         REUTILIZAR su `seq` persistido; nunca asignar otro ordinal
> ```
>
> Cero escrituras intermedias: **antes** del `replace` el INTENT **no** existe y el ordinal sigue
> libre; **después** el INTENT existe y el ordinal está ocupado. El estado «INTENT publicado con un
> contador sin actualizar» es **inconstruible**.
>
> | propiedad | regla |
> |---|---|
> | tipo | `int ≥ 0` |
> | base | **`0`**: el primer ordinal de cada dominio es `0` |
> | derivación | `próximo ordinal libre := len(lista del dominio)` — **no** un contador persistido, **no** el mayor `APPLIED`, **no** `n-1` |
> | unicidad | **sin duplicados** dentro de su dominio |
> | monotonía | **estrictamente** creciente en el orden de inscripción (el append lo garantiza) |
> | contigüidad | **sin huecos**: los ordinales de un dominio son exactamente `0,1,…,n-1` (`n` = nº de inscripciones) |
> | persistencia | el ordinal se **publica** en `U`, con su elemento, en la **misma** escritura atómica, antes del efecto (R1-05-20) |
> | reintento | un reintento **reutiliza** el ordinal ya inscrito; **nunca** asigna otro |
> | derivado | `subop_id == f"{turno_tx_id}:{subop_seq}"` (§7.4) |
> | **no derivado** | **ningún** estado durable se deriva del ordinal libre: en particular, la **escena** (§13.3) se deriva de las suboperaciones con estado `APPLIED`, **no** del próximo libre |
>
> **Prohibido:** persistir un contador de ordinales (`operation_next_seq`, `subop_next_seq`) como
> **estado independiente**; un campo `*_seq_max` que signifique a la vez «último asignado», «último
> `APPLIED`» y «siguiente»; asignar con `seq_max + 1`; publicar el ordinal en una escritura distinta
> de la del elemento; y derivar el «último ordinal inscrito» de `max(subop_seq de las APPLIED)` (una
> `NOT_APPLIED` trailing lo baja por debajo del real). **Nada de esto se admite ni como variante:**
> la representación es **una**.
>
> `validar_U` (§13.2.1.f-bis) rechaza **huecos**, **duplicados** y **mismatch de id derivado**; el
> «próximo ordinal libre» (`len(lista)`) se **recomputa** y no puede discrepar de las inscripciones,
> porque no se persiste aparte. Con esto «la última escena por ordinal» (§13.3) queda **unívoca**.

> **R1-05-14 (integridad del grafo de suboperaciones y del contrato de ordinales).** Toda
> `Suboperacion.op_padre` debe referenciar una `Operacion` **presente** en `U`; la relación es **sólo
> de pertenencia y orden** y **no** implica herencia de prueba (R1-05-14ter). Los ordinales cumplen
> R1-05-13bis (sin huecos, sin duplicados, contiguos desde `0`). Cualquier
> violación ⇒ `INVALID` ⇒ `RECOVERY_REQUIRED` (§14.2). La **propiedad de la prueba** (único dueño por
> clase, incluida `APPEND_BACKED`) vive en K3 (§7.4 R1-05-14bis, §15.1).

### 7.2.3 El sobre de replay — re-ejecución determinista y binding completo

> **R1-05-7bis (una operación re-despachable lleva TODO lo necesario para re-ejecutarse igual).**
> El `id` del evento y la envolvente esperada **no bastan** para re-ejecutar una operación
> `NOT_APPLIED`: `Evento` **no tiene after-state** (`esquemas/evento.py:29-40`) y el efecto no es
> reconstruible desde el evento. Cada operación y suboperación **re-despachable** persiste, **antes
> del efecto**, un **sobre de replay** con la información **mínima y determinista** para ejecutar
> **exactamente** la transición planificada. Su **dueño durable es un solo campo serializado**
> (§7.2.3 R1-05-149): el nivel que representa el efecto lo porta, y **ningún** otro. Todo
> `EfectoPersistido` tiene ese campo: en un efecto **re-despachable** su `modo_replay == "REPLAYABLE"`
> (payload de replay completo); en el **residuo de R1-05-104** su `modo_replay ==
> "RESIDUO_NO_REPLAYABLE_R1_05_104"` (binding completo, payload nulo) — el sobre **nunca** falta.
>
> **R1-05-7bis-uno (un efecto ⇒ un dueño ⇒ una prueba: el sobre **vive** en el modelo que
> representa el efecto — DV-3).** El sobre de replay **no** es un objeto conceptual: es un **campo
> serializado** (`replay_envelope`) en el **único** modelo que posee el efecto.
>
> | efecto | dónde vive el sobre | nunca |
> |---|---|---|
> | el efecto pertenece a una **`Suboperacion`** | `Suboperacion.replay_envelope` | copia en la `Operacion` contenedora |
> | el efecto es **directamente de nivel de operación** (el append de `S`, la creación de la sesión) | `Operacion.replay_envelope` | copia en sus suboperaciones |
>
> Reglas duras:
>
> 1. **Un sobre por efecto**, ni cero ni dos. Un `EfectoPersistido` **sin** `replay_envelope` es
>    `INVALID` en `validar_U` (§13.2.1.h) — **siempre**, sea cual sea lo que el efecto «debiera» ser;
>    no existe la inferencia «sin sobre ⇒ no replayable» (SF-3). Un sobre **duplicado** en padre e
>    hijo también es `INVALID` (§7.4 R1-05-14ter: no hay herencia de prueba). El **discriminante** de
>    si el efecto es re-despachable es `replay_envelope.modo_replay` (§7.2.3 R1-05-149), **no** la
>    presencia del sobre.
> 2. **`EVENT_BACKED` es re-ejecutable**: el sobre más la envolvente de eventos permiten re-despachar
>    la **misma** transición (mismo `event_id`, mismas entradas) sin reconstruir after-state desde el
>    `Evento`.
> 3. **Si el sobre no puede completarse** (after-state no derivable, `id` no preasignable, `timestamp`
>    no determinista), el efecto se declara **residuo de R1-05-104**: `modo_replay =
>    "RESIDUO_NO_REPLAYABLE_R1_05_104"`, **sellado en la misma inscripción** que el efecto (antes de
>    cualquier efecto físico, §7.4 R1-05-159bis / §15.3.1 R1-05-104). Su caso es **aborto limpio de la
>    UNIDAD** (o `RECOVERY_REQUIRED` si el predicado no se cumple) (K5 §9.3, §15.8), **nunca**
>    «reintentar y verás» y **nunca** un commit parcial.
> 4. **Tras el reinicio**: primero se **RE-ADJUDICA** la prueba contra el disco actual (§9.3
>    R1-05-154, G-36); `APPLIED` ⇒ **sin replay**; `NOT_APPLIED` **tras esa re-adjudicación** ⇒ se
>    ejecuta **exactamente** el sobre y se **re-adjudica** otra vez; `UNDECIDABLE` ⇒ fail-closed
>    (cero escrituras). El `estado` durable viejo **no** autoriza el replay por sí solo (SD-5).
> 5. **Tras `SIGKILL`, `U` sola contiene todo lo necesario**: el sobre es el único portador del
>    payload y del after-state esperado; nada se reconstruye desde el `Evento` observado ni desde RAM
>    (§15.1 regla 4).
> 6. **No se introduce un segundo diario**: el sobre vive **dentro** de `U`, en el campo del modelo
>    que porta el efecto, no en un artefacto nuevo.
>
> **R1-05-7ter (binding completo, y el cierre del contrapapel cross-campaña).** Toda operación o
> suboperación re-despachable está **durablemente atada** a:
>
> - `U.turno_tx_id` (la unidad),
> - `campaña_id == U.campaña_id`,
> - su `target_logico`,
> - su `target_fisico`/ruta (canonicalizada **relativa** a la raíz del storage; se **prohíben** rutas
>   absolutas y `..`),
> - su **dueño/escritor esperado** (el renderer del stream, §7.3 R1-05-15.a),
> - su identidad (`op_id`/`subop_id`).
>
> **Antes de todo replay** se valida el binding **completo**; si no casa ⇒ `INVALID` ⇒
> `RECOVERY_REQUIRED` (integridad/recuperación), cero escrituras. **Nunca** se acepta campaña ni ruta
> aportadas por el llamador durante un replay: todo sale de `U` y de `M`.
>
> > **Contraejemplo que esto cierra (PB-10):** un `U` de la campaña A cuya
> > `PruebaAppend.artefacto` o `CREATE_BACKED.ruta` apunta a un fichero de la campaña B. Sin binding,
> > el replay **apendaría en B** (daño durable cross-campaña). Con R1-05-7ter, el `campaña_id` del
> > sobre y la ruta canónica se contrastan con `U.campaña_id`/raíz **antes** de escribir ⇒ `INVALID`.

> **R1-05-149 (el sobre es **autocontenido y serializado**, con campos **por clase** — ST-3/DV-3).**
> El sobre de replay **no** es una convención: es el **campo serializado** `replay_envelope` del
> modelo dueño del efecto (§7.2.3 R1-05-7bis-uno: `Operacion` si el efecto es de nivel de operación,
> `Suboperacion` si el efecto pertenece a la suboperación), persistido en `U` **antes** del efecto y
> **leído tal cual** en el replay. Su forma canónica es **ésta** (K1); ninguna otra sección la
> redefine:
>
> ```
> replay_envelope := {
>   modo_replay:         "REPLAYABLE" | "RESIDUO_NO_REPLAYABLE_R1_05_104",  # DISCRIMINANTE (§7.3.1)
>   dueño_escritor:      str,     # identidad del RENDERER real del efecto (§15.3.1). Obligatorio.
>   effect_kind:         str,     # "operacion" | "transicion_de_dominio" | "transicion_de_escena"
>   transition_kind:     str,     # el nombre del hecho (p. ej. "escena.transicionar"), o el del efecto
>   clase:               "EVENT_BACKED" | "APPEND_BACKED" | "CREATE_BACKED",
>   campaña_id:          str,                       # == U.campaña_id (R1-05-7ter)
>   turno_tx_id:         str,                       # == U.turno_tx_id
>   identidad:           str,                       # op_id o subop_id (el dueño)
>   target_logico:       str,                       # "pj:thalindra", "escena:B", "campaña:A"
>   target_fisico:       str | null,                # ruta RELATIVA canónica, o null si no aplica
>   argumentos_normalizados: object,                # determinista, no el texto crudo del LLM
>   evento_id:           str | null,                # id preasignado del Evento esperado (EVENT_BACKED)
>   payload_destino:     bytes_hex | null,          # SUFICIENTE para reconstruir el contenido escrito
>   after_state_esperado: object | null,            # ESTADO, no sólo huella (ver abajo). Oráculo.
> }
> ```
>
> **`modo_replay`: las DOS formas, sin una tercera (SF-3).** Es el **discriminante explícito** de si el
> efecto es re-despachable. Es un **campo serializado**, no una inferencia del lector: la presencia o
> ausencia de `payload_destino` **nunca** se interpreta por sí sola como «no replayable».
>
> | `modo_replay` | qué es | qué exige | recovery |
> |---|---|---|---|
> | `REPLAYABLE` | **FORMA A**: el efecto es re-despachable | el sobre con los campos obligatorios de **su** clase (tabla de abajo) | re-adjudicar; si `NOT_APPLIED` ⇒ **replay exacto** |
> | `RESIDUO_NO_REPLAYABLE_R1_05_104` | **FORMA B**: el residuo **deliberado** de R1-05-104 | `clase == "APPEND_BACKED"`; `target_fisico`/`dueño_escritor`/binding **completos** (evidencia sellable); `evento_id == payload_destino == after_state_esperado == null` (lo único que no pudo sellarse) | **nunca** replay; K5 §9.3 decide aborto de unidad o `RECOVERY_REQUIRED` |
>
> **Contenido obligatorio POR CLASE** (un sobre `REPLAYABLE` sin los campos de **su** clase es
> `INVALID`; no se le exigen los de otra clase; la fila `RESIDUO` es **exclusiva** de la FORMA B y
> **no** una excepción de las otras dos):
>
> | `clase` / modo | campos obligatorios |
> |---|---|
> | `EVENT_BACKED` / `REPLAYABLE` | `evento_id` ≠ `null`, `dueño_escritor`, `target_logico`, `argumentos_normalizados`, `after_state_esperado` |
> | `APPEND_BACKED` / `REPLAYABLE` | `target_fisico` ≠ `null` (canónico), `payload_destino` = los bytes exactos a escribir, `dueño_escritor` (renderer del stream), `after_state_esperado` |
> | `CREATE_BACKED` / `REPLAYABLE` | `target_fisico` ≠ `null` (ruta canónica a crear), `payload_destino` = los bytes de la cabecera, `after_state_esperado` |
> | `APPEND_BACKED` / `RESIDUO_NO_REPLAYABLE_R1_05_104` | `dueño_escritor`, `campaña_id`, `turno_tx_id`, `identidad`, `target_logico`, `target_fisico` ≠ `null` (canónico) — el **binding completo** de R1-05-7ter sigue siendo obligatorio — y `evento_id == null` ∧ `payload_destino == null` ∧ `after_state_esperado == null` |
>
> **Ninguna otra combinación es legal.** En particular: `EVENT_BACKED`/`CREATE_BACKED` con `modo_replay
> == RESIDUO…` ⇒ `INVALID` (el residuo de R1-05-104 es **sólo** de escrituras `APPEND_BACKED`); un
> sobre `REPLAYABLE` al que le falta **cualquier** campo obligatorio de su clase ⇒ **`INVALID`**
> (fail-closed), **nunca** degradado a residuo; y un residuo con `payload_destino`/`after_state_esperado`
> **presentes** ⇒ `INVALID` (se contradice: si se pudo sellar, no es residuo).
>
> Reglas duras del sobre:
>
> 1. **`dueño_escritor` es obligatorio y se serializa.** El escritor esperado (el renderer de `S`, de
>    `N`, o el ejecutor del conmutador) es un **campo**, no una suposición del lector: un replay que
>    no pueda resolver el dueño ⇒ `INVALID` (fail-closed), nunca un escritor adivinado.
> 2. **`after_state_esperado` NO puede ser sólo una huella si el replay necesita reconstruir
>    contenido.** O se persiste el **estado/payload suficiente** (`payload_destino`) **antes** del
>    efecto, **o** se persisten **las entradas** que lo producen de forma **unívoca** por un renderer
>    **puro** normativo (§15.3.1). Un `sha256` suelto sirve **sólo** como **oráculo** de comparación;
>    **no** sustituye al payload cuando el writer necesita el contenido.
> 3. **El sobre no depende de RAM perdida.** Todo lo que el replay necesita sale del **registro
>    durable**; ninguno de sus campos se reconstruye desde el `Evento` observado ni desde memoria de
>    proceso.
> 4. **Una operación `NOT_APPLIED` cuya forma completa no se puede persistir** se declara **residuo
>    de R1-05-104** (`modo_replay = "RESIDUO_NO_REPLAYABLE_R1_05_104"`, §7.3.1 y §15.3.1 R1-05-104)
>    y su caso es **aborto limpio de UNIDAD** o `RECOVERY_REQUIRED` (K5 §9.3, §15.8) — **no existe**
>    el «commit parcial». El residuo **no** es «un sobre ausente»: es un sobre **presente** con
>    `modo_replay` explícito y payload de replay nulo; un sobre `REPLAYABLE` incompleto **siempre**
>    es `INVALID` (corrupción, **nunca** clean-abort).
> 5. La **forma exacta** (nombres de campo, `bytes_hex` vs base64) la elige el PLAN (§20.5 RR-8/RR-9);
>    la **semántica** de los campos de arriba no es negociable. El sobre vive **dentro** de `U`, en el
>    campo `replay_envelope` del modelo dueño del efecto, nunca en un artefacto nuevo (no hay segundo
>    diario) y nunca duplicado en padre e hijo (§7.2.3 R1-05-7bis-uno).

### 7.2.4 Fronteras — `SessionFrontier` y la cobertura contigua (K4, autoridad única)

> **R1-05-150 (`SessionFrontier`: una frontera está **atada por identidad** al stream al que
> pertenece — ST-2/ST-6).** Ninguna frontera se expresa como un entero suelto: se expresa como un
> **struct** que nombra su stream. Esto es lo que impide aplicar el `byte_offset` de la sesión
> **predecesora** al stream de la sesión **objetivo**.
>
> ```
> SessionFrontier := {
>   session_id:     str,                 # identidad del stream de sesión
>   ruta_relativa:  str,                 # canonicalizada relativa a la raíz del storage
>   byte_offset:    int ≥ 0,             # la frontera medida, en BYTES
>   sha256_cabecera: str | null,         # huella de la cabecera si el stream es de sesión
>   rol:            "sesion_predecesora" | "sesion_objetivo" | "narrativa" | "eventos",
> }
> ```
>
> Reglas duras:
>
> 1. **Una frontera sólo se aplica al stream al que pertenece.** El `SessionFrontier` de la sesión
>    predecesora **nunca** se usa para medir, cubrir ni validar el stream de la sesión objetivo
>    (§7.2 R1-05-8bis.3).
> 2. **La sesión nueva arranca con SU propio frontier inicial**: su cabecera canónica
>    (`CREATE_BACKED`) ya `APPLIED` y, **en ese instante**, su `byte_offset` = **longitud real de su
>    cabecera** **medida post-`fsync`** (§12.6 R1-05-66). No hereda offset de nadie. **Después**, el
>    `byte_offset` **avanza con los efectos confirmados** sobre ese stream: `byte_offset == len(cabecera)`
>    **sólo** vale en el instante de la creación — **no** es un invariante universal (§13.2.1.c-bis, SF-2).
>    En una unidad **sin rotación** (`NORMAL`/`TOOL`/`CONTROL_CIERRE`) la frontera nace de la medida del
>    predecesor y **puede exceder la cabecera** (ya hay registros).
> 3. **`TARGET` usa la frontera de la sesión OBJETIVO** (`sesion_objetivo_frontier`, §13.1.3), no la
>    del predecesor. En `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP` los dos campos contienen **streams
>    distintos**; la cobertura de `S` corre **exclusivamente** sobre el stream objetivo.
> 4. **La unidad física es el byte**, nunca el índice de lista ni el número de línea (§15.3
>    R1-05-102).

> **R1-05-150bis (cuándo EXISTE cada frontera: regla discriminada por `tipo_unidad` × fase —
> DV-2/FD-3/SD-4).** Una frontera que «puede faltar» sin predicado de legalidad es el defecto que esto
> cierra: `validar_U` aceptaba o exigía el `SessionFrontier` objetivo sin mirar la fase, y así
> rechazaba estados legales (`CONTROL_NUEVA`/`CONTROL_BOOTSTRAP` antes de crear la sesión). Esta
> tabla es la **ÚNICA** de estados de sesión por fase; **ninguna** otra sección declara una segunda,
> y una `U` que no case con su fila es `INVALID`.
>
> **Cuatro cosas distintas, que no se confunden — y CADA UNA tiene un dueño serializado:**
>
> | concepto | dónde vive en `U` (dueño durable) | qué significa |
> |---|---|---|
> | (i) sesión **predecesora** | `sesion_predecesora_id` | la sesión que `M` declaraba en el BEGIN; puede **no existir** (fila `CONTROL_BOOTSTRAP`) |
> | (ii) frontera **predecesora** | `sesion_predecesora_frontier` (`SessionFrontier \| None`) | la frontera **medida** del stream predecesor; `null` ⇔ (i) es `null`. **No** es «la fotografía inicial» en abstracto: es **este** campo |
> | (iii) sesión **objetivo** | `sesion_objetivo_id` | el ID **PLANIFICADO** de la sesión que la unidad deja activa. Un ID **no** es una frontera |
> | (iv) frontera **objetivo** | `sesion_objetivo_frontier` (`SessionFrontier \| None`) | la frontera **MATERIALIZADA** del stream objetivo. En unidad **sin rotación** es el **mismo** stream que (ii) y nace igual a él (nunca `null`); en unidad **con rotación** sólo existe cuando la `CREATE_BACKED` del objetivo está `APPLIED` y su cabecera se ha medido post-`fsync` |
>
> **Ninguno de los cuatro se mezcla con otro.** En particular: `fronteras_iniciales` **no** es el
> dueño de (iv) — es la fotografía del BEGIN, y en una rotación **sólo** contiene la frontera de (ii)
> —; y **prohibida** la redacción «sesión OBJETIVO (predecesor)» o cualquier otra que aplique a `S2`
> el offset de `S1` (K4 §7.2.4 R1-05-150 regla 1, G-30).
>
> | `tipo_unidad` | fase serializada | `sesion_predecesora_id` | `sesion_predecesora_frontier` | `sesion_objetivo_id` | `sesion_objetivo_frontier` |
> |---|---|---|---|---|---|
> | `NORMAL`, `TOOL`, `CONTROL_CIERRE` | `OPEN` (`CLASE-A`) o `PREPARED` (`CLASE-B`) — sin rotación | **PRESENTE** (== `M.sesion_id`) | **PRESENTE** (de `M`/`fronteras_iniciales`) | **PRESENTE**, == predecesora (mismo `session_id`) | **PRESENTE**; es el **mismo** stream que el de la predecesora |
> | `CONTROL_NUEVA` | `OPEN`, **antes** de que la `CREATE_BACKED` del objetivo esté `APPLIED` | **PRESENTE** (== `M.sesion_id`) | **PRESENTE** | **PRESENTE** = id **planificado**; su ruta/bytes/id viven en `efecto.prueba` (`PruebaCreate`) | **AUSENTE** (la sesión no existe todavía); su ausencia **no** es error |
> | `CONTROL_NUEVA` | `OPEN` **desde** que la `CREATE_BACKED` está `APPLIED` | **PRESENTE** (sin cambio) | **PRESENTE** (sin cambio) | **PRESENTE**, el mismo ID de la prueba `CREATE_BACKED` | **PRESENTE**, atada a `sesion_objetivo_id`; su `byte_offset` es la frontera física **actual** del stream objetivo (en el instante de la creación = longitud real de SU cabecera medida post-`fsync`; después avanza con los efectos legítimos, §13.2.1.c-bis) |
> | `CONTROL_NUEVA` | `PREPARED` (`CLASE-B`) | **PRESENTE** | **PRESENTE** | **PRESENTE** | **PRESENTE obligatoriamente** |
> | `CONTROL_BOOTSTRAP` | `OPEN`, **antes** de que la `CREATE_BACKED` esté `APPLIED` | **AUSENTE / `null`** (no hay `M`) | **AUSENTE / `null`** | **PRESENTE** = id **planificado** (en la prueba `CREATE_BACKED`) | **AUSENTE**; su ausencia **no** es error |
> | `CONTROL_BOOTSTRAP` | `OPEN` **desde** que la `CREATE_BACKED` está `APPLIED` | **AUSENTE / `null`** (sin cambio) | **AUSENTE / `null`** (sin cambio) | **PRESENTE**, el mismo ID | **PRESENTE**, con la frontera física actual (en la creación = longitud real de su cabecera; después avanza con los efectos legítimos) |
> | `CONTROL_BOOTSTRAP` | `PREPARED` (`CLASE-B`) | **AUSENTE / `null`** | **AUSENTE / `null`** | **PRESENTE** | **PRESENTE obligatoriamente** |
>
> **Reglas duras (las verifica `validar_U` por `tipo_unidad` × fase, §13.2.1.c-bis):**
>
> 1. **`NORMAL`/`TOOL`/`CONTROL_CIERRE`:** los dos frontier **coinciden** con el mismo `session_id`;
>    falta uno ⇒ `INVALID`. `sesion_objetivo_id == sesion_predecesora_id`. **Ninguno** de los dos
>    puede ser `null`, y **desde el BEGIN**: en una unidad sin rotación el objetivo es el **mismo
>    stream** que el predecesor, así que `sesion_objetivo_frontier` **nace igual** a
>    `sesion_predecesora_frontier` (§10.2 paso 6-bis) y **nunca** pasa por `null`. Su `byte_offset`
>    es la frontera **medida** de ese stream (la del BEGIN, `F`) y **puede exceder la longitud de la
>    cabecera** si ya hay registros (§10.2 paso 6): **nunca** se exige `byte_offset == len(cabecera)`
>    aquí (SF-2). El stream avanza con los efectos confirmados de la unidad sobre **ese** stream.
> 2. **`CONTROL_NUEVA` antes de la `CREATE_BACKED` `APPLIED`:** la frontera objetivo **no existe** y
>    su ausencia **no** es error; lo que **sí** debe estar es el `sesion_objetivo_id` **planificado**
>    dentro de `efecto.prueba` (`PruebaCreate`), con su ruta y sus bytes de cabecera. Un frontier
>    objetivo presente antes de la creación ⇒ `INVALID` (nadie creó la sesión todavía).
> 3. **`CONTROL_NUEVA` desde la `CREATE_BACKED` `APPLIED`:** el frontier objetivo **debe** existir,
>    atado **exactamente** a `sesion_objetivo_id`. Su `byte_offset` inicial es la frontera física de
>    la sesión recién creada **medida post-`fsync` de su cabecera** (en ese instante = longitud real
>    de la cabecera creada); **desde entonces avanza con los efectos legítimos** sobre `S2`, de modo
>    que `PREPARED` exige la frontera confirmada **actual** (que puede ser **≥** la cabecera). **No**
>    se le aplica el offset del predecesor, y **no** se congela en la cabecera (SF-2).
> 4. **`TARGET` (`PREPARED`) de `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`:** `sesion_objetivo_frontier` es
>    **obligatoria** (es un campo serializado, no una lectura del disco); `TARGET.sesion_id =
>    sesion_objetivo_id` y `TARGET.sesion_bytes_confirmados` = el `byte_offset` **de ese** frontier.
>    **Nunca** el offset del predecesor ni de `fronteras_iniciales`.
> 5. **`CONTROL_BOOTSTRAP`:** el predecesor es legalmente **`null`/AUSENTE en TODAS las fases** (no
>    hay `M`); `validar_U` **acepta** esa ausencia y **nunca** la convierte en una frontera ficticia
>    de longitud `0`, ni el BEGIN construye una frontera de predecesor inexistente en bootstrap
>    (§10.2 paso 6). En `PREPARED` el objetivo es obligatorio.
> 6. **La fase se decide por el discriminante de `U`** (`CLASE-A`/`CLASE-B`, §7.2.1) **más** la
>    adjudicación de la `CREATE_BACKED` del objetivo; nunca por heurística, `mtime` ni «¿existe el
>    fichero?» a secas. Una vez que la frontera objetivo existe, `sesion_objetivo_id` es **el mismo**
>    en todas las fases de la unidad: el ID **no** cambia al materializarse la frontera.
> 7. **Un solo veredicto por disco.** Para un disco dado, exactamente **una** fila aplica. Si dos
>    filas podrían aplicar, `validar_U` devuelve `INVALID` (no elige).
>
> **Una frontera se identifica por su `session_id`, no por su posición.** `validar_U` compara
> `sesion_predecesora_frontier.session_id == sesion_predecesora_id` y
> `sesion_objetivo_frontier.session_id == sesion_objetivo_id`; comparar contra el `M` vivo,
> contra «el primer frontier de la lista» o contra un `null` genérico es la ambigüedad que SD-4
> cierra.

> **R1-05-151 (ausencia por stream: `ABSENT` tiene una rama explícita por artefacto — ST-6).** El
> lector estricto **no** generaliza: cada stream declara **qué** significa «ausente» y **qué** hace
> el lector. Algoritmo (§13.1), matrices (§18) y criterios (§24) usan **esta misma** tabla.
>
> | artefacto | `ABSENT` significa | lector estricto | ausencia ⇒ `0`? |
> |---|---|---|---|
> | `E` (`eventos.jsonl`) | **stream vacío legal** | `validar_eventos_estricto` ⇒ `VACIO` **sin `stat` a ciegas** | **sí** |
> | `N` (`narrativa/entradas.jsonl`) | **stream vacío legal** | `validar_narrativa_estricta` ⇒ `VACIO` (no crea el fichero) | **sí** |
> | `S` (sesión autoritativa) | **`INVALID`** (la sesión o existe con cabecera, o no se puede declarar) | `validar_sesion_estricto` ⇒ fail-closed | **no** |
> | `M` (`estado_partida.json`) | **«no hay ancla de confirmación»** (bootstrap o `DELEGADO_R1_06`) | predicado propio de §14.2 paso 3 | **no** |
> | `U` (`turno_pendiente.json`) | **«no hay unidad abierta»** | §14.2 paso 2 | **no** |
> | fichero por-id, entidades, `aventuras/*/meta.json` | su propio predicado (no hay entidad / no hay manifest) | fail-closed si no aplica su contrato | **no** |
> | error de `stat` (permisos, E/S, no regular) | **fail-closed** | nunca se sustituye por `0` | **no** |
>
> **`longitud_fisica(path)`** es la **única** primitiva de medida y vive **aquí** (K4). Su
> definición exacta es la de §12.11 R1-05-82bis; ninguna otra sección reimplementa la regla de
> ausencia. **Prohibido** generalizar «ausente = 0» fuera de las dos filas que lo declaran.

> **R1-05-152 (cobertura contigua, cola ajena y reconstrucción de contexto — autoridad única).**
> **Fórmula única** (usada por §13.1 paso 4-bis y §18.9):
>
> ```
> cubierto(artefacto, desde, hasta) :=
>     concatenación de ventanas DISJUNTAS y CONTIGUAS, cada una probada por
>       (i) una operación/suboperación APPLIED de ESTA unidad, o
>       (ii) la frontera confirmada del predecesor (`U.prueba_manifest`) + el `commit_event`
>     · E : desde `prueba_manifest.evento_confirmado_id` (o inicio) hasta `e_tail`
>     · S : desde `U.sesion_objetivo_frontier` — **SIEMPRE** el stream OBJETIVO, nunca
>           `sesion_predecesora_frontier` — hasta `longitud_fisica(S)`
>     · N : desde `U.fronteras_iniciales.narrativa_bytes` hasta `longitud_fisica(N)`
>     · PREPARED: `sesion_objetivo_frontier` es **obligatoria** en toda unidad que
>       crea/cambia de sesión (`CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`); su ausencia ⇒ NO CUBIERTO
> cualqier byte NO explicado, o cualquier evento VÁLIDO NO reclamado  ->  NO CUBIERTO
>     -> COMMIT BLOQUEADO: `INVALID`/`UNDECIDABLE` + `RECOVERY_REQUIRED`, cero escrituras
> ```
>
> **Cola ajena:** un byte apendado por un tercero fuera de las ventanas de la unidad ⇒ **no
> cubierto** ⇒ bloquear (I-17, matriz H). **Reconstrucción de contexto:** `contexto_de_unidad`
> (§9.7 R1-05-32) es la **única** receta; usa los `SessionFrontier` y las ventanas de esta regla, y
> ningún consumidor de contexto lee `S`/`N` por otro camino (G-21).

### 7.3 `EfectoPersistido`, `Operacion` y `Suboperacion` — UNA sola representación durable de efecto (DV-3/DV-4/DV-5)

#### 7.3.1 `EfectoPersistido` — la **única** representación serializada de un efecto durable

> **R1-05-157 (un efecto ⇒ UN `EfectoPersistido` discriminado por `clase`; DV-3/DV-4/DV-5).** Todo
> efecto durable perteneciente a una operación se representa con **una** estructura serializada,
> `EfectoPersistido`, y **con una sola**. `clase` es el **discriminante** y determina **qué prueba**
> es legal: no existen campos opcionales que permitan combinaciones imposibles
> (`EVENT_BACKED` + `PruebaAppend`, dos pruebas, cero pruebas, dos dueños). La **forma** pydantic
> (unión discriminada, dos modelos, `dict` validado) la elige el PLAN (§20.5 RR-8); la **semántica**
> de abajo **no** es negociable.
>
> ```
> EfectoPersistido := {
>   clase:    "EVENT_BACKED" | "APPEND_BACKED" | "CREATE_BACKED",   # DISCRIMINANTE
>   estado:   "INTENT" | "APPLIED" | "NOT_APPLIED" | "UNDECIDABLE",  # §9.3, R1-05-158
>                                                                 # enum PRODUCTIVO: no existe
>                                                                 # un estado "APPEND" (§9.3)
>   prueba:   PruebaEvento | PruebaAppend | PruebaCreate,          # UNIÓN DISCRIMINADA por `clase`,
>                                                                 # SIEMPRE presente (nunca se omite)
>   replay_envelope: replay_envelope,        # §7.2.3 R1-05-149; OBLIGATORIO (nunca ausente). Su
>                                            # `modo_replay` decide si el efecto es re-despachable
>   artefactos: list[str],                   # rutas RELATIVAS tocadas (diagnóstico/verificación cruzada)
>   # --- metadatos ESTRUCTURADOS del caso (opcionales fuera de su caso) ---
>   escena_origen: str | None,               # sólo `escena.transicionar`
>   escena_destino_normalizada: str | None,  # sólo `escena.transicionar` (autoridad del destino, §13.3)
> }
> ```
>
> | `clase` | prueba **exacta** que le corresponde (y **sólo** ésa) |
> |---|---|
> | `EVENT_BACKED` | **`PruebaEvento`** = `{eventos: [envolvente COMPLETA de cada `Evento` esperado]}` |
> | `APPEND_BACKED` | **`PruebaAppend`** = `{artefacto, offset_inicial, bytes_len, payload_sha256, offset_final_esperado, bytes_canonicos_hex}` (§15.3.1) |
> | `CREATE_BACKED` | **`PruebaCreate`** = `{ruta, id_esperado, contenido_sha256, cabecera_bytes_hex}` (§15.4) |
>
> **Reglas duras (las verifica `validar_U`, §13.2.1.f):**
>
> 1. **`clase` ⇔ tipo de `prueba`.** `EVENT_BACKED` con `PruebaAppend`, `APPEND_BACKED` con
>    `PruebaCreate` y `CREATE_BACKED` con `PruebaEvento` son **`INVALID`**. Exigir el campo de **otra**
>    clase es el defecto DV-4, aquí cerrado por construcción.
> 2. **Una prueba, no cero y no dos.** `prueba` está **SIEMPRE presente** (ningún estado la omite:
>    `estado` sólo toma los cuatro valores productivos de arriba); **dos** pruebas (padre e hijo para
>    el mismo efecto) ⇒ `INVALID` (DV-5).
> 3. **No existe un estado `"APPEND"` — el enum es productivo y cerrado** (R1-05-164). Los únicos
>    estados son `INTENT`, `APPLIED`, `NOT_APPLIED`, `UNDECIDABLE` (tabla de K5 §9.3). `APPEND_BACKED`
>    es una **CLASE** de efecto (el discriminante), **no** un estado: una subop `APPEND_BACKED` se
>    inscribe con `estado = "INTENT"` y `prueba = PruebaAppend` **desde el primer instante** (§9.6
>    R1-05-160, §15.7) — **completa** si el efecto es `REPLAYABLE`, o con lo sellable + el marcador
>    `modo_replay = "RESIDUO_NO_REPLAYABLE_R1_05_104"` si es el residuo de R1-05-104 (§15.3.1).
>    Un `estado` fuera del enum —el literal legado `"APPEND"` incluido— ⇒
>    **`INVALID` siempre** (fail-closed; el formato legado es de R1-06). **No** hay ningún instante
>    serializado en que `prueba` se omita.
> 4. **El `replay_envelope` vive en el mismo sitio que la prueba de su efecto**, exactamente **una**
>    vez (§7.2.3 R1-05-149/7bis-uno), y **nunca** falta: `replay_envelope == null` ⇒ `INVALID`
>    **siempre**. El **discriminante** de replayabilidad es su campo `modo_replay` (§7.2.3), no la
>    presencia/ausencia del sobre ni la de `payload_destino` (SF-3).
> 5. **El binding es completo antes de escribir**: `campaña_id == U.campaña_id`, `turno_tx_id`,
>    `target_logico`, `target_fisico` canónico **relativo** (sin ruta absoluta ni `..`),
>    `dueño_escritor` e identidad (§7.2.3 R1-05-7ter).
> 6. **`CREATE_BACKED` tiene forma REAL, también en suboperación** (FD-1): la creación de la sesión
>    es efecto de **operación** (`Sesion.crear`, §15.4/§12.6) y una suboperación `CREATE_BACKED` es
>    representable con `PruebaCreate` exactamente igual; **no** hay una clase «declarada pero no
>    serializable».

#### 7.3.2 `Operacion` — **contenedor puro** o **dueña de UN efecto** (discriminada)

> **R1-05-158 (una operación es una de DOS cosas, sin ambigüedad — FD-2/DV-5).** Una `Operacion`
> agrupa suboperaciones **y/o** posee **como mucho un** efecto propio. No hay una tercera forma, y
> **no** existe una operación que sea a la vez contenedora y «medio efecto».
>
> | campo | tipo | req | significado |
> |---|---|---|---|
> | `op_id` | `str` (uuid4 hex) | sí | identidad de la operación, generada **antes** de su efecto |
> | `operation_seq` | `int` | sí | ordinal **contiguo desde 0** dentro de `U` (R1-05-13bis), persistido antes del efecto |
> | `nombre` | `str` | sí | `nombre_api` de la tool, o `escena.transicionar`, `cierre_sesion`, `resumen`, `sesion.crear` |
> | `efecto` | `EfectoPersistido \| None` | **sí** (nullable) | **`None` ⇔ operación CONTENEDORA PURA**: no posee efecto propio, no tiene `clase`, no tiene `estado`, no tiene `prueba` y **no se le exige ninguna**. Presente ⇔ la operación **es dueña** de **exactamente un** efecto, con su `clase`/`estado`/`prueba`/sobre **dentro** de este campo |
>
> **Las dos formas, explícitas:**
>
> | forma | cuándo | qué porta | qué **no** existe en ella |
> |---|---|---|---|
> | **(i) CONTENEDORA PURA** (`efecto: null`) | todos los efectos de la operación viven en sus `Suboperacion` (el adaptador agrupa el lote de llamadas de una tool, §9.6.1) | `op_id`, `operation_seq`, `nombre`, `efecto: null`, y sus suboperaciones vía `op_padre` | `clase`, `estado`, `prueba`, `replay_envelope`, artefactos de efecto: **ninguno**. Una prueba inventada aquí es `INVALID` (dos dueños para el mismo efecto, DV-5) |
> | **(ii) DUEÑA DE UN EFECTO** (`efecto: <EfectoPersistido>`) | el efecto es de **nivel de operación** (el append del `user`/`assistant` de `S`, la entrada narrativa de `cierre_sesion`/`resumen`, la creación de la sesión) | su `efecto` completo (clase, estado, prueba, sobre, artefactos) | prueba/estado/clase **fuera** de `efecto`: no hay campos paralelos que puedan discrepar |

> **R1-05-14ter (el contenedor **agrupa**, no duplica: no hay herencia de prueba — DV-5).** La
> relación `Suboperacion.op_padre → Operacion.op_id` es **sólo de pertenencia y orden** (qué
> suboperaciones forman parte de qué operación y en qué secuencia). **No** implica que la
> `Operacion` replique la prueba, el sobre de replay, los bytes esperados ni el evento de sus hijas.
>
> **Regla única:** **un efecto → UN `EfectoPersistido` → un dueño → una prueba**. Si todos los
> efectos concretos de una operación viven en sus suboperaciones, la `Operacion` es **contenedora
> pura** (`efecto: null`) y **no** porta prueba, `clase` ni `estado`. Si la operación tiene
> **además** un efecto **propio**, ese efecto se modela **explícitamente** en `Operacion.efecto`, y
> **no** en una suboperación ficticia.
>
> **Prohibido:** interpretar `op_padre` como «el padre hereda/valida las pruebas de sus hijas»;
> escribir una prueba en el padre **y** en la hija para el **mismo** efecto; crear una `Suboperacion`
> sólo para rellenar un campo de prueba que en realidad es de la operación; y exigir `clase`/`estado`/
> `prueba` a una operación contenedora.

> **R1-05-15 (`APPEND_BACKED` es **byte-replayable**).** `PruebaAppend` conserva **dos** pruebas
> distintas y ambas son obligatorias:
>
> 1. **prueba de aplicación** (identidad, la de §15.3): `{artefacto, offset_inicial, bytes_len,
>    payload_sha256, offset_final_esperado}` — permite decidir `APPLIED`/`NOT_APPLIED` con
>    **sólo leer**. Es la que exige I-2 y la que usa el clasificador;
> 2. **prueba de replay** (`bytes_canonicos_hex`): los bytes que el efecto **escribiría**, para que
>    una operación `NOT_APPLIED` pueda **ejecutarse de verdad** — no «re-apenderse y ver».
>
> **Un solo sitio para la prueba de CADA efecto:** el dueño es el nivel que **representa el efecto**
> (§7.3 R1-05-14ter). Un append de `S`/`N` que es **efecto de operación** vive en
> `Operacion.efecto` (`clase = "APPEND_BACKED"`, `prueba = PruebaAppend`); el append de escena, que es
> **efecto de suboperación**, vive en `Suboperacion.efecto` (§7.4 R1-05-153). Lo que **nunca** ocurre es que el **mismo** efecto
> tenga copia en dos niveles: duplicar los bytes abriría la posibilidad de que discrepasen (dos
> verdades del mismo hecho, I-10 por analogía).
>
> Las tres consecuencias, declaradas:
>
> - **a. Los bytes se construyen y sellan ANTES del efecto, por el RENDERER DEL DUEÑO REAL del
>   stream.** No existe una receta global de serialización ("`model_dump_json()` + `'\n'`" o
>   "`json.dumps(...)` + `'\n'`"): los escritores reales **difieren** y la prueba tiene que ser
>   **byte-idéntica** a lo que el dueño escribe. Se fija:
>
>   > **`bytes_canonicos(artefacto)` := los bytes que produce la función de serialización **pura**
>   > del dueño real de ese stream, con su formato propio.**
>
>   | stream | dueño real | forma real (medida) | renderer normativo |
>   |---|---|---|---|
>   | `S` | `Sesion` | `json.dumps(registro, ensure_ascii=False) + "\n"` — **espaciado por defecto** (`sesion.py:362-368`) | renderer de **registro de sesión** |
>   | `N` | `GestorMemoriaNarrativa` | `entrada.model_dump_json() + "\n"` — **compacto** (`narrativa.py:59-71`) | renderer de **entrada narrativa** |
>
>   El **mismo** renderer produce los bytes de la **prueba** y los bytes del **append**: no se
>   re-serializa en el momento de escribir (§15.3 punto 1). La forma exacta (nombre del módulo y
>   de la función) la fija el PLAN (§20.5 RR-9); lo **no negociable** es: **un** renderer por stream,
>   **puro**, y el **mismo** para probar y para escribir. `payload_sha256 := sha256(bytes_canonicos)`
>   **por construcción**, de modo que `len(bytes_canonicos) == bytes_len` y `offset_inicial +
>   bytes_len == offset_final_esperado`. Físico **UTF-8**; offsets en **bytes**.
> - **b. Todo dato no determinista se sella aqui y se reutiliza tal cual.** El `timestamp` del
>   registro de sesión lo genera hoy `Sesion._append` (`registro.setdefault("timestamp", _ahora())`,
>   `sesion.py:362-366`) y el `id`/`timestamp` de la entrada narrativa los genera `crear_entrada`
>   (`narrativa.py:29-86`). **Prohibido** regenerarlos al replay: el replay **escribe los bytes
>   persistidos**, no vuelve a llamar al constructor. Es el mismo principio que R1-05-7bis exige para
>   el evento de commit, generalizado a `S` y `N`.
> - **c. La operación se hace determinista, no idempotente por suerte.** El replay de una operación
>   `NOT_APPLIED` es una **escritura byte a byte** desde `U`; un crash a mitad deja `size <
>   offset_final_esperado` ⇒ `CORRUPTION` (§15.3), y la resolución de esa corrupción por retirada de
>   la cola es `sanear_cola` (`eventos.py:152-190`, el mismo patrón que `sanear_cola` de `E`).

> **R1-05-17 (completitud de la clase — cuando NO se persisten bytes).** Si una escritura
> `APPEND_BACKED` **no puede** expresarse con bytes canónicos sellados antes del efecto (hoy: un
> `timestamp` cuya fuente no es una entrada determinista, o un `id` que sólo se conoce al apendar),
> entonces esa escritura **no es un efecto re-despachable**: se declara **residuo de R1-05-104**
> (`modo_replay = "RESIDUO_NO_REPLAYABLE_R1_05_104"`, §15.3.1 R1-05-104). Su efecto,
> sin embargo, **sigue siendo requerido** si llegó a tener INTENT durable (K5 §9.3, DV-6): no se
> «marca y se sigue». La resolución es **aborto limpio de la UNIDAD** —o `RECOVERY_REQUIRED` si
> `aborto_limpio_permitido(U)` no se cumple—, nunca «reintentar y verás» y **nunca** un commit
> parcial (§15.8 R1-05-161). Un `APPEND_BACKED` con `modo_replay == "REPLAYABLE"` **sin**
> `bytes_canonicos_hex` es `INVALID` en el preflight de `U` (§13.2.1.f.3); el residuo, en cambio, se
> **declara** (nunca se infiere de la ausencia de bytes).

### 7.4 `Suboperacion`

> **R1-05-14bis (regla ÚNICA de cuándo hay suboperación, y **un solo dueño** de cada prueba —
> ST-4/FD-1/SD-1).** El error que esta cláusula cierra era declarar «una suboperación se clasifica
> **siempre** por sus eventos» **y** a la vez exigir que `escena.transicionar` (que **no emite ningún evento**:
> `escena.py:558-567` sólo llama a `registrar_entrada`) guarde su destino en la suboperación. Ninguna
> `U` canónica del caso escena satisfacía ambas. Se generaliza K3 y se fija **cuándo** hay
> suboperación:
>
> > **Regla única de suboperación.** Una `Suboperacion` representa **UN** efecto concreto, y ese
> > efecto es **exactamente una** de las **tres** clases: `EVENT_BACKED` (una transición del
> > conmutador, §9.6), `APPEND_BACKED` (un apéndice con destino estructurado y ordinal durable
> > dentro de una operación, p. ej. la escena, §7.4 R1-05-153) o `CREATE_BACKED` (la creación de un
> > artefacto nuevo con `PruebaCreate`, §7.4 R1-05-159). **No hay una cuarta clase**, y ninguna de
> > las tres está excluida: la clase de la suboperación es la de **su** efecto, y `Suboperacion.efecto`
> > tiene forma serializada completa para las tres.
>
> **La legalidad de una `Suboperacion` la decide `Suboperacion.efecto`** — su `clase`, su `prueba` y
> su `replay_envelope` — **nunca la clase del efecto de su padre**. Un padre `Operacion` con
> `efecto: null` (contenedora pura) es **plenamente legal** y **no** condiciona a sus hijas
> (§7.3.2 (i), §13.2.1.f.1). Si el padre **además** tiene efecto propio, ese efecto es **independiente**,
> con su propio dueño y su propia prueba; **no** hay herencia en ningún sentido (§7.3 R1-05-14ter).
>
> En consecuencia, **una `Suboperacion` puede ser de cualquiera de las tres clases**
> (`EVENT_BACKED`/`APPEND_BACKED`/`CREATE_BACKED`), y **no** se fabrica un `Evento` ficticio para
> satisfacer un schema. La prueba de cada efecto tiene **un solo dueño** (K3, §15.1):
>
> | efecto | dueño del `EfectoPersistido` | `clase` | `prueba` que le corresponde |
> |---|---|---|---|
> | transición de dominio (eventos del conmutador) | **`Suboperacion.efecto`** (dueño **único** en el nivel que representa el efecto) | `EVENT_BACKED` | `PruebaEvento.eventos` = envolvente completa |
> | apéndice a un stream fuera del conmutador (`S`, `N`) — operación | **`Operacion.efecto`** | `APPEND_BACKED` | `PruebaAppend` completo (§15.3.1) |
> | apéndice de **escena** (`escena.transicionar`) — suboperación | **`Suboperacion.efecto`** | `APPEND_BACKED` | `PruebaAppend` (+ `escena_origen` + `escena_destino_normalizada` del mismo `efecto`) |
> | creación de un artefacto nuevo (`Sesion.crear`) — **efecto de operación** | **`Operacion.efecto`** | `CREATE_BACKED` | `PruebaCreate` = `{ruta, id_esperado, contenido_sha256, cabecera_bytes_hex}` |
> | creación de un artefacto nuevo **inscrita como suboperación** — camino **normativo** de SD-1 | **`Suboperacion.efecto`** | `CREATE_BACKED` | `PruebaCreate` (la misma forma; §7.4 R1-05-159) |

> **R1-05-159bis (productor normativo de una `Suboperacion` — UNO, discriminado por efecto, y el
> ORDEN DE CONSTRUCCIÓN de la identidad — SD-1/SD-2/SF-1).** Que la forma serializada exista no es
> una construcción: hace falta **quién** la escribe y **en qué orden**. El defecto SF-1 es un
> **ciclo**: exigir al llamador un `EfectoPersistido` «ya sellado» cuyo `replay_envelope.identidad`
> contenga `op_id`/`subop_id`, cuando el `subop_id` lo **asigna el propio productor** al inscribir ⇒
> el llamador tendría que adivinar el ordinal. Se fija **un solo productor normativo** cuya firma
> recibe **la clase, los datos de prueba y los datos de replay** (no un `EfectoPersistido` sellado con
> una identidad que aún no existe); los helpers especializados pueden existir, pero **convergen en
> esta misma representación y en este mismo orden**, y ninguno se declara productor universal:
>
> **Orden normativo único (SF-1) — la identidad se deriva ANTES de sellar el sobre:**
>
> ```
> ctx.tx.preparar_suboperacion(op_id, *, clase, nombre, eventos=None, prueba=None,
>                              datos_replay, artefactos,
>                              escena_origen=None, escena_destino_normalizada=None) -> subop_id
>                                  # PRODUCTOR NORMATIVO (los 3 casos, un solo orden)
> 1. validar op_id ∈ U.operaciones                                   # o INVALID; NADA se escribe todavía
> 2. subop_seq := len(U.suboperaciones)   # ordinal DERIVADO de la cardinalidad (§7.2.2, sin contador)
>    subop_id  := f"{turno_tx_id}:{subop_seq}"                      # identidad, EN MEMORIA
> 3. derivar en memoria la identidad del dueño: `identidad := subop_id`
> 4. construir/sellar el `replay_envelope` USANDO esa identidad  # (modo_replay + binding + payload)
> 5. construir la `prueba` de la `clase` (PruebaEvento/PruebaAppend/PruebaCreate)
> 6. construir el `EfectoPersistido` COMPLETO: {clase, estado: "INTENT", prueba, replay_envelope,
>    artefactos, escena_origen, escena_destino_normalizada}       # identidad ya coherente
> 7. construir la `Suboperacion` completa: {subop_id, subop_seq, op_padre: op_id, nombre, efecto}
> 8. añadirla a la SIGUIENTE snapshot de U (append)
> 9. actualizar_pending_atomico_durable(U)   # UNA sola escritura atómica; la subop queda DURABLE
> 10. devolver subop_id                       # SÓLO AHORA el llamador ejecuta el efecto
> ```
>
> **Ventanas de crash (SF-1).** Corte **antes** del paso 9: **no existe** suboperación durable (la
> escritura es atómica) ⇒ no hay efecto que adjudicar. Corte **después** del paso 9: existe la subop
> **completa** (identidad + ordinal + prueba de su clase + sobre sellado + `INTENT`) y es adjudicable
> por su prueba. **No puede existir** un `subop_id` durable ≠ `replay_envelope.identidad`: el productor
> los escribe juntos.
>
> **Invariante (SF-1).** Para **toda** suboperación publicada:
> `subop.id == subop.efecto.replay_envelope.identidad`
> (según el binding normativo §7.2.3 R1-05-7ter). El **productor canónico lo garantiza ANTES de
> publicar `U`**; `validar_U` **sólo lo comprueba** (§13.2.1.f.4-bis), nunca lo repara. Para el
> **residuo** de R1-05-104 (no replayable) la identidad del dueño (`subop_id`/`op_id`) sigue estando
> durable —en `replay_envelope.identidad` y en el propio `subop_id`— aunque el sobre **no** sea
> replayable.
>
> **El productor no fabrica la prueba: la RECIBE como datos de su clase.** La prueba es la de la clase
> del efecto (§7.3.1 regla 1, §15.1) y se sella por quien conoce el caso:
> `EVENT_BACKED` ⇒ `PruebaEvento` (envolventes) + `datos_replay` con `evento_id` y `after_state_esperado`;
> `APPEND_BACKED` ⇒ `PruebaAppend` con bytes canónicos + `datos_replay` con `payload_destino` = esos bytes;
> `CREATE_BACKED` ⇒ `PruebaCreate` + `datos_replay` con `payload_destino` = cabecera. En el **residuo**
> (`modo_replay = "RESIDUO_NO_REPLAYABLE_R1_05_104"`, §15.3.1 R1-05-104) el productor recibe los datos
> sellables y **sin** payload de replay, y lo declara **al inscribir**.
>
> **Prohibido:** una firma que exija al llamador un `EfectoPersistido` **ya sellado con su identidad**
> (exige conocer un `subop_id` no asignado) — es el ciclo SF-1; y una firma que obligue al llamador a
> calcular `subop_seq`/`subop_id` por su cuenta.
>
> Los helpers `preparar_transicion(op_id, *, clase, nombre, eventos, artefactos, datos_replay,
> escena_origen=None, escena_destino_normalizada=None)` — **limitado explícitamente a `EVENT_BACKED`**
> — y `preparar_transicion_create(op_id, *, nombre, prueba: PruebaCreate, artefactos, datos_replay)` —
> **`CREATE_BACKED`** — son **azúcar** de ese productor: aportan los datos de su clase y **convergen**
> en `preparar_suboperacion` (mismo orden, misma identidad derivada internamente, misma publicación
> atómica). **Ninguno** de los dos es productor universal de las tres clases, y ninguno escribe un
> campo espejo de prueba en `U`. **TODOS** convergen: la identidad **nunca** la aporta el llamador.
>
> Reglas duras: **(i)** el `EfectoPersistido` (identidad, ordinal, `estado = "INTENT"`, prueba
> **completa** de su clase, sobre, bindings y metadatos) se persiste **antes** de ejecutar el efecto
> (§9.4, §9.6 R1-05-160, SD-3); **(ii)** el `op_padre` puede ser una contenedora pura
> (`efecto: null`) — la legalidad la da `Suboperacion.efecto`, no el padre (SD-2); **(iii)** la
> recuperación es la del clasificador de la clase del efecto (§15.2-§15.4: ausente ⇒ `NOT_APPLIED` ⇒
> recrear con el `id`/ruta/bytes persistidos; parcial ⇒ `UNDECIDABLE`; divergente ⇒
> `INTEGRITY_ERROR`), **sin** variante por nivel; **(iv)** la prueba tiene **un solo dueño**: el
> `EfectoPersistido` del nivel que representa el efecto. Cuando el efecto de creación es de **nivel de
> operación** (caso de `Sesion.crear`, §9.9 paso 3) se usa `preparar_operacion_efecto` (§20.3
> R1-05-163) con el **mismo** `EfectoPersistido`: los dos caminos son el mismo efecto en dos niveles,
> nunca dos verdades (I-10 por analogía).
>
> **Regla dura de no-duplicación (referencia).** Un efecto durable tiene **exactamente un** portador
> de prueba, y **ningún** campo espejo en otro nivel ni en `U`: el dueño es el `EfectoPersistido` del
> nivel que representa el efecto (§7.3 R1-05-14ter, §7.3.1 R1-05-157.2, §15.1 regla 1).
>
> **Prohibido:** exigir `PruebaEvento` a **toda** suboperación; exigir a una suboperación la prueba de
> **otra** clase; declarar `APPEND_BACKED` «sin prueba propia» en el nivel que representa el efecto;
> y forzar la emisión de un `Evento` que el escritor real no produce.

| campo | tipo | req | significado |
|---|---|---|---|
| `subop_id` | `str` | sí | `f"{turno_tx_id}:{subop_seq}"`; único en `U` |
| `subop_seq` | `int` | sí | ordinal **contiguo desde 0** (R1-05-13bis); **es el orden del protocolo** (§7.6) |
| `op_padre` | `str` | sí | `op_id` que la contiene. Relación **sólo de pertenencia y orden**, **sin** herencia de prueba (§7.3 R1-05-14ter) |
| `nombre` | `str` | sí | `hp_xp.aplicar_daño`, `escena.transicionar`, … |
| `efecto` | `EfectoPersistido` (§7.3.1) | **sí** (siempre, y **completo** desde su inscripción) | el efecto **concreto** que esta suboperación representa, con su `clase`/`estado`/`prueba`/sobre **dentro**. `clase` determina **exactamente** qué prueba es legal; no hay campos paralelos que puedan discrepar. Su **legalidad la decide este campo**, no la del padre (SD-2) |
| `escena_origen` | `str \| None` | — | **dentro** de `efecto`: coherencia de la cadena A→B→C; **no** elige destino |
| `escena_destino_normalizada` | `str \| None` | — | **dentro** de `efecto`: presente **sólo** si `nombre == "escena.transicionar"`; es la **autoridad** del destino (§13.3) |

> **R1-05-159 (una suboperación `CREATE_BACKED` es **serializable** — FD-1).** La doctrina «una
> suboperación puede ser de cualquiera de las tres clases» era **inconstruible** para
> `CREATE_BACKED`: no había campo de prueba de creación. Con `Suboperacion.efecto` de
> `clase == "CREATE_BACKED"` la forma existe y es **la misma** que en el nivel de operación:
> `prueba = PruebaCreate = {ruta, id_esperado, contenido_sha256, cabecera_bytes_hex}`, sellada
> **antes** del efecto, con su `replay_envelope` de clase `CREATE_BACKED` (`target_fisico` =
> ruta canónica, `payload_destino` = bytes de la cabecera). El clasificador es el de §15.4, sin
> variante por nivel. **Ninguna** clase queda declarada sin representación serializada, y el
> round-trip `U → JSON → U` de esa subop valida (oráculo FD-1, §24).

> **R1-05-153 (`escena.transicionar` se inscribe como suboperación `APPEND_BACKED` con SU prueba y
> su ordinal durable — ST-4/ST-9).** El efecto real de `escena.transicionar` (`escena.py:558-567`) es
> **un apéndice a `N`**: no emite ningún evento, así que **no** puede clasificarse como
> `EVENT_BACKED` y **no** se le inventa uno. Se inscribe:
>
> 1. **`efecto.clase = "APPEND_BACKED"`**, con su **`efecto.prueba` = `PruebaAppend`** de la
>    entrada que va a escribir (renderer del dueño real de `N`, §7.3 R1-05-15.a), **sellada antes del
>    efecto**;
> 2. **`escena_destino_normalizada` estructurada** (el valor que la tool normalizó con
>    `normalizar_destino`, `escena.py:263-273`), persistida **antes** del efecto;
> 3. **ordinal durable** (`subop_seq`, base 0, §7.2.2);
> 4. **`APPLIED` derivable de SU prueba real**: la ventana de bytes en `N` (`sha256` de la ventana ==
>    `payload_sha256`, §15.3). Nunca de un evento que no existe.
>
> Caso gemelo, igual de explícito: una suboperación **`CREATE_BACKED`** se inscribe con
> `efecto.clase = "CREATE_BACKED"` + `efecto.prueba = PruebaCreate` (§7.4 R1-05-159). Las tres
> clases tienen, por tanto, **forma serializada completa** en los dos niveles.
>
> **La escena se elige por suboperaciones `APPLIED`, no por contador ni por evento** (§13.3
> R1-05-89); la suboperación es **el** portador del destino, y `M.escena_actual` se materializa sólo
> en el COMMIT (R1-05-146).

> **R1-05-18 (`escena_destino` es **estructurado** y durable).** El destino normalizado de
> `escena.transicionar` es hoy un **tag** dentro de `tags` (`escena.py:558-567`:
> `tags=["transicion", destino_normalizado, enfoque, personaje_id]`) y un **texto libre** en
> `titulo` — ninguno de los dos es un campo estructurado que un lector pueda validar
> (`narrativa.py:29-42`, `EntradaNarrativa` **no** tiene campo de destino). R1-05 fija, como
> contrato **versionado de R1-05** (no del esquema `EntradaNarrativa`, que **no** cambia — §22.1):
>
> ```
> EntradaNarrativa.tipo == "transicion_escena"
>   ⇒ tags[0] == "transicion"            (marcador de familia, ya existente)
>   ⇒ tags[1] == escena_destino_normalizada   (POSICIÓN FIJA = autoridad estructurada)
> ```
>
> - `escena_destino_normalizada` debe **validar** contra el mismo normalizador que lo produjo
>   (`normalizar_destino`, `escena.py:263-273`) y ser **no vacío**.
> - El `titulo` y el contenido siguen siendo **prosa** (no se parsean jamás), y `tags[2]`/`tags[3]`
>   siguen siendo `enfoque`/`personaje_id`.
> - El **COMMIT** no lee `N` para el destino: usa `Suboperacion.escena_destino_normalizada` (§13.3).
>   `N` se lee **sólo** en la admisión (§14.2 paso 8), para comprobar que `M.escena_actual` es el
>   destino de la **última** entrada `transicion_escena` confirmada.
> - Una entrada `transicion_escena` **sin** `tags[1]`, con `tags[1]` vacío, o con un `tags[1]` que
>   **no** es un destino normalizado ⇒ **frontera de `N` inválida** ⇒ `RECOVERY_REQUIRED`. **Nunca**
>   se cae al texto libre ni se adivina por `titulo`.
>
> **Compatibilidad (los cinco tests de §13.3 se conservan):** el cambio es **aditivo** —
> `escena.transicionar` ya escribe ese tag hoy, así que la regla **no cambia ninguna entrada** ya
> escrita ni el `ResultadoHerramienta`; lo que cambia es que la posición pasa a ser **normativa** y
> **validada**. Los cinco tests `TestNoModificaEstado` (`tests/test_escena_transicionar_f5101.py:374-407`)
> asertan sobre `r.datos` y siguen verdes sin editarse.

### 7.5 Identidad: `turno` vs `turno_tx_id`

> **R1-05-19.** Se **separan** dos magnitudes que no comparten significado:
>
> - `EstadoPartida.turno` = **contador de turnos conversacionales confirmados**. Es una magnitud del
>   **juego**. Sólo avanza en el COMMIT de una unidad `tipo_unidad == "NORMAL"`.
> - `turno_pendiente.turno_tx_id` = **identidad de transacción** de la unidad. Es un asunto de
>   **recuperación**. Se genera para **toda** unidad, mueva o no el contador.
>
> **Prohibido** derivar la identidad del commit del contador. Con la clave derivada del contador,
> dos unidades administrativas del mismo turno (`/tool` dos veces, `/nueva` y `/cerrar`)
> compartirían identidad y el evento de commit colisionaría. Con `turno_tx_id` la colisión es
> **inconstruible** porque la clave no es el contador.

El id del evento canónico de commit deriva de la unidad (§13.1), con **una sola** fórmula para **todas** las clases:

```
evento_commit_id := uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:commit").hex
```

`NAMESPACE_R1_05` es una constante **en código**, no derivada del repo, la campaña ni el reloj.

> **R1-05-19bis (una sola fórmula de `commit_event_id`; sufijo único `:commit`).** **Todas** las
> unidades —incluido `CONTROL_BOOTSTRAP` y la reconciliación in-place— usan el sufijo **`:commit`**. La
> redacción anterior de §12.10 escribía `:bootstrap`, una **segunda** fórmula para el mismo hecho
> (PB-14). Queda **revocada**: el sufijo no depende de la clase de unidad. Con `:commit` único,
> un reintento recomputa el **mismo** `id` (R1-05-31) y dos unidades distintas **nunca** colisionan
> (`turno_tx_id` ya es único).
>
> **Tipos del `commit_event.tipo` por clase de unidad** (el tipo es el **nombre del hecho**, no un
> evento aparte):
>
> | clase de unidad | `commit_event.tipo` |
> |---|---|
> | `NORMAL` | `turno_confirmado` |
> | `TOOL` | `turno_confirmado` |
> | `CONTROL_NUEVA` | `sesion_activada` |
> | `CONTROL_CIERRE` | `turno_confirmado` |
> | `CONTROL_BOOTSTRAP` | `estado_inicializado` |
>
> Es la **tabla autoritativa única** de tipos de commit; ninguna otra sección la redefine.
>
> **R1-05-19ter (un tipo de commit por clase, sin excepciones; FD-6/D2).** El tipo
> `estado_reconciliado` que una versión anterior asignaba a la reconciliación in-place queda
> **revocado** y **eliminado** de la semántica normativa: la reconciliación es un **procedimiento de
> recuperación** que devuelve la unidad a su ciclo normal (§16.5 R1-05-116/R1-05-162), **no** un
> hecho del mundo y **no** una sexta clase. El commit de una unidad recuperada es el de **SU** clase,
> con el **mismo** `id` derivado del `turno_tx_id` (R1-05-19bis) y el **mismo** evento canónico de
> §13.1.1. Ninguna otra sección puede declarar un tipo de commit fuera de esta tabla (G-29).

### 7.6 Ordinal durable
> **R1-05-20.** `operation_seq` y `subop_seq` se asignan y **publican** en `U` **antes** del efecto
> correspondiente, en la **misma** escritura atómica que inscribe la operación/suboperación. Un
> ordinal que no esté durable antes de su efecto **no es un ordinal**. Su contrato completo
> (contigüidad, base `0`, sin duplicados, reutilización en reintento) está en R1-05-13bis,
> **definición única**; esta sección sólo fija **cuándo** se publica.
>
> **R1-05-21.** **Ningún** orden del protocolo se deriva de `timestamp`, `st_mtime`, ni del orden de
> directorio. Toda decisión de orden usa `*_seq`. `M.turno` **no** participa de ninguna identidad
> de operación.
>
> **R1-05-22 (`commit_event_orden` SÍ tiene lector, en CLASE-B).** En `CLASE-B` el COMMIT **exige**
> `commit_event_orden == len(suboperaciones) - 1` si la unidad tiene suboperaciones, y `== 0` si no las
> tiene (el valor neutro: no hay ordinal asignado). Es lo que prueba que el `TARGET` sellado en
> `PREPARAR_COMMIT` corresponde a la **misma** evidencia que la clasificación lee (§13.2.1.c). Es un
> valor **derivado del nº de inscripciones** (§7.2.2), **no** de `max(subop_seq de las APPLIED)`: una
> suboperación `NOT_APPLIED` **trailing** no lo baja (esa igualdad era el defecto de ST-1). Un
> `commit_event_orden` incoherente ⇒ `INVALID` ⇒ `RECOVERY_REQUIRED`. En `CLASE-A` la clave **no
> existe** (R1-05-4) y por tanto no participa.

---

## 8. Invariantes

| id | invariante | prueba |
|---|---|---|
| **I-1** | **Todo efecto va precedido de un `U` durable.** Ningún camino productivo escribe un efecto de dominio sin que exista `U` con `fsync`. | §19.6 cierra la única vía que lo esquivaría (`transiciones=None`); el borde construye el conmutador (`bucle.py:246-251`) |
| **I-2** | **Toda operación tiene identidad y prueba durable que la clasifica tras un crash en `APPLIED` o `NOT_APPLIED`, sin reloj, sin `mtime`, sin heurística y sin re-ejecutar.** | §15.1: tres clases cubren las **16** escrituras auditadas (§15.5); cada clasificador es un predicado total |
| **I-3** | **Mientras `U` existe, ninguna otra unidad arranca.** Existe **un** predicado de admisión (§14.2) y **todos** los puntos de entrada externos lo invocan (§10.1). | §10.2 |
| **I-4** | **`U` se retira sólo después de que `M` represente durablemente el nuevo punto confirmado.** | §13.1 paso 9: se verifica `M` == `TARGET` y `tail(E) == evento_commit_id` **antes** del `unlink` (paso 10) |
| **I-5** | **`U` ausente ⇒ las fronteras físicas autoritativas coinciden con las confirmadas.** La integridad **no** se infiere de la ausencia del coordinador: se **mide**. | §14.2 pasos 4-7 (validación estricta de `E` a EOF y fronteras exactas de `S`/`N`) |
| **I-6** | **El commit es exactly-once observable.** Un reintento con `M == TARGET` no despacha, no apenda, no incrementa. | §13.2 (clasificación) y §13.6 (idempotencia) |
| **I-7** | **Ninguna operación `APPLIED` se re-despacha.** | §15.4 |
| **I-8** | **Ningún efecto cruza el límite de campaña.** Toda operación escribe en `U.campaña_id`. | §11.2 |
| **I-9** | **La escena materializada es el destino de la última suboperación `APPLIED` de escena por `subop_seq`.** | §13.3 |
| **I-10** | **Ningún estado de dominio se escribe fuera del camino normativo** (`turno.confirmar` → conmutador → `M`). | §20.2, §19.6 |
| **I-11** | **Una petición inválida de forma puramente decidible produce cero escrituras** (medido desde la admisión de **esa** petición, §11.1 R1-05-44bis). | §11.3 |
| **I-12** | **El bootstrap no clasifica como nuevo un storage con historia.** | §12.3 |
| **I-13** | **`M` ausente ⇒ sólo `CONTROL_BOOTSTRAP`.** Nunca `NORMAL`/`TOOL` sobre un manifest inexistente. | §14.2 paso 3 |
| **I-14** | **Una unidad `CLASE-A` no salta a preparar el commit**: primero reconcilia y completa todos los efectos con INTENT durable (todos requeridos), **en toda clase de unidad**, no sólo bootstrap. | §9.11, §12.7, §13.2.1 |
| **I-15** | **La forma de `U` es discriminada y disjunta**: `CLASE-A` ⇔ las tres claves `commit_event*` **ausentes**; `CLASE-B` ⇔ las tres **presentes** y coherentes; cualquier otra combinación (incluido `null`) ⇒ `INVALID`. Nunca dos veredictos para el mismo disco. | §7.2.1, §13.2.1 |
| **I-16** | **`PREDECESSOR` es demostrable sin memoria de proceso**: `M` vigente == `U.prueba_manifest` **y** `M` inmutable desde el BEGIN (§7.1.1). Una divergencia no es `PREDECESSOR` ni `TARGET` ⇒ `INVALID`. | §7.1.1, §13.2 paso 4-5 |
| **I-17** | **Cobertura contigua de fronteras**: entre `fronteras_iniciales` y la frontera del `TARGET` **no hay ni un byte ni un evento no explicado** por las pruebas de las operaciones de la unidad y el `commit_event`. Cualquier hueco ⇒ `COMMIT` bloqueado (`INVALID`). | §13.1 paso 4-bis, §7.2.4 R1-05-152 |
| **I-18** | **Toda forma serializada que el arranque deba interpretar tiene validador estricto de EOF**: `E` (`validar_eventos_estricto`), `S` (`validar_sesion_estricto`) y `N` (`validar_narrativa_estricta`). «Frontera válida» es **un** predicado, no una redacción. | §14.2 pasos 6-7, §14.3, §16.5 |
| **I-19** | **La serialización de `U` es discriminada y conserva los `null` legítimos**: `exclude_none` recursivo **prohibido**; el round-trip `modelo → JSON → modelo` de un `CLASE-A` con nullable a `null` **valida**. | §7.2.1 R1-05-12, C-43 |
| **I-20** | **Un artefacto ausente se mide como `0` SÓLO si su contrato define «ausencia == stream vacío»**; en el resto, ausencia/error ⇒ fail-closed. Algoritmo y matriz de crash usan la **misma** regla. | §12.11 R1-05-82bis, §13.1 paso 4 |
| **I-21** | **La re-ejecución de una operación es determinista y atada**: el sobre de replay (§7.2.3) más el binding completo (campaña/unidad/target/ruta/escritor) son validados **antes** de escribir; campaña o ruta del llamador jamás se aceptan en un replay. | §7.2.3 R1-05-7bis/R1-05-7ter, §15.4 |
| **I-22** | **Un ordinal no tiene huecos ni duplicados y es contiguo desde `0`**; el próximo ordinal libre se **deriva** de `len(lista)` y **no** se persiste contador. `validar_U` lo rechaza. **Ningún estado durable** (en particular la escena) se deriva del próximo libre. | §7.2.2 R1-05-13bis, §13.2.1.f-bis |
| **I-23** | **La replayabilidad de un efecto es un discriminante DURABLE explícito, nunca una ausencia.** Todo `EfectoPersistido` porta `replay_envelope` con `modo_replay` del enum cerrado: `REPLAYABLE` (FORMA A) o `RESIDUO_NO_REPLAYABLE_R1_05_104` (FORMA B, el residuo declarado de R1-05-104). `replay_envelope == null`, o un sobre `REPLAYABLE` incompleto para su clase, es `INVALID` (corrupción, fail-closed); el residuo **no** se infiere de la ausencia del sobre. | §7.2.3 R1-05-149/7bis-uno regla 1, §13.2.1.f/h, §15.3.1 R1-05-104 |

---

## 9. Protocolo normal

### 9.1 Las cinco clases de unidad

| clase | `tipo_unidad` | punto de entrada | `turno` | ¿abre unidad? |
|---|---|---|---|---|
| turno conversacional | `NORMAL` | `bucle.py:929` → `procesar` (`:511`) → `agente.responder` (`agente.py:326`) | `+1` | **sí** (externa) |
| comando de tool | `TOOL` | `bucle.py:906-907` → `ejecutar_tool_manual` (`:685`) y comandos cómodos (`:909,912,915,918,921`) | `+0` | **sí** (externa) |
| rotación de sesión | `CONTROL_NUEVA` | `bucle.py:897-898` → `nueva_sesion` (`:418`) | `+0` | **sí** (externa) |
| cierre de sesión | `CONTROL_CIERRE` | `bucle.py:900-901` → `cerrar_sesion` (`:517`) | `+0` | **sí** (externa) |
| bootstrap del manifest | `CONTROL_BOOTSTRAP` | arranque cuando `M` está ausente | `+0` (`= 0`) | **sí** (externa) |

> **R1-05-23 (las cinco clases son **el universo cerrado** de `tipo_unidad`).** No hay una sexta y
> **nadie** puede añadirla en implementación: el gate de `U` la rechaza (§13.2.1.b). En particular,
> la **reconciliación** de §16.5 **no** introduce un `tipo_unidad` propio **ni abre una unidad
> nueva**: es un paso interno sobre la `U` **existente**, que conserva **su** `tipo_unidad` y **su**
> `turno_tx_id`; su `commit_event.tipo` es **el de SU clase de unidad** (§7.5, §16.5): la
> reconciliación **no** añade un tipo propio. Un `tipo_unidad`
> fuera del enum ⇒ `INVALID` ⇒ `RECOVERY_REQUIRED`.

### 9.2 Puntos de entrada — clasificación completa

Cacería por AST/grep sobre `src/`, no por recordatorio. Los tres call-sites de `.chat(` son
`agente.py:338`, `memoria/resumen.py:52`, `memoria/cierre_sesion.py:74`. Los cuatro de
`dispatch_api` son `agente.py:270`, `bucle.py:554`, `bucle.py:668`, `bucle.py:811`.

| # | entrada | ruta | clase | abre `U`? |
|---|---|---|---|---|
| 1 | turno conversacional | `bucle.py:929` → `procesar` (`:511`) → `agente.responder` (`:326`) | `NORMAL` | **sí** |
| 2 | `/tool` (mutante o no) | `bucle.py:906-907` → `ejecutar_tool_manual` → `_dispatch_y_formatear` | `TOOL` | **sí** |
| 3 | `/combate` `/turno` `/reacciones` `/ficha` `/estado` | `bucle.py:909,912,915,918,921` → `_dispatch_y_formatear` (`:653`) | `TOOL` | **sí** (mismo camino) |
| 4 | `/nueva` | `bucle.py:897-898` → `nueva_sesion` (`:418`) | `CONTROL_NUEVA` | **sí** |
| 5 | `/cerrar` | `bucle.py:900-901` → `cerrar_sesion` (`:517`) | `CONTROL_CIERRE` | **sí** |
| 6 | bootstrap | arranque con `M` ausente | `CONTROL_BOOTSTRAP` | **sí** |
| 7 | tools invocadas por el agente | `agente.py:270` → `dispatch_api` | — | **NO** (JOIN, §10.4) |
| 8 | `resumen.*` / `sesion.*` como tools del LLM | registradas en `bucle.py:156,158` | — | **NO** (JOIN) |
| 9 | `escena.transicionar` | `bucle.py:171` + `dispatch_api` de 2/3/7 | — | **NO** (JOIN) |
| 10 | reparación al arranque | `bucle.py:378-396` → `transiciones.reparar` (`:390`) | — | **NO** (es `reparar`, no una unidad) |
| 11 | `/guardar` `/continuar` `/debug` `/ayuda` `/salir` | `bucle.py:885-906` | — | **NO** (no escriben `S` ni `M`; se verifica por test de conducta) |

> **R1-05-24.** **Ninguna** de las entradas 7-11 abre unidad. **Toda** operación interna con `U`
> activa **pertenece** a la `turno_tx_id` vigente (§10.4). No hay unidades anidadas.

### 9.3 Máquina de estados de efecto (K5 — clasificación → acción)

```
                        ┌── (prueba de AUSENCIA concluyente) ──> NOT_APPLIED
                        │                                      │
  BEGIN ──> INTENT ─────┤                                      │  ejecutar el sobre
                        │                                      ▼
                        ├── (prueba de EFECTO) ──────────> APPLIED      (re-ejecución exacta)
                        │                                      ▲       ↓ RE-ADJUDICAR prueba
                        └── (sin prueba decidible) ──> UNDECIDABLE ──> RECOVERY_REQUIRED
                                                               │          (fail-closed)
                                      (evidencia nueva) ▲──────┘
                                       APPLIED o NOT_APPLIED
```

> **Una sola decisión antes de ejecutar (SD-5).** Cualquier camino hacia «ejecutar el sobre» pasa
> **primero** por una re-adjudicación de la prueba (§9.3 `RECUPERAR_EFECTO`); el `estado` durable
> de `U` es caché, no autorización.

| estado | significado | salidas |
|---|---|---|
| `INTENT` | el efecto está **durablemente inscrito** en `U` y **aún no adjudicado** como concluido | → `APPLIED` / `NOT_APPLIED` / `UNDECIDABLE` |
| `APPLIED` | la prueba durable demuestra que el efecto **ocurrió exactamente como se planificó** | **terminal** (no se re-ejecuta, I-7) |
| `NOT_APPLIED` | la prueba durable demuestra que el efecto **NO ocurrió** | **no terminal**: si la unidad vive ⇒ `INTENT` (replay + re-adjudicación); si la unidad no puede completarse ⇒ aborto de **unidad** (abajo) |
| `UNDECIDABLE` | ni «ocurrió» ni «no ocurrió» pueden demostrarse | fail-closed: `RECOVERY_REQUIRED`, cero escrituras; sólo con **evidencia nueva** → `APPLIED`/`NOT_APPLIED` |

> **El enum es el de K1 (§7.3.1 regla 3):** `INTENT`/`APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`, productivo y
> cerrado; `APPEND_BACKED` es una **CLASE**, no un estado (un literal `"APPEND"` es formato legado
> inválido ⇒ `INVALID`).

> **R1-05-154 (K5 — clasificación → acción: **una** tabla, **un** significado de `NOT_APPLIED`
> — ST-5/DV-6/FD-4/FD-5).** Se **separa** la **clasificación** (¿qué demuestra la prueba durable?)
> de la **acción** (¿qué hace el protocolo?). `NOT_APPLIED` tiene **un único** significado: **«el
> efecto no ocurrió»**; **no** es «éxito terminal», **no** es «omitir y seguir» y **no** es «commit
> parcial». Toda sección que hable de recuperación **referencia esta tabla** y **no** le da otro
> sentido. Sustituye y **deroga** las redacciones dispersas de §9.11 paso 3, §15.4, §12.7 R1-05-72
> y §15.3.1 R1-05-104 que mezclaban los sentidos.
>
> **Antes de INTENT, un efecto puede no registrarse; después de INTENT durable, es REQUERIDO.** El
> flujo puede decidir **antes** de inscribir un efecto que ese efecto no hace falta; entonces **no se
> registra** (no hay `EfectoPersistido`). Pero una vez que un efecto tiene **INTENT durable** en `U`,
> ese efecto es **requerido por la unidad**: no existe la combinación
> «INTENT durable + `NOT_APPLIED` + opcional + saltar y commitear».
>
> | clasificación | contexto | **acción única** |
> |---|---|---|
> | **`APPLIED`** | cualquier caso | **no** re-ejecutar; marcar y continuar (§15.4). El efecto tampoco se re-adjudica |
> | **`NOT_APPLIED`** | efecto con **INTENT durable** que resulta **re-despachable** (sobre completo), unidad viva | **RE-ADJUDICAR PRIMERO** la prueba del efecto contra el disco AHORA; **sólo si** esa adjudicación **sigue** dando `NOT_APPLIED` ⇒ ejecutar **exactamente** el `replay_envelope` (§7.2.3) y **RE-ADJUDICAR** otra vez, persistiendo el `estado` durable (§15.1) |
> | **`NOT_APPLIED`** | efecto con **INTENT durable** que resulta **no replayable** (`replay_envelope.modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"`, R1-05-104) | **aborto limpio de la UNIDAD** (abajo) si `aborto_limpio_permitido(U)`; si no, `RECOVERY_REQUIRED` con el efecto señalado. **Nunca** «reintentar y verás». **Nunca** se infiere de la ausencia del sobre: un sobre `REPLAYABLE` incompleto o ausente es **`INVALID` (corrupción)**, no esta fila |
> | **`NOT_APPLIED`** | **tras el replay**: la prueba **sigue** mostrando ausencia | **no** se puede PREPARAR: `RECOVERY_REQUIRED` (o el retry que fije el contrato del caso). El efecto es requerido y **no** está aplicado |
> | **`UNDECIDABLE`** | cualquier caso | **fail-closed**: `RECOVERY_REQUIRED`, cero escrituras (la recuperación pudo progresar hasta aquí, R1-05-44bis) |
>
> **La PRUEBA decide antes de que se ejecute nada (SD-5, lo que cierra el doble replay).** El `estado`
> durable de `U` es una **caché**, no una autorización: `estado == "NOT_APPLIED"` **no** autoriza por
> sí solo una segunda escritura. La recuperación de **cualquier** efecto empieza **siempre** por
> **adjudicar la prueba contra la realidad actual**; sólo si esa adjudicación **vuelve a dar**
> `NOT_APPLIED` se ejecuta el sobre, y tras ejecutarlo se **re-adjudica** y se **persiste** el
> resultado. Algoritmo **único** (vale para las cinco clases y para los tres clasificadores de K3):
>
> ```
> RECUPERAR_EFECTO(U, efecto):
> 1. adjudicar la prueba del efecto contra el disco AHORA (K3 §15.1-§15.4)   # PRIMERO, SIEMPRE
>      · APPLIED      -> si `U` no lo refleja, persistir `estado := "APPLIED"` (una escritura atómica);
>                        NO hay replay (I-7, G-36)
>      · NOT_APPLIED  -> ir a (2)
>      · UNDECIDABLE  -> PARAR: `RECOVERY_REQUIRED`, cero escrituras (fail-closed)
> 2. la prueba SIGUE mostrando ausencia: ejecutar EXACTAMENTE el `replay_envelope`
>      (mismos bytes / mismo `event_id` / mismo binding; §7.2.3)
> 3. RE-ADJUDICAR la prueba (otra vez) y persistir el `estado` durable en `U`:
>      · APPLIED      -> seguir; `PREPARE` cuando proceda
>      · NOT_APPLIED  -> NO se puede PREPARAR (fila 4 de la tabla; retry del contrato o aborto)
>      · UNDECIDABLE  -> `RECOVERY_REQUIRED`, fail-closed
> ```
>
> **Prohibido** el orden «leer `estado == NOT_APPLIED` ⇒ ejecutar el sobre» sin el paso 1: es
> exactamente la ventana de crash «replay correcto ⇒ `SIGKILL` antes del `fsync` de la
> re-adjudicación ⇒ reinicio» y produce una **segunda** ejecución del efecto (doble apéndice en
> `S`/`N`, doble recreación, doble despacho de evento). **Un solo algoritmo**, sin variante por
> clase de unidad, y **ninguna** sección fuera de K5 puede declarar otro orden.
>
> **Transición durable obligatoria tras el replay (FD-4, lo que cierra DV-6).** El replay **no**
> termina el caso: termina en **re-adjudicación** y, si la prueba ahora demuestra el efecto, en la
> **persistencia durable** de `estado := "APPLIED"` en el `EfectoPersistido` de su dueño, en la
> **misma** forma serializada de `U` (§7.2.1). Sin ese paso, `U` seguiría diciendo `NOT_APPLIED`
> sobre un efecto ya escrito, y el siguiente arranque lo volvería a re-ejecutar
> (**duplicación**). El algoritmo de la ventana:
>
> ```
> RESOLVER_EFECTO_NO_APLICADO(U, efecto):     # = RECUPERAR_EFECTO (arriba); un solo algoritmo
> 1. RE-ADJUDICAR la prueba del efecto (§15.1) contra el disco AHORA
>      · prueba muestra el efecto        -> APPLIED   (persistir si `U` no lo refleja; SIN replay)
>      · prueba sigue mostrando ausencia -> NOT_APPLIED: ir a (2)
>      · prueba incoherente              -> UNDECIDABLE: RECOVERY_REQUIRED (fail-closed)
> 2. ejecutar EXACTAMENTE el `replay_envelope` (mismos bytes / mismo event_id / mismo binding)
> 3. RE-ADJUDICAR otra vez y persistir `estado` durable en `U`
> ```
>
> **Crash DESPUÉS del replay y ANTES de persistir `APPLIED` (obligatorio, FD-4).** `U` dice
> `NOT_APPLIED`, el replay ya produjo el efecto y un `SIGKILL` llega antes del `fsync` de la
> re-adjudicación. **Prohibido** re-ejecutar a ciegas por leer el estado viejo: al reiniciar se
> **re-adjudica la prueba PRIMERO**; la prueba ya muestra el efecto ⇒ `APPLIED` y **ningún segundo
> replay** (I-7, G-36). El estado durable viejo **no** autoriza una segunda escritura: la prueba es
> el juez y el estado es su caché.
>
> **Regla dura de completitud:** todo efecto inscrito con `INTENT` durable es **requerido**; **no** hay
> campo `required: bool` (ni equivalente) que haga un efecto con INTENT «opcional y saltable»: un
> efecto registrado nunca se salta. Lo que era «opcional» es una decisión **pre-INTENT** de **no
> inscribir** el efecto. El único modo de abandonar un efecto ya inscrito es el **aborto de la
> unidad entera** (abajo) — nunca «saltar y commitear».
>
> **Gate de `PREPARE` (la ÚNICA condición de legalidad de preparar; FD-5).** `PREPARE` —y con él la
> transición `CLASE-A → CLASE-B`— es legal **sólo** si **todos** los `EfectoPersistido` de `U` están
> `APPLIED`. Con **cualquier** efecto en `INTENT`, `NOT_APPLIED` o `UNDECIDABLE` **no** se
> construye `TARGET` ni `commit_event` y **no** se escribe `M`: se aplica la acción de la tabla de
> arriba (replay exacto + re-adjudicación, aborto de la unidad entera, o `RECOVERY_REQUIRED`). **No
> existe** el commit parcial (§15.8 R1-05-161); **no** existe un efecto opcional tras `INTENT`.
>
> **El aborto limpio es una decisión de UNIDAD, no un estado de efecto.** El predicado
> completo (una conjunción; el fallo de cualquier cláusula ⇒ **no** hay aborto limpio, se reanuda
> o se falla cerrado):
>
> ```
> aborto_limpio_permitido(U)      # predicado CERRADO y OBSERVABLE: sin política externa (SD-7)
>   ⇔  tipo_unidad ∈ {TOOL, CONTROL_CIERRE}          # set CERRADO, por tipo (abajo)
>   ∧  (1) la unidad está OPEN (CLASE-A; no ha preparado commit)
>   ∧  (2) ningún efecto de U está APPLIED y ninguno está UNDECIDABLE
>   ∧  (3) TODOS los efectos inscritos están DEMOSTRABLEMENTE NOT_APPLIED
>   ∧  (3-bis) NINGÚN efecto inscrito tiene ruta de replay VÁLIDA (abajo: `replayable(efecto)`)
>   ∧  (4) ninguna cola durable ni artefacto atribuible a esta unidad está presente/aplicado
>          (fronteras físicas ⊆ U.fronteras_iniciales; ninguna ventana de la unidad escrita;
>           ninguna `CREATE_BACKED` APPLIED)
>   ∧  (5) `commit_event` AUSENTE (nunca se publicó el bloque PREPARED) y `M` == `U.prueba_manifest`
>          (el predecesor intacto: no hay TARGET ni commit_event publicados)
>   => abandonar la UNIDAD ENTERA: unlink U ; fsync(dir) ; sin COMMIT ; sin tocar M
> ```
>
> **Precedencia NORMATIVA entre REPLAY y ABORTO LIMPIO (SD-7/SE-6/SF-3; sin «preferencia» y sin
> exigir cero efectos inscritos).** El orden es **uno** y determinista: **(1)** se adjudican **todos**
> los efectos (`RECUPERAR_EFECTO`); **(2)** si algún efecto inscrito está `NOT_APPLIED` **y** es
> `replayable` (`modo_replay = REPLAYABLE`) ⇒ la **única** acción es **RECUPERAR/REPLAY** +
> **re-adjudicación durable** — el aborto limpio **no es elegible** (la cláusula (3-bis) es falsa);
> **(3)** si existen **únicamente** efectos bajo el **residuo declarado de R1-05-104** (`modo_replay =
> RESIDUO…`), **demostrablemente `NOT_APPLIED`**, y se cumple el resto del predicado cerrado ⇒ el
> aborto limpio **puede ser elegible** según K5 — **no** se exige «cero efectos inscritos»: el residuo
> declarado es exactamente la clase estrecha que sí lo permite; **(4)** si el residuo **no** satisface
> completamente el predicado cerrado ⇒ `RECOVERY_REQUIRED`, cero escrituras; **(5)** un efecto
> `APPLIED` o `UNDECIDABLE` no inventa un clean-abort: se aplican sus reglas existentes
> (`APPLIED` ⇒ no se re-ejecuta; `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED`, fail-closed). Un mismo disco
> produce **una sola** acción.
>
> **`replayable(efecto)` es OBSERVABLE por el DISCRIMINANTE DURABLE, no por la ausencia del sobre (SD-7/SE-6/SF-3).**
> Un efecto es `replayable` **si y sólo si** su `EfectoPersistido.replay_envelope.modo_replay == "REPLAYABLE"`
> (§7.2.3 R1-05-149) **y** ese sobre es completo y válido para su clase (§7.2.3 R1-05-7ter +
> §13.2.1.h); con él la re-ejecución es determinista. Si `modo_replay ==
> "RESIDUO_NO_REPLAYABLE_R1_05_104"` el efecto es el **residuo declarado** de R1-05-104 y **nunca**
> es replayable (aborto de unidad o `RECOVERY_REQUIRED`). **Un sobre ausente o un sobre `REPLAYABLE`
> incompleto NO es residuo: es `INVALID` (corrupción)** — no llega a K5, fail-closed. Es la **misma**
> distinción que ya usan la matriz A8 (`modo_replay = REPLAYABLE` ⇒ replay) y la A9
> (`modo_replay = RESIDUO…` ⇒ aborto/`RECOVERY_REQUIRED`), y la que usaba antes la ausencia de sobre:
> una sola lectura del mismo disco ⇒ **una sola** acción. Para un efecto **inscrito y replayable** el
> aborto limpio es **inelegible** por la cláusula (3-bis), no por política: el aborto limpio con
> efectos inscritos existe **sólo** para el residuo declarado.
>
> **(0) El set de tipos es CERRADO y enumera, no delega.** La condición `(5) la política lo permite`
> de la redacción anterior **se elimina**: una política no es un observable y hacía que el **mismo**
> disco produjera dos acciones (`unlink U` o `RECOVERY_REQUIRED`). El universo se fija en la cláusula
> (0) y **ningún** runtime, PLAN ni operador puede ampliarlo:
>
> | `tipo_unidad` | ¿aborto limpio? | por qué |
> |---|---|---|
> | `TOOL` | **sí** | unidad administrativa sin rotación de sesión: sus efectos son apéndices a `S` (y subops de dominio), todos `NOT_APPLIED` por (3); descartarla deja el disco **exactamente** como antes del BEGIN |
> | `CONTROL_CIERRE` | **sí** | íd.: el cierre abandona y el predecesor sigue siendo el vigente |
> | `NORMAL` | **no** | contiene el turno conversacional del jugador (`S.user`): abandonarlo perdería el mensaje y su `turno_base`; se reanuda por replay o se falla cerrado |
> | `CONTROL_NUEVA` | **no** | puede haber creado `S2` (`CREATE_BACKED`); si la creación no está `APPLIED` el artefacto no existe y **igual** el desenlace es reanudar/fail-closed antes que introducir un cuarto camino; si está `APPLIED`, lo bloquea (4) |
> | `CONTROL_BOOTSTRAP` | **no** | un aborto aquí re-abre el bootstrap sobre un storage que ya escribió; su resolución es fail-closed (R1-06) |
>
> El predicado es **una conjunción de observables de disco** (fase serializada, estados de efecto,
> fronteras físicas, presencia de `commit_event`, igualdad `M` == `prueba_manifest`, `tipo_unidad`):
> el **mismo** disco produce **una sola** acción, y ningún punto de la SPEC puede condicionarla a una
> decisión externa.
>
> **Un `NOT_APPLIED` individual NO es éxito.** El aborto limpio **no** convierte un efecto
> `NOT_APPLIED` en «aplicado y listo»: sólo puede abandonar la **unidad entera** bajo (0)-(5), y
> **nunca** deja un `TARGET` ni un `M` escrito.
>
> **Prohibido** (lo que ST-5/DV-6/FD-4/FD-5/SD-5/SD-6 cierran): (a) tratar `NOT_APPLIED` como éxito terminal de
> un efecto **con INTENT durable** y seguir al COMMIT; (b) omitir ese efecto `NOT_APPLIED` y cerrar
> igual; (c) preparar un `TARGET` con un efecto **con INTENT** en `NOT_APPLIED`/`UNDECIDABLE` (G-14);
> (d) borrar `U` mientras la unidad tiene un efecto `APPLIED` (rollback inexistente: no se deshace un
> efecto `APPLIED`); (e) declarar un efecto **opcional/saltable** una vez que tiene INTENT durable;
> y (f) **commit parcial**: una unidad con un efecto `INTENT`/`NOT_APPLIED`/`UNDECIDABLE` **no** puede
> declararse «parcialmente confirmada» ni materializar `M` con lo aplicado. **No existe el commit
> parcial** (§15.8 R1-05-161): o todos los efectos inscritos están `APPLIED` y hay COMMIT, o la
> unidad se reanuda por replay, o se abandona entera.

> **R1-05-25 (regla de excepción).** **Prohibido** marcar «abortada» porque Python lanzó una
> excepción. Tras la excepción, el protocolo ejecuta el **mismo** clasificador de §15.1:
>
> | resultado | transición |
> |---|---|
> | prueba presente y ausencia concluyente | `INTENT → NOT_APPLIED` |
> | prueba presente y efecto demostrado | `INTENT → APPLIED` |
> | prueba presente pero incoherente | `INTENT → UNDECIDABLE` + `RECOVERY_REQUIRED` |
> | ningún artefacto de la operación existe todavía | `INTENT → NOT_APPLIED` |
>
> Una excepción **no** es evidencia: es sólo el disparador del clasificador. `bucle.py:671-677`
> seguirá diciendo «mutación posiblemente aplicada», y eso ahora **es verificable** porque `U` dice
> qué operación y con qué prueba. `NOT_APPLIED` aquí **no** cierra el caso: la acción es la de K5
> (§9.3 R1-05-154) — replay del sobre y **re-adjudicación durable** del efecto.

### 9.4 INTENT durable **antes** de todo efecto

> **R1-05-26.** Antes de ejecutar **cualquier** operación con efecto potencial:
> (1) identificar la operación; (2) asignarle `op_id` y su ordinal (`seq := len(U.operaciones)`, §7.2.2); (3) persistir el
> **INTENT** en `U`; (4) persistir el **plan de prueba** de su clase; (5) `fsync` de `U`; (6)
> **sólo entonces** ejecutar el efecto.
>
> **Prohibido**: despachar → efecto → registrar INTENT. El orden `efecto → INTENT` es una
> violación del protocolo, no una implementación más laxa.

Plan de prueba por clase (contenido de `EfectoPersistido.prueba`, §7.3.1): `EVENT_BACKED` ⇒ la
envolvente **completa** de los `Evento` esperados; `APPEND_BACKED` ⇒ `PruebaAppend` =
`{artefacto, offset_inicial, bytes_len, payload_sha256, offset_final_esperado,
bytes_canonicos_hex}` (§15.3.1); `CREATE_BACKED` ⇒ `PruebaCreate` = `{ruta, id_esperado,
contenido_sha256, cabecera_bytes_hex}` (§15.4). Para el **residuo de R1-05-104**, el plan de prueba
de un `APPEND_BACKED` es el **subconjunto sellable** (`artefacto`, `offset_inicial`) + el marcador
`modo_replay = "RESIDUO_NO_REPLAYABLE_R1_05_104"` (§15.3.1 R1-05-104).

> **R1-05-27 (el paso (4) es el que hace replayable el efecto).** Para `APPEND_BACKED`, sellar el
> plan incluye **serializar los bytes** que el efecto escribirá y guardarlos en `U` (§7.3
> R1-05-15), y declarar `replay_envelope.modo_replay = "REPLAYABLE"`. Si esos bytes **no** pueden
> sellarse antes del efecto, el efecto se declara **residuo de R1-05-104**
> (`modo_replay = "RESIDUO_NO_REPLAYABLE_R1_05_104"`, §15.3.1): su caso es el de la
> fila «con INTENT durable no replayable» de **R1-05-154** (K5 §9.3): **aborto limpio de la unidad**
> si el predicado lo permite — nunca un replay especulativo y **nunca** un commit parcial
> (§15.8 R1-05-161). El residuo se **declara en la inscripción**; **nunca** se infiere de la
> ausencia de `bytes_canonicos_hex` (SF-3).

### 9.5 Incremento de `turno`

> **R1-05-28.** `NORMAL` con COMMIT completado ⇒ `turno := turno_base + 1`. `TOOL`,
> `CONTROL_NUEVA`, `CONTROL_CIERRE`, `CONTROL_BOOTSTRAP` ⇒ `turno := turno_base`.
>
> Evidencia de que una unidad administrativa no es un turno: `bucle.py:660-664` documenta que
> `/tool` «no entra en el historial conversacional que `AgenteDM` reinyecta al LLM». El contador
> mide turnos **conversacionales**.

### 9.6 Suboperaciones: una tool puede hacer 0/1/N transiciones

> **R1-05-29.** Una tool **no sabe de antemano** cuántas transiciones hará. Antes de **cada**
> transición de dominio: se asigna `subop_id`/`subop_seq`, se persiste en `U` la suboperación
> `INTENT` con su **envolvente completa de eventos** (`id`, `timestamp`, `tipo`, …), se hace
> `fsync`, y **sólo entonces** se ejecuta el conmutador con **esos** eventos.
>
> **R1-05-160 (la subop hija de un lote: publicada COMPLETA antes del despacho — una sola escritura, sin campo
> opcional).** La llamada del adaptador es **un lote atómico**: el conmutador escribe su estado y
> apenda los `Evento` **en la misma transición** y **no** permite un «INTENT con la prueba por
> llegar» (escribir la subop con `PruebaEvento` vacía sería un campo opcional que admite la
> combinación imposible «`INTENT` + prueba ausente»). Se fija así, sin ambigüedad:
>
> ```
> preparar_suboperacion(op_id, *, clase, nombre, eventos=None, prueba=None, datos_replay,
>                      artefactos, escena_origen=None, escena_destino_normalizada=None)
>                     # PRODUCTOR NORMATIVO y UNICO (§7.4 R1-05-159bis): los 3 casos, UN orden
> 1. validar op_id ∈ U.operaciones (o INVALID)                          # NADA se escribe todavía
> 2. abrir o reutilizar la OPERACIÓN CONTENEDORA del lote (el adaptador la recibe del dueño):
>      · si `op_id` está ABIERTA en este lote  -> se REUTILIZA (no se crea otra)
>      · si no                                  -> se CREA como CONTENEDORA PURA
>                                                  (`Operacion.efecto = null`, §7.3.2)
>      # la legalidad de la subop la da `Suboperacion.efecto`, NO la clase del padre: un padre
>      # contenedor puro (`efecto: null`, sin `clase`/`estado`/`prueba`) es PLENAMENTE LEGAL (SD-2).
> 3. subop_seq := len(U.suboperaciones) ; subop_id := f"{turno_tx_id}:{subop_seq}"   # EN MEMORIA (SF-1)
> 4. sellar el `replay_envelope` USANDO `identidad := subop_id`  # el ciclo SF-1 se rompe AQUÍ
> 5. construir la `prueba` de la `clase` (PruebaEvento/PruebaAppend/PruebaCreate)
> 6. construir el `EfectoPersistido` COMPLETO: {clase, estado: "INTENT", prueba, replay_envelope,
>    artefactos, escena_origen, escena_destino_normalizada}
> 7. construir la `Suboperacion` completa e inscribirla:
>      {subop_id, subop_seq, op_padre, nombre, efecto}
> 8. publicar TODO `U` en UNA escritura atómica durable (`actualizar_pending_atomico_durable`)
> 9. ENTREGAR el lote al conmutador: escribe el estado y apenda los `Evento` (CON sus `id` preasignados)
> 10. devolver subop_id
> ```
>
> **SF-1 — la identidad se deriva ANTES de sellar el sobre (mismo orden que §7.4 R1-05-159bis).** El
> productor **no** recibe un `EfectoPersistido` ya sellado con su identidad (eso exigiría al llamador
> conocer un `subop_id` no asignado): recibe la **clase** y los **datos** de prueba/replay, y deriva
> `subop_seq`/`subop_id` **en memoria** (paso 3) **antes** de sellar el sobre (paso 4). Invariante:
> `subop.id == subop.efecto.replay_envelope.identidad` **siempre**; el productor lo garantiza antes de
> publicar, `validar_U` sólo lo comprueba (§13.2.1.f.4-bis).
>
> **Azúcar por clase (no productores universales).** `preparar_transicion(op_id, *, nombre, eventos,
> artefactos, datos_replay, escena_origen=None, escena_destino_normalizada=None)` es **de
> `EVENT_BACKED` y sólo de `EVENT_BACKED`**: aporta `clase = "EVENT_BACKED"` y los datos de su clase, y
> **converge** en `preparar_suboperacion` (mismo orden: identidad derivada internamente → sobre sellado
> → `EfectoPersistido` → subop completa → publicación atómica). **No** se declara productor
> universal de las tres clases (era el defecto SE-2: aceptaba sólo eventos mientras el esquema
> admitía `APPEND_BACKED`/`CREATE_BACKED`). **TODOS los caminos convergen**: la identidad del sobre
> **nunca** la aporta el llamador.
>
> **Un solo instante de publicación, con la subop COMPLETA (SD-3).** Los pasos 7 y 8 son **el mismo
> acto durable**: o existe una subop con identidad, ordinal, prueba **completa de su clase**, sobre
> completo y `estado = "INTENT"`, o no existe ninguna. **Prohibido** cualquier orden «inscribir la
> subop incompleta → despachar → rellenar la prueba después»: eso dejaría `U` sin identidad ni prueba
> en la ventana entre el despacho y la segunda escritura, y un efecto podría existir sin sobre que lo
> re-ejecute (ruptura de INTENT-antes-del-efecto, I-1/I-2). **Después de esta cláusula no hay ninguna
> ventana durable en la que una subop despachada carezca de su prueba completa.**
>
> | clase de efecto | qué se sella **antes** de entregar el lote |
> |---|---|
> | `EVENT_BACKED` (subop del lote) | `event_id` **y** `PruebaEvento` (envolvente completa de cada `Evento`) **y** `replay_envelope` (`modo_replay = "REPLAYABLE"`) con `evento_id` ≠ `null` y `after_state_esperado` |
> | `APPEND_BACKED` (subop de escena) | `PruebaAppend` completa **y** `replay_envelope` (`modo_replay = "REPLAYABLE"`) con `target_fisico` canónico y `payload_destino` = bytes exactos |
> | `CREATE_BACKED` (subop, §7.4 R1-05-159bis) | `PruebaCreate` completa **y** `replay_envelope` (`modo_replay = "REPLAYABLE"`) de la clase con `target_fisico` = ruta canónica y `payload_destino` = bytes de cabecera |
> | `APPEND_BACKED` **residuo R1-05-104** | `PruebaAppend` con lo sellable + `replay_envelope` (`modo_replay = "RESIDUO_NO_REPLAYABLE_R1_05_104"`, binding completo, payload de replay nulo): **declarado al inscribir**, antes de todo efecto (§15.3.1 R1-05-104) |
>
> **`APPEND_BACKED` es una CLASE de efecto, no un estado.** El enum de `estado` es **productivo y
> cerrado** (`INTENT`/`APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`, §7.3.1 regla 3): `APPEND_BACKED` es el
> **discriminante** `clase`. Una subop `APPEND_BACKED` se inscribe con `estado = "INTENT"` y
> `PruebaAppend` **completa** desde el primer instante, y es **plenamente legal en suboperación y en
> operación**. **No existe** un estado `"APPEND"`, ni transición hacia o desde él, ni un instante
> serializado con la prueba ausente.
>
> **Ventana de crash de este lote:** un `SIGKILL` **después** del paso 8 y **antes** del paso 9 deja
> `U` publicada con la subop **completa** en `INTENT` y ningún evento en `E`: es el corte clásico
> «INTENT durable, crash antes del dispatch» ⇒ `NOT_APPLIED` **re-despachable** (matriz A1/A8: se
> ejecuta el sobre con el **mismo** `event_id` y se re-adjudica). Un `SIGKILL` **entre** el paso 7 y
> el paso 8 no publica nada (la escritura es atómica); un `SIGKILL` **entre** el paso 3 y el 7 tampoco
> (nada durable). No existe un corte observable con subop despachada y sin prueba.

El punto de inyección es **uno**: el adaptador (`nucleo/mutaciones.py`) — `AdaptadorTransicion.guardar_ficha`
(`:297`), `guardar_combate` (`:320`), `guardar_entidad` (`:340`) y `registrar_evento` (`:379`) son
los **cuatro** métodos públicos por los que una tool mutante alcanza el conmutador. Cada llamada
del adaptador produce **exactamente una** suboperación; N llamadas producen N, con ordinales
crecientes. El conmutador recibe `campaña_id` y los eventos.

### 9.6.1 El handoff exacto de `ctx` a los adaptadores (nuevo, Corrección 1)

> **R1-05-30 (el `ctx` **no** llega a los cuatro métodos del adaptador — hay que hacerlo llegar).**
> Medido en el árbol: los cuatro métodos (`mutaciones.py:297-398`) tienen firma
> `(campaña_id, …, eventos, *, tool|referencia)` y **ningún** parámetro de contexto transaccional;
> `ctx` se queda en `registro.dispatch` (`registro.py:113-118`) y **nunca** baja al adaptador. Un
> protocolo que diga «el contexto viaja en `ctx`» y no fije **cómo** llega al punto donde se
> construye la suboperación **no es implementable**, y elegir la forma en implementación produciría
> exactamente la clase de divergencia que G-10 prohíbe. Se fija la forma **mínima** y **sin estado
> global mutable**:
>
> | # | paso | regla |
> |---|---|---|
> | 1 | construcción | el borde construye **un** `ContextoUnidad` por unidad (§20.3) y lo entrega al despacho en `ctx.tx` |
> | 2 | resolución en la tool | toda tool que vaya a mutar obtiene el handle **de su propio `ctx`** (`ctx.tx`), que `dispatch` ya le pasa (`base.py:36,38`) |
> | 3 | entrega al adaptador | la tool llama `self.transiciones.guardar_*(…, tx=ctx.tx)` — **una** keyword nueva, **obligatoria** en el camino productivo |
> | 4 | uso | el adaptador abre **su** operación contenedora (`tx.preparar_operacion_contenedora(...)`, §20.3 R1-05-163) y luego llama el **productor de suboperación** (`tx.preparar_suboperacion(op_id, *, clase, …, datos_prueba, datos_replay, artefactos)`, o su azúcar de `EVENT_BACKED` `tx.preparar_transicion(...)`) **antes** de `transicion.guardar_*`/`registrar_evento`, usando el `subop_id` devuelto; el productor **deriva la identidad en memoria y sella el sobre con ella** (SF-1) y la subop se publica **COMPLETA** (identidad + prueba de su clase + sobre + `INTENT`) en **una** escritura **antes** del despacho (§15.7 R1-05-160) |
> | 5 | ausencia del handle | `tx is None` en el camino directo (`transiciones=None`, §19.6): se **prohíbe** desde el borde productivo (G-11) y se **tolera** en fixtures |
>
> **Prohibido**: un `ContextoUnidad` global, un `threading.local`, una variable de módulo, o
> «pasarlo por `args`» (contaminaría el esquema de la tool, §20.4 R1-05-129). El handle es un
> **parámetro explícito** de llamada Python, y su ausencia en el camino productivo es un
> **ERROR DE PROGRAMACIÓN**, no un `NOT_APPLIED` silencioso.

Caso crítico (fila A5 de §18.2): crash **antes** de que la tool registre la suboperación B ⇒ B **no
existe** en `U` ⇒ B es «no ocurrió». **Nunca** se repite A (ya `APPLIED`). La ausencia de B **no**
autoriza a re-ejecutar la tool: el COMMIT cierra con A aplicada y B no, que es exactamente lo que
hay en disco.

### 9.7 Protocolo `NORMAL`

```
procesar(texto):
 1. admitir_unidad(c)                        # §14.2; si no ADMITIDO -> cero escrituras, aviso
 2. tx := begin_unidad(tipo="NORMAL", campaña_id=c, sesion_predecesora_id=M.sesion_id,
                       sesion_objetivo_id=M.sesion_id)   # §10.2
 3. op(S.user)                               # APPEND_BACKED: INTENT (CON bytes canónicos sellados, §7.3) -> append -> APPLIED
 4. contexto := contexto_de_unidad(c, M, U)   # R1-05-32: M confirmado + ventanas APPLIED de U
 5. bucle del modelo (`agente.py:338`) y sus tool_calls (`agente.py:420-456`)
      · el contexto se construye SÓLO con el prefijo confirmado + las ventanas APPLIED de `U`
      · cada dispatch_api de la respuesta es un JOIN (§10.4), y su validación de schema es un
        JOIN-FASE-0 (antes del INTENT de la tool, §11.3.1)
      · cada tool de sesión: operación APPEND_BACKED (`tool_call` y `tool_result`)
      · cada transición de dominio: suboperación EVENT_BACKED vía adaptador (§9.6)
 6. op(S.assistant)                          # APPEND_BACKED
 7. COMMIT (§13)                             # turno := turno_base + 1
 8. unlink U ; fsync(dir)
```

> **R1-05-32 (regla de contexto de la unidad activa — la frontera confirmada **no** alcanza).**
> `M.sesion_bytes_confirmados` es la frontera del **predecesor**: el `user` que el paso 3 acaba de
> apendar **está fuera** de ese prefijo (por construcción: `M` sólo se escribe en el COMMIT, §7.1
> R1-05-5). Si el modelo leyera `S[:M.sesion_bytes_confirmados]`, **el prompt actual desaparecería**;
> si leyera `S` entero, se filtrarían colas **no probadas** (bytes de una operación `INTENT` no
> clasificada). Ambas son incorrectas. La definición normativa es:
>
> ```
> contexto_de_unidad(c, M, U) :=
>     S_bytes_conf := S[:M.sesion_bytes_confirmados]                       # prefijo confirmado
>     N_bytes_conf := N[:M.narrativa_bytes_confirmados]
>     E_conf       := E[:posicion_fisica(commit_event_de_M)] = E hasta M.evento_confirmado_id
>     ventanas     := para cada operación de `U` con estado APPLIED, en orden de `operation_seq`,
>                     y SÓLO para artefactos `S`/`N`: los bytes EXACTOS de su ventana
>                     (`bytes_canonicos_hex`, §7.3 R1-05-15) — NO una lectura a ciegas del fichero
>     contexto     := decodificar(S_bytes_conf ‖ ventanas_S en orden)
>                     ‖ decodificar(N_bytes_conf ‖ ventanas_N en orden)
>                     ‖ eventos(E_conf) ‖ bloque de contexto operativo (combates activos)
> ```
>
> Reglas duras:
>
> 1. **La ventana se toma de los bytes sellados en `U`, no del fichero.** Un byte escrito por un
>    tercero o por una operación `INTENT` **no** entra en el contexto: leer el fichero «hasta
>    `st_size`» sería exactamente la absorción que I-17 prohíbe.
> 2. **Orden = `operation_seq`**, nunca posición física ni `timestamp` (§7.6 R1-05-21).
> 3. **Una operación `INTENT` no aporta contexto.** Su efecto no está clasificado; el modelo no ve
>    lo que no se ha probado.
> 4. **El lector de `S` es por bytes y por registros**, no `historial()[:k]` (§15.3 R1-05-37); el
>    recorte por frontera es por **bytes**.
> 5. **Es la única receta.** Cualquier otro camino que alimente al modelo (resumen, cierre de sesión)
>    usa esta misma función: es lo que impide dos definiciones de «el contexto» (G-10 por analogía).

> **R1-05-34 (lo que el residuo de contexto **no** es).** El contexto **no** es un artefacto
> persistido: no hay `contexto.json`, no hay caché con autoridad. Se **recompone** en cada lectura
> desde `(M, U, S, N, E)` y por eso el crash no deja un contexto a medias. La caché sólo es
almacenamiento de proceso (`RR-D16-3` es otro asunto: caché del parseo estricto de `E`).

### 9.8 Protocolo `TOOL`

`/tool` abre **siempre** una unidad `TOOL`, mute o no. La razón **no** es la mutación mecánica: es
que `bucle.py:679-681` registra `tool_call`/`tool_result` en `S` **para todo** comando, y `S` es un
artefacto con frontera confirmada. No existe `/tool` que no escriba `S` cuando hay sesión activa.

```
ejecutar_tool_manual(linea):
  # ---- FASE 0 (pura, cero escrituras) — §11.3 ----
 1. nombre_api, argumentos := parsear_comando_tool(linea)      # bucle.py:91-110
 2. interno := registro.nombre_api_a_interno(nombre_api)       # desconocida -> return
 3. capacidad: INTERNAL y capacidad solicitada EXTERNAL -> HerramientaNoAccesible, return
 4. validar_argumentos_herramienta(registro.obtener(interno), argumentos)   # §20.4
 5. validar identidades ligadas (campaña_id / sesion_id / aventura_id)      # §11.2
 6. precondiciones read-only que NO dependan de efectos                     # §11.3 bloque D
  # ---- fin FASE 0 ----
 7. admitir_unidad(c)
 8. tx := begin_unidad(tipo="TOOL", campaña_id=c, sesion_predecesora_id=M.sesion_id,
                       sesion_objetivo_id=M.sesion_id)
 9. op(S, tool_call)   # INTENT durable -> luego el efecto
10. dispatch_api(nombre_api, ctx=ctx_con_tx(tx), **argumentos)
11. op(S, tool_result) # INTENT durable ANTES del append
12. clasificar TODAS las operaciones y suboperaciones (§15.1) -> sólo terminales
13. COMMIT (turno := turno_base) ; unlink U ; fsync dir
```

Para los **dos** apéndices de sesión se registran **dos** operaciones `APPEND_BACKED` encadenadas: la
segunda tiene `offset_inicial := offset_final_esperado` de la primera. Un crash entre ambas deja la
primera `APPLIED` y la segunda **`INTENT`**; **no hay COMMIT** mientras la segunda no esté `APPLIED`
(SD-6): la segunda es **requerida** (INTENT durable + bytes sellados) y por K5 §9.3 se **re-ejecuta
por sus bytes** (replay determinista) hasta quedar `APPLIED`. **Nunca** se cierra la frontera con
`tool_call` y sin `tool_result`, y **nunca** se inventa el registro que falta. Si la segunda fuese
**residuo declarado** de R1-05-104 (`modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"`), el caso es
aborto limpio de la unidad (o `RECOVERY_REQUIRED`), jamás un commit
parcial (§15.8 R1-05-161).

### 9.9 Protocolo `CONTROL_NUEVA` (`/nueva`)

```
nueva_sesion():
 1. admitir_unidad(c)                 # si no ADMITIDO: no se crea nada (§11.3); self.sesion NO se reasigna
 2. sesion_id_nuevo := "sesion-" + uuid4().hex        # el protocolo decide, NO el reloj
 3. tx := begin_unidad(tipo="CONTROL_NUEVA", sesion_predecesora_id=M.sesion_id,
                       sesion_objetivo_id=sesion_id_nuevo)
      U CLASE-A durable con la operación DUEÑA de UN efecto, en INTENT:
        {op_id, operation_seq, nombre: "sesion.crear",
         efecto: {clase: "CREATE_BACKED", estado: "INTENT",
                  prueba: {ruta, id_esperado, contenido_sha256, cabecera_bytes_hex},
                  replay_envelope: {… clase="CREATE_BACKED", target_fisico=ruta, payload_destino=cabecera_bytes_hex …}}}
      # §7.3.2 (ii): la operación dueña de un efecto lo porta en `efecto`; NO hay campos
      # `clase`/`prueba` hermanos. El `efecto` de la escena es de SUBOPERACIÓN (§7.4 R1-05-153).
      fsync de U
 4. B := crear_sesion_estricta(self.dir_sesiones, id=sesion_id_nuevo, campaña_id=c)   # §12.6
 5. fsync del artefacto creado ; medir la frontera OBJETIVO del stream creado
      F := SessionFrontier(id=sesion_id_nuevo, rol="sesion_objetivo",
                           byte_offset := longitud_fisica(B))      # medida POST-fsync (§12.6 R1-05-66)
 6. re-adjudicar la prueba (§15.4 CREATE_BACKED) contra B y, si sale APPLIED, publicar en UNA sola
    escritura atómica durable el siguiente snapshot de U con AMBAS cosas juntas (R1-05-165):
      · operaciones[…].efecto.estado := "APPLIED"
      · sesion_objetivo_frontier    := F            # la MISMA frontera medida en el paso 5
 7. TARGET: M.sesion_id := U.sesion_objetivo_id (= B.id) ;
           sesion_bytes_confirmados := U.sesion_objetivo_frontier.byte_offset (= F.byte_offset) ;
           turno := turno_base
 8. COMMIT (eventos = [commit_event], §13.1.2 — UNA sola transición para toda clase de unidad)
 9. self.sesion := B ; self._construir_agente()
10. SOLO AHORA el REPL admite input
```

> **R1-05-165 (`APPLIED` y frontera objetivo se publican JUNTOS — SD-4).** Tras el efecto
> `CREATE_BACKED` del objetivo: **(1)** `fsync` del artefacto creado; **(2)** medir la frontera
> objetivo; **(3)** **re-adjudicar** la prueba (§15.4); **(4)** si sale `APPLIED`, construir **en
> memoria** el siguiente snapshot de `U` con `efecto.estado = "APPLIED"` **y**
> `sesion_objetivo_frontier = <frontera medida>`; **(5)** publicar **ese** `U` en **UNA sola
> escritura atómica durable**. **No** se publica `APPLIED` por separado: dos publicaciones dejarían a
> un `SIGKILL` el estado `APPLIED` + frontera objetivo requerida ausente, forma que `validar_U`
> rechaza (§13.2.1.c-bis). **Ventana de crash:** corte **antes** de la publicación ⇒ `U` sigue
> `INTENT`/`NOT_APPLIED` según su estado previo y la recuperación re-adjudica y reconstruye la
> frontera; corte **después** ⇒ `APPLIED` **y** frontera objetivo existen **juntas**. Es **imposible**
> observar durablemente «efecto `CREATE_BACKED` `APPLIED` + frontera objetivo requerida `None`».

`mtime` **no** participa. La frontera del `TARGET` es la de la sesión **objetivo** (K4 §7.2.4), no la
predecesora: la sesión nueva arranca con su propio `SessionFrontier`, medido tras la `CREATE_BACKED`
`APPLIED`. La condición «B existe con sólo cabecera y `M.sesion_id != B`» es huérfana
y su recolección es de R1-06; lo que R1-05 **garantiza** es que la reapertura por colisión
(`sesion.py:225-231`) ya no puede producirla: el id es un `uuid4` y la creación es **estricta**.

> **R1-05-35 (la activación de sesión es **efecto de la unidad**, no evento de commit — cerrado en
> §13.1.2).** La redacción anterior hablaba aquí de un COMMIT «con `sesion_activada` +
> `commit_event`» y de una tool `INTERNAL` `sesion.activar`, **sin** firma, sin envolvente persistida,
> sin orden y sin prueba: era inconstruible frente a un COMMIT universal que despacha
> `turno.confirmar(target, eventos=[commit_event])`. La corrección **elimina** `sesion.activar` y
> fija **una** transición con **una** lista ordenada de eventos en §13.1.2 (R1-05-36). Lo que
> `CONTROL_NUEVA` tiene de propio —crear la sesión y apuntarla en `M`— ya está en los pasos 3-8, y la
> creación es `CREATE_BACKED` con su prueba (§9.9 paso 3, §15.4).

### 9.10 Protocolo `CONTROL_CIERRE` (`/cerrar`)

```
cerrar_sesion():
 1. admitir_unidad(c)
 2. tx := begin_unidad(tipo="CONTROL_CIERRE", campaña_id=c, sesion_predecesora_id=M.sesion_id,
                       sesion_objetivo_id=M.sesion_id)
 3. material := recopilar texto + contexto mecánico            # bucle.py:517-540
 4. LLM de cierre (cierre_sesion.py:74) -> 2 × registrar_entrada (:91, :103)
      · cada `registrar_entrada` es UNA operación APPEND_BACKED con su PruebaAppend COMPLETA
        (artefacto=N, offset_inicial, bytes_len, payload_sha256, offset_final_esperado,
         bytes_canonicos_hex): los bytes y el `timestamp` de la entrada se sellan ANTES del efecto
         (§15.3.1 R1-05-37), y el replay escribe esos bytes sin volver a llamar a `crear_entrada`
      · si el comando invoca al resumidor: LLM (resumen.py:52) -> 1 × registrar_entrada (resumen.py:66)
      · `bitacora.md` va DENTRO de la misma operación como artefacto secundario SIN frontera (§15.5)
 5. clasificar TODAS las operaciones -> terminales
 6. COMMIT (turno := turno_base) ; unlink U ; fsync dir
```

Un crash entre la primera y la segunda entrada narrativa deja la primera `APPLIED` y la segunda
**`INTENT`**: la segunda es **requerida** (INTENT durable + bytes sellados) y, por K5 §9.3, se
**re-ejecuta por sus bytes** (replay determinista) hasta quedar `APPLIED`; **no hay COMMIT** mientras
no lo esté (SD-6). Si fuese **no
replayable**, el caso sería aborto limpio de la unidad —o `RECOVERY_REQUIRED`—, **nunca**
«reintentar y verás» y **nunca** un commit parcial (§15.8 R1-05-161). `resumen.*` y `sesion.*` **no** abren unidad propia: hacen **JOIN** (§10.4).

### 9.11 Ciclo de vida universal de la unidad (K2) — `BEGIN → OPEN → RECONCILE → PREPARE → PREPARED → PREDECESSOR → COMMIT → TARGET → CLEANUP`

> **R1-05-38 (una sola máquina para las CINCO clases — K2).** Éste es el **ciclo de vida canónico**
> de **toda** unidad. **Ninguna** otra sección define una segunda máquina: las diferencias por tipo
> viven en **K6 (§9.12)**.
>
> ```
> BEGIN ──> OPEN (CLASE-A) ──> RECONCILE/COMPLETE OPERATIONS ──> PREPARE ──> PREPARED (CLASE-B)
>                │                      │                            │
>                │                      └── UNDECIDABLE ─┐            └── INVALID ──┐
>                │                                        ▼                          ▼
>                │                                   RECOVERY_REQUIRED          RECOVERY_REQUIRED
>                │                                   (fuera del camino feliz)    (fuera del camino feliz)
>                └── aborto limpio de UNIDAD (K5 §9.3) ──> CLEANUP (unlink U)
>
> PREPARED ──> PREDECESSOR ──> COMMIT ──> TARGET ──> CLEANUP (verificar ; unlink U ; fsync dir)
>                  │                                       ▲
>                  └── TARGET (M ya == TARGET) ────────────┘   # 0 despachos, sólo verificar y limpiar
> ```
>
> `OPEN` = **nombre de la versión serializada** `CLASE-A` (tres claves `commit_event*` omitidas);
> `PREPARED` = `CLASE-B` (las tres presentes). `INVALID`/`RECOVERY_REQUIRED` están **fuera** del
> camino feliz y producen cero escrituras. Sin esta generalización, una unidad `NORMAL`/`TOOL`/`CONTROL_*`
> que crashea **antes** de preparar queda irrecuperable: el arranque la manda al preflight normal
> (§13.2), que exige `commit_event` válido, y su `U` es `CLASE-A` **válida** ⇒ `INVALID` permanente
> (hallazgo SF-7).
>
> ```
> RECUPERAR_UNIDAD(c, U):                  # punto de entrada ÚNICO del arranque, toda clase
> 0. PREPARE GATE (K5 §9.3 R1-05-154, §15.8 R1-05-161): `PREPARE` —y por tanto la transición
>      CLASE-A → CLASE-B— es legal SÓLO si TODOS los `EfectoPersistido` de `U` están `APPLIED`.
>      Con un efecto en `INTENT`, `NOT_APPLIED` o `UNDECIDABLE` NO se prepara: se
>      resuelve por (3) o se falla cerrado. **No existe** el commit parcial.
> 1. validar U (§13.2.1.a-h)             # cualquier violación -> RECOVERY_REQUIRED
> 2. reparar/cerrar P (§13.5)            # R0-03 primero, siempre
> 3. RECONCILE: adjudicar TODOS los `EfectoPersistido` (K5 §9.3, K3 §15.1) con **RECUPERAR_EFECTO**
>      (K5 §9.3: re-adjudicar SIEMPRE antes de ejecutar; un solo algoritmo)
>      · adjudicar cada uno a APPLIED / NOT_APPLIED / UNDECIDABLE
>      · APPLIED -> no re-ejecutar (ni re-adjudicar); si `U` no lo refleja, persistir APPLIED
>      · todo efecto con INTENT durable es REQUERIDO (K5 §9.3 R1-05-154): no hay efecto «opcional»
>        una vez inscrito
>      · NOT_APPLIED y re-despachable (`replay_envelope.modo_replay == "REPLAYABLE"`) ->
>        RE-ADJUDICAR PRIMERO (§9.3, G-36): si la prueba YA muestra el efecto (crash tras un replay
>        previo) => APPLIED y NADA MÁS; si sigue ausente => ejecutar ESE efecto (replay determinista)
>        y RE-ADJUDICAR durable
>      · NOT_APPLIED y NO re-despachable (`modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"`) -> si
>        aborto_limpio_permitido(U): CLEANUP (unlink U, sin COMMIT) ; si no: RECOVERY_REQUIRED con el
>        efecto señalado. Un sobre ausente o `REPLAYABLE` incompleto no llega aquí: lo rechazó (1)
>        por `INVALID` (corrupción, fail-closed)
>      · UNDECIDABLE -> PARAR: RECOVERY_REQUIRED, cero escrituras
> 4. si la unidad es CLASE-A (OPEN):
>      · CONTROL_BOOTSTRAP -> exigir además su regla propia (§12.7, O1-O8) y, si todo aplica,
>        PREPARE (§12.10)
>      · cualquier otra clase -> PREPARE (§13.1.3 → §13.1 pasos 5-7) cuando TODOS los efectos
>        estén adjudicados APPLIED; NO se prepara con un efecto sin adjudicar ni con un efecto
>        en INTENT/NOT_APPLIED/UNDECIDABLE (I-14, G-14, §15.8)
> 5. si la unidad es CLASE-B (PREPARED) -> PREDECESSOR/TARGET (§13.2) y COMMIT (§13.1)
> 6. nunca se abre otra unidad mientras `U` exista (I-3): la recuperación es la ÚNICA acción
>    admitida sobre una campaña con `U` presente
> ```

> **R1-05-39 (la recuperación **es** R1-05, no R1-06).** Adjudicar los efectos propios de la unidad
> **dentro de `U`** (reconciliación **in-place**, §16.5 R1-05-114/116) y preparar/despachar el commit
> pendiente es lo que hace falta para que **el propio**
> commit de R1-05 sea exactly-once (I-6). Sin ello, «unidad abierta» sería indistinguible de «unidad
> irrecuperable». Lo que R1-06 aporta es la **política de producto** sobre los veredictos
> `RECOVERY_REQUIRED` y `DELEGADO_R1_06` (qué se le dice al jugador, cómo se reanuda), **no** la
> capacidad de reconciliar (§4.2, §16.5).
>
> **R1-05-40 (lo que un `CLASE-A` recuperable **no** puede hacer).** Preparar y despachar el commit
> pendiente **no** autoriza a completar efectos que no están probados: los efectos `NOT_APPLIED`
> se ejecutan **con sus bytes/envolventes persistidos** (replay determinista), y los que no son
> replayables se resuelven por la fila correspondiente de **R1-05-154** (K5 §9.3), no «quedando
> terminales» y siguiendo. **Nunca** se re-ejecuta una tool entera para «completar»
> una suboperación ausente (§9.6.1, caso crítico).

### 9.12 Variaciones por tipo de unidad (K6 — autoridad única)

> **R1-05-155 (K6: las diferencias por tipo, en **un solo** sitio — ST-2/ST-4).** La máquina es
> **una** (§9.11); **sólo** los rasgos siguientes difieren por clase. Ninguna otra sección describe
> un segundo autómata ni repite esta tabla.
>
> | clase | roles de sesión | predecesor (§13.2) | `TARGET` propio | operaciones obligatorias | `M` ausente | `turno` |
> |---|---|---|---|---|---|---|
> | `NORMAL` | predecesora == objetivo (sin rotación) | `M == prueba_manifest` ∧ `id ∉ E` | `turno_base + 1` + fronteras medidas + escena (§13.3) | ninguna | **no** (I-13) | `+1` |
> | `TOOL` | predecesora == objetivo | íd. | `turno_base` | ninguna | **no** | `+0` |
> | `CONTROL_NUEVA` | **predecesora ≠ objetivo** (rotación): objetivo = id planificado | íd. (sobre la **predecesora**) | `turno_base` + `sesion_id := sesion_objetivo_id` + `sesion_objetivo_frontier` materializada con `byte_offset := longitud_fisica(B)` (post-`fsync`) | la `CREATE_BACKED` de la sesión nueva (§9.9 paso 3) | **no** | `+0` |
> | `CONTROL_CIERRE` | predecesora == objetivo | íd. | `turno_base` | ninguna | **no** | `+0` |
> | `CONTROL_BOOTSTRAP` | predecesora (`null`, sin `M`) y objetivo = id planificado | **`M` ausente** (`prueba_manifest.existia == false`) | `turno := 0`, campos de `M` vacío (§12.11) | la `CREATE_BACKED` de la sesión inicial (§12.6) | **sí** (única clase) | `+0` |
>
> **Reglas duras:**
>
> 1. La clase **sólo** cambia: los roles de sesión, el predecesor, el `TARGET`, las operaciones
>    obligatorias, si `M` puede estar ausente, y el incremento de `turno`. **Todo lo demás**
>    (ciclo, pruebas, fronteras, clasificación) es **idéntico** en las cinco.
> 2. `M` ausente **sólo** es legal en `CONTROL_BOOTSTRAP` (I-13); ninguna otra clase lo admite.
> 3. La diferencia de **roles de sesión** es **sólo** de `CONTROL_NUEVA`/**`CONTROL_BOOTSTRAP`**; en
>    el resto los dos roles coinciden (§7.2 R1-05-8bis).
> 4. El bootstrap **añade** sus tres reglas propias —`prueba_manifest.existia == false`, el testigo
>    de storage nuevo (§12.9) y O1-O8 (§12.8)— **sobre** la máquina general, no en lugar de ella.
> 5. **Existencia de cada `SessionFrontier` por clase y fase**: se rige por K4 §7.2.4 R1-05-150bis
>    (en `CONTROL_NUEVA` el frontier objetivo **no existe** antes de la `CREATE_BACKED` `APPLIED`;
>    en `CONTROL_BOOTSTRAP` el predecesor es legalmente `null`). `validar_U` lo valida por
>    `tipo_unidad` × fase, no con una regla universal.
> 6. **El commit final es un efecto de NIVEL DE UNIDAD, no una suboperación** (K3 §15.1). No aporta
>    una «operación obligatoria» de dominio: su dueño es la propia `U` (`TARGET` + `commit_event`).
>    La columna «operaciones obligatorias» nombra **efectos de dominio** de la unidad
>    (`CREATE_BACKED` de la sesión), no el commit.

---

## 10. Protocolo `TOOL`, controles y unidades

### 10.1 Quién abre y quién hace JOIN

> **R1-05-41 (regla de propiedad).** `begin_unidad` **sólo** puede invocarse desde un punto de
> entrada **externo** (las seis filas de §9.2 con «abre `U`? = sí»). Toda operación **interna** con
> `U` activa **pertenece** a la `turno_tx_id` vigente y **no** abre nada.

```
begin_unidad(c, tipo, *, sesion_predecesora_id, sesion_objetivo_id):
    si U existe:
        llamador INTERNO   -> JOIN: no-op; devuelve la tx vigente
        llamador EXTERNO   -> RECOVERY_REQUIRED        # I-3: ya hay unidad abierta
    si U no existe:
        llamador INTERNO   -> ERROR DE PROGRAMACIÓN    # no hay unidad que unir
        llamador EXTERNO   -> BEGIN (§10.2)
```

Se implementa con un **contexto de unidad de proceso** (`ContextoUnidad | None`) **más** el fichero
`U` como fuente durable. El contexto evita el BEGIN anidado; el fichero sobrevive al proceso.

### 10.2 BEGIN

```
begin(campaña_id, *, tipo_unidad, sesion_predecesora_id, sesion_objetivo_id) -> turno_tx_id
 1. admitir_unidad(campaña_id)                        # §14.2. Si no ADMITIDO -> error, CERO escrituras
 2. tx := uuid4().hex                                 # la identidad, no un reloj
 3. prueba_manifest := leer M AHORA y fijar su prueba (§7.1.1)
      · M existe -> {existia:true, sha256, representacion: <campos de M>}
      · M ausente -> {existia:false, sha256: sha256_de_vacio, representacion: null}
        (sólo CONTROL_BOOTSTRAP puede continuar con M ausente; §12.2)
 4. U := {version_schema:2, turno_tx_id:tx, tipo_unidad, campaña_id:c,
          sesion_predecesora_id, sesion_objetivo_id,
          sesion_predecesora_frontier: <ver paso 6>, sesion_objetivo_frontier: <ver paso 6-bis>,
          turno_base: M.turno (o 0 si M ausente), prueba_manifest,
          operaciones:[], suboperaciones:[],
          estado:"abierta"}
      # CLASE-A: las TRES claves commit_event / commit_event_orden /
      # commit_target_sha256 NO SE ESCRIBEN (§7.2.1 R1-05-4). Prohibido commit_event: null.
      # dos roles de sesión disjuntos (§7.2 R1-05-8bis); en el resto de clases, ambos iguales.
      # NO se persiste contador de ordinales: el próximo ordinal libre se DERIVA de
      # len(operaciones)/len(suboperaciones), base 0 (§7.2.2 R1-05-13bis, DV-1).
 5. si tipo_unidad == "CONTROL_BOOTSTRAP":
      U.clasificacion_storage := testigo de storage nuevo (§12.9, inventario PRODUCTIVO)
 6. sesion_predecesora_frontier := SessionFrontier(...) | None
      # K4 §7.2.4 R1-05-150bis (tabla ÚNICA por tipo × fase): la frontera lleva la IDENTIDAD del
      # stream; `S` es la sesión PREDECESORA.
      # · si sesion_predecesora_id != null  -> SessionFrontier(id=<id>, ruta=<canónica>, rol="sesion_predecesora",
      #                                              byte_offset=longitud_fisica(S))
      # · si sesion_predecesora_id == null  -> NULL. PROHIBIDO fabricar una frontera ficticia con
      #   un id inexistente o un offset 0/`null` "porque en bootstrap no hay M": en
      #   CONTROL_BOOTSTRAP el predecesor es AUSENTE por contrato (regla 5) y su ausencia es NORMAL
      #   y LEGAL. Inventarla creaba un `byte_offset` de un stream que nadie midió (defecto FD-3/SD-4).
    fronteras_iniciales := {evento_tail: último id físico de E (o None),
                            sesion_predecesora: <ese mismo objeto> | None,
                            narrativa_bytes: longitud_fisica(N)}
      # `fronteras_iniciales` es la FOTOGRAFÍA del BEGIN (detección de escritor ajeno); el dueño
      # serializado de cada frontera es su campo propio (SD-4). primitiva ÚNICA de medida:
      # `longitud_fisica` (§12.11 R1-05-82bis).
 6-bis. sesion_objetivo_frontier := valor INICIAL según la FAMILIA del tipo de unidad
      # (§7.2.4 R1-05-150bis, tabla única por tipo × fase). NO hay un «nace null siempre»: la
      # nullabilidad depende de tipo_unidad × fase.
      # · SIN ROTACIÓN (NORMAL/TOOL/CONTROL_CIERRE): objetivo = MISMO stream que el predecesor ->
      #   sesion_objetivo_id := sesion_predecesora_id ; sesion_objetivo_frontier := la del paso 6
      #   (PRESENTE, nunca null; avanza con los efectos confirmados sobre ESE stream). Su byte_offset
      #   es la frontera MEDIDA del paso 6 y PUEDE exceder la longitud de la cabecera si ya hay
      #   registros: NO se compara con header length (SF-2).
      # · CON CREACIÓN/ROTACIÓN (CONTROL_NUEVA/CONTROL_BOOTSTRAP): objetivo = ID PLANIFICADO
      #   presente (§7.2 R1-05-8bis) y frontera AUSENTE hasta la CREATE_BACKED APPLIED (§9.9 R1-05-165).
 7. crear_pending_durable_exclusivo(U)                # §18.3: tmp + fsync + link + fsync(dir)
 8. devolver tx
```

> **R1-05-42.** Sólo tras el **retorno con éxito** del paso 7 se permiten efectos de la unidad. Un
> `U` truncado implica, **por construcción**, que no hay ningún efecto de esa unidad en disco: la
> ventana de creación no contiene operaciones (`operaciones == []`).
>
> El paso 3 es **irrenunciable**: sin `prueba_manifest`, `PREDECESSOR` (§13.2) no sería decidible
> sin memoria de proceso (§7.1.1, SF-8). El paso 4 es el único que **decide la forma discriminada**
> de `U`: omitir las tres claves, nunca escribirlas a `null` (§7.2.1, SF-1).

### 10.3 Cardinalidad

`U` tiene cardinalidad máxima **1** por campaña, garantizada por dos mecanismos independientes:
`O_EXCL` en la creación (§18.3) y el predicado de admisión (§14.2 paso 2). **No** es la misma
cardinalidad que `P`: `P` es 1 por campaña **y se libera en cada transición**
(`transicion.py:1413-1415`); `U` es 1 por campaña **durante toda la unidad**.

### 10.4 JOIN: hereda identidad

> **R1-05-43.** Un JOIN **hereda** la identidad de la unidad: no puede aportar otra campaña, otra
> sesión ni otra aventura. Un JOIN con `campaña_id` distinto es `RECHAZO_IDENTIDAD`, no una unidad
> nueva (abrir unidad nueva con `U` presente ya es `RECOVERY_REQUIRED`).

---

## 11. Controles

### 11.1 FASE 0 — validación pura antes del BEGIN

> **R1-05-44.** **Todo** punto de entrada externo ejecuta una **FASE 0 read-only** antes de
> `BEGIN`. La FASE 0 **no escribe nada**: ni `U`, ni `S`, ni `N`, ni `E`, ni `M`, ni el registro de
> campaña, ni `P`. Si falla ⇒ **ERROR con CERO escrituras** y el protocolo C2 **no arranca**.

`INVALID REQUEST ⇒ ZERO WRITES`. No basta «cero efectos de dominio»: incluye **cero**
`turno_pendiente.json`, **cero** `tool_call`/`tool_result` en `S`, **cero** entrada narrativa y
**cero** `Evento`.

> **R1-05-44bis (ZERO WRITES se mide DESDE la admisión de la petición externa, no desde el arranque
> del proceso).** La promesa «cero escrituras» pertenece a **una petición**, no a la vida del
> proceso. Se separan dos fases que la redacción anterior confundía (PB-15):
>
> | fase | qué hace | ¿puede escribir? |
> |---|---|---|
> | **ADMISIÓN / RECUPERACIÓN de estado pre-existente** | `reparar_transiciones` (R0-03), cierre de un `P` colgado, recuperación de una unidad abierta (§9.11) | **sí, legítimamente**: son reparaciones de estado previo, no efectos de la petición nueva (la reconciliación de un `M` **legado** es **R1-06**, no de este camino) |
> | **FASE 0 de la petición nueva** | validación pura A/B/C/D (§11.3) | **no, nunca** |
>
> Reglas duras:
>
> 1. **ZERO WRITES se predica de la petición**: si **esa** petición externa es inválida, **esa**
>    petición produce cero escrituras (ni su `U`, ni su `S`, ni su `E`, ni su `N`, ni su `M`).
> 2. **Prohibido** afirmar «todo el proceso desde el arranque escribió cero» cuando la admisión
>    tuvo que **reparar** estado previo (cerrar un `P`, reconciliar un migrado). La reparación de
>    estado pre-existente es **previa** y **no** es un efecto de la petición.
> 3. Se distingue **rechazo pre-efecto** (cero escrituras garantizado) de **recuperación que
>    progresa**: una recuperación puede **avanzar** (reparar `P`, ejecutar un replay `NOT_APPLIED`
>    probado) y **después** toparse con un `UNDECIDABLE`. Lo que se **asevera** en ese caso es que el
>    corte `UNDECIDABLE` produce **cero escrituras posteriores a él** (fail-closed), **no** que el
>    proceso entero haya escrito cero.
> 4. Criterio medible: C-44a (petición inválida ⇒ cero escrituras atribuibles a esa petición con la
>    admisión **ya** resuelta) y C-44b (corte `UNDECIDABLE` ⇒ cero escrituras **después** del corte;
>    estados durables **inmutables** desde ahí).

#### 11.1.1 FASE 0 tiene **alcance de petición externa**, y **sólo** para ella

> **R1-05-45 (el límite que la redacción universal ocultaba).** La promesa «toda petición inválida
> se rechaza **antes de cualquier llamada al modelo**» es **imposible** para los argumentos
> generados por el LLM, y decirlo sin matiz es falso. Medido en el árbol:
> `AgenteDM.responder` **apenda el `user`** (`agente.py:326-338`, `self.sesion.registrar_usuario`)
> **y luego** llama al modelo; los `ToolCall` con sus `argumentos` **no existen** hasta que la
> respuesta llega (`agente.py:420-446`). No hay ningún punto anterior en el que validar algo que aún
> no se ha generado. Por tanto:
>
> | origen de la petición | qué se promete | cuándo se valida |
> |---|---|---|
> | **`/tool` y comandos cómodos** (`bucle.py:653-692`, `:909-921`) | FASE 0 **completa** (bloques A/B/C/D) **antes** del `BEGIN`; cero escrituras, cero llamada al modelo | antes de `admitir_unidad` |
> | **argumentos de un `ToolCall` del modelo** | validación de **bloque A** (schema) **antes del INTENT de esa tool** y de su efecto; **no** se afirma que la unidad, el `user` apendado o la llamada al modelo no hayan ocurrido — **ya ocurrieron** | `JOIN-FASE-0`, en el despacho de esa tool (§11.3.1) |
> | **argumentos internos** (`resumen.*`, `cierre_sesion`, `escena.transicionar`) | sin FASE 0 propia: son **JOIN** de la unidad vigente y su validación es la de su tool | — |
>
> **R1-05-46 (lo que la promesa universal SÍ conserva).** Para un `ToolCall` inválido la promesa es
> más fuerte y más honesta que «no hubo llamada al modelo»: **cero efectos de dominio, cero
> escrituras de esa tool, cero `Evento`, cero suboperación**, y la unidad `NORMAL` en curso sigue su
> curso con el resultado `ok=False` (que es el contrato de §11.3 R1-05-47). La diferencia
> entre «no escribí» y «no existió el turno» es exactamente la que la redacción anterior
> confundía.

### 11.2 Binding de campaña

El problema medido: `agente.py:270` reenvía `dispatch_api(tc.nombre_api, ctx=None, **tc.argumentos)`
y `bucle.py:668` hace lo mismo para `/tool`; las tools leen `campaña_id` de `args` (13 módulos de
tool lo hacen, y hay 44 sitios de esquema con `campaña_id` en `properties`). Una unidad abierta
sobre la campaña A **podría** ejecutar una tool que escriba en B, sin `U(B)`, sin fronteras de B, y
sin que B lo sepa: `I-1` quedaría falsa.

> **R1-05-48 (autoridad).** Toda operación dentro de una unidad escribe **únicamente** en
> `U.campaña_id`. El contexto transaccional es la fuente del `campaña_id` que la tool recibe.
>
> **R1-05-49 (aserción del llamador).** Si el llamador **también** aporta `campaña_id`, debe ser
> **exactamente igual** a `U.campaña_id` (o al `campaña_id` del runtime, en FASE 0). El desajuste es
> `RECHAZO_IDENTIDAD` **antes de cualquier efecto**: cero escrituras, cero llamadas al modelo.
>
> **R1-05-47 (autoridad por familia: **la campaña sale del contexto**, nunca del llamador — ST-10).**
> Esto es **semántica/autoridad**, **no** factoring del PLAN. El principio congelado: la campaña de
> toda operación dentro de una unidad es la de `U`; el llamador (operador o LLM) **no** puede
> redirigir la operación a otra campaña. La **forma privada** del parámetro (retirado del schema,
> inyectado por el contexto, o conservado como aserción) la decide el PLAN; la **autoridad** la fija
> esta tabla, que **ninguna otra sección** redefine:
>
> | familia | ¿recibe `campaña_id` explícito? | de dónde sale la autoridad | fuera de unidad | mismatch |
> |---|---|---|---|---|
> | **tools mutantes del LLM** (`hp_xp`, `ficha`, `combate`, `entidades`, `inventario`, `condiciones`, `consecuencia`, `exploracion`, `aventura`, `escena`, `narrativa.registrar`) | **NO**: se **retira** del schema; lo inyecta `ctx.tx` | `ctx.tx.campaña_id` (== `U.campaña_id`) | n/a: siempre corren dentro de una unidad | `RECHAZO_IDENTIDAD` **pre-efecto** |
> | **tool `INTERNAL` del coordinador** (`turno.confirmar`) | **sí** (es el borde programático) | el coordinador, desde `U` | n/a | `RECHAZO_IDENTIDAD` |
> | **tools de LECTURA del LLM** (`narrativa.reciente`, `resumen.*`, `combate.estado`, `ficha.leer` en contexto) | **NO** si hay unidad; **sí** si no la hay | `ctx.tx.campaña_id` **o** el runtime resuelto (R1-04) | **sí**: `campaña_id` del runtime | si llega explícito y difiere del contexto ⇒ `RECHAZO_IDENTIDAD` |
> | **comandos de borde** (`/nueva`, `/cerrar`, `/tool`, bootstrap, arranque) | n/a (no reciben args del LLM) | campaña **resuelta por el borde** (R1-04) | **sí**: es el caso normal | n/a (no hay unidad previa con la que contrastar) |
>
> **Reglas duras:** (1) dentro de una unidad, la autoridad es **siempre** `U.campaña_id`;
> (2) el llamador **nunca** puede aportar una campaña distinta —si lo hace, es `RECHAZO_IDENTIDAD`
> pre-efecto—; (3) **fuera** de unidad (arranque, comandos de borde, tools de lectura sin unidad) la
> autoridad es el **runtime resuelto** por R1-04; (4) el PLAN **no** elige ninguna de estas filas:
> elige **cómo** se implementa la retirada/inyección (§20.5 RR-4).

**Dónde vive la regla:** en **un solo** punto, el borde de despacho — `RegistroHerramientas.dispatch`
(`registro.py:113-118`) es el único por el que pasa toda tool, desde el LLM, desde `/tool` y desde los
comandos cómodos. La aserción se ejecuta **también** en FASE 0 (paso 5 de §9.8), es decir **antes**
de `begin_unidad` y de cualquier INTENT.

**Extensiones con evidencia (y sólo con evidencia):**

| identidad | ¿mismo problema? | evidencia | decisión |
|---|---|---|---|
| `sesion_id` (del llamador) | **sí** | el id de sesión de la unidad es único y `Sesion._append` escribe una ruta derivada del id (`sesion.py:362-368`) | **ligada**: un `sesion_id` de llamador distinto de `U.sesion_objetivo_id` (y de `U.sesion_predecesora_id` durante una rotación) ⇒ `RECHAZO_IDENTIDAD` |
| `aventura_id` | **sí, por ruta** | la aventura vive en `aventuras/<aid>/meta.json` dentro de la campaña (`transicion.py:198-200`, usado en `:688`, `:829`) | **ligada por pertenencia** a `U.campaña_id` |
| `personaje_id` | **no** | `_ruta_ficha` resuelve `campañas/<c>/fichas/<pid>.json`: el prefijo de campaña lo fija la autoridad | **no ligada**: un `personaje_id` de otra campaña resuelve dentro de **esta** campaña o no existe. El aislamiento lo da la ruta |

`I-CAMP`: la comprobación es **previa al efecto** y un `RECHAZO_IDENTIDAD` es **cero** escrituras y
**no** abre operación en `U`.

### 11.3 La frontera de FASE 0 — cuatro bloques y sólo cuatro

| bloque | contenido | por qué es pre-BEGIN |
|---|---|---|
| **A. sintáctico / schema** | `validar_argumentos_herramienta(h, args)` (§20.4) | depende **sólo** de `(h.schema, args)`: puro y decidible |
| **B. capacidad** | la tool es `INTERNAL` y la capacidad solicitada es externa ⇒ `HerramientaNoAccesible` | propiedad estática de `h` |
| **C. identidad / binding** | `campaña_id` / `sesion_id` / `aventura_id` (R1-05-48..38) | comparación de identidades ya conocidas antes del efecto |
| **D. precondiciones read-only** | condiciones decidibles sobre el estado actual **sin** efecto (p. ej. «la campaña resuelve a un directorio existente») | sólo lee |

> **R1-05-50 (el límite, explícito).** Una condición que **sólo** puede conocerse **después** de un
> efecto **NO** convierte la petición en inválida pre-BEGIN. Son, por definición, fuera de FASE 0:
>
> - el resultado de la propia tool («no hay combate activo», «la ficha no existe»): se decide
>   **dentro** de `ejecutar`, con `ok=False`;
> - cualquier lectura de `M` mutado por la unidad en curso;
> - cualquier artefacto que la unidad **aún no** escribió;
> - el resultado de **otra** tool del mismo turno.
>
> Estas condiciones producen un **resultado de ejecución** (`ResultadoHerramienta(ok=False)`), no un
> `INVALID REQUEST`. **No** se mueven al validador. «Cero escrituras» es la promesa de **A/B/C/D**;
> un rechazo post-efecto promete en cambio el comportamiento de §9.4 (INTENT durable, clasificación,
> COMMIT de lo aplicado).

### 11.3.1 `JOIN-FASE-0` — la validación de una tool del modelo (nuevo, Corrección 1)

> **R1-05-51.** En el despacho de **cada** `ToolCall` del modelo y antes de **cualquier** efecto de
> esa tool (`agente.py:261-270` → `registro.dispatch_api`), se ejecuta el **bloque A** de FASE 0
> sobre **esa** llamada:
>
> 1. resolución por el mismo registro (`nombre_api_a_interno`), **bloque B** de capacidad
>    (`INTERNAL` nunca alcanzable desde el LLM, R1-05-52);
> 2. `validar_argumentos_herramienta(h, tc.argumentos)` — el **mismo** validador único (§20.4
>    R1-05-53), sin una segunda definición;
> 3. si falla ⇒ `ResultadoHerramienta(ok=False, errores=[…])` **sin** `INTENT`, **sin** suboperación
>    y **sin** efecto: la tool **no** se prepara en `U` (no hay operación que reconcilie) y el turno
>    continúa con el resultado de error, que es lo que ya hace hoy `agente.py:420-446` con un
>    `ok=False`;
> 4. si pasa ⇒ el INTENT durable de la operación/suboperación sigue exactamente el orden de §9.4
>    (INTENT antes del efecto), como cualquier otra operación.
>
> **Prohibido**: llamar a `ejecutar` de una tool cuyo schema no validó; mover esta validación
> **después** del efecto; o prometer «cero escrituras de la unidad» (el `user`, el `tool_call` y
> los efectos de **otras** tools del mismo turno son legítimos y ya ocurrieron).

### 11.4 Capacidad `INTERNAL`

Hoy `/tool` resuelve y despacha **cualquier** nombre API registrado (`bucle.py:663-668`), y la
única ocultación existente es una lista externa en el consumidor (`seleccion_tools.TOOLS_CONDICIONES`,
`:180`, filtrada en `agente.py:304-316`). Es exactamente el patrón insuficiente: una lista que puede
divergir del registro.

> **R1-05-54.** Toda `Herramienta` declara una **capacidad** de invocación, **autoritativa en el
> registro**, no una lista en `bucle.py`. Valores: `PUBLIC` (por defecto) | `INTERNAL`.

```
class Herramienta(Protocol):
    nombre: str; descripcion: str; schema: dict; requiere: list; modifica: list
    capacidad: str = "PUBLIC"          # las implementaciones que no lo declaren son PUBLIC
    ...
```

`Protocol` **no** impone el atributo a las implementaciones existentes: las ~90 tools registradas
siguen declarando sólo los seis miembros de `base.py:30-38`. El default `"PUBLIC"` **no rompe
ninguna**. Una tool que quiera ser `INTERNAL` lo declara en su clase, como ya declara `nombre`.

> **R1-05-55.** El **único** punto que consulta la capacidad es el registro:
>
> - **despacho externo** (LLM en `agente.py:270`; `/tool` en `bucle.py:668`; comandos cómodos en
>   `bucle.py:554,811`) ⇒ capacidad solicitada `EXTERNAL` ⇒ `INTERNAL` **rechazada**;
> - **despacho del coordinador** ⇒ capacidad solicitada `INTERNAL` ⇒ permitida;
> - **esquemas del modelo** ⇒ `esquemas_disponibles` (`registro.py:127-147`) **omite** las `INTERNAL`.
>
> **Prohibido**: una constante con forma de lista de nombres de tools a ocultar fuera del registro.

> **R1-05-56 (el gate EXTERNAL es **el mismo** para todo despacho externo).** El rechazo de una tool
> `INTERNAL` desde el exterior ocurre en **un solo** punto —el registro— y **antes** de `begin_unidad`
> y **antes** de `ejecutar`:
>
> ```
dispatch_api(nombre_api, ctx, *, capacidad=EXTERNAL, **args):
    interno := nombre_api_a_interno(nombre_api)      # tanto por nombre API ("turno_confirmar")
    h       := obtener(interno)                      # como por nombre interno ("turno.confirmar")
    si capacidad == EXTERNAL y h.capacidad == INTERNAL:
        -> HerramientaNoAccesible                    # CERO escrituras, CERO ejecutar
    …validación de schema…
    -> h.ejecutar(ctx, **args)     # sólo si capacidad solicitada == INTERNAL y el coordinador llama
> ```
>
> El gate cubre los **dos** vocabularios (nombre API y nombre interno), porque `nombre_api_a_interno`
> (`registro.py:105-107`) es el único resolutor y `obtener` (`:99-102`) el otro: comprobar sólo uno
> dejaría el bypass abierto por el otro. Hoy `/tool` llega a despacho y ejecución sin ninguna consulta
> de capacidad (`bucle.py:653-668` → `registro.py:113-125`): eso es exactamente lo que se cierra.

> **R1-05-52 (ninguna excepción, para ninguna tool INTERNAL).** El gate **no** admite excepciones
> «del caso»: una herramienta `INTERNAL` **jamás** es invocable por `/tool`, por los comandos cómodos
> ni por el LLM, **tampoco** `turno.confirmar`. La redacción anterior de §20.2 (que decía que una
> invocación por `/tool` «entra con las expectativas del caso y cae en `TARGET` (no-op) o en error»)
> queda **revocada** y se sustituye por: `/tool turno_confirmar …` ⇒ `HerramientaNoAccesible`, cero
> escrituras, cero despacho (§20.2, G-2). La única vía de ejecución de `turno.confirmar` es el
> despacho **programático del coordinador** con capacidad solicitada `INTERNAL`.

**Tools `INTERNAL` en R1-05:** **sólo** `turno.confirmar` (el COMMIT). `resumen.*` y `sesion.*`
**no** son `INTERNAL`: siguen siendo tools del modelo que hacen JOIN. **No** existe `sesion.activar`:
la activación de sesión de `CONTROL_NUEVA` es un **efecto de la unidad** (la `CREATE_BACKED` del
paso 4 de §9.9) y su consecuencia en `M` la materializa la **única** llamada a `turno.confirmar`
(§13.1.2 R1-05-36).

### 11.5 Preflight semántico: dos niveles

> **R1-05-57 (defensa en profundidad).** Dos responsabilidades distintas:
>
> - **coordinador** ⇒ decide «¿debo despachar el commit?» (§13.2). Con `TARGET` **no** despacha.
> - **`GestorTransiciones`** ⇒ garantiza «si me despachan, no escribiré estado sobre un `event_id`
>   ya presente». El preflight corre **antes** de `_abrir` y de `_escribir_estado_*`
>   (`transicion.py:1160-1177`).

Cambio **mínimo** exigido en el conmutador: hoy `_preparar` (`transicion.py:1160-1177`) llama
`assert_no_divergentes` (`eventos.py:130-145`), que rechaza sólo un `id` presente con payload
**distinto**; un `id` presente **idéntico** pasa el preflight, `_commit` (`transicion.py:1389-1412`)
escribe el estado y `_apendar_pendientes` **salta** el append (`transicion.py:915-916`:
`if contiene_id: continue`). Resultado: estado mutado, `E` sin crecer.

> **R1-05-58.** En `_preparar`, si `contiene_id(ev.id)` para **cualquier** evento del lote ⇒ **error**,
> **antes** de abrir `P` y de escribir el estado. En un commit **vivo** un `id` presente sólo puede
> venir de un bug de reuso o de un replay, y ambos se rechazan aquí. La deduplicación **idéntica**
> queda reservada a la **reparación** (`transicion.py:921-933` → `afirmar_evento`,
> `eventos.py:108-145`), que es donde es legítima.
>
> Como el bucle **pre-asigna** los `id` (uuid4, uuid5 derivado de `turno_tx_id`), el preflight
> **nunca** dispara en el camino vivo y **sí** dispara ante un reuso. El test existente
> `test_registrar_no_duplicatea_por_id_aunque_se_llame_dos_veces` es de `registrar_evento`, que sale
> antes por `contiene_id` (`transicion.py:847-855`), y **sigue verde**.

---

## 12. Bootstrap

### 12.1 El defecto

`M` ausente **no** es `CLEAN`. `EstadoPartida.id` es requerido sin default (`estado.py:29`), así que
con `M` ausente **no hay constructor** de `M` ni autoridad para `id`, `turno`, `escena_actual`,
`fase_actual`, `sesion_id` ni las cuatro fronteras. Y las cuatro campañas reales tienen estado de
dominio (`fichas/`, `combates/`, `eventos.jsonl`, `narrativa/`) y **cero** `M`: la etiqueta
«admítelo como legado» fabricaba un CLEAN sobre historia no declarada.

### 12.2 La regla

> **R1-05-59.** Si `M` está **ausente**, la admisión **no** admite `NORMAL`, **no** admite `TOOL` y
> **no** admite continuar sesión normal. La **única** operación admitida es `CONTROL_BOOTSTRAP`.
> **No existe** una etiqueta «legado admitido».

> **R1-05-16.** `CONTROL_BOOTSTRAP` **se admite** sólo si el storage es de clase A (§12.4). Si
> es de clase B, la admisión devuelve `BOOTSTRAP_DELEGADO_A_R1_06` (§12.4, R1-05-59) y **tampoco**
> se admite el bootstrap: cero escrituras. Es decir, `M` ausente no autoriza nada por sí solo.

`EstadoPartida` ausente significa **«no hay ancla de confirmación»**, no «no hay historia».

### 12.3 `es_storage_nuevo_bootstrapeable` — inventario autoritativo

Un artefacto es **autoritativo** (su contenido prueba estado productivo previo) si está en esta
tabla. La columna «prueba» es la ruta real según el código.

| artefacto (relativo a `storage/`) | prueba | ¿prueba estado productivo? |
|---|---|---|
| `campañas/<c>/estado_partida.json` | `gestor.py:216,296` | **sí** (es `M`; su presencia bloquea el bootstrap por §14.2 paso 3) |
| `campañas/<c>/turno_pendiente.json` | campo nuevo (§7.2) | **sí** (unidad abierta) |
| `campañas/<c>/transicion_pendiente.json` | `transicion.py:330-332` | **sí** (hubo efecto de dominio) |
| `campañas/<c>/fichas/*.json` con contenido | `gestor.py:256,279-294` | **sí** |
| `campañas/<c>/combates/*.json`, `combates/activo.json` | `combate.py:56,62,143-153` | **sí** |
| `campañas/<c>/entidades/{pnj,lugares,pistas,objetivos,frentes}.json` (los **cinco** agregados reales, `memoria/entidades.py:37-41`) | `memoria/entidades.py:35,37-41` | **sí**, con la forma válida vacía `[]` como única excepción (§12.3 R1-05-60) |
| `campañas/<c>/entidades/<otro>.json` (**cualquier otro nombre**, p. ej. `entidades/otro.json` o `entidades/facciones.json`) | derivado del **árbol real**: `memoria/entidades.py:37-41` sólo produce los cinco nombres | **sí**: es una entrada **desconocida** del directorio ⇒ clase B **por presencia**, con `[]` o sin `[]` (no hay forma vacía válida para un nombre que ningún escritor del árbol produce) |
| `campañas/<c>/aventuras/<aid>/meta.json` | `gestor.py:41,327` | **sí** |
| `campañas/<c>/narrativa/entradas.jsonl` con contenido | `narrativa.py:55,59-71` | **sí** |
| `campañas/<c>/narrativa/bitacora.md` con contenido | `narrativa.py:52` | **sí** (si existe y `entradas.jsonl` no, es huella de estado previo) |
| `campañas/<c>/eventos.jsonl` con contenido | `eventos.py:42,52` | **sí** |
| `campañas/<c>/snapshots/*` | `gestor.py:268-276` | **sí**: el snapshot sólo se toma si el destino **ya existía** |
| `sesiones/<sid>.jsonl` | `sesion.py:362-368` | **sí o INDETERMINADA** — predicado propio, §12.5 |

`storage/personajes/` **no** entra: existe vacío y ningún módulo escribe ahí.

> **R1-05-61bis (el universo de entidades es **cerrado** y sale del árbol, no del recuerdo — PB-4).**
> El gestor real de entidades produce **exactamente cinco** ficheros agregados:
> `pnj.json`, `lugares.json`, `pistas.json`, `objetivos.json`, `frentes.json`
> (`memoria/entidades.py:37-41`), todos bajo `campañas/<c>/entidades/`. **No** existe un detalle
> genérico `entidades/<cualquiera>.json` que un escritor del árbol produzca. Por tanto:
>
> | entrada del directorio `entidades/` | clasificación |
> |---|---|
> | uno de los **cinco** nombres canónicos con `[]` | **no autoritativa** (forma válida vacía) |
> | uno de los cinco con cualquier otra cosa (`{}`, `null`, 0 bytes, malformado, contenido) | **autoritativa** (clase B) |
> | **cualquier otro nombre** (`entidades/otro.json`, `entidades/facciones.json`, con `[]` **o** sin él) | **autoritativa por presencia** ⇒ clase B |
>
> La redacción anterior trataba `entidades/` como un agregado **genérico** y clasificaba
> `entidades/<otro>.json` con `[]` como **no autoritativo**, lo que permitía un CLEAN sobre una
> entrada de estado existente cuyo nombre no estaba en los cinco. Se cierra con la tabla de arriba,
> que **deriva del árbol** (los cinco nombres) y aplica fail-closed a todo lo demás.

**Distinción estructural vs. contenido** (obligatoria): un **directorio vacío**
`fichas/`/`combates/`/`entidades/`/`snapshots/`/`narrativa/` no prueba estado productivo:
`crear_campaña_si_no_existe` **siempre** crea `fichas/` (`gestor.py:261-263`) sin ningún acto de
juego. Un fichero **con contenido** dentro de esos directorios **sí** es autoritativo.

```
es_storage_nuevo_bootstrapeable(campaña_id) -> bool
  # True SÓLO si puede PROBARSE que no hubo juego previo.
  # NO consulta mtime, ni "último fichero", ni orden de directorio.
  P1. no existe M
  P2. no existe turno_pendiente.json
  P3. no existe transicion_pendiente.json
  P4. E ausente, o existe con EXACTAMENTE 0 bytes (⇒ frontera física 0 explícita)
  P5. N ausente, o existe con EXACTAMENTE 0 bytes (⇒ frontera física 0 explícita)
  P6'. para TODA entrada s de sesiones/*.jsonl: clase_sesion(s, campaña_id) == SIN_HISTORIA   (§12.5)
  P7. para TODA entrada e del inventario de ENTRADAS de §12.4 (no de una lista de rutas
      conocidas): NINGUNA entrada cae en el conjunto autoritativo ⇒ "storage nuevo"
      (la definición operativa está en §12.4; "vacío" NO es un predicado global)
  P8. la campaña está registrada y su `meta.json` es válido según el contrato de R1-01
  => True sólo si P1 ∧ … ∧ P8.  Cualquier entrada autoritativa, o cualquier ambigüedad => False.
```

> **R1-05-60."vacío" es un predicado POR CLASE DE ARTEFACTO, no global.** Un «vacío» global
> (`[]`/`{}`/0 bytes para todo artefacto) es **falso**; la tabla por clase es la que manda:
>
> | clase de artefacto | ¿un fichero vacío/`[]`/`{}` cuenta como "vacío"? | por qué |
> |---|---|---|
> | **fichero por id dentro de un directorio** (`fichas/<pid>.json`, `combates/<cid>.json`, `aventuras/<aid>/meta.json`, `combates/activo.json`, `snapshots/*`) | **NO, nunca**. Su **presencia** (aunque sea 0 bytes, `{}`, `[]` o malformado) ⇒ **clase B** (storage con historia) | el nombre del fichero **es** el id de una entidad; el fichero sólo puede existir por una escritura. `{}` en `fichas/<pid>.json` no es "vacío": es una `Ficha` **inválida** (`gestor.py:651-655`), es decir un write truncado o corrompido, y los dos son historia (`combate.py:110-126` idéntico) |
> | **agregado de entidades** — **sólo** los cinco nombres reales `entidades/{pnj,lugares,pistas,objetivos,frentes}.json` (`memoria/entidades.py:37-41`) | **sí, sólo la forma válida vacía** (`[]` y **sólo** `[]`) | el fichero es un **array** de entidades (`memoria/entidades.py:35,37-41`): `[]` es el valor que produce un almacén sin ninguna entidad. Cualquier otra cosa (`{}`, `null`, 0 bytes, malformado) ⇒ **clase B**. **Cualquier otro nombre** bajo `entidades/` ⇒ **clase B por presencia** (R1-05-61bis; no hay forma vacía válida para un nombre que ningún escritor produce) |
> | **stream append-only** (`E`, `N`) | **sí, sólo 0 bytes** (fichero vacío) | un `.jsonl` vacío es el estado inicial real de un stream recién creado. **Prohibido** tratar "0 líneas no vacías" como vacío si el fichero tiene **bytes**: un byte es un write |
> | **directorio** (`fichas/`, `combates/`, `entidades/`, `snapshots/`, `narrativa/`) | **sí, si no contiene ninguna entrada** | `crear_campaña_si_no_existe` **siempre** crea `fichas/` (`gestor.py:261-263`) sin ningún acto de juego; un directorio **sin entradas** es estructural |
> | `sesiones/<sid>.jsonl` | predicado propio `clase_sesion` (§12.5): 0 bytes ⇒ `SIN_HISTORIA`; 0 < bytes ⇒ `HISTORIA`/`INDETERMINADA` | §12.5 |
>
> **Regla de ambigüedad (la que manda):** si un artefacto **no encaja exactamente** en una fila
> "vacío" de la tabla de arriba ⇒ **NO es vacío** ⇒ el predicado devuelve **False** (clase B,
> fail-closed). Y si la implementación **no puede decidir** a qué clase pertenece una entrada ⇒
> **False**.
>
> **Aserto estructural (el que cierra el agujero):** *todo* fichero JSON que **no** sea un agregado
> de entidades y que **no** sea un stream append-only `E`/`N` de 0 bytes, es **autoritativo por
> presencia**. No hay excepción por tamaño ni por forma.

> **R1-05-61.** `es_storage_nuevo_bootstrapeable` **no** puede implementarse como «los directorios
> están vacíos» ni como «no hay nada en `E`/`N`/`S`». Un predicado que omita `fichas/`, `combates/`,
> `entidades/`, `aventuras/` o `snapshots/` es el defecto que esta sección cierra, y se **prohíbe**.

**Permitido en la clase A** (no la descalifica): el `meta.json` de una campaña **registrada** (es
registro/identidad, legítimo antes de jugar); los directorios de la campaña y sus subdirectorios
**vacíos**; y `storage/_backups/` (AGENTS §16, fuera del inventario de la campaña).

### 12.4 Las dos clases — disjuntas

> **R1-05-62 (el inventario es de **ENTRADAS DE DIRECTORIO**, no de rutas conocidas).** Los
> escritores crean rutas de **comodín** cuyo nombre sólo se conoce al ejecutarse —
> `fichas/<nuevo_id>.json` (`gestor.py:255-256`) y `combates/<nuevo_id>.json` (`combate.py:58-62`)—,
> así que una lista de rutas concretas **no prueba** nada. El inventario es, por tanto, de **entradas**
> (nombres reales del sistema de ficheros), derivado del **árbol**, y no de los ids que el
> implementador recuerde.

```
inventario_autoritativo(campaña_id) -> conjunto de entradas autoritativas
  # NUESTRO universo = lo que ESTÁ en el disco, expandido por contrato.
  # NO = una lista de rutas conocidas (esa lista es la que no prueba ausencia de comodines).
  para cada (dir_rel, tipo) del CONTRATO_DE_DIRECTORIOS:
      dir_abs := storage/campañas/<c>/<dir_rel>
      si not dir_abs.is_dir(): continue               # dir ausente ⇒ sin entradas
      para cada entrada e de dir_abs.iterdir():       # NOMBRES REALES, no patrones
          clasificar por TIPO del directorio:
            · dir de fichero-por-id  -> toda entrada (fichero o subdir) es AUTORITATIVA por presencia
            · dir de agregado        -> e es autoritativa salvo que sea un fichero regular que
                                        deserializa a la lista vacía [] (única forma válida vacía)
            · dir de stream          -> e es autoritativa salvo que sea un fichero regular de 0 bytes

CONTRATO_DE_DIRECTORIOS :=            # una constante ÚNICA de código (G-9), cada fila con su tipo
  [ ("fichas", id), ("combates", id), ("snapshots", id), ("entidades", agregado),
    ("aventuras", id_contenedor), ("narrativa", mixto_stream_y_id),
    # raíz de la campaña:
    ("", id: estado_partida.json, turno_pendiente.json, transicion_pendiente.json, eventos.jsonl)
  ]
```

Reglas del inventario:

1. **Universo derivado del disco.** Se recorre lo que existe; **no** se enumeran ids. Un fichero
   `fichas/pj_inventado.json` recién creado **entra** en el inventario aunque el implementador no
   hubiese previsto ese id (era exactamente el agujero de SF-4).
2. **Sin `glob` de patrones conocidos.** Nada de `dir.glob("*.json")` con una lista de ids
   esperados: se cuenta la **entrada**, sea cual sea su nombre, su extensión o su contenido.
3. **Fail-closed ante directorio ilegible** (`PermissionError`, entrada no legible): `False`.
4. **Dos listas disjuntas:** `entradas_autoritativas` y `entradas_no_autoritativas` (las vacías
   legítimas de §12.3 R1-05-60). Prueba: `autoritativas ∪ no_autoritativas == TODAS las entradas`, y
   `∩ == ∅`.
5. **Comparación con el testigo:** ver §12.9.4 (delta de inventario).


```
clasificar_storage(campaña_id):
  A. DEMOSTRABLEMENTE VACÍO (nuevo)  ⇔  es_storage_nuevo_bootstrapeable(campaña_id) == True
  B. LEGADO / PRE-EXISTENTE          ⇔  NOT A
```

Complementarias y disjuntas por construcción: no hay tercer estado ni artefacto que caiga en las dos.
**A** es la **única** clase que puede bootstrapear.

> **R1-05-144.** Si `M` está ausente y **cualquier** artefacto autoritativo de §12.3 tiene contenido
> (clase B), `CONTROL_BOOTSTRAP` **no** continúa: **no** fabrica fronteras, **no** construye `M`,
> **no** apenda `estado_inicializado` y **no** hace `unlink U`. Devuelve
> `BOOTSTRAP_DELEGADO_A_R1_06` con el inventario **medido** (rutas + longitudes + `tail` de `E`),
> **cero escrituras** y cero llamadas al modelo.

### 12.5 `clase_sesion` — predicado por contenido productivo

`storage/sesiones/` es **compartido** (`bucle.py:181-182`, `_dir_sesiones` es plano) y la **única**
evidencia de pertenencia es la cabecera de apertura. `campaña_de_apertura()` devuelve `None` para una
sesión cuya primera línea no es `{"tipo":"sesion",…}` (`sesion.py:325-331`), y el borde la trata como
histórica y **continúa** (`bucle.py:474-483`, aviso por stderr). Por tanto una sesión **no vacía y
sin cabecera** tiene `campaña_de_apertura() is None != campaña_id` y **pasaría** un predicado
ingenuo — y no hay ruta bajo `campañas/<c>/` que la atribuya a una campaña.

> **R1-05-63.** Para la clase A (storage) debe **no existir ninguna sesión con contenido productivo
> previo** que sea asociable al storage. **No** se admite la división «con cabecera de esta campaña
> sí / sin cabecera no».

```
clase_sesion(s) -> SIN_HISTORIA | HISTORIA | INDETERMINADA
  S0. `s` no existe (ruta ausente)                            -> SIN_HISTORIA
  S1. `s` existe con 0 bytes / 0 líneas físicas               -> SIN_HISTORIA   (artefacto estructural)
  S2. cabecera válida {"tipo":"sesion", campaña_id: x}
        · x == campaña_id  -> HISTORIA    (sesión de ESTA campaña)
        · x != campaña_id  -> HISTORIA    (sesión de OTRA campaña: evidencia de uso del storage)
  S3. histórico legítimo: primera línea no-`sesion` (p. ej. `user`) ∧ `s` NO vacía
                                                              -> HISTORIA
  S4. corrupto / no interpretable (primera línea truncada sin `\n`, no-UTF-8, no-JSON, o cabecera
      `tipo=="sesion"` sin `campaña_id` válido)               -> INDETERMINADA  (fail-closed)
  S5. cualquier otro caso                                     -> INDETERMINADA  (fail-closed)
```

> **R1-05-64.** La clase A (storage) exige `clase_sesion(s) == SIN_HISTORIA` para **toda** sesión
> del directorio. Cualquier `HISTORIA` **o** `INDETERMINADA` ⇒ **NO** clase A.
>
> **R1-05-33 (ownership).** Como el directorio es único y la única evidencia de pertenencia es la
> cabecera, cuando ésta **no puede probarse** (S3) **no** se asume «ajena»: se **bloquea** el
> bootstrap automático. Una sesión histórica sin cabecera ⇒ `HISTORIA` ⇒ clase B. **Nunca** se
> asume que pertenece a otra campaña.

**Distinción fila por fila contra el árbol** (todas las rutas verificadas):

| caso | código real | veredicto |
|---|---|---|
| no existe | `ruta.is_file()` falso (`sesion.py:311`) | `SIN_HISTORIA` |
| fichero vacío | `cruda == b""` → pre-R1-04 (`sesion.py:301-304`) | `SIN_HISTORIA` |
| con cabecera `tipo=="sesion"` válida | `sesion.py:332-343` | `HISTORIA` |
| primera línea `user` | `registro.get("tipo") != "sesion"` → `None` (`sesion.py:330-331`) | `HISTORIA` |
| corrupta | `ErrorSesionInvalida` (`sesion.py:284-298,305-329`) | `INDETERMINADA` |

**El predicado no usa `mtime`** (ni `Sesion.ultima`, `sesion.py:349-358`, cuyo `mtime` es sólo la
heurística histórica declarada). Usa **existencia + bytes + primera línea**, y `ErrorSesionInvalida`
se **captura** para devolver `INDETERMINADA`, nunca se propaga como «sin sesión».

**Hecho real que este predicado cubre:** de las 29 sesiones de `storage/sesiones/`, **18** tienen
primera línea `user`, **8** `tool_call` y **3** son ficheros de **0 bytes**
(`sesion-20260620-073726.jsonl`, `-170731`, `-172419`). Con el predicado de §12.5, las 18+8 son
`HISTORIA` y las 3 son `SIN_HISTORIA`: la campaña real es **clase B** ⇒ fail-closed. Sin el
predicado, 26 sesiones habrían sido invisibles.

### 12.6 Creación estricta de la sesión inicial y **frontera inicial de sesión**

> **R1-05-65.** La identidad de la sesión que el bootstrap crea la decide **el protocolo**, no el
> reloj y no el modelo.
>
> 1. **Antes de crear B**, el coordinador genera `sesion_id_nuevo := "sesion-" + uuid4().hex` y lo
>    persiste en `U`, junto con la ruta exacta, `contenido_sha256` y los **bytes exactos** de la
>    cabecera (`cabecera_bytes_hex`). `fsync`.
> 2. **Sólo entonces** crea B con `crear_sesion_estricta(dir_sesiones, id=sesion_id_nuevo, campaña_id=c, bytes_cabecera=…)`:
>    `O_CREAT|O_EXCL`, **sin rama de reapertura**. `FileExistsError` ⇒ se lee el contenido y se
>    compara con la prueba: `==` ⇒ es la **misma** creación (`APPLIED`); `!=` ⇒ `ErrorCreacionSesion`,
>    fail-stop, cero escrituras.
>
> **Prohibido** para esta operación: **reabrir** en colisión (`sesion.py:225-231`); **inventar** otro
> `id`; seleccionar por segundos/vía `_id_por_defecto()` (`sesion.py:42-44`) o por `mtime`.
>
> **Forma exacta de la API** (`crear_sesion_estricta(...)` frente a un parámetro `estricto=` sobre
> `crear`): **el PLAN la elige** (§20.5 RR-1). La **semántica** de las tres prohibiciones no es
> negociable. `Sesion.crear` (sin id) **sigue existiendo** para el camino histórico de arranque
> (`bucle.py:432`), declarado sin autoridad de protocolo.

> **R1-05-66 (la cabecera **no está vacía**: la frontera inicial lo mide).** `crear_sesion_estricta`
> escribe una **cabecera de apertura** (`{"tipo":"sesion","campaña_id":…,"timestamp":…}`) y la
> `fsync`ea (`sesion.py:225-239`), luego el fichero **nunca** queda de 0 bytes cuando la creación
> termina. Por tanto:
>
> 1. **Después** de que la `CREATE_BACKED` esté `APPLIED` (fila B de §12.7 / G5 de §18.8), el
>    `create` es efectivo y su frontera es `sesion_objetivo_frontier := SessionFrontier(id, ruta, rol="sesion_objetivo", byte_offset := longitud_fisica(B))` **post-`fsync`** (K4 §7.2.4, SD-4);
>    `sesion_bytes > 0` **siempre**. Un `M` cuya frontera fuera `0` con esta sesión `APPLIED` es
>    **incoherente** ⇒ `INCOHERENCIA_PROTOCOLO` (fail-stop con ruta), nunca un `M` "vacío" plausible.
>    Esa igualdad `byte_offset == longitud_fisica(B)` vale **en el instante de la creación** (la
>    sesión recién creada tiene **sólo** su cabecera); tras efectos **legítimos** sobre `B` la frontera
>    objetivo avanza y puede superar la cabecera (§13.2.1.c-bis, SF-2). En unidad **sin rotación**
>    (`NORMAL`/`TOOL`/`CONTROL_CIERRE`) la frontera objetivo es la **medida** del predecesor y puede
>    exceder la cabecera desde el BEGIN.
> 2. **Antes** de que la sesión exista (crash en G2/G3 de §18.8, o aborto en G4/G5): no hay frontera
>    de sesión que declarar. La unidad **no** prepara commit con `sesion_bytes_confirmados = 0`
>    "porque aún no hay sesión": **no prepara commit en absoluto** (§12.7 R1-05-68/71).
> 3. **`M.sesion_id`** con la sesión creada es **el id planificado**, no `null`. Las dos filas de
>    §12.11 son disjuntas: [«sesión creada y `APPLIED`»] ⇒ [id y frontera `> 0`]; [«sesión no creada
>    / no `APPLIED`»] ⇒ [no hay COMMIT en absoluto] — no existe el producto intermedio
>    `sesion_id = null` **con** frontera de sesión, y **por eso** esa combinación **no** aparece en
>    la tabla de §12.11.
> 4. El único camino que puede producir un `M` **válido** con `sesion_id == null` es: (i) un `M`
>    v1 **migrado** (§16.4) o (ii) un bootstrap **abortado** antes de crear la sesión, que deja
>    `M` **intacto** (no existe); un `M` v2 escrito por el COMMIT **jamás** tiene `sesion_id == null`.
>
> **Corrección explícita (SF-2):** la redacción anterior de §12.11 declaraba `sesion_bytes_confirmados
> = 0` y `sesion_id = None` como valores posibles del primer manifest. **Revocado**: contradice
> `sesion.py:225-239` y el paso 5 de §9.9 (`longitud_fisica(B)` **después** de crear B). La única
> lectura válida del primer manifest es **id planificado + frontera medida** (§12.11).

> **R1-05-67 (medir la frontera exige medir **después**; el offset 0 ya no se fabrica).** `stat`
> **antes** de que la creación termine devuelve `0` — es la trampa que la redacción anterior
> convertía en valor normativo. La regla es: **la frontera de un artefacto se mide sólo cuando el
> efecto que lo creó está `APPLIED`**; antes de eso no hay frontera y el protocolo **no construye
> `M`**.

### 12.7 `CONTROL_BOOTSTRAP` — `CLASE-A` reconcilia antes de preparar

> **R1-05-68 (`CLASE-A` no significa «puedo saltar a preparar el commit»).** Significa «la unidad
> está **abierta** y **primero** debo **reconciliar y completar todos los efectos propios que la
> unidad requiere**». Antes de entrar en preparación, **cada** efecto con INTENT durable (todos
> requeridos, K5 §9.3) debe quedar adjudicado `APPLIED` — o, `NOT_APPLIED` **y** re-despachable con
> seguridad (replay exacto). Si alguno es `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED` y **cero commit**.
>
> **`CLASE-A` no es un estado exclusivo del bootstrap.** Es la forma de la unidad **mientras no se ha
> preparado**, y la comparten las cinco clases (§9.11). El bootstrap **añade** a la máquina general
> (§9.11 pasos 1-6) sus tres reglas propias: `prueba_manifest.existia == false`, el testigo de
> storage nuevo (§12.9) y O1-O8 (abajo).

Esto **no** crea mecanismo nuevo: es la aplicación literal de R1-05-26 (INTENT antes del efecto) y
del clasificador de §15.1 **dentro** de la fase abierta.

```
RECUPERAR_BOOTSTRAP_CLASE_A(c, U):       # O1-O8 (abajo, §12.8); O7 = ausencia estricta
 1. leer U                               # ilegible -> INVALID_BOOTSTRAP
 2. reconciliar las pruebas de los efectos propios de la unidad: adjudicar cada efecto con INTENT
    durable (todos son requeridos, K5 §9.3 R1-05-154)
 3. localizar el PRIMER efecto con INTENT durable NO APPLIED (por `operation_seq`, R1-05-20)
 4. según su adjudicación (K5 §9.3 RECUPERAR_EFECTO: RE-ADJUDICAR antes de ejecutar, SD-5):
      NOT_APPLIED  -> RE-ADJUDICAR primero; sólo si sigue NOT_APPLIED, ejecutar ESE efecto con su
                      prueba ya durable (bytes canónicos, §7.3 R1-05-15), re-adjudicarlo,
                      actualizar U de forma durable, y volver a (3)
      APPLIED      -> NO repetir; persistir APPLIED si U no lo refleja y continuar
      UNDECIDABLE  -> PARAR: RECOVERY_REQUIRED, cero escrituras, cero dispatch
 5. SÓLO cuando TODOS los efectos necesarios para construir un TARGET válido estén APPLIED
      -> PREPARAR_COMMIT (§12.10) y entrar en la máquina de preflight (§13.2)
```

**La operación propia del bootstrap** es la `CREATE_BACKED` de la sesión inicial (§12.6), **no** un
efecto del commit. Su adjudicación tras el reinicio:

| # | disco | clasificación | acción permitida | prohibido |
|---|---|---|---|---|
| **A** | el fichero **no existe** | `NOT_APPLIED` | crear con `crear_sesion_estricta` usando **exactamente** el id y la ruta persistidos, escribiendo `cabecera_bytes_hex` tal cual | generar otro id; usar el id por defecto |
| **B** | existe y **coincide** con la prueba (bytes == `cabecera_bytes_hex`) | `APPLIED` | **reconciliar `U`** (marcar `APPLIED`) y continuar | recrear; reabrir; cambiar el id |
| **C** | existe **parcial/truncado** | `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED` | detener: cero commit, cero escrituras de dominio | tratarlo como `NOT_APPLIED`; recrear encima; continuar al commit |
| **D** | existe **divergente** | `INTEGRITY_ERROR` ⇒ `RECOVERY_REQUIRED` | detener; reportar ruta y los dos hashes | cualquier criterio temporal (`mtime`, `Sesion.ultima`) |

La fila **C** es exactamente la ventana medida: `sesion.py:224` publica la ruta con
`O_CREAT|O_EXCL` **antes** de que `sesion.py:238-239` escriba y `fsync`ee la cabecera, así que el
fichero es observablemente vacío o truncado en medio. **No** se resuelve con `mtime` ni esperando: se
resuelve **fail-closed**.

> **R1-05-69 (la frontera del primer manifest sólo existe con la sesión `APPLIED`).** La única fila
> del bootstrap que produce COMMIT es la **B** (o una creación nueva ya completada): la sesión está
> `APPLIED`, `longitud_fisica(B) > 0` **medido post-`fsync`** y `M.sesion_id` es el id planificado
> (§12.6 R1-05-66, §12.11). Las filas **A**, **C** y **D** **no** preparan commit: **A** ejecuta la
> operación (y luego COMMIT con la frontera ya medida), **C** y **D** paran. **No existe** un primer
> manifest con `sesion_bytes_confirmados = 0` ni con `sesion_id = null`.**

> **R1-05-70.** **No se re-ejecutan operaciones `APPLIED`.** Es la misma regla dura de §15.4 aplicada
> a la operación propia de la unidad de bootstrap.
>
> **R1-05-71.** **Cero commit con operaciones sin adjudicar.** No se prepara `TARGET`/`commit_event`
> mientras alguna operación del bootstrap esté `INTENT`-sin-adjudicar, `NOT_APPLIED`-y-requerida, o
> `UNDECIDABLE`. Esto es lo que impide un commit con **sesión inicial ausente**.

> **R1-05-72 (aborto limpio, acotado).** Una unidad `CLASE-A` puede abortarse (`unlink U`, sin
> COMMIT, sin tocar `M`) **sólo** si se cumple el predicado **CERRADO** de K5 §9.3
> `aborto_limpio_permitido(U)` — (0) `tipo_unidad ∈ {TOOL, CONTROL_CIERRE}`; (1) `OPEN`; (2) ningún
> efecto `APPLIED` ni `UNDECIDABLE`; (3) todos los efectos inscritos **demostrablemente
> `NOT_APPLIED`**; (3-bis) **ningún** efecto inscrito es `replayable` —`replay_envelope.modo_replay
> == "REPLAYABLE"` con sobre completo y válido de su clase— (si alguno lo es, la única acción es
> **replay**, §9.3; el **residuo declarado** de R1-05-104 **no** es `replayable` y por eso es
> compatible con el clean-abort); (4) las fronteras físicas no exceden
> `U.fronteras_iniciales`, `prueba_manifest` coincide con `M` y ninguna `CREATE_BACKED` está
> `APPLIED`; (5) `commit_event` ausente (— SD-7, sin «política» —). Si la sesión **exacta** existe,
> ya está `APPLIED`, lo bloquea (4) y **no puede** desaparecer borrando `U`: borrarla dejaría un
> artefacto creado por la unidad sin unidad que lo explique. La elección entre replay y aborto **no
> es una preferencia**: es la **precedencia normativa** de §9.3 (adjudicar primero; replay si el
> efecto es replayable; aborto de unidad sólo si no lo es y el predicado entero se cumple). **No
> existe rollback**: no se deshace ningún efecto `APPLIED`.

### 12.8 Las dos formas de `U` — `CLASE-A` / `CLASE-B`, y su partición

> **R1-05-73.** La clasificación de `U` por `commit_event` es **exactamente** ésta, **sin solape**:

| forma | condición | consecuencia |
|---|---|---|
| **`CLASE-A`** (unidad no preparada) | las **tres** claves `commit_event`, `commit_event_orden` y `commit_target_sha256` **ESTRICTAMENTE AUSENTES** (§7.2.1 R1-05-4) | la unidad **no** entró en preparación. Para **toda** clase: reconciliar operaciones (§9.11) y, si procede, `PREPARAR_COMMIT`. Para `CONTROL_BOOTSTRAP` **además** deben cumplirse O1-O6 y O8 |
| **`CLASE-B`** (unidad preparada) | las **tres** claves **PRESENTES**, `Evento.model_validate(U.commit_event)` OK y el resto del bloque de preparación coherente | debe existir un `TARGET` coherente; el `TARGET` es un objeto **derivado**, no un estado global: se computa por clase de unidad y se compara con `M` ⇒ `PREDECESSOR` o `TARGET` |
| **`INVALID`** | cualquier otra combinación: una o dos de las tres claves, `null` presente, evento que no valida, `commit_target_sha256` que no corresponde a un `TARGET` recomputado, o bloque de preparación incoherente | **nunca** `CLASE-A` ⇒ `RECOVERY_REQUIRED`, fail-closed, **inmutable** |

> **R1-05-74 (el discriminante es la PRESENCIA, y `null` no es ausencia).** `CLASE-A` exige ausencia
> **estricta**: `{"commit_event": null}` **no** es `CLASE-A`, es `INVALID`. La escritura del BEGIN
> **omite** la clave (§7.2.1 R1-05-12); un `U` con la clave a `null` sólo puede venir de una
> implementación que violó R1-05-4, y el protocolo lo trata como corrupto, **nunca** como
> «unidad abierta». **Nunca** se regenera, **nunca** se sobrescribe parcialmente.

`CLASE-A` **de bootstrap** se computa así (conjunción total; el fallo de cualquier cláusula ⇒
`INVALID_BOOTSTRAP`):

```
O1. U legible y completo, U.tipo_unidad == "CONTROL_BOOTSTRAP"
O2. U.campaña_id == campaña resuelta por el borde (== directorio)
O3. U.turno_tx_id coherente y U.prueba_manifest.existia == false
O4. M NO existe
O5. testigo de clase A persistido en el BEGIN y VÁLIDO AHORA
O6. no existe transicion_pendiente.json (tras reparar)
O7. U.commit_event ESTRICTAMENTE AUSENTE (las tres claves, §7.2.1)
O8. la unidad NO es TARGET ni un reintento-de-commit
```

`INVALID_BOOTSTRAP` (`RECOVERY_REQUIRED`, cero despacho, cero escrituras, cero `unlink`) si
cualquiera de:

| # | condición |
|---|---|
| 1 | `U` **no** es `CONTROL_BOOTSTRAP` (rige el preflight normal, §13.2) |
| 2 | `U` ilegible / formato desconocido / `commit_event` **presente** y no valida |
| 3 | `U.campaña_id` ≠ campaña resuelta, o `turno_tx_id` incoherente |
| 4 | el storage ya no coincide con el testigo de clase A (O5 roto) |
| 5 | apareció **estado productivo ajeno** (artefacto autoritativo de §12.3 con contenido) |
| 6 | identidad divergente (campaña/sesión/aventura ligada ≠ la de `U`) |
| 7 | `commit_event` **divergente**: `id` presente en `E` con payload ≠ `U.commit_event` |
| 8 | falla cualquier invariante (tail físico incompatible, fronteras que no casan ni con `U.prueba_manifest` ni con `TARGET`, `P` no resolvible) |

> **R1-05-75 (el caso general NO se relaja).** `M` ausente **sin** una `U` de `CONTROL_BOOTSTRAP`
> sigue siendo **`INVALID`** en el preflight normal (§13.2).

### 12.9 El testigo de clase A — inventario de ENTRADAS, no lista de rutas ausentes

No se puede re-ejecutar la clasificación de §12.3 cuando el propio bootstrap ya escribió. Hay que
distinguir «estado pre-existente antes del BEGIN» de «artefactos creados por **esta** unidad». La
respuesta mínima es un **testigo** persistido en el BEGIN **antes de cualquier efecto**.

> **R1-05-76bis (INVENTARIO PRODUCTIVO vs ARTEFACTOS DE PROTOCOLO — el testigo no puede romperse a
> sí mismo, PB-3).** El universo que el testigo mide es el **inventario productivo**: lo que prueba
> estado de juego previo. **No** incluye los **artefactos de protocolo**, que son los que el propio
> R1-05 crea para orquestar la unidad y que **por construcción** aparecen **después** del BEGIN:
>
> | clase | qué entra | ejemplos |
> |---|---|---|
> | **productivo** | estado de juego/dominio; el testigo lo mide y su aparición inesperada ⇒ `ROTO` | `fichas/*.json`, `combates/*.json`, `combates/activo.json`, `snapshots/*`, `entidades/*`, `aventuras/*/meta.json`, `E`, `N`, sesiones |
> | **de protocolo (excluido del universo del testigo)** | artefactos que **el propio R1-05** escribe para orquestar la unidad: la `U` **de esta** unidad (`turno_pendiente.json`), sus temporales de publicación (`.{nombre}.{uuid}.tmp`), y el `P` de R0-03 cuando lo abre el protocolo | `turno_pendiente.json`, `.<U>.<uuid>.tmp`, `transicion_pendiente.json` |
>
> Reglas duras:
>
> 1. **Tras el BEGIN, la aparición de la `U` propia NO rompe el testigo.** El testigo se mide antes
>    de publicar `U`; la `U` que aparece después es el **propio coordinador**, no estado productivo.
>    Se **excluye por su ruta exacta y su rol de protocolo**, no por una lista de nombres adivinada.
> 2. **Un artefacto de protocolo residual** (un `.{nombre}.{uuid}.tmp` de una publicación
>    interrumpida) **no** es un `U` publicado ni estado productivo: se ignora en el delta (no se lee,
>    no se promociona) y su limpieza es del protocolo de §18.1. **Nunca** hace `ROTO`.
> 3. **Un fichero productivo nuevo, no explicado, SÍ rompe el testigo** ⇒ `ROTO` ⇒
>    `INVALID_BOOTSTRAP`. Este es el caso SF-4/PB-4 que el inventario debe seguir detectando.
> 4. **Prohibido** usar una **allowlist accidental de nombres** (una lista de paths concretos) como
>    criterio de exclusión: la exclusión es **por clase** (¿es un artefacto de protocolo del
>    protocolo? ¿lo escribe esta unidad?) y el universo productivo se deriva del **contrato de
>    directorios** (§12.4) y de los **dueños reales** del árbol.
> 5. El universo productivo **incluye los ficheros de protocolo legibles de OTRAS unidades** si
>    existieran (`transicion_pendiente.json` ajeno): un `P` que no es de esta unidad es **estado
>    productivo ajeno** ⇒ `ROTO` (su presencia prueba un efecto de dominio previo).

> **R1-05-76 (el testigo es un inventario de ENTRADAS con huella, no una lista de paths).** El
> testigo es el **delta de un inventario durable de entradas PRODUCTIVAS** (§12.4 + R1-05-76bis),
> que **sí** cubre nombres **comodín** no previstos (`fichas/<nuevo_id>.json`, `combates/<nuevo_id>.json`).
> Una lista de rutas concretas **no** prueba su ausencia y queda **revocada** (§26.7.2).

```
U.clasificacion_storage = {
  clase: "A",                      # clase A ⇒ NINGUNA entrada autoritativa existe
  medida_en_begin: {
     M_ausente: true,
     inventario: [                      # inventario PRODUCTIVO observado: VACÍO en clase A
                                         # (si hubiera una entrada productiva, la clase sería B
                                         #  y NO habría bootstrap)
     ],
     inventario_no_autoritativo: [      # las vacías LEGÍTIMAS (§12.3 R1-05-60), con su forma exacta
        {ruta_rel: "entidades/pnj.json", forma: "lista_vacia"},
        {ruta_rel: "narrativa/entradas.jsonl", forma: "stream_0_bytes"}
     ],
     sesion_autoritativa: null,         # clase A de storage ⇒ ninguna sesión (§12.5)
  },
  layout: { M_path, E_path, S_path, N_path },   # rutas que el bootstrap va a tocar
  # exclusión DECLARADA, por CLASE (no por nombre): artefactos de protocolo del propio R1-05
  artefactos_de_protocolo_excluidos: ["turno_pendiente.json", "*.tmp de publicación"],
  operacion: { tool: "turno.confirmar", tipo_evento: "estado_inicializado" }
}
```

> **En clase A el inventario productivo está VACÍO.** Si aparece una entrada productiva, la unidad
> **no** es bootstrapeable: **nunca** se persiste en el testigo de clase A una entrada de fichero
> por-id con contenido (sería contradicción directa con §12.3 R1-05-60 ⇒ clase B).

> **R1-05-77.** El inventario se **deriva del árbol** en el BEGIN y se **re-deriva** en el reintento,
> con la **misma** función y el **mismo** `CONTRATO_DE_DIRECTORIOS` (constante única, G-9). Comparar
> un inventario derivado con una lista escrita a mano es la violación que §12.4 R1-05-62 prohíbe.

#### 12.9.4 La prueba del delta (lo que decide O5)

```
verificar_testigo(c, U) -> OK | ROTO
 1. actual := inventario_productivo(c)          # §12.4 + §12.9 R1-05-76bis: SÓLO productivo
      # los artefactos de PROTOCOLO se EXCLUYEN antes del delta:
      #   · turno_pendiente.json  -> es el propio coordinador (`U`) de ESTA unidad
      #   · .{nombre}.{uuid}.tmp  -> temporales de publicación (§18.1), no publicados
      #   · transicion_pendiente.json  SÓLO si es el `P` que ESTA unidad abrió (por identidad)
 2. eliminados := medida_en_begin.inventario \ actual
      · cualquier entrada PRODUCTIVA **desaparecida**  -> ROTO   # la unidad no borra nada
 3. nuevos := actual \ medida_en_begin.inventario
 4. para CADA entrada PRODUCTIVA nueva:
      M_path    -> ROTO    (el commit ya ocurrió ⇒ rige §13.2/§18.5, no el bootstrap)
      S_path    -> válida SÓLO si es la sesión **objetivo** (id == U.sesion_objetivo_id) y sólo
                   cuando la operación CREATE_BACKED está APPLIED o en curso (§12.7 filas A/B)
      cualquier otra ruta PRODUCTIVA -> ROTO        # estado productivo ajeno
      una entrada **no autoritativa** que ahora es autoritativa (p. ej. `entidades/pnj.json` pasa
        de `[]` a contenido) -> ROTO
 5. para cada entrada presente en ambos: si su `sha256_cabecera` o su `bytes` **cambian** -> ROTO
      · excepción única y declarada: el crecimiento del **prefijo** de la sesión objetivo por
        `_append` de ESTA unidad, medido contra su prueba `APPEND_BACKED` (§15.3)
```

> **R1-05-77bis (lo que NO rompe el testigo).** Una `U` propia que aparece **después** del BEGIN, un
> `.{nombre}.{uuid}.tmp` residual, o el `P` que abrió **esta** unidad: **ninguno** rompe el testigo
> (R1-05-76bis). Esto es exactamente lo que la redacción anterior no decía: medía antes de publicar
> `U` y trataba la propia `U` como entrada nueva ⇒ el testigo **se rompía a sí mismo** en todo
> reintento. La corrección **no** introduce una allowlist de nombres adivinados: excluye por **rol
> de protocolo** dentro del inventario, con el resto del universo derivado del árbol.

> **R1-05-78.** Un tail o artefacto **nuevo** que no sea la sesión planificada por esta unidad ⇒
> testigo roto ⇒ `INVALID_BOOTSTRAP`. **No** se persiste la huella del árbol **entero**: se persiste
> el inventario de las entradas **relevantes** (las del contrato de §12.4), que es lo que la prueba
> necesita; el resto del storage es ajeno por diseño (`storage/_backups/`, `storage/personajes/`).

> **R1-05-79.** **No se introduce semilla.** El BEGIN persiste **sólo** datos **deterministas**
> (`turno_tx_id`, `tipo_unidad`, `campaña_id`, `prueba_manifest`, `fronteras_iniciales`,
> `clasificacion_storage`, `sesion_predecesora_id`, `sesion_objetivo_id`). **No** se añade campo `seed`/`commit_seed`/
> `timestamp_inicial`: el `commit_event_id` deriva del `turno_tx_id` (función pura, recomputable
> idéntica) y el `timestamp` se sella **una vez** en la preparación, porque entre el BEGIN y la
> preparación **ningún** artefacto compara contra un `timestamp` de evento (la comprobación de
> «¿existe el commit?» es de **ausencia** de `id`, y `buscar_por_id` compara por `id`,
> `eventos.py:95-106`).

### 12.10 Preparación del commit y su atomicidad

```
PREPARAR_COMMIT(c, U):
 1. TARGET := recomponer el TARGET definitivo (§13.1.3), determinista desde U
 2. commit_event := construir el evento canónico UNA SOLA VEZ:
      id        = uuid5(NAMESPACE_R1_05, f"{c}:{U.turno_tx_id}:commit")   # §7.5: MISMA fórmula para toda clase (PB-14)
      timestamp = sellado AHORA, una única vez
      tipo      = "estado_inicializado"
      tool      = "turno.confirmar"
      datos     = {… §12.11 …}
 3. persistir en U, ATÓMICAMENTE y DURABLE:   # UNA sola escritura => CLASE-A -> CLASE-B
      U.commit_event         := commit_event.model_dump()   # envolvente COMPLETA
      U.commit_event_orden   := (len(U.suboperaciones) - 1) si hay suboperaciones, else 0   # §7.6 R1-05-22
      U.commit_target_sha256 := sha256(TARGET_json)
    actualizar_pending_atomico_durable(U)     # §18.3
 4. SÓLO AHORA entrar en la máquina de preflight y, si procede, despachar
```

> **R1-05-11.** Los tres campos del paso 3 son **una sola** escritura atómica de `U`
> (`io.py:10-22`: `mkstemp(dir=parent)` + `fsync` + `os.replace`), **no** tres. Es la **única**
> transición `CLASE-A → CLASE-B` (§7.2.1 R1-05-4).
>
> **R1-05-80 (los tres campos son inseparables y cada uno tiene lector).** `commit_event` es el
> evento que se despacha; `commit_target_sha256` es la comprobación **rápida** de que el `TARGET`
> recomputado es el **mismo** (y la que detecta que un tercero escribió `M` entre intento y
> reintento); `commit_event_orden` fija contra **qué** evidencia se compuso ese `TARGET`
> (§7.6 R1-05-22). Los tres se leen en el preflight (§13.2.1.c). Escribir sólo `commit_event` deja
> el bloque **incompleto** ⇒ `INVALID` (§7.2.1 R1-05-10).
>
> **R1-05-81.** **NO** se publica `commit_event` por partes. Resultado tras un crash:
> **antes** del `os.replace` la `U` publicada sigue siendo la `CLASE-A` válida (el `tmp` **no** es
> publicación); **después** la `U` publicada es la `CLASE-B` **completa**. No existe el estado
> normal «parcialmente publicado».
>
> `os.replace` es atómico **dentro del mismo sistema de ficheros** y el `tmp` se crea **en el mismo
> directorio** del destino (`io.py:13`), así que el rename no cruza sistemas de ficheros y no hay
> estado intermedio publicable. La única vía de parcialidad sería escribir in situ (no es el caso) o
> publicar en dos escrituras (prohibido). El `*.tmp` residual **no** es un `U` publicado: tiene otro
> nombre, no lo lee nadie y **no** se promociona.
>
> **R1-05-31.** Desde el instante en que el paso 3 retorna, `U.commit_event` es **INMUTABLE**: existe,
> es legible y **ningún** reintento lo reconstruye. Todo reintento usa **exactamente** el almacenado.

### 12.11 El primer manifest — todos los campos explícitos

**Prerrequisito de la tabla (Corrección 1, SF-2):** la tabla se aplica **sólo** cuando la operación
propia del bootstrap (la `CREATE_BACKED` de la sesión, §12.6) está **`APPLIED`**. Si la sesión no se
ha creado, **no hay COMMIT** (§12.7 R1-05-68): no existe una fila «sesión ausente» en esta tabla
porque no existe un primer manifest en ese estado.

| campo | autoridad | valor con la sesión **`APPLIED`** |
|---|---|---|
| `version_schema` | constante del protocolo | `2` |
| `id` | el protocolo: `uuid5(NAMESPACE_R1_05, f"{c}:{turno_tx_id}:manifest")` | derivado del `turno_tx_id` |
| `campaña_id` | campaña resuelta por el borde | == directorio |
| `sesion_id` | la sesión creada en §12.6 | **el `U.sesion_objetivo_id` planificado**, persistido en `U` y verificado por la prueba de la `CREATE_BACKED`. **Nunca `None`** en esta fila |
| `sesion_bytes_confirmados` | `longitud_fisica(S)` **post-`fsync`**, medido **después** de que la creación esté `APPLIED` (§12.11 R1-05-82bis) | **`> 0` siempre**: la cabecera de apertura (`sesion.py:233-239`) tiene bytes. `0` con la sesión `APPLIED` ⇒ `INCOHERENCIA_PROTOCOLO` (§12.6 R1-05-66). **Nunca `None`**, nunca un offset fabricado |
| `narrativa_bytes_confirmados` | `longitud_fisica(N)` post-`fsync` (§12.11 R1-05-82bis) | `0` y `N` ausente o de 0 bytes **demostrado** por P5 (§12.3). **Nunca `None`**, nunca un `0` fabricado: si `N` tiene bytes, este bootstrap **no** es de clase A |
| `evento_confirmado_id` | `commit_event.id` | el del `estado_inicializado` |
| `turno` | literal | `0` |
| `escena_actual` | literal | `""` |
| `fase_actual` | predicado puro: no hay combate activo | `EXPLORACION` |
| `personaje_activo_id` | derivación sin leer `M` (§13.4) | el inferido, o `None` |

> **R1-05-82.** En el bootstrap las fronteras son enteros **medidos** (§12.6 R1-05-67), **nunca**
> `None` (desconocido) y **nunca** un `0` que no se haya medido. `None` sólo lo produce el migrador
> v1→v2 (§16.4) o un `M` legado. Afirmar `0` sólo es posible porque §12.3 P4/P5 lo **midió**
> (0 bytes exactos) y, para la sesión, porque la creación está `APPLIED` y su cabecera tiene bytes.

> **R1-05-82bis (`longitud_fisica(path)`: la ÚNICA primitiva de medida; ausente ≠ 0 salvo por
> contrato).** Todo cálculo de frontera —el BEGIN (§10.2 paso 6), el COMMIT (§13.1 paso 4), el
> bootstrap (§12.11) y la admisión (§14.2)— usa **esta** primitiva, y **sólo** ésta:
>
> ```
> longitud_fisica(path) -> int | ERROR
>     si not path.exists():                       # ausencia
>         si artefacto_definido_como_stream_vacio(path):  # SÓLO E, N
>             return 0
>         return ERROR(fail-closed: ausencia inesperada)   # fichas, M, entidades, …
>     si not path.is_file():  return ERROR(no es fichero regular)
>     return path.stat().st_size
> ```
>
> | artefacto | ¿ausencia ⇒ 0? | por qué |
> |---|---|---|
> | `E`, `N` (`jsonl` append-only) | **sí** | su contrato define «ausencia == stream vacío» (§12.3 R1-05-60: stream de 0 bytes es el estado inicial real) |
> | `S` | **no** | ausencia de la sesión autoritativa es un **error** de integridad, no un stream vacío (la sesión o existe con cabecera, o no se puede declarar) |
> | cualquier fichero por-id, `M`, entidades | **no** | su ausencia significa otra cosa (no hay entidad / no hay manifest); se trata por su propio predicado, **nunca** como `0` |
> | error de `stat` (permisos, E/S, no regular) | **fail-closed** | nunca se sustituye por `0` |
>
> **Prohibido** generalizar «ausente = 0» a artefactos donde la ausencia significa otra cosa. La
> tabla de la matriz de crash y el pseudocódigo del COMMIT usan **exactamente** esta regla
> (contradicción resuelta: antes §13.1 :stat(N).st_size: ejecutaba `stat` sobre un `N` que podía no
> existir, mientras §12.3 declaraba `N` ausente = 0).

> **R1-05-83 («no inventar certeza»).** El bootstrap **sólo** declara fronteras que puede **medir
> del disco en el instante del COMMIT**. Si cualquier frontera no se puede probar (`E` con línea
> inválida, `S` con cola sin `\n`, sesión ambigua, `M` histórico ilegible), **no** continúa:
> `BOOTSTRAP_DELEGADO_A_R1_06`, cero escrituras.

> **R1-05-84 (el COMMIT nunca escribe `sesion_id = null`).** Un `M` v2 **escrito por el COMMIT**
> declara siempre el id de la sesión autoritativa vigente. El **único** `M` v2 válido con
> `sesion_id == null` es el que produce el **migrador** v1→v2 (§16.4): copia el v1 (que admite
> `None`, `estado.py:35`) y lo deja con sus **tres** fronteras a `null` — un manifest declaradamente
> UNKNOWN. La combinación `sesion_id == null` **con** `sesion_bytes_confirmados` entero **no tiene
> productor**, y la admisión la rechaza por `RECOVERY_REQUIRED` (§14.2 paso 6).

---

## 13. Commit

### 13.1 Orden exacto

```
COMMIT(unidad) -> APPLIED_CTX | RECOVERY_REQUIRED
 1. reparar_transiciones(c)                    # R0-03 SIEMPRE primero (§13.5)
 2. clasificar TODOS los efectos (operaciones y suboperaciones) (K5 §9.3 R1-05-154)
      · cualquier efecto en OPEN/INTENT/NOT_APPLIED/UNDECIDABLE -> **no se prepara**:
        RECOVERY_REQUIRED, o la acción de K5 (re-adjudicación y, sólo si procede, replay exacto, o
        aborto limpio de la unidad). **PREPARE exige TODOS los efectos APPLIED** (§15.8 R1-05-161);
        **no existe** el commit parcial
      · alguna APPLIED con ordinal > alguna INTENT -> RECOVERY_REQUIRED (orden roto)
 3. e_tail := último id físico de E             # ANTES del commit event; puede ser None
 4. sesion_bytes := longitud_fisica(S_autoritativa) ; narrativa_bytes := longitud_fisica(N)
    # primitiva ÚNICA de K4 (§7.2.4 R1-05-151 / §12.11 R1-05-82bis): N ausente => 0 (stream legal);
    # S ausente NO es 0 => INVALID/fail-closed. Medidos DESPUÉS del fsync.
 4-bis. COBERTURA CONTIGUA (K4 §7.2.4 R1-05-152, I-17): ver la fórmula única allí.
    · E : eventos presentes en el predecesor o reclamados por suboperaciones APPLIED de la unidad.
          Un evento VÁLIDO NO reclamado => NO CUBIERTO => BLOQUEAR.
    · S : **stream OBJETIVO exclusivamente**: desde `U.sesion_objetivo_frontier.byte_offset` hasta
          `longitud_fisica(S_objetivo)`, TODO byte cubierto por operaciones APPLIED (ventanas
          encadenadas). Nunca se usa `sesion_predecesora_frontier` para medir el objetivo.
    · N : desde U.fronteras_iniciales.narrativa_bytes hasta longitud_fisica(N).
    cualquier byte NO explicado, o cualquier id de evento NO reclamado
        -> COMMIT BLOQUEADO: INVALID / UNDECIDABLE + RECOVERY_REQUIRED, cero escrituras
 5. TARGET := M_actual con                       # §13.1.3: recomposición determinista, toda clase
      id := uuid5(NAMESPACE_R1_05, f"{c}:{turno_tx_id}:manifest")  si M NO existe (bootstrap)
            M.id  si M existe (el id del manifest NO cambia de unidad en unidad)
      turno := turno_base + (1 si tipo_unidad == "NORMAL" else 0)
      sesion_id := U.sesion_objetivo_id          # rol de sesión OBJETIVO (§7.2 R1-05-8bis)
      sesion_bytes_confirmados := U.sesion_objetivo_frontier.byte_offset   # K4 §7.2.4 (dueño único)
      narrativa_bytes_confirmados := narrativa_bytes
      evento_confirmado_id := commit_event.id          # preasignado y ya persistido
      escena_actual := escena_target (§13.3 R1-05-89; ∅ APPLIED => predecesor)
      fase_actual := COMBATE si hay combate activo (cargar_activo, combate.py:143-153) else EXPLORACION
      personaje_activo_id := derivación sin leer M vivo (§13.4)
 6. commit_event := construir UNA SOLA VEZ (§13.1.1), con timestamp sellado
 7. persistir en U (UNA escritura atómica): commit_event, commit_event_orden,
    commit_target_sha256 ; fsync
      # commit_event_orden := len(suboperaciones) - 1 si hay subops, 0 si no (§7.6 R1-05-22)
 8. preflight_commit(c, U) -> PREDECESSOR | TARGET | INVALID          (§13.2)
      · PREDECESSOR -> UN despacho de turno.confirmar(target=TARGET, eventos=[commit_event])
      · TARGET      -> CERO despacho (no-op verificado)
      · INVALID     -> RECOVERY_REQUIRED, cero escrituras
 9. verificar: M cargado == TARGET (round-trip) ; tail_físico(E) == commit_event.id
               ; len(S) == sesion_bytes_confirmados ; len(N) == narrativa_bytes_confirmados
10. eliminar_pending_durable(U) ; fsync del directorio
11. sólo ahora la unidad está CERRADA; el REPL admite input nuevo
```

> **R1-05-139 (I-FRONTERA-E).** Tras un COMMIT limpio, `M.evento_confirmado_id` es **exactamente** el
> `id` de la última línea **física** de `E`. Ninguna operación posterior a la escritura de `M` y
> anterior al `unlink` de `U` puede apendar eventos: el COMMIT es el último productor de eventos de
> la unidad (el bucle ya cerró la unidad y §10.1 prohíbe abrir otra con `U` presente).
>
> **Caso de cero eventos mecánicos:** un turno sin ninguna tool mutante produce `E` con
> `e_tail = None` (log ausente o vacío) y **sí** un `turno_confirmado`. Tras el COMMIT se cumple
> `tail(E) == commit_event.id` porque el commit apenda el **primero**. `e_tail` no es la frontera:
> es **dato de diagnóstico** dentro del evento. La frontera es `evento_confirmado_id`, que se
> **conoce antes** de escribir `M`.

### 13.1.1 Commit event canónico

> **R1-05-53.** El evento de commit de una unidad se construye **exactamente una vez**, se persiste
> en `U` **antes** de que exista efecto alguno del COMMIT, y **todos** los reintentos usan **esa
> misma representación**. El reintento **no** invoca el constructor del evento: lo **lee** de `U`.

`crear_evento` sella `timestamp` con `default_factory` (`evento.py:25-26,43-45`), luego **cada**
llamada produce un `timestamp` nuevo. Si el reintento reconstruyera el evento, la comparación de
igualdad —que **sí** compara `timestamp`, porque `afirmar_evento` compara `model_dump_json()`
completo (`eventos.py:121-129`)— daría `INTEGRITY_ERROR` en lugar de un cierre idempotente.

Se persiste la **envolvente completa** (los 9 campos de `Evento`, incluidos `id` y `timestamp`). Es
pequeña: un `Evento` típico < 400 bytes y el commit es **uno** por unidad. **No** se persiste el
`TARGET` completo ni estado de dominio duplicado: el `TARGET` se recompone (es determinista) y se
persiste sólo su **huella** (`commit_target_sha256`), para detectar que un tercero escribió `M` entre
el intento y el reintento — el mismo papel que la huella del pendiente (`transicion.py:975-996`), sin
duplicar el modelo.

`Evento` **no** gana ningún campo: `crear_evento` acepta `**kwargs` (`evento.py:44`) y `Evento`
consume `timestamp` (`evento.py:34`). El paso 6 es construible **hoy**: `Evento(id=…, timestamp=…, tipo=…)`
o `crear_evento("turno_confirmado", id=…, timestamp=…)`.

> **R1-05-85.** Si la implementación prefiere un helper, debe ser uno que reciba `timestamp`
> **obligatorio**. Lo que **no** puede existir es una ruta de reintento que llame al constructor de
> eventos sin `timestamp`. **No** se introduce un campo `tool_call_id`: `ToolCall.id` existe
> (`cliente.py:91-95`) pero no es una correlación de recuperación (una tool puede emitir varios
> eventos y `Evento` no tiene ese campo). Añadirlo a `Sesion.registrar_tool_call`
> (`sesion.py:376-377`) es **diagnóstico**, no protocolo.

### 13.1.2 El evento canónico de `CONTROL_NUEVA` — **una** transición, **una** lista de eventos

> **R1-05-36 (una transición, un evento, un escritor de `M`; `sesion.activar` NO existe).** Se fija
> así, y no queda ninguna mención de `sesion.activar` ni de `sesion_activada` con valor normativo
> (revocación histórica en §26.7.2):

1. **`sesion.activar` NO EXISTE.** La única herramienta que escribe `M` es `turno.confirmar`
   (§20.2). Las tools `INTERNAL` de R1-05 son **una**: `turno.confirmar` (§11.4).
2. **`CONTROL_NUEVA` produce UN (1) solo evento de dominio**, y es su `commit_event` canónico,
   construido en `PREPARAR_COMMIT` (§13.1 paso 6-7) y persistido **antes** del despacho:
   `tipo = "sesion_activada"` (es el **nombre del tipo de evento**, no un evento aparte),
   `tool = "turno.confirmar"`, `datos = {sesion_id_nuevo, sesion_id_anterior, bytes_confirmados}`.
   El `id` es `uuid5(NAMESPACE_R1_05, f"{c}:{turno_tx_id}:commit")` (§7.5): **una** función pura,
   recomputable, sin semilla.
3. **La activación de la sesión es un EFECTO de la unidad**, no un evento: es la `CREATE_BACKED` de
   §9.9 paso 4 con su prueba sellada antes del efecto (§15.4) y su clasificación por bytes
   (§12.7 filas A/B/C/D). Su consecuencia en `M` (`sesion_id` := `U.sesion_objetivo_id`, `sesion_bytes_confirmados`) va en el
   **mismo** `TARGET` que el resto de ejes, y se materializa en el **único** `turno.confirmar`.
4. **Orden del commit = el de §13.1**, idéntico para toda clase:
   `reparar` → clasificar → cobertura contigua → `TARGET` → `PREPARAR_COMMIT` (una escritura) →
   preflight → **un** despacho de `turno.confirmar(target=TARGET, eventos=[commit_event])` →
   verificar → `unlink U`. **Una** escritura de `M`, **un** evento, **un** incremento nulo de
   `turno` (es unidad administrativa, §9.5).
5. **Prueba**: la de `E` (el evento del commit) y la de `CREATE_BACKED` de la sesión. Si el crash
   ocurre entre ambas, la unidad es `CLASE-A` (o `CLASE-B` si ya preparó) y §9.11 la recupera; las
   matrices F1-F4 y G1-G7 (§18.7-§18.8) siguen siendo las suyas.

> **R1-05-86 (una sola escritura de `M`).** Ni `CONTROL_NUEVA` ni ninguna otra clase puede producir
> dos escrituras de `M` en una unidad: el `TARGET` se compone **una** vez en el paso 5 de §13.1 y lo
> escribe **una** vez la única llamada a `turno.confirmar`. Un segundo escritor de `M` sería un
> segundo juicio sobre «cuál es el punto confirmado» (I-10).

### 13.1.3 `TARGET` — objeto derivado, **no** un estado global

> **R1-05-87.** El `TARGET` **no es un estado de `U`**: se **recompone** de forma determinista desde
> `(M, U, pruebas)` en el momento de preparar el commit (paso 5 de §13.1), y su huella se persiste
> (`commit_target_sha256`). En consecuencia:

| clase de unidad | recomposición del `TARGET` (idéntica para toda clase) |
|---|---|
| `NORMAL` | `M` + `turno := turno_base + 1` + la sesión autoritativa (`sesion_objetivo_id`) + las **tres** fronteras medidas + `escena_actual` (§13.3 R1-05-89) + `fase_actual` (§13.4) + `personaje_activo_id` (§13.4) |
| `TOOL` | íd. con `turno := turno_base` |
| `CONTROL_NUEVA` | íd. con `turno := turno_base`, `sesion_id := U.sesion_objetivo_id` y `sesion_bytes_confirmados := U.sesion_objetivo_frontier.byte_offset` **medido tras la `CREATE_BACKED` `APPLIED`** |
| `CONTROL_CIERRE` | íd. con `turno := turno_base` |
| `CONTROL_BOOTSTRAP` | íd. con `M` **inexistente**: todos los campos derivados de un `M` vacío según §12.11, `turno := 0` y `evento_confirmado_id := commit_event.id` |

> **R1-05-88 (el `TARGET` es recomputable; no se persiste).** Persistir el `TARGET` completo sería
> duplicar el manifest antes de que exista y crear una segunda verdad. Se persiste **sólo** su
> huella; el juez es la **igualdad de campos** de `M` contra el `TARGET` recomputado en el preflight
> (§13.2 paso 4), y la huella es el atajo que detecta un `M` ajeno entre intento y reintento.

### 13.2 Preflight: `PREDECESSOR` / `TARGET` / `INVALID`

Antes de despachar el commit, el coordinador computa el estado previo:

**Precondición de la máquina:** `U` es **`CLASE-B`** (las tres claves presentes, §12.8). Una `U`
**`CLASE-A`** **no** entra aquí: se recupera por §9.11 (reconciliar operaciones y, si procede,
`PREPARAR_COMMIT`). Si el arranque encuentra una `CLASE-A` y la manda a este preflight, el protocolo
falla: por eso el paso 3 exige `CLASE-B` **explícitamente** y no «un `commit_event` que valide».

```
PREDECESSOR : M == predecesor esperado, decidido por U.prueba_manifest (§7.1.1):
                · prueba_manifest.existia == true  =>  sha256(M) == prueba_manifest.sha256
                                                       ∧ campos(M) == prueba_manifest.representacion
                                                       ∧ M.turno == U.turno_base
                                                       ∧ M.campaña_id == U.campaña_id
                                                       ∧ la frontera de sesión de M casa con
                                                         SessionFrontier(sesion_predecesora).byte_offset
                · prueba_manifest.existia == false =>  M NO existe (sólo CONTROL_BOOTSTRAP)
              ∧  commit_event.id NO está en E
TARGET      : M == TARGET exacto (igualdad de CAMPOS, §13.1.3)  ∧  sha256(TARGET) ==
              U.commit_target_sha256  ∧  E[commit_event.id] === U.commit_event (byte a byte)
              ∧  tail físico estricto de E == commit_event.id  ∧  M.evento_confirmado_id ==
              commit_event.id  ∧  len(S) == TARGET.sesion_bytes_confirmados
              ∧  len(N) == TARGET.narrativa_bytes_confirmados
              ∧  commit_event_orden == (len(suboperaciones) - 1) si hay subops, else 0  (§7.6 R1-05-22)
INVALID     : ninguna de las dos, o cualquier comprobación de integridad falla
```

`M == PREDECESSOR` **no** se decide por «ejes coherentes» (no era decidible: `U` no guardaba los
campos del predecesor); se decide por la **prueba de predecesor** persistida en el BEGIN. `M ==
TARGET` se decide por **campos** (el `TARGET` es determinista), no por huella suelta: la huella
`commit_target_sha256` es la comprobación **rápida** y la igualdad de campos es el juez. `INVALID`
incluye: `U` no es `CLASE-B`; `M` no iguala `prueba_manifest` **ni** el `TARGET`; `M == TARGET` pero
`commit_event.id` ausente de `E` tras la reparación; mismo `id` con payload distinto; tail físico
incompatible; fronteras distintas; `commit_event_orden` incoherente; hueco en la cobertura contigua.

```
preflight_commit(c, U) -> PREDECESSOR | TARGET | INVALID
 1. reparar_transiciones(c)                     # PRIMERO: cierra cualquier P abierto
      TransicionPendienteNoResolvible -> INVALID
 2. validar U ESTRICTAMENTE (§13.2.1)           # incluye CLASE-A/CLASE-B; CLASE-A => se devuelve
                                                # el control a §9.11, NO se sigue por aquí
 3. leer M (ausente o ilegible -> INVALID)      # M ausente sólo vale en CONTROL_BOOTSTRAP (§12.2)
 4. TARGET := recomponer (determinista, §13.1.3) y comparar:
      · M == U.prueba_manifest        -> PREDECESSOR (candidato)
      · M == TARGET                   -> TARGET (candidato)
      · ninguna de las dos            -> INVALID
 5. commit_event := Evento.model_validate(U.commit_event)      # lo PERSISTIDO
 6. ev_actual := buscar_por_id(c, commit_event.id)             # eventos.py:95
 7. validar_eventos_estricto(E)                                 # §14.3
 8. cobertura contigua (§13.1 paso 4-bis)                       # hueco => INVALID
 9. clasificar según §13.2
```

#### 13.2.1 Validación estricta de `U` — validador de K1-K6, no un segundo protocolo

> **R1-05-94ter (`validar_U` valida los kernels; no los reescribe — DV-2/DV-4/VALIDAR_U).**
> `validar_U` **no** introduce semántica: comprueba que el payload de `U` **es conforme a K1-K6**.
> **No** restablece el ciclo de vida (K2 §9.11), **no** define la propiedad de prueba (K3 §15.1),
> **no** define la semántica de recuperación (K5 §9.3) ni los tipos de sesión (K6 §9.12): cada regla
> de abajo **cita el kernel que verifica**. Un `validar_U` que define una regla ausente de K1-K6 es un
> **defecto**: la regla se mueve al kernel o se borra.
>
> **Alcance exacto (VALIDAR_U, cerrado en esta corrección).** `validar_U` valida **cuatro** cosas y
> sólo cuatro: **K1** (la representación durable: formas, `EfectoPersistido`), **K3** (propiedad: un
> dueño, una prueba, `clase` ⇔ tipo exacto de prueba) y **K6** (legalidad por `tipo_unidad` × fase,
> §7.2.4 R1-05-150bis) más los **invariantes del ciclo de vida** declarados en §8. **No** decide la
> recuperación (K5 §9.3), **no** prepara ni despacha el commit (K2 §9.11/§13), **no** fabrica pruebas
> ni fronteras. Sólo **rechaza** payloads no conformes.
>
> **`validar_U` es MECÁNICO (SD-1..SD-8).** Comprueba, en este orden, **nueve** cosas y ninguna más:
> (1) esquema de K1 (§7.2, §7.2.1); (2) `tipo_unidad` × fase contra la tabla de K6/K4 (§9.12,
> §7.2.4 R1-05-150bis); (3) propiedad K3 (§15.1); (4) **discriminante del efecto** (`EVENT_BACKED` ⇒
> `PruebaEvento`, `APPEND_BACKED` ⇒ `PruebaAppend`, `CREATE_BACKED` ⇒ `PruebaCreate`); (5) relación
> `op_padre` (pertenencia y orden, **sin** herencia); (6) `SessionFrontier` por tipo × fase;
> (7) bindings (§7.2.3 R1-05-7ter); (8) ordinales (§7.2.2 R1-05-13bis); (9) `PREPARED` ⇒ **todos**
> los efectos `APPLIED`. **No** introduce ninguna regla semántica nueva: si una regla de abajo no cita
> un kernel K1-K6, es un defecto.
>
> **Debe ACEPTAR, sin excepción:** una `Operacion` con `efecto == None` (contenedora pura), una
> `Suboperacion` `CREATE_BACKED` con `PruebaCreate` y una `Suboperacion` `APPEND_BACKED` con
> `PruebaAppend`, siempre que satisfagan K1/K3/K6. **Debe RECHAZAR:** una subop cuya legalidad se
> haga depender de la clase del efecto del padre, y cualquier `estado` fuera del enum productivo de
> §7.3.1 regla 3 (§13.2.1.f.2).
>
> ```
> validar_U(c, U) -> CLASE_A | CLASE_B | INVALID(motivo)     # antes de CUALQUIER decisión
>  a. version_schema == 2 y el payload deserializa con el esquema v2 (campos obligatorios presentes);
>     version_schema NO SOPORTADA (≠ 2) => INVALID (fail-closed, nunca "lo ignoro")   # K1 §7.2
>  b. tipo_unidad ∈ {NORMAL, TOOL, CONTROL_NUEVA, CONTROL_CIERRE, CONTROL_BOOTSTRAP}   # K6 §9.12
>  c. turno_tx_id: cadena no vacía; campaña_id == campaña resuelta                       # K1 §7.2
>  c-bis. ROLES DE SESIÓN POR TIPO × FASE (K6 §9.12 + K4 §7.2.4 R1-05-150bis — **tabla ÚNICA**):
>     · sesion_predecesora_id y sesion_objetivo_id: campos PRESENTES (el campo único `sesion_id`
>       ambiguo NO se acepta). Un solo rol con dos significados => INVALID.
>     · `sesion_predecesora_frontier` y `sesion_objetivo_frontier` son los **dueños serializados** de
>       las dos fronteras (SD-4): el frontier del predecesor NO se busca en `fronteras_iniciales` ni
>       se reutiliza para el objetivo. `sesion_predecesora_frontier.session_id ==
>       sesion_predecesora_id` (o `null` ⇔ el ID es `null`); `sesion_objetivo_frontier.session_id ==
>       sesion_objetivo_id` cuando el campo no es `null`.
>     · **La fila aplicable se busca en la tabla de §7.2.4 R1-05-150bis por (`tipo_unidad`,
>       fase serializada, adjudicación de la `CREATE_BACKED` del objetivo).** Exactamente una fila
>       aplica; NINGUNA o DOS => INVALID (no se elige).
>     · CONTROL_BOOTSTRAP: el predecesor es AUSENTE/null en TODAS las fases (aceptado, y su frontera
>       de predecesor NO se exige ni se construye: `sesion_predecesora_frontier == null`); el objetivo
>       es el ID PLANIFICADO presente desde el BEGIN, y `sesion_objetivo_frontier` es AUSENTE
>       (`null`) antes de la `CREATE_BACKED` APPLIED y OBLIGATORIA desde ella; en PREPARED el
>       objetivo (frontera incluida) es OBLIGATORIO.
>     · CONTROL_NUEVA: predecesora y objetivo PRESENTES (IDs distintos son el caso NORMAL de una
>       rotación); `sesion_objetivo_frontier` es AUSENTE (`null`) antes de la `CREATE_BACKED` APPLIED
>       —ausencia que NO es error— y OBLIGATORIA desde ella, atada a `sesion_objetivo_id`. Un frontier
>       objetivo presente antes de crear la sesión => INVALID.
>     · NORMAL/TOOL/CONTROL_CIERRE: predecesora == objetivo con el MISMO session_id y AMBOS
>       presentes; falta uno o alguno es null => INVALID. Sus dos frontier COINCIDEN, y
>       `sesion_objetivo_frontier` es PRESENTE **desde el BEGIN** (el objetivo es el mismo stream que
>       el predecesor, §10.2 paso 6-bis): un `null` aquí ⇒ INVALID.
>     · **la frontera objetivo NO se compara con «la longitud de la cabecera» de forma universal
>       (SF-2).** La regla depende del CASO, no de un equality global con `header length`:
>       · **SIN ROTACIÓN** (`NORMAL`/`TOOL`/`CONTROL_CIERRE`): el objetivo es el **mismo stream** que
>         el predecesor; su `byte_offset` debe coincidir **EXACTAMENTE** con la frontera predecessor
>         **medida/confirmada para ese mismo stream** en el BEGIN (`sesion_predecesora_frontier.byte_offset`,
>         §10.2 paso 6-bis), **NO** con la longitud de la cabecera. Con registros tras la cabecera,
>         `F.byte_offset > header_length` es **legal** ⇒ `VALID` (caso obligatorio: NORMAL BEGIN con
>         `F.byte_offset > header length`). Sus dos frontier COINCIDEN en `session_id` y en `byte_offset`.
>       · **NUEVA SESIÓN** (`CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`): antes de la `CREATE_BACKED` APPLIED,
>         `target_id` **planificado PRESENTE** y `target_frontier == null` (ausencia legal). Desde que
>         la `CREATE_BACKED` acaba de quedar `APPLIED`, el `byte_offset` inicial de la frontera objetivo
>         es la **frontera física exacta de la sesión recién creada tras escribir/`fsync` su cabecera
>         canónica** — en ESE instante `byte_offset = longitud real de la cabecera creada` —; pero esa
>         igualdad **NO** es un invariante universal de toda la unidad: tras posteriores efectos
>         **legítimos** sobre `S2` la frontera objetivo **avanza más allá** de la cabecera, y en
>         `PREPARED` (o en cualquier fase desde `APPLIED`) la frontera **confirmada exacta ACTUAL**
>         puede ser **≥ header length**. **No** se congela el target en la cabecera.
>       · `validar_U` **discrimina** por `tipo_unidad × fase × si la sesión objetivo acaba de ser
>         creada o ya avanzó por efectos legítimos**; **no** puede usar un equality universal con la
>         longitud de la cabecera.
>     · `sesion_objetivo_id` es el MISMO en todas las fases de la unidad: materializar la frontera
>       NO cambia el ID planificado.
>     Cualquier campaña_id distinta => INVALID                                       # K4 §7.2.4
>  d. prueba_manifest coherente: existia:true => representacion completa y no null;
>     existia:false => representacion null (sólo CONTROL_BOOTSTRAP)                      # K1 §7.1.1
>  e. fronteras y roles coherentes con prueba_manifest: si existia:true,
>     sesion_predecesora_frontier.byte_offset == prueba_manifest.representacion.sesion_bytes_confirmados
>     (íd. narrativa); discrepancia -> INVALID                                          # K4 §7.1.1 R1-05-8
>  e-bis. PREPARED ⇒ TODOS LOS EFECTOS APPLIED (K5 §9.3 R1-05-154, §13.1 paso 2, G-14, SD-6):
>     si las tres claves commit_event* están PRESENTES (CLASE-B), TODO `EfectoPersistido` de
>     `U.operaciones` y `U.suboperaciones` tiene estado == "APPLIED". Cualquier efecto en
>     "INTENT"/"NOT_APPLIED"/"UNDECIDABLE" con las tres claves presentes => INVALID
>     (no es una regla nueva: es la forma serializada imposible «PREPARED con efecto pendiente»).
>  f. DUENOS Y PRUEBAS DISCRIMINADAS POR CLASE — **la representación es UNA** (K1 §7.3.1 + K3 §15.1,
>     DV-3/DV-4/DV-5/FD-1/FD-2). ids únicos (`op_id`, `subop_id`); `op_padre` referencia una
>     `Operacion` **presente**; ordinales por `f-bis`.
>       f.1. **FORMA DE `Operacion` (§7.3.2).** Cada `Operacion` es **una** de dos formas:
>            · **contenedora pura**: `efecto == None` **y** sin `clase`/`estado`/`prueba`/
>              `replay_envelope` propios — **ACEPTADA** sin exigirle prueba ni sobre (§7.3.2 (i));
>            · **dueña de UN efecto**: `efecto != None`, completo (clase, estado, prueba de su clase
>              desde el primer instante, sobre si es re-despachable) **dentro** de ese campo.
>            Una `Operacion` con `efecto == None` **y** prueba/estado/clase propios ⇒ **INVALID**;
>            una `Operacion` con campos de efecto **fuera** de `efecto` ⇒ **INVALID** (no hay campos
>            paralelos que puedan discrepar).
>       f.2. **FORMA DE `Suboperacion` (§7.4).** `efecto` **OBLIGATORIO**, presente y **COMPLETO**
>            (clase, estado, prueba de su clase, sobre). Su **legalidad la decide `Suboperacion.efecto`**
>            (clase ⇔ prueba, f.3), **nunca** la clase del efecto de `op_padre`: un padre contenedor
>            puro (`efecto == None`) es **válido** y **no** condiciona a sus hijas (§7.3.2 (i), SD-2).
>            Un `estado` fuera del enum productivo (`INTENT`/`APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`,
>            §7.3.1 regla 3) ⇒ **INVALID siempre**; en particular el literal legado `"APPEND"`
>            **no** es un estado de R1-05 y se rechaza como formato legado inválido (fail-closed
>            hacia R1-06). La prueba **no** se lee ni se escribe en ningún campo de `U` fuera de
>            `efecto.prueba` (no existe `U.prueba_create` ni ningún espejo de la prueba, SE-1).
>       f.3. **`clase` ⇔ TIPO EXACTO DE PRUEBA** (K1 §7.3.1 regla 1). Para **todo** efecto (de
>            operación o de suboperación, en cualquier estado del enum productivo):
>            · `EVENT_BACKED`  ⇒ `prueba` = **`PruebaEvento`** (`eventos` = envolventes completas),
>              y **NO** se le exige ni se le admite `PruebaAppend`/`PruebaCreate`;
>            · `APPEND_BACKED` ⇒ `prueba` = **`PruebaAppend`**; con `modo_replay == "REPLAYABLE"`
>              exige `bytes_canonicos_hex` no vacío, `len(bytes) == bytes_len`,
>              `sha256(bytes) == payload_sha256`; con `modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"`
>              (FORMA B, R1-05-104) exige `artefacto` canónico y `offset_inicial` y **no** exige los
>              campos del payload de replay (`bytes_len`/`payload_sha256`/`offset_final_esperado`/
>              `bytes_canonicos_hex` ausentes). Un residuo con `bytes_canonicos_hex` presente, o un
>              `REPLAYABLE` sin él, ⇒ **INVALID** (SF-3);
>            · `CREATE_BACKED`  ⇒ `prueba` = **`PruebaCreate`**
>              (`{ruta canónica relativa, id_esperado, contenido_sha256, cabecera_bytes_hex}`).
>            **INVALID** de forma explícita: `EVENT_BACKED`+`PruebaAppend`,
>            `APPEND_BACKED`+`PruebaCreate`, `CREATE_BACKED`+`PruebaEvento`, **dos** pruebas para un
>            efecto, **cero** prueba (ningún estado la omite: el enum productivo de §7.3.1 regla 3
>            no incluye ningún valor sin prueba), y
>            `CREATE_BACKED` **sin** campo de prueba (era el defecto FD-1: `CREATE_BACKED` **tiene**
>            forma serializada, también en `Suboperacion.efecto`, §7.4 R1-05-159/159bis).
>       f.4. **UN DUEÑO POR EFECTO (K3 §15.1 regla 1).** El `EfectoPersistido` de un efecto vive en
>            `Operacion.efecto` **o** en `Suboperacion.efecto`, **nunca en los dos**: dos dueños del
>            mismo efecto (misma identidad, o prueba duplicada padre/hijo) ⇒ **INVALID**.
>       f.4-bis. **INVARIANTE DE IDENTIDAD (`subop.id == efecto.replay_envelope.identidad`) — SF-1.**
>            `validar_U` **sólo comprueba** (§7.4 R1-05-159bis): para toda `Suboperacion`,
>            `subop_id == subop.efecto.replay_envelope.identidad`; y para toda `Operacion` dueña de un
>            efecto, `op_id == operacion.efecto.replay_envelope.identidad`. Un desajuste ⇒ **INVALID**
>            (fail-closed: es un binding roto, §7.2.3 R1-05-7ter). El **productor** lo garantiza
>            **antes** de publicar `U`; `validar_U` **nunca** lo repara.
>       f.5. **NO hay regla universal «toda suboperación es `EVENT_BACKED`»** (derogada, DV-4);
>            tampoco «toda `Operacion` porta prueba» (derogada, FD-2/DV-5).
>       f.6. **Efectos con `modo_replay == RESIDUO_NO_REPLAYABLE_R1_05_104` (R1-05-104):** son
>            **VÁLIDOS** (no `INVALID`) **si y sólo si** se cumplen **todas** sus condiciones
>            (§7.2.3 R1-05-149 fila `RESIDUO` + §15.3.1 R1-05-104): `clase == "APPEND_BACKED"`,
>            binding completo, y `evento_id == payload_destino == after_state_esperado == null`. Su caso
>            se resuelve por K5 §9.3 (aborto de unidad o `RECOVERY_REQUIRED`); **no** existe una tercera
>            salida «commit parcial» (§15.8 R1-05-161). Un efecto **no declarado** como residuo al que le
>            falta el sobre `REPLAYABLE` ⇒ **`INVALID`** (corrupción, fail-closed), **nunca** residuo.
>  f-bis. ORDINALES (§7.2.2 R1-05-13bis): operation_seq y subop_seq son enteros, únicos,
>     estrictamente crecientes, CONTIGUOS desde 0 y sin huecos; subop_id == f"{turno_tx_id}:{subop_seq}";
>     NO existe campo contador de ordinales persistido (el próximo libre se DERIVA de len(lista)).
>     Hueco/duplicado/mismatch => INVALID                                              # K1 §7.2.2
>  f-ter. RELACIÓN PADRE-HIJA (§7.3 R1-05-14ter): `op_padre` es **sólo** pertenencia y orden. El
>     padre **no** hereda ni valida la prueba, el sobre ni los bytes de sus hijas, y una hija **no**
>     copia el efecto del padre; el contenedor puro `efecto == null` **no** condiciona a sus hijas
>     (SD-2). Prueba/sobre duplicados entre padre e hijo para el mismo efecto => INVALID.
>  g. las tres claves commit_event*: TODAS ausentes => CLASE_A; TODAS presentes => CLASE_B
>     (y Evento.model_validate + sha256(TARGET recomputado) == commit_target_sha256);
>     cualquier otra combinación, o una presente con valor null => INVALID       # K1 §7.2.1, R1-05-74
>  h. SOBRE DE REPLAY POR EFECTO Y BINDING (K1 §7.2.3 R1-05-149/7bis-uno + K3 §15.1):
>     todo `EfectoPersistido` tiene EXACTAMENTE UN `replay_envelope` **dentro de sí** (§7.3.1) —
>     no cero, no dos, y no en un campo paralelo. `replay_envelope == null` => **INVALID siempre**
>     (no existe la inferencia «sin sobre ⇒ no replayable», SF-3). El sobre declara su
>     `modo_replay` y ata `campaña_id == U.campaña_id`, `turno_tx_id == U.turno_tx_id`, target lógico
>     y (si aplica) físico canónico RELATIVO —sin `..` ni ruta absoluta—, y el dueño/escritor esperado:
>       · `modo_replay == "REPLAYABLE"` => el sobre lleva los campos obligatorios **DE SU CLASE**; si
>         falta cualquiera => **INVALID** (corrupción, fail-closed);
>       · `modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"` => `clase == "APPEND_BACKED"` (otra clase
>         => INVALID), binding completo presente, y `evento_id == payload_destino ==
>         after_state_esperado == null`; cualquier campo de replay presente => INVALID (f.6);
>       · `modo_replay` ausente o fuera del enum => **INVALID** (fail-closed).
> ```
>
> **Precondición de PREPARE que `validar_U` NO decide (K5 §9.3, se declara aquí sólo como remisión).**
> Que todos los efectos requeridos estén `APPLIED` es una **regla de acción** (K5), no de forma: la
> verifica `RECUPERAR_UNIDAD`/`PREPARAR_COMMIT` (§13.1 paso 2, G-14).
>
> **Qué `validar_U` NO hace** (para no ser un séptimo protocolo): no decide el estado de recuperación
> (eso es K5 §9.3), no prepara ni despacha el commit (K2 §9.11 / §13), no define los tipos de sesión
> (K6 §9.12), no fabrica pruebas ni fronteras. Sólo **rechaza** payloads no conformes.

> **R1-05-94bis (validadores fail-closed: puertas de versión y registros por tipo — PB-11).**
> La validación no puede apoyarse en un parser genérico. Se exige:
> 1. **`Evento`**: hoy `version_schema` acepta **cualquier** `int` (`esquemas/evento.py:29-40`). La
>    admisión (y `validar_eventos_estricto`) **rechazan** un `version_schema` **no soportado**: sólo
>    `1` se acepta; otro valor ⇒ `VERSION_NO_SOPORTADA` ⇒ fail-closed. No basta «parsea».
> 2. **Registros de sesión por tipo**: `validar_sesion_estricto` (§14.3.2) valida la **forma por
>    tipo** (`user`/`assistant`/`tool_call`/`tool_result`/`sesion`) en vez de exigir sólo «un
>    `dict`»; un registro con el `tipo` correcto pero campos de otro tipo ⇒ `INVALIDO`.
> 3. **Firma con campaña esperada**: todo validador estricto recibe la **campaña esperada** como
>    parámetro (`validar_eventos_estricto(ruta, campaña_id)`, `validar_sesion_estricto(ruta, campaña_id, frontera)`,
>    `validar_narrativa_estricta(ruta, campaña_id, frontera)`) y rechaza entradas de otra campaña;
>    un validador sin la campaña es **incompleto**.
> 4. **Fixtures negativas**: cada detector de §14.3-§14.3.3 y cada cláusula de `validar_U` tiene su
>    fixture que **debe** fallar (C-40).


Y el commit usa la clasificación:

| clasificación | acción | prohibido |
|---|---|---|
| **PREDECESSOR** | **un** despacho de `turno.confirmar(target=TARGET, eventos=[commit_event])`; reclasificar tras él (debe dar `TARGET`; si no, `RECOVERY_REQUIRED`) | — |
| **TARGET** | **NO** se despacha: cero escritura de estado, cero re-evento, cero apéndice, **cero incremento de `turno`**; sólo verificación final + `unlink U` + `fsync(dir)`. Si el `unlink` ya estaba hecho ⇒ **CERRADO** (idempotente) | despachar, escribir, incrementar |
| **INVALID** | `RECOVERY_REQUIRED` con motivo accionable | cero despacho, cero escrituras |

El **defecto que esta máquina cierra**: sin ella, un reintento con `U + M == TARGET + E[commit_event]`
llegaría a una transición **viva** antes de comprobar nada, `_preparar` no vería divergencia (el `id`
está **idéntico**) y `_commit` **reescribiría `M`** y cerraría `P`, con el evento **no** apendado.
La clasificación previa hace que `TARGET` **no** se despache jamás.

### 13.3 Escena: última suboperación `APPLIED` por ordinal

> **R1-05-89 (regla exacta; `max()` sobre un conjunto vacío no existe).** Se define
> **`applied_scene_subops`** := las suboperaciones de escena
> (`nombre == "escena.transicionar"`) cuyo estado durable es **`APPLIED`**. Entonces:
>
> ```
> si applied_scene_subops ≠ ∅:
>     escena_target := escena_destino_normalizada de la subop APPLIED de MAYOR subop_seq
> si applied_scene_subops = ∅:
>     escena_target := escena_actual de PREDECESSOR   # el M del predecesor (§12.8)
> ```
>
> Reglas duras:
>
> 1. **Nunca** se usa `max(APPLIED)` sobre un conjunto **indefinido**: el conjunto vacío tiene una
>    rama **explícita** (preservar el predecesor), no un `max()` que reviente o devuelva un
>    centinela ambiguo.
> 2. Una subop `NOT_APPLIED` **trailing** (u otra no-`APPLIED`) **no** cambia la escena: sólo
>    cuentan las `APPLIED`.
> 3. **Una subop `UNDECIDABLE` relevante bloquea la preparación/el commit**: `RECOVERY_REQUIRED`,
>    cero escrituras (no se elige escena con evidencia incompleta).
> 4. **Debe funcionar con unidades sin ninguna suboperación** (`applied_scene_subops == ∅` por
>    construcción): `escena_target` = escena del **predecesor**. Es el caso del turno de solo
>    conversación y de `/tool` no mutante.
> 5. El orden es **`subop_seq`** (contiguo, §7.2.2 R1-05-13bis), nunca `timestamp` ni posición.
>
> El `TARGET.escena_actual` es ese `escena_target`. **No** la primera, **no** la de `M` vivo, **no**
> la de `timestamp`.

| caso | `U` | `TARGET.escena_actual` |
|---|---|---|
| A→B APPLIED, B→C APPLIED | dos subops APPLIED, `seq(B→C) > seq(A→B)` | **C** |
| A→B APPLIED, B→C NOT_APPLIED | una APPLIED, una NOT_APPLIED | **B** |
| A→B APPLIED, B→C no registrada | una APPLIED | **B** |
| A→B UNDECIDABLE | ninguna APPLIED concluyente | **no hay COMMIT**: `RECOVERY_REQUIRED` |
| ninguna suboperación de escena (incl. unidad **sin** subops) | `applied_scene_subops == ∅` | **preservar** `M.escena_actual` del predecesor |

> **R1-05-146.** `escena.transicionar` **no** escribe `M`. Inscribe una **suboperación
> `APPEND_BACKED`** de escena (§7.4 R1-05-153) con su `PruebaAppend` y su destino estructurado,
> **antes** del efecto, y luego apenda `N`. `escena_actual` se materializa en el **COMMIT** y sólo
> ahí. `M` se escribe en **un solo** sitio del protocolo.
>
> **R1-05-146bis (el tipo `transicion_escena` tiene **UN** productor — ST-9/PB-12).** La tool
> pública `narrativa.registrar` (`herramientas/narrativa.py:21-81`) acepta `tipo` libre
> ("escena|decision|pista|…") y **podría** apendar una entrada `transicion_escena` **sin** la
> suboperación de escena que §13.3 exige; eso dejaría un `N` cuya última entrada `transicion_escena`
> no tiene destino estructurado probado, y la admisión siguiente devolvería `RECOVERY_REQUIRED`
> (falso positivo). Se fija **una sola** semántica, y **no** hay una segunda opción que el PLAN pueda
> elegir:
>
> > **`transicion_escena` está RESERVADO al camino de transición de escena.**
> > `narrativa.registrar` **RECHAZA** el tipo `transicion_escena`: no está en el `enum` de su schema
> > y su `ejecutar` lo rechaza explícitamente (con mensaje accionable). El **único** productor es
> > `escena.transicionar`, que inscribe la suboperación `APPEND_BACKED` de escena con su prueba y su
> > `escena_destino_normalizada` (§7.4 R1-05-153) **antes** del efecto.
>
> **Efecto observable:** ningún camino puede escribir una entrada `transicion_escena` sin
> suboperación de escena sellada; el destino de `N` (`tags[1]`) y el destino de `U`
> (`escena_destino_normalizada`) son **el mismo** valor, con **un** dueño por escrito. G-23 lo
> verifica por AST (ver §19) y C-56 lo testea.
>
> `escena_destino_normalizada` no es circular (la produce la tool, `escena.py:453,517`, y se persiste
> antes de cualquier ambigüedad) ni heurística (es el valor que la tool normalizó con
> `normalizar_destino`, `escena.py:263-273`). `escena_origen` se registra **para validación** de la
> cadena A→B→C, **no** para elegir el destino: si no coincide con la escena vigente en ese punto del
> ordinal, es divergencia declarada (`RECOVERY_REQUIRED`), no un desempate.
>
> **Los cinco tests existentes se conservan sin cambio** (trazado): `tests/test_escena_transicionar_f5101.py:361-407`
> (`TestNoModificaEstado`, cinco tests, `:374-407`) asertan sobre `r.datos` — `r.ok is True`, ausencia de
> `hp`/`inventario`/`combate`, texto sin «daño» —, **no** sobre disco ni sobre `M`. R1-05 **no**
> cambia `r.datos` ni el comportamiento de la tool: sólo cambia **quién** materializa `escena_actual`
> (el COMMIT) y **cuál** destino se materializa cuando hay varios.

### 13.4 Autoridad de los ejes vivos

> **R1-05-142.** `fase_actual` es el estado para el **siguiente** input, no un historial de acciones.
> R1-05 materializa **sólo** `{combate, exploracion}`: `COMBATE` si existe combate activo
> (`cargar_activo`, `combate.py:143-153`), `EXPLORACION` en otro caso. `SOCIAL`, `VIAJE`, `GESTION` y
> `DESCANSO` **se declaran no materializables** en R1-05 por falta de señal real en el árbol: no hay
> campo, tool ni estado del que derivarlos. **Prohibido** usar `DESCANSO` como «la última acción fue
> descansar» — el enum existe (`estado.py:22`) pero **no** es un historial.
>
> **R1-05-140 (`personaje_activo_id`: precedencia determinista y **preservación** del eje válido).**
> `personaje_activo_id` es un **sink**: se **deriva** en el COMMIT, no se hereda a ciegas. Pero la
> redacción anterior («la misma inferencia … y **nunca** se lee de `M` viejo») se contradecía a sí
> misma: la inferencia que dice reutilizar tiene precisamente `M.personaje_activo_id` como
> **prioridad 2** (`_inferir_personaje_id`, `bucle.py:700-741`). Quitarla sin sustituirla haría que
> un **commit administrativo** (`/tool`, `/nueva`, `/cerrar`) pudiera **borrar** o **cambiar** el
> personaje activo cuando la única ficha aún no existe/ no hay combate: un efecto colateral que nadie
> pidió. La precedencia queda así, y es **determinista**:
>
> | # | fuente | cuándo manda | lectura permitida |
> |---|---|---|---|
> | 1 | **combate activo** (`cargar_activo`, `combate.py:143-153`) | siempre que exista y tenga `personaje_id` | sí: es el estado operativo vigente, **no** un checkpoint |
> | 2 | **`M.personaje_activo_id` del PREDECESOR** (`U.prueba_manifest.representacion`) | cuando (1) no aplica **y** el valor del predecesor es **válido** (ficha existente en `fichas/`, `gestor.py:651-655`) | **sí, y es obligatorio**: es «preservar el eje válido». Se lee la **copia probada** del BEGIN, no el `M` vivo (que puede haber divergido) |
> | 3 | **último combate** de la campaña (`combate.listar`) | cuando (1) y (2) no aplican | sí |
> | 4 | **única ficha** de la campaña | cuando (1)-(3) no aplican | sí |
> | 5 | ninguna ⇒ `None` | cuando hay varias fichas sin señal | — |
>
> **Cambio explícito frente a la redacción anterior:** la fuente 2 **deja de ser «prohibida»** y pasa
> a ser **prioridad explícita**, tomada de `U.prueba_manifest`. Se sigue prohibiendo lo que siempre
> se prohibió: **derivar del `M` vivo** durante la unidad (el `M` no se toca hasta el COMMIT) y
> **usar fuentes no enumeradas** (heurísticas, `mtime`, «el más reciente»). El efecto observable que
> la corrección garantiza: **un commit administrativo nunca vacía ni cambia el personaje activo si
> ya había uno válido** (test C-31).
>
> En el bootstrap se calcula **sin** `M` (no existe): las fuentes 1, 3 y 4, y la 2 aporta `None` por
> construcción (`prueba_manifest.existia == false`). La función es la **misma**, con una fuente menos.

### 13.5 R0-03 primero, siempre

> **R1-05-90.** `reparar_transiciones(c)` es el **paso 1** del COMMIT y de la admisión y **nunca** se
> reordena. Si un `P` de commit murió entre la escritura de estado y el append, `reparar` lo cierra
> por la **huella** (`transicion.py:975-996`) y **apenda** el evento desde el pendiente; la
> clasificación se hace **después** de la reparación, desde cero. Jamás se evalúa `TARGET` antes de
> reparar.

### 13.6 Idempotencia del COMMIT

- **`turno`:** el valor destino es **función** de `(U.turno_base, U.tipo_unidad)`; no de un contador
  leído tras el crash. Repetir el COMMIT N veces produce el mismo `TARGET`.
- **`commit_event_id`:** función determinista de `(c, U.turno_tx_id)`. Segunda ejecución ⇒ mismo `id`
  ⇒ `afirmar_evento` no escribe (`eventos.py:121-129`).
- **operaciones `APPLIED`:** su clasificación es estable; no se re-despachan (§15.4).
- **`unlink`:** `missing_ok=True` (`transicion.py:1415`). Idempotente.

Estados totales del COMMIT, sin ramas implícitas:

| estado observado | veredicto | acción |
|---|---|---|
| `commit_event.id ∈ E` y `U` ausente | unidad cerrada | nada |
| `commit_event.id ∈ E` y `U` presente con `M == TARGET` | **COMMIT hecho, cierre incompleto** | verificar → `unlink U` → `fsync dir` |
| `commit_event.id ∉ E` y `U` presente con `M` predecesor | **COMMIT no hecho** | reintentar el COMMIT completo con el **mismo** evento |
| `commit_event.id ∉ E` y `U` ausente | **inconsistente** | `RECOVERY_REQUIRED` (fail-stop con rutas) |
| `commit_event.id ∈ E` pero `M` no es ni predecesor ni `TARGET` | integridad | `RECOVERY_REQUIRED` |

---

## 14. Admisión

### 14.1 Por qué no es «¿existe `U`?»

El predicado de admisión **no** es `not U.existe()`. Eso era el diseño anterior y dejaba dos
agujeros: **`M` obsoleto** con `U` ausente (append fuera de unidad) y **`M` migrado de v1** con
fronteras inventadas. La integridad **no** se infiere de la ausencia del coordinador: se **mide**.

### 14.2 Predicado exacto

```
admitir_unidad(campaña_id) -> ADMITIDO | RECOVERY_REQUIRED(motivo) | BOOTSTRAP_REQUERIDO | DELEGADO_R1_06

 1. reparar_transiciones(c)                       # SIEMPRE primero
      TransicionPendienteNoResolvible -> RECOVERY_REQUIRED(ruta de P)
 2. validar U (validar_U, §13.2.1):
      ilegible / formato desconocido / version_schema != 2 -> RECOVERY_REQUIRED
      INVALID (incluye commit_event:null o bloque de preparación incompleto) -> RECOVERY_REQUIRED
      CLASE_A (tres claves commit_event* AUSENTES) -> RECUPERAR_UNIDAD (§9.11):
            · reconciliar operaciones, preparar el commit y, si procede, CERRAR la unidad
            · NUNCA se delega a §13.2 (que exige CLASE-B)     # SF-7
            · CONTROL_BOOTSTRAP -> §12.7
      CLASE_B (tres claves PRESENTES y coherentes) -> RECUPERAR_UNIDAD (§9.11):
            · la unidad entró en preparación: preflight (§13.2) y COMMIT/cierre
      en TODOS los casos de U presente: RECOVERY_REQUIRED si la recuperación no concluye
                                                                (unidad abierta, I-3)
      ausente                                              -> seguir
 3. cargar M:
      ausente             -> clasificar_storage(c) (§12.4)
                               clase A (storage) -> BOOTSTRAP_REQUERIDO   # I-13: NO "ADMITIDO_LEGACY"
                               clase B (storage) -> DELEGADO_R1_06        # §12.4 R1-05-59
      ErrorEstadoInvalido -> RECOVERY_REQUIRED        # "no lo entiendo" ≠ "no hay frontera"
      version_schema == 1 -> RECOVERY_REQUIRED        # v1 ⇒ migración + reconciliación (§16)
      version_schema != 2 -> RECOVERY_REQUIRED        # cinturón: el gate de esquema ya lo rechaza
      v2 válido           -> seguir
 4. validar E ESTRICTAMENTE a EOF (§14.3):
      línea inválida / cola truncada / bytes extra / id duplicado /
      divergente / commit id ausente / version_schema NO SOPORTADA -> RECOVERY_REQUIRED
 5. tail_físico(E) == M.evento_confirmado_id          -> si no, RECOVERY_REQUIRED
 6. sesión exacta (validador ESTRICTO, §14.3.2):
      M.sesion_id es None -> RECOVERY_REQUIRED          # §12.11 R1-05-84: sin productor en el COMMIT
      resolver la ruta de M.sesion_id; ausente -> RECOVERY_REQUIRED
      campaña_de_apertura() (sesion.py:325-343) == M.campaña_id -> si no, RECOVERY_REQUIRED
      M.sesion_bytes_confirmados no es None (None => RECOVERY_REQUIRED) Y
      validar_sesion_estricto(S, S_campaña=M.campaña_id, frontera=M.sesion_bytes_confirmados) OK
                                                        -> si no, RECOVERY_REQUIRED
 7. narrativa exacta (validador ESTRICTO, §14.3.3):
      M.narrativa_bytes_confirmados no es None (None => RECOVERY_REQUIRED) Y
      validar_narrativa_estricta(N, N_campaña=M.campaña_id, frontera=M.narrativa_bytes_confirmados) OK
                                                        -> si no, RECOVERY_REQUIRED
      y `M.escena_actual` coherencia (§14.3.4):
        M.escena_actual == "" ∨ == escena_destino del tags[1] de la ÚLTIMA entrada
        `transicion_escena` con offset < narrativa_bytes_confirmados (§7.4 R1-05-18)
                                                        -> si no, RECOVERY_REQUIRED
 8. identidades:
      M.campaña_id == campaña resuelta
      M.sesion_id != None
      M.evento_confirmado_id ∈ E (consecuencia de 5; se asevera)
      no existe transicion_pendiente.json
      M.version_schema == 2
 9. ADMITIDO -> NORMAL / TOOL / CONTROL_* permitidos
```

**Cualquier tail extra ⇒ `RECOVERY_REQUIRED`.** Los pasos 4-7 convierten la admisión en un **chequeo
de integridad**, no en una inferencia. `U` sigue siendo el **coordinador** («¿hay una unidad
abierta?») y la validación de tails es la **integridad**: son ortogonales y se necesitan.

> **R1-05-91.** Todo fallo que no sea «todo cuadra» produce `RECOVERY_REQUIRED` con motivo
> accionable y **cero** escrituras, **cero** llamadas al modelo y **cero** apéndices de `S`. **No
> existe** la rama «no entiendo ⇒ sigo» (doctrina `gestor.py:66-78`, `sesion.py:274-330`).

> **R1-05-92 (con `U` presente NO se rechaza en seco: se RECUPERA).** Toda `U` que deserialice
> (`CLASE_A` o `CLASE_B`) se entrega a `RECUPERAR_UNIDAD` (§9.11) — **no** a un rechazo inmediato —
> porque recuperar una unidad abierta **es** R1-05 (§9.11 R1-05-38). `RECOVERY_REQUIRED` se devuelve
> **sólo** cuando la recuperación **no puede concluir** (operación `UNDECIDABLE`, `U` `INVALID`,
> `INVALID_BOOTSTRAP`). Si concluye, la unidad se cierra y el arranque sigue con el paso 3; el
> resultado observable para el operador es «la unidad pendiente se cerró», no un fallo.

> **R1-05-94 («frontera válida» es un predicado, no una redacción).** Los pasos 6 y 7 ya no dicen
> «Y frontera válida» entre paréntesis: delegan en **tres** validadores estrictos nombrados
> (`validar_sesion_estricto`, `validar_narrativa_estricta`, `validar_eventos_estricto`), cada uno con
> su tabla de detectores (§14.3-§14.3.3). Una «frontera válida» de la que no se puede decir **qué**
> la invalida es exactamente el tipo de criterio que un revisor no puede auditar.

### 14.3 Lector estricto vs. tolerante

`_lineas_crudas` (`eventos.py:71-93`) **omite** toda línea que no parsea (`:88`) y las líneas vacías
(`:84-85`); `contiene_id` (`:62`) y `buscar_por_id` (`:95`) heredan la tolerancia, y la docstring lo
declara («la tolerancia es solo de lectura», `:74-78`). Consecuencias medidas para la admisión: una
**última línea mal formada** es invisible y la comprobación de tail **pasa con bytes extra**; un
**duplicado** físico del commit deja el id del tail sin cambiar ⇒ pasa.

> **R1-05-95.** La admisión **no** puede usar `_lineas_crudas` ni ningún lector tolerante. Usa un
> primitivo **estricto**, y **cada** validador estricto declara **su rama de ausencia** (K4 §7.2.4
> R1-05-151): **no** se generaliza «ausente = vacío».

```
validar_eventos_estricto(ruta_eventos: Path, *, E_campaña: str) -> ResultadoValidacionE
validar_narrativa_estricta(ruta: Path, *, N_campaña: str, frontera: int) -> ResultadoValidacionN
validar_sesion_estricto(ruta: Path, *, S_campaña: str, frontera: int) -> ResultadoValidacionS
```

> **Rama de ausencia (única por stream, ST-6):**
>
> | stream | fichero ausente |
> |---|---|
> | `E` | ⇒ `VACIO` (stream vacío **legal**; equivale a frontera `0`). **No** se hace `stat` a ciegas ni se crea el fichero. |
> | `N` | ⇒ `VACIO` (stream vacío **legal**; equivale a frontera `0`). **No** se hace `stat` a ciegas ni se crea el fichero. |
> | `S` | ⇒ **fail-closed** (`AUSENTE`): la sesión autoritativa o existe con cabecera, o no se puede declarar. **Nunca** se interpreta como stream vacío. |
>
> Con esto el algoritmo (§13.1 paso 4), las matrices (§18) y los criterios (§24) usan **la misma**
> fila: `longitud_fisica` (§12.11 R1-05-82bis) devuelve `0` para `E`/`N` ausentes y **error** para
> `S` ausente, y los validadores estrictos respetan esa misma tabla.

| # | condición detectada | veredicto |
|---|---|---|
| 1 | línea no vacía que **no** parsea como `Evento` | `INVALIDO` (nº de línea) |
| 1-bis | `version_schema` del `Evento` **no soportado** (hoy sólo `1`; el esquema acepta cualquier `int`, `evento.py:29-40`) | `VERSION_NO_SOPORTADA` |
| 2 | última línea **sin** `\n` terminal (truncada) | `TRUNCADO` |
| 3 | bytes tras el último evento confirmado (longitud física ≠ suma de las longitudes de las `n` líneas parseadas) | `BYTES_EXTRA` con offset |
| 4 | `id` **duplicado** en el fichero | `DUPLICADO` (ids) |
| 5 | mismo `id` con payload distinto | `DIVERGENTE` |
| 6 | `commit_event.id` esperado **ausente** | `ESPERADO_AUSENTE` |

#### 14.3.2 Validador estricto de sesión — `validar_sesion_estricto` (nuevo)

Hoy la admisión de sesión exige **sólo** que el fichero parse línea a línea para construir el
historial: `historial()` (`sesion.py:388-403`) hace `json.loads(linea)` y asume que cada registro es
un `dict` (`registros.append(...)`), y `campaña_de_apertura` valida **sólo la primera línea**
(`sesion.py:305-343`). Nada comprueba la forma de las líneas 2..n ni la identidad de campaña de toda
la sesión. Un registro que sea `[1,2]` o `"texto"` rompería a los consumidores que hacen
`registro["content"]`.

```
validar_sesion_estricto(ruta: Path, *, S_campaña: str, frontera: int) -> ResultadoValidacionS
 1. bytes := read_bytes(ruta)                       # el fichero ENTERO, no un lector tolerante
 2. len(bytes) == frontera                          # la frontera confirmada es EXACTA
      · len(bytes) <  frontera -> TRUNCADO
      · len(bytes) >  frontera -> BYTES_EXTRA(offset=frontera)
 3. bytes[:frontera] decodifica UTF-8 estricto      # -> NO_UTF8 (offset)
 4. frontera == 0  ∨  bytes[frontera-1:frontera] == b"\n"    -> si no, TRUNCADO_SIN_NL
 5. descomponer en líneas físicas por b"\n" (ninguna vacía: una línea vacía => LINEA_VACIA)
 6. cada línea parsea a un OBJETO JSON (`dict`)     # -> NO_OBJETO(nº de línea)
      · y `tipo` es una cadena no vacía             # -> REGISTRO_SIN_TIPO(nº de línea)
      · y `tipo` ∈ {sesion, user, assistant, tool_call, tool_result}   # -> TIPO_DESCONOCIDO
      · y la FORMA POR TIPO casa (§14.3.2-bis)      # -> FORMA_REGISTRO(tipo, nº de línea)
      · y si `tipo == "sesion"`, `campaña_id` == S_campaña -> SESION_AJENA
      · y si `tipo` lleva `campaña_id`, == S_campaña -> SESION_AJENA
 7. `timestamp` presente y cadena si el registro lo declara (no se compara, no se ordena §7.6)
 8. un solo registro de apertura (`tipo=="sesion"`), y **sólo** en la primera línea
                                                    # -> APERTURA_DUPLICADA / APERTURA_NO_PRIMERA
```

**§14.3.2-bis (forma por tipo — PB-11).** No basta que cada línea sea un `dict` genérico: los
consumidores asumen campos concretos (`registro["content"]`, `nombre_api`, `ok`, `resultado`). El
validador exige la **forma discriminada por `tipo`**:

| `tipo` | campos exigidos (presentes y del tipo indicado) |
|---|---|
| `sesion` | `campaña_id: str` (no vacío); `timestamp: str` |
| `user`, `assistant` | `content: str` |
| `tool_call` | `nombre_api: str` no vacío; `argumentos: object` |
| `tool_result` | `nombre_api: str` no vacío; `ok: bool`; `resultado: object` |

Un registro con un `tipo` conocido pero campos ausentes o de otro tipo ⇒ `FORMA_REGISTRO` ⇒ fail-closed
(equivalente a `TRUNCADO`), **nunca** «lo intento leer igual».

> **R1-05-96.** `frontera` **no** es opcional: la admisión **siempre** compara contra
> `M.sesion_bytes_confirmados` (§14.2 paso 6). El validador **no** sustituye a `historial()` (que
> sigue siendo el lector de contenido del turno), pero **sí** es el único que decide admisibilidad.

#### 14.3.3 Validador estricto de narrativa — `validar_narrativa_estricta` (nuevo)

`GestorMemoriaNarrativa.listar_entradas` (`narrativa.py:75-86`) usa `EntradaNarrativa.model_validate`
por línea, es decir **es** estricto por línea, pero no comprueba frontera, ni UTF-8, ni la
pertenencia a la campaña, ni la forma estructurada de §7.4.

```
validar_narrativa_estricta(ruta: Path, *, N_campaña: str, frontera: int) -> ResultadoValidacionN
 1. len(bytes) == frontera (TRUNCADO / BYTES_EXTRA como en §14.3.2)
 2. UTF-8 estricto y último byte b"\n" (si frontera > 0)
 3. cada línea parsea como `EntradaNarrativa` (extra="forbid", narrativa.py:29-42)
      -> NO_ENTRADA(nº de línea)
 4. `entrada.campaña_id` == campaña resuelta      -> ENTRADA_AJENA
 5. `version_schema == 1` (extra="forbid" ya lo compara como campo; un valor distinto se declara
    explícitamente no soportado -> VERSION_NO_SOPORTADA)
 6. si `tipo == "transicion_escena"`: `tags[0] == "transicion"` y `tags[1]` no vacío y normalizado
      por `normalizar_destino` (escena.py:263-273)  -> DESTINO_NO_ESTRUCTURADO   # §7.4 R1-05-18
```

#### 14.3.4 La frontera de escena de la admisión (lo que hacía ilegible el paso 8)

> **R1-05-97.** El paso 8 antiguo exigía `M.escena_actual == destino de la ÚLTIMA entrada
> transicion_escena confirmada de N` **sin** decir qué es «destino» ni cómo se lee. Se fija:
> «destino» es **`tags[1]`** de §7.4 R1-05-18 (posición fija, validada); «última» es la **última
> entrada física** de `N` con `tipo == "transicion_escena"` cuyo offset de inicio sea
> `< M.narrativa_bytes_confirmados`; y **no** se parsea prosa ni `titulo`. Si la última entrada
> `transicion_escena` confirmada **no** tiene `tags[1]` válido ⇒ `RECOVERY_REQUIRED` (nunca
> «no encontré destino ⇒ sigo»). `M.escena_actual == ""` es válido **sólo** si no hay ninguna
> entrada `transicion_escena` confirmada.

> **R1-05-98.** **No** se añade `eventos_bytes_confirmados` a `EstadoPartida`. La frontera de `E`
> sigue siendo `evento_confirmado_id` **más** el predicado estricto (1)-(6): `tail id` determina la
> posición, y la unicidad de (4) y la presencia de (6) cierran el resto. Añadir un campo sería
> duplicar la frontera.
>
> **`_lineas_crudas` NO se cambia.** Sus consumidores legítimos —la reparación— necesitan tolerancia:
> `transicion.py` debe poder leer un log con una línea a medias para sanearlo. `sanear_cola`
> (`eventos.py:152-190`) **puede** añadir un `\n` o retirar un fragmento: es un cambio de longitud
> legítimo, ya contemplado porque `reparar` corre **antes**; la validación estricta corre **sobre el
> fichero ya saneado**, así que (2) y (3) no dan falsos positivos.

**Coste declarado:** un recorrido lineal de `E` con `json.loads` por línea, **una vez por admisión**,
sobre el fichero completo (no sólo la cola). Cacheable por `(ruta, mtime_ns, tamaño)` **sólo como
clave de caché**, jamás como autoridad. Campañas reales: miles de líneas.

### 14.4 Autoridad de sesión

| situación | autoridad | `Sesion.ultima` (`sesion.py:349-358`, por `mtime`) |
|---|---|---|
| `M` v2 existe y valida | **`M.sesion_id`** | **no se consulta** |
| `U` existe | **`U`** (`sesion_predecesora_id` / `sesion_objetivo_id`) | **no se consulta** |
| `M` ausente (legado) | fallback histórico declarado, **sin autoridad de protocolo** | se consulta, declarado |

> **R1-05-99.** `continuar_ultima` (`bucle.py:445-494`) cambia en su primera línea de decisión: si
> `U` existe ⇒ `RECUPERAR_UNIDAD` (§9.11) y, si no concluye, `RECOVERY_REQUIRED` (**cero** asignación
> de `self.sesion`); si `M` valida ⇒ se abre `M.sesion_id`; **sólo** si `M` está ausente se conserva
> el camino `Sesion.ultima`. La retirada completa del fallback es **R1-06**.

### 14.5 Arranque — algoritmo consolidado

```
arranque(campaña_id):
 1. reparar_transiciones(c)                      # R0-03 primero
 2. inspeccionar/validar U                       # ilegible -> RECOVERY_REQUIRED
 3. si U existe:  RECUPERAR_UNIDAD(c, U)        # §9.11: toda clase; bootstrap añade §12.7
 4. si U ausente:
      M ausente  -> clasificar_storage(c) (§12.4): clase A (storage) -> SÓLO CONTROL_BOOTSTRAP
                    bajo el predicado de §12.3 ; clase B (storage) -> DELEGADO_R1_06   # I-13
                    (nunca NORMAL/TOOL)
      M v2 válido -> continuar
      M v1        -> RECOVERY_REQUIRED (migración + reconciliación, §16)
 5. validar E estricto a EOF                     # §14.3
 6. comprobar frontera de sesión                 # §14.2 paso 6, §14.3.2
 7. comprobar frontera de narrativa + escena     # §14.2 paso 7, §14.3.3/§14.3.4
 8. comprobar identidades/campaña                # §14.2 paso 8
 9. SÓLO entonces admitir una unidad externa      # §14.2 paso 9
```

> **R1-05-2.** **Nunca** se admite `NORMAL` o `TOOL` con `M` ausente. La admisión con `M` ausente
> distingue las **dos** clases de §12.4: `BOOTSTRAP_REQUERIDO` (sólo `CONTROL_BOOTSTRAP`) para la
> clase A **(storage)** y `DELEGADO_R1_06` para la clase B **(storage)**. **No** existe la rama
> «`M` ausente ⇒ seguir».

---

## 15. Evidencia de recuperación

### 15.1 K3 — matriz ÚNICA de efecto / prueba / replay (autoridad única)

> **R1-05-156 (K3: una sola matriz; cada efecto tiene **exactamente un** dueño de prueba).** Esta
> tabla es la **única** autoridad sobre «quién posee qué efecto» y sobre cómo se clasifica y se
> re-ejecuta. `Operacion`/`Suboperacion` (§7.3/§7.4) fijan la **forma** del campo; aquí se fija la
> **semántica**. Ninguna otra sección repite ni redefine estas filas.
>
> **Alcance exacto (DV-8):**
>
> - **(A) EFECTOS DE OPERACIÓN** — todo efecto durable que pertenece a una operación tiene
>   **exactamente un** dueño: una `Operacion` o una `Suboperacion` (la fila correspondiente de la
>   matriz).
> - **(B) EFECTO DE COMMIT FINAL** — el commit final **no es un efecto de operación**: es un efecto
>   de **nivel de UNIDAD**, cuyo dueño es la propia `U`, representado por el `TARGET` + el
>   `commit_event` canónico, ejecutado por `turno.confirmar`/R0-03 y adjudicado por
>   `PREDECESSOR`/`TARGET` (§13.2, §13.1.1). **No** se le crea una `Suboperacion` artificial y **no**
>   se duplica `commit_event` en la prueba de una operación normal.
>
> Es decir: **todo efecto durable perteneciente a una operación tiene un único dueño
> `Operacion`/`Suboperacion`; el commit final es el único efecto de nivel de coordinador y su dueño
> es `U`.**
>
> | clase | **dueño de la prueba** | **dato pre-efecto persistido** | `APPLIED` | `NOT_APPLIED` | `UNDECIDABLE` | **payload de replay** | **binding** | **acción de retry** |
> |---|---|---|---|---|---|---|---|---|
> | **`EVENT_BACKED`** | la **`Suboperacion`** que representa la transición (`prueba.eventos`) — **un** dueño. Si el efecto es directamente de nivel de operación (un evento suelto declarado como operación), es la `Operacion` | el sobre (`replay_envelope`, §7.2.3) + la envolvente **completa** de los `Evento` esperados | `buscar_por_id` encuentra el `id` **y** la igualdad semántica casa (§15.2) | el `id` **no** está en `E` y ninguna prueba lo reclama | la prueba existe pero es incoherente (payload distinto, cola parcial) | **re-despachar el sobre** con el **mismo** `event_id` (nunca reconstruir el evento) | campaña + unidad + `op_id`/`subop_id` + target lógico/físico + `dueño_escritor` | ejecuta el sobre **una vez**; `APPLIED` ⇒ sin replay |
> | **`APPEND_BACKED`** | el `EfectoPersistido` de la **`Operacion`** (`Operacion.efecto`, append de `S`/`N`) **o** el de la **`Suboperacion`** (`Suboperacion.efecto`, escena, §7.4 R1-05-153) — **un** dueño por efecto, con `prueba = PruebaAppend` | `PruebaAppend` con los **bytes canónicos** del renderer del dueño real (§15.3.1) | `sha256(bytes[o_i:o_f]) == payload_sha256` | `longitud_fisica(artefacto) == offset_inicial` | `offset_inicial < size < offset_final_esperado`, o `sha256` distinto en la ventana | **escribir los bytes** persistidos (`bytes_canonicos_hex`), **no** re-serializar | campaña + ruta canónica relativa + `op_id`/`subop_id` + renderer | **no** re-serializa; reclasifica antes de escribir (§15.3) |
> | **`CREATE_BACKED`** | el `EfectoPersistido` del nivel que representa el efecto (`Operacion.efecto` para `Sesion.crear`; `Suboperacion.efecto` si aplica) — **un** dueño, `prueba = PruebaCreate` | `{ruta, id_esperado, contenido_sha256, cabecera_bytes_hex}` | `sha256(contenido) == contenido_sha256` ∧ bytes == `cabecera_bytes_hex` | la ruta **no** existe | ruta existe **parcial/truncada**; o divergente (`INTEGRITY_ERROR`) | **recrear** con el `id`/ruta/**bytes** persistidos (`O_EXCL`, sin reapertura) | campaña + ruta canónica relativa + `op_id` + id planificado | idempotente: si ya está `APPLIED`, no recrea |
>
> **Reglas duras de K3:**
>
> 1. **Un solo dueño por efecto.** La prueba **nunca** se duplica entre `Operacion` y `Suboperacion`:
>    el nivel que representa el efecto es el que la porta (§7.3 R1-05-14ter, §7.4 R1-05-14bis). El
>    contenedor **agrupa**; no hay herencia de prueba. El commit final (efecto B) vive en `U`.
> 2. **La clasificación es un predicado total** (siempre devuelve una de las tres, sin «no sé»):
>    la acción que sigue a cada una vive en **K5 (§9.3 R1-05-154)**, no aquí.
> 3. **El binding se valida completo antes de escribir** (§7.2.3 R1-05-7ter): campaña, unidad,
>    target lógico/físico canónico, dueño/escritor e identidad. Si no casa ⇒ `INVALID`.
> 4. **Nada se reconstruye desde el `Evento` observado ni desde RAM**: todo sale del registro durable.
> 5. **Toda suboperación que porta un efecto porta su propia prueba de SU clase** (§7.4/§7.3.1): una
>    subop `APPEND_BACKED` (escena) lleva `efecto.prueba = PruebaAppend`; **no** se le exige
>    `PruebaEvento` (regla universal derogada, DV-4).

| clase | cuándo | prueba persistida **antes** del efecto |
|---|---|---|
| **`EVENT_BACKED`** | el efecto se materializa a través del conmutador, que apenda ≥1 evento | `efecto.prueba = PruebaEvento` → `{eventos: [envolvente completa]}` (§15.2) |
| **`APPEND_BACKED`** | el efecto es un apéndice a un `.jsonl` fuera del conmutador (`S`, `N`, y la entrada de escena). **Dueño:** `Operacion.efecto` si es efecto de operación; `Suboperacion.efecto` si es escena | `efecto.prueba = PruebaAppend` = `{artefacto, offset_inicial, bytes_len, payload_sha256, offset_final_esperado, bytes_canonicos_hex}` (§15.3.1): identidad **y** bytes |
| **`CREATE_BACKED`** | el efecto crea un artefacto nuevo (`Sesion.crear`). **Dueño:** `Operacion.efecto` (o `Suboperacion.efecto`, §7.4 R1-05-159) | `efecto.prueba = PruebaCreate` = `{ruta, id_esperado, contenido_sha256, cabecera_bytes_hex}` (§15.4) |

> **R1-05-100.** Las tres clases son **totalmente cubridoras** sobre el árbol medido (§15.5). **No**
> existe hoy una cuarta clase:
>
> - lo que no es append ni crear ni evento es **reescritura atómica** (`io.py:10-22`), y en el
>   protocolo **sólo `M` y `U`** se reescriben, por el propio protocolo, no por operaciones de unidad;
> - `combates/activo.json` es una referencia **replayable** por `reparar` (`transicion.py:1076-1105`),
>   así que su efecto va **dentro** de una suboperación `EVENT_BACKED` por la `referencia` del
>   pendiente y no necesita prueba propia.
>
> Si en R1-06 aparece un artefacto reescrito por una operación de unidad, se añade **entonces**
> `REWRITE_BACKED` (`{artefacto, sha256_antes, sha256_despues}`) y se justifica con su caso. Hoy
> sería scaffolding especulativo.

### 15.2 Clasificador `EVENT_BACKED`

```
para cada ev_esperado en prueba.eventos:
    observado := buscar_por_id(c, ev_esperado.id)       # eventos.py:95
    ausente                             -> NOT_APPLIED (para ese evento)
    presente y semánticamente igual     -> APPLIED     (para ese evento)
    presente y semánticamente distinto  -> INTEGRITY_ERROR (fail-stop)
```

**Igualdad semántica** (no basta la membresía: `contiene_id` sólo comprueba «está», `eventos.py:62`):

| campo | ¿se compara? | por qué |
|---|---|---|
| `tipo` | **sí** | un `id` con otro `tipo` no es el mismo hecho |
| `actor`, `objetivo`, `tool`, `datos`, `motivo` | **sí** | son el contenido del hecho |
| `version_schema` | **sí** | un bump de esquema con el mismo `id` es divergencia |
| `id` | **sí** (es la clave) | — |
| `timestamp` | **sí**, contra la **representación persistida** en `U` | es información, no identidad; se compara porque `afirmar_evento` compara el JSON completo (`eventos.py:121-129`) y tener dos definiciones de igualdad sería dos verdades |

> **R1-05-141.** **Prohibido** usar `timestamp` para decidir si una operación se aplicó, para ordenar
> eventos o para desempatar. El orden de `E` **es** su orden físico (`eventos.py:52-59`). La
> comparación de `timestamp` ocurre **sólo** después de que el `id` haya coincidido, y contra el
> valor **persistido** en `U` — nunca contra una reconstrucción nueva (§13.1.1).

### 15.3 Clasificador `APPEND_BACKED`

La escritura normativa tiene **dos** partes, y las dos se sellan **antes** del efecto:

**(1) Serialización canónica — K1 §7.3 R1-05-15.a es la autoridad.** La receta de bytes, la tabla
`S`→renderer de sesión (espaciado) / `N`→renderer de entrada narrativa (compacto), la fijación de
los datos no deterministas (`timestamp`, `id`) y las igualdades
`payload_sha256 := sha256(bytes_canonicos)`, `bytes_len := len(...)`,
`offset_final_esperado := offset_inicial + bytes_len` **viven una sola vez** en §7.3 R1-05-15.a.
Aquí **sólo** se consume: **no** se repite la tabla.

**(2) `PruebaAppend` (§15.3.1) y el clasificador.**

```
size := longitud_fisica(artefacto)   # primitiva ÚNICA (K4 §7.2.4 / §12.11 R1-05-82bis)
size == offset_inicial                                  -> NOT_APPLIED
size >= offset_final_esperado
    ∧ sha256(bytes[offset_inicial:offset_final_esperado]) == payload_sha256
                                                        -> APPLIED
offset_inicial < size < offset_final_esperado,
  o sha256 distinto en la ventana                       -> CORRUPTION / RECOVERY_REQUIRED
size > offset_final_esperado y la ventana coincide      -> APPLIED (escritor ajeno posterior; se denuncia)
size < offset_inicial                                   -> CORRUPTION / RECOVERY_REQUIRED
```

#### 15.3.1 `PruebaAppend` — las dos pruebas, y por qué son dos

```
PruebaAppend := {
  artefacto:                "storage/sesiones/<sid>.jsonl" | "…/narrativa/entradas.jsonl",
  offset_inicial:           int,     # frontera medida ANTES del efecto
  bytes_len:                int,     # == len(bytes_canonicos)
  payload_sha256:           str,     # == sha256(bytes_canonicos)
  offset_final_esperado:    int,     # == offset_inicial + bytes_len
  bytes_canonicos_hex:      str,     # los BYTES EXACTOS a escribir  <-- LA PRUEBA DE REPLAY
}
```

> **R1-05-37 (identidad vs. replay: dos pruebas, dos preguntas).** La versión anterior guardaba
> **sólo** la identidad (offset + longitud + hash), y con ella el protocolo podía **decidir** pero no
> **completar**: las matrices B1 B5 (§18.3) exigen **ejecutar** una operación `NOT_APPLIED`, y sin
> bytes no hay ejecución posible (re-serializar daría otro `timestamp` ⇒ otro hash ⇒ divergencia).
> Con `bytes_canonicos_hex`:
>
> | pregunta | prueba | operación |
> |---|---|---|
> | «¿se aplicó?» | offset + `bytes_len` + `payload_sha256` | **leer** (no escribe) |
> | «¿cómo se aplica, si no se aplicó?» | `bytes_canonicos_hex` | **escribir esos bytes** |
>
> **No** es una mitigación parcial: es la diferencia entre un protocolo **determinista** y uno que
> finge serlo. Y es exactamente el mismo principio que §13.1.1 R1-05-53 (el evento de commit se **lee** de
> `U`, no se reconstruye) aplicado a `S` y `N`.

> **R1-05-93 (el replay escribe; y lo que escribe está acotado).** El replay de una operación
> `NOT_APPLIED` es: abrir en modo append (nunca truncar), escribir `bytes_canonicos_hex`,
> `fsync`, `stat`, y reclasificar. Si en el interin `size` cambió (`size != offset_inicial`),
> **no se escribe nada**: la operación se reclasifica primero (§15.3) y, si sale `APPLIED`, no hay
> nada que hacer; si sale `CORRUPTION`, fail-closed. **Nunca** «reintentar y verás».

> **R1-05-101 (libro de escritura).** El replay **no** vuelve a llamar a `Sesion._append` ni a
> `registrar_entrada`: escribiría un `timestamp` nuevo (`setdefault`, `sesion.py:363`) y duplicaría
> la entrada. Escribe **bytes**. Es la razón por la que la serialización canónica se fija en (1) y no
> se delega en el escritor histórico.

> **R1-05-102.** **Prohibido** «apendo otra vez para ver si aparece»: duplicaría un registro de sesión
> o una entrada narrativa y, con ellos, el contexto del modelo. `offset_inicial`, `bytes_len` y
> `offset_final_esperado` son **byte offsets**, **no** índices de lista: confundirlos es lo que hacía
> incorrecto `historial()[:k]` (`sesion.py:388-403` devuelve una lista), y por eso los lectores que
> recortan por frontera deben ser **por bytes** (§15.6).

> **R1-05-103 (la alternativa que se rechaza, y por qué).** Se **rechaza** declarar B1/B5
> «no replayables»: eso eliminaría la capacidad de cerrar unidades `NORMAL`/`TOOL` con una operación
> pendiente (el caso más frecuente del producto: el `user` apendado y el crash antes del `assistant`)
> y convertiría cada crash en `RECOVERY_REQUIRED`, contra el objetivo O-4 y contra el DoD 1-2. La
> variante «no replayable» queda **sólo** como la regla de R1-05-104 para el residuo que no pueda
> sellarse.

### 15.4 Clasificador `CREATE_BACKED`

```
ruta no existe                                  -> NOT_APPLIED
ruta existe ∧ sha256(contenido) == contenido_sha256 ∧ bytes == cabecera_bytes_hex
                                                -> APPLIED
ruta existe ∧ parcial/truncada                  -> UNDECIDABLE / RECOVERY_REQUIRED
ruta existe ∧ divergente                        -> INTEGRITY_ERROR / RECOVERY_REQUIRED
```

> **R1-05-104 (residuo declarado, con representación durable — FORMA B).** Si una escritura
> `APPEND_BACKED` **no puede** sellar sus bytes antes del efecto (fuente de `timestamp`/`id` no
> determinista que el PLAN no logre fijar), esa operación concreta se declara **residuo no replayable**.
> **Productor del residuo (obligatorio, antes de todo efecto físico):** el residuo se **declara al
> inscribir** el efecto, en el mismo acto durable que lo publica en `U` — `preparar_suboperacion`
> (§7.4 R1-05-159bis) o `preparar_operacion_efecto` (§20.3) — construyendo su `EfectoPersistido` con
> `replay_envelope.modo_replay = "RESIDUO_NO_REPLAYABLE_R1_05_104"` y `estado = "INTENT"`
> **antes** de cualquier efecto físico (§9.4/§9.6 R1-05-160). **Prohibido** inferirlo
> retrospectivamente tras un crash, o derivarlo de la ausencia del sobre.
>
> **Representación durable mínima (lo que SÍ se sella):** el residuo conserva todo lo sellable —
> `clase == "APPEND_BACKED"`; el **binding completo** de R1-05-7ter (`dueño_escritor`, `campaña_id`,
> `turno_tx_id`, `identidad`, `target_logico`, `target_fisico` canónico); la `prueba = PruebaAppend`
> con los campos **determinables antes del efecto** (al menos `artefacto` y `offset_inicial =
> longitud_fisica(artefacto)`). Lo **único** ausente es el payload de replay
> (`evento_id == payload_destino == after_state_esperado == null` y `bytes_canonicos_hex`
> ausente/vacío) — exactamente lo que R1-05-104 declara imposible de sellar. `modo_replay` es el
> **único** discriminador; su ausencia o un valor fuera del enum ⇒ `INVALID` (fail-closed).
>
> **Techo y reglas estrechas.** El residuo es legal **únicamente** cuando se cumplen **todas** las
> condiciones normativas de R1-05-104 (escritura `APPEND_BACKED`; bytes no sellables antes del efecto;
> declaración explícita en la inscripción). **NO** se generaliza a: `EVENT_BACKED` sin sobre,
> `CREATE_BACKED` sin sobre, `APPEND_BACKED` arbitrario sin sobre, prueba incompleta, binding
> incompleto, o productor que olvidó construir el sobre. Un efecto que **debía** ser replayable pero
> perdió su sobre ⇒ `INVALID` / fail-closed (**corrupción**), **nunca** clean-abort. Su caso es la fila
> «con INTENT durable no replayable» de **R1-05-154** (K5 §9.3) — **aborto limpio de la unidad** o
> `RECOVERY_REQUIRED`; **no** existe «commit parcial» (§15.8 R1-05-161) — nunca un replay especulativo.
> Es un **techo explícito**, no una excusa: el PLAN
> debe justificar por qué no pudo sellarla, y el test de C-36 lo cubre.

> **R1-05-105.** **Nunca** se recrea una operación `APPLIED`; **nunca** se elige otro `id`. Y **nunca**
> se re-despacha una operación `APPLIED`. La tabla de decisión es la de **K5 (§9.3 R1-05-154)**; lo
> que K3 aporta es **cómo** se ejecuta el replay de cada clase (columna «payload de replay» de
> §15.1), y **no** un segundo veredicto.

### 15.5 Auditoría: cada escritura con su clase

| # | escritura | ficheros | clase | clasificación tras crash |
|---|---|---|---|---|
| 1 | `GestorEstado.escribir_ficha_por_texto` (`gestor.py:279-294`) | `fichas/<pid>.json` | dentro de `EVENT_BACKED` | huella de `P` (`transicion.py:975-996`): coincide ⇒ `reparar` apenda; no ⇒ `NOT_APPLIED` |
| 2 | `escribir_estado_partida_por_texto` (`gestor.py:296-302`) | `estado_partida.json` | `EVENT_BACKED` (commit) | íd. |
| 3 | `escribir_meta_por_texto` (`gestor.py:304-325`) | `meta.json` | `EVENT_BACKED` | íd. (**fuera** del camino de unidad: registro de campaña) |
| 4 | `escribir_meta_aventura_por_texto` (`gestor.py:327-337`) | `aventuras/<aid>/meta.json` | `EVENT_BACKED` | íd. |
| 5 | `GestorCombateNarrativo.guardar_por_texto` (`combate.py:74-86`) | `combates/<id>.json` | `EVENT_BACKED` | íd. |
| 6 | `marcar_activo_por_id` / `limpiar_activo` (`combate.py:134-141`) | `combates/activo.json` | dentro de `EVENT_BACKED` por `referencia` | `reparar` replaya (`transicion.py:1076-1105`) |
| 7 | `_snapshot_si_procede` (`gestor.py:268-276`) | `snapshots/` | **fuera** | copia del valor **anterior**: proyección del pasado, no un efecto |
| 8 | `_reescribir_contenido` (`io.py:60-70`, vía `sanear_cola`) | `E` (cola) | **fuera** | saneo de una cola interrumpida; no borra evento completo (`eventos.py:152-190`) |
| 9 | `crear_campaña_si_no_existe` (`gestor.py:261-263`) | directorios | **fuera** | `mkdir`, idempotente |
| 10 | `guardar_seleccion_de_campaña` (`estado/seleccion.py:223`) | `seleccion_campana.json` | **fuera** | puntero de **arranque**, escrito antes de toda unidad (R1-04) |
| 11 | `Sesion._append` (`sesion.py:362-368`) | `sesiones/<sid>.jsonl` | **`APPEND_BACKED`** | §15.3 |
| 12 | `GestorMemoriaNarrativa.registrar_entrada` (`narrativa.py:59-71`) | `N.entradas.jsonl` + `bitacora.md` | **`APPEND_BACKED`** | §15.3; `bitacora.md` es artefacto secundario declarado |
| 13 | `escena.transicionar` (`escena.py:558-567`) | = 12 (una entrada más) | **`APPEND_BACKED`** como **suboperación** con `PruebaAppend` propia (§7.4 R1-05-153) + destino estructurado | §15.3 + §13.3 |
| 14 | `CierreSesionNarrativa.cerrar_sesion` (`cierre_sesion.py:87,103`) | = 12 ×2 | **dos** `APPEND_BACKED` | §15.3, cada una independiente |
| 15 | `ResumidorNarrativo._resumir_material` (`resumen.py:52,66`) | = 12 ×1 | **una** `APPEND_BACKED` | §15.3 |
| 16 | `Sesion.crear` (`sesion.py:181-241`) | `sesiones/<sid>.jsonl` (nuevo) | **`CREATE_BACKED`** | §15.4, §12.6 |

**16 filas auditadas, 0 escrituras sin clase.** Las únicas «fuera» (7-10) son estructurales y se
justifican una a una: proyección del pasado, saneo de cola, creación de directorio y puntero de
arranque anterior a toda unidad.

### 15.7 La transición de lote (una sola escritura atómica, sin estado intermedio)

> **R1-05-160 (el lote de una tool agrupa UNA operación contenedora y N suboperaciones; la subop se
> publica **COMPLETA** antes de despachar).** El adaptador (§9.6.1) recibe de la tool un lote de una o
> más llamadas, cada una con **exactamente un** `Evento` ya preasignado. El reflejo en `U` es:
>
> 1. **una** `Operacion` **contenedora pura** (`efecto: null`, §7.3.2 (i)), creada en la **primera**
>    llamada del lote y **reutilizada** por las siguientes;
> 2. **N** `Suboperacion`, una por llamada, con `op_padre` = esa operación y ordinales crecientes
>    contiguos (§7.2.2 R1-05-13bis);
> 3. cada subop se publica **completa** en **UNA** escritura atómica — identidad, ordinal,
>    `estado = "INTENT"`, la prueba **completa de su clase** (`PruebaEvento` con la envolvente
>    completa del `Evento` de **su** llamada cuando es `EVENT_BACKED`; `PruebaAppend`/`PruebaCreate`
>    cuando es `APPEND_BACKED`/`CREATE_BACKED`, §7.4 R1-05-159bis) y su `replay_envelope` — **antes**
>    de entregar el lote al conmutador (§9.6 R1-05-160 pasos 3-5);
> 4. los eventos del lote se despachan tal cual: el `id` que el conmutador apenda es el **que el
>    contexto planificó y persistió**, y la ligadura **«un lote = una operación»** se verifica antes
>    de entregar, de modo que una transición de lote sin operación inscrita es **inconstruible**, no
>    un caso a recuperar.
>
> El productor es **uno** (`preparar_suboperacion`, §7.4 R1-05-159bis) y **construye** el
> `EfectoPersistido` completo y discriminado a partir de la clase y los datos (deriva la identidad
> `subop_id` en memoria y la usa para sellar el sobre **antes** de publicar, SF-1): **ninguna**
> escritura publica un `estado` fuera del
> enum productivo (`INTENT`/`APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`, §7.3.1 regla 3), **no existe** un
> estado `"APPEND"`, y una `Operacion` contenedora **nunca** porta prueba/`clase`/`estado`/sobre
> (§7.3.2 (i); con prueba ⇒ `INVALID`, §13.2.1.f.1).

### 15.8 **No existe el commit parcial** (eliminación completa — FD-5)

> **R1-05-161 (el «commit parcial declarado» se **borra** del protocolo).** Las redacciones
> anteriores (§7.2.3 regla 4, §7.3 R1-05-17, §9.3 R1-05-27/154, §9.10, §15.3.1 R1-05-104, matriz A9,
> B6, C-36, C-48) ofrecían una segunda salida —«aborto limpio de la unidad **o** commit parcial
> declarado»— cuando un efecto con `INTENT` durable no era replayable. Esa segunda salida reabría
> DV-6/FD-5: permitía un `M` con **lo aplicado** existiendo un efecto `INTENT`/`NOT_APPLIED` sin
> resolver. **Se elimina**, y quedan **dos** desenlaces, sin tercero:
>
> | situación | desenlace |
> |---|---|
> | el efecto es re-despachable (sobre completo) | **replay exacto** y **re-adjudicación durable** (§9.3, §15.3) |
> | el efecto **no** es re-despachable (R1-05-104) **y** `aborto_limpio_permitido(U)` | **aborto de la UNIDAD entera**: `unlink U`, `fsync(dir)`, **sin COMMIT** y **sin escribir `M`** |
> | el efecto **no** es re-despachable **y NO** `aborto_limpio_permitido(U)` | `RECOVERY_REQUIRED` con el efecto señalado, cero escrituras (R1-06 decide la política de producto) |
>
> **Regla dura:** una unidad con **cualquier** efecto en `INTENT`, `NOT_APPLIED` o
> `UNDECIDABLE` **no** puede materializar `M`, ni declarar «parcialmente confirmada», ni cerrar.
> `PREPARE` es legal **sólo** si **todos** los `EfectoPersistido` están `APPLIED`
> (§13.1 paso 2, G-14). Un efecto **opcional** no existe: la decisión de no inscribirlo se toma
> **antes** de crear `INTENT` (§9.3 R1-05-154).

> **R1-05-106.** `bitacora.md` **no tiene lectores** en `src/` (grep `bitacora` → sólo
> `memoria/narrativa.py:9,25,52,67`); `ultimas_entradas_markdown` deriva de `entradas.jsonl`. Se
> declara **proyección reconstruible**, **sin frontera**, y **dentro** de la misma operación
> `APPEND_BACKED` de `entradas.jsonl` como artefacto secundario: un desfase entre ambos es divergencia
> declarada y tolerada, y en un crash se clasifica por `entradas.jsonl` (el único con autoridad).

### 15.6 Frontera de narrativa y contexto

> **R1-05-107.** Toda proyección que afecte al contexto del **siguiente** modelo o a la reanudación y
> se escriba **durante** la unidad queda cubierta por una prueba/frontera. La narrativa **no** es
> «inofensiva».

La frontera mínima es **un** `narrativa_bytes_confirmados`, y basta porque `entradas.jsonl` es **un
solo fichero por campaña** (`ruta_entradas` es una sola ruta, `narrativa.py:54-55`, y
`escena.transicionar` escribe **una entrada más en el mismo fichero**). **No** hace falta un mapa de
fronteras por escena: si dos suboperaciones tocan el mismo artefacto, cada una lleva su propio
`(offset_inicial, bytes_len, sha256)` y la cadena `offset_final(o1) == offset_inicial(o2)` es el
invariante que las ordena.

> **R1-05-108 (regla de contexto — completada por R1-05-32).** El contexto del modelo se construye
> desde el **prefijo confirmado**: `S[:sesion_bytes_confirmados]`, `N[:narrativa_bytes_confirmados]`,
> los eventos hasta `M.evento_confirmado_id` y el bloque de contexto operativo (combates activos,
> referencia replayable). Las cuatro piezas quedan cubiertas por el predicado de admisión (§14.2). El
> lector es **por bytes**, no `historial()[:k]`.
>
> **Y — corrección explícita (SF-12) — el prefijo confirmado NO es suficiente dentro de la unidad
> activa.** `M` sólo se escribe en el COMMIT (§7.1 R1-05-5), luego durante la unidad el prefijo
> confirmado **no incluye** lo que la unidad acaba de escribir (el `user` de este turno, el
> `tool_call`, la entrada narrativa). La receta **completa** y normativa es **R1-05-32**
> (`contexto_de_unidad`): prefijo confirmado **más** las ventanas `APPLIED` ordenadas por
> `operation_seq` de la unidad en curso, tomadas de los **bytes sellados** en `U` — nunca de una
> lectura a ciegas del fichero. Esta sección y R1-05-32 son la **misma** regla: aquí se fija el
> límite inferior (lo confirmado) y allí el superior (lo aplicado y probado). No hay una tercera.

> **R1-05-109.** **Prohibición**: ninguna escritura contextual fuera de una unidad. Las tres únicas
> vías de escritura contextual son `S`, `N` y `E`, y las tres quedan dentro de operaciones de unidad
> (§15.5 filas 11-16).

---

## 16. Schema y versionado

### 16.1 `EstadoPartida` v2

Ver §7.1. Del v1 se conservan los ocho campos; `turno`, `escena_actual`, `fase_actual` y
`personaje_activo_id` **ajustan su semántica** (`turno` = conversacionales confirmados;
`escena_actual` = materializada en el COMMIT; `fase_actual` = estado para el próximo input;
`personaje_activo_id` = sink derivado).

### 16.2 Puerta de versión

> **R1-05-110.** `EstadoPartida` gana un validador `model_validator(mode="after")` que rechaza
> cualquier `version_schema != 2` con un mensaje que **contiene** «migración», espejo exacto del gate
> de `Campaña` (`campana.py:112-127`).

```python
@model_validator(mode="after")
def _validar_version(self) -> EstadoPartida:
    if self.version_schema != VERSION_ESQUEMA_ESTADO_PARTIDA:   # constante = 2
        raise ValueError(
            f"`estado_partida.json` declara version_schema={self.version_schema} y este programa "
            f"solo entiende la {VERSION_ESQUEMA_ESTADO_PARTIDA}; se requiere una migración antes de "
            f"leer el manifest de la campaña {self.campaña_id!r}"
        )
    return self
```

> **R1-05-111.** **No** se rechaza solo `> 2`: un `2` que no sabemos interpretar, un `0` y un
> negativo denuncian igualmente una anomalía y **abortan**. La política del repo es fail-closed
> (`campana.py:112-127`).

**Nota de implementación heredada de R1-04:** el gate de R1-04 exigía que el mensaje de versión
sobreviviera a un fallo de **otro** campo, y se implementó con `field_validator`
(`doc/specs/2026-09-17-r1-04-…`, «Erratas de implementación declaradas», punto 1: pydantic no ejecuta
el `model_validator` si un validador de **campo** falla). El PLAN decide el mecanismo con el mismo
criterio: **el comportamiento observable exigido es que un payload con `version_schema` incorrecto
produce el mensaje de migración**, compatible o no con otro error simultáneo.

### 16.3 Serialización y lectores

`M` se serializa con `model_dump_json(indent=2)` — el formato persistido desde F3.2 y el que usa el
conmutador (`transicion.py:286-300`). La **huella** de `P` es la del **texto** que va a disco
(`transicion.py:271-278`), no la del modelo en memoria, de modo que `reparar` compare contra el
fichero real. Los lectores de frontera son **por bytes** (§15.6 R1-05-108).

### 16.4 Migración v1→v2

> **R1-05-112.** R1-05 entrega un migrador **idempotente** en
> `scripts/migraciones/001_estado_partida_v1_a_v2.py` (el directorio **no** existe hoy:
> `ls scripts/migraciones` → *No such file or directory*) y **cero** migración de storage real.

| aspecto | decisión |
|---|---|
| Entrada | `estado_partida.json` con `version_schema == 1` (8 campos, `estado.py:29-36`) |
| Salida | `version_schema == 2`, **cuatro** fronteras a `null` (UNKNOWN), resto conservado (`turno`, `escena_actual`, `fase_actual`, `personaje_activo_id`, `campaña_id`, `id`) |
| Backup | **antes** de mutar, copia en `storage/_backups/<c>/<timestamp>/` (AGENTS §16) |
| Idempotencia | aplicar 2× ⇒ bytes idénticos |
| Verificación de backup | la copia se verifica **antes** de retirar/reemplazar (§19.7) |
| Efecto sobre la admisión | el `M` v2 migrado ⇒ `RECOVERY_REQUIRED` con motivo «el manifest migrado de v1 no puede probar sus fronteras» (§14.2 pasos 6-7 rechazan `null`) |

> **R1-05-113.** **No** se inventan fronteras históricas. `null` = DESCONOCIDO ≠ `0` = vacío
> confirmado. R1-05 **no** reconcilia el `M` migrado (es **evidencia legada sin prueba**, caso B):
> su admisión devuelve `RECOVERY_REQUIRED` y su primitiva `reconciliar_unidad_existente` devuelve
> `RECHAZADO(legado)` sin tocar nada (§16.5, PB-13). La **primitiva sí es de R1-05**, pero **sólo**
> reconcilia la **evidencia que R1-05 produce**; la reconciliación de estado legado, su comando y su
> UX son **R1-06** (§4.2). **Nunca** ocurre automáticamente en el arranque (automatizarla sería
> «fabricar CLEAN»).

**Tests obligatorios (contrato):**

1. fixture v1 en `tests/fixtures/` (8 campos, `version_schema: 1`);
2. aplicar el migrador a una copia ⇒ `version_schema == 2`, cuatro fronteras `null`, y el modelo
   **valida**;
3. cargar la fixture v1 con el esquema v2 **sin** migrar ⇒ `ErrorEstadoInvalido` cuyo mensaje
   contiene «migración»;
4. aplicar el migrador **dos veces** ⇒ bytes idénticos;
5. **admisión** sobre el v2 migrado con `E`/`S`/`N` con contenido ⇒ `RECOVERY_REQUIRED` (el aserto
   central de §16.4);
6. el migrador deja backup previo (en `tmp_path`);
7. **el `M` v2 migrado (fronteras `null` de origen **legado**) NO se reconcilia en R1-05**: la
   primitiva de R1-05 **rechaza** ese caso (`RECHAZADO(motivo=legado)`), `M` **sin cambios**, y la
   admisión **sigue** devolviendo `RECOVERY_REQUIRED`. La reconciliación de estado legado es
   **R1-06** (§16.5, PB-13).

> **Nota de realidad:** hoy **0** ficheros `estado_partida.json` existen en `storage/`. La fixture v1
> es **sintética** y se construye a partir del esquema de `estado.py:29-36`; el migrador se prueba
> contra ella, no contra storage real.

### 16.5 Reconciliación: `reconciliar_unidad_existente(U)` — sólo evidencia de una unidad **existente**, nunca historia legada

> **R1-05-114 (frontera dura: la reconciliación exige una `U` **existente** y **no** fabrica nada —
> ST-7).** La redacción anterior definía `reconciliar_fronteras(campaña_id, confirmar)` con
> `pre-A: NO hay U` **y** a la vez exigía «las pruebas de la unidad» (que viven **en** `U`) y **abría
> un `CONTROL_CIERRE`** (cuyo `BEGIN` pasa por admisión, que rechaza las fronteras obsoletas **antes**
> de que exista la unidad). Era **circular** y por tanto **inejecutable**: se **borra** —no se parchea—
> y se sustituye por esta primitiva, que **no** abre unidad nueva.
>
> | caso | qué es | quién lo cierra |
> |---|---|---|
> | **(A) Evidencia producida por R1-05** — una `U` **existente** cuyo estado de frontera es demostrable desde las **pruebas del propio protocolo** (ventanas `APPEND_BACKED` selladas, eventos preasignados, `CREATE_BACKED` con su prueba) | protocolo interno de R1-05, **durante** la recuperación/admisión de esa `U` | **R1-05** (esta primitiva) |
> | **(B) Reconciliación histórica/legada** — un `M` v1 migrado con fronteras `null`, o cualquier storage cuyo `S`/`E`/`N` **no** esté cubierto por pruebas del protocolo | decisión de producto sobre datos sin prueba | **R1-06**; R1-05 **falla cerrado** |
>
> **La regla, en una frase:** R1-05 **sólo** reconcilia la evidencia de una unidad **existente** que
> R1-05 **misma** produjo. Si **no** hay `U` y las fronteras del manifest/log/sesión parecen
> históricas/obsoletas/no probables, R1-05 **no** inventa «pruebas de unidad»: **fail-closed**
> (`RECOVERY_REQUIRED`) ⇒ **R1-06**.
>
> **Prohibido** (lo que cierra ST-7): abrir una unidad nueva (`CONTROL_CIERRE` u otra) para
> reconstruir una unidad desaparecida; **inventar** pruebas de unidad; **fabricar** fronteras
> legadas; apendar un evento administrativo **fuera** de la unidad; y exigir un `S` que no es medible.

| qué | quién | por qué |
|---|---|---|
| **Reconciliación de evidencia de R1-05** — el **procedimiento de recuperación** `reconciliar_unidad_existente(U)` (caso A), sobre una `U` **existente**, con sus tests | **R1-05** | sin ella R1-05 no puede **completar** su propio protocolo cuando una unidad escribió su efecto y `M` quedó por detrás por un corte: es un caso **demostrable** con las pruebas de **esa** `U` |
| **Reconciliación histórica/legada** (caso B): `M` v1 migrado, `S`/`E`/`N` sin prueba, storage pre-existente, o **cualquier caso sin `U`** | **R1-06** | requiere **política de producto** sobre datos sin prueba; R1-05 **no** los mide ni los adivina: falla cerrado |
| **Invocación automática desde el arranque** | **nadie** | automatizarla sería «fabricar CLEAN» (I-12, §12) |

> **R1-05-116 (contrato de la primitiva: es un PROCEDIMIENTO DE RECUPERACIÓN, no un efecto de
> dominio, y su única salida es el ciclo K2 normal — FD-6/DV-7).** La reconciliación **no** es una
> acción de dominio: es un paso **interno** de `RECUPERAR_UNIDAD` (K2 §9.11) sobre la `U` que ya
> existe, y termina **en el mismo ciclo** de esa unidad. **No** hay una segunda acción, ni un segundo
> commit, ni un evento aparte:
>
> ```
> reconciliar_unidad_existente(c, U) -> RECONCILIADO | RECHAZADO(motivo)
>   pre-A: U EXISTE y es válida (§13.2.1). NO se abre ninguna unidad nueva.
>          Si no hay U -> RECHAZADO(motivo=sin_unidad) y la admisión devuelve RECOVERY_REQUIRED
>                         (el caso histórico/legado es R1-06, NO se reconcilia aquí)
>   pre-B: M existe y version_schema == 2
>   pre-C: TODAS las fronteras a reconciliar son DEMOSTRABLES por pruebas de ESA U (caso A).
>          Si alguna frontera es `null` porque el `M` viene del MIGRADOR v1→v2 o de un storage
>          legado SIN prueba (caso B) -> RECHAZADO(motivo=legado) y M SIN CAMBIOS. R1-05 no lo toca.
>
>   1. reparar R0-03 si procede                  # §13.5: SIEMPRE primero
>   2. re-leer los artefactos del predecesor     # E, S, N, segun el caso
>   3. ADJUDICAR cada `EfectoPersistido` de ESA U con su prueba (K5 §9.3, K3 §15.1)
>   4. convertir segun prueba a APPLIED / NOT_APPLIED / UNDECIDABLE (durable, en U)
>        · UNDECIDABLE -> RECHAZADO via RECOVERY_REQUIRED (fail-closed, cero escrituras)
>   5. para cada NOT_APPLIED: RE-ADJUDICAR PRIMERO (paso 3-4); SOLO si sigue NOT_APPLIED,
>      ejecutar el `replay_envelope` y RE-ADJUDICAR otra vez
>        (K5 §9.3 RECUPERAR_EFECTO: un solo algoritmo; nunca replay a ciegas, SD-5)
>   6. persistir `U` actualizada (una escritura atomica)
>   7. VOLVER AL MISMO CICLO K2 (§9.11): la reconciliacion NO es un desvio y NO es un final
>      alternativo. Desde AQUI se aplican las reglas NORMALES de `tipo_unidad` (K6 §9.12)
>   8. `PREPARE` normal (§12.10 / §13.1 pasos 5-7) cuando TODOS los efectos estan APPLIED
>   9. el commit es EL MISMO `commit_event` canonico de la unidad (§13.1.1):
>        id = uuid5(NAMESPACE_R1_05, f"{c}:{turno_tx_id}:commit")   (misma funcion pura)
>        tipo = el de SU clase de unidad (§7.5 tabla unica: turno_confirmado | sesion_activada |
>               estado_inicializado), NUNCA un tipo propio de reconciliacion
>  10. COMMIT normal (§13.1)                -> `TARGET.evento_confirmado_id := commit_event.id`
>        · `TARGET` recomputado con las reglas de SU clase (K6 §9.12): `NORMAL` produce
>          `turno := turno_base + 1` — la reconciliacion NO lo salta (§16.5 R1-05-162)
>  11. TARGET/CLEANUP normales (§13.1 pasos 9-10): verificar, `unlink U`, `fsync(dir)`
>      M.id NO cambia; solo las fronteras demostrables pasan a su valor probado.
>      La reconciliacion NO realiza mutaciones propias adicionales sobre S/N. S/N solo pueden
>      cambiar como consecuencia de los replay exactos de los efectos originales ejecutados en
>      el paso 5.
> ```
>
> **NO existe (y se prohibe expresamente — FD-6):** un **commit alternativo**; un **ID de commit
> nuevo**; un **payload de reconciliación especial**; un **evento `estado_reconciliado`** separado
> del commit canonico; y un **`CONTROL_CIERRE` artificial**. La reconciliacion **genera los mismos
> eventos que ya existian**: los de los efectos originales adjudicados y el `commit_event` canonico
> de la unidad. `reconciliar_unidad_existente(U)` **no** es una operacion de `U`, ni un
> `EfectoPersistido`, ni un dueño de prueba: es un procedimiento.
>
> **Eliminación del evento `estado_reconciliado` (D2/FD-6/SD-8).** Ese tipo de evento y su sufijo lo
> introdujo una version anterior de esta SPEC (D15 §11.2) para «documentar» la recuperacion. No
> existe ninguna razon demostrable en el arbol para un evento propio de recuperacion: la recuperacion
> **no es un hecho del mundo**, y fabricar un evento con el mismo `commit_event` de la unidad
> abriria la puerta a **dos acciones** para el mismo `M` con `TARGET`/payload distintos (el
> contraejemplo exacto de FD-6). Queda **revocado** y **fuera** de la tabla de tipos de
> `commit_event` (§7.5) y **fuera** de lo que R1-05 entrega a R1-06 (§23.2). Lo legitimo es
> exactamente: los eventos de los efectos originales y el `commit_event` canonico de la unidad.
>
> Propiedades exigidas: **idempotente** (segunda invocacion sobre un `M` ya reconciliado ⇒
> `RECHAZADO(ya_reconciliado)`, cero escrituras); **cero adivinacion** (toda frontera sale de una
> prueba del protocolo, nunca de un `stat` sobre un artefacto sin prueba); **cero `mtime`**; **una**
> escritura de `M`; **una sola accion** para un disco dado; y **no** requiere pasar por la admision
> de una peticion nueva (opera sobre la `U` ya admitida).
>
> **R1-05-166 (la reconciliación NO inventa mutaciones; SÓLO el replay exacto de los efectos
> originales muta `S`/`N` — SE-7).** Los pasos 5 y 11 no se contradicen: el paso 5 re-ejecuta el
> **efecto original** —con sus bytes/envolventes persistidos— y **ese replay ES el efecto que la
> unidad ya había planificado**, así que sus mutaciones en `S`/`N` son las que **ese efecto debía
> producir**, no una escritura nueva de la recuperación. Fuera de eso la reconciliación **no tiene
> mutaciones propias**: no apenda un evento, no escribe un payload, no abre un segundo camino de
> commit, y no toca `M` más que por el COMMIT canónico; tras el replay se **re-adjudica** (§9.3) y se
> sigue por el **K2 normal** (paso 7).

> **R1-05-115 (tests exigidos por R1-05).** (i) reconciliacion de evidencia de R1-05 sobre una `U`
> **existente** ⇒ `RECONCILIADO` con fronteras == longitudes fisicas y `M` admisible; (ii)
> idempotencia; (iii) `E` con linea corrupta ⇒ `RECHAZADO` y `M` **sin cambios**; (iv) **sin `U`** ⇒
> `RECHAZADO(sin_unidad)` y la admision sigue `RECOVERY_REQUIRED` (R1-05 **no** abre una unidad nueva
> para reconciliar); (v) **`M` v1 migrado (caso B) ⇒ `RECHAZADO(legado)` y la admision sigue devolviendo
> `RECOVERY_REQUIRED`** (la primitiva **no** cambia el veredicto automatico: solo el explicito);
> (vi) la reconciliacion **no** genera un commit alternativo: `M.evento_confirmado_id == tail(E)` tras
> el COMMIT canonico y el `id` del evento es `uuid5(NAMESPACE_R1_05, f"{c}:{turno_tx_id}:commit")`;
> (vii) la reconciliación **conserva** el `tipo_unidad` y el `turno_tx_id` de la `U` existente (no
> abre un `CONTROL_CIERRE`); (viii) **no** se apenda ningún evento `estado_reconciliado`: los únicos
> eventos de `E` son los de los efectos originales y el `commit_event`.

> **R1-05-162 (la reconciliacion no es una SEGUNDA accion; FD-6/SD-8).** Para un disco dado existe **una**
> accion posible y es la del **ciclo K2**: `RECONCILIAR → PREPARE → PREPARED → PREDECESSOR →
> COMMIT → TARGET → CLEANUP`. La ruta `K2 reconcile → ciclo normal → PREPARE/COMMIT canonico` es la
> **unica**, y **no tiene final alternativo**: `reconciliar_unidad_existente(U)` termina
> **exactamente** en «misma `U` → mismo `tipo_unidad` → mismo `turno_tx_id` → efectos
> adjudicados/re-ejecutados → estado coherente → **devolver el control al punto correspondiente del
> K2 normal**», y desde ahí el ciclo sigue sin atajos: `PREPARE` → `TARGET` canónico →
> `commit_event` canónico → `turno.confirmar` → verificación → `TARGET`/`CLEANUP`. **Prohibido**
> cualquier redacción que ofrezca, para el mismo observable durable, un `payload` distinto, un `id`
> de commit distinto, un evento distinto, un `estado_reconciliado`, un `CONTROL_CIERRE` artificial,
> o que **salte** parte de las reglas normales de su tipo (p. ej. el `turno_base + 1` de `NORMAL`:
> si la clase lo exige, la reconciliación **no** puede evitarlo — la reconciliación modifica el
> **estado de recuperación**, nunca la semántica del `TARGET`). **Matriz J (`§18.11`) se reescribe
> con esta unica semantica.**

---

## 17. Modelo de fallo

### 17.1 Qué se cubre

| condición | cobertura |
|---|---|
| excepción de Python en cualquier punto de la unidad | **sí**: el clasificador de §15.1 decide; nunca «abortada por excepción» |
| caída del **proceso** (excepción no capturada, `sys.exit`, señal de terminación) | **sí**, bajo el modelo S1 |
| `SIGKILL` | **sí** para la **clasificación**: el estado durable es el que quedó escrito; la decisión no depende de que el proceso limpiara nada |
| publicación atómica de `U` y `M` | **sí**: `os.replace` en el mismo directorio (§18.3). Nunca se observa una versión a medias |
| `flush` + `fsync` de fichero | **sí** en `U`, `M`, `E`, `S` y `N` (§18.3) |
| `fsync` de **directorio** | **sí** para `U` y `M` (de ellos depende admitir input). **Best-effort declarado** para `E`/`S`/`N`: `io.py:46-57` lo dice explícitamente («el `fsync` del fichero no implica `fsync` de directorio, así que NO se garantiza tolerancia a pérdida de alimentación») |
| concurrencia multi-proceso | **no**: modelo **S1** (`transicion.py:31-33`), monoproceso. `fronteras_iniciales` **detecta** el caso |
| pérdida de alimentación con contenido en page cache | **no se promete** más de lo que `os.replace` + `fsync` dan. Una `U` publicada parcial por causas fuera de S1 ⇒ **`INVALID_BOOTSTRAP`**, nunca «continuar con un commit a medias» |

### 17.2 Qué **no** se promete

> **R1-05-117.** R1-05 **no** promete «cualquier caída real del producto se auto-recupera». Eso es
> **R1-06** (§23.2). R1-05 promete: (a) el **dato** durable que permite decidirlo; (b) la
> **política** determinista que decide sin heurística; (c) **fail-closed** donde no se puede decidir.

### 17.3 Dónde entra el `fsync` de directorio

`fsync_dir(dir)`: `fd := os.open(dir, os.O_RDONLY)` + `os.fsync(fd)` + `os.close(fd)`. **Una**
función de diez líneas en `estado/io.py`, junto a las primitivas existentes. **No** se generaliza a
una capa de FS. Es **obligatorio** para `U` (creación, actualización y `unlink`) y para `M` (escritura
atómica); es **refuerzo best-effort** declarado para `E`/`S`/`N`.

---

## 18. Crash matrices

> **Convención universal.** **Toda fila asume `reparar_transiciones(c)` ejecutado primero**
> (§13.5). «Admite» = el REPL acepta un input nuevo. **Cero** timestamps, `mtime`, «el más
> reciente», «reintentar y ver» o heurística de cualquier clase.

### 18.1 Primitivas de durabilidad (lo que hace posible la determinación)

```
crear_pending_durable_exclusivo(ruta, texto):
    dir := ruta.parent ; dir.mkdir(parents=True, exist_ok=True)
    tmp := dir / f".{ruta.name}.{uuid4().hex}.tmp"          # NO publicado
    fd := os.open(tmp, O_WRONLY|O_CREAT|O_EXCL, 0o644)
    write(texto) ; fflush ; os.fsync(fd) ; close(fd)
    os.link(tmp, ruta)        # publica SIN sobrescribir; FileExistsError si ya existe (exclusión)
    os.unlink(tmp)
    fsync_dir(dir)            # la entrada de directorio del nombre final es durable

actualizar_pending_atomico_durable(ruta, texto):
    tmp := … ; write ; flush ; fsync(tmp) ; os.replace(tmp, ruta) ; fsync_dir(dir)

eliminar_pending_durable(ruta):
    os.unlink(ruta) ; fsync_dir(dir)
```

> **R1-05-118.** `_crear_exclusivo` (`io.py:24-43`) escribe en la **ruta publicada**, así que un
> `SIGKILL` a mitad deja un fichero truncado en la ruta publicada — contradiciendo el «completo o
> ausente». `U` **no** lo usa: usa `crear_pending_durable_exclusivo`. **No** se cambia
> `_crear_exclusivo` (es el de R0-03, con su contrato) y **no** se duplica su semántica en `P`.
>
> **R1-05-119.** Ningún `fsync` de directorio existe hoy en el árbol. R1-05 lo introduce **sólo** para
> `U` y `M`.

**Dos propiedades separadas:**
- **A. EXCLUSIÓN** (cardinalidad 1): la da `O_EXCL` + el predicado de admisión. **No** requiere
  `fsync` de directorio.
- **B. DURABILIDAD**: si `begin_unidad` retorna con éxito y por tanto se permiten efectos, la
  existencia de `U` sobrevive al crash **bajo el modelo soportado**. Requiere `fsync` de fichero **y**
  de directorio. Y el retorno ocurre **después** del `fsync` de directorio.

### 18.2 Matriz A — `EVENT_BACKED`

| # | corte | durable | prueba consultada | clasificación | acción | ¿repite el efecto? |
|---|---|---|---|---|---|---|
| A1 | `INTENT` persistido, crash antes del dispatch | `U` con op `INTENT`, ningún artefacto | prueba ausente | `NOT_APPLIED` | re-despachable (§15.4) | **sí**, con el mismo `event_id` ya persistido |
| A2 | estado escrito por R0-03, evento **no** | `U`(INTENT) + `P` (huella coincide) + estado POST | huella de `P` (`transicion.py:975-996`) | `reparar` **apenda** el evento ⇒ `APPLIED` | marcar y continuar | **no** |
| A3 | antes de escribir estado (`P` divergente) | `U`(INTENT) + `P` (huella **no** coincide) | huella de `P` | `reparar` **descarta** ⇒ `NOT_APPLIED` | re-despachable | el efecto no se aplicó: **sí** |
| A4 | evento durable, subop aún `INTENT` | `U`(INTENT) + `E[op.evento_id]` | `buscar_por_id` + igualdad con la envolvente **persistida** | `APPLIED` | marcar, **sin replay** | **no** |
| A5 | tool hace subop A y luego subop B; crash **entre** ambas | `U`(A `APPLIED`, B `INTENT` **o aún no registrada**) | A: `buscar_por_id`; B (si tiene INTENT): su prueba | **A APPLIED**; B `NOT_APPLIED` **si tiene INTENT durable** (y entonces es requerida ⇒ replay), o **inexistente** si el crash fue **antes** de inscribirla | A: no se re-ejecuta. B: si tiene INTENT ⇒ replay exacto de su sobre (K5 §9.3); si no existe ⇒ no hay efecto que reclamar y no se re-ejecuta la tool | **A nunca**; B sí con su identidad **sólo si** tiene INTENT durable |
| A6 | op `COMMITTED` + efecto + evento | `U`(APPLIED) | membresía/igualdad | `APPLIED` | continuar | **no** |
| A7 | varias operaciones a mitad | `U` con mezcla `APPLIED`/`INTENT` | por cada `INTENT`: §15.2 | por operación | las `APPLIED` no; de las `INTENT` sólo las que ocurrieron | selectivo |

**A5, subcaso crítico:** si el crash ocurre **antes** de que la tool registre B, B **no existe** en
`U`: no hay identidad que reclamar y B es «no ocurrió»; **no** se re-ejecuta la tool entera (§9.6.1).
Si B **sí** quedó inscrita con INTENT durable, es **requerida** y se re-ejecuta por su sobre (K5 §9.3).
Nunca se repite A.

| # | corte | durable | prueba consultada | clasificación | acción | ¿repite el efecto? |
|---|---|---|---|---|---|---|
| A8 | `INTENT` durable, crash **antes** del dispatch; el sobre de replay está **completo y serializado** | `U`(INTENT) con el sobre de §7.2.3 R1-05-149 **dentro de su `EfectoPersistido`** (`dueño_escritor`/`effect_kind`/`transition_kind`/`clase`/`campaña_id`/`turno_tx_id`/`identidad`/`target_logico`/`target_fisico`/`argumentos_normalizados`/`evento_id`/`payload_destino`/`after_state_esperado`) | sobre de replay (§7.2.3 R1-05-149) | `NOT_APPLIED` | **re-ejecutar EXACTAMENTE el sobre** (mismo `event_id`) y **RE-ADJUDICAR** durable (§9.3, G-36) | **sí** |
| A9 | `INTENT` durable declarado como **residuo de R1-05-104** (`replay_envelope.modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"`, `payload_destino`/`after_state_esperado` nulos) | `U`(INTENT) con sobre **presente** pero no replayable | `modo_replay` = `RESIDUO…` (discriminante durable; **no** la ausencia del sobre) | `NOT_APPLIED` **no replayable** (K5 §9.3 R1-05-154) | **aborto limpio de la UNIDAD** (o `RECOVERY_REQUIRED` si el predicado falla); (nunca replay, **nunca** commit parcial §15.8) | **no** |
| A9-bis | `INTENT` durable **sin** `replay_envelope`, o con sobre `REPLAYABLE` incompleto (corrupción) | `U`(INTENT) con `replay_envelope == null` o payload ausente | `validar_U` (§13.2.1.h) | **`INVALID`** (fail-closed) | `RECOVERY_REQUIRED`, cero escrituras — **nunca** degradado a residuo ni a clean-abort | **no** |
| A10 | replay cross-campaña: el sobre apunta a `campaña_id` ≠ `U.campaña_id` | `U` incoherente (§7.2.3 R1-05-7ter) | binding | `INVALID` | `RECOVERY_REQUIRED`, cero escrituras en la otra campaña | **no** |

### 18.3 Matriz B — `APPEND_BACKED`

| # | corte | durable | prueba consultada | clasificación | acción | ¿repite? |
|---|---|---|---|---|---|---|
| B1 | `INTENT` persistido, crash antes del append | `U`(INTENT) + `longitud_fisica(S) == offset_inicial` | ventana de bytes + `bytes_canonicos_hex` | `NOT_APPLIED` | **replay por BYTES** (§15.3.1): escribir `bytes_canonicos_hex`, `fsync`, medir | **sí**, byte a byte |
| B2 | append **parcial** (cola sin `\n`) | `U`(INTENT) + `S` con `offset_inicial < size < offset_final_esperado` | ventana + `sha256` | **`CORRUPTION` ⇒ `RECOVERY_REQUIRED`** | fail-closed, cero escrituras | **no** |
| B3 | append durable, marca no escrita | `U`(INTENT) + bytes completos | `sha256(bytes[o_i:o_f]) == payload_sha256` | `APPLIED` | marcar | **no** |
| B3-bis | `U`(INTENT) + `S` con los bytes del append **más** cola sin `\n` (crash en el replay) | `U` + `S` con `offset_inicial < size` y ventana parcial | ventana + `sha256` | **`CORRUPTION`** | `sanear_cola` (§18.4 del árbol) o fail-closed; nunca completar «a ojo» | **no** |
| B4 | append durable + escritor ajeno posterior | `size > offset_final_esperado`, ventana coincide | ventana | `APPLIED`, **se denuncia** | marcar + aviso | **no** |
| B5 | `/tool` no mutante: crash entre `tool_call` y `tool_result` | `U`(TOOL) + `S` con 1 de 2 apéndices | dos pruebas con offsets encadenados + bytes de la 2.ª | 1.ª `APPLIED`, 2.ª `NOT_APPLIED` | la 2.ª es **requerida** (INTENT durable + bytes sellados, K5 §9.3): **replay** de sus bytes y reclasificar; **no** se re-despacha la tool | **sí**: la 2.ª por sus bytes; la 1.ª nunca | |
| B5-bis | `NORMAL`: crash tras el `user` integrado y antes del `assistant` | `U`(NORMAL) + `S` con el `user`; el `assistant` **aún no** tiene INTENT (crash antes del paso 6 de §9.7) | bytes canónicos del `user` (APPEND_BACKED `APPLIED`) | `APPLIED` | el `assistant` **no existe** en `U`: no hay efecto que reclamar ⇒ COMMIT cierra con la frontera medida; si el `assistant` **tuviera** INTENT durable, sería requerido y se re-ejecutaría por sus bytes | **no** |
| B6 | `/cerrar`: 1.ª entrada narrativa sí, 2.ª no | `U`(CONTROL_CIERRE) + `N` con 1 entrada | ventana de la 2.ª | 1.ª `APPLIED`, 2.ª `NOT_APPLIED` | la 2.ª es **requerida** y re-despachable (`modo_replay == REPLAYABLE`) ⇒ **replay**; si fuese **residuo declarado** (`modo_replay == RESIDUO…`) ⇒ aborto limpio de unidad o `RECOVERY_REQUIRED` (K5 §9.3, §15.8) | **sí**: la 2.ª por sus bytes |
| B7 | narrativa con entrada a medias | `U` + `N` truncada | `size > frontera` | parcial ⇒ `CORRUPTION` | completar/retirar según `sanear_cola` o fail-closed | **no** |
| B8 | bytes sellados por el **renderer del dueño real** (espaciado para `S`, compacto para `N`) | `U`(INTENT) con `bytes_canonicos_hex` del renderer correcto | ventana + `sha256` | `APPLIED` | marcar | **no** |
| B9 | replay con el **renderer equivocado** (compacto para `S` o espaciado para `N`) | `U`(INTENT) + bytes que no coinciden con el renderer del dueño | `sha256(bytes[o_i:o_f]) == payload_sha256` falla | `CORRUPTION` ⇒ `RECOVERY_REQUIRED` | fail-closed (no se re-serializa) | **no** |
| B10 | artefacto de un stream **ausente** (`N` inexistente) | `U`(INTENT) + `N` ausente | `longitud_fisica(N) == 0` (K4 §7.2.4 R1-05-151: `N` ausente ⇒ stream vacío **legal**, sin `stat` a ciegas) | `NOT_APPLIED` | replay crea el fichero con los bytes exactos | **sí**, byte a byte |
| B11 | `S` (artefacto **no**-stream) ausente en el COMMIT | `U` + `S` ausente | `longitud_fisica(S)` ⇒ error (K4 §7.2.4 R1-05-151: `S` ausente ⇒ **fail-closed**, nunca stream vacío) | `INVALID` | fail-closed (nunca `0` fabricado) | **no** |
| B12 | admisión con `N` **ausente** (storage nuevo) y `E` **ausente** | `M` con `narrativa_bytes_confirmados == 0` y `evento_confirmado_id == null` | `validar_narrativa_estricta(N ausente)` ⇒ `VACIO`; `validar_eventos_estricto(E ausente)` ⇒ `VACIO` (K4 §7.2.4 R1-05-151) | `ADMITIDO` (no se crea el fichero) | continuar sin `stat` a ciegas | **no** |

### 18.4 Matriz C — `CREATE_BACKED` (incluye `CONTROL_NUEVA` y el bootstrap)

| # | corte | durable | prueba consultada | clasificación | acción | ¿repite? |
|---|---|---|---|---|---|---|
| C1 | `INTENT` durable, fichero **ausente** | `U` con prueba completa + `S` ausente | `sha256`/bytes de la ruta | `NOT_APPLIED` | crear con el **mismo** id/ruta/bytes | **sí** |
| C2 | **durante** la creación, antes de publicar la ruta | `U`+`S` inexistente | íd. | `NOT_APPLIED` | crear con los bytes exactos (`cabecera_bytes_hex`) | **sí** |
| C3 | ruta publicada, cabecera **parcial/truncada** | `U` + `S` no íntegro (entre `sesion.py:224` y el `fsync` de `:239`) | bytes vs `cabecera_bytes_hex` | **`UNDECIDABLE` ⇒ `RECOVERY_REQUIRED`** | fail-closed: cero commit, cero dominio, **no** recrear encima | **no** |
| C4 | cabecera completa, `U` aún `INTENT` | `U` + `S` bytes **exactos** | bytes + `sha256` | `APPLIED` | marcar `APPLIED` (idempotente) | **no**: no se recrea |
| C5 | fichero divergente | `U` + `S` con otros bytes | íd. | `INTEGRITY_ERROR` ⇒ `RECOVERY_REQUIRED` | fail-closed, reporte con los dos hashes | **no** |
| C6 | `U` actualizada `APPLIED` | `U` con op `APPLIED` | membresía | terminal | continuar | **no** |
| C7 | `CONTROL_NUEVA`: `sesion_predecesora_id != sesion_objetivo_id` | `U` con los DOS roles, el id objetivo **planificado** en `efecto.prueba` (`PruebaCreate`), UN `SessionFrontier` en `sesion_predecesora_frontier` y `sesion_objetivo_frontier = null`, `S` objetivo ausente, `S` predecesora presente | prueba `CREATE_BACKED` | `CLASE-A` (normal en una rotación; §7.2.4 R1-05-150bis fila 2) | crear la sesión objetivo y materializar `sesion_objetivo_frontier`; el `TARGET` toma `sesion_objetivo_id` y **esa** frontera (no el predecesor) | **sí** (la creación) |
| C8 | `CONTROL_NUEVA` con `sesion_predecesora_id` que no casa con `M.sesion_id` | `U` incoherente | §13.2.1.c-bis | `INVALID` | `RECOVERY_REQUIRED`, cero escrituras | **no** |
| C9 | `CONTROL_NUEVA` con la sesión objetivo creada y **sólo su cabecera** | `U` con `CREATE_BACKED` `APPLIED`, `sesion_objetivo_frontier` materializada, `S` objetivo con cabecera, `S` predecesora intacta | `sesion_objetivo_frontier.byte_offset == longitud_fisica(B)` (§7.2.4) | `CLASE-A`/`CLASE-B` | `TARGET` usa `sesion_objetivo_frontier` (no `sesion_predecesora_frontier`) | **no** |

### 18.5 Matriz D — COMMIT final

| # | corte | durable | clasificación | acción | ¿repite? |
|---|---|---|---|---|---|
| D1 | crash tras reparar, antes de preparar | `U`(abierta) | operaciones terminales ⇒ preparar | `PREPARAR_COMMIT` | preparación sí |
| D2 | crash **durante** `PREPARAR_COMMIT` (antes del `replace`) | `U` `CLASE-A` (escritura atómica: o los 3 campos o ninguno) | `CLASE-A` ⇒ reconciliar/preparar según §9.11 | re-preparar (mismo `id` derivado, `timestamp` sellado una vez) | preparación sí |
| D3 | `commit_event` durable, **antes** del despacho | `U` con `commit_event` + huella, `M` predecesor, `id ∉ E` | **`PREDECESSOR`** | **1** despacho con el evento persistido | el COMMIT, **una** vez |
| D4 | estado escrito, evento del commit **no** | `U` + `P` del commit (huella) + `M` == `TARGET` | `reparar` apenda el evento | reclasificar ⇒ `TARGET` | **no** |
| D5 | evento de commit escrito, `unlink U` no | `U` + `E` con `commit_event.id` + `M == TARGET` | **`TARGET`** | verificar → `unlink U` → `fsync dir` | **no** |
| D6 | `unlink` hecho, `fsync` de directorio no | `U` ausente o presente tras pérdida | existencia de `U` | presente ⇒ reintento (D5); ausente ⇒ cerrado | **no** |
| D7 | reintento del commit tras D5 | igual que D5 | **`TARGET`** | no-op hasta el `unlink`; ni segundo evento ni segundo `turno` | **no** |
| D8 | crash con `M` ni predecesor ni `TARGET` | — | **`INVALID`** | `RECOVERY_REQUIRED` | **no** |

### 18.6 Matriz E — `CONTROL_BOOTSTRAP` en `CLASE-A`

| # | corte | durable | clasificación | acción | ¿repite? |
|---|---|---|---|---|---|
| E1 | durante el BEGIN, antes de que `U` sea durable | nada (o `tmp` no publicado) | no hay `U` ⇒ `BOOTSTRAP_REQUERIDO` | re-BEGIN limpio (la unidad nunca existió) | desde cero |
| E2 | **`U` durable, `commit_event` AUSENTE** | `U` bootstrap `CLASE-A` + testigo A + `M` ausente + `E` vacío | **`CLASE-A` de bootstrap** (O1-O6, O7 estricto, O8) | reconciliar operaciones (§12.7) y luego `PREPARAR_COMMIT`; **cero** despacho, **cero** `unlink` | preparación, no efecto |
| E3 | durante `PREPARAR_COMMIT` (pasos 2-3) | `U` `CLASE-A` (atómico) | **`CLASE-A` de bootstrap** | reconstruir el evento (mismo `id` derivado) y persistir | preparación |
| E4 | `commit_event` durable, antes del despacho | `U` `CLASE-B`, `M` ausente, `id ∉ E` | **`PREDECESSOR`** (con `prueba_manifest.existia == false`) | **1** despacho con el evento **persistido** | el COMMIT, una vez |
| E5 | `P` del commit vivo | `U` + `P` | **`reparar` primero** | cierra `P` (apenda el evento) ⇒ reclasificar | **no** (repara) |
| E6 | `M` == TARGET boot, evento durable | `U` `CLASE-B` + `M` == TARGET + `E[commit_event]` idéntico | **`TARGET`** | **0** despachos: verificar → `unlink U` → `fsync dir` | **no** |
| E7 | `unlink` pendiente | íd. E6 | **`TARGET`** | `unlink` (idempotente) + `fsync dir`; si `U` ya no existe ⇒ **CERRADO** | **no** |
| E8 | clase B (cualquier artefacto autoritativo) | `M` ausente + `fichas/pj.json` (p. ej.) | **`BOOTSTRAP_DELEGADO_A_R1_06`** | cero escrituras, inventario medido | **no** |
| E9 | `commit_event` presente e inválido/corrupto | `U` + `commit_event` no parseable | **`INVALID_BOOTSTRAP`** | `RECOVERY_REQUIRED`, inmutable, nunca se regenera | **no** |

### 18.7 Matriz F — `CLASE-A → CLASE-B` (toda clase de unidad)

> Las filas valen para las **cinco** clases: `CLASE-A` es la forma de `U` antes de preparar, no un
> estado del bootstrap (§9.11).

| # | corte | durable | clasificación | acción | ¿repite? |
|---|---|---|---|---|---|
| F1 | antes del `os.replace` | `U` `CLASE-A` válida (el `tmp` no es publicación) | **`CLASE-A`** | reconciliar operaciones (§9.11) y re-preparar | preparación |
| F2 | durante el `os.replace` | `U` es **una** de las dos versiones íntegras (rename atómico same-FS) | `CLASE-A` o `CLASE-B` | la que quedó decide, sin ambigüedad | según el estado |
| F3 | tras el `replace`, antes del `fsync` de directorio | `U` `CLASE-B` o, tras pérdida, `CLASE-A` | ambas son versiones **válidas** de la misma unidad | reclasificar desde cero | preparación o COMMIT |
| F4 | `U` publicada **parcial** por causa fuera de S1 | JSON no valida | **`INVALID`** | `RECOVERY_REQUIRED`, cero escrituras | **no** |
| F5 | `U` con **una o dos** de las tres claves `commit_event*`, o con `null` | JSON **sí** valida pero la partición no es ni A ni B | **`INVALID`** (§7.2.1 R1-05-10, §13.2.1.g) | `RECOVERY_REQUIRED`, cero escrituras; **nunca** se completa la clave que falta | **no** |
| F6 | `U` `CLASE-A` de una unidad **NORMAL/TOOL/CONTROL_*** con operaciones `INTENT` replayables | `U` `CLASE-A` + artefactos parciales | **`CLASE-A`** ⇒ §9.11 | reconciliar (replay por bytes) → `PREPARAR_COMMIT` → COMMIT | el replay de lo `NOT_APPLIED`: **sí** |

### 18.8 Matriz G — sesión inicial del bootstrap (`CREATE_BACKED`)

| # | corte | durable | clasificación | acción | ¿repite? |
|---|---|---|---|---|---|
| G1 | `U` durable, operación aún no registrada | `U` válida + testigo A | `CLASE-A` de bootstrap | registrar la operación (`INTENT` + `fsync`) y **entonces** ejecutarla | nada (no hubo efecto) |
| G2 | `INTENT` `CREATE_BACKED` durable, fichero AUSENTE | `U` + prueba completa + `S` ausente | **`NOT_APPLIED`** | crear con `crear_sesion_estricta`, id/ruta/bytes persistidos | **sí** |
| G3 | durante la creación, antes de publicar | `U` + `S` inexistente | `NOT_APPLIED` | crear | **sí** |
| G4 | ruta publicada, cabecera parcial | `U` + `S` no íntegro | **`UNDECIDABLE` ⇒ `RECOVERY_REQUIRED`** | fail-closed, cero dominio, **no** recrear encima | **no** |
| G5 | cabecera completa/durable, `U` aún `INTENT` | `U` + `S` bytes == prueba | **`APPLIED`** | marcar `APPLIED` y continuar | **no** |
| G6 | `U` con la operación `APPLIED` | `U` `APPLIED` | terminal | continuar a la siguiente operación / `PREPARAR_COMMIT` | **no** |
| G7 | tras `APPLIED`, antes de preparar el commit | `U` APPLIED + `S` APPLIED + `M` ausente + las tres claves `commit_event*` ausentes | `CLASE-A` de bootstrap (O7 estricto) | `PREPARAR_COMMIT` y seguir | la `CREATE_BACKED` (ya APPLIED): **no** |
| G8 | sesión `APPLIED` y **frontera medida** `> 0` | `U` + `S` con cabecera + `sesion_objetivo_frontier` materializada | `CLASE-A` (o `CLASE-B` si ya preparó) | preparar/COMMIT con `sesion_objetivo_id` y `sesion_bytes_confirmados == sesion_objetivo_frontier.byte_offset` | **no** |
| G9 | sesión `APPLIED` pero `longitud_fisica(S) == 0` (cabecera perdida) | `U` + `S` de 0 bytes | **`INCOHERENCIA_PROTOCOLO`** (§12.6 R1-05-67) | fail-stop con ruta; **no** se escribe `0` en `M` | **no** |

### 18.9 Matriz H — cobertura contigua del COMMIT (nueva, Corrección 1)

> Regla dura: **dos filas con el mismo observable durable NO pueden ordenar acciones distintas.**
> Toda fila con «no cubierto» ordena **bloquear**.

| # | corte | durable | cobertura (§13.1 paso 4-bis) | clasificación | acción |
|---|---|---|---|---|---|
| H1 | evento válido apendado **por un tercero** entre `fronteras_iniciales.evento_tail` y el commit | `E` con un `id` que ninguna prueba de la unidad reclama | **no cubierto** | `INVALID` | **bloquear**: `RECOVERY_REQUIRED`, cero escrituras |
| H2 | bytes apendados a `S` fuera de toda operación (`size > Σ ventanas`) | `S` con cola no reclamada | **no cubierto** | `INVALID` | **bloquear** |
| H3 | bytes apendados a `N` fuera de toda operación | `N` con cola no reclamada | **no cubierto** | `INVALID` | **bloquear** |
| H4 | hueco entre `prueba_manifest` y la primera ventana `APPLIED` | `U` + artefacto con bytes anteriores no explicados | **no cubierto** | `INVALID` | **bloquear** |
| H5 | ventanas encadenadas que cubren exactamente todo | `U` + `S`/`N` con `size == offset_final` de la última | **cubierto** | `PREDECESSOR` (o `TARGET`) | despachar (o no-op) |
| H6 | operación `INTENT` no clasificada cuyos bytes ya están en disco | `U`(INTENT) + bytes presentes | **no decidible** | `UNDECIDABLE` | **bloquear** |
| H7 | unidad **sin ninguna suboperación** (turno de solo conversación, `/tool` no mutante) | `U` + `S` con solo las ventanas de operaciones APPEND | `applied_scene_subops == ∅` | `PREDECESSOR` (o `TARGET`) | despachar; `escena_actual` = predecesor (§13.3 R1-05-89) |
| H8 | replay con binding cross-campaña (`campaña_id`/ruta de otra campaña) | `U` con sobre cuyo `campaña_id` ≠ `U.campaña_id` | binding (§7.2.3 R1-05-7ter) | `INVALID` | **bloquear**: `RECOVERY_REQUIRED`, cero escrituras |
| H9 | ruta de replay **absoluta** o con `..` | `U` con `target_fisico` no relativo | canonicalización de ruta | `INVALID` | **bloquear** |
| H10 | primera suboperación de una unidad (ordinal **base 0**) | `U` `CLASE-A` con `suboperaciones: []`; la primera subop inscrita tiene `subop_seq == 0` | §7.2.2 R1-05-13bis (una sola representación) | `CLASE-A` | inscribir con `seq := len(U.suboperaciones)`; el **primer** ordinal es `0`, nunca `1` |
| H11 | subop con ordinal **trailing** y el resto `APPLIED` (SD-6) | `U` con `applied_scene_subops` no vacío y una subop **`NOT_APPLIED`** de mayor `subop_seq` | §13.3 R1-05-89 (la escena **no** se deriva del nº de inscripciones ni de `max(APPLIED)`) + K5 §9.3 (todo efecto con INTENT es requerido) | **`NOT_APPLIED` ⇒ NO hay `PREDECESSOR`** | **bloquear el COMMIT**; la escena se computa del mayor `subop_seq` **`APPLIED`** cuando el efecto llegue a `APPLIED`, y el efecto se resuelve por K5 §9.3 (re-adjudicar → replay → `APPLIED`, o aborto de la unidad entera). **Ningún** camino despacha con una `NOT_APPLIED` inscrita |

### 18.10 Matriz I — testigo de storage nuevo (nueva, Corrección 1)

| # | corte | durable | delta del inventario (§12.9.4) | clasificación | acción |
|---|---|---|---|---|---|
| I1 | bootstrap escribe `S` planificada y crash | `U` + `S` con el id planificado | entrada nueva == `S_path` | `CLASE-A` | fila A/B de §12.7 |
| I2 | un tercero crea `fichas/<nuevo_id>.json` durante el bootstrap | `U` + entrada nueva fuera del `layout` | entrada nueva ≠ `S_path` | `INVALID_BOOTSTRAP` | `RECOVERY_REQUIRED`, cero escrituras |
| I3 | un tercero **borra** `narrativa/bitacora.md` | `U` + entrada desaparecida | entrada eliminada | `INVALID_BOOTSTRAP` | `RECOVERY_REQUIRED`, cero escrituras |
| I4 | `entidades/pnj.json` pasa de `[]` a contenido | `U` + entrada que cambia de clase | no autoritativa → autoritativa | `INVALID_BOOTSTRAP` | `RECOVERY_REQUIRED`, cero escrituras |
| I5 | una entrada existente **cambia** de bytes (fuera de la sesión planificada) | `U` + huella distinta | `sha256_cabecera`/`bytes` distintos | `INVALID_BOOTSTRAP` | `RECOVERY_REQUIRED`, cero escrituras |
| I6 | el commit del bootstrap ya escribió `M` | `U` + `M` presente | entrada nueva == `M_path` | rige §13.2/§18.5 | preflight normal (`TARGET`) |
| I7 | **después** del BEGIN, aparece la **propia `U`** (el coordinador) | `U` publicada + entrada `turno_pendiente.json` **de esta** unidad | excluida por **rol de protocolo** (R1-05-76bis) | testigo **OK** | continuar (no rompe el testigo) |
| I8 | residual `.{U}.{uuid}.tmp` de una publicación interrumpida | temporal no publicado | excluido (R1-05-76bis) | testigo **OK** | seguir; la limpieza es del protocolo (§18.1) |
| I9 | un tercero crea `entidades/<otro>.json` (nombre **no** de los cinco) con `[]` | `U` + entrada desconocida de `entidades/` | entrada nueva autoritativa **por presencia** (R1-05-61bis) | `INVALID_BOOTSTRAP` | `RECOVERY_REQUIRED`, cero escrituras |

### 18.11 Matriz J — reconciliación (nueva, Corrección 2)

> Sólo el **caso A** (evidencia de R1-05) es de R1-05; el **caso B** (legado) es `RECHAZADO`.

| # | corte | durable | qué se comprueba | clasificación | acción |
|---|---|---|---|---|---|
| J1 | unidad cerró su efecto pero `M` quedó por detrás; fronteras **demostrables** por pruebas de R1-05 | `U`/pruebas de la unidad | `pre-C` (todas las fronteras con prueba) | `RECONCILIADO` | una escritura de `M` por `turno.confirmar`; `evento_confirmado_id := commit_event.id` |
| J2 | `M` v1 **migrado** (fronteras `null`, caso B) | `M` con `null` sin prueba | `pre-C` falla ⇒ **legado** | `RECHAZADO(legado)` | `M` **sin cambios**; la admisión sigue `RECOVERY_REQUIRED`; es **R1-06** |
| J3 | segunda invocación sobre un `M` ya reconciliado | `M` sin `null` | idempotencia | `RECHAZADO(ya_reconciliado)` | cero escrituras |
| J4 | `E` con línea corrupta en la frontera a reconciliar | `M` con `null` + `E` inválido | validadores estrictos | `RECHAZADO` | `M` sin cambios |
| J5 | hay `U` presente (unidad abierta) | `U` | `pre-A` | `RECHAZADO(ya_hay_unidad)` **para la invocación de RECONCILIACIÓN LEGADA** | la `U` abierta **no** es un caso legado: se resuelve **por el ciclo K2 normal** (§9.11 → §16.5 R1-05-116), que **opera sobre esa misma `U`** y vuelve a `PREPARE`/COMMIT canónicos. **`reconciliar_unidad_existente(U)`** (caso A) **no** rechaza por haber `U`: es precisamente su entrada |
| J6 | la reconciliación de una `U` existente debe cerrar su COMMIT canónico | `M`+`E` | `M.evento_confirmado_id == tail(E)` tras el COMMIT; el `id` del evento es `uuid5(NAMESPACE_R1_05, f"{c}:{turno_tx_id}:commit")` y su `tipo` es el de **SU** clase de unidad | `RECONCILIADO` | **el mismo** commit canónico de la unidad; **cero** eventos propios de reconciliación (§16.5 R1-05-116) |

**Ninguna fila de A-J depende de reloj, `mtime`, «el más reciente», «reintentar y ver» o
re-ejecución de un efecto aplicado.**

**Recuento final (único; ninguna otra sección repite este número): A 10 + B 14 + C 9 + D 8 + E 9 + F 6 + G 9 + H 11 + I 9 + J 6 = 91 filas.**

> **R1-05-147 (propiedad de las matrices: mismo observable durable ⇒ UNA clasificación ⇒ UNA acción).**
> Toda fila con el mismo estado durable que otra ordena la **misma** acción; toda fila «no cubierto»
> ordena **bloquear**. La corrección 2 **no** añadió filas sin revisar las existentes: el recuento
> pasó de **66** a **91** porque se cubren estados que antes no tenían fila (serializador OPEN,
> ausencia de sesión, testigo antes/después del BEGIN, bytes por renderer, replay de eventos,
> `CONTROL_NUEVA` con dos sesiones, unidad sin subops, replay cross-campaña, reconciliación propia vs.
> legada). **El número no es el criterio; la cobertura y la consistencia sí.**

---

## 19. Guards

Cada guard se enuncia con su **blanco** (lo que exige) y su **negro** (lo que la violación debe
producir). Los guardas estructurales usan el patrón AST del escáner existente
(`tests/test_auditoria_rutas_mutacion.py`, reglas R1-R8; **toda sonda de auditoría va a `/tmp`**,
nunca dentro del árbol — lección N-8 de R1-02).

| id | guard | blanco | negro |
|---|---|---|---|
| **G-1** | **Ningún despacho con efecto potencial ocurre antes de que su INTENT esté durable en `U`.** | espía sobre `preparar_operacion_contenedora`/`preparar_operacion_efecto`/`preparar_suboperacion`/`preparar_transicion`/`preparar_transicion_create`: ninguna llamada a `ejecutar` de una tool con efecto precede a su INTENT | un test que despacha sin preparar ⇒ aserto falla |
| **G-2** | **Ninguna tool `INTERNAL` es alcanzable desde `/tool` ni desde el LLM.** | `dispatch_api("turno_confirmar", …, capacidad EXTERNAL)` ⇒ error y `ejecutar` **no** llamado (spy); `esquemas_disponibles` **no** la incluye | parametrizado por **cada** tool interna |
| **G-3** | **Toda transición dentro de una unidad recibe `event_id` planificado y durable antes del efecto.** | AST: ningún módulo de `herramientas/` llama al conmutador sin pasar por el adaptador; flujo: `_preparar` (`transicion.py:1160-1181`) nunca ve un `id` no presente en `U.suboperaciones` | renombrar/inyectar un camino directo ⇒ rojo |
| **G-4** | **La admisión usa el parser estricto, nunca el tolerante.** | AST: el módulo de admisión **no** referencia `_lineas_crudas`; `validar_eventos_estricto` es el único lector de `E` en esa ruta | un import de `_lineas_crudas` en el módulo de admisión ⇒ rojo |
| **G-5** | **La identidad de campaña de toda operación == `U.campaña_id`.** | aserción en el borde de despacho + FASE 0 | `campaña_id` divergente ⇒ `RECHAZO_IDENTIDAD` y **cero** escrituras en B |
| **G-6** | **`TARGET.escena_actual` = destino de la última subop `APPLIED` de escena por `subop_seq`** (nunca derivada del nº de inscripciones ni de `max(APPLIED)`). | los cinco casos de §13.3 + matriz H11 | A→B→C ⇒ C; A→B APPLIED + B→C NOT_APPLIED ⇒ B (la trailing no la cambia); `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED` |
| **G-7** | **Ningún reintento construye eventos ni ordinales: lee `U.commit_event` y `*_seq` de `U`.** | AST: el camino de reintento **no** contiene la llamada al constructor de eventos ni el asignador de ordinales | llamar a `crear_evento` en el camino de reintento ⇒ rojo |
| **G-8** | **`M` ausente ⇒ sólo `CONTROL_BOOTSTRAP`; nunca `NORMAL`/`TOOL`.** | storage vacío ⇒ la admisión devuelve `BOOTSTRAP_REQUERIDO` | un `procesar()` antes del bootstrap falla con **cero** escrituras |
| **G-9** | **El bootstrap no clasifica como nuevo un storage con historia.** | la guarda del predicado **no** puede enumerar sólo `E`/`N`/sesiones: debe referenciar el inventario de §12.3 como **constante única** | quitar `fichas/` del inventario ⇒ rojo |
| **G-10** | **Un solo validador de schema.** | existe **una** definición de la función de validación en `src/dm_agent/`; FASE 0 y dispatch usan la **misma** | segunda definición (aunque reducida) ⇒ rojo |
| **G-11** | **Ningún estado de dominio se escribe fuera del camino normativo.** | el camino directo `transiciones=None` está **prohibido** en el borde productivo (§19.6) | un módulo de `nucleo/` que construya un `AdaptadorTransicion` sin conmutador ⇒ rojo |
| **G-12** | **Ninguna petición inválida de FASE 0 produce escrituras.** | los nueve casos de §20.4 y los de §11.3 | cada caso: `U` ausente, `S` sin cambios, cero eventos, `M` sin cambios |
| **G-13** | **El commit no despacha en `TARGET`.** | `preflight_commit == TARGET` ⇒ **cero** llamadas a `ejecutar` de `turno.confirmar` (spy) y `E` sin crecer | despachar en `TARGET` ⇒ rojo |
| **G-14** | **`PREPARE` exige que TODOS los `EfectoPersistido` estén `APPLIED`; `CLASE-A` no pasa a `CLASE-B` con un efecto `INTENT`/`NOT_APPLIED`/`UNDECIDABLE`** (K5 §9.3 R1-05-154, §15.8). | `U` `CLASE-A` con un efecto (la `CREATE_BACKED` del bootstrap/`CONTROL_NUEVA`, una `APPEND_BACKED` de `S`/`N`, o una subop del lote) en `INTENT`/`NOT_APPLIED`/`UNDECIDABLE` ⇒ **no** se construye `TARGET`/`commit_event`: o se re-adjudica y se re-ejecuta el sobre, o se aborta la unidad entera; **no** hay commit parcial | construir el `TARGET` ⇒ rojo |
| **G-15** | **`U` se serializa discriminada: `null` no es «ausente».** | AST sobre el módulo dueño de `U`: el serializador del BEGIN **excluye** las tres claves `commit_event*` (no las escribe a `None`); el de preparación las escribe **las tres** | un `model_dump()` sin exclusión ⇒ `commit_event: null` en el `U` del BEGIN ⇒ rojo |
| **G-16** | **La admisión tiene un validador estricto por artefacto.** | existen y se usan `validar_eventos_estricto`, `validar_sesion_estricto` y `validar_narrativa_estricta`; la admisión **no** lee `E`/`S`/`N` por ningún otro camino | sustituir cualquiera por el lector tolerante ⇒ rojo |
| **G-17** | **El predecesor se decide por `U.prueba_manifest`.** | AST: el módulo del coordinador **no** re-deriva el predecesor de `M` con reglas propias (un solo lector: `comprobar_predecesor`); el BEGIN persiste `prueba_manifest` | un segundo camino que lea `M` para decidir «es el predecesor» ⇒ rojo |
| **G-18** | **Cobertura contigua: ningún byte/evento no explicado se confirma.** | espía sobre el COMMIT: con un evento ajeno apendado en `E`, el COMMIT **no** despacha y devuelve `INVALID` | confirmarlo ⇒ rojo |
| **G-19** | **Todo `APPEND_BACKED` `REPLAYABLE` tiene bytes canónicos.** | para cada `EfectoPersistido` `APPEND_BACKED` con `modo_replay == "REPLAYABLE"` de un `U` real (en `Operacion.efecto` o `Suboperacion.efecto`): `prueba.bytes_canonicos_hex` no vacío, `len(bytes) == bytes_len`, `sha256(bytes) == payload_sha256` | un `APPEND_BACKED` `REPLAYABLE` sin bytes ⇒ rojo; un `APPEND_BACKED` con `modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"` **declarado** (R1-05-104) NO debe tener `bytes_canonicos_hex` (tenerlo ⇒ rojo), con su test propio (C-36) |
| **G-20** | **La creación de sesión de `CONTROL_NUEVA` no tiene camino alternativo a `M`.** | AST: `sesion.activar` **no existe** en `src/dm_agent/`; el único escritor de `M` es `turno.confirmar` | una segunda tool que escriba `EstadoPartida` ⇒ rojo |
| **G-21** | **Una sola definición de la receta de contexto.** | existe **una** función `contexto_de_unidad` y **ningún** consumidor de contexto lee `S`/`N` sin pasar por ella | segunda receta (p. ej. `S[:frontera]` suelto en el agente) ⇒ rojo |
| **G-22** | **El gate EXTERNAL cubre los dos vocabularios.** | `dispatch_api("turno_confirmar", …)` **y** `dispatch("turno.confirmar", …)` con capacidad `EXTERNAL` ⇒ error y `ejecutar` no llamado | cubrir sólo uno ⇒ rojo |
| **G-23** | **`transicion_escena` sólo se produce por el camino de transición de escena.** | AST: `narrativa.registrar` **rechaza** el tipo `transicion_escena`; el **único** productor (`escena.transicionar`) inscribe la suboperación `APPEND_BACKED` de escena con `escena_destino_normalizada` (R1-05-146bis, §7.4 R1-05-153) | un camino que apenda `transicion_escena` sin suboperación ⇒ rojo |
| **G-24** | **Ningún replay escribe fuera de `U.campaña_id` ni en ruta no canónica.** | AST/flujo: el replay valida el binding completo (§7.2.3 R1-05-7ter) antes de abrir el fichero; rutas absolutas y `..` rechazadas | un replay que acepte campaña/ruta del llamador ⇒ rojo |
| **G-25** | **`exclude_none` recursivo prohibido en el serializador de `U`.** | AST: el módulo dueño de `U` **no** contiene `exclude_none=True`; el round-trip `modelo → JSON → modelo` de un `CLASE-A` con nullable a `null` **valida** e **iguala** el original | `exclude_none=True` ⇒ campos obligatorios desaparecidos ⇒ rojo (C-43) |
| **G-26** | **El testigo de clase A no se rompe a sí mismo.** | tras el BEGIN, la aparición de la **propia `U`** y de los `.tmp` de publicación **no** produce `ROTO` (R1-05-76bis); un fichero **productivo** nuevo **sí** | tratar la `U` propia como entrada nueva ⇒ rojo |
| **G-27** | **El universo de entidades es CERRADO y sale del árbol.** | el predicado clasifica como autoritativo todo nombre de `entidades/` distinto de los **cinco** reales (`memoria/entidades.py:37-41`), con `[]` o sin él | tratar `entidades/<otro>.json` con `[]` como vacío ⇒ rojo |
| **G-28** | **Los ordinales son contiguos, únicos, base 0, y no hay contador persistido.** | `validar_U` rechaza huecos, duplicados y mismatch de id derivado; `U` **no** contiene un campo contador de ordinales (R1-05-13bis, DV-1) | un `U` con `operation_seq = [0,2]`, `subop_id != "{tx}:{seq}"`, o un campo `*_next_seq` persistido ⇒ rojo |
| **G-29** | **Una sola autoridad por concepto (K1-K6).** | AST/grep: cada tema de §0.1 tiene **una** sección canónica; ninguna otra define una segunda máquina de ciclo de vida (§9.12) ni una segunda tabla de clasificación→acción (§9.3) | dos tablas de recuperación con acciones distintas para el mismo observable ⇒ rojo |
| **G-30** | **Las fronteras están atadas por identidad (K4).** | el `SessionFrontier` de la sesión predecesora **nunca** se usa para medir/cubrir la sesión objetivo; el `TARGET` de `CONTROL_NUEVA` toma el frontier de la **objetivo** | aplicar el offset del predecesor al stream objetivo ⇒ rojo (matriz C7/C9) |
| **G-31** | **La clase de una suboperación es la de su efecto real (K3).** | una suboperación `EVENT_BACKED` lleva `efecto.prueba = PruebaEvento`; una suboperación `APPEND_BACKED` (escena) lleva `efecto.prueba = PruebaAppend`; **nunca** se exige `PruebaEvento` a la de escena ni se inventa un `Evento` | forzar `prueba.eventos` en `escena.transicionar` o fabricar un evento ⇒ rojo |
| **G-32** | **La reconciliación no es circular (ST-7/DV-7).** | `reconciliar_unidad_existente` exige una `U` **existente**, **no** abre unidad nueva y **conserva** `tipo_unidad`/`turno_tx_id`; sin `U` ⇒ `RECHAZADO(sin_unidad)` | abrir un `CONTROL_CIERRE` para reconciliar o fabricar pruebas sin `U` ⇒ rojo |
| **G-33** | **No se persiste un contador de ordinales (DV-1).** | AST/esquema sobre el módulo dueño de `U`: **no** existe campo `*_next_seq`/`*_seq_max`; el ordinal se **deriva** de `len(lista)`; la inscripción y el ordinal se publican en **una** escritura atómica | un campo contador persistido o una segunda escritura de contador ⇒ rojo |
| **G-34** | **El sobre de replay vive en el modelo dueño, exactamente una vez, y su `modo_replay` es explícito (DV-3/DV-5/SF-3).** | AST/esquema: `replay_envelope` existe en `Operacion` o `Suboperacion` (no en ambos para el mismo efecto); el contenedor **no** replica el sobre ni la prueba de sus hijas; todo `EfectoPersistido` porta su `replay_envelope` (nunca `null`) con `modo_replay` del enum cerrado | un sobre duplicado padre/hijo, un efecto sin sobre, o un efecto sin `modo_replay` ⇒ rojo |
| **G-35** | **`validar_U` no define semántica propia (VALIDAR_U).** | revisión/AST: `validar_U` **no** decide el estado de recuperación, no abre/cierra unidad, no prepara el commit; cada regla cita su kernel (K1-K6) | una regla de `validar_U` que introduzca semántica ausente de K1-K6 ⇒ rojo |
| **G-36** | **Un efecto `NOT_APPLIED` no se replaya dos veces: la PRUEBA es el juez, el estado es su caché** (FD-4). | simular el corte «replay produce el efecto → `SIGKILL` antes del `fsync` de la re-adjudicación»: al reiniciar, `RECUPERAR_UNIDAD` **re-adjudica** primero la prueba (que ya muestra el efecto) ⇒ `APPLIED` y **cero** segundas escrituras de bytes; contador de apéndices/dedupe de `event_id` sin cambio | un segundo replay (doble entrada en `S`/`N`, o `size > offset_final_esperado` sin clase) ⇒ rojo |
| **G-37** | **No existe un efecto ni un commit propios de la reconciliación; toda mutación de `S`/`N` tiene por ORIGEN un replay exacto de un efecto original** (FD-6/SE-7/SF-4). | AST/grep sobre `src/dm_agent/`: **cero** ocurrencias de `estado_reconciliado`; la reconciliación **no** llama a un constructor de eventos propio: usa el `commit_event` canónico de la unidad (mismo `id` derivado, `tipo` de su clase de unidad). **RECONCILIATION-OWNED WRITES: 0** — sin nuevo append narrativo/sesión, sin evento de recovery, sin payload de recovery, sin segundo camino de commit — PERO **puede invocar el replay exacto de un efecto original** (§9.3 paso 5, §16.5 R1-05-166); si **ese** efecto era `APPEND_BACKED` sobre `S`/`N`, **ese** replay puede escribir `S`/`N`. `reconciliar_unidad_existente` **no** aparece como tipo de `EfectoPersistido` ni como `nombre` de operación | el guard/test **distingue el ORIGEN DE LA MUTACIÓN**, no «ningún write durante reconciliation»: un write cuyo origen sea un efecto original replayado ⇒ verde; cualquier write **propio** de la recuperación (append narrativo/sesión nuevo, evento `estado_reconciliado`, payload de recovery, segundo commit) ⇒ rojo; un `commit_event` con `id`/`tipo`/payload distintos por venir de recuperación ⇒ rojo |
| **G-38** | **Una `Operacion` contenedora no porta prueba; una `Suboperacion` siempre porta `efecto` completo; y el productor deriva la identidad ANTES de sellar el sobre** (FD-2/FD-1/SD-1/SD-2/SF-1). | AST/esquema: el campo de efecto de `Operacion` es **nullable** y una operación con `efecto=None` **valida** sin prueba; `Suboperacion.efecto` es obligatorio y **completo** (clase, estado, prueba, sobre); `clase` ⇔ tipo de prueba (rechaza `EVENT`+`PruebaAppend`, `APPEND`+`PruebaCreate`, `CREATE`+`PruebaEvento`, dos pruebas, cero prueba, dos dueños); **ninguna** regla hace depender la legalidad de la hija de la clase del padre; **ningún** `estado` fuera del enum productivo (el literal legado `"APPEND"` incluido) y **ningún** campo de prueba espejo (`U.prueba_create` **no existe**); una subop `CREATE_BACKED` con `efecto.prueba = PruebaCreate` y el **productor** `preparar_suboperacion(op_id, *, clase, …, datos_replay, …)` (o sus azúcares `preparar_transicion`/`preparar_transicion_create`) existiendo y **derivando `subop_id` en memoria antes de sellar el sobre**; la firma **no** exige al llamador un `EfectoPersistido` ya sellado con su identidad | exigir prueba a una contenedora, admitir `CREATE_BACKED` sin campo de prueba, escribir un espejo de la prueba en `U`, o rechazar un `APPEND_BACKED` en subop por tener padre contenedor puro ⇒ rojo; una firma de productor que reciba un `EfectoPersistido` **ya completo con su `identidad`** (ciclo SF-1), o `subop.id != efecto.replay_envelope.identidad` en un `U` producido canónicamente ⇒ rojo |
| **G-39** | **La frontera objetivo tiene dueño serializado y se publica antes del `TARGET`** (SD-4/SE-4/SF-2). | AST/esquema: `U` tiene `sesion_predecesora_frontier` y `sesion_objetivo_frontier`; `validar_U` los lee de ahí (no de `fronteras_iniciales`); en **`CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`** tras `CREATE_BACKED` `APPLIED`, `sesion_objetivo_frontier.session_id == sesion_objetivo_id` y `.byte_offset == longitud_fisica(S2)` (**la frontera física ACTUAL**, que **no** se compara universalmente con la longitud de la cabecera y que puede superarla tras efectos legítimos), **antes** de la creación es `null`, y la publicación de `APPLIED` **y** la frontera es **una sola escritura atómica** (§9.9 R1-05-165); el `TARGET` de `CONTROL_NUEVA` toma **ese** `byte_offset`. En **`NORMAL`/`TOOL`/`CONTROL_CIERRE`** la frontera objetivo **nace igual** a la del predecesor (mismo stream) con la frontera **medida** del predecesor (`> header length` es legal) y **nunca** es `null` | rellenar la frontera objetivo con el offset de un stream distinto, exigirla en `OPEN` pre-creación de una rotación, publicar `APPLIED` y la frontera en **dos** escrituras, dejar `null` la frontera objetivo de una unidad sin rotación ⇒ rojo (matriz C7/C9, §10.2 paso 6-bis); **exigir `byte_offset == len(cabecera)` de forma universal** (rechazar un `NORMAL` con `F > header length`, o congelar el target de `CONTROL_NUEVA` en la cabecera) ⇒ rojo (SF-2) |
| **G-40** | **La recuperación RE-ADJUDICA antes de replayar** (SD-5). | flujo/espía: con `U` diciendo `estado == "NOT_APPLIED"` y el efecto **ya presente** en disco, el arranque **no** ejecuta el `replay_envelope` (cero segundas escrituras) y persiste `APPLIED`; con la prueba aún ausente, ejecuta **una** vez y re-adjudica | invertir el orden (replay sin re-adjudicar) ⇒ doble apéndice en `S`/`N` ⇒ rojo (C-69) |
| **G-41** | **El aborto limpio no depende de política externa y no compite con el replay** (SD-7/SE-6). | revisión/grep sobre el cuerpo normativo: **cero** ocurrencias de la condición «la política lo permite» y **cero** de «preferencia» entre reanudar y abortar en la definición de `aborto_limpio_permitido(U)`; el predicado es una conjunción de observables con un **set cerrado de tipos** y la cláusula (3-bis) `replayable`, **observable por el discriminante durable** `replay_envelope.modo_replay` (§9.3, §7.2.3 R1-05-149) — **no** por la ausencia del sobre; el mismo disco ⇒ una sola acción (C-72) | una condición no observable (política, config, flag de runtime) en el predicado, un predicado que exija «cero efectos inscritos» en vez de la clase estrecha del residuo declarado, o texto que ofrezca «reanudar **o** abortar» para el mismo disco ⇒ rojo |

> **R1-05-121.** Los guards **derivan universos** cuando es posible, en vez de listas manuales:
> G-2 parametriza **por cada** tool con `capacidad == "INTERNAL"` (el universo sale del registro);
> G-10 compara el **número de definiciones** de la función de validación; G-9 exige que el inventario
> sea **una** constante; G-27 compara con los **cinco** nombres reales de entidades (`memoria/entidades.py:37-41`).
> Una lista manual que pueda divergir del universo es exactamente el patrón que G-2/G-9/G-10/G-27
> existen para impedir.

### 19.6 El camino directo (`transiciones=None`) — cierre en producción

`nucleo/mutaciones.py:16-24` documenta `transiciones=None` como **estado soportado** («decenas de
fixtures construyen `GestorEstado` y tools sueltas sin levantar un bucle, y escribir una campaña no
puede depender de que exista un conmutador»). La ruta directa aplica «el mismo contrato … pero sin
`transicion_pendiente.json`»: escribe estado y apenda con dedupe, **sin** pendiente.

> **R1-05-122.** Ese camino **se declara fuera del protocolo de R1-05** y se **prohíbe en el borde
> productivo**. Es la única vía por la que hoy se puede escribir estado sin `U` (I-1), y por tanto
> rompería la admisión.

**Forma del cierre (mínima, sin limpieza general):**

1. **Guard G-11 por AST**: sólo `nucleo/bucle.py` (y `cli.py` a través de él) construye el borde; los
   módulos de `nucleo/` que construyen adaptadores **deben** cablear el conmutador. `bucle.py:246-251`
   ya lo hace: `transiciones_de_bucle(...)` se construye **una vez** y se reparte.
2. **La vía directa sigue existiendo** para fixtures y montaje de escenario (no se borra: decenas de
   tests dependen de ella y borrarla rompería el contrato de §17.1 de R0-04). Lo que se prohíbe es
   **alcanzarla desde el borde de producción**, no su existencia.
3. **Test de conducta**: la suite verifica que el `SesionInteractiva` de producción (y los tres
   puntos de entrada externos) opera con `U` presente durante una operación con efecto.

> **Justificación de por qué es menos que una limpieza general.** El camino directo no puede
> escribir `M` (no lo escribe ninguna tool), así que no fabrica un manifest falso; lo que fabrica es
> estado de dominio **sin** frontera, que el predicado de §12.3 detecta como **clase B** y convierte
> en `BOOTSTRAP_DELEGADO_A_R1_06`. El daño está **acotado y denunciado**, no silencioso.

### 19.7 Primitiva de metacorrección (heredada de R1-03)

> **R1-05-123.** Existe **una** primitiva de reparación de metadata con la forma:
> `backup ANTES de mutar → verificar el backup → retirar/reemplazar según contrato`. R1-06 la
> **consume** durante su recuperación y su migración. R1-05 **no** la usa para migrar storage real
> (§16.4); la usa el migrador `001` sobre **su** copia, con el mismo contrato.

La forma exacta (¿función libre, método de `GestorEstado`, módulo propio?) la decide el PLAN. Lo que
no es negociable: **el backup precede a toda mutación** y **se verifica antes de retirar**.

---

## 20. API y superficies

### 20.1 Módulos y ownership

| artefacto | dueño | escritor | auditoría |
|---|---|---|---|
| `storage/campañas/<c>/turno_pendiente.json` | el coordinador de unidad (módulo nuevo) | el coordinador, por las primitivas de `io.py` | **fila nueva**: la ruta entra en el inventario de escritores sin evento con su permiso por fichero, espejo de `_ESCRITORES_SIN_EVENTO` (`tests/test_auditoria_rutas_mutacion.py:573-600`) |
| `storage/campañas/<c>/estado_partida.json` | `GestorEstado` | `turno.confirmar` (tool `INTERNAL`) → `GestorTransiciones.guardar_estado` (`transicion.py:371-444`) → `escribir_estado_partida_por_texto` (`gestor.py:296`) | ya está en `ESCRITORES_AUTORIZADOS` (`tests/test_auditoria_rutas_mutacion.py:2486-2491`: `{"fichas","combates","entidades","estado_partida"}`) |
| `storage/campañas/<c>/eventos.jsonl` | `RegistroEventosEstado` | conmutador / `afirmar_evento` | ya auditado |
| `storage/sesiones/*.jsonl` | `Sesion` | `_append` (endurecido con `fsync`) | ya auditado |
| `storage/campañas/<c>/narrativa/*` | `GestorMemoriaNarrativa` | `registrar_entrada` (endurecido) | ya auditado |
| `storage/campañas/<c>/narrativa/bitacora.md` | `GestorMemoriaNarrativa` | `registrar_entrada` | ya auditado |

### 20.2 El escritor normativo `turno.confirmar`

> **R1-05-124.** El coordinador **construye el `TARGET` en memoria** y llama **programáticamente** a
> una tool **registrada** del conmutador, `turno.confirmar`, por la vía normal del registro. **El
> coordinador NO escribe `M` directamente.** `EstadoPartida` la escribe el **conmutador**
> (`GestorTransiciones.guardar_estado` → `GestorEstado.escribir_estado_partida_por_texto`),
> exactamente como lo hace una tool mutante con una ficha.

Por qué esto **satisface** `AGENTS.md §8` («ninguna ruta de código no-tool puede modificar
`EstadoPartida`… a través de una tool con validación») y **no** lo enmienda:

1. `§8` pide «a través de una **tool** con validación»; no pide «a través del LLM» ni «como
   consecuencia de una decisión del modelo». `turno.confirmar` es una `Herramienta` del registro:
   tiene `nombre`, `descripcion`, `schema`, `requiere`, `modifica` y `ejecutar` (`base.py:29-38`),
   pasa por `disponible`/`ejecutar` (`registro.py:113-118`) y su validación es la del esquema
   pydantic del `TARGET` más el *round-trip* de `_validar` (`transicion.py:1144-1158`).
2. El llamador **programático** no es una excepción nueva: `bucle.py:554`, `:668` y `:811` ya son
   llamadores **no-LLM** (comandos del operador). Y hay precedente de tool de motor no expuesta al
   modelo: `TOOLS_CONDICIONES` (`seleccion_tools.py:180`) y su exclusión en `agente.py:304-316`.
3. La llamada es **automática desde Python**: `turno.confirmar` entra en la capacidad `INTERNAL` y
   **no** aparece en `esquemas_disponibles`. Un modelo que la alucinara no la tendría en el esquema;
   y un operador **no puede** invocarla por `/tool`: el gate `EXTERNAL` del registro la rechaza
   (`HerramientaNoAccesible`) **antes** del `BEGIN` y **antes** de `ejecutar`, con cero escrituras
   (§11.4 R1-05-52/R1-05-53). **No** existe la rama «entra y cae en `TARGET`»: no entrar es la
   propiedad que G-2 mide, y es la única que garantiza que un operador no fabrique un turno.

**Firma conceptual (la forma exacta la decide el PLAN, §20.5 RR-2):**

```
turno.confirmar(campaña_id, *, target: dict, eventos: list[Evento], tipo_unidad: str,
                turno_tx_id: str) -> ResultadoHerramienta
```

Delega en `GestorTransiciones.guardar_estado` con ≥1 evento (obligatorio,
`transicion.py:1160-1181`). El `TARGET` se serializa con el mismo criterio que valida el conmutador
(«el texto se serializa **una vez** y se valida tal cual», `transicion.py:404-412`), para que la
huella del pendiente corresponda a los bytes escritos.

> **R1-05-125 (`sesion.activar` NO existe).** La activación de sesión de `CONTROL_NUEVA` es un
> **efecto de la unidad** (`CREATE_BACKED`, §9.9 paso 4) y su consecuencia en `M` la materializa la
> **única** llamada a `turno.confirmar` (§13.1.2 R1-05-36). La única tool `INTERNAL` de R1-05 es
> `turno.confirmar`; **no** se crea una toolset nueva ni una skill nueva. `/tool turno_confirmar` ⇒
> `HerramientaNoAccesible` **antes** de `BEGIN` y **antes** de `ejecutar`, cero escrituras
> (§11.4 R1-05-52/R1-05-53); **no** existe la rama «entra y cae en `TARGET`».

### 20.3 El contexto transaccional en `ctx`

Hoy `ctx=None` en los despachos (`agente.py:270`, `bucle.py:668`, y los comandos cómodos
`bucle.py:554`, `:811`). Las tools **reciben** `ctx` en `disponible(ctx)` (`base.py:36`) y
`ejecutar(ctx, **args)` (`base.py:38`), y `dispatch` ya lo pasa (`registro.py:113-118`).

> **R1-05-126.** El contexto transaccional viaja en el parámetro `ctx` que **ya existe**:
> `ctx.tx -> ContextoUnidad | None`. **No** hay estado global mutable; **no** hay cambio de firma de
> las tools; hay **un** objeto por unidad, instanciado por el borde y compartido (el mismo criterio
> que `bucle.py:238-246` documenta para el conmutador: dos objetos distintos escribirían pendientes
> que el otro no recupera).

**API del contexto (conceptual; firma exacta al PLAN, §20.5 RR-3):**

```
ctx.tx.preparar_operacion_contenedora(nombre, artefactos) -> op_id          # efecto = None
ctx.tx.preparar_operacion_efecto(nombre, *, clase, datos_prueba, datos_replay,
                                 artefactos) -> op_id   # OP DUEÑA DE UN EFECTO: identidad = op_id
ctx.tx.preparar_suboperacion(op_id, *, clase, nombre, eventos=None, prueba=None, datos_replay,
                             artefactos, escena_origen=None,
                             escena_destino_normalizada=None) -> subop_id   # PRODUCTOR NORMATIVO
                                                                 # (§7.4 R1-05-159bis): deriva
                                                                 # subop_id EN MEMORIA y sella el
                                                                 # sobre con ESA identidad (SF-1)
ctx.tx.preparar_transicion(op_id, *, nombre, eventos: Sequence[Evento], artefactos,
                           datos_replay, escena_origen=None,
                           escena_destino_normalizada=None) -> subop_id   # azúcar de EVENT_BACKED
ctx.tx.preparar_transicion_create(op_id, *, nombre, prueba: PruebaCreate, artefactos,
                                  datos_replay) -> subop_id              # azúcar de CREATE_BACKED
ctx.tx.campaña_id -> str
ctx.tx.turno_tx_id -> str
ctx.tx.sesion_predecesora_id -> str | None
ctx.tx.sesion_objetivo_id -> str | None
ctx.tx.sesion_predecesora_frontier -> SessionFrontier | None
ctx.tx.sesion_objetivo_frontier -> SessionFrontier | None
ctx.tx.marcar(identidad, estado) -> None
```

> **R1-05-159bis.1 (SF-1 — la API **no** exige al llamador sellar la identidad).** Ninguna firma de
> los productores recibe un `EfectoPersistido` **completo con su identidad**: el `op_id` ya existe
> (lo crea el constructor de operación) y el `subop_id` lo **deriva el productor** (`len(U.suboperaciones)`)
> **antes** de sellar el sobre. El llamador aporta **clase**, **datos de prueba** y **datos de replay**;
> el productor asigna identidad → sella el sobre con ella → construye el `EfectoPersistido` →
> construye la subop → **publica `U` atómicamente** → devuelve `subop_id`. Se **elimina** la exigencia
> anterior «el caller debe entregar el `EfectoPersistido` ya completamente sellado» cuando ello exige
> conocer una identidad no asignada. Invariante: `subop.id == subop.efecto.replay_envelope.identidad`
> (§7.4 R1-05-159bis).
>
> **R1-05-163 (`preparar_operacion(clase, nombre, prueba, artefactos)` queda **retirada**: una
> operación **contenedora pura** no exige prueba — FD-2).** La firma anterior **obligaba** a pasar
> una `prueba`, lo que hacía **inconstruible** el caso «todos los efectos viven en suboperaciones»:
> pasar prueba duplicaba ownership y omitirla no tenía API. Se sustituye por **dos** constructores,
> uno por forma de `Operacion` (§7.3.2), y la firma exacta la fija el PLAN (§20.5 RR-3/RR-15):
>
> | constructor | forma que crea | exige |
> |---|---|---|
> | `preparar_operacion_contenedora(nombre, artefactos)` | contenedora pura (`efecto: null`) | **nada de efecto**: ni clase, ni estado, ni prueba, ni sobre. Es el caso del adaptador de §15.7 |
> | `preparar_operacion_efecto(nombre, efecto, artefactos)` | dueña de **un** efecto | el `EfectoPersistido` **completo** de su clase (clase, estado `INTENT`, prueba, sobre si es re-despachable) |
>
> **Prohibido:** una firma que demande `prueba` a una operación contenedora; un valor por defecto
> «prueba ficticia»; y un constructor único que infiera la clase y fabrique un efecto vacío. El
> nombre privado del helper es de cohesión; la **semántica** de las dos formas no se negocia.
>
> **R1-05-127 (`op_id` es **parámetro obligatorio** de los productores de suboperación).** Toda
> `Suboperacion` exige `op_padre` (§7.4), y la redacción anterior de esta API **no** daba ninguna forma de
> obtenerlo: `preparar_transicion(clase, nombre, eventos, artefactos)` no tenía ni `op_padre` ni
> handle de operación, así que `op_padre` era **inconstruible** (SF-11). Se fija:
>
> 1. **`op_id` obligatorio** como primer parámetro posicional de `preparar_suboperacion` y de sus
>    azúcares `preparar_transicion`/`preparar_transicion_create`. Es el `op_id` devuelto por el
>    constructor de operación, o el de la operación en curso cuando la tool ya la tiene.
> 2. **Una operación por adaptador y por lote** (§15.7 R1-05-160): el adaptador abre **su**
>    operación **contenedora** con `preparar_operacion_contenedora(...)` (que devuelve `op_id`) y la
>    **reutiliza** para las N suboperaciones de ese lote. **Nunca** se usa un `op_id` «actual»
>    implícito ni un global: el handle es explícito, y por eso dos adaptadores de la misma unidad no
>    pueden pisarse.
> 3. **Validación**: si `op_id` no existe en `U.operaciones` ⇒ `INVALID` (§7.2.2 R1-05-14), **antes**
>    de escribir. Un `op_padre` huérfano no se tolera en el camino productivo.
> 4. **`escena_origen` / `escena_destino_normalizada`** son parámetros explícitos: los fija la tool
>    que conoce el destino (`escena.py:453,517`, ya normalizado por `normalizar_destino`) y se
>    persisten **antes** del efecto (§13.3). **Prohibido** que el coordinador los derive leyendo `N`.
>
> **Alternativa considerada y descartada:** un `ctx.tx.operacion_actual` mutable. Descartada por la
> misma razón que el estado global (§9.6.1): dos suboperaciones del mismo `ctx` en secuencia
> quedarían acopladas por un puntero mutable, y un error de orden no sería detectable.

Secuencia **obligatoria** de `preparar_suboperacion` (idéntica para sus azúcares por clase; orden
único SF-1 ≡ §7.4 R1-05-159bis):

```
1. validar op_id ∈ U.operaciones   # o INVALID; NADA se escribe todavía
2. subop_seq := len(U.suboperaciones)    # próximo ordinal LIBRE = nº de inscripciones (§7.2.2 R1-05-13bis)
   subop_id := f"{tx.turno_tx_id}:{subop_seq}"        # identidad DERIVADA EN MEMORIA (SF-1)
3. sellar el `replay_envelope` USANDO `identidad := subop_id`   # el ciclo SF-1 se rompe aquí
4. construir la `prueba` de la `clase` (PruebaEvento/PruebaAppend/PruebaCreate)
5. construir el `EfectoPersistido` COMPLETO: {clase, estado: "INTENT", prueba, replay_envelope,
   artefactos, escena_origen, escena_destino_normalizada}
6. append a U.suboperaciones: {subop_id, subop_seq, op_padre: op_id, nombre, efecto}
      # K1 §7.3.1/§15.7 R1-05-160: la subop se inscribe COMPLETA (INTENT + prueba de su clase +
      # sobre sellado con ESA identidad) en UNA escritura, ANTES de ejecutar el efecto y, en el
      # lote, ANTES de entregarlo al conmutador (SD-3). `EVENT_BACKED` ⇒ `PruebaEvento`;
      # `APPEND_BACKED` ⇒ `PruebaAppend`; `CREATE_BACKED` ⇒ `PruebaCreate` (SE-2).
      # NO existe un campo `prueba` paralelo (ni `U.prueba_create`), ni un instante con la prueba
      # sin publicar. El portador del efecto es ESTE nivel (la suboperación) para su propio efecto;
      # el contenedor NO duplica evidencia (§7.3 R1-05-14ter) y su `efecto: null` es legal (SD-2).
7. actualizar_pending_atomico_durable(U)   # UNA sola escritura atómica: DURABLE antes de retornar (DV-1)
8. devolver subop_id
```

> La tool entonces ejecuta el conmutador con **esos** `Evento` (con esos `id`): el `event_id` que el
> conmutador apenda es **el que el contexto planificó y persistió**, y la subop del lote (con su
> prueba de clase y su sobre) se publica **antes** de entregar el lote al conmutador (§15.7
> R1-05-160 paso 8-9). Para un efecto `APPEND_BACKED` (la escena es de suboperación) la prueba incluye
> **los bytes canónicos** (R1-05-15, §7.3): el efecto queda replayable antes de escribirse. El azúcar
> `preparar_transicion_create(op_id, …, prueba, datos_replay)` (§7.4 R1-05-159bis) hace lo
> mismo para una suboperación `CREATE_BACKED`.

### 20.4 FASE 0 y el validador de schema — decisión cerrada

**El inventario real, medido por AST sobre `src/dm_agent/herramientas/*.py`** (recuento de claves de
JSON Schema en los dicts de los módulos de tools):

| keyword | ocurrencias | ¿en alcance? |
|---|---|---|
| `type` | **290** | **sí** (`object`/`string`/`integer`/`number`/`boolean`/`array`) |
| `description` | **68** | no valida: anotación |
| `properties` | **53** | **sí**: descendencia recursiva |
| `required` | **53** | **sí**: cada nombre debe estar **presente** |
| `additionalProperties` | **51** | **sí**, sólo como `false` |
| `default` | **17** | no valida: informativo; el validador **no** inyecta defaults |
| `enum` | **16** | **sí**: comparación por valor JSON |
| `minimum` | **12** | **sí**: cota inclusiva sobre números |
| `maximum` | **7** | **sí**: cota inclusiva sobre números |
| `items` | **6** | **sí**: cada elemento satisface el sub-schema |
| `minItems` `maxItems` `minLength` `maxLength` `pattern` `anyOf` `oneOf` `allOf` `const` `uniqueItems` `multipleOf` `not` `format` | **0** | no se implementan; **si aparecen**, ver R1-05-128 |

Las estructuras anidadas reales existen y llegan a **profundidad 3**:

- `combate.py:465` → `"enemigos": {"type":"array","items": _SCHEMA_ENEMIGO}`, donde `_SCHEMA_ENEMIGO`
  (`combate.py:105-109`) es un schema completo (`type: object`, `properties: _PROPS_ENEMIGO`
  (`:87-104`, con `minimum`×3, `enum`×1, `items` de strings), `required`, `additionalProperties: false`);
- `combate.py:789-796` → **array de objetos inline** con `properties` + `required` +
  `additionalProperties` y `minimum`/`maximum` **dentro** del item;
- `combate.py:781-787` → **objeto anidado** (`personaje`) con `properties` + `required` +
  `additionalProperties` y `minimum`/`maximum` dentro.

> **R1-05-129 (fuente única).** La validación de argumentos usa **`h.schema`** de la propia
> herramienta, resuelta por el **mismo** registro (`nombre_api_a_interno` → `obtener`,
> `registro.py:97-107,111`). **No** se duplican reglas de campos requeridos o tipos en ningún otro
> sitio.

> **R1-05-128 (cobertura completa del dialecto real).** El validador implementa la semántica
> **completa** de los nueve keywords de la tabla, **recursivamente**. Detalles exigidos:
> `integer` **no** admite `bool` ni un `float` con parte fraccionaria; `number` admite `int`;
> `enum` compara por valor JSON; `minimum`/`maximum` sólo se aplican a números;
> `additionalProperties` sólo se admite como `false`; `items` sólo como **sub-schema único** (no hay
> `prefixItems`/tuplas en el árbol). Y:
>
> **R1-05-130 (fail-closed ante keyword desconocido).** Si un `h.schema` contiene un keyword **no
> soportado**, el validador **falla cerrado** con un error de **configuración** (no de argumentos):
> nunca validación parcial silenciosa. Un keyword nuevo en el árbol obliga a implementarlo (o a no
> introducirlo); **no** puede quedar «validado a medias».

> **R1-05-131 (equivalencia de veredicto — la propiedad que cierra el defecto).** Si el despacho puede
> rechazar una petición `P` **puramente** porque viola `h.schema`, esa misma petición **debe** ser
> rechazada en FASE 0, **antes** del BEGIN. Es una **equivalencia**, no una contención de
> subconjunto: no puede existir ningún keyword de `h.schema` cuya violación sólo se detecte después
> del BEGIN.

> **R1-05-145 (un solo validador autoritativo).** Existe **una** función:
>
> ```
> validar_argumentos_herramienta(h: Herramienta, args: dict[str, Any]) -> ResultadoValidacion
>     # OK | ERROR(motivo, ruta)   ; ruta = "enemigos[2].hp_max"
> ```
>
> La usan **los dos** puntos: FASE 0 (antes de `admitir_unidad`/`begin_unidad`) y el **dispatch**
> (`registro.py:113-120`) como defensa en profundidad, sobre el **mismo** objeto `h`. **Prohibido**:
> un validador reducido pre-BEGIN más un validador completo post-BEGIN — esa duplicación **es** el
> defecto. El validador es **puro**: no lee disco, no consulta `ctx`, no usa reloj, no muta `args`, no
> inyecta `default`.

> **R1-05-132 (decisión de implementación: validador interno, sin dependencia nueva).** Se implementa
> un validador **interno** del dialecto real (opción C de la evaluación de diseño, adjudicada aquí).
>
> **Motivo, y es el que manda `AGENTS.md §12`** («antes de añadir una dep: ¿la necesito **ya** para
> una fase actual? ¿existe alternativa razonable en stdlib/ya instalado?»): el conjunto real son
> **nueve** keywords con semántica **simple y local**; `additionalProperties` aparece **sólo** como
> `false`; `items` **sólo** como sub-schema único; **no** hay `$ref`, `allOf`, `oneOf`, `anyOf`,
> `pattern` ni formatos. `jsonschema` no está instalado ni es dependencia
> (`pyproject.toml:22-27`; `find_spec("jsonschema") is None`). Añadirlo traería `referencing` y
> `rpds-py` transitivas para usar una fracción pequeña del dialecto.
>
> **Y se decide explícitamente por qué NO pydantic:** `pydantic` **sí** está (`pyproject.toml:26`)
> pero **no** es un validador de JSON Schema genérico: `model_validate_json` valida **modelos
> pydantic**, no un `h.schema` (dict) arbitrario. Usarlo exigiría **traducir** cada `h.schema` a un
> modelo, y la traducción **perdería** `additionalProperties`, `enum` y las cotas ⇒ violaría
> R1-05-131. **Descartado.**
>
> **Deja de existir la opción de dos validadores divergentes**: hay uno, autoritativo, interno, con
> R1-05-130 (fail-closed ante keyword desconocido) como red de seguridad si el dialecto crece. Si el
> PLAN encontrara un caso real que el validador interno no cubre sin ambigüedad, la revisión de la
> SPEC debe aprobar la dependencia **con su justificación en una línea** al commitear; **hoy no hay
> tal caso** (inventario medido: 0 ocurrencias de los keywords no soportados).

**Punto de aplicación, uno para los dos entrypoints externos:**

- `/tool` → `ejecutar_tool_manual` (`bucle.py:685-692`) → `_dispatch_y_formatear` (`bucle.py:653`);
- tools del LLM → `AgenteDM._ejecutar_tool_call` (`agente.py:261-270`).

Ambos resuelven por el **mismo** registro **antes** de despachar (`bucle.py:663`, `agente.py:266`):
la resolución ya está en el punto correcto y es el mismo registro donde vive `h.schema`.

**Nueve casos de cero escrituras** (rechazados **antes** del BEGIN; cada uno con su aserto de
ausencia):

| # | violación | ejemplo | detección |
|---|---|---|---|
| 1 | `required` faltante | `/tool ficha_leer {"campaña_id":"A"}` (falta `personaje_id`, `ficha.py:105`) | `required` |
| 2 | propiedad adicional prohibida | `/tool ficha_leer {"campaña_id":"A","personaje_id":"p","x":1}` (`additionalProperties:false`, `ficha.py:106`) | `additionalProperties` |
| 3 | `type` erróneo | `/tool ficha_leer {"campaña_id":"A","personaje_id":7}` (`ficha.py:102`) | `type` |
| 4 | `enum` inválido | `/tool dados_tirar {"expresion":"1d20","modo":"otro"}` (`dados.py:133-135`) | `enum` |
| 5 | `minimum` violado | `/tool resumen_entradas {"campaña_id":"A","limite":0}` (`resumen.py:40`) | `minimum` |
| 6 | `maximum` violado | `/tool entidad_guardar_pnj {…,"importancia":9}` (`entidades.py:49`, `min 1 max 5`) | `maximum` |
| 7 | item inválido dentro de array | `/tool combate_iniciar {…,"enemigos":[{"id":"g","nombre":"G","hp_max":0,…}]}` (`combate.py:93`, `:465`) | `items` recursivo |
| 8 | propiedad inválida dentro de objeto anidado | `/tool combate_iniciativa {…,"personaje":{"id":"p","mod_destreza":99}}` (`combate.py:781-787`) | recursión |
| 9 | `required` dentro de un item / `items` de strings | `combate.py:789-796`; `combate.py:102` | recursión |

**Aserto común a los nueve:** no existe `turno_pendiente.json`; `S` sin cambios de longitud; **cero**
eventos apendados; `M` sin cambios; ningún artefacto de dominio tocado.

### 20.5 Riesgos residuales de API (los sella el PLAN)

| id | decisión de forma pendiente | por qué no la fija la SPEC |
|---|---|---|
| **RR-1** | forma exacta de la creación estricta de sesión (`crear_sesion_estricta(...)` frente a un parámetro `estricto=` sobre `crear`) | la **semántica** está fijada (§12.6 R1-05-65); la firma es de cohesión. `crear_sesion_estricta` **no existe** hoy (0 ocurrencias en `src/`+`tests/`) |
| **RR-2** | firma exacta de `turno.confirmar` y del `ContextoUnidad`; punto exacto donde el borde lo construye | RR-D15-1/RR-D16-1/RR-D17-1/RR-D18-2/RR-D19-2/RR-D20-2, todos SPEC-level y aquí asignados al PLAN |
| **RR-3** | envolver los 5-6 puntos de retorno de `responder` (`agente.py:326+`) en BEGIN/COMMIT | RR-D15-2; se resuelve con **un** helper y aserto por espía |
| **RR-4** | el punto exacto donde se retira o inyecta `campaña_id` del esquema, por familia de tools | RR-D16-4/RR-D17-1; **la autoridad está fijada** por la matriz por familia de §11.2 R1-05-47 (el PLAN **no** la elige); sólo la **forma** es de cohesión |
| **RR-5** | función libre vs. método del registro para el validador | la semántica está fijada (§20.4); la forma es de cohesión |
| **RR-6** | ¿se `fsync`ea también el directorio de `E`/`S`/`N`? | declarado best-effort (§17.3); ampliarlo es una línea por escritor si el review lo exige |
| **RR-7** | el endurecimiento de `_preparar` para el `id` idéntico preasignado puede afectar tests que hoy dependen del dedupe idéntico en `guardar_estado` | la SPEC sostiene que `test_registrar_no_duplicatea_por_id_aunque_se_llame_dos_veces` sale antes por `contiene_id` (`transicion.py:847-855`) y **sigue verde**; el PLAN lo re-verifica |
| **RR-8** (nueva) | forma exacta de la **omisión discriminada** de las tres claves `commit_event*` (`model_dump(exclude=…)` frente a un modelo `CLASE-A`/`CLASE-B` con dos clases pydantic) | la **semántica** está fijada (§7.2.1 R1-05-4/R1-05-12, G-15); la forma es de cohesión. Lo **no** negociable: el BEGIN no puede escribir `null` |
| **RR-9** (nueva) | forma de `PruebaAppend` (`bytes_canonicos_hex` como `str` hex frente a `bytes` base64) y punto exacto donde se serializa la ventana | la semántica está fijada (§15.3/§15.3.1); el **contenido** (los bytes exactos y su `sha256`) es normativo |
| **RR-10** (nueva) | forma de la prueba del inventario del testigo (`{ruta, bytes, sha256_cabecera}` frente a huella única por directorio) | la semántica está fijada (§12.9.4); lo no negociable: el universo sale del **disco**, no de una lista de ids |
| **RR-11** (nueva) | forma de `PruebaManifest` (dict embebido frente a modelo pydantic) y del serializador canónico que produce su `sha256` | la semántica está fijada (§7.1.1); lo no negociable: canónico, recomputable, y el mismo serializador que el conmutador (§16.3) |
| **RR-12** (nueva) | punto exacto donde el borde inyecta `tx=ctx.tx` en las llamadas al adaptador (`mutaciones.py:297-398`) | la semántica está fijada (§9.6.1 R1-05-30); lo no negociable: **parámetro explícito**, sin estado global |
| **RR-13** (nueva) | forma del comando que **invoca** `reconciliar_unidad_existente(U)` (§16.5) y del helper que compone su `TARGET` | la semántica está fijada (R1-05-114/116): sólo evidencia de una `U` **existente**, camino normativo (`turno.confirmar`), idempotencia, sin abrir unidad nueva |
| **RR-14** (nueva) | contrato exacto de `salida` de la CLI/REPL para `RECOVERY_REQUIRED` (código de salida, texto, si vuelve al prompt) | la **partición** fatal/recuperable está fijada (§20.6, C-26a/C-26b); el texto y el código exacto son de forma |
| **RR-15** (nueva) | **forma** de `EfectoPersistido` en pydantic (unión discriminada por `clase`, dos modelos `CLASE-A`/`CLASE-B` de `Operacion`, o `dict` validado) y los **nombres** de los dos constructores de operación (§20.3 R1-05-163) | la **semántica** está fijada (§7.3.1: `clase` ⇔ tipo exacto de prueba; §7.3.2: contenedora pura **o** dueña de un efecto). Lo **no** negociable: una sola representación, `clase` como discriminante, `efecto: null` válido sin prueba, y `CREATE_BACKED` con forma real |
| **RR-16** (nueva) | forma exacta del procedimiento `reconciliar_unidad_existente(U)` y de su comando (§16.5 R1-05-116) | la **semántica** está fijada: es un **procedimiento de recuperación** sobre una `U` existente, sin commit alternativo, sin evento propio y sin `estado_reconciliado`; devuelve la unidad al ciclo K2 y su commit es el canónico |

**Ninguno es una decisión arquitectónica abierta.** Todos son forma de API o redacción, con la
semántica ya cerrada en §7-§20.

### 20.6 Salidas de la CLI/REPL — fatal vs. recuperable (nuevo, Corrección 1)

> **R1-05-133 (la partición que SF-18 exigía y no existía).** La redacción anterior de C-26 pedía
> «mensaje + `return 2`» **para todo** —incluidos los errores de validación/capacidad de `/tool` en
> caliente—. Eso es **incompatible con el árbol**: `cli.main` (`cli.py:58-72`) devuelve `2` **sólo**
> alrededor del arranque (`SesionInteractiva(...)`, `--nueva`, `--continuar`) y después **delega** en
> `repl(ctx)`; y `/tool` (`bucle.py:653-683`) devuelve un **mensaje formateado** y el bucle
> **continúa**. Un `/tool` que matara el proceso sería un cambio de comportamiento no pedido. Se
> fija la partición:

| clase | cuándo | contrato | ejemplo |
|---|---|---|---|
| **FATAL DE ARRANQUE** | antes de que exista un REPL: construcción del contexto, resolución de campaña, `--nueva`/`--continuar`, admisión de arranque | mensaje por stdout y **`return 2`**; **cero** escrituras; **cero** entrada al REPL | `ErrorResolucionCampaña`, `RECOVERY_REQUIRED` en arranque, `BOOTSTRAP_DELEGADO_A_R1_06`, `ErrorLLM` |
| **RECUPERABLE EN REPL** | con el REPL vivo: `/tool` con schema inválido, capacidad `INTERNAL`, `RECHAZO_IDENTIDAD`, `RECOVERY_REQUIRED` de una unidad | mensaje formateado por el propio comando (`[tool] … -> error: …`) y **el REPL sigue** (código de salida del proceso **no** cambia por esto) | `/tool ficha_leer {}`; `/tool turno_confirmar …` |

> **R1-05-134 (lo que **no** se promete).** Un `RECOVERY_REQUIRED` **de unidad** en caliente **no**
> cierra el proceso: cierra **esa** operación con su mensaje y deja el estado durable intacto; el
> operador decide si sale con `/salir`. Un `RECOVERY_REQUIRED` de **arranque** sí es fatal (no hay
> REPL al que volver). Ninguna de las dos rutas escribe: la primera porque el rechazo es pre-efecto,
> la segunda porque el arranque no llegó a admitir nada.
>
> **Tests:** C-26a (arranque fatal: cada caso ⇒ mensaje + `return 2`) y C-26b (REPL: cada caso ⇒
> mensaje, proceso vivo, `U`/`S`/`E`/`M` sin cambios). Es la **separación** la que se testea, no un
> número de `return`.

---

## 21. Trazabilidad R1 (smoke)

> **R1-05-143.** Tras **R1-06**, el smoke de R1 completo — «crear/elegir campaña y aventura → jugar →
> **matar el proceso** tras un turno → continuar **exactamente** desde el checkpoint» — será el
> criterio de cierre de la fase R1 (`docs/BACKLOG.md:224`, `docs/PLAN_FASES.md:190-193`). R1-05
> entrega **las piezas** que lo hacen posible (manifest, coordinador, commit, bootstrap, migración);
> su validación **end-to-end** es de R1-06.

> **R1-05-135.** Eso **no** es R4.5. `docs/PLAN_FASES.md:274-300` define R4.5 como el *vertical slice*
> **jugable** de 20–30 minutos con fixture manual, 2–3 escenas, un combate, un objeto, un descanso y
> «checkpoint, cierre abrupto simulado y reanudación» **dentro de un playtest humano**. R4.5
> **depende** de R1 y es un artefacto distinto: R1-05/R1-06 validan el **mecanismo**; R4.5 valida la
> **experiencia de juego**.

---

## 22. Compatibilidad

### 22.1 Tabla obligatoria

| superficie | veredicto | detalle |
|---|---|---|
| `EstadoPartida` v1 (8 campos) | **MODIFICA** | v2 añade 4 campos y puerta de versión (§16). Migrador `001` obligatorio (AGENTS §10) |
| `EstadoPartida` `turno`, `escena_actual`, `fase_actual`, `personaje_activo_id` | **MODIFICA (semántica)** | `turno` = conversacionales; `escena_actual` = materializada en COMMIT; `fase_actual` = estado del próximo input; `personaje_activo_id` = sink |
| `Campaña` v1 (`meta.json`, 4 campos) | **NO MODIFICA** | no se le añade ningún campo; **no** se demuestra ninguna necesidad. Cero bump, cero migración de `Campaña` |
| Ciclo de vida de `Aventura` (R1-02/R1-03) | **NO MODIFICA** | R1-05 sólo **referencia** `aventura_id` por pertenencia a campaña (§11.2) |
| Selector persistente de campaña (R1-04) | **NO MODIFICA** | precedencia, artefacto `seleccion_campana.json`, `--campaña` y estabilidad de `self.campaña_id` intactos. R1-05 **consume** la campaña resuelta |
| `eventos.jsonl` / esquema `Evento` | **NO MODIFICA** | no se añade campo; el `id` explícito ya existe (`evento.py:43-45`). **Se evita el bump** porque los `id` preasignados bastan |
| `transicion_pendiente.json` (R0-03) | **NO MODIFICA en formato; MODIFICA en preflight** | su ciclo de vida, huella y `unlink` intactos; `_preparar` gana el rechazo del `id` presente aunque sea idéntico (§11.5) |
| `mutaciones.py` con `transiciones=None` | **MODIFICA (guard)** | la vía sigue existiendo para fixtures; **prohibida** en el borde productivo (§19.6) |
| `Sesion._append` / `registrar_entrada` | **MODIFICA (durabilidad)** | `flush` + `fsync` + medición post-`fsync` |
| `sesiones/*.jsonl` (formato) | **NO MODIFICA** | se añade `fsync`, no formato ni cabecera |
| `Sesion.crear` (semántica de reapertura) | **NO MODIFICA para el camino legado; NO USADA por el protocolo** | `crear_sesion_estricta` es una ruta **nueva** para el bootstrap (§12.6) |
| `herramientas/base.py` (`Herramienta` Protocol) | **MODIFICA (aditivo)** | campo `capacidad` con default `PUBLIC`; ningún implementador existente cambia |
| `registro.dispatch` / `dispatch_api` | **MODIFICA (aditivo)** | validación de schema + capacidad + binding de campaña |
| `escena.transicionar` | **MODIFICA (ownership del eje + tag normativo)** | no gana permisos de escritura de `M`; su efecto pasa a estar cubierto por una **suboperación `APPEND_BACKED`** con `PruebaAppend` propia (§7.4 R1-05-153). El tag de destino (`tags[1]`) pasa a ser **normativo y validado** (§7.4 R1-05-18) — es el valor que la tool **ya** escribe, así que el `ResultadoHerramienta` y las entradas existentes no cambian. Los **5** tests `TestNoModificaEstado` se conservan |
| `EntradaNarrativa` (esquema) | **NO MODIFICA** | no se añade campo: el destino estructurado se fija como **posición normativa de `tags`** (§7.4), no como campo nuevo |
| `mutaciones.py` (firma del adaptador) | **MODIFICA (aditivo)** | los cuatro métodos ganan una keyword `tx: ContextoUnidad \| None` (§9.6.1 R1-05-30); los llamadores existentes de fixtures siguen funcionando con el default `None` |
| `Sesion._append` / `registrar_entrada` (contrato de escritura) | **MODIFICA (serialización)** | pasan a escribir los **bytes canónicos** sellados en `U` cuando hay unidad (`bytes_canonicos_hex`, §15.3.1); el formato del fichero **no** cambia |
| Capítulo en el manifest | **DIFIERE A R2** | §5.2 |
| UX interactiva (menú, cambio en caliente, `--campaña` runtime) | **DIFIERE A R9** | `docs/BACKLOG.md:411` |
| Migración del storage real (las 4 campañas) | **DIFIERE A R1-06** | §23.2 |
| **Política** de reconciliación de un `M` migrado (cuándo, UX, aviso) | **DIFIERE A R1-06** | §16.5 |
| Reconciliación de evidencia de R1-05 (`reconciliar_unidad_existente(U)`, **procedimiento**, sin evento propio, tests) | **R1-05 la entrega** | §16.5 |
| Reconciliación **automática** de un `M` migrado en el arranque | **NO EXISTE EN NINGUNA FASE por diseño** | §16.5 R1-05-114 (sería «fabricar CLEAN») |
| Retirada del fallback histórico `Sesion.ultima` | **DIFIERE A R1-06** | §14.4 |
| Recuperación de producto tras cierre abrupto | **DIFIERE A R1-06** | §17.2 |
| Concurrencia multi-proceso | **DIFIERE (sin ticket)** | modelo S1; `fronteras_iniciales` la detecta |

### 22.2 Lo que NO se toca, y por qué se declara

- `docs/ARQUITECTURA.md:354` mantiene `checkpoint.json` en su listado de objetivo. R1-05 **no** lo
  edita (no es su superficie documental), pero §4.1 **documenta la revocación**. Si la fase de
  cierre de R1 toca `ARQUITECTURA.md`, debe retirar `checkpoint.json` de ese listado. Se declara como
  pendiente documental, no como decisión abierta.
- `docs/BACKLOG.md:220` mantiene «capítulo» en el título de R1-05. §5.2 lo reconcilia.
  Actualizar el backlog es del cierre de fase.

---

## 23. Migración y handoffs

### 23.1 Migración de esquema

`scripts/migraciones/001_estado_partida_v1_a_v2.py`, idempotente, con backup previo verificado
(§16.4). El directorio se crea en R1-05. AGENTS §10 cumplido con sus tests obligatorios.

### 23.2 Handoff a R1-06

R1-06 recibe: (i) el esquema v2 y su migrador; (ii) `U` y su protocolo; (iii) la política
fail-closed y las matrices de crash; (iv) la primitiva de metacorrección con backup verificado
(§19.7); (v) el predicado de storage nuevo y su veredicto `BOOTSTRAP_DELEGADO_A_R1_06` con inventario
medido; (vi) la **primitiva de reconciliación** `reconciliar_unidad_existente(U)` de evidencia de R1-05, con su
**comando** y sus tests (§16.5), y el **contrato explícito** de que el
caso **legado** (`M` v1 migrado con fronteras `null`, storage sin prueba) queda **fuera** de ella
(`RECHAZADO(legado)`, PB-13). **No** recibe ningún **evento propio de recuperación** ni ningún
`estado_reconciliado`: la reconciliación usa el `commit_event` canónico de la unidad (§7.5
R1-05-19ter, §16.5 R1-05-116/162, SD-8). R1-06 aporta: la **ejecución** de la migración sobre storage real, la
**reconciliación histórica/legada** con su **política y UX**, el **bootstrap** de storage legado, la
**retirada** del fallback histórico y la **UX** de reanudación.

> **R1-05-136 (la frontera, sin ambigüedad).** R1-05 **no** invoca la reconciliación desde el
> arranque: la admisión de un `M` migrado sigue devolviendo `RECOVERY_REQUIRED` y **el test 5 de
> §16.4 sigue verde**. R1-06 **sí** la invoca (para el caso legado). Lo que R1-05 **sí** entrega es la
> capacidad de reconciliar **su propia evidencia**: sin ella, el `RECOVERY_REQUIRED` que R1-05 produce
> por un corte de su propio protocolo no tendría salida dentro del propio R1-05.

### 23.3 Handoff a R2 (capítulo) y R9 (UX)

- **R2:** el modelo estructurado de capítulo (`Capítulo`, `guion_estructurado.json`, timeline,
  `docs/PLAN_FASES.md:207-209`) y su materialización en `M` como `version_schema = 3` con su
  migrador. R1-05 deja el manifest **evolucionable por versión**: el campo llega con su gate.
- **R9:** cualquier UX de selección/reanudación en caliente.

### 23.4 Superficies documentales afectadas

| fichero | qué cambia | cuándo |
|---|---|---|
| `doc/specs/2026-09-21-r1-05-…md` | este documento | R1-05 |
| `docs/ARQUITECTURA.md:354` | retirar `checkpoint.json` del listado objetivo (o anotar que R1-05 lo revoca) | cierre de R1 |
| `docs/BACKLOG.md:220` | reconciliar «capítulo» con §5.2 | cierre de R1 |
| `docs/PLAN_FASES.md:186-187` | íd. | cierre de R1 |
| `doc/specs/2026-09-17-r1-04-…md` §4.6 | **no** cambia (R1-05 no toca el selector) | — |
| `AGENTS.md §8` | **no** cambia: R1-05 lo **cumple** literalmente (§20.2) | — |

---

## 24. Criterios de aceptación

| id | criterio | medible con |
|---|---|---|
| **C-1** | `EstadoPartida` v2 valida y su puerta rechaza `version_schema != 2` con «migración» en el mensaje | test de esquema; fixture v1 sin migrar falla |
| **C-2** | `null` (UNKNOWN) y `0` (vacío confirmado) son distinguibles y la admisión rechaza `null` | test de admisión sobre `M` migrado ⇒ `RECOVERY_REQUIRED` |
| **C-3** | Una petición inválida de FASE 0 produce **cero** escrituras | los nueve casos de §20.4 + los de §11.3, con asertos de ausencia de `U`/apéndices/eventos/`M` |
| **C-4** | Ninguna tool `INTERNAL` es alcanzable desde `/tool` ni desde el LLM | G-2 parametrizado por tool interna |
| **C-5** | Ninguna operación escribe fuera de `U.campaña_id` | G-5: `campaña_id` divergente ⇒ `RECHAZO_IDENTIDAD`, cero escrituras |
| **C-6** | Cardinalidad de `U` ≤ 1 por campaña | dos BEGIN ⇒ el segundo es `RECOVERY_REQUIRED`; `O_EXCL` lo prueba también en el nivel de FS |
| **C-7** | Toda operación y suboperación tiene identidad y ordinal durables **antes** de su efecto | G-1 + lectura de `U` durante la ejecución |
| **C-8** | Una tool con N transiciones produce N suboperaciones con ordinales crecientes | test con `escena.transicionar` A→B→C en una unidad |
| **C-9** | Las tres clases de prueba clasifican las matrices A/B/C (§18.2-§18.4) | tests de fallo inyectado |
| **C-10** | `reparar_transiciones` integra sin cambio: un `P` de commit murió entre estado y evento ⇒ el evento aparece, sin duplicar | matriz A2; test sobre `transicion.py` sin tocar su protocolo |
| **C-11** | El evento de commit es canónico: persistido antes del despacho, **no** reconstruido en el reintento | G-7 + matriz D3; aserto de `timestamp` idéntico entre intento y reintento |
| **C-12** | `PREDECESSOR` despacha **una** vez; `TARGET` **no** despacha | G-13 + matriz D5/D7 |
| **C-13** | El log de eventos se valida **estrictamente** a EOF en la admisión | los seis detectores de §14.3, cada uno con su fixture |
| **C-14** | La frontera de sesión es exacta y sin `mtime` | G-4/AST sobre el módulo de admisión + test de tail extra en `S` |
| **C-15** | La frontera de narrativa es exacta | test de tail extra en `N` ⇒ `RECOVERY_REQUIRED` |
| **C-16** | `escena_actual` = última subop `APPLIED` por ordinal | G-6 (los cinco casos) |
| **C-17** | `turno` no avanza en unidades administrativas | `/tool` ⇒ `M.turno` igual antes y después; `/nueva` y `/cerrar` íd. |
| **C-18** | El bootstrap rechaza storage con historia; acepta sólo el demostrablemente vacío | G-8 y G-9; CF-1.t1/t2 (con `fichas`, `combates` y `narrativa`), CF-1.t3 |
| **C-19** | La sesión histórica sin cabecera bloquea el bootstrap | §12.5: los 5 casos de `clase_sesion` + las 3 sesiones vacías reales como fixture |
| **C-20** | La unidad `CLASE-A` (toda clase) reconcilia antes de preparar y es reintentable en sus fases | las matrices E/F/G, cada fila con su test de fallo inyectado |
| **C-21** | Los estados de `commit_event` son disjuntos | §12.8: cada uno de A/B/C con su fixture; ningún disco da dos veredictos |
| **C-22** | La preparación `CLASE-A → CLASE-B` es atómica | matriz F: antes del `replace` se ve `CLASE-A`; después, `CLASE-B` completa |
| **C-23** | Ninguna operación `APPLIED` se re-ejecuta | G-1 + matrices A4/A5, B3, C4 |
| **C-24** | `/tool`, `/nueva` y `/cerrar` abren y cierran su unidad exactamente una vez | espía sobre `begin_unidad`/`turno.confirmar` |
| **C-25** | El camino de modelo (3 call-sites) está clasificado y no bloquea su propia unidad | test por call-site: `agente.py:338` dentro de `NORMAL`, `resumen.py:52` y `cierre_sesion.py:74` dentro de su control |
| **C-26a** | **Fatal de arranque**: ningún error esperado de arranque sale como traza | mensaje + `return 2` (espejo de `cli.py:58-72`) para: `ErrorResolucionCampaña`, `RECOVERY_REQUIRED` en arranque, `BOOTSTRAP_DELEGADO_A_R1_06`, `ErrorLLM`, `ErrorSeleccionInvalida` |
| **C-26b** | **Recuperable en REPL**: ningún rechazo en caliente mata el proceso | `/tool` con schema inválido, capacidad `INTERNAL`, `RECHAZO_IDENTIDAD`, `RECOVERY_REQUIRED` de unidad ⇒ mensaje formateado y **REPL vivo**; `U`/`S`/`E`/`M` sin cambios; código de salida del proceso sin cambiar (§20.6) |
| **C-27** | El migrador `001` es idempotente y deja backup verificado | los 7 tests de §16.4 |
| **C-28** | La primitiva de metacorrección hace backup **antes** de mutar y verifica la copia | test con `tmp_path` |
| **C-29** | La suite completa está verde sin re-anclar `tests/_regreso/linea_base.jsonl` | `pytest` tras `pip install -e .[dev]`; R0-04 sin re-anclaje |
| **C-30** | `U` es **discriminada**: el BEGIN **omite** las tres claves `commit_event*`; `null` ⇒ `INVALID`; una o dos claves ⇒ `INVALID` | G-15 + fixtures de las tres formas (§7.2.1, §13.2.1.g); el `U` real del BEGIN se serializa y se inspecciona el JSON |
| **C-31** | Un commit **administrativo** no vacía ni cambia un `personaje_activo_id` previo **válido** | §13.4 R1-05-140: `/tool` y `/cerrar` con `M.personaje_activo_id = X` y sin combate activo ⇒ `TARGET.personaje_activo_id == X` |
| **C-32** | `PREDECESSOR` se decide **sin memoria de proceso** | `U.prueba_manifest` presente y completo en el BEGIN; test que muta `M` (tercero) ⇒ `INVALID`; test que reinicia el proceso entre BEGIN y COMMIT ⇒ `PREDECESSOR` |
| **C-33** | El COMMIT **bloquea** ante un byte o un evento no explicado | matriz H (H1-H4, H6): cada caso ⇒ `INVALID`/`UNDECIDABLE` y **cero** despacho |
| **C-34** | Las **cinco** clases de unidad tienen camino de recuperación `CLASE-A → COMMIT` | matriz F6 + un test por clase (`NORMAL`, `TOOL`, `CONTROL_NUEVA`, `CONTROL_CIERRE`, `CONTROL_BOOTSTRAP`) que crashea antes de preparar y reanuda hasta cerrar |
| **C-35** | El **replay** de un `APPEND_BACKED` `NOT_APPLIED` escribe **los mismos bytes** | matriz B1: `sha256` del fichero tras el replay == `payload_sha256`; `timestamp` idéntico al sellado (no regenerado) |
| **C-36** | Un `APPEND_BACKED` **no replayable** está **declarado** (FORMA B) y no se replaya | si existe (R1-05-120): se inscribe con `replay_envelope.modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"`, `clase == "APPEND_BACKED"`, binding completo y payload de replay nulo; su caso ⇒ aborto limpio de unidad o `RECOVERY_REQUIRED`, **nunca** replay y **nunca** commit parcial (§15.8); un `EfectoPersistido` **de otra clase** o **sin** el marcador con el sobre ausente ⇒ `INVALID` (corrupción), no residuo; si no existe el caso: G-19 verde |
| **C-37** | El testigo de clase A cubre rutas **comodín** y **no se rompe a sí mismo** | matrices I1-I9: un `fichas/<id_nuevo>.json` creado tras el BEGIN ⇒ `INVALID_BOOTSTRAP`; la `U` propia y los `.tmp` no rompen el testigo (I7/I8); el universo sale del disco (G-9, G-27) |
| **C-38** | `personaje_activo_id` y `escena_actual` se materializan con la **misma** receta en las cinco clases | matriz de §13.1.3 + `TARGET` recomputado == `M` escrito (round-trip) por clase |
| **C-39** | La reconciliación explícita es invocable, idempotente y **no** automática | §16.5 R1-05-115: los siete tests exigidos; exige una `U` **existente** (sin ella ⇒ `RECHAZADO(sin_unidad)`); el arranque sigue devolviendo `RECOVERY_REQUIRED` (test 5 de §16.4 **verde**) |
| **C-40** | Los tres validadores estrictos existen y son los únicos lectores de frontera | G-16 + las tablas de detectores de §14.3-§14.3.3, cada detector con su fixture |
| **C-41** | `JOIN-FASE-0` valida el schema de un `ToolCall` antes de su INTENT | test con un `ToolCall` inválido ⇒ `ok=False`, **cero** operación en `U`, **cero** eventos, y la unidad sigue (§11.3.1) |
| **C-42** | `op_padre` es construible, la operación contenedora **no exige prueba**, y el `op_id` se valida | G-3 + §20.3 R1-05-127/R1-05-163: `preparar_suboperacion` (y sus azúcares `preparar_transicion`/`preparar_transicion_create`) sin `op_id` ⇒ error de programación; `op_id` inexistente ⇒ `INVALID`; `preparar_operacion_contenedora(nombre, artefactos)` crea `efecto: null` **sin** prueba y `validar_U` la **acepta** (C-66) |
| **C-43** | El `U` `CLASE-A` **conserva sus `null` legítimos** y round-tripea | G-25 + §7.2.1 R1-05-12: `modelo → JSON → modelo` de un `CLASE-A` **legítimo** con los nullable legítimos del esquema vigente a `null` (p. ej. `clasificacion_storage` ausente/`null` en una unidad que no es bootstrap, o `sesion_predecesora_frontier: null` en `CONTROL_BOOTSTRAP`, §7.2) ⇒ valida e **iguala** el original; `exclude_none=True` **prohibido** (test que lo detecta). **`sesion_objetivo_frontier` NO es un nullable legítimo de una unidad sin rotación** (retirado por SD-4/SE-5: en `NORMAL`/`TOOL`/`CONTROL_CIERRE` nace **igual** a `sesion_predecesora_frontier`, §7.2.4 R1-05-150bis regla 1 + §10.2 paso 6-bis; un `null` ahí ⇒ `INVALID`) **y su `byte_offset` NO se compara con la longitud de la cabecera** (SF-2: en `NORMAL`/`TOOL`/`CONTROL_CIERRE` es la frontera **medida** del predecesor y `> header length` es legal; en `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP` arranca en la cabecera y **avanza** con los efectos legítimos, §13.2.1.c-bis). **El oráculo NO usa `sesion_predecesora_id=None` con `sesion_objetivo_id=None`** (retirado por FD-3: esa combinación **no** es un `U` legal de ninguna fila de §7.2.4 R1-05-150bis — en `CONTROL_BOOTSTRAP` el objetivo es el ID planificado **presente**, y en el resto ambos roles son presentes e iguales); la fila legal de bootstrap (`predecesora=null`, `objetivo=<id planificado>`) tiene su propio oráculo en **C-60h-bis** |
| **C-44a** | Una petición externa inválida ⇒ cero escrituras **atribuibles a esa petición** | §11.1 R1-05-44bis: con la admisión ya resuelta, la petición inválida no crea `U`/`S`/`E`/`N`/`M` |
| **C-44b** | Un corte `UNDECIDABLE` ⇒ cero escrituras **después** del corte | §11.1 R1-05-44bis: los estados durables quedan **inmutables** desde el corte (la recuperación previa sí pudo progresar) |
| **C-45** | El testigo de clase A **no se rompe a sí mismo** | G-26 + §12.9 R1-05-76bis: tras el BEGIN, la `U` propia y los `.tmp` de publicación no producen `ROTO`; un fichero **productivo** nuevo sí (matriz I1-I9) |
| **C-46** | El universo de entidades es **cerrado y real** | G-27 + §12.3 R1-05-61bis: `entidades/<otro>.json` con `[]` ⇒ clase B; sólo los **cinco** agregados reales admiten `[]` |
| **C-47** | Un `APPEND_BACKED` se sella con el **renderer del dueño real** | G-19 + §7.3 R1-05-15.a: los bytes de `S` (espaciado) y `N` (compacto) son byte-idénticos a los que escribe el dueño; el renderer equivocado ⇒ `CORRUPTION` (matriz B8/B9) |
| **C-48** | Una operación `EVENT_BACKED` `NOT_APPLIED` se **re-ejecuta exactamente** | §7.2.3 R1-05-7bis/149 + matriz A8: el sobre de replay (`modo_replay == "REPLAYABLE"`) recomputa la transición con el `event_id` persistido; el residuo declarado de R1-05-104 ⇒ aborto limpio de unidad o `RECOVERY_REQUIRED` (A9), y un sobre ausente/incompleto ⇒ `INVALID` (A9-bis); en ningún caso hay commit parcial (§15.8, K5 §9.3) |
| **C-49** | `CONTROL_NUEVA` con **dos sesiones** (predecesora ≠ objetivo) es válida | §7.2 R1-05-8bis + matriz C7/C8: ids distintos no se rechazan; ids incoherentes sí |
| **C-50** | Una unidad **sin suboperaciones** produce un `TARGET` válido | §13.3 R1-05-89 + matriz H7: `applied_scene_subops == ∅` ⇒ `escena_actual` = predecesor; **no** revienta `max()` |
| **C-51** | El replay **cross-campaña** y las rutas no canónicas se **rechazan** | G-24 + §7.2.3 R1-05-7ter + matriz A10/H8/H9: binding completo validado antes de escribir |
| **C-52** | La reconciliación distingue **evidencia propia de legado** | §16.5 R1-05-114/115/116 + matriz J: caso A ⇒ `RECONCILIADO`; caso B (v1 migrado) ⇒ `RECHAZADO(legado)` con `M` intacto |
| **C-53** | La reconciliación **no falsifica su propia frontera** ni inventa un commit propio | §16.5 R1-05-116 + matriz J6: tras el COMMIT canónico, `M.evento_confirmado_id == tail(E)`; el `id` del evento es el derivado del `turno_tx_id` y su `tipo` el de la clase de unidad; **cero** eventos `estado_reconciliado` |
| **C-54** | Los ordinales **contiguos** se validan | G-28 + §7.2.2 R1-05-13bis: `validar_U` rechaza hueco, duplicado y mismatch de id derivado |
| **C-55** | La validación fail-closed está **completa** | G-16 + §13.2.1 R1-05-94bis: `version_schema` no soportada rechazada; forma **por tipo** de registro de sesión; firma de los validadores **con campaña**; fixtures negativas |
| **C-56** | Ninguna entrada `transicion_escena` se escribe sin suboperación de escena | G-23 + §13.3 R1-05-146bis: `narrativa.registrar` **rechaza** el tipo `transicion_escena`; el único productor (`escena.transicionar`) inscribe la suboperación `APPEND_BACKED` sellada |
| **C-57** | La **primera** suboperación tiene ordinal **`0`** y el próximo libre se **deriva** | §7.2.2 R1-05-13bis + matriz H10: la primera subop inscrita tiene `subop_seq == 0`; `validar_U` rechaza un ordinal no contiguo (G-28) |
| **C-58** | Una subop `NOT_APPLIED` **trailing** no cambia la escena y **no** baja el mayor inscrito | §13.3 R1-05-89 + §7.6 R1-05-22 + matriz H11: `escena_actual` = destino del mayor `subop_seq` `APPLIED`; `commit_event_orden == len(suboperaciones) - 1` |
| **C-59** | El `TARGET` de `CONTROL_NUEVA` usa `sesion_objetivo_frontier` | §7.2.4 R1-05-150/150bis + matriz C7/C9 + §13.2.1.c-bis: la frontera del predecesor **no** se aplica al stream objetivo; `sesion_objetivo_frontier.session_id == sesion_objetivo_id` y su `byte_offset` es la frontera física **actual** de ese stream (en la creación = longitud real de la cabecera objetivo medida post-`fsync`; después avanza con los efectos legítimos y puede ser `>` la cabecera — SF-2); antes de la `CREATE_BACKED` el campo es `null` (G-39). En `NORMAL`/`TOOL`/`CONTROL_CIERRE` —sin rotación— la frontera objetivo **nace igual** a la del predecesor (§10.2 paso 6-bis), y su `byte_offset` es la frontera **medida** del predecesor (`> header length` es legal) |
| **C-60** | El sobre de replay es **autocontenido y serializado** por clase (`replay_envelope`) | §7.2.3 R1-05-149/7bis-uno + matriz A8: `dueño_escritor`, `payload_destino`/`after_state_esperado` no-hash-only cuando el writer reconstruye contenido; el sobre vive **en el modelo dueño** y **no** se duplica |
| **C-60b** | El `replay_envelope` **round-tripea** en `U` con todo su contenido | DV-3 (oracle específico): serializar `U` con un `replay_envelope` completo, releerlo y **comprobar campo a campo** que dueño/kind/args/target/payload/after-state sobreviven; un sobre truncado o hash-only ⇒ rojo |
| **C-60c** | Un `replay_envelope` **duplicado** (padre e hijo), **ausente**, o con `modo_replay` fuera del enum es `INVALID` | DV-3/DV-5/SF-3: `validar_U` rechaza las tres formas (§13.2.1.f/h); el contenedor no hereda prueba; un sobre ausente **siempre** es `INVALID` (§7.2.3 R1-05-7bis-uno regla 1) — el residuo de R1-05-104 es un sobre **presente** con `modo_replay == "RESIDUO…"`, nunca una ausencia |
| **C-60d** | Una secuencia SIGKILL alrededor de la publicación de `U` **no deja estado inconsistente** | DV-1 (oracle específico): cortar **antes** del `replace` ⇒ INTENT ausente y mismo `seq` libre; cortar **después** ⇒ INTENT presente y `seq` ocupado; **no** existe el estado «INTENT publicado + contador obsoleto» (no hay contador). Test de la ventana con publicador simulado |
| **C-60e** | La frontera del predecesor **no** se aplica al stream objetivo | DV-2: `CONTROL_NUEVA` con predecesora offset A y objetivo cabecera offset B ⇒ el `TARGET` usa B, nunca A (matriz C7/C9, G-30) |
| **C-60f** | Una subop `APPEND_BACKED` de escena **valida** con `validar_U` | DV-4/FD-1: el `U` de `escena.transicionar` pasa `validar_U` (`efecto.clase = "APPEND_BACKED"`, `efecto.prueba = PruebaAppend`, **sin** `PruebaEvento` y sin exigirle campos de otra clase) |
| **C-60g** | Un efecto con **INTENT durable** `NOT_APPLIED` **no** puede marcarse opcional ni saltarse | DV-6: `U` con un efecto `NOT_APPLIED` e INTENT durable ⇒ la unidad **no** puede commitear saltándolo; sólo replay exacto o aborto de unidad (G-14) |
| **C-60h** | Una unidad `CONTROL_BOOTSTRAP` con predecesor ausente **valida**, y la recuperación de una `U` existente **no** abre otra unidad | DV-7: `validar_U` acepta `sesion_predecesora_id = null` en bootstrap; `reconciliar_unidad_existente` conserva `tipo_unidad`/`turno_tx_id` y no abre `CONTROL_CIERRE` (matriz J, G-32) |
| **C-61** | Una suboperación `APPEND_BACKED` de escena porta su **propia** `PruebaAppend` en `efecto` | §7.4 R1-05-153 + §7.3.1 + G-31 + matriz H11: `escena.transicionar` se clasifica por su ventana de bytes en `N`, **no** por un evento inexistente |
| **C-62** | El lector estricto tiene **rama de ausencia** por stream | K4 §7.2.4 R1-05-151 + matriz B12: `N`/`E` ausentes ⇒ `VACIO` sin `stat` a ciegas; `S` ausente ⇒ fail-closed |
| **C-63** | `narrativa.registrar` **rechaza** `tipo == "transicion_escena"` | §13.3 R1-05-146bis + G-23: un `ToolCall` con ese tipo ⇒ `ok=False`, cero entrada en `N`, sin suboperación |
| **C-64** | La autoridad de `campaña_id` es del contexto, por familia | §11.2 R1-05-47: tool mutante con `campaña_id` de otra campaña ⇒ `RECHAZO_IDENTIDAD` pre-efecto; el PLAN no elige la autoridad (G-5) |
| **C-65** | La reconciliación **no** es circular | §16.5 R1-05-114/116 + G-32: sin `U` ⇒ `RECHAZADO(sin_unidad)`; con `U` ⇒ `RECONCILIADO` sin abrir unidad nueva |
| **C-66** | Una **suboperación `CREATE_BACKED`** tiene forma serializada **real**, **productor normativo** y round-trip | §7.4 R1-05-159/159bis + §7.3.1 + G-38: una `Suboperacion.efecto` con `clase == "CREATE_BACKED"` y `PruebaCreate` **se construye** por `tx.preparar_suboperacion(op_id, *, clase, …, datos_replay, …)` (o su azúcar `tx.preparar_transicion_create(...)`) sobre un padre contenedor puro (`efecto: null`), **serializa**, **relee igual campo a campo** (ruta, `id_esperado`, `contenido_sha256`, `cabecera_bytes_hex`, sobre), **pasa `validar_U`** y su replay recrea con el `id`/ruta/bytes persistidos. El productor **deriva `subop_id` en memoria y sella el sobre con ESA identidad ANTES de publicar** (SF-1): `subop.id == efecto.replay_envelope.identidad`. La prueba vive **sólo** en `efecto.prueba` (no hay campo espejo en `U`); un `CREATE_BACKED` sin campo de prueba, o un camino que sólo exista «en el schema» sin productor, ⇒ rojo (FD-1/SD-1/SE-1) |
| **C-67** | Una **operación contenedora pura** es construible, válida, **sin prueba inventada** y **no** condiciona a sus hijas | §7.3.2 + §20.3 R1-05-163 + G-38 (SD-2): `preparar_operacion_contenedora(nombre, artefactos)` **no** exige `prueba`; el `U` resultante (`efecto: null` + N subops) **valida**; `validar_U` **acepta** esa `Operacion` y **rechaza** una contenedora con `clase`/`estado`/`prueba` propios; y **acepta** una hija `EVENT_BACKED`/`APPEND_BACKED`/`CREATE_BACKED` colgando de ella, **construida por el productor único discriminado por efecto** (`preparar_suboperacion(op_id, *, clase, …, datos_replay, …)`, §7.4 R1-05-159bis), que deriva la identidad **antes** de sellar el sobre (SF-1). Una firma que demande prueba a una contenedora, o una regla que exija `padre.efecto.clase == EVENT_BACKED` para validar una hija ⇒ rojo (FD-2/SD-2/SE-2) |
| **C-68** | La **matriz de sesión** es **ÚNICA** y el bootstrap `OPEN` es legal | §7.2.4 R1-05-150bis + C-60h-bis + §13.2.1.c-bis: `CONTROL_BOOTSTRAP` `OPEN` antes de la `CREATE_BACKED` tiene `sesion_predecesora_id == null` **sin** frontera de predecesor, `sesion_objetivo_id` = id **planificado** presente y frontera objetivo **ausente**: **una** validación posible, y **no** se construye una frontera ficticia en el BEGIN. Segunda validez para el mismo disco ⇒ rojo (FD-3) |
| **C-69** | `NOT_APPLIED` + replay + **crash tras el efecto antes de actualizar `U`** ⇒ **sin duplicación** | §9.3 R1-05-154 (ventana de crash) + G-36: `INTENT` → prueba `NOT_APPLIED` → replay → `SIGKILL` antes del `fsync` de la re-adjudicación → reinicio ⇒ **re-adjudica APPLIED** y **NO** repite el replay; persistir `APPLIED`; `PREPARE`; COMMIT. Un segundo apéndice en `S`/`N` ⇒ rojo (FD-4) |
| **C-70** | `PREPARE` **rechaza** un efecto `INTENT`/`NOT_APPLIED`/`UNDECIDABLE` | §15.8 R1-05-161 + §13.1 paso 2 + G-14. Cada uno de los tres estados no-`APPLIED` ⇒ **no** se construye `TARGET`/`commit_event` y se aplica la acción de K5 (replay + re-adjudicación, o aborto de unidad, o `RECOVERY_REQUIRED`). **Ningún** camino escribe `M` con un efecto sin `APPLIED`: el «commit parcial» **no existe** (FD-5) |
| **C-71** | La reconciliación de una `U` existente vuelve al ciclo **normal** y **no** genera acción alternativa | §16.5 R1-05-116/R1-05-162 + G-37 + matriz J6: `reconciliar_unidad_existente(U)` ⇒ mismo `U`, mismo `turno_tx_id`, **mismo** `commit_event` canónico (`id` = `uuid5(NAMESPACE_R1_05, f"{c}:{turno_tx_id}:commit")`, `tipo` de **su** clase de unidad), **cero** evento `estado_reconciliado`, **cero** payload especial, **cero** `CONTROL_CIERRE` artificial, y `M.evento_confirmado_id == tail(E)`. Un segundo `id`/tipo/payload para el mismo disco ⇒ rojo (FD-6) |
| **C-60h-bis** | El `U` `CLASE-A` de bootstrap (`predecesora=null`, `objetivo=<id planificado>`, sin frontera objetivo) **valida**, y el `U` `PREPARED` del mismo caso **exige** la frontera objetivo | §7.2.4 R1-05-150bis filas `CONTROL_BOOTSTRAP` + G-25 (round-trip del `CLASE-A` legítimo, oráculo de C-43) + §13.2.1.c-bis: una sola fila aplica por disco; ninguno o dos veredictos ⇒ rojo |
| **C-72** | El **aborto limpio** es **determinista**: el mismo disco produce **una sola** acción (SD-7/SE-6/SF-3) | §9.3 R1-05-154 (predicado cerrado + precedencia REPLAY ≻ ABORTO) + G-41: un `U` `TOOL`/`CONTROL_CIERRE` `CLASE-A` con todos los efectos `NOT_APPLIED` **y todos bajo el residuo declarado** (`replay_envelope.modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"`; **no** se exige «cero efectos inscritos»), sin `commit_event` y con `M == prueba_manifest` ⇒ `aborto_limpio_permitido(U) == True` y **exactamente** `unlink U` + `fsync(dir)`; el **mismo** disco con un solo observable distinto (un efecto `APPLIED`, o `tipo_unidad == NORMAL`, o `commit_event` presente) ⇒ `False` y `RECOVERY_REQUIRED`/reanudación; el **mismo** disco con **un** efecto `NOT_APPLIED` **replayable** (`modo_replay == "REPLAYABLE"`) ⇒ la acción **única** es **replay + re-adjudicación** (la cláusula (3-bis) es falsa: el aborto no compite); y el **mismo** disco con un efecto **sin** sobre o con sobre `REPLAYABLE` incompleto ⇒ `INVALID` (corrupción), **no** clean-abort. Una condición no observable («política») en el predicado, o dos acciones para el mismo disco ⇒ rojo |
| **C-73** | El **lote** de una tool publica la subop **completa antes** de despachar (SD-3) | §9.6 R1-05-160 + §15.7 + G-1: entre el paso que publica `U` y la entrega al conmutador **no existe** un `U` durable con la subop sin prueba de su clase/`replay_envelope`; un `SIGKILL` simulado justo antes de la entrega deja la subop **`INTENT` con prueba completa** y `E` sin el evento ⇒ el siguiente arranque resuelve `NOT_APPLIED` y **re-despacha el sobre** (matriz A1/A8). `validar_U` rechaza cualquier `estado` fuera del enum productivo (G-38, §7.3.1 regla 3) |
| **C-74** | La recuperación **NUNCA** replaya antes de re-adjudicar (SD-5) | §9.3 R1-05-154 (`RECUPERAR_EFECTO`) + G-40 + C-69: `U` con `estado == NOT_APPLIED` y el efecto **ya en disco** ⇒ **cero** segundas escrituras y `estado := APPLIED` persistido; con la prueba aún ausente ⇒ **un** replay y re-adjudicación durable. Cuenta de apéndices en `S`/`N` y de invocaciones al conmutador == 1 ⇒ verde |
| **C-75** | La reconciliación **vuelve al K2 normal** y **no salta** las reglas de su tipo (SD-8) | §16.5 R1-05-116/162 + §9.11 + G-32/G-37: `reconciliar_unidad_existente(U)` sobre una `U` `NORMAL` con su efecto en `INTENT` ⇒ **misma** `U`, mismo `turno_tx_id`, `TARGET` con `turno := turno_base + 1` (**no** saltado), **mismo** `commit_event` canónico y `CLEANUP` normal; **cero** eventos propios de recuperación, **cero** `estado_reconciliado`, **cero** payload/id alternativos. Sin `U` ⇒ `RECHAZADO(sin_unidad)` |

---

## 25. Definición de Done

### 25.1 DoD de R1-05 (propia, sin usurpar R1-06)

1. Cada unidad puede dejar **suficiente prueba durable** para clasificar todas sus operaciones
   (§15.1-§15.5).
2. El commit es **exactly-once observable** respecto a sus efectos: reintentar no repite un efecto
   `APPLIED`, no duplica el evento canónico y no vuelve a incrementar `turno` (§13.6, I-6).
3. Todo estado ambiguo **falla cerrado** con `RECOVERY_REQUIRED` y cero escrituras (§14.2, §14.5).
4. El manifest representa **el último punto confirmado**, con sus fronteras medidas del disco
   (§14.2, §13.1).
5. El autosave ocurre **una vez por unidad** (la unidad **es** la unidad de autosave), y `M` **no** se
   toca entre COMMIT y COMMIT.
6. **Todas** las matrices de crash de **§18** (matrices **A-J**; el recuento único de filas está al
   final de §18 y **no** se repite aquí) tienen contrato y test.
7. La suite completa y las gates de §25.3 están verdes.
8. **Toda** clase de unidad tiene camino de recuperación `CLASE-A → COMMIT` (§9.11, C-34): ninguna
   unidad abierta es irrecuperable dentro de R1-05.
9. **Ningún** byte ni evento no explicado se confirma en un `COMMIT` (§13.1 paso 4-bis, I-17, C-33).
10. El manifest **siempre** declara una frontera de sesión **medida** (§12.6 R1-05-67, §12.11).

> **R1-05-137.** R1-05 **NO** afirma «cualquier caída real del producto se auto-recupera». Esa
> afirmación es de **R1-06** (§17.2, §23.2).

### 25.2 Lo que R1-05 NO cierra (declarado)

- Migración del storage real, **política/UX** de reconciliación, bootstrap de storage legado,
  retirada del fallback histórico, UX de reanudación ⇒ **R1-06**. (La **primitiva** de
  reconciliación **sí** es de R1-05: §16.5.)
- Capítulo ⇒ **R2**.
- UX de selección ⇒ **R9**.
- Concurrencia multi-proceso ⇒ sin ticket; detectada por `fronteras_iniciales`.

### 25.3 Gates exactos del repo

```
conda activate rpg                             # AGENTS.md §1
pip install -e .[dev]                          # instalación editable, sin PYTHONPATH
pytest                                         # suite completa
ruff check .                                   # lint
ruff format --check .                          # formato
mypy src/dm_agent                              # tipos (gradual)
python scripts/check_perfil.py                 # config de perfiles coherente
python scripts/check_linea_base.py             # SIN re-anclar (R0-04)
make check                                     # si existe el target
```

Notas heredadas de R1-02/R1-03/R1-04 y vigentes aquí: `filterwarnings=["error"]` (un warning nuevo es
rojo); **toda sonda de auditoría va a `/tmp`**, nunca dentro del árbol; **todo** banco que escriba
`U`, `M`, sesiones o narrativa usa `tmp_path` y **nunca** toca `./storage` (AGENTS §16).

### 25.4 Coste R0-04

Todos los bancos de R1-05 son **nuevos**; el diferencial de R0-04 clasifica un test nuevo como
`VERDE` (`{nuevo, sin_cambio, cambiado_no_debil}`), así que **no** obligan a re-anclar
`tests/_regreso/linea_base.jsonl`. Lo que sí exige R0-04: **cero** tests preexistentes debilitados
(borrados, `xfail`-ados, saltados o con asertos perdidos) y **cero** supresiones ejecutables nuevas en
el diff (criterio semántico sobre AST, no por subcadena: R1-03 C-9). Los bancos **modificados** que
R1-05 declara (los de `Sesion._append`/`narrativa` por el `fsync`) son re-baselines que **conservan la
fuerza** (`cambiado_no_debil`): añaden el aserto de durabilidad, no lo relajan.

> **R1-05-138 (verificación por commit).** «Verde» es del **proceso**: cada commit del rango debe poder
> someterse a `git archive` + suite fuera del repo. Un commit rojo intermedio es admisible **sólo** si
> su mensaje dice en el cuerpo qué commit lo pone verde (`Refs:`/`Hasta:`, `AGENTS.md §4.1`). Antes de
> fusionar: *squash* del rango o constancia escrita de que conserva el histórico y sacrifica
> bisectabilidad. **Prohibido** fusionar en silencio.

---
## 26. Trazabilidad D14-D20

Esta sección es **histórica**: nada de lo anterior **depende** de leerla. Sirve para auditar de dónde
viene cada cláusula y para saber qué resolución de riesgo residual se cerró aquí y cuál quedó viva.

### 26.1 De qué decisión viene cada bloque de esta SPEC

Cada bloque normativo de §7-§20 hereda su decisión de origen de **D14-D20** (arquitectura C2-LITE
congelada). El mapa `bloque → decisión de origen → estado` está en
`.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-3-R1-05.md` y en las propias decisiones D14-D20;
**no** se reproduce (texto muerto). Lo que importa para leer esta SPEC: **nada de §0-§25 depende de
D14-D20** (§0.1 fija el núcleo K1-K6 como autoridad; §26 es sólo trazabilidad).

### 26.2 Riesgos residuales — resolución final

**Ningún RR arquitectónico queda abierto.** Todos los riesgos residuales heredados de D14-D20
(`RR-1..RR-6`, `RR-D15-1..6`, `RR-D16-1..5`, `RR-D17-1..4`, `RR-D18-1..4`, `RR-D19-1..5`,
`RR-D20-1..4`) están **resueltos** en esta SPEC o son **forma de API / módulo** (los `RR-1..RR-14`
de §20.5, todos con la semántica cerrada aquí). La tabla completa de resolución, con su decisión de
origen, está en `.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-3-R1-05.md`; **no** se reproduce.

Los únicos pendientes son **decisión de implementación** (forma de API o de módulo) o **diferidos
declarados con su ticket** (R1-06, R2, R9). Ver §20.5 y §4.2.

### 26.3 Findings de las rondas — todos cerrados

Los **41** findings de las rondas 3-9 (identificadores `F1..F8`, `M9..M11`, `B1..B8`, `M1..M2`,
`RF-1..RF-7`, `CF-1..CF-3`, `DF-1..DF-3`, `PF-1..PF-2`, `MF-1..MF-2`) están **cerrados** en las
secciones de esta SPEC. El índice completo, con la sección de cierre de cada uno, está en
`.scratch/r1-05-recon/ADJUDICACION-SPEC-R1-05.md`; **no** se reproduce aquí (texto muerto).

**Ronda 10 (Corrección 1, `SPEC-REVIEW` adversarial): los 18 findings F1-F18 se cierran en §26.5
con sus cláusulas corregidas. 0 findings abiertos; 0 blockers conocidos; 0 majors conocidos.**

**Ronda 11 (Corrección 2, `SPEC-REVIEW 2`): los 6 SF PARCIAL y los 17 findings PB-1..PB-17 se
cierran en §26.6. 0 findings abiertos; 0 blockers conocidos; 0 majors conocidos.**

**Ronda 12 (Corrección 3, `SPEC-REVIEW 3`): los 11 findings ST-1..ST-11 se cierran en §26.7, y la
SPEC se reorganiza en el **núcleo normativo K1-K6** (§0.1) con **una sola autoridad por concepto**.
0 findings abiertos; 0 blockers conocidos; 0 majors conocidos.**

### 26.4 Lo que esta SPEC **no** hereda de D14-D20

- **No** hereda el vocabulario de rondas (`B7`, `RF-1`, `CF-3`, `MF-2`) como requisito: aparece sólo
  en §26.
- **No** hereda ninguna cláusula del diseño C4 (la alternativa descartada en D14): `Rule B`, reaper
  P9, `evento_anterior_id`, `confirmado_en` y `turno_posible` **no existen** aquí.
- **No** hereda `ADMITIDO_LEGACY` (retirado por §12.2).
- **No** hereda el orden «dispatch → preflight» de D16 §13 (corregido por §13.2).
- **No** hereda la reapertura de sesión en colisión (`sesion.py:225-231`) como comportamiento
  permitido para la sesión del bootstrap (§12.6).
- **No** hereda `sesion.activar` ni un evento `sesion_activada` separado del `commit_event`: la
  activación es un efecto de unidad y `M` se escribe **una** vez (§13.1.2, revocación de F15).

### 26.5 Findings del `SPEC-REVIEW` adversarial — los 18, cerrados (Corrección 1)

> Fuente: `.scratch/r1-05-recon/VERIFICACION-SPEC-REVIEW-R1-05.md` y su adjudicación
> `.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-1-R1-05.md`. **Ninguno** exigió cambiar
> arquitectura: C2-LITE y D14-D20 siguen congeladas.

Los **18** findings `F1..F18` están **cerrados** en las secciones de esta SPEC. El índice completo
(finding → cláusula corregida → estado) está en `.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-1-R1-05.md`;
**no** se reproduce (texto muerto). Los cierres que afectan a la **forma vigente** de la SPEC están en
§26.5.1.

**Resultado: 18/18 CERRADOS · 0 BLOCKED-BY-ARCHITECTURE-CHANGE · 0 Critical · 0 Moderate.**

#### 26.5.1 Cláusulas normativas de la Corrección 1 — referencia

Las cláusulas normativas introducidas o reescritas por la Corrección 1 viven en §7-§20 (no hay
cláusulas fuera de ahí). El índice `SF → cláusula` está en
`.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-1-R1-05.md`; el inventario de ids vigente es el de
§26.7.1 y §0.1.

#### 26.5.2 Redacciones revocadas por la Corrección 1

Las redacciones de la v1 que la Corrección 1 revocó (con su cláusula vigente sustituta) están en
`.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-1-R1-05.md`. **No** se reproducen aquí: la SPEC
v4 no conserva texto muerto. Las revocaciones **vigentes** de esta ronda están en §26.7.2.

### 26.6 Findings del `SPEC-REVIEW` 2 (Corrección 2) — los 17, cerrados

> Fuente: `.scratch/r1-05-recon/VERIFICACION-SPEC-REVIEW-2-R1-05.md` (PASS A: 6 PARCIAL; PASS B:
> PB-1..PB-17) y su adjudicación en
> `.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-2-R1-05.md`. **Ninguno** exigió cambiar
> arquitectura: C2-LITE y D14-D20 siguen congeladas.

Los **6 SF PARCIAL** (SF-1, SF-2, SF-4, SF-6, SF-7, SF-16) y los **17** findings `PB-1..PB-17` están
**cerrados** en las secciones de esta SPEC. El índice completo (finding → cláusula corregida →
estado) está en `.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-2-R1-05.md`; **no** se reproduce
(texto muerto). Los cierres que afectan a la **forma vigente** de la SPEC están en §26.7.2.

**Resultado: 6 SF + 17 PB CERRADOS · 0 BLOCKED-BY-ARCHITECTURE-CHANGE · 0 Critical · 0 Moderate.**

#### 26.6.3 Secciones canónicas y cambios arquitectónicos

Las definiciones **normativas únicas** por tema quedan asentadas en: **A** esquema `EstadoPartida` (§7.1, §16),
**B** esquema `TurnoPendiente` (§7.2, §7.2.1, §7.2.3), **C** `Operacion`/`Suboperacion` (§7.3, §7.4),
**D** ciclo de vida (§9.11), **E** prueba/replay (§15, §7.2.3), **F** fronteras (§13.1 paso 4-bis, I-17),
**G** commit/preflight (§13), **H** bootstrap (§12), **I** admisión (§14.2), **J** FASE 0 (§11.3). El resto
de secciones **referencia** estas; no las redefine. La **Corrección 3** reasienta esta lista como el
**núcleo K1-K6** de §0.1, que la **sustituye** como índice de autoridad única.

**Cambios de arquitectura: 0.** C2-LITE intacta (D14-D20); sin segundo diario; unidad de atomicidad sin
cambio; una sola fuente de verdad (`M`); esquema `Evento` sin cambios; capítulo sigue en R2.

### 26.7 Findings del `SPEC-REVIEW` 3 (Corrección 3) — los 11, cerrados

> Fuente: `.scratch/r1-05-recon/VERIFICACION-SPEC-REVIEW-3-R1-05.md` (ST-1..ST-11) y su adjudicación
> en `.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-3-R1-05.md`. **Ninguno** exigió cambiar
> arquitectura: C2-LITE y D14-D20 siguen congeladas; el mecanismo circular de reconciliación se
> **borró**, no se parcheó; **no** se añadió un segundo diario, ni se movió la unidad de atomicidad,
> ni se añadió una segunda fuente de verdad.

#### 26.7.1 ST-1..ST-11 — estado y cláusulas

| # | finding (resumen) | sev. | cláusulas corregidas (K) | estado |
|---|---|---|---|---|
| ST-1 | ordinales: base/sentinel inconsistente; `+1` da el primer ordinal `1`; escena por `max(APPLIED)` | blocker | **K1 §7.2.2 R1-05-13bis** (una representación `next_*_seq`, base 0), §7.6 R1-05-22, §10.2, §20.3, §13.3, matriz H10/H11, I-22, G-28, C-57/C-58 | **CERRADO** |
| ST-2 | `CONTROL_NUEVA`: la cobertura aplica el offset de la sesión predecesora al stream objetivo | blocker | **K4 §7.2.4 R1-05-150** (`SessionFrontier`), §7.2 R1-05-8bis.3, §9.9, §13.1.3, matriz C7/C9, G-30, C-59 | **CERRADO** |
| ST-3 | sobre de replay sin dueño serializado; `after_state` hash-only | blocker | **K1 §7.2.3 R1-05-149** (sobre serializado), **K3 §15.1**, matriz A8/A9, C-48/C-60 | **CERRADO** |
| ST-4 | suboperación siempre `EVENT_BACKED`, pero `escena.transicionar` no emite evento | blocker | **K3 §7.4 R1-05-14bis/R1-05-153** (regla única de suboperación; escena `APPEND_BACKED` con su prueba), §15.5 fila 13, matriz H11, G-31, C-61 | **CERRADO** |
| ST-5 | `NOT_APPLIED` con acciones incompatibles (terminal/replay/omitir) | blocker | **K5 §9.3 R1-05-154** (clasificación → acción; un solo significado; aborto limpio de unidad), §9.11, §12.7, §15.4, G-14, C-48 | **CERRADO** |
| ST-6 | `N` ausente: lector estricto sin rama de fichero ausente | blocker | **K4 §7.2.4 R1-05-151** (ausencia por stream), §14.3 R1-05-95, matriz B10/B11/B12, C-62 | **CERRADO** |
| ST-7 | `reconciliar_fronteras` exige no-`U` pero necesita pruebas de `U` (circular) | blocker | **§16.5 R1-05-114/116** (`reconciliar_unidad_existente(U)`; mecanismo circular **borrado**), matriz J, G-32, C-65 | **CERRADO** |
| ST-8 | C-43 usa `U.sesion_id=None`, que ya no existe | major | §24 **C-43** (`sesion_predecesora_id`/`sesion_objetivo_id`) + barrido de C-*/G-* por campos retirados | **CERRADO** |
| ST-9 | PB-12 sin decisión única (rechazar vs enrolar `transicion_escena`) | major | **§13.3 R1-05-146bis** (una sola semántica: `narrativa.registrar` rechaza), G-23, C-56/C-63 | **CERRADO** |
| ST-10 | `campaña_id` público por familia delegado al PLAN | major | **§11.2 R1-05-47** (matriz de autoridad por familia), §20.5 RR-4, G-5, C-64 | **CERRADO** |
| ST-11 | §26.6.1 dice «§18 85 filas» vs 87 reales | minor | §18 (recuento único, matrices A-J = **91**), §25.1 DoD 6, I-2 | **CERRADO** |

**Resultado: 11/11 CERRADOS · 0 BLOCKED-BY-ARCHITECTURE-CHANGE · 0 Critical · 0 Moderate.**

#### 26.7.2 Redacciones **revocadas** por la Corrección 3

| redacción revocada | dónde vivía | cláusula vigente que la sustituye |
|---|---|---|
| ordinales con `*_seq_max` (último asignado = `n-1`) y asignación `seq_max + 1` | §7.2 tabla, §7.2.2 R1-05-13bis, §10.2 paso 4, §20.3 | **R1-05-13bis** (§7.2.2): ordinal **derivado** de `len(lista)`, base 0; sin contador persistido (DV-1) |
| `commit_event_orden == subop_seq_max == max(subop_seq APPLIED)` | §7.6 R1-05-22, §13.2 | **R1-05-22** (§7.6): `== len(suboperaciones) - 1` (o `0` sin subops), derivado del nº de inscripciones |
| «una suboperación **siempre** `EVENT_BACKED`» y «`Suboperacion` NO tiene `prueba_append`» | §7.4 R1-05-14bis | **R1-05-14bis/R1-05-153** (§7.4): una subop puede ser de las tres clases; la de escena porta su `prueba_append` |
| `escena.transicionar` como **operación** `APPEND_BACKED` que «registra el destino en la suboperación» | §13.3 R1-05-146 | **R1-05-146/R1-05-153**: es una **suboperación** `APPEND_BACKED` con su propia prueba |
| `NOT_APPLIED` «terminal» / «aborto limpio o commit parcial» como estados de operación mezclados | §9.3, §9.11, §15.4, §12.7, §15.3.1 | **R1-05-154** (K5 §9.3): un solo significado; el aborto limpio es decisión de **unidad**. El «commit parcial» queda **eliminado** por **§15.8 R1-05-161** (Corrección 5, FD-5) |
| `reconciliar_fronteras(campaña_id, confirmar)` con `pre-A: NO hay U` y apertura de `CONTROL_CIERRE` | §16.5 R1-05-116 | **R1-05-114/116** (§16.5): `reconciliar_unidad_existente(U)` sobre una `U` **existente**; sin `U` ⇒ fail-closed/R1-06 |
| «el PLAN decide la retirada/inyección de `campaña_id` **por familia**» como autoridad | §11.2 R1-05-47 | **R1-05-47** (§11.2): la **autoridad** está fijada por la matriz; el PLAN elige sólo la **forma** |
| dos vías para `transicion_escena` («rechazar **o** enrolar») | §13.3 R1-05-146bis | **R1-05-146bis**: **una** vía (rechazar en `narrativa.registrar`) |
| `U.sesion_id=None` en el oráculo de round-trip | §24 C-43 | **C-43**: `sesion_predecesora_id`/`sesion_objetivo_id` (esquema vigente) |
| «§18 85 filas» | §26.6 (histórico) | **§18** (recuento único, matrices A-J = 91) |

**Cambios de nomenclatura de esta corrección** (una sola semántica, un solo nombre):

| antes | ahora | motivo |
|---|---|---|
| `operation_seq_max` / `subop_seq_max` / contador `*_next_seq` | ordinal **derivado** de `len(lista)` (sin contador persistido) | el próximo ordinal libre se deriva, no se persiste aparte (DV-1, §7.2.2) |
| `fronteras_iniciales.sesion_bytes` (entero suelto) | `SessionFrontier(sesion_predecesora).byte_offset` | una frontera está **atada por identidad** a su stream (§7.2.4) |
| `reconciliar_fronteras` | `reconciliar_unidad_existente(U)` | la reconciliación exige una `U` **existente**; no es circular (§16.5) |
| `sobre_de_replay` (objeto conceptual) | campo serializado `replay_envelope` en el modelo dueño | un efecto ⇒ un dueño ⇒ un sobre serializado (DV-3, §7.2.3) |
| contador persistido de ordinales | ordinal **derivado** de `len(lista)` | se elimina la ventana de crash INTENT/contador (DV-1, §7.2.2) |

### 26.8 Findings de la verificación dirigida (Corrección 4) — los 8, cerrados

> Fuente: `.scratch/r1-05-recon/VERIFICACION-DIRIGIDA-SPEC-V4-R1-05.md` (DV-1..DV-8) y su adjudicación
> en `.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-4-R1-05.md`. **Ninguno** exigió cambiar
> arquitectura: C2-LITE y D14-D20 siguen congeladas; **no** se añadió un segundo diario, ni se movió
> la unidad de atomicidad, ni se añadió una segunda fuente de verdad.

| # | finding (resumen) | sev. | cláusulas corregidas (K) | estado |
|---|---|---|---|---|
| DV-1 | INTENT y contador en dos escrituras: SIGKILL entre ambas deja un estado inconstruible por `validar_U` | blocker | **K1 §7.2.2 R1-05-13bis** (ordinal **derivado**, sin contador persistido; publicación atómica), §7.2 tabla, §10.2, §13.1, §13.2.1.f-bis, §20.3, matriz H10/H11, I-22, G-28, C-57/C-58 | **CERRADO** |
| DV-2 | `SessionFrontier` objetivo «opcional» sin predicado de legalidad por tipo×fase | blocker | **K4 §7.2.4 R1-05-150bis** (existencia por `tipo_unidad` × fase), **K6 §9.12**, §13.2.1.c-bis, §7.2 R1-05-8bis | **CERRADO** |
| DV-3 | el sobre de replay no tiene campo serializado en el modelo dueño | blocker | **K1 §7.2.3 R1-05-149/7bis-uno** (`replay_envelope`, dueño único por efecto), §7.3/§7.4 (campo), **K3 §15.1**, §13.2.1.h, matriz A8, C-48/C-60 | **CERRADO** |
| DV-4 | regla activa «toda suboperación es `EVENT_BACKED`» contradice la escena `APPEND_BACKED` | blocker | **K3 §7.4 R1-05-14bis §15.1** (validación discriminada por clase), §13.2.1.f (regla universal **borrada**), G-31, C-61 | **CERRADO** |
| DV-5 | `op_padre` permitía interpretar que el padre duplica prueba/sobre de la hija | blocker | **K1 §7.3 R1-05-14ter** (relación sólo de pertenencia/orden; un efecto ⇒ un dueño ⇒ una prueba), §7.4 tabla, §13.2.1.f, K3 regla 1 | **CERRADO** |
| DV-6 | efecto «opcional» tras INTENT durable ⇒ `NOT_APPLIED` se salta y commitea | blocker | **K5 §9.3 R1-05-154** (todo efecto con INTENT es requerido; no hay `required: bool`; limpieza=unidad entera), §9.11 | **CERRADO** |
| DV-7 | reconciliación: apertura de `CONTROL_CIERRE` vs in-place; c-bis universal de dos sesiones | blocker | **§16.5 R1-05-114/116** (in-place sobre `U` existente, conserva tipo/`turno_tx_id`), §9.1 R1-05-23, §13.2.1.c-bis (por tipo×fase), matriz J, G-32, C-65 | **CERRADO** |
| DV-8 | K3 decía que todo efecto `EVENT_BACKED` lo posee una `Suboperacion`; el commit es de `U` | major | **K3 §15.1 R1-05-156** (efectos A de operación vs efecto B de commit de nivel de unidad), §9.12 regla 6, §13.1.1 | **CERRADO** |

**Resultado: 8/8 CERRADOS · 0 BLOCKED-BY-ARCHITECTURE-CHANGE · 0 Critical · 0 Moderate.**

**Ronda 13 (Corrección 5, `VERIFICACION-SOL-DV-SPEC-V5-R1-05`): los 6 findings FD-1..FD-6 y las
cuatro raíces de representación se cierran en §26.9 con sus cláusulas corregidas y sus oráculos.
0 findings abiertos; 0 blockers conocidos; 0 majors conocidos; 0 decisiones arquitectónicas.**

### 26.9 Findings de la verificación DV de la v5 (Corrección 5) — los 6, cerrados

> Fuente: `.scratch/r1-05-recon/VERIFICACION-SOL-DV-SPEC-V5-R1-05.md` (FD-1..FD-6, 6 blockers) y su
> adjudicación en `.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-5-R1-05.md`. **Ninguno** exigió
> cambiar arquitectura: C2-LITE y D14-D20 siguen congeladas; **no** se añadió un segundo diario, ni
> se movió la unidad de atomicidad, ni se añadió una segunda fuente de verdad, ni un sexto
> `tipo_unidad`.
>
> **Las CUATRO RAÍCES que resolvió esta ronda (no seis parches independientes):**
>
> | raíz | qué unifica | findings que cierra | cláusula canónica |
> |---|---|---|---|
> | **A** — un solo modelo de efecto | **una** representación durable discriminada (`EfectoPersistido`), `Operacion` con **dos** formas (contenedora pura / dueña de un efecto), `Suboperacion` con `efecto` obligatorio y las **tres** clases serializables | FD-1, FD-2 | **§7.3.1, §7.3.2, §7.4**, §15.1, §15.7, §13.2.1.f, §20.3 R1-05-163 |
> | **B** — matriz de sesión única | **una** tabla `tipo_unidad` × fase con predecesor / id objetivo **planificado** / frontera objetivo **materializada** separados | FD-3 | **§7.2.4 R1-05-150bis**, §13.2.1.c-bis, §10.2 paso 6, C-43, C-60h-bis, C-68 |
> | **C** — máquina de estados de efecto | clasificación ≠ acción; `NOT_APPLIED` **no** terminal; transición durable tras el replay; `APPEND` como único estado sin prueba (**estado retirado por la Corrección 7**: el enum es productivo y cerrado, §7.3.1 regla 3); **commit parcial eliminado** | FD-4, FD-5 | **§9.3 R1-05-154**, §15.7 R1-05-160, **§15.8 R1-05-161**, §13.1 paso 2, §9.11, G-14, G-36 |
> | **D** — un solo camino de reconciliación | **un** procedimiento de recuperación que vuelve al ciclo K2 y usa el **mismo** commit canónico; **cero** `estado_reconciliado`, **cero** payload alternativo | FD-6 | **§16.5 R1-05-116/R1-05-162**, §7.5 R1-05-19ter, matriz J6, G-37, C-71 |
>
> | # | finding (resumen) | sev. | cláusulas corregidas (K) | estado |
> |---|---|---|---|---|
> | FD-1 | `Suboperacion` admite `CREATE_BACKED` pero no tiene campo de prueba de creación | blocker | **K1 §7.3.1/§7.4 R1-05-159** (`EfectoPersistido` con unión discriminada; `PruebaCreate` real en subop), §13.2.1.f.3, G-38, C-66 | **CERRADO** |
> | FD-2 | el padre sin prueba de D5 no tiene representación construible (`Operacion` exige `clase`/`estado`; `preparar_operacion` exige `prueba`) | blocker | **K1 §7.3.2** (`efecto: EfectoPersistido \| None`; contenedora pura), **§20.3 R1-05-163** (dos constructores), §13.2.1.f.1, G-38, C-67 | **CERRADO** |
> | FD-3 | estados de sesión en conflicto (K4 exige id planificado; C-43 aceptaba ambos `None`; BEGIN construía frontier predecesor en bootstrap; matriz universal) | blocker | **K4 §7.2.4 R1-05-150bis** (tabla única por tipo × fase, con las **tres** magnitudes separadas), §13.2.1.c-bis, §10.2 paso 6, C-43, C-60h-bis, C-68 | **CERRADO** |
> | FD-4 | `NOT_APPLIED` era terminal durable pero K5 regresaba replay + reclasificación sin transición durable a `APPLIED` | blocker | **K5 §9.3 R1-05-154** (ventana de crash post-replay/pre-`fsync` **obligatoria**, re-adjudicación primero, sin segundo replay), G-36, C-69 | **CERRADO** |
> | FD-5 | «commit parcial declarado» permitido con INTENT durable | blocker | **§15.8 R1-05-161** (el commit parcial **se borra**), §9.3 R1-05-154 (f), §13.1 paso 2, §9.11 paso 0, §7.2.3 regla 4, §7.3 R1-05-17, §15.3.1 R1-05-104, matrices A9/B6, C-36, C-48, C-70 | **CERRADO** |
> | FD-6 | reconciliación: K2 normal vs §16.5 (`estado_reconciliado`, payload/evento propios) ⇒ dos acciones para el mismo commit | blocker | **§16.5 R1-05-116/R1-05-162** (procedimiento, mismo commit canónico, sin evento propio), §7.5 R1-05-19ter (`estado_reconciliado` **revocado**), matriz J6, G-37, C-71 | **CERRADO** |
>
> **Resultado: 6/6 CERRADOS · 0 BLOCKED-BY-ARCHITECTURE-CHANGE · 0 Critical · 0 Moderate.**
> La evidencia no normativa de esta ronda es
> `.scratch/r1-05-recon/SIMULACION-FD-SPEC-V6-R1-05.md` (escenarios F1-F6, uno por finding).
>
> **Redacciones y campos REVOCADOS por la Corrección 5** (no se conservan como texto vigente):
>
> | redacción / campo revocado | dónde vivía | cláusula vigente que lo sustituye |
> |---|---|---|
> | `Operacion.clase` / `Operacion.estado` / `Operacion.prueba` / `Operacion.prueba_append` / `Operacion.replay_envelope` como campos **hermanos** (y por tanto obligatorios) | §7.3 tabla, §9.9 paso 3, matriz A8, §15.1 | **§7.3.2**: un único campo `efecto: EfectoPersistido \| None` |
> | `Suboperacion.clase` / `estado` / `prueba` / `prueba_append` / `replay_envelope` como campos **hermanos** | §7.4 tabla, §20.3 paso 3 | **§7.3.1/§7.4**: un único campo `efecto: EfectoPersistido` |
> | `preparar_operacion(clase, nombre, prueba, artefactos)` (prueba obligatoria) | §20.3 | **R1-05-163**: `preparar_operacion_contenedora(...)` y `preparar_operacion_efecto(...)` |
> | `C-43` con `sesion_predecesora_id=None` **y** `sesion_objetivo_id=None` como nullable legítimos | §24 C-43 | **C-43** reformulado (nullable legítimo real) + **C-60h-bis** para la fila legal de bootstrap |
> | el `BEGIN` construyendo una frontera de predecesor con `id=sesion_predecesora_id` y offset `null`/`0` en bootstrap | §10.2 paso 6 | **§10.2 paso 6**: si `sesion_predecesora_id == null` la frontera **no se construye** |
> | `estado_reconciliado` como tipo de `commit_event` y como evento de recuperación | §7.5 tabla, §9.1 R1-05-23, §16.5 paso 3/4, §23.2 | **§7.5 R1-05-19ter** (revocado) + **§16.5 R1-05-116** (el commit es el canónico de la unidad) |
> | «aborto limpio de la unidad **o** commit parcial declarado» | §7.2.3 regla 4, §7.3 R1-05-17, §9.3, §9.10, §15.3.1 R1-05-104, matriz A9/B6, C-36, C-48 | **§15.8 R1-05-161**: replay exacto, o aborto de **unidad**, o `RECOVERY_REQUIRED`. **No** hay commit parcial |
> | `NOT_APPLIED` «terminal» con replay sin transición durable a `APPLIED` | §9.3 tabla y máquina, §9.11 paso 3 | **§9.3 R1-05-154** (re-adjudicación **durable** obligatoria + ventana de crash post-replay) |
> | la matriz de sesión universal (dos columnas, sin fila por tipo×fase) | §7.2.4 R1-05-150bis (v5) | **R1-05-150bis** (v6): **siete** filas, con predecesor / id planificado / frontera materializada **separados** |

---

**Ronda 14 (Corrección 6, `VERIFICACION-SOL-FD-SPEC-V6-R1-05`): los 8 findings SD-1..SD-8 se
cierran en §26.10 con sus cláusulas corregidas y sus oráculos. 0 findings abiertos; 0 blockers
conocidos; 0 majors conocidos; 0 decisiones arquitectónicas.**

### 26.10 Findings de la verificación FD de la v6 (Corrección 6) — los 8, cerrados

> Fuente: `.scratch/r1-05-recon/VERIFICACION-SOL-FD-SPEC-V6-R1-05.md` (SD-1..SD-8: **8
> Blocker/Critical + 1 Major**) y su adjudicación en
> `.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-6-R1-05.md`. **Ninguno** exigió cambiar
> arquitectura: C2-LITE y D14-D20 siguen congeladas; **no** se añadió un segundo diario, ni se movió
> la unidad de atomicidad, ni se añadió una segunda fuente de verdad, ni un sexto `tipo_unidad`, ni
> un evento propio de recuperación. Esta ronda es **eliminación**: la SPEC **encoge** y ninguna
> cláusula contradictoria sobrevive fuera de §26 (histórico).
>
> | # | finding (resumen) | sev. | cláusulas corregidas (K) | estado |
> |---|---|---|---|---|
> | SD-1 | `R1-05-14bis` decía «una `Suboperacion` **exactamente en dos casos** … no hay un tercer caso», excluyendo `CREATE_BACKED`; el schema lo admitía pero no había camino normativo | blocker | **K1 §7.4 R1-05-14bis** (regla única: **un** efecto, **tres** clases) + **§7.4 R1-05-159bis** (productor normativo de la suboperación) + §13.2.1.f.2 + §20.3 + G-38 + C-66 | **CERRADO** |
> | SD-2 | `R1-05-160` creaba padre contenedor puro y a la vez la validación de `APPEND` exigía `padre.efecto.clase == EVENT_BACKED` ⇒ contenedora pura inválida | blocker | **K1 §7.4 R1-05-14bis** (la legalidad la decide `Suboperacion.efecto`) + **§13.2.1.f.2** reescrita (sin dependencia del padre) + §13.2.1.f-ter + §15.7 R1-05-160 + G-38 + C-67 | **CERRADO** |
> | SD-3 | la subop se inscribía sin prueba, se despachaba y sólo después se completaba: crash intermedio ⇒ efecto sin `event_id`/prueba/sobre durables | blocker | **K1 §15.7 R1-05-160** (subop **completa** en UNA escritura **antes** del despacho) + §9.6 R1-05-160 + §9.6.1 paso 4 + §20.3 + **estado `APPEND` retirado** del protocolo + G-38 + C-73 | **CERRADO** |
> | SD-4 | sin dueño serializado de la frontera objetivo; `fronteras_iniciales` era la única fotografía; la fórmula «OBJETIVO (predecesor)» mezclaba `S1`/`S2` | blocker | **K1 §7.2** (`sesion_predecesora_frontier`, `sesion_objetivo_frontier`) + **K4 §7.2.4 R1-05-150bis** (dueño por concepto) + §13.2.1.c-bis + **§13.1 paso 4-bis y §13.1.3** (cobertura objetivo exclusiva) + §7.2 R1-05-8bis.3 + §10.2 + G-30/G-39 + matriz C7/C9/G8 + C-59 | **CERRADO** |
> | SD-5 | §7.2.3 regla 4 ordenaba «`NOT_APPLIED` ⇒ ejecutar el sobre» **antes** de re-adjudicar ⇒ doble replay en la ventana de crash | blocker | **K5 §9.3 R1-05-154** (`RECUPERAR_EFECTO`: re-adjudicar SIEMPRE primero) + §7.2.3 regla 4 + §9.11 paso 3 + §12.7 O1-O8 + §16.5 paso 5 + G-40 + C-74 | **CERRADO** |
> | SD-6 | «la segunda `NOT_APPLIED`; el COMMIT cierra» y la matriz H11 permitían commitear con un efecto inscrito `NOT_APPLIED` | blocker | **K5 §9.3** (gate de `PREPARE`) + **§13.2.1.e-bis** (`PREPARED` ⇒ todos `APPLIED`) + §9.8/§9.10 reescritos + **matriz H11** reescrita (bloquea) + C-70 | **CERRADO** |
> | SD-7 | `aborto_limpio_permitido(U)` incluía «la política lo permite» sin definirla ⇒ dos acciones para el mismo disco | major | **K5 §9.3** (predicado **cerrado**: set de tipos + cinco observables) + §12.7 R1-05-72 + G-41 + C-72 | **CERRADO** |
> | SD-8 | J5 rechazaba la `U` que la reconciliación exige; el paso 11 evitaba el `turno_base + 1`; §23.2 reintroducía un «evento propio de recuperación» | blocker | **§16.5 R1-05-116/162** (final único: volver al K2 normal, reglas de su tipo intactas) + **matriz J5** reescrita + §23.2 + H11 + G-37 + C-75 | **CERRADO** |
>
> **Resultado: 8/8 CERRADOS · 0 BLOCKED-BY-ARCHITECTURE-CHANGE · 0 Critical · 0 Moderate.**
> La evidencia no normativa de esta ronda es
> `.scratch/r1-05-recon/SIMULACION-SD-SPEC-V7-R1-05.md` (escenarios S1-S8, uno por finding).
>
> **Redacciones y campos REVOCADOS por la Corrección 6** (no se conservan como texto vigente):
>
> | redacción / campo revocado | dónde vivía | cláusula vigente que lo sustituye |
> |---|---|---|
> | «hay una `Suboperacion` **exactamente** en dos casos … **No hay** un tercer caso» | §7.4 R1-05-14bis | **R1-05-14bis** (§7.4): un efecto ⇒ una de **tres** clases; `CREATE_BACKED` con camino normativo propio (R1-05-159bis) |
> | «la legalidad de una subop depende de que el padre tenga `efecto.clase == EVENT_BACKED`» | §13.2.1.f.2, §7.4 | **R1-05-14bis** (§7.4) + **§13.2.1.f.2**: la legalidad la da `Suboperacion.efecto` |
> | «la subop nace SIN prueba (`estado: "APPEND"`); la prueba se publica en la misma escritura que la operación del lote» | §9.6 R1-05-160, §15.7, §20.3 | **R1-05-160** (§15.7): la subop se publica **completa** antes del despacho; el estado `"APPEND"` está **retirado** del enum productivo (§7.3.1 regla 3, Corrección 7) |
> | «desde el `SessionFrontier` de la sesión OBJETIVO (predecesor)» | §7.2.4 R1-05-152, §13.1 paso 4-bis | **R1-05-152/§13.1 paso 4-bis**: `U.sesion_objetivo_frontier`, stream objetivo exclusivo |
> | «`fronteras_iniciales` es el dueño de la frontera objetivo» | §7.2, §10.2, §13.1 | **§7.2** (`sesion_objetivo_frontier`) + **R1-05-150bis** |
> | «`NOT_APPLIED` ⇒ se ejecuta exactamente el sobre» (sin re-adjudicar antes) | §7.2.3 regla 4, §9.11 paso 3, §12.7, §16.5 paso 5 | **R1-05-154** (K5 §9.3): **`RECUPERAR_EFECTO`** (re-adjudicar primero) |
> | «la segunda `NOT_APPLIED`; el COMMIT cierra la frontera con una `tool_call` registrada» | §9.8 | **§9.8/§9.10**: la segunda es requerida ⇒ `APPLIED` o no hay COMMIT (SD-6) |
> | «`aborto_limpio_permitido(U)` … (5) la política lo permite» | §9.3 R1-05-154 | **R1-05-154** (K5 §9.3): predicado cerrado con set de tipos (SD-7) |
> | «J5: hay `U` presente ⇒ `RECHAZADO`» (aplicado a la reconciliación de evidencia propia) | §18.11 matriz J5 | **matriz J5**: la `U` presente es la **entrada** de la reconciliación; el rechazo es de la vía legada |
> | «su **evento propio de recuperación**, su comando y sus tests» | §23.2 | **§23.2**: R1-06 recibe la primitiva **sin** evento propio; el commit es el canónico de la unidad |
> | «M.turno NO cambia» en el paso 11 de la reconciliación | §16.5 R1-05-116 | **R1-05-116/162**: el `TARGET` se recomputa con las reglas de **SU** clase (`NORMAL` ⇒ `turno_base + 1`) |

### 26.11 Findings de la verificación SE de la v8 (Corrección 8) — los 4, cerrados

> **Nota de namespace.** Los identificadores **SF-1..SF-4** de esta sección son de la **Corrección 8**
> (`VERIFICACION-SOL-SE-SPEC-V8`). Son **distintos** de los `SF-1..SF-18` de la **Corrección 1**
> (§26.5, PB/SF del `SPEC-REVIEW` adversarial) y de `SF-7`/`SF-11`/`SF-12`/`SF-18` citados en el
> cuerpo normativo: coinciden en el prefijo, no en el hallazgo. Cuando el lector vea «SF-n» junto a
> `modo_replay`, `subop_id`, `byte_offset`/cabecera o G-37, es esta ronda.

> Fuente: `.scratch/r1-05-recon/VERIFICACION-SOL-SE-SPEC-V8-R1-05.md` (SF-1..SF-4: **3 Blocker/Critical
> + 1 Major**, `lean: nothing to cut`) y su adjudicación en
> `.scratch/r1-05-recon/ADJUDICACION-SPEC-CORRECCION-8-R1-05.md`. **Ninguno** exigió cambiar
> arquitectura: C2-LITE y D14-D20 siguen congeladas. Esta ronda es **quirúrgica**: reordenación de
> construcción (SF-1), estrechamiento de una regla de validador (SF-2), corrección del guard (SF-4)
> y **alineación del residuo R1-05-104** (SF-3, **reencuadrado**).
>
> | # | finding (resumen) | sev. | cláusulas corregidas (K) | estado |
> |---|---|---|---|---|
> | SF-1 | `preparar_suboperacion` recibía un `EfectoPersistido` ya sellado cuyo `replay_envelope.identidad` contenía un `subop_id` que el productor calculaba **después** ⇒ ciclo imposible | blocker | **K1 §7.4 R1-05-159bis** (orden normativo único; identidad derivada **antes** de sellar el sobre), §9.6 R1-05-160, §20.3 (API + secuencia + R1-05-159bis.1), §9.6.1 paso 4, §15.7, §13.2.1.f.4-bis (invariante), G-38, C-66, C-67 | **CERRADO** |
> | SF-2 | §13.2.1.c-bis exigía `target.byte_offset == len(cabecera)` para **toda** unidad; un `NORMAL` con `F > header length` era rechazado | blocker | **§13.2.1.c-bis** (dos casos: sin rotación = frontera medida del predecesor, NO header length; nueva sesión = header sólo en el instante de la creación, luego avanza), §7.2.4 R1-05-150 regla 2 / R1-05-150bis reglas 1 y 3 + tabla, §10.2 paso 6-bis, §12.6 R1-05-66, G-39, C-59, C-43 | **CERRADO** |
> | SF-3 | C-60c/§13.2.1.h hacían `INVALID` un efecto sin sobre completo, mientras K5/C-72 exigían `unlink U` para el CLASE-A clean-abortable con todos los efectos `NOT_APPLIED` no replayables ⇒ el estado no llegaba a la regla de precedencia | blocker | **K1 §7.2.3 R1-05-149** (`modo_replay`: dos formas), §7.3.1 regla 4, §7.2.3 R1-05-7bis reglas 1 y 3, §7.3 R1-05-17, **§15.3.1 R1-05-104** (representación durable + productor), §13.2.1.f.3/f.6/h, **K5 §9.3** (tabla + `replayable(efecto)` + precedencia), §9.11, §12.7 R1-05-72, matriz A9/A9-bis/B6, C-36, C-48, C-60c, C-72, G-19, G-34, G-41 | **CERRADO** |
> | SF-4 | G-37 decía «la reconciliación no apenda `S`/`N`», pero el replay exacto del `APPEND` original sí escribe `S`/`N` (R1-05-166) | major | **G-37** (distingue ORIGEN DE LA MUTACIÓN) | **CERRADO** |
>
> **Resultado: 4/4 CERRADOS · 0 BLOCKED-BY-ARCHITECTURE-CHANGE · 0 Critical · 0 Moderate.**
> Evidencia no normativa: `.scratch/r1-05-recon/SIMULACION-SF2-SPEC-V9-R1-05.md` (F1-F7) y la
> revalidación productor→validador P1-P11 en `VERIFICACION-SPEC-CORRECCION-8-R1-05.md`.
>
> **Redacciones y campos REVOCADOS por la Corrección 8** (no se conservan como texto vigente):
>
> | redacción / campo revocado | dónde vivía | cláusula vigente que lo sustituye |
> |---|---|---|
> | «`preparar_suboperacion(op_id, *, nombre, efecto: EfectoPersistido, artefactos)` — el `efecto` llega YA construido» (exige al llamador una identidad no asignada) | §7.4 R1-05-159bis, §9.6 R1-05-160, §20.3 | **R1-05-159bis/SF-1**: el productor recibe clase + datos y **deriva la identidad antes de sellar el sobre** |
> | «su `byte_offset` es la **longitud REAL de SU cabecera**» (regla universal) | §13.2.1.c-bis, §7.2.4 R1-05-150bis | **§13.2.1.c-bis/SF-2**: sin rotación ⇒ frontera **medida** del predecesor; nueva sesión ⇒ cabecera **sólo** en el instante de la creación |
> | «sin el sobre es el residuo declarado de R1-05-104» / «la misma distinción que usan A8 (con sobre) y A9 (sin sobre)» (residuo inferido por **ausencia**) | §9.3 R1-05-154 | **R1-05-149/§13.2.1.h**: el residuo se **declara** (`modo_replay = "RESIDUO_NO_REPLAYABLE_R1_05_104"`); un sobre ausente o `REPLAYABLE` incompleto es **`INVALID`** (corrupción) |
> | «la reconciliación … no apenda `S`/`N`» (sin excepción) | G-37 | **G-37/SF-4 + R1-05-166**: `RECONCILIATION-OWNED WRITES = 0`, pero el **replay exacto de un efecto original** puede escribir `S`/`N`; el guard distingue el **origen** de la mutación |

### 26.12 Representación durable del residuo R1-05-104 (Corrección 8 — SF-3)

> **Por qué es representación, no semántica nueva.** R1-05-104 ya **decidía** que una escritura
> `APPEND_BACKED` cuyos bytes no puedan sellarse antes del efecto se **declara** no replayable
> («se declara» implica una decisión durable). Hasta v8 esa decisión sólo se **expresaba** por la
> **ausencia** del sobre (matriz A9 «ausencia de sobre»; R1-05-17 usaba la misma ausencia), lo que la
> hacía **indistinguible** de un efecto corrupto con el sobre perdido. `modo_replay` es la
> **representación explícita** de esa decisión ya tomada: **no** cambia **cuándo** existe el residuo,
> ni sus condiciones, ni su resolución (K5 §9.3).
>
> **Mínimo discriminador.** Un campo `modo_replay` dentro de `replay_envelope` (§7.2.3 R1-05-149):
> `REPLAYABLE` (FORMA A) | `RESIDUO_NO_REPLAYABLE_R1_05_104` (FORMA B). **No** se añade una segunda
> clase, un sexto `tipo_unidad`, un segundo diario, ni un evento propio: es un campo del sobre que ya
> existía en `U`.
>
> **Discriminación residuo vs corrupción (la clave).** `replay_envelope == null` ⇒ **`INVALID`
> siempre**. El residuo es un sobre **presente** con `modo_replay` del enum y payload de replay nulo;
> un sobre `REPLAYABLE` incompleto (campo obligatorio de su clase ausente) ⇒ **`INVALID`**
> (fail-closed), **nunca** degradado a clean-abort.
>
> **Impacto arquitectónico: NO.** `modo_replay` vive dentro del sobre serializado de `U` (C2-LITE,
> un solo artefacto y un solo escritor); D14-D20 no modelan `EfectoPersistido` ni `replay_envelope`
> (grep en las nueve decisiones = 0 ocurrencias), así que **no** se altera ninguna decisión de
> C2-LITE.

---

**Veredicto del autor: `LISTA PARA SOL SF CLOSURE`.**

Arquitectura congelada en **C2-LITE** (intacta: las Correcciones 1-8 **no** cambiaron
ninguna decisión de D14-D20); esta SPEC consolida D14-D20 en un documento autocontenido, con todos
los RR arquitectónicos resueltos (§26.2), los 41 findings de las nueve rondas cerrados (§26.3), los
**18** findings de la Corrección 1 cerrados (§26.5), los **17** de la Corrección 2 cerrados (§26.6),
los **11** de la Corrección 3 cerrados (§26.7), los **8** de la Corrección 4 (DV-1..DV-8) cerrados
(§26.8), los **6** de la Corrección 5 (FD-1..FD-6, resueltos por **cuatro raíces** de representación)
cerrados (§26.9), los **8** de la Corrección 6 (SD-1..SD-8) cerrados (§26.10), los **7** de la
Corrección 7 (SE-1..SE-7) cerrados y los **4** de la Corrección 8 (SF-1..SF-4, con SF-3 reencuadrado
como **representación durable** del residuo de R1-05-104, no como semántica nueva) cerrados (§26.11);
la representación del residuo se documenta en §26.12. La SPEC se organiza
en el **núcleo K1-K6** (§0.1): **una sola autoridad normativa por concepto**, sin cláusulas activas
que la contradigan.
El siguiente artefacto es el **PLAN**, que **NO se ha escrito**.
