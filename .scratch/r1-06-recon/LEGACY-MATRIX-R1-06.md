# LEGACY-MATRIX R1-06 — fallbacks, clases de estado y atomicidad

> Recon R1-06. Clases **justificadas por autoridad/código**; ninguna inventada.
> Base `fc3b16b`. `mtime`-based = cualquier heurística «el más reciente».

---

## 1. Inventario de fallbacks / caminos degradados

| ID | fallback / camino | path | por qué existe | quién lo usa | riesgo | owner phase | retirable en R1-06 |
|---|---|---|---|---|---|---|---|
| **FB-1** | `Sesion.ultima` (por `mtime`, el más reciente) | `src/dm_agent/persistencia/sesion.py:456-465` | la REPL original no tenía `M`; «continuar» tomaba la última sesión | `bucle.py:663` (`continuar_ultima`); fallback de arranque | **alto**: mtime global mezcla campañas y elige por reloj, no por autoridad | **R1-06** (spec §4.2 `:300`, §14.4 `:3871`) | **SÍ** |
| **FB-2** | `campaña_activa` legacy de `config/proyecto.json` | `src/dm_agent/estado/resolucion_campana.py` (paso 3, `campaña_activa_legacy`) | precedencia transitoria R1-04 mientras el storage real es todo legacy | resolver → borde de arranque; hoy fija `campana_demo` | **alto**: tolera campaña no registrada (sin `meta.json`); mantiene vivo el arranque sobre storage legacy | **R1-06** (`docs/ARQUITECTURA.md:66`) | **SÍ** (tras registrar las campañas) |
| **FB-3** | Sesión histórica sin cabecera de apertura (pre-R1-04) | `sesion.py::campaña_de_apertura → None`; `bucle.py:678-685` | sesiones anteriores a R1-04 no llevaban `campaña_id` | `continuar_ultima` (aviso stderr y sigue) | **medio**: puede continuar una sesión de campaña no verificada | R1-04/W6; residuo | TBD (depende de FB-1) |
| **FB-4** | Fronteras `null` (UNKNOWN) en `M` v2 migrado de v1 | `esquemas/estado.py:69-83` (defaults `None`) | `null` = DESCONOCIDO ≠ `0` = vacío confirmado | modelo/gate; nunca se «prueba» | **alto**: sin prueba ⇒ el manifest no es admisible | **R1-06** (spec §16.4/§16.5) | N/A (se reconcilia o se falla cerrado) |
| **FB-5** | Defaults pydantic del esquema (`fase_actual=exploracion`, `turno=0`, …) | `esquemas/estado.py:62-66` | forma v2 / fixture | construcción de modelos | bajo | R1-05 | NO (no es legacy) |
| **FB-6** | Camino directo `transiciones=None` (mutación sin conmutador) | `nucleo/mutaciones.py:18,313` | fixtures e historia previa | tests; prohibido en borde productivo | **medio**: vía de escritura sin pendiente/evento | R1-05 (§19.6, cerrado en producción) | NO (fixture-only, declarado) |
| **FB-7** | Bootstrap implícito de clase A | `arranque.admitir_unidad` → `BOOTSTRAP_REQUERIDO` | arranque de storage demostrablemente nuevo | `bucle._arranque_normativo` | bajo (predicado P1-P8) | R1-05 | NO (comportamiento vigente) |
| **FB-8** | Reparación/retiro manual (por `rm`) de `meta.json` ilegible | `AGENTS.md §16`; mensaje `resolucion_campana.py:…` «reparación pendiente (R1-05)» | no existe tool de reparación | operador humano | **medio**: `rm` manual sin tool; mensaje apunta a R1-05 pero R1-05 **no** lo implementó | **AMBIGUO** (R1-03 D-5 → R1-05; R1-05 handoff PLAN `:1544` → R1-06) | **TBD — decisión humana** |
| **FB-9** | `storage/personajes/` top-level vacío | `storage/personajes/` | layout anterior a `campañas/<id>/fichas/` | ninguno (0 ficheros) | bajo | legacy pre-R1 | TBD (limpieza no funcional) |

**Fallbacks activos hoy** (product-path): FB-1, FB-2, FB-3, FB-4, FB-7. FB-5/FB-6 son de fixture/forma.

---

## 2. Matriz legacy → current (clases justificadas)

| clase | descripción | detect (código) | backup? | migrate? | recover? | fail-closed? | schema final | retry idempotente |
|---|---|---|---|---|---|---|---|---|
| **L0 fresh current** | storage demostrablemente vacío, sin `M`/`U`/historia | `es_storage_nuevo_bootstrapeable` (P1-P8) | N/A | no | bootstrap (R1-05) | si no es clase A | `M` v2 recién creado | sí (bootstrap retry) |
| **L1 current clean** | `M` v2 + fronteras, `U` ausente, `E/N/S` casan | `admitir_unidad` → `ADMITIDO` | no | no | no | si prefijo/ancla no casa | `M` v2 | N/A |
| **L2 current + `U`** | `M` v2 + `U` presente y válida | `admitir_unidad` → `RECUPERAR` | no | no | **R1-05** (`recuperar_unidad`) | si `U` INVALID | `M` v2 (commit) | sí (exactly-once) |
| **L3 legacy sin `meta.json`** | campaña real sin registro, sin `M`, con historia (`E/N/fichas/combates`) | `es_storage_nuevo_bootstrapeable` = **False**; `validar_registrada` → «migración (R1-06)» | **sí** (pre-mutación) | **sí** (registro `meta.json`) | **sí** (bootstrap/reconciliación legada) | si historia no demostrable | `M` v2 + `meta.json` v1 | **exigido** (no doble registro) |
| **L4 `M` v1** | `estado_partida.json` `version_schema=1` | gate `EstadoPartida._validar_version`; `admitir_unidad` → `RECOVERY_REQUIRED` | **sí** | **sí** (`001`, forma) | **sí** (política R1-06 para las fronteras `null`) | si no migrable | `M` v2 | sí (migrador idempotente) |
| **L5 `M` v2 migrado (fronteras `null`)** | v2 con offsets/huellas `null`, sin prueba | `admitir_unidad` → `RECOVERY_REQUIRED`; `reconciliar_unidad_existente` → `RECHAZADO(legado)` | **sí** | no (ya v2) | **sí** (reconciliación histórica R1-06) | si historia no demostrable | `M` v2 con fronteras reconciliadas o fallo | **exigido** |
| **L6 selector legacy** | sin `seleccion_campana.json`, con `campaña_activa` | `resolver_campaña` paso 3 → `via="legacy"` + aviso | no | no (arranque) | no | si valor no es id | `seleccion_campana.json` v1 (si se persiste) | N/A |
| **L7 sesión histórica** | `.jsonl` sin cabecera `{"tipo":"sesion"}` | `campaña_de_apertura` → `None` | no | no | continuar con aviso | no (aviso) | sesión sin cabecera (append-only) | N/A |
| **L8 historia corrupta** | `E`/`N`/`S` inválido, prefijo/ancla sustituido, `M` ilegible | `validar_estructura_fisica`, `verificar_prefijos_confirmados`, `leer_m` | no toca | no | **no** | **SÍ** (fail-closed) | sin cambios | N/A |
| **L9 migración interrumpida** | backup presente, parte del árbol migrado, parte no (mixed-schema) | **no definido hoy** | backup ya hecho | reanudar | **sí** | si ambigüedad | ? (decisión de wave) | **exigido** |

**Cobertura real**: L3 es el estado de las **4 campañas reales**. L4/L5 son sintéticos (0 `M` en
storage). L0/L1/L2/L6/L7/L8 tienen cobertura de tests R1-05. **L9 no tiene detección ni comportamiento
definido.**

---

## 3. Invariantes de atomicidad para la migración (heredadas vs nuevas)

| invariante | ¿ya heredada de R1-05? | detalle |
|---|---|---|
| backup **antes** de toda mutación | **sí** (primitiva §19.7; migrador `001`) | `migrar_archivo` copia y verifica sha256 del backup antes de escribir |
| verificación del backup antes de retirar/reemplazar | **sí** (`001`) | `hashlib.sha256(backup) == sha256(original)` |
| escritura atómica `tmp + fsync + replace` | **sí** (`estado/io._escribir_json_atomico`, `os.replace`) | la migración de archivo del `001` usa `tmp` + `replace` |
| publicación de versión/marcador | **parcial** | `001` publica `version_schema=2`; **no** hay marcador de migración de campaña (registro) |
| retry idempotente | **sí** (payload y archivo) | `001` es idempotente en payload y no reescribe si ya es v2 |
| crash a mitad de migración | **parcial** | `001` cubre archivo único; **no** hay transacción de campaña/multi-fichero |
| rollback o forward recovery | **no** | no existe hoy política de rollback; forward implícito sólo si el backup+idempotencia bastan |
| aislamiento entre campañas | **sí** en bootstrap/recovery (por campaña objetivo) | pendiente de replicar en la migración de registro (L3) |

**Nuevos requisitos R1-06** (no cubiertos por R1-05): transacción de **campaña** (registro +
eventual `M`), **marcador** de campaña migrada, recuperación de **L9**, y **consumo/verificación de
backups** como API productiva.

---

## 4. Riesgos específicos de la matriz

- **L3 con historia parcial** es el caso real: decidir qué es «historia demostrable» sin `M` y sin `U`
  es la decisión de producto central de R1-06 (no la resuelve ningún predicado existente).
- **FB-1 + FB-2 juntos** (mtime + campaña no registrada) son la vía por la que hoy arranca
  `campana_demo` (sin `meta.json`): retirarlos sin registrar las campañas rompe el arranque real.
- **L9 (mixed-schema)** no tiene hoy detección: una migración interrumpida podría quedar
  silenciosamente a medias si no se introduce un marcador.
