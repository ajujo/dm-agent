# DEPENDENCY-MAP-R2 — Productores, consumidores y fronteras

> **RECON ONLY.** Base `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`. Sin diseño final.

---

## 1. Grafo de la escena actual (lo que R2 toca)

```
                       ┌────────────────────────────────────────────┐
                       │  herramientas/escena.py                    │
                       │  ESCENAS: dict[str, dict]  (8, hardcode)   │
                       │  ALIAS_DESTINO  (texto→id)                 │
                       │  ENFOQUES  (cauto/rapido/sigiloso/normal)  │
                       └───────────────┬────────────────────────────┘
                                       │ registrar(crear_tool_transicionar)
                                       ▼
                       ┌────────────────────────────────────────────┐
                       │  nucleo/bucle.py  (_crear_registro)        │
                       │  escena.transicionar  →  tool API          │
                       │  escena_transicionar                       │
                       └───────────────┬────────────────────────────┘
                                       │ dispatch
             ┌─────────────────────────┼──────────────────────────┐
             ▼                         ▼                          ▼
   _calcular_transicionar     planificar_escena              GestorMemoria
   (puro; lee Ficha,          (W7 durable; sellado)          .registrar_entrada
    ESCENAS, condiciones)     → Suboperacion APPEND_BACKED   (N)
             │                         │
             ▼                         ▼
   ResultadoHerramienta        gestor/transicion.py
   (datos.escena completa)     (M.escena_actual vía commit)
```

### Escritores de la escena actual
| artefacto | escritor | camino |
|---|---|---|
| `M.escena_actual` (`estado_partida.json`) | COMMIT del coordinador | `estado/commit.py:530` (`escena_target` ← subop APPLIED de `escena.transicionar`) |
| `N` (bitácora/entradas) | `GestorMemoriaNarrativa.registrar_entrada` | `herramientas/escena.py` vía tool |
| subop durable | coordinador | `esquemas/unidad.py` (`escena_origen`, `escena_destino_normalizada`) |

### Lectores de la escena actual
| lector | uso |
|---|---|
| `estado/commit.py`, `turno_durable.py`, `ancla_commit.py` | coherencia de `M` (R1-05) |
| `nucleo/bucle.py:994` | comando `/estado` (personaje activo) |
| **nadie** | el prompt/contexto **no** recibe `escena_actual` (hecho F13) |
| `escena.transicionar` | usa `ESCENAS` y la Ficha, no `M.escena_actual` |

---

## 2. R2 ↔ R3 (paralelos)

R2 y R3 pueden avanzar en paralelo. Acoplamientos prohibidos hasta R4:

| dato | dónde vive hoy | por qué NO debe cruzarse |
|---|---|---|
| clase/raza/atributos | `esquemas/ficha.py` | R3 los genera; el guión no debe fijarlos |
| stats de enemigo | `esquemas/combate.py` (`EnemigoCombate`) | R4 los resuelve; R2 solo declara el encuentro |
| equipo inicial | `Ficha.inventario` | R4.2; R2 solo declara tesoro/objeto |
| requisitos por personaje | `condiciones_de_acceso` | R2 declara requisito abstracto; R4 lo evalúa con reglas |

**Regla de frontera:** R2 define **qué existe en el mundo** (escena, objeto, llave, NPC,
puerta, requisito); R3/R4 definen **quién lo posee y con qué regla se satisface**. R2 no debe
leer la `Ficha` para validar; expone el requisito y R4/R6 lo comprueban.

**Acoplamiento ya existente:** `escena.transicionar` lee `Ficha` (`cargar_ficha`,
`inventario`, `condiciones`, `hp_actual`) para validar `condiciones_de_acceso`. Esto es deuda
de F5, no de R2; R2 no debe ampliarla ni eliminarla sin ticket propio.

---

## 3. R2 → R4 (contrato de datos necesario)

R4 (motor de reglas) necesita de R2, sin diseñar reglas:

| dato | para qué lo necesita R4 |
|---|---|
| `EscenaActual` (id, capítulo, descripción) | contexto de resolución |
| salidas/puertas/ventanas/conexiones | resolver movimiento/acción física |
| objetos presentes + estado (existe/abierto/recogido) | inventario, tesoro, uso |
| requisitos abstractos (llave, flag, condición) | validar acción imposible |
| `Encuentro` (referencia a enemigos) | iniciar combate con la fuente correcta |
| NPC (id, rol, visibilidad) | social |
| tesoro (id, objeto, cantidad) | economía R4.2 |
| finales (id, condición) | cierre R4/R8 |

**Lo que R2 NO entrega a R4:** números de daño, CA, hechizos, curva XP, clases. R4 los aporta.

---

## 4. R2 → R4.5 (slice mínimo)

R4.5 exige 2–3 escenas con: exploración/social, combate, tesoro, descanso, checkpoint/resume,
thin runtime. Outputs mínimos de R2:

1. Un guión fixture cargable y validado con **2–3 escenas conectadas** (grafo explícito).
2. `EscenaActual` con affordances físicas (puertas/salidas) y al menos **un objeto/tesoro**.
3. **Un encuentro** referenciado por la escena (enemigos como referencia, no stats).
4. Un **requisito** verificable (llave/flag) para el DoD «llave inexistente falla».
5. Filtro de visibilidad que no filtre el capítulo actual (progressive disclosure mínima).
6. Loader/validador reutilizables por el thin runtime.

R4.5 **no** necesita: autoría generativa (R5), timeline complejo, finales múltiples, ni toda
la escena-verdad. Necesita el subconjunto anterior.

---

## 5. Ownership de mutación (a respetar por R2)

El repo tiene un invariante fuerte (`AGENTS.md` §8, ADR-0006/0008/0009):

| clase de dato | quién puede escribir | precedente |
|---|---|---|
| autoría de contenido (guión) | herramientas nuevas de R2/R5, vía `GestorTransiciones` | `aventura.*` (R1-03) |
| estado runtime (`M.escena_actual`) | solo el COMMIT del coordinador | R1-05 |
| proyección (render `.md`) | función pura; **nunca** fuente | — |
| eventos | constructores puros + bus; nunca `eventos.registrar` desde tools | R0-03 |
| storage de guión | dueño único + `escribir_*_por_texto` + huella | `gestor.py`, `transicion.py` |

R2 debe declarar en `test_auditoria_rutas_mutacion.py` cualquier ruta nueva de escritura
(G20), y usar escritura atómica + backup (AGENTS §10/§16). No puede haber caminos laterales:
`aventura.crear` es el modelo canónico (gate de conmutador antes de leer/escribir).

---

## 6. Storage — homes candidatos (solo RECON, no crear)

Layout objetivo ya escrito en `docs/ARQUITECTURA.md` §11:

```
storage/campañas/<cid>/aventuras/<aid>/
    meta.json                 # Aventura (R1-02) — existe
    guion.md                  # render (H1)          — no existe
    guion_estructurado.json   # canónico (sujeto H1) — no existe
    versiones/                # versiones del guión  — no existe
```

Hoy **no existe** ninguna aventura real en `storage/` (verificado: no hay `meta.json` ni
`guion_*` en `storage/campañas/*`). Las 4 campañas reales siguen siendo legacy. R2 no debe
tocar `storage/` real; fixtures en `tests/fixtures/` o `tmp_path`.

Rutas candidatas a decidir en el PLAN (no aquí):
- `aventuras/<aid>/guion_estructurado.json` vs `guion.json`.
- `aventuras/<aid>/guion.md` (render) generado en cada escritura o bajo demanda.
- `aventuras/<aid>/versiones/<n>/…` para histórico.

---

## 7. Consumidores del estado de escena (trazado)

| consumidor | qué lee | impacto R2 |
|---|---|---|
| COMMIT (`commit.py`) | subop `escena_destino_normalizada` | R2 cambia **qué** normaliza, no el protocolo |
| admisión R1-05 (`coordinador.py`) | `N` transición coherente con `M.escena_actual` | R2 debe mantener la coherencia tag[1]/subop |
| `nucleo/bucle.py` `/estado` | `M` (personaje activo) | bajo |
| prompt/contexto | **nada de escena** | R2-04 introducirá el bloque permitido |
| `narrativa.registrar` | `transicion_escena` con `tags[1]` | R2 no puede romper `tags[1]` (K1.10/NK9.5) |
| `exploracion.resolver_accion` | `cambia_escena: False` | R2 no lo toca |

---

## 8. Resumen de fronteras

- **R2↔R3:** sin cruce; R2 no lee/genera personaje.
- **R2→R4:** datos del mundo tipados (escena, objeto, encuentro, NPC, tesoro, requisito).
- **R2→R4.5:** fixture de 2–3 escenas + encuentro + tesoro + requisito + visibilidad mínima.
- **R2↔R1-05/R1-06:** no romper `M` v2, subop `escena.transicionar`, `tags[1]`, recovery ni
  migración legacy. `M` v3 (capítulo) es R2, con migrador.
- **R2↔H1:** R2.1/R2.3 bloqueadas por H1; R2.2/R2.5/R2.6 avanzables sin cerrar H1.
