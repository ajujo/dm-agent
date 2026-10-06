# DEPENDENCY-MAP-R3 — Fronteras, contratos e inserción

- **Fase:** R3 · **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`
- **Modo:** RECON. Mapa de dependencias observado, no un PLAN.

---

## 1. Grafo de dependencias (autoridad)

```text
R0 (baseline/invariantes) ──► R1 (campaña/aventura/checkpoint) ──┬──► R2 (script/escena) ──┐
                                                                 └──► R3 (personaje) ─────┤
                                                                                          ▼
                                                                              R4 (motor simplificado)
                                                                                          │
                                                                                          ▼
                                                                                       R4.5 (slice)
```

- `R3` depende de `R1`; puede avanzar **en paralelo** con `R2`.
- `R4` depende de `R2` **y** `R3`.
- `R4.5` depende de `R1`–`R4`.
- `R8` depende de `R3` para XP/progresión.

Fuente: `docs/PLAN_FASES.md` (orden y checkpoints).

---

## 2. R3 ↔ R1 (frozen)

| Contrato R1 | Reutilizable por R3 | Interacción |
|---|---|---|
| `Campaña` (`meta.json`, gate v1) | sí, identidad del contenedor | R3 asocia ficha a una campaña existente |
| `seleccion_campana.json` (R1-04) | sí | R3 no lo toca; selecciona **personaje**, no campaña |
| `binding_campana.py` | sí, fail-closed | validaciones de identidad de campaña antes de efecto |
| `Aventura`/biblioteca (R1-02/03) | no | fuera de R3 (salvo que R3-05 lo mencione) |
| `M` (`estado_partida.json`, v2) | sí | `personaje_activo_id` es el único punto de asociación |
| `U`/R0-03 (`turno_pendiente`/`transicion_pendiente`) | sí | toda escritura de ficha ya pasa por ahí |
| `GestorEstado` layout `fichas/<id>.json` | sí | R3 no crea layout paralelo |

**Regla:** R3 no debe romper checkpoint, session binding, effect ownership ni crash recovery.
Un personaje nuevo es una ficha más; la única mutación de `M` sería fijar
`personaje_activo_id` (debe ir por commit, nunca por escritura directa).

---

## 3. R3 ↔ R2 (paralelos)

| Aspecto | Estado |
|---|---|
| Acoplamiento de código | **ninguno detectado** |
| R3 necesita esquemas R2 | **no** |
| R2 hardcodea clases/razas | **no** (no lo hace hoy) |
| Contrato mínimo entre ambos | **ninguno** más allá de `campaña_id`/storage/patrón structured+render |

No se debe inventar un contrato R3↔R2. Si el PLAN descubre uno, debe justificarse.

---

## 4. R3 → R4 (consumidor)

R3 entrega la ficha; R4 resuelve reglas. Datos mínimos:

```text
Ficha válida (v1 o vR3):
  id, nombre, clase (ID estable), raza (ID estable), trasfondo, nivel,
  atributos (6), hp_max, hp_actual, ca, bonificador_competencia, xp,
  inventario inicial, notas
```

R4 añade (no R3): competencias/18 habilidades, salvaciones, equipo rico, hechizos,
oro/economía, rasgos, progresión. R3 **no** fija fórmulas de daño/CA/slots/XP.

**Requisito de interfaz:** IDs de catálogo estables y documentados (H2) para que
R4-01/04/07/08 puedan mapear.

---

## 5. R3 → R4.5 (vertical slice)

Mínimo exigible:

- personaje válido persistido (marcial o lanzador según fixture);
- equipo inicial persistido;
- asociación a campaña + selección determinista;
- compatibilidad con checkpoint/recovery R1;
- sin edición manual de estado.

---

## 6. Puntos de inserción observados (para el PLAN, no decision)

| Necesidad R3 | Seam existente |
|---|---|
| Registrar tools nuevas | `nucleo/bucle.py::_crear_registro` (factory `crear_tools_<familia>`) |
| Planificador puro obligatorio (PUBLIC writer) | `herramientas/planificadores.py`, `planificadores_lectura.py`; regla D-W9-03 |
| Selección de tool por intención | `nucleo/seleccion_tools.py` (`TOOLS_*`) |
| Persistir ficha | `ficha.guardar` → `MutadorFicha` → `GestorEstado` (reutilizar) |
| Validación de argumentos | `herramientas/validacion_schema.py` |
| Esquema de borrador/catálogo | `esquemas/` (nuevo módulo, p. ej. `personaje.py`/`catalogo.py`) |
| Datos de catálogo | `compendio/` (sujeto a licencia) |
| Markdown de ficha/trasfondo | patrón `memoria/narrativa.py` + `bitacora_proyeccion.py` |
| Asociación a campaña | carpeta `fichas/` + `EstadoPartida.personaje_activo_id` |
| Orquestación sesión 0 | `SesionInteractiva` (`nucleo/bucle.py`) próxima a `nueva_sesion` |

---

## 7. Cardinalidad (pendiente de decisión)

- Actual: **N fichas/campaña**, **1 activo nullable**, inferencia heurística.
- R3/R4.5 mínimo necesario: selección determinista de un personaje.
- Con 1 ficha la heurística basta; con N hace falta fijar `personaje_activo_id`.
- **No se decide aquí** si R3 admite party o solo un personaje activo.

---

## 8. Escritores y ownership

```text
tool (ficha.*)
  └─ nucleo/mutaciones.py (MutadorFicha / guardar_ficha_sin_conmutador)
       └─ GestorTransiciones.guardar_ficha            (con eventos, pendiente, huella)
            └─ GestorEstado.escribir_ficha_por_texto  (único byte-writer atómico)
```

- Auditoría: `tests/test_auditoria_rutas_mutacion.py`.
- R3 **no** debe añadir un writer de ficha; debe reutilizar la cadena.
- Un nuevo artefacto (p. ej. catálogo o borrador) debe declarar su owner y sus tests.

---

## 9. NON-AUTHORITATIVE — hipótesis de partición (insumo para el PLAN)

> No es un PLAN. Requiere RECON + H2 + review. Se enumera solo para trazabilidad.

```text
R3-01a  Licencia + esquema de catálogo (forma)
R3-01b  Catálogo SRD-lite (contenido; tras H2)
R3-02   Esquema de borrador/elecciones + flujo rápido (tool+planner)
R3-03   Flujo completo editable (paridad con rápido)
R3-04   Renderer Markdown ficha + trasfondo (proyección)
R3-05   Asociación a campaña + selección de personaje activo
R3-06   Casos integrados marcial/lanzador + rápido/completo
```

Dependencias internas tentativas: `R3-01a → R3-01b → {R3-02, R3-03} → {R3-04, R3-05} → R3-06`.

---

## 10. Riesgos de frontera a vigilar en el PLAN

- R3 calculando mecánica de R4 (HP/CA/hechizos).
- Writer paralelo de ficha.
- Segundo mecanismo de identidad de campaña.
- `Ficha` sin gate de versión (a diferencia de R1) si R3 la modifica.
- Markdown editable que compite con el JSON canónico.
- Creación no idempotente o parcial ante crash.
