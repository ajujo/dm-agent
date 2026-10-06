# PLAN-VERIFICATION-R3 — Verificación, gates y fronteras de revisión (corregido)

- **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`
- **Modo:** PLAN. No implementación. Resuelve F-1…F-11.
- Ref.: `.scratch/r3-plan/PLAN-CORRECTION-R3.md`, `ACTIVE-CHARACTER-CONTRACT-R3.md`.

## 1. Gate común de cierre (AGENTS.md §4 / PLAN_FASES)

```bash
conda activate rpg
pip install -e .[dev] && pytest && ruff check . && ruff format --check . && mypy src/dm_agent \
  && python scripts/check_perfil.py && python scripts/check_linea_base.py && make check
```

- Baseline medido: **`pytest -q` = 3632 passed**.
- `ruff`, `mypy` y `scripts/check_linea_base.py` (`rc=0`) deben quedar verdes.

## 2. Evidencia obligatoria

Directorio: `.scratch/r3-plan/evidencia/wave-N/`.

- `red-<caso>.txt` / `verde-<caso>.txt` (comando + salida literal).
- `licencia-<archivo>.txt` (W0).
- `catalogo-ids.txt` (W2).
- `audit-rutas.txt` (W6; incluye `FAMILIAS_MUTANTES` con `crear_tools_personaje`).
- `pureza-readtools.txt` (W5).
- `seleccion-recovery.txt` (W7; COMMIT + reinicio + interrupción).
- `markdown-roundtrip.txt` (W8).
- `linea-base.txt` (W9).

## 3. Fronteras de revisión explícitas

### Frontera A — Licencia/contenido (W0 + W2)
- `compendio/LICENSE` (CC-BY-4.0), `compendio/ATTRIBUTION.md`, `srd_5.2.1/README.md`.
- **F-6:** `Catalogo.fuente` única (`sistema=srd_5.2.1`, `version=5.2.1`,
  `licencia=CC-BY-4.0`, `atribucion`, `idioma=es`). Sin `fuente` por entrada.
- Test negativo: ID fuera de H2 no es built-in distribuido.

### Frontera B — Publicación final y binding (W6)
- `personaje.crear` usa `MutadorFicha` → `GestorTransiciones.guardar_ficha` →
  `GestorEstado.escribir_ficha_por_texto`; **0** writers paralelos.
- Validación canónica compartida ID↔display (F-1).
- Borrador no publicado hasta confirmación; sin estado parcial durable.
- `crear_tools_personaje` añadido a `FAMILIAS_MUTANTES` (F-4). **No** se amplían
  `_ESCRITORES_SIN_EVENTO`/`ESCRITORES_ESTADO_DE_CAMPAÑA`/`ALLOWLIST_ESCRITORES`.

### Frontera C — Selección activa / R1-05 (W7)
- `personaje.seleccionar` es la **única** vía de fijar `personaje_activo_id`; se resuelve por
  COMMIT/coordinador; nunca escritura directa de `M`.
- Validación same-campaign; id en `fichas`; fail-closed antes de efecto.
- Recovery/idempotencia R1-05; 2 fichas → seleccionar → reinicio conserva el activo.
- Contrato detallado en `ACTIVE-CHARACTER-CONTRACT-R3.md`.

## 4. Verificación por wave

| Wave | Verificación específica |
|---|---|
| W0 | `tests/test_catalogo_licencia.py` |
| W1 | `tests/test_catalogo_esquema.py`, `tests/test_catalogo_loader.py` |
| W2 | `tests/test_catalogo_contenido.py` (IDs exactos + `Catalogo.fuente` + negativo) |
| W3 | `tests/test_esquemas_f3.py` + `tests/test_personaje_identidad.py` (mismatch; sin `competencias`) |
| W4 | `tests/test_personaje_creacion.py` (id determinista, valores iniciales, CA) |
| W5 | `tests/test_tools_personaje.py` (read-only + pureza) |
| W6 | `tests/test_tools_personaje.py` + `tests/test_auditoria_rutas_mutacion.py` |
| W7 | `tests/test_seleccion_personaje.py` (COMMIT, recovery, wrong-campaign) |
| W8 | `tests/test_personaje_markdown.py` |
| W9 | `tests/test_conformance_r3.py` + gate completo |

## 5. Criterios de aceptación falsables (DoD R3)

1. Flujo rápido → `Ficha` válida persistida en pocos pasos.
2. Flujo completo disponible y editable.
3. Sin material no-SRD; licencia documentada a nivel de catálogo.
4. Marcial y lanzador creados, persistidos, asociados y con **selección activa** sobreviven
   a reinicio (G9).
5. Markdown derivado determinista e idempotente; ninguna lectura de `.md` para construir `Ficha`.
6. Ninguna ruta no-tool modifica la ficha; auditoría de rutas verde.
7. `Ficha` v1 sigue cargando fichas legacy (Tyr) sin migración; sin `competencias`.

## 6. Puntos de parada

- **BLOCKED** si falta el texto CC-BY-4.0 o la fuente oficial SRD 5.2.1 (W0/W2).
- **NEEDS_CONTEXT** si W7 revela que la taxonomía R1-05 no admite la selección sin un
  `EfectoPersistido` nuevo; se eleva antes de improvisar (ver O-2).
- Open Questions O-1/O-2. La extensión de R1-05 (O-2) requiere aceptación del cierre Sol; la
  alternativa mínima es restringir R3 a un personaje por campaña.
