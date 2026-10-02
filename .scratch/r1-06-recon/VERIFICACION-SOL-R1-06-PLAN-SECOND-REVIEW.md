# VERIFICACIÓN SOL — R1-06 SECOND PLAN REVIEW (closure de C-1 + M-1…M-7)

> Reviewer adversarial de cierre. **PLAN REVIEW ONLY.** Base `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823`
> (`main`). R1-05 FROZEN. No se edita PLAN, adjudicación, recon, ni la review ROJA previa.
> Único artefacto creado: este fichero.

---

## 0 — Preflight

| comprobación | resultado |
|---|---|
| `git rev-parse HEAD` | `fc3b16b03fd52c8fc02e2c925ff309e2b23ec823` ✅ |
| `git branch --show-current` | `main` ✅ |
| `git diff -- src/` | vacío ✅ |
| `git diff -- tests/` | vacío ✅ |
| `git diff -- docs/` | vacío ✅ |
| `git diff --cached --stat` | vacío (0 staged) ✅ |

Storage real re-verificado (read-only): 4 campañas, 0 `M`, 0 `meta.json`, 0 selector. Las 4 tienen
`eventos.jsonl` con `timestamp`, por lo que `creado_en` es derivable en los 4 casos reales.

---

## 1 — Veredicto

# 🔴 R1-06 SECOND PLAN REVIEW — RECHAZADA

**0 Critical · 2 Moderate.**

- **R-1 (REOPENED C-1 / NEW guard gap):** la integración del writer administrativo con la guarda de
  auditoría existente (G-L / G-E1) está incompleta y es contradictoria con el invariante
  «exactamente un escritor por patrón».
- **R-2 (REOPENED M-2):** falta la tabla de evidencia por campo de `EstadoPartida` que la corrección
  declara cerrada; el PLAN sólo tabula campos de `Campaña`. Sin ella, W3/W4 debe inventar qué campos
  current son publicables ⇒ riesgo de `M` parcial.

M-1, M-3, M-4, M-5, M-6, M-7 sí quedan cerradas.

---

## 2 — Findings

### R-1 — Integración del writer administrativo con G-L / G-E1 incompleta y contradictoria (C-1 parcialmente abierto)

- **ID:** R-1
- **severity:** MODERATE
- **original finding:** C-1 (CRITICAL en la primera review: «W2 no tenía writer válido … o violar G-L»).
- **tipo:** REOPENED FINDING (una mitad de C-1) + NEW guard gap.
- **authority:**
  - `AGENTS.md §8` (ninguna ruta no-tool modifica estado), §16.
  - Guardas `tests/test_auditoria_rutas_mutacion.py`:
    - `AUTORIZADOS_A_ESCRIBIR = {"estado/gestor.py", "estado/transicion.py"}` (G-L);
    - `_ESCRITORES_SIN_EVENTO` y el invariante `test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado`:
      **«cada patrón tiene exactamente UN escritor»**, con
      `"meta.json": {"escribir_meta_por_texto"}`;
    - `PRIMITIVOS_ATOMICOS = {"_escribir_json_atomico", "_escribir_lista_atomico"}` (la derivación
      `_escritores_sin_evento_por_escritor` sólo ve funciones que llaman a esos nombres).
  - `src/dm_agent/estado/gestor.py:305` `escribir_meta_por_texto` es el único writer productivo de
    `meta.json`.
- **plan section:** §5.4 (adopción administrativa), §7 W2 («allowlist G-L (excepción explícita)»).
- **evidence:**
  - El PLAN afirma dos cosas incompatibles con las guardas actuales:
    1. el nuevo writer `adoptar_campaña_legacy` **no** usa `escribir_meta_por_texto`; y
    2. publica con «el patrón durable de `estado/io.py`» (necesariamente distinto de
       `_escribir_json_atomico`, porque éste no hace `fsync_dir`).
  - Con (1)+(2), el writer administrativo es un **segundo escritor de `meta.json`** que no llama a
    ningún `PRIMITIVOS_ATOMICOS`. Resultado:
    - si se añade a `_ESCRITORES_SIN_EVENTO` sin tocar `PRIMITIVOS_ATOMICOS`, la tabla humana tendría
      un escritor que la derivación del árbol no ve ⇒ falla el `==` del invariante;
    - si se amplía `PRIMITIVOS_ATOMICOS` para incluir la primitiva durable, el árbol deriva
      `meta.json -> {"escribir_meta_por_texto", "adoptar_campaña_legacy"}` ⇒ falla «exactamente UN
      escritor»;
    - si no se registra, queda un **permiso lateral invisible**, exactamente el agujero que G-E1
      existe para impedir.
  - Añadir `estado/adopcion_legacy.py` a `PERMITIDOS_GL` **no** resuelve esto: G-L sanciona llamadas a
    writers de otros dueños; aquí el problema es la multiplicación de writers del mismo patrón y la
    derivación por primitivas.
  - El PLAN no menciona que deba modificarse el invariante «exactamente un escritor» ni la lista
    `PRIMITIVOS_ATOMICOS`, ni aporta un test de guarda que pruebe que la nueva capacidades sigue
    siendo estrecha.
- **failure scenario:** W2 se implementa; el guard de auditoría (`test_auditoria_rutas_mutacion.py`)
  se pone rojo y el implementador lo «arregla» ampliando `_ESCRITORES_SIN_EVENTO` o el allowlist, con
  lo que queda una segunda vía de escritura de `meta.json` sin auditoría de eventos. La promesa
  «capability administrativa estrecha» no queda probada.
- **expected:** una decisión explícita y coherente con la guarda: (a) `adoptar_campaña_legacy` delega
  la escritura en el **único** writer `escribir_meta_por_texto` (con `adopcion_legacy.py` en G-L),
  preservando «exactamente un escritor»; o (b) se enmienda formalmente el invariante y
  `PRIMITIVOS_ATOMICOS`, con un test de guarda que pruebe que el nuevo writer es administrativo y que
  `eventos.jsonl` no se toca. En ambos casos, capability estrecha y no accesible desde gameplay.
- **actual plan gap:** §5.4 exige «no usar `escribir_meta_por_texto`» y «registrar el writer en la
  tabla», sin resolver el choque con el invariante de unidad ni con la derivación por primitivas.
- **impact:** RC-3 / C-1 no cerrado de verdad; posible permiso lateral de escritura de `meta.json` sin
  evento; guard de auditoría rojo o degradado.
- **minimal correction:** elegir (a) o (b) y escribirlo en §5.4/§7 W2 con su invariante y su test.

---

### R-2 — Falta la tabla de evidencia por campo de `EstadoPartida` (M-2 no cerrado)

- **ID:** R-2
- **severity:** MODERATE
- **original finding:** M-2 (MODERATE en la primera review: «bootstrap B sin semántica; no puede
  construir `M` sin fabricar historia»).
- **tipo:** REOPENED FINDING.
- **authority:** `spec R1-05:2626-2628` (R1-05-144: clase B no construye `M` ni fabrica fronteras);
  `spec:4308-4433` §16.5; encargo de corrección M-2 («tabla por campo … para cada campo de
  `EstadoPartida` que W3/W4 pretenda publicar»); encargo segunda review §10 («source exacta,
  classification, proof, failure behavior»).
- **plan section:** §5.4 (tabla), §7 W3 (algoritmo), §7 W4.
- **evidence:**
  - El PLAN §5.4 titula «Campos derivables / no inventables» pero su tabla contiene **sólo** campos de
    `Campaña`: `id`, `nombre`, `creado_en`, `version_schema`.
  - No existe ninguna fila para campos de `EstadoPartida`: `campaña_id`, `turno`, `escena_actual`,
    `fase_actual`, `personaje_activo_id`, `sesion_id`, ni para las siete fronteras
    (`sesion_bytes_confirmados`, `sesion_prefix_sha256`, `evento_confirmado_id`,
    `eventos_byte_offset`, `eventos_prefix_sha256`, `narrativa_bytes_confirmados`,
    `narrativa_prefix_sha256`).
  - La `CORRECCION-PLAN-SOL-R1-06.md §2` (M-2) afirma que se añadió «tabla por campo (`id`,
    `campaña_id`, `turno`, `escena_actual`, `fase_actual`, `personaje_activo_id`, `sesion_id`,
    fronteras)»; esa tabla **no está en el PLAN**. La corrección reclama cerrado algo que el artefacto
    no contiene.
  - W3 dice «clasificar cada campo (DIRECTLY_PRESENT / DERIVABLE / PROVEN_BY_PHYSICAL_HISTORY /
    UNKNOWN)» sin enumerar ni un solo campo de `M`; W4 habla de «todos los campos load-bearing» sin
    definirlos.
- **failure scenario:** el implementador de W3/W4, al ver que `EstadoPartida` tiene defaults
  (`fase_actual=exploracion`, `turno=0`, `escena_actual=""`, `personaje_activo_id=None`,
  `sesion_id=None`), publica un `M` «reconciliado» con defaults y las siete fronteras a `null`, y lo
  marca current. Ese `M` no prueba historia y es exactamente el «fabricar CLEAN» que §16.5 prohíbe;
  o bien deriva `sesion_id`/`turno` de `Sesion.ultima`/eventos (autoridad prohibida).
- **expected:** tabla explícita por campo de `EstadoPartida` con fuente exacta, clasificación,
  proof/procedimiento y comportamiento de fallo; y, si algún campo load-bearing es `UNKNOWN`, la regla
  «no publicar `M`» explícita por campo (no sólo como principio genérico).
- **actual plan gap:** la corrección exige la tabla; el PLAN sólo tabula `Campaña`. No hay fuente ni
  proof para ningún campo de `M`.
- **impact:** RC-3 no mitigado de forma verificable; W3/W4 debe inventar una decisión arquitectónica
  load-bearing (qué campos de `M` son publicables), contra §50 del encargo.
- **minimal correction:** añadir en §5.4 la tabla de `EstadoPartida` (al menos los campos
  load-bearing y las 7 fronteras) con `DIRECTLY_PRESENT / DERIVABLE / PROVEN_BY_PHYSICAL_HISTORY /
  UNKNOWN`, fuente y fallo; si el caso real L3 no permite derivar ninguno, decirlo explícitamente y
  fijar «no se publica `M`; RECOVERY_REQUIRED/UNDECIDABLE» como salida definida.

---

## 3 — Observaciones (no bloquean)

- **O-1 (zero-event / §3):** §5.4 y W2 dicen «`eventos.jsonl` sin cambios» y «0 escritura»; sería más
  fuerte que el test asevere **igualdad byte a byte / hash del fichero** (no sólo número de líneas),
  como pide el encargo. El invariante actual es correcto pero la prueba descrita es algo laxa.
- **O-2 (TOCTOU / §19):** el PLAN declara S1 (monoproceso) en §2, pero no declara explícitamente que el
  backup administrativo se ejecuta sin writer concurrente, ni incluye detección de cambio del source
  entre inventario/copia/hash. Aceptable bajo S1; conviene declararlo.
- **O-3 (ADJUDICACION residual):** `ADJUDICACION §3` sigue diciendo «W4 Bootstrap clase B» y propone
  «W0a + W0b — ver PLAN Draft», mientras el PLAN ya usa «RECONCILIACIÓN LEGACY CLASE B» y OQ2 declara
  W0 unificada. Es inconsistencia documental, no del PLAN; alinear el texto.
- **O-4 (`creado_en`):** el earliar `timestamp` físico es una **cota inferior** de creación, no
  necesariamente la creación; está etiquetado PROVEN_BY_PHYSICAL_HISTORY y es demostrable. Aceptable,
  conviene nombrarlo «timestamp físico más antiguo atribuible».
- **O-5 (W2):** W2 agrupa C-1 + M-1 + M-3; es plausible un cierre único y bisectable (entry point →
  adopción → selector), pero conviene validarlo en implementación; no se exige split.
- **O-6 (M-6):** §5.6 define las categorías y el modelado por fases, pero la tabla concreta
  fase×artefacto queda diferida a W5; es coherente con «modelar por invariantes», no blocker.

---

## 4 — Verificación por finding

| finding | veredicto | nota |
|---|---|---|
| C-1 | **OPEN** (mitad de guarda R-1) | diseño no-fabricación correcto; integración G-L/G-E1 incompleta |
| M-1 | **CLOSED** | entry point `migrar-storage --campaña <id>` alcanza legacy no registrada; separado del startup |
| M-2 | **OPEN** (R-2) | falta tabla por campo de `EstadoPartida` |
| M-3 | **CLOSED** | S0-S5 + reglas de publicación + precedencia |
| M-4 | **CLOSED** | manifest no circular, 4 estados, restore, ENOSPC, path safety |
| M-5 | **CLOSED** | `001` transform de referencia; writer durable; backup unificado |
| M-6 | **CLOSED** | adjudicación física + physical-write-before-journal + mixed-schema por fases |
| M-7 | **CLOSED** | OQ1/OQ2 cerradas; wave count 8 en el PLAN |

---

## 5 — Closure table

```
C-1:                       OPEN      (integración G-L/G-E1, R-1)
M-1:                       CLOSED
M-2:                       OPEN      (tabla EstadoPartida ausente, R-2)
M-3:                       CLOSED
M-4:                       CLOSED
M-5:                       CLOSED
M-6:                       CLOSED
M-7:                       CLOSED

LEGACY ADOPTION:           GAP       (auditoría del writer administrativo)
ZERO EVENT:                PROVEN BY PLAN   (OBS-1: reforzar a hash)
G-L:                       GAP       (R-1)
ENTRYPOINT:                LEGACY-REACHABLE
CLASS B:                   GAP       (falta evidencia por campo, R-2)
UNKNOWN M:                 FAIL-CLOSED (declarado como principio; falta por campo)
SELECTOR:                  DETERMINISTIC
BACKUP:                    VERIFIED
RESTORE:                   DEFINED
MANIFEST:                  NON-CIRCULAR
ENOSPC:                    SAFE
001:                       REFERENCE ONLY
DURABLE WRITER:            DEFINED
MIXED_SCHEMA:              DETECTABLE
JOURNAL VS DISK:           ADJUDICATED
DOUBLE MIGRATION:          PREVENTED
PARTIAL PUBLICATION:       HANDLED
SECOND RESTART:            IDEMPOTENT
WAVES:                     W0-W7
WAVE COUNT:                8
CRITICAL RISKS:            GAP       (RC-3 depende de R-2)
MODERATE RISKS:            GAP       (RM-6/RM-4 dependen de R-1/R-2)
R1-05:                     FROZEN
R2+:                       INTACT
OPEN HUMAN DECISIONS:      0
PRODUCT DIFF:              0
TEST DIFF:                 0
STAGED:                    0
```

---

## 6 — Approval bar

No se cumple: **2 Moderate**. Bloquean el congelado del PLAN:

1. **R-1** — resolver la integración del writer administrativo con G-L/G-E1 (delegar en
   `escribir_meta_por_texto` o enmendar el invariante con test de guarda).
2. **R-2** — añadir la tabla de evidencia por campo de `EstadoPartida` (o declarar explícitamente que
   ningún campo `M` es publicable en L3 y el resultado es fail-closed).

Todo lo demás (M-1, M-3…M-7 y las propiedades de backup, selector, adjudicación física, 001, OQ,
waves) queda aprobado.

## 7 — Git boundary

- `git diff -- src/` → vacío
- `git diff -- tests/` → vacío
- `git diff -- docs/` → vacío
- `0 staged`
- Único artefacto creado: `.scratch/r1-06-recon/VERIFICACION-SOL-R1-06-PLAN-SECOND-REVIEW.md`
- `VERIFICACION-SOL-R1-06-PLAN.md` (ROJA previa) → intacto.

**NO se corrige. NO se implementa. FIN.**
