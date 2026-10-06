# TEST-GAPS-R3 — Matriz de cobertura y gaps

- **Fase:** R3 · **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`
- **Modo:** RECON. Sin editar tests. `pytest` full = **3632 passed**.
- Solo se listan gaps **respaldados por la autoridad de R3** (`PLAN_FASES` §R3,
  `BACKLOG` R3-01…R3-06, `VISION` sesión 0). No se inventan requisitos.

---

## 1. Matriz property → test → gap

| Property (R3) | Test existente | Cobertura | Gap |
|---|---|---|---|
| `Ficha` esquema válido/ inválido | `tests/test_esquemas_f3.py:47-135` | completa | — |
| `Ficha` round-trip JSON | `test_esquemas_f3.py:135` | completa | — |
| `ficha.validar/guardar/leer/listar/actualizar` | `tests/test_tools_ficha.py:54-221` | completa | — |
| Persistencia de ficha + snapshots | `tests/test_gestor_estado.py:62-176` | completa | — |
| HP/curación/XP/descanso/salvaciones | `tests/test_tools_hp_xp.py` (~75 tests) | completa | — |
| Inventario add/remove/equipar/consumible | `tests/test_tools_inventario.py` | completa | — |
| Writer-bypass (no estado fuera de tool) | `tests/test_auditoria_rutas_mutacion.py` | estructural | — |
| Binding de campaña/sesión/aventura | `tests/test_binding_campana.py:59-296` | completa para R1 | falta caso "ficha de otra campaña" |
| Personaje activo inferido | `tests/test_cli.py:422-440`, `test_estado_partida_v2.py` | parcial | falta selección con >1 ficha |
| Markdown narrativo (proyección) | `tests/test_bitacora_proyeccion.py` | completa para narrativa | **nada para ficha/trasfondo** |
| Exploración: 6 skills + atributo | `tests/test_exploracion_tirada.py` | 6 skills | no cubre 18 (R4) ni competencia real |
| **Catálogo razas/clases/trasfondos** | — | **ninguna** | **G1 (H2)** |
| **ID de catálogo inválido** | — | **ninguna** | **G2** |
| **Personaje incompleto / elecciones pendientes** | — | **ninguna** | **G3** |
| **Flujo rápido asistido** | — | **ninguna** | **G4** |
| **Flujo completo editable** | — | **ninguna** | **G5** |
| **Paridad rápido ↔ completo** | — | **ninguna** | **G6** |
| **Equipo inicial desde catálogo** | — | **ninguna** | **G7** |
| **Markdown ficha + trasfondo (sin drift)** | — | **ninguna** | **G8** |
| **Asociación personaje↔campaña + selección** | parcial (binding R1) | — | **G9** |
| **Caso marcial** | fixtures Tyr | indirecta | **G10** (formal) |
| **Caso lanzador** | — | **ninguna** | **G11** |
| **Persistencia/reinicio de creación** | ficha save/load sí | parcial | **G12** (idempotencia de creación) |
| **Schema de ficha con gate de versión** | — | **ninguna** | **G13** |

---

## 2. Gaps detallados

### G1 — Catálogo SRD-lite (bloqueante H2)
No hay catálogo ni `compendio/LICENSE`. Prerrequisito de R3-01. Test futuro: cada entrada
valida contra un esquema de catálogo; carga desde `compendio/`; sin material no-SRD.
**Depende de H2.**

### G2 — Invalid catalog ID
`clase`/`raza`/`trasfondo` son strings libres. Falta validar que el ID exista en el
catálogo y dar error determinista. Test: `ficha.guardar`/flujo con `clase="Inventada"` → rechazo.

### G3 — Incomplete character / required choices
No existe estado "personaje a medias". Una `Ficha` parcial falla por pydantic, pero no hay
noción de borrador/elecciones pendientes. Test: flujo interrumpido no deja ficha parcial
persistida (ver G12).

### G4 — Fast flow
No hay flujo rápido. Test: propuesta → confirmación → `ficha` válida en pocos pasos;
medido por número de pasos/confirmaciones/elecciones (no wall-clock).

### G5 — Full flow
No hay flujo completo. Test: todas las elecciones válidas expuestas y editables;
la guía sugiere, no limita.

### G6 — Fast/full parity
Ambos flujos deben producir una `Ficha` válida y equivalente. Test: misma entrada →
misma ficha canónica.

### G7 — Initial equipment
R3.2 exige equipo inicial. Test: selección persistida en `inventario`; referencias válidas
a items del catálogo; `equipado` coherente.

### G8 — Markdown drift (ficha + trasfondo)
No hay renderer. Test: source canónico → `.md` determinista; regeneración idempotente
(0 escrituras si no cambia); si el `.md` se escribe a mano, se detecta divergencia.
Reutiliza el patrón de `test_bitacora_proyeccion.py`.

### G9 — Campaign association + selection
Solo la carpeta y `personaje_activo_id`. Test: personaje asociado aparece en
`ficha.listar` de su campaña; selección determinista con 1 y con N fichas; fail-closed si
la ficha pertenece a otra campaña.

### G10 — Martial case
Existe de facto (Tyr `Guerrero`). Test formal integrado R3.6: marcial rápido y completo.

### G11 — Caster case
**No existe ninguna fixture de lanzador.** Test R3.6: lanzador rápido y completo, con el
mínimo contrato (identidad de clase). Hechizos = R4/H3.

### G12 — Persistence / restart / idempotencia
Test: interrumpir el flujo antes de confirmar no persiste nada; confirmar dos veces no
duplica; reinicio lee exactamente la misma ficha.

### G13 — Version gate en `Ficha`
A diferencia de `Campaña`/`EstadoPartida`/`Selección`, `Ficha` no tiene gate estricto de
`version_schema`. Test futuro (si el PLAN toca el esquema): versión desconocida aborta
nombrando migración.

### G14 — Competencia de habilidad inerte (relacionado con R4-01, no R3)
`_es_competente` lee `ficha.competencias`, ausente del esquema. Aunque pertenece a R4-01,
conviene un test que documente el comportamiento actual (siempre `False`) para no crear
una falsa expectativa. No es un gap de R3; se registra por trazabilidad (ver B-1).

---

## 3. Notas de testing

- `tests/conftest.py` solo expone `raiz_proyecto` y `raiz_skills`.
- No hay `tests/fixtures/`; los personajes son dicts inline.
- El banco central a extender es `tests/test_tools_ficha.py`.
- Cualquier writer nuevo debe registrarse en los auditores de
  `tests/test_auditoria_rutas_mutacion.py`.
- La suite es mono-tona (ADR-0007): los tests nuevos no pueden debilitar ni retirar
  cobertura existente.
- No se fijan números de tests; el valor es la propiedad cubierta.
